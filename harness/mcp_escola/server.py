from __future__ import annotations

from fastmcp import FastMCP

from .service import (
    buscar_evidencia_curricular,
    consultar_escola_fast,
    consultar_escola_rag,
    estadisticas_escola,
    importar_bd_escola,
    reglas_escola,
    reindexar_chroma_escola,
)


mcp = FastMCP("MCP ESCOLA RAG Server")


@mcp.tool
def consultar_escola_fast_tool(question: str, top_k: int = 6) -> dict:
    """Consulta rápida ESCOLA: BD NoSQL primero, evidencia RAG compacta después."""
    return consultar_escola_fast(question, top_k=top_k)


@mcp.tool
def consultar_escola_rag_tool(question: str, top_k: int = 6) -> dict:
    """Consulta ESCOLA usando su RAG propio y BD NoSQL académica."""
    return consultar_escola_rag(question, top_k=top_k, copy_ready=True)


@mcp.tool
def buscar_evidencia_curricular_tool(question: str, top_k: int = 8) -> dict:
    """Busca evidencia curricular en Chroma/canonical JSONL/documentos ESCOLA."""
    return buscar_evidencia_curricular(question, top_k=top_k)


@mcp.tool
def estadisticas_escola_tool() -> dict:
    """Devuelve estado del RAG, BD NoSQL, chunks, Chroma y reglas ESCOLA."""
    return estadisticas_escola()


@mcp.tool
def reglas_escola_tool() -> dict:
    """Devuelve reglas operativas y política de evidencia de ESCOLA."""
    return reglas_escola()


@mcp.tool
def importar_bd_escola_tool(path: str, name: str | None = None) -> dict:
    """Importa una BD NoSQL académica para ESCOLA desde una ruta del servidor."""
    return importar_bd_escola(path, name=name)


@mcp.tool
def reindexar_chroma_escola_tool(force: bool = False) -> dict:
    """Indexa o reindexa el corpus canónico ESCOLA en ChromaDB si está disponible."""
    return reindexar_chroma_escola(force=force)


@mcp.resource("escola://stats")
def escola_stats_resource() -> dict:
    return estadisticas_escola()


@mcp.resource("escola://rules")
def escola_rules_resource() -> dict:
    return reglas_escola()


@mcp.prompt
def prompt_escola_rag(question: str) -> str:
    return f"""
Actúa como MCP ESCOLA.
1. Usa consultar_escola_rag_tool con la pregunta: {question}
2. Separa evidencia documental/BD de inferencia pedagógica.
3. Incluye pendientes si falta evidencia.
4. No inventes materias, claves, créditos ni unidades.
"""


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8002)
