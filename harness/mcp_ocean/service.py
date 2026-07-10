from __future__ import annotations

import time
from typing import Any

from api import ocean


def ocean_health() -> dict[str, Any]:
    return {
        "service": "mcp-ocean",
        "agents": ocean.AGENT_META,
        "providers": ocean.PROVIDERS,
        "local_llm": True,
    }


def ocean_route(message: str) -> dict[str, Any]:
    agent, source = ocean._route_by_rules(message)
    return {"agent_type": agent, "route_source": source, "agent": ocean.AGENT_META[agent]}


def ocean_chat(message: str, agent: str = "auto", max_tokens: int = 160) -> dict[str, Any]:
    started = time.perf_counter()
    force = str(agent or "auto").upper()
    if force in ocean.AGENT_PROMPTS:
        agent_type, route_source = force, "manual"
    else:
        agent_type, route_source = ocean._route_by_rules(message)
    prompt = ocean.AGENT_PROMPTS[agent_type] + "\n\nRestriccion MCP OCEAN: respuesta compacta, verificable y accionable."
    max_tokens = max(48, min(int(max_tokens or 160), 180))
    completion = ocean.buffered_ocean_completion("local", prompt, message, "", "", temperature=0.35, max_tokens=max_tokens, buffered=True)
    usage = completion.get("usage") or {}
    return {
        "agent_type": agent_type,
        "agent": ocean.AGENT_META[agent_type],
        "route_source": route_source,
        "response": completion.get("content") or "",
        "model": completion.get("model") or "local_llm",
        "usage": usage,
        "elapsed_ms": int((time.perf_counter() - started) * 1000),
    }
