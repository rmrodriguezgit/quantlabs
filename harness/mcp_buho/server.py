from __future__ import annotations
from fastmcp import FastMCP
from .service import buho_ingest_path, buho_query, buho_rules, buho_stats, buho_verify_citations
mcp=FastMCP("MCP BUHO Legal Server")
@mcp.tool
def buho_query_tool(question: str, top_k: int = 6) -> dict:
    """Consulta BUHO Legal RAG privado."""
    return buho_query(question, top_k=top_k)
@mcp.tool
def buho_verify_citations_tool(citations: list[str]) -> dict:
    """Verifica citas contra el corpus legal privado."""
    return buho_verify_citations(citations)
@mcp.tool
def buho_stats_tool() -> dict: return buho_stats()
@mcp.tool
def buho_rules_tool() -> dict: return buho_rules()
@mcp.tool
def buho_ingest_path_tool(path: str, name: str | None = None, force: bool = False) -> dict:
    """Admin: ingesta documentos legales desde ruta del servidor."""
    return buho_ingest_path(path, name=name, force=force)
@mcp.resource("buho://stats")
def stats_resource() -> dict: return buho_stats()
if __name__=="__main__": mcp.run(transport="http", host="127.0.0.1", port=8005)
