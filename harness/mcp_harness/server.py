from __future__ import annotations

from fastmcp import FastMCP

from .service import (
    harness_agent_run,
    harness_agents,
    harness_catalog,
    harness_chat,
    harness_ecc_inventory,
    harness_ecc_item,
    harness_mcp_inventory,
    harness_status,
    harness_tools,
)


mcp = FastMCP("MCP Harness Server")


@mcp.tool
def harness_status_tool() -> dict:
    return harness_status()


@mcp.tool
def harness_catalog_tool() -> dict:
    return harness_catalog()


@mcp.tool
def harness_mcp_inventory_tool(role: str = "admin") -> dict:
    """Inventario MCP integrado de Harness, Agent Catalog, tools y ECC."""
    return harness_mcp_inventory(role=role)


@mcp.tool
def harness_agents_tool(role: str = "admin", limit: int = 250) -> dict:
    """Lista agentes Harness, módulos MCP y agentes ECC disponibles."""
    return harness_agents(role=role, limit=limit)


@mcp.tool
def harness_tools_tool(role: str = "admin") -> dict:
    """Lista tools Harness, visibilidad por rol y tools MCP."""
    return harness_tools(role=role)


@mcp.tool
def harness_ecc_inventory_tool(kind: str | None = None, query: str | None = None, limit: int = 50) -> dict:
    """Consulta skills, agentes, reglas, comandos, hooks y workflows ECC."""
    return harness_ecc_inventory(kind=kind, query=query, limit=limit)


@mcp.tool
def harness_ecc_item_tool(item_id: str) -> dict:
    """Obtiene detalle de un elemento ECC por id o nombre."""
    return harness_ecc_item(item_id)


@mcp.tool
def harness_agent_run_tool(message: str, agent: str = "planner", role: str = "admin", user_id: str = "mcp-harness") -> dict:
    """Ejecuta una consulta corta contra un agente Harness."""
    return harness_agent_run(message, agent=agent, role=role, user_id=user_id)


@mcp.tool
def harness_chat_tool(message: str, agent: str = "planner") -> dict:
    """Compatibilidad: ejecuta chat corto contra QuantLabs Harness."""
    return harness_chat(message, agent=agent)


@mcp.resource("harness://status")
def status_resource() -> dict:
    return harness_status()


@mcp.resource("harness://catalog")
def catalog_resource() -> dict:
    return harness_catalog()


@mcp.resource("harness://inventory")
def inventory_resource() -> dict:
    return harness_mcp_inventory()


@mcp.resource("harness://agents")
def agents_resource() -> dict:
    return harness_agents()


@mcp.resource("harness://tools")
def tools_resource() -> dict:
    return harness_tools()


@mcp.resource("harness://ecc")
def ecc_resource() -> dict:
    return harness_ecc_inventory(limit=200)


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8004)
