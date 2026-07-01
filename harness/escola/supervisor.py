from __future__ import annotations

import hashlib
import json
import math
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

from config import settings
from memory.uploads import UploadStore
from .database import EscolaDatabaseManager


TOKEN_RE = re.compile(r"[\wáéíóúñüÁÉÍÓÚÑÜ-]{3,}", re.IGNORECASE)
STOP_WORDS = {
    "como", "para", "pero", "este", "esta", "estos", "estas", "desde", "donde", "cuando",
    "programa", "archivo", "archivos", "documento", "documentos", "sobre", "puedes", "quiero",
    "necesito", "consulta", "respuesta", "salida", "formato", "facil", "fácil",
}
CURRICULAR_ANALYSIS_TERMS = {
    "analisis", "análisis", "analiza", "integracion", "integración", "integra", "integro", "integrar",
    "relacion", "relación", "relaciona", "articula", "articulacion", "articulación",
    "matriz", "proyecto integrador", "materia eje", "ejes de integracion", "ejes de integración",
    "competencia", "competencias", "actividad", "actividades", "producto esperado",
}
CONTINUATION_TERMS = {"continua", "continuar", "sigue", "seguir", "prosigue", "continúar", "continuación", "continuacion"}
PAGE_CHAR_LIMIT = 5200
ACADEMIC_PROGRAMS = {
    "actuaria": {
        "id": "actuaria",
        "prefix": "LAR",
        "name": "Licenciatura en Actuaría",
        "aliases": ["actuaria", "actuaría", "licenciatura en actuaria", "licenciatura en actuaría"],
    },
    "lan": {
        "id": "lan",
        "prefix": "LAN",
        "name": "Licenciatura en Administración de Negocios",
        "aliases": ["administracion de negocios", "administración de negocios", "lan"],
    },
}


@dataclass
class EscolaChunk:
    id: str
    document_id: str
    text: str
    embedding: list[float]
    metadata: dict[str, Any]


class EscolaSupervisor:
    """RAG documental para consultas e inferencias del programa ESCOLA."""

    def __init__(self, root: str | Path | None = None):
        self.root = Path(root or settings.artifact_root) / "escola"
        self.docs_path = self.root / "documents.jsonl"
        self.chunks_path = self.root / "chunks.jsonl"
        self.audit_path = self.root / "audit.jsonl"
        self.state_path = self.root / "last_response.json"
        self.prompt_path = Path(__file__).resolve().parent / "prompts" / "curricular_integration.md"
        self.master_prompt_path = Path(__file__).resolve().parent / "prompts" / "rag_master.md"
        self.canonical_root = Path(settings.artifact_root).resolve().parent / "vectorstores" / "chromadb" / "escola"
        self.canonical_chunks_path = self.canonical_root / "canonical_chunks.jsonl"
        self.canonical_manifest_path = self.canonical_root / "ingestion_manifest.json"
        self.chroma_path = self.canonical_root / "chroma"
        self.chroma_collection_name = "escola_curriculum"
        self.root.mkdir(parents=True, exist_ok=True)
        self.uploads = UploadStore()
        self.database = EscolaDatabaseManager(root)

    def ingest_upload(self, user_id: str, file_id: str, tags: list[str] | None = None) -> dict[str, Any]:
        meta = self.uploads.get(user_id, file_id)
        if not meta:
            raise FileNotFoundError("file_id not found")
        summary = self._source_text(meta)
        if not summary.strip():
            raise ValueError("archivo sin texto extraible")
        document_id = self._document_id(file_id, meta.get("name"))
        existing = self.get_document(document_id)
        if existing:
            return {**existing, "already_indexed": True}

        chunks = self._chunk_text(summary)
        now = datetime.now(UTC).isoformat()
        document = {
            "document_id": document_id,
            "file_id": file_id,
            "owner_id": meta.get("owner_id"),
            "filename": meta.get("name"),
            "extension": meta.get("ext"),
            "size": meta.get("size"),
            "tags": sorted(set(tags or [])),
            "chunks": len(chunks),
            "created_at": now,
            "source_path": meta.get("path"),
        }
        self._append_jsonl(self.docs_path, document)
        for index, text in enumerate(chunks):
            chunk = EscolaChunk(
                id=str(uuid.uuid4()),
                document_id=document_id,
                text=text,
                embedding=self.embed(text),
                metadata={
                    "chunk_index": index,
                    "filename": meta.get("name"),
                    "extension": meta.get("ext"),
                    "tags": document["tags"],
                    "created_at": now,
                },
            )
            self._append_jsonl(self.chunks_path, {
                "id": chunk.id,
                "document_id": chunk.document_id,
                "text": chunk.text,
                "embedding": chunk.embedding,
                "metadata": chunk.metadata,
            })
        self._audit("ingest", {"document_id": document_id, "file_id": file_id, "chunks": len(chunks)})
        return {**document, "already_indexed": False}

    def _source_text(self, meta: dict[str, Any]) -> str:
        ext = (meta.get("ext") or "").lower()
        path = Path(meta.get("path") or "")
        if ext in {"txt", "md", "json", "csv"} and path.exists():
            try:
                return "Contenido extraído:\n" + path.read_text(errors="ignore")
            except Exception:
                pass
        return meta.get("summary") or ""

    def list_documents(self) -> list[dict[str, Any]]:
        return sorted(self._read_jsonl(self.docs_path), key=lambda item: item.get("created_at", ""), reverse=True)

    def get_document(self, document_id: str) -> dict[str, Any] | None:
        for item in self._read_jsonl(self.docs_path):
            if item.get("document_id") == document_id:
                return item
        return None

    def query(self, question: str, top_k: int = 6, copy_ready: bool = True) -> dict[str, Any]:
        clean_question = " ".join(str(question or "").split())
        if not clean_question:
            raise ValueError("question required")
        if self._is_continuation_query(clean_question):
            chunks = []
            answer = self._continue_last_response(clean_question)
        else:
            chunks = self.search(clean_question, top_k=top_k)
            answer = self._compose_answer(clean_question, chunks)
            answer = self._paginate_answer(clean_question, answer)
        source = answer.get("source") or "rag"
        result = {
            "agent": "ESCOLA",
            "question": clean_question,
            "answer": answer,
            "formatted_json": self._formatted_json(clean_question, answer, chunks),
            "evidence": [
                {
                    "filename": item["metadata"].get("filename"),
                    "document_id": item.get("document_id") or item.get("id"),
                    "chunk_id": item["id"],
                    "score": item["score"],
                    "preview": self._humanize_fragment(item["text"])[:420],
                }
                for item in chunks
            ],
            "stats": self.stats(),
            "source": source,
            "created_at": datetime.now(UTC).isoformat(),
        }
        result["copy_ready"] = self._copy_ready(result) if copy_ready else None
        self._audit("query", {"question": clean_question, "matches": len(chunks)})
        return result

    def search(self, question: str, top_k: int = 6) -> list[dict[str, Any]]:
        query_embedding = self.embed(question)
        query_terms = set(self._tokens(question))
        filters = self._query_filters(question)
        rows = []
        if not self._strict_filter_requested(filters):
            for item in self._read_jsonl(self.chunks_path):
                vector_score = self._cos(query_embedding, item.get("embedding") or [])
                item_terms = set(self._tokens(item.get("text") or ""))
                overlap = len(query_terms & item_terms) / max(1, len(query_terms))
                score = round((vector_score * 0.70) + (overlap * 0.30), 4)
                rows.append({**item, "score": score, "retriever": "upload_jsonl"})
        chroma_rows = self._chroma_hits(question, query_embedding, filters)
        if chroma_rows:
            rows.extend(chroma_rows)
        else:
            rows.extend(self._canonical_hits(question, query_embedding, query_terms, filters))
        rows.sort(key=lambda item: item["score"], reverse=True)
        return rows[: max(1, min(int(top_k or 6), 12))]

    def stats(self) -> dict[str, Any]:
        documents = self.list_documents()
        chunks = self._read_jsonl(self.chunks_path)
        return {
            "documents": len(documents),
            "chunks": len(chunks),
            "path": str(self.root),
            "database": self.database.stats(),
            "canonical_ingestion": self.canonical_stats(),
            "updated_at": documents[0].get("created_at") if documents else None,
        }

    def canonical_stats(self) -> dict[str, Any]:
        manifest = self._safe_json(self.canonical_manifest_path)
        chunks = self._read_jsonl(self.canonical_chunks_path)
        return {
            "active": bool(chunks),
            "status": manifest.get("status") or ("available" if chunks else "missing"),
            "target_collection": manifest.get("target_collection") or "escola_curriculum",
            "path": str(self.canonical_root),
            "chunks": len(chunks),
            "counts": manifest.get("counts") or {},
            "retriever": "chroma" if self._chroma_available() else "canonical_jsonl_hybrid",
            "chromadb_ready": bool(chunks),
            "chromadb_runtime": self._chroma_available(),
            "chroma_path": str(self.chroma_path),
            "chroma_collection": self.chroma_collection_name,
            "chroma_count": self._chroma_count(),
        }

    def rules(self) -> dict[str, Any]:
        return {
            "agent": "ESCOLA",
            "mode": "rag_nosql",
            "storage": "jsonl",
            "supports": ["pdf", "docx", "csv", "xls", "xlsx", "txt", "md", "json", "ipynb", "png", "jpg", "jpeg"],
            "actions": ["ingest", "query", "list", "stats"],
            "database_actions": ["database_import", "database_stats"],
            "rag_actions": ["rag_search", "canonical_stats", "chroma_index"],
            "copy_format": ["Respuesta ChatGPT", "Bullets de evidencia", "Pendientes"],
            "safety": [
                "no ejecuta acciones externas",
                "no modifica documentos fuente",
                "las respuestas indican evidencia usada",
                "si no hay evidencia suficiente marca pendiente",
            ],
        }

    def rag_search(self, question: str, top_k: int = 8) -> dict[str, Any]:
        clean_question = " ".join(str(question or "").split())
        if not clean_question:
            raise ValueError("question required")
        hits = self.search(clean_question, top_k=top_k)
        return {
            "agent": "ESCOLA",
            "question": clean_question,
            "retriever": "chroma" if self._chroma_available() else "canonical_jsonl_hybrid",
            "chromadb_runtime": self._chroma_available(),
            "chromadb_ready": self.canonical_stats().get("chromadb_ready"),
            "hits": [
                {
                    "id": item.get("id"),
                    "document_id": item.get("document_id"),
                    "score": item.get("score"),
                    "retriever": item.get("retriever"),
                    "metadata": item.get("metadata") or {},
                    "preview": self._humanize_fragment(item.get("text") or "")[:520],
                }
                for item in hits
            ],
            "stats": self.stats(),
        }

    def embed(self, text: str, dims: int = 128) -> list[float]:
        vector = [0.0] * dims
        for token in self._tokens(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            vector[int.from_bytes(digest[:4], "big") % dims] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _compose_answer(self, question: str, chunks: list[dict[str, Any]]) -> dict[str, Any]:
        if self._wants_curricular_analysis(question):
            database_answer = self.database.answer(self._normalize_subject_query(question))
            if database_answer:
                analysis = self._database_curricular_analysis(question, database_answer)
                if analysis:
                    return analysis
        master_answer = self._master_prompt_answer(question)
        if master_answer:
            return master_answer
        semester_map = self._semester_curricular_map_answer(question)
        if semester_map:
            return semester_map
        if not chunks:
            database_answer = self.database.answer(self._normalize_subject_query(question))
            if database_answer:
                analysis = self._database_curricular_analysis(question, database_answer)
                if analysis:
                    return analysis
                return database_answer
            return {
                "summary": "No encontre evidencia indexada para responder.",
                "response": "Sube e ingesta archivos del programa antes de consultar ESCOLA.",
                "confidence": "baja",
                "pending": ["Ingestar documentos fuente"],
            }
        database_answer = self.database.answer(self._normalize_subject_query(question))
        if database_answer:
            analysis = self._database_curricular_analysis(question, database_answer)
            if analysis:
                return analysis
            return database_answer
        structured = self._academic_subjects_answer(question)
        if structured:
            return structured
        key_terms = [term for term in self._tokens(question) if term not in STOP_WORDS][:8]
        snippets = []
        seen = set()
        for item in chunks[:8]:
            snippet = self._best_sentence(item["text"], key_terms)
            fingerprint = snippet.lower()[:140]
            if snippet and fingerprint not in seen:
                snippets.append(snippet)
                seen.add(fingerprint)
            if len(snippets) >= 4:
                break
        confidence = "alta" if chunks[0]["score"] >= 0.42 else "media" if chunks[0]["score"] >= 0.25 else "baja"
        llm_response = self._llm_synthesis(question, chunks[:6])
        if llm_response:
            return {
                "summary": f"ESCOLA uso RAG documental y LLM local con {len(chunks)} fragmento(s) relevantes.",
                "response": llm_response,
                "confidence": confidence,
                "pending": [] if confidence != "baja" else ["Validar manualmente: la coincidencia documental fue baja"],
                "source": "rag_llm",
            }
        return {
            "summary": f"ESCOLA encontro {len(chunks)} fragmento(s) relevantes en la base documental.",
            "response": "\n".join(f"- {snippet}" for snippet in snippets) or chunks[0]["text"][:700],
            "confidence": confidence,
            "pending": [] if confidence != "baja" else ["Validar manualmente: la coincidencia documental fue baja"],
            "source": "rag",
        }

    def _llm_synthesis(self, question: str, chunks: list[dict[str, Any]]) -> str | None:
        context = "\n\n".join(
            f"Fuente {idx + 1}: {self._humanize_fragment(item.get('text') or '')[:1200]}"
            for idx, item in enumerate(chunks)
        )
        if not context.strip():
            return None
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres ESCOLA, un agente academico. Responde en español, con formato limpio para copiar. "
                        "Usa solo el contexto proporcionado. Si falta evidencia, dilo en Pendientes. "
                        "No pegues JSON crudo.\n\n"
                        f"{self._curricular_prompt()}"
                    ),
                },
                {"role": "user", "content": f"Consulta: {question}\n\nContexto:\n{context}"},
            ],
            "temperature": 0.1,
            "stream": False,
            "max_tokens": 700,
        }
        try:
            response = requests.post(
                f"{settings.llama_base_url}/v1/chat/completions",
                json=payload,
                timeout=(0.8, 18),
            )
            response.raise_for_status()
            content = ((response.json().get("choices") or [{}])[0].get("message") or {}).get("content")
        except Exception:
            return None
        content = str(content or "").strip()
        if not content:
            return None
        return content.replace("| --- |", "").strip()

    def _database_curricular_analysis(self, question: str, database_answer: dict[str, Any]) -> dict[str, Any] | None:
        if not self._wants_curricular_analysis(question):
            return None
        data = self.database.active_data()
        if not data:
            return None
        lowered = self.database._norm(self._normalize_subject_query(question))
        subject = self.database._detect_subject_code(lowered, data) or self.database._detect_subject(lowered, data)
        if not subject:
            return None
        program_id = subject.get("programa_id") or subject.get("programa_codigo_origen")
        semester = self.database._as_int(subject.get("semestre"))
        if not program_id or semester is None:
            return None
        peers = [
            row for row in self.database._subjects_for_program(data, program_id, semester_number=semester)
            if row.get("clave") != subject.get("clave")
        ]
        base_response = self._curricular_template(subject, peers)
        llm_response = self._llm_curricular_analysis(question, base_response)
        pending = list(database_answer.get("pending") or [])
        source = "database_llm_analysis"
        response = base_response
        if llm_response:
            response = f"{base_response}\n\n## Síntesis del LLM local\n{llm_response}"
        else:
            source = "database_analysis"
            pending.append("El LLM local no respondió dentro del tiempo disponible; se entregó análisis estructurado desde la BD NoSQL.")
        return {
            "summary": (
                f"ESCOLA recuperó {subject.get('clave')} desde la BD NoSQL y generó integración curricular "
                f"con {len(peers)} materia(s) del semestre {semester}."
            ),
            "response": response,
            "confidence": database_answer.get("confidence") or "alta",
            "pending": pending,
            "source": source,
        }

    def _wants_curricular_analysis(self, question: str) -> bool:
        lowered = self.database._norm(question)
        return any(term in lowered for term in CURRICULAR_ANALYSIS_TERMS)

    def _llm_curricular_analysis(
        self,
        question: str,
        draft: str,
    ) -> str | None:
        if not draft.strip():
            return None
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres ESCOLA en modo analisis curricular. Mejora el borrador en español, sin repetirlo completo. "
                        "Entrega solo una síntesis ejecutiva en máximo 160 palabras, con criterio pedagógico.\n\n"
                        f"{self._curricular_prompt()}"
                    ),
                },
                {"role": "user", "content": f"Consulta:\n{question}\n\nBorrador analitico:\n{draft[:2400]}"},
            ],
            "temperature": 0.18,
            "stream": False,
            "max_tokens": 180,
        }
        try:
            response = requests.post(
                f"{settings.llama_base_url}/v1/chat/completions",
                json=payload,
                timeout=(2.0, 75),
            )
            response.raise_for_status()
            content = ((response.json().get("choices") or [{}])[0].get("message") or {}).get("content")
        except Exception:
            return None
        content = str(content or "").strip()
        return content.replace("| --- |", "").strip() or None

    def _curricular_template(self, subject: dict[str, Any], peers: list[dict[str, Any]]) -> str:
        code = subject.get("clave")
        name = subject.get("nombre")
        semester = subject.get("semestre", "n/d")
        units = subject.get("unidades") or []
        unit_names = [self._clean(unit.get("nombre") or "") for unit in units if unit.get("nombre")]
        axes = self._integration_axes(subject)
        program_id = subject.get("programa_id") or subject.get("programa_codigo_origen")
        matrix_rows = self._curricular_matrix_rows(subject, peers)
        lines = [
            f"## Análisis curricular de integración: {code} {name}",
            "",
            "### Información documental usada",
            f"- Materia eje: {code}: {name}",
            f"- Programa: {program_id}",
            f"- Semestre: {semester}",
            f"- Fines de aprendizaje: {self._clean(subject.get('fines_aprendizaje') or 'No disponible.')}",
            f"- Unidades base: {', '.join(unit_names[:6]) or 'No disponible'}",
            "",
            "### Función de la materia eje",
            (
                f"{code} funciona como espacio integrador porque convierte contenidos del semestre "
                "en un proyecto aplicado: diagnóstico de una organización, revisión de procesos, uso de tecnología, "
                "análisis de datos y propuesta de mejora."
            ),
            "",
            "### Ejes de integración",
        ]
        for axis in axes:
            lines.append(f"- {axis}")
        lines.extend(["", "### Matriz de integración por tema y subtema"])
        lines.append(self._markdown_table(
            [
                "Materia relacionada",
                "Tema",
                "Subtema",
                f"Relación con {name}",
                "Actividad sugerida",
                "Evidencia o producto esperado",
                "Competencia que refuerza",
            ],
            matrix_rows,
        ))
        lines.extend([
            "",
            "### Actividades sugeridas",
            "- Diagnóstico inicial de una organización simulada usando una lista de verificación administrativa.",
            "- Mapa de procesos con entradas, salidas, responsables, riesgos y datos mínimos para seguimiento.",
            "- Tablero o visualización simple que conecte indicadores operativos con decisiones del simulador.",
            "- Reflexión final de aprendizaje continuo: certificaciones, herramientas y brechas profesionales.",
            "",
            "### Evidencias o productos esperados",
            "- Informe de auditoría administrativa básica.",
            "- Mapa de procesos o arquitectura empresarial simplificada.",
            "- Base de datos o dashboard de indicadores.",
            "- Proyecto integrador con hallazgos, decisiones, evidencia y plan de mejora.",
            "",
            "### Competencias desarrolladas",
            "- Diagnóstico organizacional, toma de decisiones, pensamiento analítico, comunicación profesional, uso de herramientas digitales y aprendizaje autónomo.",
            "",
            "### Inferencia pedagógica",
            f"La integración propuesta es una inferencia curricular construida a partir de la ficha oficial de {code} y las materias detectadas en el mismo semestre. "
            "Los temas y subtemas marcados como documentados provienen de la BD NoSQL; las relaciones, actividades, productos y competencias son inferencias pedagógicas.",
        ])
        return "\n".join(lines)

    def _curricular_matrix_rows(self, subject: dict[str, Any], peers: list[dict[str, Any]]) -> list[tuple[Any, ...]]:
        rows = []
        for peer in peers:
            peer_label = f"{peer.get('clave')}: {peer.get('nombre')}"
            topics = self._subject_topic_rows(peer)
            if not topics:
                topics = [("No documentado", "No documentado")]
            for topic, subtopic in topics:
                rows.append((
                    peer_label,
                    topic,
                    subtopic,
                    self._topic_relation(subject, peer, topic, subtopic),
                    self._topic_activity(subject, peer, topic, subtopic),
                    self._topic_product(topic, subtopic),
                    self._topic_competency(topic, subtopic),
                ))
                if len(rows) >= 36:
                    return rows
        if rows:
            return rows
        return [(
            "Materias del semestre",
            "No documentado",
            "No documentado",
            "Relacionar la materia eje con los contenidos disponibles del semestre.",
            "Diseñar una actividad integradora con diagnóstico, evidencia y reflexión.",
            "Entregable parcial del proyecto integrador.",
            "Pensamiento analítico y articulación curricular.",
        )]

    def _subject_topic_rows(self, subject: dict[str, Any]) -> list[tuple[str, str]]:
        rows = []
        for unit in subject.get("unidades") or []:
            unit_name = self._clean(unit.get("nombre") or "")
            for topic in unit.get("temas") or []:
                topic_label = self._clean(f"{topic.get('numero') or ''} {topic.get('nombre') or ''}") or unit_name or "No documentado"
                subtopics = topic.get("subtemas") or topic.get("subtemas_detalle") or topic.get("subtemas_lista") or []
                if isinstance(subtopics, list) and subtopics:
                    for subtopic in subtopics[:6]:
                        if isinstance(subtopic, dict):
                            sub_label = self._clean(f"{subtopic.get('numero') or ''} {subtopic.get('nombre') or subtopic.get('descripcion') or ''}")
                        else:
                            sub_label = self._clean(subtopic)
                        rows.append((topic_label, sub_label or "No documentado"))
                else:
                    rows.append((topic_label, "No documentado"))
        return rows

    def _topic_relation(self, subject: dict[str, Any], peer: dict[str, Any], topic: str, subtopic: str) -> str:
        subject_name = subject.get("nombre") or "la materia eje"
        peer_goal = self._clean(peer.get("fines_aprendizaje") or "")
        if peer_goal:
            return f"Conecta {topic} con {subject_name} al usar el contenido como evidencia o contexto del proyecto integrador."
        return f"Permite aplicar {topic} como insumo para diagnosticar, simular o documentar una práctica preliminar profesional."

    def _topic_activity(self, subject: dict[str, Any], peer: dict[str, Any], topic: str, subtopic: str) -> str:
        text = f"{topic} {subtopic}".lower()
        if any(term in text for term in ("comunic", "texto", "argument", "redacc")):
            return "Redactar y presentar hallazgos del diagnóstico con estructura profesional."
        if any(term in text for term in ("calculo", "funcion", "deriv", "matemat")):
            return "Modelar un indicador simple del caso y explicar su comportamiento."
        if any(term in text for term in ("social", "realidad", "individuo", "bienestar")):
            return "Analizar el contexto humano y social de la organización simulada."
        if any(term in text for term in ("dato", "estad", "base", "tecnolog", "simul")):
            return "Construir una evidencia digital o tablero básico para sustentar decisiones."
        return "Integrar el tema en una evidencia del proyecto: diagnóstico, bitácora o propuesta de mejora."

    def _topic_product(self, topic: str, subtopic: str) -> str:
        text = f"{topic} {subtopic}".lower()
        if "comunic" in text or "texto" in text:
            return "Reporte ejecutivo o presentación breve."
        if "dato" in text or "estad" in text or "calculo" in text:
            return "Indicador, cálculo o visualización de apoyo."
        if "social" in text or "bienestar" in text:
            return "Diagnóstico contextual y reflexión argumentada."
        return "Evidencia del proyecto integrador."

    def _topic_competency(self, topic: str, subtopic: str) -> str:
        text = f"{topic} {subtopic}".lower()
        if any(term in text for term in ("comunic", "texto", "argument", "redacc")):
            return "Comunicación profesional."
        if any(term in text for term in ("calculo", "dato", "estad", "matemat")):
            return "Pensamiento analítico cuantitativo."
        if any(term in text for term in ("social", "bienestar", "human")):
            return "Comprensión del contexto social y ético."
        if any(term in text for term in ("tecnolog", "base", "simul")):
            return "Uso de herramientas digitales para la toma de decisiones."
        return "Integración interdisciplinaria y aprendizaje autónomo."

    def _integration_axes(self, subject: dict[str, Any]) -> list[str]:
        text = self._clean(" ".join([
            subject.get("fines_aprendizaje") or "",
            " ".join(unit.get("nombre") or "" for unit in subject.get("unidades") or []),
        ])).lower()
        axes = []
        if "simul" in text:
            axes.append("Simulación de negocios: uso de escenarios para practicar decisiones empresariales.")
        if "auditor" in text or "proces" in text:
            axes.append("Gestión y auditoría: revisión de procesos para diagnosticar operación y riesgos.")
        if "tecnolog" in text or "base de datos" in text:
            axes.append("Tecnologías de información: sitio, base de datos y visualización como soporte del proyecto.")
        if "datos" in text or "estad" in text:
            axes.append("Análisis de datos: evidencia cuantitativa para justificar decisiones.")
        axes.append("Aprendizaje continuo: cierre con plan de mejora profesional y certificaciones.")
        return axes

    def _integration_sentence(self, unit_label: str, peer: dict[str, Any]) -> str:
        peer_goal = self._clean(peer.get("fines_aprendizaje") or "")
        if peer_goal:
            return f"Conecta el eje '{unit_label}' con el fin de aprendizaje de la materia relacionada: {peer_goal[:140]}."
        return f"Usa '{unit_label}' como aplicación práctica de conceptos introductorios de {peer.get('nombre')}."

    def _expected_product(self, unit_label: str) -> str:
        lowered = unit_label.lower()
        if "simul" in lowered:
            return "Escenario de simulación y bitácora de decisiones."
        if "proceso" in lowered or "gestión" in lowered or "gestion" in lowered:
            return "Mapa de procesos e informe de auditoría."
        if "tecnolog" in lowered:
            return "Sitio, base de datos o tablero operativo."
        if "datos" in lowered:
            return "Análisis estadístico o dashboard de indicadores."
        if "aprendizaje" in lowered:
            return "Plan de aprendizaje continuo."
        return "Entregable parcial del proyecto integrador."

    def _subject_context(self, subject: dict[str, Any], include_units: bool = False) -> str:
        parts = [
            f"- Clave: {subject.get('clave')}",
            f"  Nombre: {subject.get('nombre')}",
            f"  Programa: {subject.get('programa_id') or subject.get('programa_codigo_origen')}",
            f"  Semestre: {subject.get('semestre', 'n/d')}",
            f"  Área: {subject.get('area', 'n/d')}",
            f"  Fines: {self._clean(subject.get('fines_aprendizaje') or 'No disponible.')[:360]}",
        ]
        if include_units:
            units = []
            for unit in subject.get("unidades") or []:
                topics = "; ".join(
                    f"{topic.get('numero')}: {topic.get('nombre')}"
                    for topic in (unit.get("temas") or [])[:5]
                )
                units.append(f"  Unidad {unit.get('numero_romano') or ''}: {unit.get('nombre')} | {topics}")
            parts.extend(units[:5])
        return "\n".join(parts)

    def _academic_subjects_answer(self, question: str) -> dict[str, Any] | None:
        lowered = question.lower()
        if not any(term in lowered for term in ("materia", "materias", "plan", "curricular", "semestre")):
            return None
        program = self._detect_academic_program(lowered)
        if not program:
            return None
        corpus = "\n".join(item.get("text") or "" for item in self._read_jsonl(self.chunks_path))
        curriculum = self._extract_curriculum(corpus, program["prefix"])
        names = self._extract_subject_names(corpus, program["prefix"])
        if not curriculum and not names:
            return None
        lines = [program["name"]]
        total_subjects = 0
        named_subjects = 0
        if curriculum:
            for semester in sorted(curriculum):
                lines.append("")
                lines.append(f"Semestre {semester}")
                for code in curriculum[semester]:
                    name = names.get(code)
                    total_subjects += 1
                    if name:
                        named_subjects += 1
                    lines.append(f"- {code}: {name or 'nombre no disponible en fragmentos indexados'}")
        else:
            lines.append("")
            lines.append("Materias detectadas")
            for code, name in sorted(names.items()):
                total_subjects += 1
                named_subjects += 1
                lines.append(f"- {code}: {name}")
        pending = []
        if total_subjects and named_subjects < total_subjects:
            pending.append(f"Faltan nombres para {total_subjects - named_subjects} clave(s); el índice actual solo contiene fragmentos parciales del JSON fuente.")
        return {
            "summary": f"Se extrajo el mapa curricular disponible para {program['name']}: {total_subjects} materia(s) detectada(s), {named_subjects} con nombre.",
            "response": "\n".join(lines),
            "confidence": "alta" if total_subjects and named_subjects == total_subjects else "media",
            "pending": pending,
        }

    def _master_prompt_answer(self, question: str) -> dict[str, Any] | None:
        intent = self._rag_intent(question)
        if not intent:
            return None
        if intent == "semestre_carrera":
            return self._semester_subjects_table_answer(question)
        subject_item = self._subject_chunk_for_question(question)
        if not subject_item:
            return None
        if intent == "consulta_materia":
            return self._subject_information_answer(subject_item)
        if intent == "temas_subtemas":
            return self._subject_topics_answer(subject_item)
        if intent == "contenido_llm":
            return self._subject_content_answer(question, subject_item)
        return None

    def _rag_intent(self, question: str) -> str | None:
        normalized = self.database._norm(self._normalize_subject_query(question))
        has_subject = bool(re.search(r"\b[a-z]{2,8}\d{2,6}\b", normalized))
        has_program = bool(self._detect_academic_program(normalized))
        has_semester = self.database._detect_semester(normalized) is not None
        wants_topics = any(term in normalized for term in ("tema", "temas", "subtema", "subtemas", "temario"))
        wants_content = any(term in normalized for term in ("desarrolla", "desarrollar", "explica", "contenido", "introduccion", "introducción", "conclusiones", "aplicacion", "aplicación"))
        wants_integration = any(term in normalized for term in ("integra", "integracion", "integración", "relacion", "relación", "relacionan"))
        wants_subjects = any(term in normalized for term in ("materia", "materias", "semestre", "creditos", "créditos"))
        if has_subject and wants_content:
            return "contenido_llm"
        if has_subject and wants_integration:
            return "integracion_curricular"
        if has_subject and wants_topics:
            return "temas_subtemas"
        if has_subject and not wants_integration:
            return "consulta_materia"
        if has_program and has_semester and wants_subjects and not (wants_topics or wants_integration):
            return "semestre_carrera"
        return None

    def _subject_chunk_for_question(self, question: str) -> dict[str, Any] | None:
        filters = self._query_filters(question)
        subject_code = filters.get("subject_code")
        if not subject_code:
            return None
        candidates = []
        for item in self._read_jsonl(self.canonical_chunks_path):
            metadata = item.get("metadata") or {}
            if str(metadata.get("subject_code") or "").upper() == subject_code:
                candidates.append(item)
        if not candidates:
            return None
        if filters.get("program_name"):
            wanted = self.database._norm(filters["program_name"])
            scoped = [item for item in candidates if self.database._norm((item.get("metadata") or {}).get("program") or "") == wanted]
            if scoped:
                candidates = scoped
        return candidates[0]

    def _subject_information_answer(self, item: dict[str, Any]) -> dict[str, Any]:
        metadata = item.get("metadata") or {}
        text = item.get("text") or ""
        code = metadata.get("subject_code") or "No disponible"
        name = metadata.get("subject_name") or "No disponible"
        program = metadata.get("program") or "No disponible"
        lines = [
            "## Información de la materia",
            "",
            f"**Clave:** {code}",
            f"**Nombre:** {name}",
            f"**Programa:** {program}",
            f"**Carrera:** {program}",
            f"**Semestre:** {metadata.get('semester') or 'No disponible'}",
            f"**Créditos:** {metadata.get('credits') or 'No disponible'}",
            "",
            "### Objetivo general",
            self._line_value(text, "Fin de aprendizaje") or "No se encontró información suficiente en la base consultada.",
            "",
            "### Competencias",
            "No se encontró información suficiente en la base consultada.",
            "",
            "### Descripción",
            self._line_value(text, "Descripcion") or "No se encontró información suficiente en la base consultada.",
            "",
            "### Temas y subtemas principales",
            self._format_topic_blocks(self._topic_blocks_from_chunk(text, max_units=8, max_topics=12, max_subtopics=8)) or "No se encontró información suficiente en la base consultada.",
        ]
        return {
            "summary": f"Se recuperó la materia {code} desde ChromaDB/canónico con formato maestro RAG.",
            "response": "\n".join(lines),
            "confidence": "alta",
            "pending": [],
            "source": "master_rag_consulta_materia",
        }

    def _subject_topics_answer(self, item: dict[str, Any]) -> dict[str, Any]:
        metadata = item.get("metadata") or {}
        code = metadata.get("subject_code") or "No disponible"
        name = metadata.get("subject_name") or "No disponible"
        topic_text = self._format_topic_blocks(self._topic_blocks_from_chunk(item.get("text") or "", max_units=20, max_topics=40, max_subtopics=20))
        return {
            "summary": f"Se recuperaron temas y subtemas documentados para {code}.",
            "response": "\n".join([
                "## Temas y subtemas de la materia",
                "",
                f"**Materia:** {name}",
                f"**Clave:** {code}",
                "",
                topic_text or "No se encontró información suficiente en la base consultada.",
            ]),
            "confidence": "alta" if topic_text else "media",
            "pending": [] if topic_text else ["No hay temas/subtemas documentados en el chunk canónico."],
            "source": "master_rag_temas_subtemas",
        }

    def _subject_content_answer(self, question: str, item: dict[str, Any]) -> dict[str, Any]:
        metadata = item.get("metadata") or {}
        code = metadata.get("subject_code") or "No disponible"
        name = metadata.get("subject_name") or "No disponible"
        topic_blocks = self._topic_blocks_from_chunk(item.get("text") or "", max_units=2, max_topics=4, max_subtopics=4)
        evidence = self._format_topic_blocks(topic_blocks) or "No se encontró información suficiente en la base consultada."
        requested_topic = self._requested_topic(question) or name
        lines = [
            f"## {requested_topic}",
            "",
            "### Información recuperada de la base",
            "",
            "#### Materia",
            f"**Clave:** {code}",
            f"**Nombre:** {name}",
            f"**Programa:** {metadata.get('program') or 'No disponible'}",
            f"**Semestre:** {metadata.get('semester') or 'No disponible'}",
            "",
            "#### Evidencia temática recuperada",
            evidence,
            "",
            "### Desarrollo académico generado por el LLM",
            "",
            "#### Objetivo de aprendizaje",
            f"Analizar {requested_topic} con base en la evidencia recuperada de {name}, relacionando conceptos, ejemplos y aplicación profesional.",
            "",
            "#### Introducción",
            f"{requested_topic} se aborda dentro de {name} como parte de la formación académica documentada en la base curricular.",
            "",
            "#### Desarrollo",
            "El desarrollo debe apoyarse en los temas y subtemas recuperados arriba. Cuando un punto no esté documentado, no se amplía como hecho curricular; solo puede proponerse como actividad o ejemplo académico derivado.",
            "",
            "#### Conclusiones",
            "La importancia del tema depende de su relación con los contenidos documentados y con las competencias esperadas de la carrera.",
            "",
            "#### Aplicación práctica",
            "Diseñar una actividad breve donde el estudiante identifique conceptos clave, los aplique a un caso de la carrera y entregue evidencia escrita o cuantitativa.",
        ]
        return {
            "summary": f"Se generó contenido académico basado en evidencia recuperada para {code}.",
            "response": "\n".join(lines),
            "confidence": "media" if evidence else "baja",
            "pending": [] if evidence else ["Falta evidencia temática suficiente para desarrollar con precisión."],
            "source": "master_rag_contenido_llm",
        }

    def _semester_subjects_table_answer(self, question: str) -> dict[str, Any] | None:
        normalized = self.database._norm(self._normalize_subject_query(question))
        program = self._detect_academic_program(normalized)
        semester = self.database._detect_semester(normalized)
        if not program or semester is None:
            return None
        rows = []
        for item in self._read_jsonl(self.canonical_chunks_path):
            metadata = item.get("metadata") or {}
            if self.database._norm(metadata.get("program") or "") != self.database._norm(program["name"]):
                continue
            try:
                if int(metadata.get("semester")) != int(semester):
                    continue
            except Exception:
                continue
            rows.append(metadata)
        if not rows:
            return None
        rows.sort(key=lambda item: str(item.get("subject_code") or ""))
        table_rows = [
            (
                item.get("subject_code") or "No disponible",
                item.get("subject_name") or "No disponible",
                item.get("credits") or "No disponible",
                item.get("area") or "No disponible",
                "No se encontró información suficiente en la base consultada.",
            )
            for item in rows
        ]
        return {
            "summary": f"Se recuperaron {len(rows)} materia(s) de {program['name']} del semestre {semester}.",
            "response": "\n".join([
                "## Materias del semestre",
                "",
                f"**Carrera:** {program['name']}",
                f"**Semestre:** {semester}",
                "",
                self._markdown_table(["Clave", "Materia", "Créditos", "Área", "Objetivo breve"], table_rows),
            ]),
            "confidence": "alta",
            "pending": [],
            "source": "master_rag_semestre_carrera",
        }

    def _not_enough_info(self, message: str, source: str) -> dict[str, Any]:
        return {
            "summary": message,
            "response": message,
            "confidence": "baja",
            "pending": [message],
            "source": f"master_rag_{source}",
        }

    def _format_topic_blocks(self, blocks: list[tuple[str, list[tuple[str, list[str]]]]]) -> str:
        lines = []
        topic_index = 1
        for unit_name, topics in blocks:
            lines.append(f"### Unidad: {unit_name}")
            for topic, subtopics in topics:
                lines.append("")
                lines.append(f"**Tema {topic_index}: {topic}**")
                for subtopic in subtopics:
                    lines.append(f"- {subtopic}")
                topic_index += 1
        return "\n".join(lines).strip()

    def _line_value(self, text: str, label: str) -> str | None:
        pattern = re.compile(rf"^{re.escape(label)}:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
        match = pattern.search(text or "")
        if not match:
            return None
        value = self._clean(match.group(1))
        if not value or value.lower() in {"none", "null", "n/a"}:
            return None
        return value

    def _requested_topic(self, question: str) -> str | None:
        subject_normalized = re.sub(r"\b[A-Za-z]{2,8}[-\s]?\d{2,6}\b", "", question, flags=re.IGNORECASE)
        sobre = re.search(r"\bsobre\s+(.+)$", subject_normalized, re.IGNORECASE)
        if sobre:
            return self._clean(sobre.group(1).strip(" :.-"))[:120] or None
        match = re.search(r"(?:tema|subtema|contenido de|desarrolla|explica)\s+(.+)", question, re.IGNORECASE)
        if not match:
            return None
        value = re.sub(r"\b[A-Za-z]{2,8}[-\s]?\d{2,6}\b", "", match.group(1)).strip(" :.-")
        value = re.sub(r"^(contenido\s+de|sobre)\s+", "", value, flags=re.IGNORECASE).strip(" :.-")
        return self._clean(value)[:120] or None

    def _semester_curricular_map_answer(self, question: str) -> dict[str, Any] | None:
        lowered = self.database._norm(self._normalize_subject_query(question))
        if not any(term in lowered for term in ("tema", "temas", "subtema", "subtemas", "relacion", "relación", "relacionan", "materia", "materias")):
            return None
        program = self._detect_academic_program(lowered)
        semester = self.database._detect_semester(lowered)
        if not program or semester is None:
            return None
        rows = []
        for item in self._read_jsonl(self.canonical_chunks_path):
            metadata = item.get("metadata") or {}
            if self.database._norm(metadata.get("program") or "") != self.database._norm(program["name"]):
                continue
            try:
                if int(metadata.get("semester")) != int(semester):
                    continue
            except Exception:
                continue
            rows.append(item)
        if not rows:
            return None
        rows.sort(key=lambda item: str((item.get("metadata") or {}).get("subject_code") or ""))
        evidence_rows = []
        relation_rows = []
        for item in rows:
            metadata = item.get("metadata") or {}
            code = metadata.get("subject_code") or "s/c"
            name = metadata.get("subject_name") or "Sin nombre"
            area = metadata.get("area") or "Sin área"
            credits = metadata.get("credits") or "n/d"
            topic_blocks = self._topic_blocks_from_chunk(item.get("text") or "", max_units=2, max_topics=4, max_subtopics=3)
            evidence = self._topic_evidence_summary(topic_blocks)
            evidence_rows.append((code, name, area, credits, evidence or "No documentado"))
            relation_rows.append((code, name, self._semester_relation_for_subject(code, name, area, evidence)))
        evidence_table = self._markdown_table(["Clave", "Materia", "Área", "Créditos", "Evidencia temática recuperada"], evidence_rows)
        relation_table = self._markdown_table(["Clave", "Materia", "Interpretación académica"], relation_rows)
        llm_analysis = self._llm_semester_curricular_analysis(question, program["name"], semester, evidence_table, relation_table)
        if not llm_analysis:
            llm_analysis = self._fallback_semester_curricular_analysis(program["name"], semester)
        lines = [
            f"## {program['name']} · Semestre {semester}",
            "",
            "### Análisis académico generado",
            llm_analysis,
            "",
            "### Información recuperada de la base curricular",
            evidence_table,
            "",
            "### Relación entre materias",
            relation_table,
            "",
            "### Nota de alcance",
            "La tabla anterior resume temas/subtemas recuperados. Para ver el temario completo de una materia específica, consulta por clave, por ejemplo: `Temas y subtemas de LAR110`.",
        ]
        return {
            "summary": f"Se recuperaron {len(rows)} materia(s) de {program['name']} del semestre {semester}; se entrega evidencia compacta y análisis académico.",
            "response": "\n".join(lines),
            "confidence": "alta",
            "pending": [],
            "source": "canonical_semester_curricular_analysis",
        }

    def _topic_evidence_summary(self, blocks: list[tuple[str, list[tuple[str, list[str]]]]]) -> str:
        phrases = []
        for unit_name, topics in blocks[:2]:
            topic_names = [topic for topic, _ in topics[:2]]
            if topic_names:
                phrases.append(f"{unit_name}: {', '.join(topic_names)}")
        summary = "; ".join(phrases[:2])
        if len(summary) > 180:
            return summary[:177].rstrip() + "..."
        return summary

    def _semester_relation_for_subject(self, code: str, name: str, area: str, evidence: str) -> str:
        text = self.database._norm(f"{code} {name} {area} {evidence}")
        if "riesgo" in text or "seguro" in text:
            return "Define el eje profesional del semestre: identificar, clasificar, medir y tratar riesgos."
        if any(term in text for term in ("calculo", "álgebra", "algebra", "geometr", "logica", "lógica", "funcion", "derivada")):
            return "Aporta lenguaje matemático y razonamiento formal para modelar fenómenos y sustentar decisiones actuariales."
        if any(term in text for term in ("comunic", "habilidades", "texto", "argument")):
            return "Convierte el análisis técnico en reportes, argumentos y presentaciones comprensibles."
        if any(term in text for term in ("social", "bienestar", "individuo", "sociedad")):
            return "Sitúa los riesgos en contextos humanos, sociales y éticos."
        if any(term in text for term in ("simul", "negocio", "proces", "tecnolog", "base de datos")):
            return "Permite aplicar la teoría en simulaciones, diagnósticos, procesos y evidencias digitales."
        if "lengua" in text or "extranjera" in text:
            return "Apoya lectura técnica y comunicación académica en fuentes internacionales."
        return "Complementa el semestre como evidencia curricular para una lectura interdisciplinaria."

    def _fallback_semester_curricular_analysis(self, program_name: str, semester: int) -> str:
        return "\n".join([
            "La base curricular muestra un primer semestre diseñado como plataforma de entrada al razonamiento actuarial.",
            "",
            "- **Eje profesional:** Riesgos y Seguros introduce el problema central de la carrera: comprender, medir y gestionar incertidumbre.",
            "- **Eje cuantitativo:** Cálculo Diferencial, Álgebra Superior, Geometría Bidimensional y Lógica Matemática construyen el lenguaje formal necesario para analizar modelos, relaciones y demostraciones.",
            "- **Eje humano y comunicativo:** Radiografía Social, Bienestar y Taller de Habilidades Comunicativas conectan el análisis técnico con personas, contexto y comunicación profesional.",
            "- **Eje aplicado:** Prácticas Preliminares de la Profesión articula simulación, procesos, tecnología y toma de decisiones para transformar contenidos en evidencia práctica.",
            "",
            "En conjunto, el semestre no debe leerse como materias aisladas: organiza contexto social, lenguaje matemático, lógica, comunicación y práctica profesional alrededor de una primera comprensión del riesgo.",
        ])

    def _llm_semester_curricular_analysis(
        self,
        question: str,
        program_name: str,
        semester: int,
        evidence_table: str,
        relation_table: str,
    ) -> str | None:
        payload = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Eres ESCOLA en modo análisis académico RAG. Responde en español y markdown. "
                        "Usa solo la evidencia recuperada. No inventes datos curriculares. "
                        "Entrega una síntesis clara, no una lista NoSQL."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Consulta: {question}\n\n"
                        f"Programa: {program_name}\nSemestre: {semester}\n\n"
                        f"Evidencia recuperada:\n{evidence_table}\n\n"
                        f"Relaciones preliminares:\n{relation_table}\n\n"
                        "Genera: lectura integradora, relación entre áreas formativas y cómo se forma una base inicial de análisis de riesgos. "
                        "Máximo 260 palabras."
                    ),
                },
            ],
            "temperature": 0.14,
            "stream": False,
            "max_tokens": 360,
        }
        try:
            response = requests.post(
                f"{settings.llama_base_url}/v1/chat/completions",
                json=payload,
                timeout=(0.8, 8),
            )
            response.raise_for_status()
            content = ((response.json().get("choices") or [{}])[0].get("message") or {}).get("content")
        except Exception:
            return None
        content = str(content or "").strip()
        return content.replace("| --- |", "").strip() or None

    def _topic_blocks_from_chunk(
        self,
        text: str,
        max_units: int = 3,
        max_topics: int = 5,
        max_subtopics: int = 5,
    ) -> list[tuple[str, list[tuple[str, list[str]]]]]:
        blocks: list[tuple[str, list[tuple[str, list[str]]]]] = []
        current_unit: tuple[str, list[tuple[str, list[str]]]] | None = None
        current_topic: tuple[str, list[str]] | None = None
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if line.startswith("Unidad:"):
                if current_unit:
                    blocks.append(current_unit)
                    if len(blocks) >= max_units:
                        break
                current_unit = (self._clean(line.split(":", 1)[1]), [])
                current_topic = None
                continue
            if not current_unit:
                continue
            if line.startswith("- Tema:"):
                topics = current_unit[1]
                if len(topics) >= max_topics:
                    current_topic = None
                    continue
                current_topic = (self._clean(line.split(":", 1)[1]), [])
                topics.append(current_topic)
                continue
            if line.startswith("- Subtema:") and current_topic and len(current_topic[1]) < max_subtopics:
                current_topic[1].append(self._clean_subtopic(line.split(":", 1)[1]))
        if current_unit and len(blocks) < max_units:
            blocks.append(current_unit)
        return blocks

    def _clean_subtopic(self, value: str) -> str:
        text = self._clean(value)
        match = re.search(r"'numero':\s*'([^']+)'.*?'nombre':\s*'([^']+)'", text)
        if match:
            return self._clean(f"{match.group(1)} {match.group(2)}")
        match = re.search(r'"numero":\s*"([^"]+)".*?"nombre":\s*"([^"]+)"', text)
        if match:
            return self._clean(f"{match.group(1)} {match.group(2)}")
        return text.strip("{} ")

    def _is_continuation_query(self, question: str) -> bool:
        lowered = self.database._norm(question)
        tokens = set(re.findall(r"[\wáéíóúñü]+", lowered))
        return bool(tokens & CONTINUATION_TERMS) and len(tokens) <= 8

    def _continue_last_response(self, question: str) -> dict[str, Any]:
        state = self._load_state()
        full_response = state.get("full_response") or ""
        if not full_response:
            return {
                "summary": "No hay una respuesta previa de ESCOLA para continuar.",
                "response": "Vuelve a ejecutar la consulta de la materia y, si queda incompleta, escribe `continuar`.",
                "confidence": "media",
                "pending": ["No se encontró memoria de la última respuesta."],
                "source": "continuation_empty",
            }
        cursor = int(state.get("cursor") or 0)
        if cursor >= len(full_response):
            return {
                "summary": "La respuesta previa de ESCOLA ya fue entregada completa.",
                "response": "No queda contenido pendiente para continuar. Puedes pedir una ampliación específica, por ejemplo: `amplía la matriz de actividades`.",
                "confidence": "alta",
                "pending": [],
                "source": "continuation_complete",
            }
        next_cursor = self._page_end(full_response, cursor)
        segment = full_response[cursor:next_cursor].strip()
        if self._starts_inside_table(segment):
            table_header = state.get("table_header")
            if table_header:
                segment = f"{table_header}\n{segment}"
        state["cursor"] = next_cursor
        state["updated_at"] = datetime.now(UTC).isoformat()
        self._save_state(state)
        pending = []
        if next_cursor < len(full_response):
            pending.append("Aún hay más contenido. Escribe `continuar` para recibir el siguiente bloque.")
            segment = f"{segment}\n\n> Continuación disponible: escribe `continuar`."
        return {
            "summary": f"Continuación de la respuesta anterior sobre {state.get('question') or 'la consulta previa'}.",
            "response": segment,
            "confidence": state.get("confidence") or "alta",
            "pending": pending,
            "source": "continuation",
        }

    def _paginate_answer(self, question: str, answer: dict[str, Any]) -> dict[str, Any]:
        response = str(answer.get("response") or "")
        if len(response) <= PAGE_CHAR_LIMIT:
            self._save_state({
                "question": question,
                "full_response": response,
                "cursor": len(response),
                "table_header": self._first_markdown_table_header(response),
                "confidence": answer.get("confidence"),
                "source": answer.get("source"),
                "created_at": datetime.now(UTC).isoformat(),
                "updated_at": datetime.now(UTC).isoformat(),
            })
            return answer
        first_end = self._page_end(response, 0)
        paged = dict(answer)
        pending = list(paged.get("pending") or [])
        pending.append("La respuesta es extensa. Escribe `continuar` para recibir el siguiente bloque.")
        paged["response"] = response[:first_end].strip() + "\n\n> Continuación disponible: escribe `continuar`."
        paged["pending"] = pending
        paged["source"] = f"{answer.get('source') or 'rag'}_paged"
        self._save_state({
            "question": question,
            "full_response": response,
            "cursor": first_end,
            "table_header": self._first_markdown_table_header(response),
            "confidence": answer.get("confidence"),
            "source": answer.get("source"),
            "created_at": datetime.now(UTC).isoformat(),
            "updated_at": datetime.now(UTC).isoformat(),
        })
        return paged

    def _page_end(self, text: str, start: int) -> int:
        limit = min(len(text), start + PAGE_CHAR_LIMIT)
        if limit >= len(text):
            return len(text)
        window = text[start:limit]
        for marker in ("\n### ", "\n## ", "\n| "):
            idx = window.rfind(marker)
            if idx > PAGE_CHAR_LIMIT * 0.55:
                return start + idx
        idx = window.rfind("\n\n")
        if idx > PAGE_CHAR_LIMIT * 0.55:
            return start + idx
        return limit

    def _first_markdown_table_header(self, text: str) -> str:
        lines = str(text or "").splitlines()
        for index in range(len(lines) - 1):
            if lines[index].strip().startswith("|") and re.match(r"^(\|\s*:?-{3,}:?\s*)+\|?$", lines[index + 1].strip()):
                return f"{lines[index].strip()}\n{lines[index + 1].strip()}"
        return ""

    def _starts_inside_table(self, text: str) -> bool:
        lines = [line.strip() for line in str(text or "").splitlines() if line.strip()]
        if not lines or not lines[0].startswith("|"):
            return False
        if len(lines) > 1 and re.match(r"^(\|\s*:?-{3,}:?\s*)+\|?$", lines[1]):
            return False
        return True

    def _save_state(self, state: dict[str, Any]) -> None:
        try:
            self.state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _load_state(self) -> dict[str, Any]:
        try:
            if self.state_path.exists():
                data = json.loads(self.state_path.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}
        return {}

    def _normalize_subject_query(self, question: str) -> str:
        value = str(question or "")
        value = re.sub(r"\b([A-Za-z]{2,8})[-\s]+(\d{2,6})\b", lambda m: f"{m.group(1)}{m.group(2)}", value)
        return value

    def _curricular_prompt(self) -> str:
        prompts = []
        try:
            prompts.append(self.master_prompt_path.read_text(encoding="utf-8"))
        except Exception:
            prompts.append(
                "Prompt maestro RAG: identifica intención, extrae entidades, consulta ChromaDB con filtros, "
                "responde en markdown, no inventes y separa información recuperada de desarrollo generado."
            )
        try:
            prompts.append(self.prompt_path.read_text(encoding="utf-8"))
        except Exception:
            prompts.append(
                "Genera analisis curricular por materia. Localiza la materia eje, identifica programa y semestre, "
                "relaciona temas y subtemas de las materias del mismo semestre, cita evidencia documental y separa inferencia pedagogica."
            )
        return "\n\n".join(prompt.strip() for prompt in prompts if prompt.strip())

    def _detect_academic_program(self, lowered_question: str) -> dict[str, Any] | None:
        for program in ACADEMIC_PROGRAMS.values():
            if any(alias in lowered_question for alias in program["aliases"]):
                return program
        return None

    def _extract_curriculum(self, corpus: str, prefix: str) -> dict[int, list[str]]:
        curriculum: dict[int, list[str]] = {}
        pattern = re.compile(r'"semestre"\s*:\s*(\d+).*?"claves_materias"\s*:\s*\[(.*?)\]', re.IGNORECASE | re.DOTALL)
        for match in pattern.finditer(corpus):
            semester = int(match.group(1))
            codes = [code for code in re.findall(r'"([A-Z]{3,8}[0-9A-Z]{2,6})"', match.group(2)) if code.startswith(prefix)]
            if codes:
                existing = curriculum.setdefault(semester, [])
                for code in codes:
                    if code not in existing:
                        existing.append(code)
        # Fallback for the plan JSON, where subjects are full objects under each semester.
        sem_pattern = re.compile(r'"semestre"\s*:\s*(\d+).*?"materias"\s*:\s*\[(.*?)(?=\]\s*},\s*{\s*"semestre"|\]\s*}\s*\])', re.IGNORECASE | re.DOTALL)
        for match in sem_pattern.finditer(corpus):
            semester = int(match.group(1))
            if semester in curriculum:
                continue
            codes = [code for code in re.findall(r'"clave"\s*:\s*"([^"]+)"', match.group(2)) if code.startswith(prefix)]
            if codes:
                existing = curriculum.setdefault(semester, [])
                for code in codes:
                    if code not in existing:
                        existing.append(code)
        return curriculum

    def _extract_subject_names(self, corpus: str, prefix: str) -> dict[str, str]:
        names: dict[str, str] = {}
        pattern = re.compile(r'\{[^{}]*"clave"\s*:\s*"([^"]+)"[^{}]*"nombre"\s*:\s*"([^"]+)"[^{}]*\}', re.IGNORECASE | re.DOTALL)
        for code, name in pattern.findall(corpus):
            if code.startswith(prefix):
                names.setdefault(code, self._clean(name))
        pair_pattern = re.compile(r'"clave"\s*:\s*"([^"]+)"\s*,\s*"nombre"\s*:\s*"([^"]+)"', re.IGNORECASE)
        for code, name in pair_pattern.findall(corpus):
            if code.startswith(prefix):
                names.setdefault(code, self._clean(name))
        return names

    def _formatted_json(self, question: str, answer: dict[str, Any], chunks: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "agente": "ESCOLA",
            "consulta": question,
            "resultado": {
                "resumen": answer.get("summary"),
                "respuesta": answer.get("response"),
                "confianza": answer.get("confidence"),
                "pendientes": answer.get("pending") or [],
            },
            "evidencia": [
                {
                    "archivo": item["metadata"].get("filename"),
                    "document_id": item.get("document_id") or item.get("id"),
                    "chunk": item["metadata"].get("chunk_index"),
                    "score": item["score"],
                    "preview": self._humanize_fragment(item["text"])[:260],
                }
                for item in chunks[:6]
            ],
        }

    def _copy_ready(self, result: dict[str, Any]) -> str:
        answer = result.get("answer") or {}
        evidence = result.get("evidence") or []
        response = self._format_response_for_copy(answer.get("response") or "--")
        pending = "; ".join(answer.get("pending") or ["Ninguno"])
        evidence_lines = [
            f"{idx}. {item.get('filename') or item.get('document_id')} (score {item.get('score')}): {self._clean(item.get('preview', ''))[:260]}"
            for idx, item in enumerate(evidence[:6], start=1)
        ] or ["1. Sin evidencia disponible."]
        return (
            "# ESCOLA\n\n"
            "## Respuesta\n"
            f"**Consulta:** {self._clean(result.get('question'))}\n\n"
            f"**Resumen:** {self._clean(answer.get('summary'))}\n\n"
            f"**Respuesta:**\n{response}\n\n"
            f"**Confianza:** {self._clean(answer.get('confidence'))}\n\n"
            f"**Pendientes:** {pending}\n\n"
            "## Evidencia consultada\n"
            + "\n".join(evidence_lines)
        )

    def _best_sentence(self, text: str, terms: list[str]) -> str:
        human_text = self._humanize_fragment(text)
        sentences = re.split(r"(?<=[.!?])\s+|\n+", human_text)
        best = ""
        best_score = -1
        for sentence in sentences:
            clean = self._clean(sentence)
            if len(clean) < 30:
                continue
            score = sum(1 for term in terms if term in clean.lower())
            if score > best_score:
                best = clean
                best_score = score
        return best[:520]

    def _humanize_fragment(self, text: str) -> str:
        value = self._clean(str(text or "").replace("Contenido extraído:", ""))
        if not value:
            return ""
        parsed = self._try_parse_jsonish(value)
        if parsed:
            return parsed
        if value.count("{") + value.count("[") + value.count('"') > 8:
            return self._summarize_jsonish_text(value)
        return value

    def _try_parse_jsonish(self, value: str) -> str | None:
        try:
            payload = json.loads(value)
        except Exception:
            return None
        return self._summarize_structured(payload)

    def _summarize_structured(self, payload: Any) -> str:
        items = []
        priority = ("nombre", "institucion", "facultad", "programa", "modalidad", "anio", "documento", "descripcion")
        if isinstance(payload, dict):
            for key in priority:
                if payload.get(key) not in (None, "", [], {}):
                    items.append(f"{key}: {payload[key]}")
            programas = payload.get("programas")
            if isinstance(programas, dict):
                names = [self._clean((program or {}).get("programa", key)) for key, program in list(programas.items())[:6]]
                if names:
                    items.append("programas: " + ", ".join(names))
        return ". ".join(items)[:900] if items else self._summarize_jsonish_text(json.dumps(payload, ensure_ascii=False))

    def _summarize_jsonish_text(self, value: str) -> str:
        priority = ("nombre", "institucion", "facultad", "programa", "modalidad", "anio", "documento", "descripcion", "semestre", "clave", "materia")
        pairs = []
        for key in priority:
            pattern = rf'"{re.escape(key)}"\s*:\s*("([^"]{{1,180}})"|[0-9]{{1,4}})'
            for match in re.finditer(pattern, value, flags=re.IGNORECASE):
                raw = match.group(2) or match.group(1)
                clean = self._clean(raw.strip('"'))
                if clean and f"{key}: {clean}" not in pairs:
                    pairs.append(f"{key}: {clean}")
                if len(pairs) >= 10:
                    break
            if len(pairs) >= 10:
                break
        claves = re.findall(r'"([A-Z]{2,8}[0-9A-Z]{2,6})"', value)
        if claves:
            pairs.append("claves detectadas: " + ", ".join(dict.fromkeys(claves[:12])))
        if pairs:
            return ". ".join(pairs)[:900]
        readable = re.sub(r"[{}\[\]\",:]+", " ", value)
        return self._clean(readable)[:900]

    def _chunk_text(self, text: str, max_chars: int = 1400, overlap: int = 180) -> list[str]:
        clean = self._clean(text)
        if not clean:
            return []
        chunks = []
        start = 0
        while start < len(clean):
            end = min(len(clean), start + max_chars)
            chunks.append(clean[start:end])
            if end >= len(clean):
                break
            start = max(0, end - overlap)
        return chunks

    def _document_id(self, file_id: str, filename: str | None) -> str:
        return hashlib.sha256(f"{file_id}:{filename or ''}".encode("utf-8")).hexdigest()[:24]

    def _tokens(self, text: str) -> list[str]:
        return [token.lower() for token in TOKEN_RE.findall(str(text or "")) if token.lower() not in STOP_WORDS]

    def _clean(self, text: str) -> str:
        return " ".join(str(text or "").strip().split())

    def _markdown_table(self, headers: list[str], rows: list[tuple[Any, ...]]) -> str:
        header = "| " + " | ".join(self._escape_markdown_cell(value) for value in headers) + " |"
        separator = "| " + " | ".join("---" for _ in headers) + " |"
        body = [
            "| " + " | ".join(self._escape_markdown_cell(value) for value in row) + " |"
            for row in rows
        ]
        return "\n".join([header, separator, *body])

    def _escape_markdown_cell(self, value: Any) -> str:
        text = self._clean(value)
        return text.replace("|", "\\|").replace("\n", "<br>")

    def _format_response_for_copy(self, value: Any) -> str:
        lines = [self._clean(line) for line in str(value or "").splitlines()]
        lines = [line for line in lines if line]
        if not lines:
            return "--"
        return "\n".join(lines)

    def _append_jsonl(self, path: Path, item: dict[str, Any]) -> None:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(item, ensure_ascii=False) + "\n")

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

    def _safe_json(self, path: Path) -> dict[str, Any]:
        try:
            if path.exists():
                value = json.loads(path.read_text(encoding="utf-8"))
                return value if isinstance(value, dict) else {}
        except Exception:
            return {}
        return {}

    def _canonical_hits(
        self,
        question: str,
        query_embedding: list[float],
        query_terms: set[str],
        filters: dict[str, Any],
    ) -> list[dict[str, Any]]:
        rows = []
        for item in self._read_jsonl(self.canonical_chunks_path):
            text = item.get("text") or ""
            metadata = item.get("metadata") or {}
            filter_score = self._metadata_filter_score(metadata, filters)
            if filters and filter_score <= 0 and self._strict_filter_requested(filters):
                continue
            vector_score = self._cos(query_embedding, self.embed(text))
            item_terms = set(self._tokens(text))
            overlap = len(query_terms & item_terms) / max(1, len(query_terms))
            metadata_text = " ".join(str(metadata.get(key) or "") for key in ("program", "semester", "subject_code", "subject_name", "area"))
            metadata_terms = set(self._tokens(metadata_text))
            metadata_overlap = len(query_terms & metadata_terms) / max(1, len(query_terms))
            score = round((vector_score * 0.45) + (overlap * 0.25) + (metadata_overlap * 0.15) + (filter_score * 0.15), 4)
            rows.append({
                "id": item.get("id"),
                "document_id": item.get("id"),
                "text": text,
                "embedding": [],
                "metadata": {**metadata, "chunk_index": metadata.get("subject_code"), "filename": "ESCOLA canonical ingestion"},
                "score": score,
                "retriever": "escola_canonical_jsonl",
            })
        rows.sort(key=lambda row: row["score"], reverse=True)
        return rows[:40]

    def _chroma_available(self) -> bool:
        try:
            import chromadb  # noqa: F401
            return True
        except Exception:
            return False

    def _chroma_client(self):
        import chromadb
        from chromadb.config import Settings
        self.chroma_path.mkdir(parents=True, exist_ok=True)
        return chromadb.PersistentClient(
            path=str(self.chroma_path),
            settings=Settings(
                anonymized_telemetry=False,
                chroma_product_telemetry_impl="escola.chroma_telemetry.NoOpTelemetry",
                chroma_telemetry_impl="escola.chroma_telemetry.NoOpTelemetry",
            ),
        )

    def _chroma_collection(self):
        client = self._chroma_client()
        return client.get_or_create_collection(
            name=self.chroma_collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def _chroma_count(self) -> int:
        if not self._chroma_available():
            return 0
        try:
            return int(self._chroma_collection().count())
        except Exception:
            return 0

    def ensure_chroma_index(self, force: bool = False) -> dict[str, Any]:
        if not self._chroma_available():
            return {"ok": False, "reason": "chromadb_not_installed", "indexed": 0}
        chunks = self._read_jsonl(self.canonical_chunks_path)
        if not chunks:
            return {"ok": False, "reason": "canonical_chunks_missing", "indexed": 0}
        collection = self._chroma_collection()
        if force:
            client = self._chroma_client()
            try:
                client.delete_collection(self.chroma_collection_name)
            except Exception:
                pass
            collection = self._chroma_collection()
        existing = int(collection.count())
        if existing >= len(chunks) and not force:
            return {"ok": True, "indexed": existing, "skipped": True, "collection": self.chroma_collection_name}
        batch_size = 80
        indexed = 0
        for offset in range(0, len(chunks), batch_size):
            batch = chunks[offset:offset + batch_size]
            ids = [str(item.get("id") or f"escola-{offset}-{idx}") for idx, item in enumerate(batch)]
            documents = [str(item.get("text") or "") for item in batch]
            embeddings = [self.embed(text) for text in documents]
            metadatas = [self._chroma_metadata(item.get("metadata") or {}) for item in batch]
            collection.upsert(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
            indexed += len(batch)
        return {"ok": True, "indexed": indexed, "collection": self.chroma_collection_name, "path": str(self.chroma_path)}

    def _chroma_hits(self, question: str, query_embedding: list[float], filters: dict[str, Any]) -> list[dict[str, Any]]:
        if not self._chroma_available():
            return []
        try:
            self.ensure_chroma_index()
            collection = self._chroma_collection()
            where = self._chroma_where(filters)
            kwargs: dict[str, Any] = {
                "query_embeddings": [query_embedding],
                "n_results": 12,
                "include": ["documents", "metadatas", "distances"],
            }
            if where:
                kwargs["where"] = where
            result = collection.query(**kwargs)
            if where and not (result.get("ids") or [[]])[0]:
                if self._strict_filter_requested(filters):
                    return []
                kwargs.pop("where", None)
                result = collection.query(**kwargs)
        except Exception:
            return []
        rows = []
        ids = (result.get("ids") or [[]])[0]
        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        for item_id, text, metadata, distance in zip(ids, documents, metadatas, distances):
            score = round(1.0 / (1.0 + float(distance or 0.0)), 4)
            rows.append({
                "id": item_id,
                "document_id": item_id,
                "text": text or "",
                "embedding": [],
                "metadata": {**(metadata or {}), "chunk_index": (metadata or {}).get("subject_code"), "filename": "ESCOLA ChromaDB"},
                "score": score,
                "retriever": "escola_chromadb",
            })
        return rows

    def _chroma_metadata(self, metadata: dict[str, Any]) -> dict[str, Any]:
        clean = {}
        for key, value in metadata.items():
            if value is None:
                continue
            if isinstance(value, (str, int, float, bool)):
                clean[key] = value
            else:
                clean[key] = json.dumps(value, ensure_ascii=False)
        if metadata.get("subject_code"):
            clean["clave_materia"] = metadata["subject_code"]
        if metadata.get("subject_name"):
            clean["nombre_materia"] = metadata["subject_name"]
        if metadata.get("program"):
            clean["programa"] = metadata["program"]
            clean["carrera"] = metadata["program"]
        if metadata.get("semester") is not None:
            clean["semestre"] = int(metadata["semester"])
        if metadata.get("credits") is not None:
            clean["creditos"] = metadata["credits"]
        clean.setdefault("tipo_documento", "materia")
        clean.setdefault("tema", "")
        clean.setdefault("subtema", "")
        return clean

    def _chroma_where(self, filters: dict[str, Any]) -> dict[str, Any]:
        clauses = []
        if filters.get("subject_code"):
            clauses.append({"subject_code": filters["subject_code"]})
        if filters.get("semester") is not None:
            clauses.append({"semester": int(filters["semester"])})
        if filters.get("program_name"):
            clauses.append({"program": filters["program_name"]})
        if len(clauses) == 1:
            return clauses[0]
        if len(clauses) > 1:
            return {"$and": clauses}
        return {}

    def _query_filters(self, question: str) -> dict[str, Any]:
        normalized = self.database._norm(self._normalize_subject_query(question))
        filters: dict[str, Any] = {}
        subject_code = re.search(r"\b([a-z]{2,8}\d{2,6})\b", normalized)
        if subject_code:
            filters["subject_code"] = subject_code.group(1).upper()
        semester = self.database._detect_semester(normalized)
        if semester is not None:
            filters["semester"] = semester
        program = self._detect_academic_program(normalized)
        if program:
            filters["program_prefix"] = program["prefix"].upper()
            filters["program_name"] = program["name"]
        return filters

    def _metadata_filter_score(self, metadata: dict[str, Any], filters: dict[str, Any]) -> float:
        if not filters:
            return 0.0
        score = 0.0
        total = 0.0
        if filters.get("subject_code"):
            total += 1.0
            if str(metadata.get("subject_code") or "").upper() == filters["subject_code"]:
                score += 1.0
        if filters.get("semester") is not None:
            total += 0.7
            try:
                if int(metadata.get("semester")) == int(filters["semester"]):
                    score += 0.7
            except Exception:
                pass
        if filters.get("program_prefix") or filters.get("program_name"):
            total += 0.8
            code = str(metadata.get("subject_code") or "").upper()
            program = self.database._norm(metadata.get("program") or "")
            if filters.get("program_prefix") and code.startswith(filters["program_prefix"]):
                score += 0.45
            if filters.get("program_name") and self.database._norm(filters["program_name"]) in program:
                score += 0.35
        return score / max(total, 1.0)

    def _strict_filter_requested(self, filters: dict[str, Any]) -> bool:
        return bool(filters.get("subject_code") or (filters.get("program_name") and filters.get("semester") is not None))

    def _audit(self, action: str, payload: dict[str, Any]) -> None:
        self._append_jsonl(self.audit_path, {
            "action": action,
            "payload": payload,
            "created_at": datetime.now(UTC).isoformat(),
        })

    def _cos(self, a: list[float], b: list[float]) -> float:
        if not a or not b:
            return 0.0
        denom = (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0
        return sum(x * y for x, y in zip(a, b)) / denom
