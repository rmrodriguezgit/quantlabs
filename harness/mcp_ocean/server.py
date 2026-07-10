from __future__ import annotations
from fastmcp import FastMCP
from .service import ocean_chat, ocean_health, ocean_route

mcp = FastMCP("MCP OCEAN Server")

@mcp.tool
def ocean_chat_tool(message: str, agent: str = "auto", max_tokens: int = 160) -> dict:
    """Ejecuta agentes cognitivos OCEAN con LLM local."""
    return ocean_chat(message, agent=agent, max_tokens=max_tokens)

@mcp.tool
def ocean_route_tool(message: str) -> dict:
    """Clasifica el mensaje hacia un agente OCEAN."""
    return ocean_route(message)

@mcp.tool
def ocean_health_tool() -> dict:
    """Estado de OCEAN y agentes disponibles."""
    return ocean_health()

@mcp.resource("ocean://agents")
def ocean_agents_resource() -> dict:
    return ocean_health()

if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8003)
