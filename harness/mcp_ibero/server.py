from __future__ import annotations

from fastmcp import FastMCP

from .service import ibero_ingest_path, ibero_query, ibero_rules, ibero_search, ibero_stats


mcp = FastMCP("MCP IBERO Server")


@mcp.tool
def ibero_query_tool(question: str, top_k: int = 6) -> dict:
    """Consulta el RAG privado de MCP IBERO."""
    return ibero_query(question, top_k=top_k)


@mcp.tool
def ibero_search_tool(question: str, top_k: int = 6) -> list[dict]:
    """Recupera evidencia privada de IBERO."""
    return ibero_search(question, top_k=top_k)


@mcp.tool
def ibero_ingest_path_tool(path: str, name: str | None = None, force: bool = False) -> dict:
    """Admin: ingesta documentos IBERO desde ruta del servidor."""
    return ibero_ingest_path(path, name=name, force=force)


@mcp.tool
def ibero_stats_tool() -> dict:
    return ibero_stats()


@mcp.tool
def ibero_rules_tool() -> dict:
    return ibero_rules()


@mcp.resource("ibero://stats")
def stats_resource() -> dict:
    return ibero_stats()


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8006)
