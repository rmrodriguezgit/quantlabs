from __future__ import annotations
from flask import Blueprint, jsonify, request
from api.auth import require_auth
from mcp_private_rag import context_block, rag_stats, save_uploads
from mcp_ocean.service import ocean_chat, ocean_health, ocean_route

mcp_ocean_bp=Blueprint("mcp_ocean", __name__)
def metrics(r): 
    text=str(r.get("response") or r); usage=r.get("usage") or {}
    return {"elapsed_ms": r.get("elapsed_ms",0), "tokens": usage.get("total_tokens") or max(1,len(text)//4), "model": r.get("model") or "local_llm"}
@mcp_ocean_bp.get("/health")
@require_auth({"admin","teacher","trader"})
def health(): return jsonify({"ok": True, **ocean_health(), "mcp_port":8003, "uploaded_rag": rag_stats("mcp_ocean"), "private_rag":"ocean_cognitive_context", "rag_status":"local_llm_buffered_context"})
@mcp_ocean_bp.get("/tools")
@require_auth({"admin","teacher","trader"})
def tools(): return jsonify({"tools":["ocean_chat","ocean_route","ocean_health"], "resources":["ocean://agents"], "agents": ocean_health()["agents"], "private_rag":"ocean_cognitive_context", "rag":"ocean_cognitive_context"})
@mcp_ocean_bp.post("/query")
@require_auth({"admin","teacher","trader"})
def query():
    d=request.get_json(silent=True) or {}; msg=str(d.get("message") or d.get("question") or "")
    ctx=context_block("mcp_ocean", msg, top_k=4); msg=(msg+"\n\n"+ctx).strip() if ctx else msg
    r=ocean_chat(msg, agent=str(d.get("agent") or d.get("mode") or "auto"), max_tokens=int(d.get("max_tokens") or 160))
    return jsonify({"answer": r.get("response") or "", "result": r, "metrics": metrics(r)})
@mcp_ocean_bp.post("/route")
@require_auth({"admin","teacher","trader"})
def route():
    d=request.get_json(silent=True) or {}; return jsonify({"result": ocean_route(str(d.get("message") or d.get("question") or ""))})


@mcp_ocean_bp.post("/rag/upload")
@require_auth({"admin", "teacher", "trader"})
def rag_upload():
    files = request.files.getlist("file")
    if not files:
        return jsonify({"error": "No se recibieron archivos."}), 400
    result = save_uploads("mcp_ocean", files)
    return jsonify({"result": result})
