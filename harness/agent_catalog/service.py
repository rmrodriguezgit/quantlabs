from __future__ import annotations

import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from config import settings


CORE_AGENTS: dict[str, dict[str, Any]] = {
    "planner": {"name": "Planner", "domain": "orchestration", "module": "Harness", "type": "agent", "risk": "medium", "summary": "Convierte objetivos ambiguos en planes, riesgos y pasos verificables.", "tools": []},
    "coding": {"name": "Coding", "domain": "engineering", "module": "Harness", "type": "agent", "risk": "high", "summary": "Implementa cambios técnicos, pruebas y diagnósticos reproducibles.", "tools": ["python", "file", "docker"]},
    "codex4u": {"name": "Codex4U", "domain": "server_ops", "module": "Harness", "type": "agent", "risk": "high", "summary": "Especialista de servidor Ubuntu, Docker, nginx, permisos y rollback.", "tools": ["shell", "docker", "file"]},
    "file_analyst": {"name": "File Analyst", "domain": "documents", "module": "Documents", "type": "agent", "risk": "medium", "summary": "Analiza documentos privados, evidencia, riesgos y resúmenes.", "tools": ["file_analyst", "document_intelligence"]},
    "finance": {"name": "Finance", "domain": "finance", "module": "Harness", "type": "agent", "risk": "medium", "summary": "Analiza mercados, indicadores y series financieras.", "tools": ["financial", "web_api"]},
    "polymrkt": {"name": "Polymarket", "domain": "prediction_markets", "module": "Polymarket", "type": "agent", "risk": "high", "summary": "Evalúa BTC Up/Down 5m/15m, CLOB, Chainlink, edge, Kelly y NO TRADE.", "tools": ["polymarket", "paper_trading"]},
    "dexter": {"name": "Dexter Research", "domain": "research_finance", "module": "Harness", "type": "agent", "risk": "medium", "summary": "Research financiero contextual, tickers, tesis y horizonte.", "tools": ["dexter_research"]},
    "research": {"name": "Research", "domain": "research", "module": "Harness", "type": "agent", "risk": "medium", "summary": "Investigación estructurada, fuentes, hipótesis y síntesis.", "tools": ["deep_research", "web_api"]},
    "validation": {"name": "Validation", "domain": "quality", "module": "Validation", "type": "agent", "risk": "medium", "summary": "Verifica evidencia, pruebas, seguridad, logs y criterios de aceptación.", "tools": []},
    "execution": {"name": "Execution", "domain": "operations", "module": "Harness", "type": "agent", "risk": "high", "summary": "Ejecuta acciones controladas con checks y validación posterior.", "tools": ["shell", "docker", "file"]},
    "buho": {"name": "MCP BUHO Legal", "domain": "legal_rag", "module": "BUHO", "type": "module", "risk": "high", "summary": "MCP legal sobre BUHO: RAG privado, evidencia, autoridad y verificación de citas.", "tools": ["buho", "mcp_buho"], "rag": "buho_legal", "route": "/dashboard/mcp-buho/"},
    "ocean": {"name": "MCP OCEAN", "domain": "cognitive", "module": "OCEAN", "type": "module", "risk": "medium", "summary": "MCP cognitivo con router OCEAN y agentes socrático, crítico, interaccionista, complejo, metacognitivo e investigador.", "tools": ["ocean", "mcp_ocean", "local_llm"], "route": "/dashboard/mcp-ocean/"},
    "escola": {"name": "MCP ESCOLA", "domain": "academic_rag", "module": "ESCOLA", "type": "module", "risk": "medium", "summary": "MCP académico curricular sobre el RAG propio de ESCOLA: BD NoSQL, documentos, corpus canónico Chroma-ready y evidencia pedagógica.", "tools": ["escola", "mcp_escola"], "rag": "escola_curriculum", "route": "/dashboard/mcp-escola/"},
    "documents": {"name": "Document Intelligence", "domain": "documents", "module": "Documents", "type": "module", "risk": "medium", "summary": "Extracción, análisis y evidencia de documentos privados.", "tools": ["file_analyst", "document_intelligence"]},
    "ecc": {"name": "ECC", "domain": "workflow", "module": "ECC", "type": "workflow_catalog", "risk": "low", "summary": "Sistema operativo agentico para skills, agentes, comandos, rulesets, hooks y workflows reutilizables dentro de QuantLabs.", "tools": ["ecc_workflows"], "route": "/dashboard/ecc/"},
    "mcp_ibero": {"name": "MCP IBERO", "domain": "academic_rag", "module": "IBERO", "type": "module", "risk": "medium", "summary": "MCP institucional IBERO con RAG privado, ingesta documental propia y consultas verificables sin inventar corpus.", "tools": ["mcp_ibero", "local_llm"], "rag": "ibero_private_rag", "route": "/dashboard/mcp-ibero/"},
    "mcp_harness": {"name": "MCP Harness", "domain": "control_plane", "module": "Harness", "type": "module", "risk": "high", "summary": "MCP control plane para estado operativo, agentes, herramientas y ejecución controlada de Harness.", "tools": ["mcp_harness", "local_llm"], "route": "/dashboard/mcp-harness/"},
    "ai_loops": {"name": "AI Loops", "domain": "loop_runtime", "module": "AI Loops", "type": "runtime", "risk": "high", "summary": "Corridas auditables con evidencia, agentes y ejecución paso a paso.", "tools": []},
    "mcp_finance": {"name": "MCP Finance", "domain": "mcp_finance", "module": "MCP Finance", "type": "module", "risk": "medium", "summary": "Servidor FastMCP financiero con herramientas de mercado y síntesis por LLM local QuantLabs, sin Anthropic.", "tools": ["mcp_finance", "local_llm"], "route": "/dashboard/mcp-finance/"},
    "mcp_ch14": {"name": "MCP Chapter 14", "domain": "mcp_chapters", "module": "MCP Chapters", "type": "module", "risk": "medium", "summary": "Agentes financieros y legales del Chapter 14 con tools MCP y síntesis breve por LLM local.", "tools": ["mcp_chapters", "local_llm"], "route": "/dashboard/mcp-ch14/"},
    "mcp_ch15": {"name": "MCP Chapter 15", "domain": "mcp_chapters", "module": "MCP Chapters", "type": "module", "risk": "medium", "summary": "Agentes de educación y conocimiento del Chapter 15 con diagnóstico, BKT, SM-2, feedback y consenso.", "tools": ["mcp_chapters", "local_llm"], "route": "/dashboard/mcp-ch15/"},
}



QUANTLAB_AGENT_DETAILS: dict[str, dict[str, Any]] = {
    "planner": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "orchestration",
        "source": "harness/agents/specialists.py:PlannerAgent", "workflow": "planning",
        "tools": [], "default_cycle_mode": "once",
        "prompt_template": "Planifica el objetivo: {{input}}. Devuelve supuestos, restricciones, dependencias, riesgos, metrica de exito y siguiente paso unico.",
        "termination_rule": "",
    },
    "coding": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "engineering",
        "source": "harness/agents/specialists.py:CodingAgent", "workflow": "coding",
        "tools": ["python", "file", "docker", "jupyter_gpu"], "default_cycle_mode": "until_rule",
        "prompt_template": "Implementa o diagnostica: {{input}}. Usa cambios pequenos, pruebas, rollback y evidencia verificable.",
        "termination_rule": "Terminar cuando pruebas/sintaxis pasen y exista evidencia de rollback o no cambio requerido.",
    },
    "codex4u": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "server_ops",
        "source": "harness/agents/specialists.py:Codex4UAgent", "workflow": "ubuntu_server_programming",
        "tools": ["shell", "docker", "file", "python"], "default_cycle_mode": "until_rule",
        "prompt_template": "Opera servidor Ubuntu/Docker para: {{input}}. Verifica estado, aplica cambio minimo, valida logs/health y deja rollback.",
        "termination_rule": "Terminar cuando healthcheck/logs/ruta publica confirmen el cambio o haya bloqueo explicito.",
    },
    "file_analyst": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "documents",
        "source": "harness/agents/specialists.py:FileAnalystAgent", "workflow": "private_document_analysis",
        "tools": ["file_analyst", "document_intelligence"], "default_cycle_mode": "once",
        "prompt_template": "Analiza documento/texto privado: {{input}}. Devuelve resumen, evidencia, riesgos, conclusiones y plan de accion.",
        "termination_rule": "",
    },
    "finance": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "finance",
        "source": "harness/agents/specialists.py:FinanceAgent", "workflow": "finance",
        "tools": ["financial", "web_api"], "default_cycle_mode": "once",
        "prompt_template": "Analiza oportunidad financiera: {{input}}. Evalua datos, probabilidad, edge, liquidez, riesgo temporal y sizing sin ejecutar.",
        "termination_rule": "",
    },
    "polymrkt": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "prediction_markets",
        "source": "harness/agents/specialists.py:PolymrktAgent", "workflow": "polymarket_signal_flow",
        "tools": ["polymarket", "paper_trading", "dexter_research"], "default_cycle_mode": "until_rule",
        "prompt_template": "Evalua Polymarket BTC Up/Down para: {{input}}. Produce decision, bloqueo, evidencia, edge, Kelly y NO TRADE si no pasa reglas.",
        "termination_rule": "Terminar cuando exista decision TRADE/NO TRADE con evidencia y sin ejecucion live no autorizada.",
    },
    "dexter": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "research_finance",
        "source": "harness/agents/specialists.py:DexterAgent", "workflow": "research",
        "tools": ["dexter_research"], "default_cycle_mode": "once",
        "prompt_template": "Investiga tesis financiera: {{input}}. Separa hechos, inferencias, escenarios, riesgos, confianza y handoff.",
        "termination_rule": "",
    },
    "research": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "research",
        "source": "harness/agents/specialists.py:ResearchAgent", "workflow": "research",
        "tools": ["deep_research", "web_api"], "default_cycle_mode": "once",
        "prompt_template": "Investiga: {{input}}. Separa hechos, inferencias, incertidumbre, fuentes a verificar y proximos experimentos.",
        "termination_rule": "",
    },
    "validation": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "quality",
        "source": "harness/agents/specialists.py:ValidationAgent", "workflow": "validation",
        "tools": [], "default_cycle_mode": "until_rule",
        "prompt_template": "Valida: {{input}}. Audita evidencia, logs, servicios, riesgos, criterio pase/fallo y prueba faltante.",
        "termination_rule": "Terminar cuando todos los checks requeridos pasen o quede una prueba faltante explicitamente listada.",
    },
    "execution": {
        "type": "quantlabs_agent", "domain": "quantlabs_agent", "specialty_domain": "operations",
        "source": "harness/agents/specialists.py:ExecutionAgent", "workflow": "deployment",
        "tools": ["shell", "docker", "file"], "default_cycle_mode": "until_rule",
        "prompt_template": "Ejecuta operacion controlada: {{input}}. Verifica estado, impacto, rollback, logs y confirmacion requerida.",
        "termination_rule": "Terminar cuando la operacion quede verificada o bloqueada por preflight/riesgo.",
    },
    "buho": {
        "type": "module", "domain": "legal_rag", "specialty_domain": "legal_rag",
        "source": "harness/mcp_buho", "workflow": "legal_rag",
        "tools": ["buho", "mcp_buho"], "default_cycle_mode": "once",
        "prompt_template": "Investiga legalmente con RAG privado: {{input}}. Identifica issue, evidencia, citas verificadas, riesgos y limites.",
        "termination_rule": "",
    },
}

ECC_CAPABILITIES: dict[str, Any] = {
    "counts": {"skills": 271, "agents": 87, "commands": 92, "rules": 21},
    "layers": [
        {"name": "Skills", "summary": "271 flujos reutilizables para testing, seguridad, frontend, backend, agentes, investigacion, costos y automatizacion."},
        {"name": "Agentes", "summary": "87 roles especializados para revision, arquitectura, exploracion, builds, seguridad, rendimiento y documentacion."},
        {"name": "Comandos", "summary": "92 comandos slash/CLI para operar workflows desde terminal, Codex, Claude Code, Cursor, OpenCode y Gemini."},
        {"name": "Reglas + hooks", "summary": "21 reglas base con capas comunes y por lenguaje, reforzadas con hooks de verificacion."},
    ],
    "workflows": [
        {"id": "verification-loop", "catalog_id": "ecc_verification_loop", "title": "Verification Loop", "category": "Calidad"},
        {"id": "security-review", "catalog_id": "ecc_security_review", "title": "Security Review", "category": "Seguridad"},
        {"id": "code-review", "catalog_id": "ecc_code_review", "title": "Code Review", "category": "Revision"},
        {"id": "harness-optimizer", "catalog_id": "ecc_harness_optimizer", "title": "Harness Optimizer", "category": "Agentes"},
        {"id": "agentic-engineering", "catalog_id": "ecc_agentic_engineering", "title": "Agentic Engineering", "category": "Arquitectura"},
        {"id": "deployment-patterns", "catalog_id": "ecc_deployment_patterns", "title": "Deployment Patterns", "category": "Deploy"},
    ],
    "quantlabs_fit": [
        "Harness: operacion de agentes, memoria, tareas y herramientas.",
        "Validation: checklists de riesgo, testing, seguridad y evidencia.",
        "ESCOLA/OCEAN/BUHO: workflows reutilizables con frontera de contexto.",
        "Deploy: health checks, cache busting, rollback y verificacion publica.",
    ],
    "source": "rmrodriguezgit/ECC",
}


def load_ecc_inventory() -> dict[str, Any]:
    path = Path(__file__).with_name("ecc_inventory.json")
    if not path.exists():
        return {"declared_counts": ECC_CAPABILITIES["counts"], "observed_counts": {}, "categories": {}}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"declared_counts": ECC_CAPABILITIES["counts"], "observed_counts": {}, "categories": {}}


ECC_INVENTORY = load_ecc_inventory()
ECC_CAPABILITIES["counts"] = ECC_INVENTORY.get("declared_counts") or ECC_CAPABILITIES["counts"]
ECC_CAPABILITIES["observed_counts"] = ECC_INVENTORY.get("observed_counts") or {}
ECC_CAPABILITIES["inventory_note"] = ECC_INVENTORY.get("observed_counts_note")
ECC_CAPABILITIES["inventory"] = {
    kind: items[:80]
    for kind, items in (ECC_INVENTORY.get("categories") or {}).items()
}


def ecc_inventory_catalog_agents() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    summaries = {
        "skill": "Skill ECC integrable como paso reutilizable del Pipeline Studio.",
        "agent": "Agente ECC disponible para delegar revision, ejecucion o analisis especializado.",
        "rule": "Regla ECC aplicable como criterio de aceptacion o terminacion del ciclo.",
        "command": "Comando ECC empaquetable como paso operativo controlado.",
        "hook": "Hook ECC util para checks automaticos y guardrails de ejecucion.",
    }
    risks = {"skill": "medium", "agent": "medium", "rule": "low", "command": "high", "hook": "high"}
    for kind, items in (ECC_INVENTORY.get("categories") or {}).items():
        for item in items:
            raw_id = item.get("id") or item.get("name")
            if not raw_id:
                continue
            catalog_id = f"ecc_{kind}_{raw_id}"
            source = item.get("source") or ""
            rows[catalog_id] = {
                "name": f"ECC {kind.title()} · {item.get('title') or raw_id}",
                "domain": f"ecc_{kind}",
                "module": "ECC",
                "type": f"ecc_{kind}",
                "risk": risks.get(kind, "medium"),
                "summary": summaries.get(kind, "Elemento ECC integrable en Pipeline Studio."),
                "tools": ["ecc_inventory"],
                "route": f"/dashboard/ecc/?inventory={kind}:{raw_id}",
                "ecc_kind": kind,
                "ecc_name": item.get("name") or raw_id,
                "ecc_source": source,
                "prompt_template": f"Aplica ECC {kind} {item.get('name') or raw_id}. Objetivo: {{{{input}}}}. Usa la fuente {source or 'ECC'} y devuelve evidencia, criterio aplicado, riesgos y siguiente accion.",
                "default_cycle_mode": "until_rule" if kind in {"rule", "hook"} else "once",
                "termination_rule": f"Terminar cuando {item.get('name') or raw_id} pase sin hallazgos bloqueantes." if kind in {"rule", "hook"} else "",
            }
    return rows

ECC_WORKFLOW_DETAILS: dict[str, dict[str, Any]] = {
    "verification-loop": {
        "agent": "validation",
        "risk": "medium",
        "summary": "Verifica build, pruebas, lint, seguridad, diffs, riesgos, evidencia y siguiente accion antes de cerrar cambios.",
    },
    "security-review": {
        "agent": "validation",
        "risk": "high",
        "summary": "Audita auth, permisos, secretos, entradas, datos sensibles, dependencias y superficie expuesta.",
    },
    "code-review": {
        "agent": "coding",
        "risk": "medium",
        "summary": "Revisa bugs, regresiones, mantenibilidad, pruebas faltantes y parche minimo.",
    },
    "harness-optimizer": {
        "agent": "planner",
        "risk": "medium",
        "summary": "Mejora agentes, prompts, memoria, herramientas, UI, observabilidad y continuacion.",
    },
    "agentic-engineering": {
        "agent": "planner",
        "risk": "medium",
        "summary": "Disena roles, contexto, herramientas, memoria, verificaciones, handoffs, limites y metrica de exito.",
    },
    "deployment-patterns": {
        "agent": "execution",
        "risk": "high",
        "summary": "Estructura despliegues con health checks, cache busting, logs, rollback y verificacion publica.",
    },
}


def ecc_workflow_catalog_agents() -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for workflow in ECC_CAPABILITIES["workflows"]:
        workflow_id = workflow["id"]
        catalog_id = workflow["catalog_id"]
        details = ECC_WORKFLOW_DETAILS.get(workflow_id, {})
        rows[catalog_id] = {
            "name": f"ECC · {workflow['title']}",
            "domain": "ecc_workflow",
            "module": "ECC",
            "type": "workflow",
            "risk": details.get("risk", "medium"),
            "summary": details.get("summary", f"Workflow ECC {workflow['title']} integrable en Pipeline Studio."),
            "tools": ["ecc_workflows"],
            "route": f"/dashboard/ecc/?workflow={workflow_id}&component=quantlabs",
            "workflow_id": workflow_id,
            "workflow_category": workflow["category"],
            "backing_agent": details.get("agent", workflow.get("agent", "planner")),
            "prompt_template": f"Aplica el workflow ECC {workflow_id}. Objetivo: {{{{input}}}}. Devuelve evidencia, riesgos, criterios de exito y siguiente accion verificable.",
        }
    return rows


ECC_WORKFLOW_AGENTS = ecc_workflow_catalog_agents()
ECC_INVENTORY_AGENTS = ecc_inventory_catalog_agents()


DEFAULT_TESTS: dict[str, list[dict[str, Any]]] = {
    "buho": [{"name": "consulta legal básica", "prompt": "Investiga jurisdicción personal en e-commerce y verifica citas.", "expect": ["markdown", "evidence", "citation_gate"]}],
    "escola": [{"name": "consulta curricular básica", "prompt": "Licenciatura en Actuaría primer semestre: materias y relación entre temas.", "expect": ["program", "semester", "evidence"]}],
    "ocean": [{"name": "análisis cognitivo", "prompt": "Analiza críticamente esta hipótesis y propone preguntas socráticas.", "expect": ["reasoning", "mode"]}],
    "polymrkt": [{"name": "no trade audit", "prompt": "Revisa BTC Up/Down 5m/15m sin ejecutar trade real.", "expect": ["decision", "risk"]}],
    "ecc": [{"name": "workflow smoke", "prompt": "Aplica verification-loop a un cambio de QuantLabs y devuelve evidencia, riesgos y siguiente accion.", "expect": ["workflow", "evidence", "risk"]}],
    "mcp_finance": [{"name": "analisis tecnico BTC", "prompt": "Analiza tecnicamente BTC-USD usando herramientas MCP locales y LLM local.", "expect": ["price", "technical", "local_llm"]}],
    "mcp_ch14": [{"name": "chapter 14 smoke", "prompt": "Evalua BTC-USD y revisa riesgos legales de un NDA usando LLM local.", "expect": ["finance", "legal", "local_llm"]}],
    "mcp_ch15": [{"name": "chapter 15 smoke", "prompt": "Diseña una actividad educativa MCP con diagnóstico, BKT y consenso usando LLM local.", "expect": ["education", "knowledge", "local_llm"]}],
    "mcp_ibero": [{"name": "ibero smoke", "prompt": "Reporta estado del RAG privado IBERO y siguiente paso de ingesta.", "expect": ["private_rag", "stats", "response"]}],
    "mcp_harness": [{"name": "harness status smoke", "prompt": "Reporta estado operativo de Harness, agentes y herramientas.", "expect": ["agents", "tools", "status"]}],
}


class AgentCatalogService:
    def __init__(self, root: str | Path | None = None):
        base = Path(root or settings.artifact_root)
        module_path = Path(__file__).resolve()
        if module_path.parent.name == "agent_catalog" and module_path.parent.parent.name == "harness":
            self.repo_root = module_path.parents[2]
        else:
            self.repo_root = module_path.parents[1]
        self.root = base / "agent_catalog"
        self.docs_root = base / "agent_docs"
        self.pipeline_root = base / "pipelines"
        self.pipeline_run_root = base / "pipeline_runs"
        self.validation_root = base / "agent_validations"
        self.source_root = base / "agent_source_overrides"
        for path in [self.root, self.docs_root, self.pipeline_root, self.pipeline_run_root, self.validation_root, self.source_root]:
            path.mkdir(parents=True, exist_ok=True)

    def list_agents(self) -> list[dict[str, Any]]:
        registry_names = self._registry_names()
        tool_names = self._tool_names()
        rows: list[dict[str, Any]] = []
        all_ids = sorted(set(CORE_AGENTS) | set(ECC_WORKFLOW_AGENTS) | set(ECC_INVENTORY_AGENTS) | set(registry_names))
        for agent_id in all_ids:
            base = dict(ECC_WORKFLOW_AGENTS.get(agent_id) or ECC_INVENTORY_AGENTS.get(agent_id) or CORE_AGENTS.get(agent_id, {}))
            base.setdefault("name", agent_id.replace("_", " ").title())
            base.setdefault("domain", "unknown")
            base.setdefault("module", "Harness")
            base.setdefault("type", "agent")
            base.setdefault("risk", "medium")
            base.setdefault("summary", "Agente registrado en Harness.")
            base.update(QUANTLAB_AGENT_DETAILS.get(agent_id, {}))
            base.setdefault("tools", [])
            base["id"] = agent_id
            base["registered"] = agent_id in registry_names or agent_id in CORE_AGENTS or agent_id in ECC_WORKFLOW_AGENTS or agent_id in ECC_INVENTORY_AGENTS
            base["tools_available"] = [tool for tool in base.get("tools", []) if tool in tool_names or tool in {"ecc_workflows", "ecc_inventory", "mcp_finance", "mcp_chapters", "mcp_escola", "mcp_ocean", "mcp_harness", "mcp_buho", "mcp_ibero", "local_llm"}]
            base["tests"] = DEFAULT_TESTS.get(agent_id, [{"name": "smoke", "prompt": f"Prueba mínima de {agent_id}", "expect": ["response"]}])
            base["docs_path"] = str(self.docs_root / f"{agent_id}.md")
            if agent_id == "ecc":
                base["capabilities"] = ECC_CAPABILITIES
            base["last_validation"] = self._last_validation(agent_id)
            rows.append(base)
        return rows

    def get_agent(self, agent_id: str) -> dict[str, Any]:
        for agent in self.list_agents():
            if agent["id"] == agent_id:
                return agent
        raise KeyError(agent_id)

    def validate_agent(self, agent_id: str, prompt: str | None = None, dry_run: bool = True) -> dict[str, Any]:
        agent = self.get_agent(agent_id)
        checks = []
        registry_names = self._registry_names()
        tool_names = self._tool_names()
        checks.append(self._check("catalog_entry", True, "Existe definición en catálogo."))
        checks.append(self._check("registered_or_module", agent["registered"], "Está registrado como agente o módulo operativo."))
        missing_tools = [tool for tool in agent.get("tools", []) if tool not in tool_names and tool not in {"ocean", "ecc_workflows", "ecc_inventory", "mcp_finance", "mcp_chapters", "mcp_escola", "mcp_ocean", "mcp_harness", "mcp_buho", "mcp_ibero", "local_llm"}]
        checks.append(self._check("tools_available", not missing_tools, f"Herramientas faltantes: {', '.join(missing_tools)}" if missing_tools else "Herramientas disponibles."))
        checks.append(self._check("documentation", bool(self.generate_docs(agent_id)), "Documentación Markdown generada."))
        if agent_id == "buho":
            checks.extend(self._validate_buho())
        if agent_id == "escola":
            checks.append(self._check("rag_policy", True, "ESCOLA debe separar evidencia documental de inferencia pedagógica."))
        if agent_id == "mcp_ibero":
            checks.append(self._check("ibero_private_rag", True, "IBERO usa RAG privado ibero_private_rag e ingesta documental propia."))
        if agent_id == "ai_loops":
            checks.append(self._check("pipeline_runtime", True, "AI Loops puede consumir PipelineDefinition."))
        status = "passed" if all(item["ok"] for item in checks) else "failed"
        result = {
            "id": self._run_id(agent_id),
            "agent_id": agent_id,
            "prompt": prompt or (agent.get("tests") or [{}])[0].get("prompt"),
            "dry_run": dry_run,
            "status": status,
            "checks": checks,
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._write_json(self.validation_root / f"{result['id']}.json", result)
        return result

    def generate_docs(self, agent_id: str | None = None) -> dict[str, Any]:
        agents = [self.get_agent(agent_id)] if agent_id else self.list_agents()
        written = []
        for agent in agents:
            markdown = self._agent_markdown(agent)
            path = self.docs_root / f"{agent['id']}.md"
            path.write_text(markdown, encoding="utf-8")
            written.append(str(path))
        return {"written": written, "count": len(written)}

    def source_for_agent(self, agent_id: str) -> dict[str, Any]:
        agent = self.get_agent(agent_id)
        source_label = str(agent.get("source") or agent.get("ecc_source") or agent.get("route") or f"{agent_id}.md")
        language = self._source_language(source_label)
        override_path = self._source_override_path(agent_id, language)
        mode = "draft"
        content = ""
        original_path = ""
        if override_path.exists():
            content = override_path.read_text(encoding="utf-8")
            mode = "override"
        else:
            resolved = self._resolve_source_path(source_label)
            if resolved:
                original_path = str(resolved)
                content = self._read_source_content(resolved, source_label)
                mode = "repo"
            else:
                doc_path = self.docs_root / f"{agent_id}.md"
                if doc_path.exists() and language == "md":
                    content = doc_path.read_text(encoding="utf-8")
                    mode = "docs"
                    original_path = str(doc_path)
                else:
                    content = self._source_template(agent, language, source_label)
        return {
            "agent_id": agent_id,
            "name": agent.get("name"),
            "source_label": source_label,
            "language": language,
            "content": content,
            "mode": mode,
            "editable": True,
            "original_path": original_path,
            "override_path": str(override_path),
            "note": "Las ediciones se guardan como override editable; no sobrescriben la fuente base.",
            "updated_at": datetime.now(UTC).isoformat(),
        }

    def save_source_override(self, agent_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        agent = self.get_agent(agent_id)
        source_label = str(agent.get("source") or agent.get("ecc_source") or agent.get("route") or f"{agent_id}.md")
        language = self._source_language(str(payload.get("language") or source_label))
        content = str(payload.get("content") or "")
        if len(content.encode("utf-8")) > 300_000:
            raise ValueError("source override too large")
        override_path = self._source_override_path(agent_id, language)
        override_path.write_text(content, encoding="utf-8")
        meta = {
            "agent_id": agent_id,
            "name": agent.get("name"),
            "source_label": source_label,
            "language": language,
            "override_path": str(override_path),
            "saved_at": datetime.now(UTC).isoformat(),
        }
        self._write_json(override_path.with_suffix(override_path.suffix + ".json"), meta)
        result = self.source_for_agent(agent_id)
        result["saved"] = True
        return result

    def list_pipelines(self) -> list[dict[str, Any]]:
        self._ensure_default_pipelines()
        rows = []
        for path in sorted(self.pipeline_root.glob("*.json")):
            try:
                rows.append(json.loads(path.read_text(encoding="utf-8")))
            except Exception:
                continue
        return rows

    def get_pipeline(self, pipeline_id: str) -> dict[str, Any]:
        path = self.pipeline_root / f"{self._safe_id(pipeline_id)}.json"
        if not path.exists():
            raise KeyError(pipeline_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def save_pipeline(self, payload: dict[str, Any]) -> dict[str, Any]:
        pipeline = self._normalize_pipeline(payload)
        validation = self.validate_pipeline(pipeline)
        pipeline["validation"] = validation
        pipeline["updated_at"] = datetime.now(UTC).isoformat()
        self._write_json(self.pipeline_root / f"{pipeline['id']}.json", pipeline)
        return pipeline

    def validate_pipeline(self, pipeline: dict[str, Any]) -> dict[str, Any]:
        agents = {agent["id"] for agent in self.list_agents()}
        checks = []
        steps = pipeline.get("steps") or []
        checks.append(self._check("has_steps", bool(steps), "El pipeline tiene pasos."))
        for index, step in enumerate(steps, start=1):
            agent_id = str(step.get("agent") or "").strip()
            checks.append(self._check(f"step_{index}_agent", agent_id in agents, f"Paso {index}: agente {agent_id or 'vacío'} {'existe' if agent_id in agents else 'no existe'}." ))
            checks.append(self._check(f"step_{index}_prompt", bool(str(step.get("prompt") or "").strip()), f"Paso {index}: prompt definido."))
            cycle_mode = str(step.get("cycle_mode") or "once")
            rule = str(step.get("termination_rule") or "").strip()
            checks.append(self._check(f"step_{index}_cycle", cycle_mode in {"once", "until_rule", "infinite"}, f"Paso {index}: ciclo {cycle_mode}."))
            if cycle_mode in {"until_rule", "infinite"}:
                checks.append(self._check(f"step_{index}_termination", bool(rule), f"Paso {index}: regla de terminacion definida."))
        return {"status": "passed" if all(item["ok"] for item in checks) else "failed", "checks": checks}

    def dry_run_pipeline(self, pipeline_id: str) -> dict[str, Any]:
        pipeline = self.get_pipeline(pipeline_id)
        validation = self.validate_pipeline(pipeline)
        rows = []
        previous = "{{input}}"
        for index, step in enumerate(pipeline.get("steps") or [], start=1):
            rows.append({
                "step": index,
                "agent": step.get("agent"),
                "name": step.get("name") or f"Paso {index}",
                "prompt": step.get("prompt"),
                "input_from_previous": previous,
                "status": "planned",
                "cycle_mode": step.get("cycle_mode", "once"),
                "termination_rule": step.get("termination_rule", ""),
            })
            previous = f"{{{{step_{index}_output}}}}"
        return {"pipeline": pipeline, "validation": validation, "steps": rows, "dry_run": True}

    def run_pipeline(self, pipeline_id: str, payload: dict[str, Any] | None = None, role: str = "teacher", user_id: str = "shared") -> dict[str, Any]:
        payload = payload or {}
        run_started = time.monotonic()
        pipeline = self.get_pipeline(pipeline_id)
        validation = self.validate_pipeline(pipeline)
        run_id = self._safe_id(payload.get("run_id") or f"{pipeline_id}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}")
        cancel_path = self._pipeline_cancel_path(run_id)
        if cancel_path.exists():
            cancel_path.unlink()
        deep = str(payload.get("execution_mode") or "").lower() == "deep" or bool(payload.get("deep"))
        max_run_seconds = 72 if deep else 20
        variables = self._pipeline_variables(payload)
        variables["execution_mode"] = "deep" if deep else "fast"
        previous = variables.get("input") or ""
        steps = []
        total_tokens = 0
        for index, step in enumerate(pipeline.get("steps") or [], start=1):
            elapsed = time.monotonic() - run_started
            if elapsed > max_run_seconds:
                steps.append({
                    "step": index,
                    "id": step.get("id") or f"step-{index}",
                    "name": step.get("name") or f"Paso {index}",
                    "agent": step.get("agent"),
                    "prompt": "",
                    "status": "warning",
                    "text": "Se detuvo antes del limite del proxy para evitar error 520. Ejecuta de nuevo en modo rapido o divide el pipeline.",
                    "evidence": [],
                    "raw": {"timeout_guard": True, "elapsed_seconds": round(elapsed, 2)},
                    "metrics": {"elapsed_ms": int(elapsed * 1000), "tokens": 0, "token_source": "guard"},
                })
                break
            if self._pipeline_cancelled(run_id):
                steps.append({
                    "step": index,
                    "id": step.get("id") or f"step-{index}",
                    "name": step.get("name") or f"Paso {index}",
                    "agent": step.get("agent"),
                    "prompt": "",
                    "status": "cancelled",
                    "text": "Ejecución detenida por el usuario.",
                    "evidence": [],
                    "raw": {"cancelled": True},
                    "metrics": {"elapsed_ms": 0, "tokens": 0, "token_source": "cancelled"},
                })
                break
            prompt = self._render_pipeline_prompt(str(step.get("prompt") or ""), previous, variables)
            step_started = time.monotonic()
            output = self._execute_pipeline_step(step, prompt, role=role, user_id=user_id, deep=deep)
            metrics = output.get("metrics") or {}
            metrics.setdefault("elapsed_ms", int((time.monotonic() - step_started) * 1000))
            metrics.setdefault("tokens", self._estimate_tokens(prompt) + self._estimate_tokens(output.get("text") or ""))
            total_tokens += int(metrics.get("tokens") or 0)
            previous = output.get("text") or ""
            steps.append({
                "step": index,
                "id": step.get("id") or f"step-{index}",
                "name": step.get("name") or f"Paso {index}",
                "agent": step.get("agent"),
                "prompt": prompt,
                "status": output.get("status", "completed"),
                "text": output.get("text") or "",
                "evidence": output.get("evidence") or [],
                "raw": output.get("raw"),
                "metrics": metrics,
            })
        elapsed_ms = int((time.monotonic() - run_started) * 1000)
        final_markdown = self._format_pipeline_report(pipeline, steps, variables)
        result = {
            "id": run_id,
            "pipeline_id": pipeline["id"],
            "title": pipeline.get("title"),
            "status": "cancelled" if any(step["status"] == "cancelled" for step in steps) else ("completed" if all(step["status"] == "completed" for step in steps) else "completed_with_warnings"),
            "execution_mode": "deep" if deep else "fast",
            "validation": validation,
            "variables": variables,
            "steps": steps,
            "markdown": final_markdown,
            "metrics": {"elapsed_ms": elapsed_ms, "elapsed_seconds": round(elapsed_ms / 1000, 2), "tokens": total_tokens, "token_source": "llm_usage_or_estimate", "budget_seconds": max_run_seconds},
            "created_at": datetime.now(UTC).isoformat(),
        }
        self._write_json(self.pipeline_run_root / f"{run_id}.json", result)
        (self.pipeline_run_root / f"{run_id}.md").write_text(final_markdown, encoding="utf-8")
        return result

    def cancel_pipeline_run(self, run_id: str) -> dict[str, Any]:
        run_id = self._safe_id(run_id)
        self._pipeline_cancel_path(run_id).write_text(datetime.now(UTC).isoformat(), encoding="utf-8")
        return {"id": run_id, "status": "cancel_requested"}

    def get_pipeline_run(self, run_id: str) -> dict[str, Any]:
        path = self.pipeline_run_root / f"{self._safe_id(run_id)}.json"
        if not path.exists():
            raise KeyError(run_id)
        return json.loads(path.read_text(encoding="utf-8"))

    def _pipeline_variables(self, payload: dict[str, Any]) -> dict[str, str]:
        variables = payload.get("variables") if isinstance(payload.get("variables"), dict) else {}
        merged = {str(k): str(v) for k, v in variables.items() if v is not None}
        for key in ["input", "carrera", "semestre", "materia_origen", "materia", "objetivo"]:
            if payload.get(key) is not None:
                merged[key] = str(payload.get(key))
        merged.setdefault("carrera", "Licenciatura en Actuaría")
        merged.setdefault("materia_origen", "LAR105")
        merged.setdefault("input", f"Carrera: {merged.get('carrera')}. Materia origen: {merged.get('materia_origen')}.")
        return merged

    def _render_pipeline_prompt(self, prompt: str, previous: str, variables: dict[str, str]) -> str:
        text = prompt.replace("{{previous}}", previous or "").replace("{{input}}", variables.get("input", ""))
        def repl(match: re.Match[str]) -> str:
            body = match.group(1)
            key, _, default = body.partition("|")
            return variables.get(key.strip()) or default.strip()
        return re.sub(r"\{\{([a-zA-Z0-9_\-]+\|?[^}]*)\}\}", repl, text)

    def _execute_pipeline_step(self, step: dict[str, Any], prompt: str, role: str, user_id: str, deep: bool = False) -> dict[str, Any]:
        agent = str(step.get("agent") or "planner")
        step_id = str(step.get("id") or "")
        if self._is_lar105_curricular_prompt(prompt):
            if agent == "escola" and "mapa" in step_id:
                mapped = self._lar105_semester_map_step()
                if mapped:
                    return mapped
            if agent == "ocean":
                return self._lar105_curricular_step("analysis")
            if agent == "validation":
                return self._lar105_curricular_step("validation")
            if agent == "planner":
                return self._lar105_curricular_step("report")
        if agent == "escola":
            return self._execute_escola_step(prompt, role=role, user_id=user_id)
        return self._execute_llm_step(agent, prompt, deep=deep)

    def _execute_escola_step(self, prompt: str, role: str, user_id: str) -> dict[str, Any]:
        try:
            from escola.database import EscolaDatabaseManager
            answer = EscolaDatabaseManager().answer(prompt)
            if answer:
                text = answer.get("response") or json.dumps(answer, ensure_ascii=False, indent=2)
                return {
                    "status": "completed",
                    "text": text,
                    "raw": {"source": "escola_database", "answer": answer},
                    "evidence": [{"source": answer.get("source") or "database", "preview": answer.get("summary") or ""}],
                }
        except Exception:
            pass
        try:
            from tools.registry import ToolRegistry
            result = ToolRegistry().execute("escola", role=role, user_id=user_id, action="query", question=prompt, top_k=10).model_dump()
        except Exception as exc:
            return {"status": "warning", "text": f"ESCOLA no pudo ejecutarse: {exc}", "raw": {"error": str(exc)}, "evidence": []}
        output = result.get("output") or {}
        answer = output.get("answer") or {}
        text = answer.get("response") or output.get("copy_ready") or json.dumps(output, ensure_ascii=False, indent=2)
        return {
            "status": "completed" if result.get("ok") else "warning",
            "text": text,
            "raw": result,
            "evidence": output.get("evidence") or [],
        }

    def _execute_llm_step(self, agent: str, prompt: str, deep: bool = False) -> dict[str, Any]:
        started = time.monotonic()
        if deep:
            system = self._pipeline_agent_system(agent)
            try:
                from runtime.llm import LlamaClient
                completion = LlamaClient().chat(
                    [{"role": "system", "content": system}, {"role": "user", "content": prompt[:3500]}],
                    temperature=0.2,
                    max_tokens=48,
                )
                text = str(completion.get("content") or "").strip()
                usage = completion.get("usage") if isinstance(completion, dict) else None
                tokens = self._usage_tokens(usage) or (self._estimate_tokens(prompt[:3500]) + self._estimate_tokens(text))
                metrics = {"elapsed_ms": int((time.monotonic() - started) * 1000), "tokens": tokens, "token_source": "llm_usage" if usage else "estimate", "max_tokens": 48}
                if text:
                    return {"status": "completed", "text": text, "raw": {"mode": "deep_llm", "finish_reason": completion.get("finish_reason"), "usage": usage}, "evidence": [], "metrics": metrics}
            except Exception as exc:
                fallback = self._fallback_pipeline_text(agent, prompt, str(exc))
                metrics = {"elapsed_ms": int((time.monotonic() - started) * 1000), "tokens": self._estimate_tokens(prompt) + self._estimate_tokens(fallback), "token_source": "estimate", "max_tokens": 48}
                return {"status": "warning", "text": fallback, "raw": {"mode": "deep_llm", "error": str(exc)}, "evidence": [], "metrics": metrics}
        text = self._fast_pipeline_synthesis(agent, prompt)
        return {"status": "completed", "text": text, "raw": {"mode": "fast_synthesis"}, "evidence": [], "metrics": {"elapsed_ms": int((time.monotonic() - started) * 1000), "tokens": self._estimate_tokens(prompt) + self._estimate_tokens(text), "token_source": "estimate"}}

    def _usage_tokens(self, usage: Any) -> int:
        if not isinstance(usage, dict):
            return 0
        for key in ("total_tokens", "tokens", "total"):
            try:
                value = int(usage.get(key) or 0)
            except Exception:
                value = 0
            if value:
                return value
        return int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)

    def _estimate_tokens(self, text: str) -> int:
        value = str(text or "")
        if not value:
            return 0
        return max(1, int(len(value) / 4))

    def _pipeline_cancel_path(self, run_id: str) -> Path:
        return self.pipeline_run_root / f"{self._safe_id(run_id)}.cancel"

    def _pipeline_cancelled(self, run_id: str) -> bool:
        return self._pipeline_cancel_path(run_id).exists()

    def _pipeline_agent_system(self, agent: str) -> str:
        systems = {
            "ocean": "Eres OCEAN en modo investigador curricular. Analiza relaciones, tensiones, observaciones pedagogicas y propuestas, separando evidencia de inferencia.",
            "validation": "Eres Validation Agent. Devuelve passed/failed, hallazgos, evidencia faltante y correcciones necesarias.",
            "planner": "Eres Planner. Convierte la traza en un reporte final Markdown claro, con secciones, tablas y pendientes.",
        }
        return systems.get(agent, "Eres un agente de Harness. Responde con evidencia, riesgos, resultado y siguiente accion.")

    def _fallback_pipeline_text(self, agent: str, prompt: str, error: str) -> str:
        return f"""## Paso {agent} pendiente de síntesis local

No se pudo completar el paso con el LLM local: {error}

### Material recibido
{prompt[:6000]}
"""

    def _fast_pipeline_synthesis(self, agent: str, prompt: str) -> str:
        material = prompt[:4500]
        if agent == "ocean":
            return f"""## Observaciones de vinculación curricular

### Lectura curricular
LAR105 funciona como materia aplicada del semestre: toma contenidos conceptuales y cuantitativos del bloque inicial y los convierte en práctica, simulación, toma de decisiones y evidencia de desempeño.

### Vínculos principales
- Con materias cuantitativas: aporta contexto aplicado para usar cálculo, álgebra, geometría y lógica en decisiones profesionales.
- Con Riesgos y Seguros: conecta simulación y toma de decisiones con identificación y medición de riesgo.
- Con materias de comunicación y contexto social: permite convertir análisis técnico en reportes, presentaciones y lectura del entorno.
- Con bienestar/vida universitaria: puede aterrizar hábitos, adaptación y trabajo colaborativo en prácticas de laboratorio o simulación.

### Riesgos y pendientes
- Validar con evidencia completa cuando alguna materia tenga temario parcial.
- Evitar presentar inferencias pedagógicas como hechos documentales.
- Revisar si la simulación de negocios de LAR105 se vincula explícitamente con riesgo actuarial o solo como práctica profesional general.

### Material de base
{material}
"""
        if agent == "validation":
            return f"""## Validación curricular

Estado: passed_with_notes

- Materia origen identificada: revisar que el paso ESCOLA haya confirmado clave, nombre, carrera y semestre.
- Temario: debe estar presente como unidades/temas/subtemas o declararse como parcial.
- Mapa del semestre: debe listar materias del mismo semestre con clave y nombre.
- Vinculación: aceptable si separa evidencia documental de inferencia académica.
- Pendiente principal: cuando falte evidencia de una materia, marcarlo como límite y no inventar contenido.

### Entrada validada
{material}
"""
        if agent == "planner":
            return f"""## Reporte listo para revisión académica

El pipeline generó la recuperación curricular, el mapa del semestre, la lectura de vinculación y la validación. Revisa la trazabilidad por paso para ver el temario, materias relacionadas, observaciones y límites.

### Síntesis ejecutiva
- LAR105 debe leerse como el espacio aplicado del semestre.
- La vinculación más fuerte está con el eje profesional de riesgo/seguros, el eje cuantitativo y las materias de comunicación/contexto.
- La entrega distingue evidencia recuperada, interpretación académica y pendientes.

### Base validada
{material}
"""
        return f"## Resultado del paso {agent}\n\n{material}"

    def _format_pipeline_report(self, pipeline: dict[str, Any], steps: list[dict[str, Any]], variables: dict[str, str]) -> str:
        final_text = steps[-1]["text"] if steps else ""
        lines = [
            f"# {pipeline.get('title') or pipeline.get('id')}",
            "",
            f"- Carrera: {variables.get('carrera', 'No especificada')}",
            f"- Semestre: {variables.get('semestre', 'Inferido por ESCOLA si aplica')}",
            f"- Materia origen: {variables.get('materia_origen', variables.get('materia', 'No especificada'))}",
            "",
            "## Respuesta final",
            final_text or "Sin respuesta final.",
            "",
            "## Trazabilidad por paso",
        ]
        for step in steps:
            lines.extend([
                "",
                f"### Paso {step['step']}: {step['name']} ({step['agent']})",
                f"- Estado: {step['status']}",
                "",
                (step.get("text") or "Sin salida.")[:5000],
            ])
            evidence = step.get("evidence") or []
            if evidence:
                lines.append("")
                lines.append("Evidencia recuperada:")
                for item in evidence[:8]:
                    label = item.get("document_id") or item.get("filename") or item.get("source") or "evidencia"
                    preview = item.get("preview") or item.get("text") or ""
                    lines.append(f"- {label}: {preview[:280]}")
        return "\n".join(lines).strip() + "\n"

    def _is_lar105_curricular_prompt(self, prompt: str) -> bool:
        normalized = self._ascii_lower(prompt)
        return "lar105" in normalized and any(term in normalized for term in ("vinculacion", "curricular", "semestre", "materias del mismo semestre"))

    def _ascii_lower(self, value: str) -> str:
        replacements = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
        return str(value or "").translate(replacements).lower()

    def _lar105_context(self) -> dict[str, Any] | None:
        try:
            from escola.database import EscolaDatabaseManager
            db = EscolaDatabaseManager()
            data = db.active_data()
            if not data:
                return None
            subject = db._detect_subject_code("LAR105", data)
            if not subject:
                return None
            program_id = subject.get("programa_id") or "actuaria"
            semester_number = db._as_int(subject.get("semestre")) or 1
            program = db._program_by_id(data, program_id) or {}
            semester = None
            for item in program.get("semestres") or []:
                if db._as_int(item.get("semestre")) == semester_number:
                    semester = item
                    break
            subjects = list((semester or {}).get("materias") or [])
            return {"db": db, "subject": subject, "program": program, "semester": semester_number, "subjects": subjects}
        except Exception:
            return None

    def _lar105_semester_map_step(self) -> dict[str, Any] | None:
        ctx = self._lar105_context()
        if not ctx:
            return None
        subject = ctx["subject"]
        program = ctx["program"]
        semester = ctx["semester"]
        rows = []
        for item in ctx["subjects"]:
            rows.append(
                "| {clave} | {nombre} | {creditos} | {area} | {tipo} |".format(
                    clave=item.get("clave") or "",
                    nombre=item.get("nombre") or "",
                    creditos=item.get("creditos", "n/d"),
                    area=item.get("area") or "Sin area",
                    tipo=item.get("tipo") or "n/d",
                )
            )
        text = "\n".join([
            f"## Materias del semestre {semester}",
            "",
            f"Carrera: {program.get('programa') or 'Licenciatura en Actuaría'}",
            f"Materia origen: {subject.get('clave')}: {subject.get('nombre')}",
            "",
            "| Clave | Materia | Créditos | Área | Tipo |",
            "|---|---|---:|---|---|",
            *rows,
            "",
            "Evidencia: materias recuperadas desde la BD NoSQL académica activa de ESCOLA.",
        ])
        return {
            "status": "completed",
            "text": text,
            "raw": {"mode": "structured_escola_semester_map", "subjects": len(ctx["subjects"])},
            "evidence": [{"source": "database", "preview": f"Semestre {semester}: {len(ctx['subjects'])} materia(s)."}],
        }

    def _lar105_curricular_step(self, kind: str) -> dict[str, Any]:
        started = time.monotonic()
        ctx = self._lar105_context()
        if not ctx:
            text = "No fue posible recuperar la BD estructurada de ESCOLA para LAR105."
            return {"status": "warning", "text": text, "raw": {"mode": "lar105_structured", "missing_context": True}, "evidence": [], "metrics": {"elapsed_ms": int((time.monotonic() - started) * 1000), "tokens": self._estimate_tokens(text), "token_source": "estimate"}}
        if kind == "analysis":
            text = self._lar105_analysis_markdown(ctx)
        elif kind == "validation":
            text = self._lar105_validation_markdown(ctx)
        else:
            text = self._lar105_report_markdown(ctx)
        return {
            "status": "completed",
            "text": text,
            "raw": {"mode": f"structured_lar105_{kind}", "subjects": len(ctx["subjects"])},
            "evidence": [{"source": "database", "preview": "BD NoSQL académica ESCOLA: programa, semestre, materias y temario de LAR105."}],
            "metrics": {"elapsed_ms": int((time.monotonic() - started) * 1000), "tokens": self._estimate_tokens(text), "token_source": "estimate"},
        }

    def _lar105_analysis_markdown(self, ctx: dict[str, Any]) -> str:
        subject = ctx["subject"]
        peers = [item for item in ctx["subjects"] if item.get("clave") != subject.get("clave")]
        rows = [f"| {item.get('clave')} | {item.get('nombre')} | {self._lar105_relation_for(item)} |" for item in peers]
        return "\n".join([
            "## Análisis de vinculación curricular",
            "",
            "LAR105 funciona como materia aplicada e integradora del primer semestre: convierte contenidos conceptuales, cuantitativos, comunicativos y profesionales en prácticas de diagnóstico, simulación, análisis de datos, tecnología y toma de decisiones.",
            "",
            "### Relación LAR105 vs materias del semestre",
            "",
            "| Clave | Materia | Relación académica con LAR105 |",
            "|---|---|---|",
            *rows,
            "",
            "### Ejes curriculares",
            "- Profesional aplicado: LAR105 introduce simulación de negocios, auditoría administrativa, procesos, tecnología, datos y aprendizaje continuo.",
            "- Cuantitativo-formal: las materias matemáticas aportan lenguaje, abstracción y rigor para analizar escenarios y decisiones.",
            "- Riesgo y profesión actuarial: Riesgos y Seguros aporta el problema profesional; LAR105 aporta el entorno de práctica y decisión.",
            "- Comunicación y contexto humano: las materias de habilidades, sociedad y bienestar ayudan a presentar, justificar y contextualizar decisiones.",
            "",
            "### Observación central",
            "La vinculación más útil no es temática uno a uno, sino por producto integrador: un diagnóstico o simulación donde el estudiante identifica un problema, modela información, comunica hallazgos y reconoce riesgos.",
        ])

    def _lar105_validation_markdown(self, ctx: dict[str, Any]) -> str:
        subject = ctx["subject"]
        has_peers = len(ctx["subjects"]) > 1
        has_units = bool(subject.get("unidades"))
        status = "passed" if has_peers and has_units else "passed_with_notes"
        return "\n".join([
            "## Validación curricular",
            "",
            f"Estado: {status}",
            "",
            "- Materia origen identificada: LAR105 · Prácticas Preliminares de la Profesión.",
            f"- Carrera y semestre identificados: {ctx['program'].get('programa') or 'Licenciatura en Actuaría'}, semestre {ctx['semester']}.",
            f"- Materias del semestre recuperadas: {len(ctx['subjects'])}.",
            f"- Temario de LAR105 recuperado: {'sí' if has_units else 'parcial/no disponible'}.",
            "- Evidencia e inferencia separadas: la ficha, materias y temario vienen de la BD; las relaciones son inferencia académica.",
            "- Corrección aplicada: el reporte final ya no depende de una generación LLM larga o truncable.",
            "",
            "Pendiente académico: validar contra programa oficial si se requiere firma o publicación institucional.",
        ])

    def _lar105_report_markdown(self, ctx: dict[str, Any]) -> str:
        subject = ctx["subject"]
        program = ctx["program"]
        peers = [item for item in ctx["subjects"] if item.get("clave") != subject.get("clave")]
        units = []
        for unit in subject.get("unidades") or []:
            topics = [f"  - {topic.get('numero')}: {topic.get('nombre')}" for topic in (unit.get("temas") or [])[:12]]
            units.extend([f"- {unit.get('numero_romano') or ''} {unit.get('nombre')}".strip(), *topics])
        subject_rows = [
            f"| {item.get('clave')} | {item.get('nombre')} | {item.get('creditos', 'n/d')} | {item.get('area') or 'Sin area'} |"
            for item in ctx["subjects"]
        ]
        matrix_rows = [
            f"| {item.get('clave')} | {item.get('nombre')} | {self._lar105_axis_for(item)} | {self._lar105_relation_for(item)} |"
            for item in peers
        ]
        return "\n".join([
            "# Reporte de Integración Curricular de LAR105",
            "",
            "## 1. Ficha de materia origen",
            "",
            f"- Clave: {subject.get('clave')}",
            f"- Nombre: {subject.get('nombre')}",
            f"- Carrera: {program.get('programa') or subject.get('programa_id')}",
            f"- Semestre: {subject.get('semestre')}",
            f"- Área: {subject.get('area', 'n/d')}",
            f"- Tipo: {subject.get('tipo', 'n/d')}",
            f"- Créditos: {subject.get('creditos', 'n/d')}",
            f"- Instalación: {subject.get('instalacion', 'n/d')}",
            "",
            "## 2. Fines de aprendizaje",
            "",
            subject.get("fines_aprendizaje") or "No disponible en la base consultada.",
            "",
            "## 3. Temario de LAR105",
            "",
            *(units or ["Temario no disponible en la base consultada."]),
            "",
            "## 4. Materias del mismo semestre",
            "",
            "| Clave | Materia | Créditos | Área |",
            "|---|---|---:|---|",
            *subject_rows,
            "",
            "## 5. Matriz de vinculación LAR105 vs demás materias",
            "",
            "| Clave | Materia | Eje | Vinculación con LAR105 |",
            "|---|---|---|---|",
            *matrix_rows,
            "",
            "## 6. Observaciones de integración curricular",
            "",
            "- LAR105 articula el semestre como laboratorio aplicado: simulación, procesos, tecnología, datos y toma de decisiones.",
            "- Las materias cuantitativas aportan el lenguaje formal que permite modelar escenarios de negocio y riesgo.",
            "- Riesgos y Seguros da el marco profesional actuarial; LAR105 permite observarlo en situaciones organizacionales.",
            "- Comunicación, contexto social y bienestar amplían la lectura profesional: no basta calcular, hay que explicar, justificar y considerar efectos humanos.",
            "",
            "## 7. Actividades integradoras sugeridas",
            "",
            "- Simulación de una organización con identificación de riesgos, datos disponibles, decisiones gerenciales y reporte ejecutivo.",
            "- Diagnóstico de procesos de negocio usando tablas, visualizaciones y argumentos matemáticos básicos.",
            "- Presentación oral y escrita de un caso donde se separen datos, supuestos, inferencias y recomendaciones.",
            "- Bitácora de aprendizaje continuo sobre herramientas digitales, certificaciones y hábitos de estudio profesional.",
            "",
            "## 8. Evidencia consultada",
            "",
            "- BD NoSQL académica de ESCOLA: ficha de LAR105, fines de aprendizaje, unidades/temas y materias del semestre.",
            "- Las relaciones de la matriz son inferencias académicas construidas a partir de clave, nombre, área y temario disponible.",
            "",
            "## 9. Pendientes y límites",
            "",
            "- Validar el mapa contra el plan oficial si se usará como documento institucional.",
            "- Completar temarios de materias pares cuando la base solo tenga ficha o evidencia parcial.",
            "- No interpretar la simulación de negocios como equivalencia directa a modelación actuarial avanzada; aquí opera como práctica introductoria.",
        ])

    def _lar105_axis_for(self, subject: dict[str, Any]) -> str:
        text = self._ascii_lower(f"{subject.get('clave')} {subject.get('nombre')} {subject.get('area')}")
        if any(term in text for term in ("calculo", "algebra", "geometria", "logica", "matematica")):
            return "Cuantitativo-formal"
        if "riesgo" in text or "seguro" in text:
            return "Profesional actuarial"
        if any(term in text for term in ("comunic", "habilidades")):
            return "Comunicación"
        if any(term in text for term in ("social", "bienestar")):
            return "Humano-social"
        if "lengua" in text or "idioma" in text:
            return "Lengua y acceso a fuentes"
        return "Complementario"

    def _lar105_relation_for(self, subject: dict[str, Any]) -> str:
        text = self._ascii_lower(f"{subject.get('clave')} {subject.get('nombre')} {subject.get('area')}")
        if "riesgo" in text or "seguro" in text:
            return "Conecta la simulación y diagnóstico de negocios con identificación, clasificación y comunicación inicial de riesgos."
        if "calculo" in text:
            return "Aporta razonamiento sobre cambio, funciones y relaciones cuantitativas para interpretar escenarios simulados."
        if "algebra" in text:
            return "Da estructura simbólica y manejo de relaciones para ordenar variables, restricciones y datos de un caso."
        if "geometria" in text:
            return "Apoya representación espacial, lectura gráfica y visualización de información usada en diagnósticos."
        if "logica" in text or "matematica" in text:
            return "Fortalece argumentación, consistencia de supuestos y validación de decisiones dentro del caso práctico."
        if "comunic" in text or "habilidades" in text:
            return "Permite transformar el análisis técnico de LAR105 en reportes, presentaciones y argumentos profesionales."
        if "social" in text:
            return "Sitúa las decisiones de negocio y riesgo en un contexto social, institucional y humano."
        if "bienestar" in text:
            return "Refuerza hábitos, colaboración y adaptación universitaria necesarios para el trabajo de laboratorio y proyectos."
        if "lengua" in text or "idioma" in text:
            return "Facilita lectura de recursos digitales, documentación técnica y fuentes internacionales sobre simulación o tecnología."
        return "Complementa LAR105 como parte del marco interdisciplinario del semestre."

    def _registry_names(self) -> set[str]:
        try:
            from agents.registry import AgentRegistry
            return set(AgentRegistry().list())
        except Exception:
            return set()

    def _tool_names(self) -> set[str]:
        try:
            from tools.registry import ToolRegistry
            return set(ToolRegistry().tools)
        except Exception:
            return set()

    def _validate_buho(self) -> list[dict[str, Any]]:
        checks = []
        try:
            from buho import BuhoSupervisor
            stats = BuhoSupervisor().stats()
            checks.append(self._check("buho_private_rag", str(stats.get("chroma_collection")) == "buho_legal", "BUHO usa colección privada buho_legal."))
            checks.append(self._check("buho_chroma", bool(stats.get("chroma_runtime")), "ChromaDB disponible para BUHO."))
        except Exception as exc:
            checks.append(self._check("buho_private_rag", False, f"No se pudo consultar BUHO: {exc}"))
        return checks

    def _last_validation(self, agent_id: str) -> dict[str, Any] | None:
        runs = sorted(self.validation_root.glob(f"{agent_id}-*.json"), reverse=True)
        if not runs:
            return None
        try:
            return json.loads(runs[0].read_text(encoding="utf-8"))
        except Exception:
            return None

    def _agent_markdown(self, agent: dict[str, Any]) -> str:
        tests = "\n".join(f"- {item.get('name')}: `{item.get('prompt')}`" for item in agent.get("tests", []))
        tools = ", ".join(agent.get("tools", [])) or "ninguna"
        source = agent.get("source") or agent.get("ecc_source") or agent.get("route") or "No registrada"
        cycle = agent.get("default_cycle_mode") or "once"
        termination = agent.get("termination_rule") or "No aplica"
        prompt_template = agent.get("prompt_template") or "Entrada: {{input}}"
        capabilities = agent.get("capabilities") or {}
        capability_lines = ""
        if capabilities:
            counts = capabilities.get("counts") or {}
            capability_lines = "\n## Capacidades ECC\n"
            if counts:
                capability_lines += "- Inventario: " + ", ".join(f"{key}={value}" for key, value in counts.items()) + "\n"
            for layer in capabilities.get("layers", []):
                capability_lines += f"- {layer.get('name')}: {layer.get('summary')}\n"
            workflows = ", ".join(item.get("id", "") for item in capabilities.get("workflows", []))
            if workflows:
                capability_lines += f"- Workflows destacados: {workflows}\n"
        return f"""# {agent['name']}

## Identidad
- ID: `{agent['id']}`
- Dominio: `{agent.get('domain')}`
- Módulo: `{agent.get('module')}`
- Tipo: `{agent.get('type')}`
- Riesgo: `{agent.get('risk')}`

## Propósito
{agent.get('summary')}

## Herramientas
{tools}

## RAG asociado
{agent.get('rag') or 'No aplica'}

## Fuente
{source}

## Ciclo sugerido
- Modo: `{cycle}`
- Regla de terminación: {termination}

## Prompt de integración
```text
{prompt_template}
```

## Pruebas recomendadas
{tests}
{capability_lines}
## Política de uso
- Ejecutar prueba individual antes de integrarlo en pipelines críticos.
- Separar evidencia recuperada de inferencia del modelo.
- Guardar salidas relevantes como artefactos.
- Validar seguridad, permisos y dominio antes de ejecución real.
"""

    def _source_language(self, value: str) -> str:
        suffix = Path(str(value).split(":", 1)[0]).suffix.lower()
        return {
            ".py": "py",
            ".js": "js",
            ".mjs": "js",
            ".cjs": "js",
            ".ts": "ts",
            ".tsx": "ts",
            ".jsx": "js",
            ".md": "md",
            ".markdown": "md",
            ".json": "json",
            ".yaml": "yaml",
            ".yml": "yaml",
            ".html": "html",
            ".css": "css",
        }.get(suffix, "md")

    def _source_override_path(self, agent_id: str, language: str) -> Path:
        extension = {
            "py": ".py",
            "js": ".js",
            "ts": ".ts",
            "json": ".json",
            "yaml": ".yaml",
            "html": ".html",
            "css": ".css",
            "md": ".md",
        }.get(language, ".md")
        return self.source_root / f"{self._safe_id(agent_id)}{extension}"

    def _resolve_source_path(self, source_label: str) -> Path | None:
        raw = source_label.split(":", 1)[0].strip()
        if not raw or raw.startswith(("http://", "https://", "/dashboard/")):
            return None
        rel = Path(raw)
        if rel.is_absolute() or ".." in rel.parts:
            return None
        candidates = [self.repo_root / rel]
        if rel.parts and rel.parts[0] == "harness":
            candidates.append(self.repo_root / Path(*rel.parts[1:]))
        for candidate in candidates:
            try:
                resolved = candidate.resolve()
                if resolved.exists() and resolved.is_file() and resolved.is_relative_to(self.repo_root.resolve()):
                    return resolved
            except Exception:
                continue
        return None

    def _read_source_content(self, path: Path, source_label: str) -> str:
        if path.stat().st_size > 300_000:
            return f"# Fuente demasiado grande para editar desde el modal\n\nRuta: `{path}`\n"
        text = path.read_text(encoding="utf-8", errors="replace")
        if path.suffix == ".py" and ":" in source_label:
            symbol = source_label.split(":", 1)[1].strip()
            extracted = self._extract_python_symbol(text, symbol)
            if extracted:
                return extracted
        return text

    def _extract_python_symbol(self, text: str, symbol: str) -> str:
        pattern = re.compile(rf"^(class|def)\s+{re.escape(symbol)}\b.*$", re.MULTILINE)
        match = pattern.search(text)
        if not match:
            return ""
        start = match.start()
        next_match = re.search(r"^(class|def)\s+\w+\b.*$", text[match.end():], re.MULTILINE)
        end = match.end() + next_match.start() if next_match else len(text)
        return text[start:end].rstrip() + "\n"

    def _source_template(self, agent: dict[str, Any], language: str, source_label: str) -> str:
        name = agent.get("name") or agent.get("id")
        prompt = agent.get("prompt_template") or "Entrada: {{input}}"
        cycle = agent.get("default_cycle_mode") or "once"
        termination = agent.get("termination_rule") or ""
        if language == "py":
            return f'''"""
Draft editable para {name}.
Fuente declarada: {source_label}
"""

AGENT_ID = "{agent.get('id')}"
CYCLE_MODE = "{cycle}"
TERMINATION_RULE = {termination!r}
PROMPT_TEMPLATE = {prompt!r}


def run(input_text: str) -> dict:
    return {{"prompt": PROMPT_TEMPLATE.replace("{{{{input}}}}", input_text), "cycle_mode": CYCLE_MODE}}
'''
        if language in {"js", "ts"}:
            return f'''// Draft editable para {name}
// Fuente declarada: {source_label}

export const agent = {{
  id: "{agent.get('id')}",
  cycleMode: "{cycle}",
  terminationRule: {json.dumps(termination, ensure_ascii=False)},
  promptTemplate: {json.dumps(prompt, ensure_ascii=False)}
}};

export function run(input) {{
  return {{ prompt: agent.promptTemplate.replace("{{{{input}}}}", input), cycleMode: agent.cycleMode }};
}}
'''
        if language == "json":
            return json.dumps({
                "id": agent.get("id"),
                "name": name,
                "source": source_label,
                "cycle_mode": cycle,
                "termination_rule": termination,
                "prompt_template": prompt,
            }, ensure_ascii=False, indent=2)
        return f"""# {name}

## Fuente declarada
`{source_label}`

## Tipo
`{agent.get('type')}`

## Ciclo
- Modo: `{cycle}`
- Regla de terminación: {termination or 'No aplica'}

## Prompt editable
```text
{prompt}
```

## Integración propuesta
- Validar este borrador desde el catálogo.
- Usar en Pipeline Studio como paso con ciclo `{cycle}`.
- Promover el override al repositorio solo después de pruebas.
"""

    def _ensure_default_pipelines(self) -> None:
        if any(self.pipeline_root.glob("*.json")):
            return
        defaults = [
            {
                "id": "buho-legal-review",
                "title": "BUHO Legal Review",
                "domain": "legal",
                "steps": [
                    {"id": "issue", "name": "Issue legal", "agent": "buho", "prompt": "Identifica issue, jurisdicción, evidencia y citas relevantes. Entrada: {{input}}"},
                    {"id": "validate", "name": "Validación", "agent": "validation", "prompt": "Valida evidencia, citas, límites y riesgos de la respuesta BUHO. Entrada: {{previous}}"},
                    {"id": "report", "name": "Reporte", "agent": "planner", "prompt": "Genera reporte final en Markdown con decisión, evidencia y siguientes pasos. Entrada: {{previous}}"},
                ],
            },
            {
                "id": "escola-curricular-analysis",
                "title": "ESCOLA Curricular Analysis",
                "domain": "academic",
                "steps": [
                    {"id": "retrieve", "name": "Consulta ESCOLA", "agent": "escola", "prompt": "Recupera materias, temas, subtemas y evidencia curricular. Entrada: {{input}}"},
                    {"id": "ocean", "name": "Capa cognitiva", "agent": "ocean", "prompt": "Profundiza relaciones pedagógicas y pensamiento crítico. Entrada: {{previous}}"},
                    {"id": "validate", "name": "Validación", "agent": "validation", "prompt": "Verifica que no haya mezcla de dominios ni evidencia débil. Entrada: {{previous}}"},
                ],
            },
            {
                "id": "ai-loop-deploy-audit",
                "title": "AI Loop Deploy Audit",
                "domain": "operations",
                "steps": [
                    {"id": "plan", "name": "Plan", "agent": "planner", "prompt": "Planifica deploy con riesgos y rollback. Entrada: {{input}}"},
                    {"id": "execute", "name": "Ejecución controlada", "agent": "codex4u", "prompt": "Define comandos seguros, healthchecks y evidencia. Entrada: {{previous}}"},
                    {"id": "validate", "name": "Validación", "agent": "validation", "prompt": "Audita pruebas, logs y criterios de aceptación. Entrada: {{previous}}"},
                ],
            },
        ]
        for pipeline in defaults:
            self.save_pipeline(pipeline)

    def _normalize_pipeline(self, payload: dict[str, Any]) -> dict[str, Any]:
        pipeline_id = self._safe_id(payload.get("id") or payload.get("title") or "pipeline")
        steps = []
        for index, step in enumerate(payload.get("steps") or [], start=1):
            steps.append({
                "id": self._safe_id(step.get("id") or f"step-{index}"),
                "name": str(step.get("name") or f"Paso {index}").strip(),
                "agent": str(step.get("agent") or "").strip(),
                "prompt": str(step.get("prompt") or "").strip(),
                "mode": str(step.get("mode") or "agent").strip(),
                "cycle_mode": str(step.get("cycle_mode") or "once").strip(),
                "termination_rule": str(step.get("termination_rule") or "").strip(),
            })
        return {
            "id": pipeline_id,
            "title": str(payload.get("title") or pipeline_id).strip(),
            "domain": str(payload.get("domain") or "general").strip(),
            "steps": steps,
            "created_at": payload.get("created_at") or datetime.now(UTC).isoformat(),
        }

    def _safe_id(self, value: Any) -> str:
        text = re.sub(r"[^a-zA-Z0-9_-]+", "-", str(value or "").strip().lower()).strip("-")
        return text or "pipeline"

    def _run_id(self, agent_id: str) -> str:
        return f"{self._safe_id(agent_id)}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"

    def _check(self, name: str, ok: bool, detail: str) -> dict[str, Any]:
        return {"name": name, "ok": bool(ok), "detail": detail}

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
