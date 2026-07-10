from __future__ import annotations

from time import perf_counter

from flask import Blueprint, jsonify, request

from api.auth import require_auth
from mcp_private_rag import context_block, rag_stats, save_uploads
from mcp_escola.service import (
    buscar_evidencia_curricular,
    consultar_escola_fast,
    consultar_escola_rag,
    estadisticas_escola,
    importar_bd_escola,
    reglas_escola,
    reindexar_chroma_escola,
)


mcp_escola_bp = Blueprint("mcp_escola", __name__)


def _metrics(started: float, payload: dict) -> dict:
    text = str(payload.get("copy_ready") or (payload.get("answer") or {}).get("response") or payload)
    return {
        "elapsed_ms": int((perf_counter() - started) * 1000),
        "tokens": max(1, len(text) // 4),
        "model": "escola_rag_nosql",
        "token_source": "estimate",
    }


@mcp_escola_bp.get("/health")
@require_auth({"admin", "teacher", "trader"})
def health():
    stats = estadisticas_escola()
    return jsonify({
        "ok": True,
        "service": "mcp-escola",
        "llm": "rag-native",
        "transport": "harness-api",
        "mcp_port": 8002,
        "private_rag": "escola_curriculum",
        "uploaded_rag": rag_stats("mcp_escola"),
        "rag": stats.get("canonical_ingestion") or {},
        "database": (stats.get("database") or {}).get("active", False),
    })


@mcp_escola_bp.get("/tools")
@require_auth({"admin", "teacher", "trader"})
def tools():
    return jsonify({
        "tools": [
            {"name": "consultar_escola_fast", "description": "Consulta rápida: BD NoSQL primero, evidencia RAG compacta después."},
            {"name": "consultar_escola_rag", "description": "Consulta profunda ESCOLA usando BD NoSQL, RAG documental y corpus canónico."},
            {"name": "buscar_evidencia_curricular", "description": "Devuelve hits RAG con metadata curricular y scores."},
            {"name": "estadisticas_escola", "description": "Estado de documentos, chunks, BD NoSQL, Chroma y colección escola_curriculum."},
            {"name": "reglas_escola", "description": "Política de evidencia y seguridad de ESCOLA."},
            {"name": "importar_bd_escola", "description": "Admin: importa BD NoSQL académica desde ruta del servidor."},
            {"name": "reindexar_chroma_escola", "description": "Admin: reindexa corpus canónico en ChromaDB si está disponible."},
        ],
        "resources": ["escola://stats", "escola://rules"],
        "prompts": ["prompt_escola_rag"],
        "rag": "escola_curriculum",
        "private_rag": "escola_curriculum",
    })


@mcp_escola_bp.post("/query")
@require_auth({"admin", "teacher", "trader"})
def query():
    started = perf_counter()
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or data.get("query") or "")
    ctx = context_block("mcp_escola", question, top_k=4)
    if ctx:
        question = f"{question}\n\n{ctx}"
    top_k = int(data.get("top_k") or 6)
    deep = bool(data.get("deep"))
    try:
        if deep:
            result = consultar_escola_rag(question, top_k=top_k, copy_ready=False)
        else:
            result = consultar_escola_fast(question, top_k=top_k)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    answer = (result.get("answer") or {}).get("response") or result.get("copy_ready") or ""
    return jsonify({"result": result, "answer": answer, "metrics": _metrics(started, result)})


@mcp_escola_bp.post("/evidence")
@require_auth({"admin", "teacher", "trader"})
def evidence():
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or data.get("query") or "")
    ctx = context_block("mcp_escola", question, top_k=4)
    if ctx:
        question = f"{question}\n\n{ctx}"
    top_k = int(data.get("top_k") or 8)
    try:
        return jsonify({"result": buscar_evidencia_curricular(question, top_k=top_k)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@mcp_escola_bp.get("/stats")
@require_auth({"admin", "teacher", "trader"})
def stats():
    return jsonify({"result": estadisticas_escola()})


@mcp_escola_bp.get("/rules")
@require_auth({"admin", "teacher", "trader"})
def rules():
    return jsonify({"result": reglas_escola()})


@mcp_escola_bp.post("/database/import")
@require_auth({"admin"})
def database_import():
    data = request.get_json(force=True)
    try:
        return jsonify({"result": importar_bd_escola(data.get("path") or "", name=data.get("name"))})
    except (FileNotFoundError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400


@mcp_escola_bp.post("/rag/index")
@require_auth({"admin"})
def rag_index():
    data = request.get_json(silent=True) or {}
    return jsonify({"result": reindexar_chroma_escola(force=bool(data.get("force")))})


@mcp_escola_bp.post("/rag/upload")
@require_auth({"admin", "teacher", "trader"})
def rag_upload():
    files = request.files.getlist("file")
    if not files:
        return jsonify({"error": "No se recibieron archivos."}), 400
    result = save_uploads("mcp_escola", files)
    return jsonify({"result": result})
