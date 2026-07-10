from __future__ import annotations

from typing import Any

from escola import EscolaSupervisor


def supervisor() -> EscolaSupervisor:
    return EscolaSupervisor()


def consultar_escola_rag(question: str, top_k: int = 6, copy_ready: bool = True) -> dict[str, Any]:
    return supervisor().query(question, top_k=top_k, copy_ready=copy_ready)


def buscar_evidencia_curricular(question: str, top_k: int = 8) -> dict[str, Any]:
    return supervisor().rag_search(question, top_k=top_k)


def estadisticas_escola() -> dict[str, Any]:
    sup = supervisor()
    stats = sup.stats()
    stats["rules"] = sup.rules()
    return stats


def reglas_escola() -> dict[str, Any]:
    return supervisor().rules()


def importar_bd_escola(path: str, name: str | None = None) -> dict[str, Any]:
    return supervisor().database.import_file(path, name=name)


def reindexar_chroma_escola(force: bool = False) -> dict[str, Any]:
    return supervisor().ensure_chroma_index(force=force)



def consultar_escola_fast(question: str, top_k: int = 6) -> dict[str, Any]:
    sup = supervisor()
    clean = " ".join(str(question or "").split())
    if not clean:
        raise ValueError("question required")
    db_answer = sup.database.answer(clean)
    evidence = sup.rag_search(clean, top_k=min(top_k, 5))
    if db_answer:
        answer = db_answer
        source = db_answer.get("source") or "database"
    else:
        hits = evidence.get("hits") or []
        lines = ["## Evidencia curricular recuperada", ""]
        for item in hits[:5]:
            meta = item.get("metadata") or {}
            label = meta.get("subject_code") or meta.get("filename") or item.get("document_id") or "ESCOLA"
            lines.append(f"- {label}: {item.get('preview') or ''}")
        if not hits:
            lines.append("No encontré evidencia suficiente para responder con seguridad.")
        answer = {
            "summary": "Consulta rápida MCP ESCOLA sobre evidencia curricular.",
            "response": "\n".join(lines),
            "confidence": "media" if hits else "baja",
            "pending": [] if hits else ["Consultar con más contexto o usar modo profundo."],
            "source": evidence.get("retriever") or "rag_search",
        }
        source = answer["source"]
    compact_evidence = [
        {
            "filename": (item.get("metadata") or {}).get("filename"),
            "document_id": item.get("document_id"),
            "score": item.get("score"),
            "retriever": item.get("retriever"),
            "preview": item.get("preview"),
        }
        for item in (evidence.get("hits") or [])[:5]
    ]
    return {
        "agent": "ESCOLA",
        "mode": "mcp_fast",
        "question": clean,
        "answer": answer,
        "evidence": compact_evidence,
        "stats": {
            "database": sup.database.stats(),
            "canonical_ingestion": sup.canonical_stats(),
        },
        "source": source,
    }
