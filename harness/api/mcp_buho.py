from __future__ import annotations
from time import perf_counter
from flask import Blueprint, jsonify, request
from api.auth import require_auth
from mcp_private_rag import context_block, rag_stats, save_uploads
from mcp_buho.service import buho_ingest_path, buho_query, buho_rules, buho_stats, buho_verify_citations
mcp_buho_bp=Blueprint("mcp_buho", __name__)
def met(start,r):
    text=str((r.get("answer") or {}).get("response") or r); return {"elapsed_ms": int((perf_counter()-start)*1000), "tokens": max(1,len(text)//4), "model":"buho_legal_rag"}
@mcp_buho_bp.get("/health")
@require_auth({"admin","teacher","trader"})
def health(): return jsonify({"ok": True, "service":"mcp-buho", "mcp_port":8005, "uploaded_rag": rag_stats("mcp_buho"), "private_rag":"buho_legal", "stats": buho_stats()})
@mcp_buho_bp.get("/tools")
@require_auth({"admin","teacher","trader"})
def tools(): return jsonify({"tools":["buho_query","buho_verify_citations","buho_stats","buho_rules","buho_ingest_path"], "resources":["buho://stats"], "rag":"buho_legal", "private_rag":"buho_legal"})
@mcp_buho_bp.post("/query")
@require_auth({"admin","teacher","trader"})
def query():
    start=perf_counter(); d=request.get_json(silent=True) or {}; question=str(d.get("question") or d.get("query") or ""); ctx=context_block("mcp_buho", question, top_k=4); question=(question+"\n\n"+ctx).strip() if ctx else question; r=buho_query(question, top_k=int(d.get("top_k") or 6))
    return jsonify({"answer": (r.get("answer") or {}).get("response") or "", "result": r, "metrics": met(start,r)})
@mcp_buho_bp.post("/citations/verify")
@require_auth({"admin","teacher","trader"})
def citations():
    d=request.get_json(silent=True) or {}; c=d.get("citations") or []; c=[c] if isinstance(c,str) else c; return jsonify({"result": buho_verify_citations(c)})
@mcp_buho_bp.get("/rules")
@require_auth({"admin","teacher","trader"})
def rules(): return jsonify({"result": buho_rules()})
@mcp_buho_bp.post("/ingest")
@require_auth({"admin"})
def ingest():
    d=request.get_json(force=True); return jsonify({"result": buho_ingest_path(d.get("path") or "", name=d.get("name"), force=bool(d.get("force")))})


@mcp_buho_bp.post("/rag/upload")
@require_auth({"admin", "teacher", "trader"})
def rag_upload():
    files = request.files.getlist("file")
    if not files:
        return jsonify({"error": "No se recibieron archivos."}), 400
    result = save_uploads("mcp_buho", files)
    native = []
    for item in result.get("files", []):
        try:
            native.append(buho_ingest_path(item.get("path") or "", name=item.get("name"), force=False))
        except Exception as exc:
            native.append({"warning": str(exc), "path": item.get("path")})
    result["native_ingest"] = native
    return jsonify({"result": result})
