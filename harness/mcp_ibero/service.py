from __future__ import annotations

import json
import math
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

from config import settings


ROOT = Path(settings.artifact_root) / "mcp_ibero"
DOCS = ROOT / "documents.jsonl"
PRIVATE_RAG = "ibero_private_rag"


def _ensure() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    DOCS.touch(exist_ok=True)


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ0-9]{3,}", (text or "").lower())


def _chunks(text: str, size: int = 900, overlap: int = 120) -> list[str]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    if not clean:
        return []
    out: list[str] = []
    start = 0
    while start < len(clean):
        out.append(clean[start:start + size])
        start += max(1, size - overlap)
    return out


def _read_docs() -> list[dict[str, Any]]:
    _ensure()
    docs = []
    for line in DOCS.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                docs.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return docs


def _write_docs(docs: list[dict[str, Any]]) -> None:
    _ensure()
    DOCS.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in docs) + ("\n" if docs else ""), encoding="utf-8")


def ibero_stats() -> dict[str, Any]:
    docs = _read_docs()
    sources = sorted({d.get("source", "manual") for d in docs})
    return {
        "service": "mcp-ibero",
        "private_rag": PRIVATE_RAG,
        "document_count": len(sources),
        "chunks": len(docs),
        "storage": str(DOCS),
        "sources": sources[:20],
        "rag_status": "ready" if docs else "empty",
    }


def ibero_rules() -> dict[str, Any]:
    return {
        "private_rag": PRIVATE_RAG,
        "policy": [
            "IBERO no inventa documentos: si no hay evidencia ingestada, lo declara.",
            "Toda respuesta separa evidencia recuperada de inferencia.",
            "El corpus se mantiene en almacenamiento privado del servidor QuantLabs.",
        ],
    }


def ibero_ingest_path(path: str, name: str | None = None, force: bool = False) -> dict[str, Any]:
    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"No existe la ruta: {path}")
    existing = [] if force else _read_docs()
    source_name = name or source.name
    files = [source] if source.is_file() else [p for p in source.rglob("*") if p.is_file() and p.suffix.lower() in {".txt", ".md", ".csv", ".json"}]
    added = 0
    for file in files:
        text = file.read_text(encoding="utf-8", errors="ignore")
        for i, chunk in enumerate(_chunks(text)):
            existing.append({"id": f"{source_name}:{file.name}:{i}", "source": source_name, "path": str(file), "chunk": chunk, "tokens": _tokens(chunk)})
            added += 1
    _write_docs(existing)
    return {"ok": True, "private_rag": PRIVATE_RAG, "added_chunks": added, "stats": ibero_stats()}


def _score(query_terms: Counter[str], doc: dict[str, Any]) -> float:
    terms = Counter(doc.get("tokens") or _tokens(doc.get("chunk", "")))
    if not query_terms or not terms:
        return 0.0
    dot = sum(query_terms[t] * terms.get(t, 0) for t in query_terms)
    qn = math.sqrt(sum(v * v for v in query_terms.values()))
    dn = math.sqrt(sum(v * v for v in terms.values()))
    return dot / (qn * dn) if qn and dn else 0.0


def ibero_search(question: str, top_k: int = 6) -> list[dict[str, Any]]:
    q = Counter(_tokens(question))
    ranked = sorted(((_score(q, d), d) for d in _read_docs()), key=lambda x: x[0], reverse=True)
    hits = []
    for score, doc in ranked[: max(1, top_k)]:
        if score <= 0:
            continue
        hits.append({"score": round(score, 4), "source": doc.get("source"), "path": doc.get("path"), "preview": doc.get("chunk", "")[:700]})
    return hits


def ibero_query(question: str, top_k: int = 6) -> dict[str, Any]:
    started = time.perf_counter()
    if not (question or "").strip():
        raise ValueError("La pregunta no puede estar vacía.")
    hits = ibero_search(question, top_k=top_k)
    if not hits:
        answer = (
            "MCP IBERO está instalado con RAG privado, pero todavía no hay evidencia suficiente ingestada para responder esa consulta.\n\n"
            "Siguiente paso: ingesta documentos IBERO con ibero_ingest_path y vuelve a consultar. No voy a inventar contenido institucional sin corpus privado."
        )
    else:
        evidence = "\n".join(f"- {h['source']}: {h['preview']}" for h in hits[:4])
        answer = (
            "Respuesta IBERO basada en evidencia privada recuperada.\n\n"
            f"Evidencia:\n{evidence}\n\n"
            "Inferencia: usa estos fragmentos como base y valida cualquier decisión académica, legal o institucional contra la fuente original."
        )
    return {"answer": {"response": answer}, "hits": hits, "stats": ibero_stats(), "elapsed_ms": int((time.perf_counter() - started) * 1000)}
