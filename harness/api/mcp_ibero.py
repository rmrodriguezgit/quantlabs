from __future__ import annotations

from time import perf_counter

from flask import Blueprint, jsonify, request

from api.auth import require_auth
from mcp_private_rag import context_block, rag_stats, save_uploads
from mcp_ibero.service import ibero_ingest_path, ibero_query, ibero_rules, ibero_search, ibero_stats


mcp_ibero_bp = Blueprint("mcp_ibero", __name__)


def _metrics(start: float, result: dict) -> dict:
    text = str((result.get("answer") or {}).get("response") or result)
    return {"elapsed_ms": int((perf_counter() - start) * 1000), "tokens": max(1, len(text) // 4), "model": "ibero_private_rag"}


@mcp_ibero_bp.get("/health")
@require_auth({"admin", "teacher", "trader"})
def health():
    stats = ibero_stats()
    return jsonify({"ok": True, "service": "mcp-ibero", "mcp_port": 8006, "uploaded_rag": rag_stats("mcp_ibero"), "private_rag": "ibero_private_rag", "stats": stats})


@mcp_ibero_bp.get("/tools")
@require_auth({"admin", "teacher", "trader"})
def tools():
    return jsonify({
        "tools": ["ibero_query", "ibero_search", "ibero_stats", "ibero_rules", "ibero_ingest_path"],
        "resources": ["ibero://stats"],
        "private_rag": "ibero_private_rag",
        "rag": "ibero_private_rag",
    })


@mcp_ibero_bp.post("/query")
@require_auth({"admin", "teacher", "trader"})
def query():
    start = perf_counter()
    data = request.get_json(silent=True) or {}
    try:
        question = str(data.get("question") or data.get("query") or data.get("message") or "")
        ctx = context_block("mcp_ibero", question, top_k=4)
        if ctx:
            question = f"{question}\n\n{ctx}"
        result = ibero_query(question, top_k=int(data.get("top_k") or 6))
    except (FileNotFoundError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    return jsonify({"answer": (result.get("answer") or {}).get("response") or "", "result": result, "metrics": _metrics(start, result)})


@mcp_ibero_bp.post("/search")
@require_auth({"admin", "teacher", "trader"})
def search():
    data = request.get_json(silent=True) or {}
    return jsonify({"result": ibero_search(str(data.get("question") or data.get("query") or ""), top_k=int(data.get("top_k") or 6))})


@mcp_ibero_bp.get("/stats")
@require_auth({"admin", "teacher", "trader"})
def stats():
    return jsonify({"result": ibero_stats()})


@mcp_ibero_bp.get("/rules")
@require_auth({"admin", "teacher", "trader"})
def rules():
    return jsonify({"result": ibero_rules()})


@mcp_ibero_bp.post("/ingest")
@require_auth({"admin"})
def ingest():
    data = request.get_json(force=True)
    try:
        return jsonify({"result": ibero_ingest_path(data.get("path") or "", name=data.get("name"), force=bool(data.get("force")))})
    except (FileNotFoundError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400


@mcp_ibero_bp.post("/rag/upload")
@require_auth({"admin", "teacher", "trader"})
def rag_upload():
    files = request.files.getlist("file")
    if not files:
        return jsonify({"error": "No se recibieron archivos."}), 400
    result = save_uploads("mcp_ibero", files)
    native = []
    for item in result.get("files", []):
        try:
            native.append(ibero_ingest_path(item.get("path") or "", name=item.get("name"), force=False))
        except Exception as exc:
            native.append({"warning": str(exc), "path": item.get("path")})
    result["native_ingest"] = native
    return jsonify({"result": result})
