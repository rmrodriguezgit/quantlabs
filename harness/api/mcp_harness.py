from __future__ import annotations

from time import perf_counter

from flask import Blueprint, jsonify, request

from api.auth import require_auth
from mcp_harness.service import (
    MCP_PROMPTS,
    MCP_RESOURCES,
    MCP_TOOL_DEFINITIONS,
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
from mcp_private_rag import context_block, rag_stats, save_uploads
from tools.registry import ToolRegistry


mcp_harness_bp = Blueprint("mcp_harness", __name__)
OPERATIONAL_MODES = {
    "status",
    "auto",
    "catalog",
    "inventory",
    "mcp",
    "agents",
    "agent",
    "tools",
    "tool",
    "ecc",
    "skills",
    "skill",
    "hooks",
    "hook",
    "commands",
    "command",
    "rules",
    "rule",
    "workflow",
    "workflows",
}
AGENT_ALIASES = {
    "polymarket": "polymrkt",
    "polymrkt": "polymrkt",
    "poly": "polymrkt",
    "trading": "polymrkt",
    "btc": "polymrkt",
    "bitcoin": "polymrkt",
    "finance": "finance",
    "finanzas": "finance",
    "mercado": "finance",
    "coding": "coding",
    "codigo": "coding",
    "desarrollo": "coding",
    "validacion": "validation",
    "validation": "validation",
    "research": "research",
    "investigacion": "research",
    "execution": "execution",
    "deploy": "execution",
    "planner": "planner",
    "plan": "planner",
}


def met(start, result):
    text = str(result.get("response") or result.get("answer") or result)
    return {
        "elapsed_ms": int((perf_counter() - start) * 1000),
        "tokens": max(1, len(text) // 4),
        "model": "quantlab_harness",
    }


def _role() -> str:
    return request.identity.get("role") or "admin"


def _message_mode(message: str, selected_mode: str) -> str:
    text = message.lower()
    agent_markers = set(AGENT_ALIASES) | {"5m", "15m", "up/down", "clob", "kelly", "no trade"}
    if any(marker in text for marker in agent_markers):
        return "chat"
    if any(word in text for word in ("inventario", "inventory", "mcp inventory", "mcp harness")):
        return "inventory"
    if any(word in text for word in ("agent catalog", "catalogo", "catálogo")):
        return "inventory"
    if any(word in text for word in ("agentes", "agents")):
        return "agents"
    if any(word in text for word in ("herramientas", "tools")):
        return "tools"
    if "ecc" in text:
        return "ecc"
    if any(word in text for word in ("hooks", "hook")):
        return "hooks"
    if any(word in text for word in ("skills", "skill")):
        return "skills"
    if any(word in text for word in ("commands", "comandos")):
        return "commands"
    if any(word in text for word in ("rules", "reglas")):
        return "rules"
    status_words = {"", "status", "estado", "health", "salud", "operativo"}
    if selected_mode in {"status", "auto"} and message.strip().lower() in status_words:
        return selected_mode
    if selected_mode in OPERATIONAL_MODES and selected_mode not in {"status", "auto"}:
        return selected_mode
    return "chat"


def _registered_agent_ids(role: str) -> set[str]:
    try:
        return {str(agent.get("id")) for agent in harness_agents(role, 1000).get("agents", []) if agent.get("id")}
    except Exception:
        return {"planner", "polymrkt", "finance", "coding", "validation", "research", "execution"}


def _select_agent(data: dict, message: str, mode: str, role: str) -> str:
    candidates = _registered_agent_ids(role)
    requested = str(data.get("agent") or "").lower().strip()
    if requested in AGENT_ALIASES:
        requested = AGENT_ALIASES[requested]
    if requested in candidates:
        return requested

    text = " ".join([message.lower(), mode.lower()])
    for marker, agent in AGENT_ALIASES.items():
        if marker in text and agent in candidates:
            return agent
    if any(marker in text for marker in ("5m", "15m", "up/down", "clob", "kelly", "no trade")) and "polymrkt" in candidates:
        return "polymrkt"
    return "planner"


def _deep_prompt(message: str, data: dict) -> str:
    deep = bool(data.get("deep") or data.get("profundo") or data.get("rag_deep"))
    if not deep:
        return message
    return (
        f"{message}\n\n"
        "Modo profundo: usa razonamiento operativo, herramientas disponibles, evidencia, riesgos, "
        "criterio de decision y siguiente accion verificable. Responde en Markdown claro."
    )


def _is_polymarket_request(message: str, agent: str) -> bool:
    text = message.lower()
    return agent == "polymrkt" or any(marker in text for marker in ("polymrkt", "polymarket", "btc", "bitcoin", "5m", "15m", "up/down"))


def _run_polymarket_signal(role: str) -> dict:
    tool_result = ToolRegistry().execute(
        "polymarket",
        role=role,
        action="btc_updown_5m15m_coordinated_signal",
    ).model_dump()
    output = tool_result.get("output") or {}
    return {"tool": tool_result, "output": output}


def _fmt_num(value, digits: int = 4) -> str:
    if value is None:
        return "n/d"
    try:
        return f"{float(value):.{digits}f}"
    except Exception:
        return str(value)


def _markdown_polymarket(result: dict) -> str:
    output = result.get("output") or {}
    lines = [
        "## Polymrkt BTC Up/Down 5m/15m",
        "",
        f"- Acción: **{output.get('action') or 'n/d'}**",
        f"- Lado: **{output.get('side') or 'NONE'}**",
        f"- Estrategia: {output.get('strategy') or 'BTC Up/Down'}",
        f"- Perfil: `{output.get('strategy_profile') or 'legacy'}`",
        "",
        "### Candidatos",
    ]
    for candidate in output.get("candidates") or []:
        micro = candidate.get("microstructure") or {}
        reasons = candidate.get("reasons") or []
        lines.extend(
            [
                f"- **{candidate.get('interval')}**: {candidate.get('preferred_side') or 'n/d'}",
                f"  - Confianza: `{_fmt_num(candidate.get('confidence'))}`",
                f"  - Probabilidad: `{_fmt_num(candidate.get('probability'))}`",
                f"  - Edge: `{_fmt_num(candidate.get('edge'))}`",
                f"  - Ask/Bid/Spread: `{_fmt_num(micro.get('ask'))}` / `{_fmt_num(micro.get('bid'))}` / `{_fmt_num(micro.get('spread'))}`",
                f"  - Cierre: `{candidate.get('countdown') or candidate.get('seconds_to_close') or 'n/d'}`",
                f"  - Precio a vencer: `{_fmt_num(candidate.get('price_to_beat_reference'), 2)}`",
                f"  - Precio actual: `{_fmt_num(candidate.get('current_price_reference'), 2)}`",
            ]
        )
        if reasons:
            lines.append(f"  - Bloqueos: {', '.join(str(reason) for reason in reasons)}")
    global_reasons = output.get("reasons") or []
    if global_reasons:
        lines.extend(["", "### Razones", *[f"- {reason}" for reason in global_reasons]])
    lines.extend(
        [
            "",
            "### Lectura operativa",
            "- Si la acción es **NO_TRADE**, no hay entrada válida bajo filtros de confianza, edge, spread, profundidad o tiempo al cierre.",
            "- Usar esto como señal de análisis; no ejecuta operación real.",
        ]
    )
    return "\n".join(lines)


def _markdown_inventory(result: dict) -> str:
    counts = result.get("counts") or {}
    ecc = result.get("ecc") or {}
    ecc_counts = ecc.get("counts") or {}
    lines = [
        "## MCP Harness integrado",
        "",
        f"- Agentes catalogados: **{counts.get('agents', 0)}**",
        f"- Tools runtime: **{counts.get('runtime_tools', 0)}**",
        f"- Tools MCP: **{len(result.get('mcp_tools') or [])}**",
        f"- Recursos MCP: **{len(result.get('resources') or [])}**",
        f"- Skills ECC: **{ecc_counts.get('skills', 0)}**",
        f"- Agentes ECC: **{ecc_counts.get('agents', 0)}**",
        f"- Commands ECC: **{ecc_counts.get('commands', 0)}**",
        f"- Rules ECC: **{ecc_counts.get('rules', 0)}**",
        f"- Hooks ECC: **{ecc_counts.get('hooks', 0)}**",
        "",
        "### Capacidades disponibles",
    ]
    for tool in result.get("mcp_tools") or []:
        lines.append(f"- **{tool['name']}**: {tool.get('description', '')}")
    return "\n".join(lines)


def _markdown_agents(result: dict) -> str:
    rows = result.get("agents") or []
    lines = ["## Agentes MCP Harness", ""]
    for agent in rows[:80]:
        lines.append(f"- **{agent.get('name') or agent.get('id')}** (`{agent.get('id')}`): {agent.get('summary', '')}")
    if len(rows) > 80:
        lines.append(f"\n_Se muestran 80 de {len(rows)} agentes._")
    return "\n".join(lines)


def _markdown_tools(result: dict) -> str:
    rows = result.get("tools") or []
    lines = ["## Tools Harness integradas", ""]
    for tool in rows:
        mark = "visible" if tool.get("visible") else "restringida"
        lines.append(f"- **{tool.get('name')}** ({mark}): {tool.get('description', '')}")
    return "\n".join(lines)


def _markdown_ecc(result: dict) -> str:
    rows = result.get("items") or []
    lines = [f"## Inventario ECC: {result.get('kind', 'all')}", ""]
    for item in rows:
        title = item.get("title") or item.get("name") or item.get("id")
        source = item.get("source") or ""
        lines.append(f"- **{title}** (`{item.get('kind')}`): {source}")
    if not rows:
        lines.append("No encontré elementos ECC para ese filtro.")
    if result.get("count", 0) > result.get("returned", 0):
        lines.append(f"\n_Se muestran {result.get('returned')} de {result.get('count')} elementos._")
    return "\n".join(lines)


@mcp_harness_bp.get("/health")
@require_auth({"admin", "teacher", "trader"})
def health():
    return jsonify(
        {
            "ok": True,
            **harness_status(_role()),
            "mcp_port": 8004,
            "uploaded_rag": rag_stats("mcp_harness"),
            "private_rag": "harness_private_memory",
            "rag_status": "session_memory_and_tool_context",
        }
    )


@mcp_harness_bp.get("/tools")
@require_auth({"admin", "teacher", "trader"})
def tools():
    inventory = harness_mcp_inventory(_role())
    return jsonify(
        {
            "tools": MCP_TOOL_DEFINITIONS,
            "tool_names": [tool["name"] for tool in MCP_TOOL_DEFINITIONS],
            "resources": MCP_RESOURCES,
            "prompts": MCP_PROMPTS,
            "catalog": harness_catalog(_role()),
            "inventory": inventory,
            "private_rag": "harness_private_memory",
            "rag": "harness_private_memory",
        }
    )


@mcp_harness_bp.get("/inventory")
@require_auth({"admin", "teacher", "trader"})
def inventory():
    return jsonify({"result": harness_mcp_inventory(_role())})


@mcp_harness_bp.get("/agents")
@require_auth({"admin", "teacher", "trader"})
def agents():
    limit = request.args.get("limit", "250")
    return jsonify({"result": harness_agents(_role(), int(limit))})


@mcp_harness_bp.get("/tools/catalog")
@require_auth({"admin", "teacher", "trader"})
def tools_catalog():
    return jsonify({"result": harness_tools(_role())})


@mcp_harness_bp.get("/ecc")
@require_auth({"admin", "teacher", "trader"})
def ecc():
    return jsonify(
        {
            "result": harness_ecc_inventory(
                kind=request.args.get("kind"),
                query=request.args.get("q"),
                limit=int(request.args.get("limit", "100")),
            )
        }
    )


@mcp_harness_bp.get("/ecc/<path:item_id>")
@require_auth({"admin", "teacher", "trader"})
def ecc_item(item_id: str):
    try:
        return jsonify({"result": harness_ecc_item(item_id)})
    except KeyError:
        return jsonify({"error": "Elemento ECC no encontrado."}), 404


@mcp_harness_bp.post("/agent/run")
@require_auth({"admin", "teacher", "trader"})
def agent_run():
    start = perf_counter()
    data = request.get_json(silent=True) or {}
    result = harness_agent_run(
        str(data.get("message") or ""),
        agent=str(data.get("agent") or "planner"),
        role=_role(),
        user_id=request.identity.get("user_id") or "mcp-harness",
    )
    return jsonify({"answer": result.get("response") or "", "result": result, "metrics": met(start, result)})


@mcp_harness_bp.post("/query")
@require_auth({"admin", "teacher", "trader"})
def query():
    start = perf_counter()
    data = request.get_json(silent=True) or {}
    msg = str(data.get("message") or data.get("question") or "")
    selected_mode = str(data.get("mode") or "").lower().strip()
    mode = _message_mode(msg, selected_mode)
    ctx = context_block("mcp_harness", msg, top_k=4)
    enriched_msg = (msg + "\n\n" + ctx).strip() if ctx else msg
    enriched_msg = _deep_prompt(enriched_msg, data)

    if mode in {"status", "auto"} and len(msg) < 20:
        result = harness_status(_role())
        return jsonify({"answer": "Harness operativo. Agentes, tools y MCP cargados.", "result": result, "metrics": met(start, result)})
    if mode in {"catalog", "inventory", "mcp"}:
        result = harness_mcp_inventory(_role())
        return jsonify({"answer": _markdown_inventory(result), "result": result, "metrics": met(start, result)})
    if mode in {"agents", "agent"}:
        result = harness_agents(_role())
        return jsonify({"answer": _markdown_agents(result), "result": result, "metrics": met(start, result)})
    if mode in {"tools", "tool"}:
        result = harness_tools(_role())
        return jsonify({"answer": _markdown_tools(result), "result": result, "metrics": met(start, result)})
    if mode in {"ecc", "skills", "skill", "hooks", "hook", "commands", "command", "rules", "rule", "workflow", "workflows"}:
        kind_map = {
            "skills": "skill",
            "skill": "skill",
            "hooks": "hook",
            "hook": "hook",
            "commands": "command",
            "command": "command",
            "rules": "rule",
            "rule": "rule",
            "workflow": "workflow",
            "workflows": "workflow",
        }
        result = harness_ecc_inventory(kind=kind_map.get(mode), query=msg, limit=80)
        return jsonify({"answer": _markdown_ecc(result), "result": result, "metrics": met(start, result)})

    agent = _select_agent(data, msg, selected_mode, _role())
    if _is_polymarket_request(msg, agent):
        try:
            result = _run_polymarket_signal(_role())
            return jsonify({"answer": _markdown_polymarket(result), "result": result, "metrics": met(start, result)})
        except Exception as exc:
            return jsonify(
                {
                    "answer": f"## Polymrkt BTC Up/Down\n\nNo pude ejecutar la tool directa de Polymarket: `{exc}`.",
                    "result": {"error": str(exc), "agent": agent},
                    "metrics": met(start, {"error": str(exc)}),
                }
            ), 200

    result = harness_chat(
        enriched_msg,
        agent=agent,
        role=_role(),
        user_id=request.identity.get("user_id") or "mcp-harness",
    )
    return jsonify({"answer": result.get("response") or "", "result": result, "metrics": met(start, result)})


@mcp_harness_bp.post("/rag/upload")
@require_auth({"admin", "teacher", "trader"})
def rag_upload():
    files = request.files.getlist("file")
    if not files:
        return jsonify({"error": "No se recibieron archivos."}), 400
    result = save_uploads("mcp_harness", files)
    return jsonify({"result": result})
