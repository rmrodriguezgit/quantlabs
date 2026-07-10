from __future__ import annotations

from typing import Any

import psutil

from agents.registry import AgentRegistry
from agent_catalog.service import (
    AgentCatalogService,
    ECC_CAPABILITIES,
    ECC_INVENTORY,
    ECC_INVENTORY_AGENTS,
    ECC_WORKFLOW_AGENTS,
)
from config import settings
from orchestrator.engine import HarnessEngine
from runtime.profiles import detect_compute_profile
from tools.registry import ToolRegistry


MCP_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "harness_status",
        "description": "Estado operativo de QuantLabs Harness, compute, agentes registrados y tools visibles por rol.",
        "input_schema": {"type": "object", "properties": {"role": {"type": "string", "default": "admin"}}},
    },
    {
        "name": "harness_catalog",
        "description": "Catálogo compacto de agentes y tools visibles del runtime Harness.",
        "input_schema": {"type": "object", "properties": {"role": {"type": "string", "default": "admin"}}},
    },
    {
        "name": "harness_mcp_inventory",
        "description": "Inventario MCP integrado: agentes, tools, recursos, prompts y conteos ECC.",
        "input_schema": {"type": "object", "properties": {"role": {"type": "string", "default": "admin"}}},
    },
    {
        "name": "harness_agents",
        "description": "Lista todos los agentes, módulos MCP y agentes ECC disponibles en Agent Catalog.",
        "input_schema": {"type": "object", "properties": {"role": {"type": "string", "default": "admin"}, "limit": {"type": "integer", "default": 250}}},
    },
    {
        "name": "harness_tools",
        "description": "Lista tools del Harness runtime con permisos por rol y relación con MCP.",
        "input_schema": {"type": "object", "properties": {"role": {"type": "string", "default": "admin"}}},
    },
    {
        "name": "harness_ecc_inventory",
        "description": "Consulta skills, agents, rules, commands y hooks de ECC desde el inventario real.",
        "input_schema": {
            "type": "object",
            "properties": {
                "kind": {"type": "string", "enum": ["skill", "agent", "rule", "command", "hook", "workflow"]},
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 50},
            },
        },
    },
    {
        "name": "harness_ecc_item",
        "description": "Obtiene el detalle de un elemento ECC por id, nombre o id de catálogo.",
        "input_schema": {"type": "object", "properties": {"item_id": {"type": "string"}}},
    },
    {
        "name": "harness_agent_run",
        "description": "Ejecuta una consulta corta contra un agente Harness con el motor local.",
        "input_schema": {
            "type": "object",
            "required": ["message"],
            "properties": {
                "message": {"type": "string"},
                "agent": {"type": "string", "default": "planner"},
                "role": {"type": "string", "default": "admin"},
                "user_id": {"type": "string", "default": "mcp-harness"},
            },
        },
    },
]

MCP_RESOURCES = [
    "harness://status",
    "harness://catalog",
    "harness://inventory",
    "harness://agents",
    "harness://tools",
    "harness://ecc",
]

MCP_PROMPTS = [
    {
        "name": "harness_ecc_workflow",
        "description": "Aplica un workflow ECC con evidencia, riesgos, criterios de éxito y siguiente acción.",
    },
    {
        "name": "harness_agent_handoff",
        "description": "Prepara handoff entre agentes Harness con contexto, límites, tools y validación.",
    },
]


def _tool_registry() -> ToolRegistry:
    return ToolRegistry()


def _catalog_service() -> AgentCatalogService:
    return AgentCatalogService()


def _visible_tool_rows(role: str = "admin") -> list[dict[str, Any]]:
    registry = _tool_registry()
    visible = set(registry.visible_tools(role))
    rows = []
    for name in sorted(registry.tools):
        tool = registry.tools[name]
        rows.append(
            {
                "id": name,
                "name": name,
                "type": "harness_tool",
                "description": getattr(tool, "description", "") or f"Tool Harness {name}.",
                "visible": name in visible,
                "roles": sorted(role_name for role_name, names in registry.allowed_by_role.items() if name in names),
                "mcp_name": f"harness_tool_{name}",
            }
        )
    return rows


def _compact_agent(agent: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "id",
        "name",
        "module",
        "domain",
        "type",
        "risk",
        "summary",
        "tools",
        "tools_available",
        "route",
        "rag",
        "workflow_id",
        "ecc_kind",
        "ecc_name",
        "ecc_source",
        "backing_agent",
        "registered",
    ]
    return {key: agent.get(key) for key in keys if key in agent and agent.get(key) not in (None, "")}


def _ecc_categories() -> dict[str, list[dict[str, Any]]]:
    return ECC_INVENTORY.get("categories") or {}


def _matches(item: dict[str, Any], query: str) -> bool:
    if not query:
        return True
    text = " ".join(str(item.get(key, "")) for key in ("id", "name", "title", "source", "summary")).lower()
    return query.lower() in text


def harness_status(role: str = "admin") -> dict[str, Any]:
    tools = _tool_registry()
    agents = AgentRegistry().list()
    return {
        "service": "mcp-harness",
        "standard": "MCP",
        "system": {
            "cpu_percent": psutil.cpu_percent(),
            "ram_percent": psutil.virtual_memory().percent,
            "compute": detect_compute_profile(),
        },
        "agents": agents,
        "tools": tools.visible_tools(role),
        "model": settings.llama_base_url,
        "mcp": {"tools": len(MCP_TOOL_DEFINITIONS), "resources": len(MCP_RESOURCES), "prompts": len(MCP_PROMPTS)},
        "ecc_counts": ECC_CAPABILITIES.get("counts") or {},
    }


def harness_catalog(role: str = "admin") -> dict[str, Any]:
    tools = _tool_registry()
    return {
        "agents": AgentRegistry().list(),
        "tools": tools.visible_tools(role),
        "roles": sorted(tools.allowed_by_role),
        "mcp_tools": MCP_TOOL_DEFINITIONS,
        "resources": MCP_RESOURCES,
    }


def harness_mcp_inventory(role: str = "admin") -> dict[str, Any]:
    catalog = _catalog_service().list_agents()
    tool_rows = _visible_tool_rows(role)
    ecc_categories = _ecc_categories()
    return {
        "service": "mcp-harness",
        "standard": "MCP",
        "model": settings.llama_base_url,
        "mcp_tools": MCP_TOOL_DEFINITIONS,
        "resources": MCP_RESOURCES,
        "prompts": MCP_PROMPTS,
        "agents": [_compact_agent(agent) for agent in catalog],
        "tools": tool_rows,
        "ecc": {
            "source": ECC_CAPABILITIES.get("source"),
            "counts": ECC_CAPABILITIES.get("counts") or {},
            "observed_counts": ECC_CAPABILITIES.get("observed_counts") or {},
            "inventory_note": ECC_CAPABILITIES.get("inventory_note"),
            "workflows": ECC_CAPABILITIES.get("workflows") or [],
            "categories": {kind: len(items) for kind, items in ecc_categories.items()},
        },
        "counts": {
            "agents": len(catalog),
            "runtime_agents": len(AgentRegistry().list()),
            "runtime_tools": len(tool_rows),
            "visible_tools": sum(1 for tool in tool_rows if tool["visible"]),
            "ecc_inventory_agents": len(ECC_INVENTORY_AGENTS),
            "ecc_workflows": len(ECC_WORKFLOW_AGENTS),
        },
    }


def harness_agents(role: str = "admin", limit: int = 250) -> dict[str, Any]:
    del role
    rows = [_compact_agent(agent) for agent in _catalog_service().list_agents()]
    return {"agents": rows[: max(1, int(limit or 250))], "count": len(rows)}


def harness_tools(role: str = "admin") -> dict[str, Any]:
    rows = _visible_tool_rows(role)
    return {
        "tools": rows,
        "visible": [row["id"] for row in rows if row["visible"]],
        "count": len(rows),
        "visible_count": sum(1 for row in rows if row["visible"]),
        "roles": sorted(_tool_registry().allowed_by_role),
        "mcp_tools": MCP_TOOL_DEFINITIONS,
    }


def harness_ecc_inventory(kind: str | None = None, query: str | None = None, limit: int = 50) -> dict[str, Any]:
    categories = _ecc_categories()
    query_text = (query or "").strip()
    limit_int = max(1, min(int(limit or 50), 500))
    rows: list[dict[str, Any]] = []
    if kind == "workflow":
        for item in ECC_CAPABILITIES.get("workflows") or []:
            row = {**item, "kind": "workflow", "type": "ecc_workflow"}
            if _matches(row, query_text):
                rows.append(row)
    else:
        selected = [kind] if kind else sorted(categories)
        for selected_kind in selected:
            for item in categories.get(selected_kind, []):
                row = {**item, "kind": selected_kind, "type": f"ecc_{selected_kind}"}
                if _matches(row, query_text):
                    rows.append(row)
    return {
        "items": rows[:limit_int],
        "count": len(rows),
        "returned": min(len(rows), limit_int),
        "kind": kind or "all",
        "query": query_text,
        "counts": ECC_CAPABILITIES.get("counts") or {},
        "observed_counts": ECC_CAPABILITIES.get("observed_counts") or {},
    }


def harness_ecc_item(item_id: str) -> dict[str, Any]:
    target = (item_id or "").strip().lower()
    if not target:
        raise KeyError("empty item_id")
    for agent_id, agent in {**ECC_WORKFLOW_AGENTS, **ECC_INVENTORY_AGENTS}.items():
        values = {agent_id, str(agent.get("workflow_id") or ""), str(agent.get("ecc_name") or ""), str(agent.get("name") or "")}
        if target in {value.lower() for value in values if value}:
            return {"id": agent_id, **agent}
    for kind, items in _ecc_categories().items():
        for item in items:
            values = {str(item.get("id") or ""), str(item.get("name") or ""), str(item.get("title") or "")}
            if target in {value.lower() for value in values if value}:
                return {"kind": kind, "type": f"ecc_{kind}", **item}
    raise KeyError(item_id)


def harness_agent_run(message: str, agent: str = "planner", role: str = "admin", user_id: str = "mcp-harness") -> dict[str, Any]:
    return harness_chat(message, agent=agent, role=role, user_id=user_id)


def harness_chat(message: str, agent: str = "planner", role: str = "admin", user_id: str = "mcp-harness") -> dict[str, Any]:
    engine = HarnessEngine()
    return engine.chat("mcp-harness", message, agent or "planner", user_id, role)
