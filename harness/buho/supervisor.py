from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

from config import settings


TOKEN_RE = re.compile(r"[\wáéíóúñüÁÉÍÓÚÑÜ.-]{3,}", re.IGNORECASE)
DRIVE_FOLDER_ID = "1LZ3eZ08NKI-rMH-uiKJveUOhotN9WOs_"


class BuhoSupervisor:
    """BUHO: agente legal RAG con verificación de citas y LLM local."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or settings.artifact_root) / "buho"
        self.root.mkdir(parents=True, exist_ok=True)
        self.docs_path = self.root / "documents.jsonl"
        self.chunks_path = self.root / "chunks.jsonl"
        self.audit_path = self.root / "audit.jsonl"
        self.vector_root = Path(settings.artifact_root).resolve().parent / "vectorstores" / "chromadb" / "buho"
        self.chroma_path = self.vector_root / "chroma"
        self.collection_name = "buho_legal"

    def rules(self) -> dict[str, Any]:
        return {
            "agent": "BUHO",
            "domain": "legal_rag",
            "source": "Chapter 14 legal intelligence pattern",
            "drive_folder_id": DRIVE_FOLDER_ID,
            "actions": ["ingest_path", "query", "stats", "citation_verify"],
            "guardrails": [
                "no sustituye asesoría legal de abogado autorizado",
                "usa solo evidencia recuperada",
                "marca citas no verificadas",
                "separa información documental de análisis generado",
                "si falta evidencia responde que no hay información suficiente",
            ],
            "pipeline": [
                "issue_extraction",
                "hybrid_retrieval",
                "authority_weighted_ranking",
                "legal_synthesis",
                "citation_verification",
            ],
            "drive_status": "folder visible but anonymous API listing requires Google auth; use ingest_path after syncing files locally",
        }

    def stats(self) -> dict[str, Any]:
        chunks = self._read_jsonl(self.chunks_path)
        docs = self._read_jsonl(self.docs_path)
        return {
            "documents": len(docs),
            "chunks": len(chunks),
            "path": str(self.root),
            "chroma_runtime": self._chroma_available(),
            "chroma_path": str(self.chroma_path),
            "chroma_collection": self.collection_name,
            "chroma_count": self._chroma_count(),
            "drive_folder_id": DRIVE_FOLDER_ID,
        }

    def ingest_path(self, path: str, name: str | None = None, force: bool = False) -> dict[str, Any]:
        source = Path(path).expanduser()
        if not source.exists():
            raise FileNotFoundError(f"path not found: {path}")
        files = [source] if source.is_file() else [
            item for item in sorted(source.rglob("*"))
            if item.is_file() and item.suffix.lower() in {".txt", ".md", ".json", ".pdf"}
        ]
        if force:
            self.docs_path.unlink(missing_ok=True)
            self.chunks_path.unlink(missing_ok=True)
            self._delete_chroma_collection()
        ingested = 0
        chunks_written = 0
        for file_path in files:
            text = self._extract_text(file_path)
            if not text.strip():
                continue
            doc_id = self._stable_id(str(file_path), text[:500])
            document = {
                "id": doc_id,
                "name": name or file_path.name,
                "path": str(file_path),
                "ext": file_path.suffix.lower(),
                "created_at": datetime.now(UTC).isoformat(),
                "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            }
            self._append_jsonl(self.docs_path, document)
            for idx, chunk_text in enumerate(self._chunk_text(text)):
                metadata = self._legal_metadata(file_path, chunk_text, document, idx)
                chunk = {
                    "id": f"{doc_id}:{idx}",
                    "document_id": doc_id,
                    "text": chunk_text,
                    "metadata": metadata,
                    "embedding": self.embed(chunk_text),
                }
                self._append_jsonl(self.chunks_path, chunk)
                chunks_written += 1
            ingested += 1
        index = self.ensure_chroma_index(force=True) if chunks_written else {"ok": False, "reason": "no_chunks"}
        self._audit("ingest_path", {"path": str(source), "documents": ingested, "chunks": chunks_written, "index": index})
        return {"ok": True, "documents": ingested, "chunks": chunks_written, "index": index, "stats": self.stats()}

    def query(self, question: str, top_k: int = 6) -> dict[str, Any]:
        clean = " ".join(str(question or "").split())
        if not clean:
            raise ValueError("question required")
        hits = self.search(clean, top_k=top_k)
        if not hits:
            answer = {
                "summary": "No se encontró información suficiente en el RAG legal de BUHO.",
                "response": "No se encontró información suficiente en la base consultada. Sin evidencia legal verificable, BUHO no genera conclusión.",
                "confidence": "baja",
                "pending": ["Ingestar o sincronizar documentos legales desde la carpeta configurada."],
                "source": "buho_empty",
            }
        else:
            answer = self._compose_answer(clean, hits)
        result = {
            "agent": "BUHO",
            "question": clean,
            "answer": answer,
            "evidence": [
                {
                    "document_id": hit.get("document_id") or hit.get("id"),
                    "chunk_id": hit.get("id"),
                    "score": hit.get("score"),
                    "citation": hit.get("metadata", {}).get("citation"),
                    "authority_level": hit.get("metadata", {}).get("authority_level"),
                    "status": hit.get("metadata", {}).get("status"),
                    "preview": self._clean(hit.get("text") or "")[:480],
                }
                for hit in hits
            ],
            "stats": self.stats(),
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._audit("query", {"question": clean, "hits": len(hits), "source": answer.get("source")})
        return result

    def search(self, question: str, top_k: int = 6) -> list[dict[str, Any]]:
        query_embedding = self.embed(question)
        query_terms = set(self._tokens(question))
        chroma_hits = self._chroma_hits(question, query_embedding, top_k=max(top_k, 8))
        rows = chroma_hits or self._jsonl_hits(question, query_embedding, query_terms)
        rows.sort(key=lambda item: item.get("score", 0), reverse=True)
        return rows[: max(1, min(int(top_k or 6), 12))]

    def ensure_chroma_index(self, force: bool = False) -> dict[str, Any]:
        chunks = self._read_jsonl(self.chunks_path)
        if not self._chroma_available():
            return {"ok": False, "reason": "chromadb_not_installed", "indexed": 0}
        if force:
            self._delete_chroma_collection()
        collection = self._chroma_collection()
        if collection.count() >= len(chunks) and not force:
            return {"ok": True, "indexed": int(collection.count()), "skipped": True}
        for offset in range(0, len(chunks), 80):
            batch = chunks[offset:offset + 80]
            collection.upsert(
                ids=[str(item["id"]) for item in batch],
                documents=[str(item.get("text") or "") for item in batch],
                embeddings=[item.get("embedding") or self.embed(item.get("text") or "") for item in batch],
                metadatas=[self._chroma_metadata(item.get("metadata") or {}) for item in batch],
            )
        return {"ok": True, "indexed": len(chunks), "collection": self.collection_name, "path": str(self.chroma_path)}

    def verify_citations(self, citations: list[str]) -> dict[str, Any]:
        chunks = self._read_jsonl(self.chunks_path)
        known = {self._norm((item.get("metadata") or {}).get("citation") or ""): item for item in chunks}
        results = []
        for citation in citations:
            key = self._norm(citation)
            match = known.get(key)
            metadata = (match or {}).get("metadata") or {}
            results.append({
                "citation": citation,
                "verified": bool(match) and metadata.get("status", "good_law") not in {"fabricated", "overruled"},
                "status": metadata.get("status") if match else "not_found",
                "authority_level": metadata.get("authority_level") if match else 0,
            })
        return {"results": results, "verified_count": sum(1 for item in results if item["verified"])}

    def embed(self, text: str, dims: int = 128) -> list[float]:
        vector = [0.0] * dims
        for token in self._tokens(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            vector[int.from_bytes(digest[:4], "big") % dims] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _compose_answer(self, question: str, hits: list[dict[str, Any]]) -> dict[str, Any]:
        evidence_table = self._evidence_table(hits)
        citations = self._extract_citations("\n".join(hit.get("text") or "" for hit in hits))
        verification = self.verify_citations(citations[:12]) if citations else {"results": [], "verified_count": 0}
        llm = self._llm_legal_synthesis(question, evidence_table, verification)
        response = llm or self._fallback_legal_synthesis(question, evidence_table, verification)
        response = "\n".join([
            "## BUHO · Análisis legal RAG",
            "",
            "> Aviso: BUHO no sustituye asesoría legal de un abogado autorizado. Usa la evidencia recuperada para investigación y revisión preliminar.",
            "",
            response,
            "",
            "## Evidencia recuperada",
            evidence_table,
            "",
            "## Verificación de citas",
            self._citation_table(verification.get("results") or []),
        ])
        return {
            "summary": f"BUHO recuperó {len(hits)} fragmento(s) legales y verificó {verification.get('verified_count', 0)} cita(s).",
            "response": response,
            "confidence": "alta" if hits and (not citations or verification.get("verified_count", 0) > 0) else "media",
            "pending": [] if hits else ["Ingestar documentos legales."],
            "source": "buho_legal_rag",
        }

    def _llm_legal_synthesis(self, question: str, evidence_table: str, verification: dict[str, Any]) -> str | None:
        payload = {
            "messages": [
                {"role": "system", "content": (
                    "Eres BUHO, agente legal RAG de QuantLabs. Responde en español, con prudencia jurídica. "
                    "Usa solo la evidencia recuperada. No inventes leyes, casos ni citas. "
                    "Separa issue, regla/evidencia, análisis, riesgos y siguientes pasos."
                )},
                {"role": "user", "content": (
                    f"Consulta:\n{question}\n\nEvidencia:\n{evidence_table}\n\n"
                    f"Verificación de citas:\n{json.dumps(verification, ensure_ascii=False)}\n\n"
                    "Genera una síntesis legal breve y accionable en markdown."
                )},
            ],
            "temperature": 0.12,
            "stream": False,
            "max_tokens": 620,
        }
        try:
            response = requests.post(f"{settings.llama_base_url}/v1/chat/completions", json=payload, timeout=(0.8, 18))
            response.raise_for_status()
            content = ((response.json().get("choices") or [{}])[0].get("message") or {}).get("content")
            return str(content or "").strip() or None
        except Exception:
            return None

    def _fallback_legal_synthesis(self, question: str, evidence_table: str, verification: dict[str, Any]) -> str:
        return "\n".join([
            "### Issue",
            question,
            "",
            "### Regla / evidencia recuperada",
            "La respuesta se limita a los fragmentos recuperados en la tabla de evidencia.",
            "",
            "### Análisis preliminar",
            "BUHO encontró material relacionado y lo ordenó por similitud, autoridad y recencia. Revisa las citas verificadas antes de usar el análisis en un documento legal.",
            "",
            "### Riesgos",
            "- No usar citas no verificadas.",
            "- Confirmar jurisdicción, vigencia y autoridad vinculante antes de presentar el argumento.",
            "",
            "### Siguientes pasos",
            "- Pedir búsqueda por jurisdicción o contrato específico.",
            "- Solicitar verificación manual de citas críticas.",
        ])

    def _extract_text(self, path: Path) -> str:
        suffix = path.suffix.lower()
        if suffix == ".pdf":
            try:
                from pypdf import PdfReader
                return "\n".join(page.extract_text() or "" for page in PdfReader(str(path)).pages)
            except Exception:
                return ""
        return path.read_text(encoding="utf-8", errors="ignore")

    def _chunk_text(self, text: str, size: int = 900, overlap: int = 120) -> list[str]:
        clean = self._clean(text)
        raw_paragraphs = [self._clean(item) for item in re.split(r"\n\s*\n", text or "") if self._clean(item)]
        if len(raw_paragraphs) > 1:
            chunks = []
            for paragraph in raw_paragraphs:
                if len(paragraph) <= size:
                    chunks.append(paragraph)
                    continue
                chunks.extend(self._chunk_text(paragraph, size=size, overlap=overlap))
            return chunks
        chunks = []
        start = 0
        while start < len(clean):
            end = min(len(clean), start + size)
            chunks.append(clean[start:end])
            if end >= len(clean):
                break
            start = max(0, end - overlap)
        return chunks

    def _legal_metadata(self, path: Path, text: str, document: dict[str, Any], idx: int) -> dict[str, Any]:
        citation = self._extract_citations(text)
        court = self._court(text)
        return {
            "filename": path.name,
            "source_path": str(path),
            "chunk_index": idx,
            "document_sha256": document.get("sha256"),
            "tipo_documento": self._doc_type(path, text),
            "citation": citation[0] if citation else "",
            "court": court,
            "jurisdiction": self._jurisdiction(text),
            "authority_level": self._authority_level(court, text),
            "status": "fabricated" if "fabricated" in text.lower() else "good_law",
            "modified_at": datetime.now(UTC).isoformat(),
        }

    def _jsonl_hits(self, question: str, query_embedding: list[float], query_terms: set[str]) -> list[dict[str, Any]]:
        rows = []
        for item in self._read_jsonl(self.chunks_path):
            text = item.get("text") or ""
            metadata = item.get("metadata") or {}
            vector = self._cos(query_embedding, item.get("embedding") or self.embed(text))
            overlap = len(query_terms & set(self._tokens(text))) / max(1, len(query_terms))
            authority = float(metadata.get("authority_level") or 0) / 10
            score = round(vector * 0.50 + overlap * 0.25 + authority * 0.25, 4)
            rows.append({**item, "score": score, "retriever": "buho_jsonl_hybrid"})
        return rows

    def _chroma_hits(self, question: str, query_embedding: list[float], top_k: int) -> list[dict[str, Any]]:
        if not self._chroma_available() or not self._chroma_count():
            return []
        try:
            result = self._chroma_collection().query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                include=["documents", "metadatas", "distances"],
            )
        except Exception:
            return []
        rows = []
        for item_id, text, metadata, distance in zip(
            (result.get("ids") or [[]])[0],
            (result.get("documents") or [[]])[0],
            (result.get("metadatas") or [[]])[0],
            (result.get("distances") or [[]])[0],
        ):
            authority = float((metadata or {}).get("authority_level") or 0) / 10
            distance_score = 1.0 / (1.0 + float(distance or 0))
            score = round(distance_score * 0.70 + authority * 0.30, 4)
            rows.append({"id": item_id, "document_id": item_id.rsplit(":", 1)[0], "text": text or "", "metadata": metadata or {}, "score": score, "retriever": "buho_chromadb"})
        return rows

    def _chroma_available(self) -> bool:
        try:
            import chromadb  # noqa: F401
            return True
        except Exception:
            return False

    def _chroma_collection(self):
        import chromadb
        from chromadb.config import Settings
        self.chroma_path.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(self.chroma_path), settings=self._chroma_settings())
        return client.get_or_create_collection(name=self.collection_name, metadata={"hnsw:space": "cosine"})

    def _delete_chroma_collection(self) -> None:
        if not self._chroma_available():
            return
        try:
            import chromadb
            client = chromadb.PersistentClient(path=str(self.chroma_path), settings=self._chroma_settings())
            client.delete_collection(self.collection_name)
        except Exception:
            pass

    def _chroma_settings(self):
        from chromadb.config import Settings
        kwargs = {"anonymized_telemetry": False}
        try:
            import escola.chroma_telemetry  # noqa: F401
            kwargs["chroma_product_telemetry_impl"] = "escola.chroma_telemetry.NoOpTelemetry"
            kwargs["chroma_telemetry_impl"] = "escola.chroma_telemetry.NoOpTelemetry"
        except Exception:
            pass
        return Settings(**kwargs)

    def _chroma_count(self) -> int:
        if not self._chroma_available():
            return 0
        try:
            return int(self._chroma_collection().count())
        except Exception:
            return 0

    def _chroma_metadata(self, metadata: dict[str, Any]) -> dict[str, Any]:
        clean = {}
        for key, value in metadata.items():
            if value is None:
                continue
            if isinstance(value, (str, int, float, bool)):
                clean[key] = value
            else:
                clean[key] = json.dumps(value, ensure_ascii=False)
        return clean

    def _evidence_table(self, hits: list[dict[str, Any]]) -> str:
        rows = []
        for hit in hits[:8]:
            metadata = hit.get("metadata") or {}
            rows.append((
                metadata.get("filename") or hit.get("document_id"),
                metadata.get("citation") or "sin cita",
                metadata.get("court") or "n/d",
                metadata.get("authority_level") or 0,
                self._clean(hit.get("text") or "")[:180],
            ))
        return self._markdown_table(["Fuente", "Cita", "Corte", "Autoridad", "Fragmento"], rows)

    def _citation_table(self, rows: list[dict[str, Any]]) -> str:
        if not rows:
            return "No se detectaron citas formales en los fragmentos recuperados."
        return self._markdown_table(["Cita", "Verificada", "Estado", "Autoridad"], [
            (row["citation"], "sí" if row["verified"] else "no", row["status"], row["authority_level"])
            for row in rows
        ])

    def _extract_citations(self, text: str) -> list[str]:
        patterns = [
            r"\b[A-Z][A-Za-z.& ]+ v\. [A-Z][A-Za-z.& ]+, [0-9]+ [A-Z][A-Za-z0-9. ]+ [0-9]+(?: \([^)]+\))?",
            r"\b[A-Z][A-Za-z.& ]+ v\. [A-Z][A-Za-z.& ]+, No\. [A-Za-z0-9.-]+(?: \([^)]+\))?",
        ]
        found = []
        for pattern in patterns:
            found.extend(re.findall(pattern, text or ""))
        return list(dict.fromkeys(self._clean(item) for item in found if item))

    def _doc_type(self, path: Path, text: str) -> str:
        lower = f"{path.name} {text[:500]}".lower()
        if "agreement" in lower or "contrato" in lower or "clause" in lower:
            return "contract"
        if " v. " in text or "court" in lower:
            return "case_law"
        if "statute" in lower or "regulation" in lower or "ley" in lower:
            return "statute"
        return "legal_document"

    def _court(self, text: str) -> str:
        lower = text.lower()
        if "supreme court" in lower or "u.s." in text:
            return "Supreme Court"
        if "cir." in text or "circuit" in lower:
            return "Circuit Court"
        if "district" in lower or "s.d." in lower or "n.d." in lower:
            return "District Court"
        return "n/d"

    def _jurisdiction(self, text: str) -> str:
        for marker in ["9th Cir.", "2d Cir.", "S.D.N.Y.", "D.D.C.", "U.S."]:
            if marker in text:
                return marker
        return "n/d"

    def _authority_level(self, court: str, text: str) -> int:
        lower = text.lower()
        if "fabricated" in lower:
            return 0
        if court == "Supreme Court":
            return 10
        if court == "Circuit Court":
            return 8
        if court == "District Court":
            return 3
        return 4

    def _tokens(self, text: str) -> list[str]:
        return [token.lower() for token in TOKEN_RE.findall(text or "")]

    def _norm(self, text: str) -> str:
        return " ".join(self._tokens(text))

    def _cos(self, a: list[float], b: list[float]) -> float:
        if not a or not b:
            return 0.0
        denom = (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0
        return sum(x * y for x, y in zip(a, b)) / denom

    def _stable_id(self, *parts: str) -> str:
        return hashlib.sha256("::".join(parts).encode("utf-8")).hexdigest()[:18]

    def _clean(self, text: str) -> str:
        return re.sub(r"\s+", " ", str(text or "")).strip()

    def _markdown_table(self, headers: list[str], rows: list[tuple[Any, ...]]) -> str:
        lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        for row in rows:
            lines.append("| " + " | ".join(str(value).replace("|", "\\|") for value in row) + " |")
        return "\n".join(lines)

    def _read_jsonl(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return rows

    def _append_jsonl(self, path: Path, item: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")

    def _audit(self, action: str, payload: dict[str, Any]) -> None:
        self._append_jsonl(self.audit_path, {"action": action, "payload": payload, "created_at": datetime.now(UTC).isoformat()})
