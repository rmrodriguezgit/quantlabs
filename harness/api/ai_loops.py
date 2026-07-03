from __future__ import annotations

import json
import os
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, request

from agents.registry import AgentRegistry
from api.auth import rate_limit, require_auth
from config import settings
from orchestrator.engine import HarnessEngine
from tools.registry import ToolRegistry


ROOT = Path(os.environ.get("QUANTLAB_ROOT", "/home/quantlab/quantlab-ai-capital"))
MEMORY_DIR = Path(os.environ.get("QUANTLAB_AI_MEMORY", ROOT / "memory" / "ai_loops"))

loops_bp = Blueprint("ai_loops", __name__)
_jobs: dict[str, dict[str, Any]] = {}
_engine = HarnessEngine()
_agents = AgentRegistry()
_tools = ToolRegistry()


AGENT_CATALOG: dict[str, dict[str, Any]] = {
    "planner": {
        "label": "Planner",
        "category": "Orquestación",
        "summary": "Convierte objetivos ambiguos en planes verificables, riesgos y siguiente paso.",
        "best_for": ["arquitectura", "priorización", "diseño de procesos", "handoffs"],
    },
    "coding": {
        "label": "Coding",
        "category": "Ingeniería",
        "summary": "Implementación técnica, cambios pequeños, pruebas, refactor y revisión de código.",
        "best_for": ["backend", "frontend", "tests", "notebooks GPU"],
    },
    "codex4u": {
        "label": "Codex4U",
        "category": "Infra",
        "summary": "Servidor Ubuntu, Docker, nginx, shell, servicios, permisos y rollback.",
        "best_for": ["deploy", "operación", "nginx", "Docker", "healthchecks"],
    },
    "file_analyst": {
        "label": "File Analyst",
        "category": "Documentos",
        "summary": "Análisis privado de archivos, riesgos, conclusiones y plan de acción.",
        "best_for": ["documentos", "contratos", "auditoría documental", "resúmenes"],
    },
    "finance": {
        "label": "Finance",
        "category": "Finanzas",
        "summary": "Datos financieros, valoración, indicadores y análisis de mercado tradicional.",
        "best_for": ["acciones", "DCF", "Sharpe", "series financieras"],
    },
    "polymrkt": {
        "label": "Polymarket",
        "category": "Trading",
        "summary": "BTC Up/Down 5m/15m, Chainlink, CLOB, edge, Kelly y evidencia de NO TRADE.",
        "best_for": ["Polymarket", "BTC", "señales", "paper trading", "riesgo"],
    },
    "dexter": {
        "label": "Dexter",
        "category": "Research",
        "summary": "Research financiero contextual con tickers, horizonte y artefactos.",
        "best_for": ["macro", "contexto financiero", "BTC-USD", "tesis"],
    },
    "research": {
        "label": "Research",
        "category": "Research",
        "summary": "Investigación estructurada, síntesis, hipótesis, fuentes y reporte.",
        "best_for": ["investigación profunda", "síntesis", "fuentes", "reportes"],
    },
    "validation": {
        "label": "Validation",
        "category": "Calidad",
        "summary": "Verificación cruzada, pruebas, evidencia, logs y criterios de aceptación.",
        "best_for": ["QA", "auditoría", "evidencia", "riesgos", "regresión"],
    },
    "execution": {
        "label": "Execution",
        "category": "Operación",
        "summary": "Ejecución operativa con checks, comandos controlados y validación posterior.",
        "best_for": ["runbooks", "operación", "automatización", "acciones controladas"],
    },
}


ECC_WORKFLOW_CATALOG = [
    {"id": "verification-loop", "title": "Verification Loop", "agent": "validation", "category": "Calidad", "summary": "Build, pruebas, lint, seguridad, diffs, riesgos y evidencia."},
    {"id": "security-review", "title": "Security Review", "agent": "validation", "category": "Seguridad", "summary": "Auth, permisos, secretos, datos sensibles y superficie expuesta."},
    {"id": "code-review", "title": "Code Review", "agent": "coding", "category": "Revisión", "summary": "Bugs, regresiones, mantenibilidad y pruebas faltantes."},
    {"id": "harness-optimizer", "title": "Harness Optimizer", "agent": "planner", "category": "Agentes", "summary": "Agentes, memoria, herramientas, UI, observabilidad y continuidad."},
    {"id": "agentic-engineering", "title": "Agentic Engineering", "agent": "planner", "category": "Arquitectura", "summary": "Roles, contexto, memoria, verificaciones, handoffs y métricas."},
    {"id": "frontend-patterns", "title": "Frontend Patterns", "agent": "coding", "category": "Frontend", "summary": "UX, layout, responsive, estados, accesibilidad y rendimiento percibido."},
    {"id": "backend-patterns", "title": "Backend Patterns", "agent": "coding", "category": "Backend", "summary": "Contratos, validación, persistencia, errores, seguridad y trazabilidad."},
    {"id": "tdd-workflow", "title": "TDD Workflow", "agent": "coding", "category": "Testing", "summary": "Pruebas primero, casos borde, implementación mínima y refactor."},
    {"id": "deployment-patterns", "title": "Deployment Patterns", "agent": "codex4u", "category": "Deploy", "summary": "Health checks, rollback, cache, logs y validación pública."},
    {"id": "cost-aware-llm-pipeline", "title": "Cost Aware LLM Pipeline", "agent": "planner", "category": "LLM", "summary": "Prompts, tokens, modelos, caching, batching, calidad y costos."},
    {"id": "rag-ingestion-pipeline", "title": "RAG Ingestion Pipeline", "agent": "file_analyst", "category": "RAG", "summary": "Normaliza cualquier fuente antes de LangChain + ChromaDB: schema, chunks, metadata, embeddings, consulta y evidencia."},
]


COMPONENT_CATALOG = [
    {"id": "quantlabs", "title": "QuantLabs completo", "agent": "planner", "route": "/dashboard/", "scope": "Plataforma completa, servicios, dashboards y despliegue."},
    {"id": "harness", "title": "Harness", "agent": "planner", "route": "/dashboard/harness/", "scope": "Agentes, herramientas, memoria, conversaciones y proyectos."},
    {"id": "escola", "title": "ESCOLA", "agent": "planner", "route": "/dashboard/escola/", "scope": "Currícula, materias, evidencias y análisis pedagógico."},
    {"id": "ocean", "title": "OCEAN", "agent": "planner", "route": "/dashboard/ocean/", "scope": "Especialistas cognitivos, salud, prompts y continuidad."},
    {"id": "polymarket", "title": "Polymarket", "agent": "polymrkt", "route": "/dashboard/polymarket/", "scope": "BTC Up/Down, Chainlink, señales, riesgo, Kelly y auditoría."},
    {"id": "validation", "title": "Validation", "agent": "validation", "route": "/dashboard/validation/", "scope": "Health checks, pruebas, logs, riesgos y aceptación."},
    {"id": "documents", "title": "Documents", "agent": "file_analyst", "route": "/dashboard/documents/", "scope": "Uploads, extracción, citas, resúmenes y productos documentales."},
    {"id": "api", "title": "API", "agent": "coding", "route": "/dashboard/api/", "scope": "Endpoints, auth, rate limits, errores, pruebas y logs."},
    {"id": "llm", "title": "LLM", "agent": "planner", "route": "/llm/", "scope": "Modelo local, prompts, tokens, continuidad y fallbacks."},
    {"id": "research", "title": "Research", "agent": "research", "route": "/dashboard/research/", "scope": "Búsqueda, síntesis, fuentes, hipótesis y trazabilidad."},
    {"id": "rag_ingestion", "title": "Ingesta RAG", "agent": "file_analyst", "route": "/dashboard/harness/", "scope": "Normalización de entradas, LangChain, ChromaDB, metadata, embeddings, retriever y respuestas citadas."},
    {"id": "bitaxe", "title": "Bitaxe", "agent": "execution", "route": "/dashboard/bitaxe/", "scope": "Hardware, métricas, alertas, dashboards y mantenimiento."},
]


LOOP_TEMPLATES = [
    {
        "id": "polymarket-signal-audit",
        "title": "Polymarket BTC 5m/15m",
        "agent": "polymrkt",
        "workflow_id": "verification-loop",
        "component_id": "polymarket",
        "goal": "Revisa Polymarket BTC Up/Down 5m/15m, valida señal operativa, CLOB, Chainlink, edge, Kelly, riesgo, bloqueo y siguiente acción. No ejecutes trade real.",
    },
    {
        "id": "deploy-verify-rollback",
        "title": "Deploy seguro",
        "agent": "codex4u",
        "workflow_id": "deployment-patterns",
        "component_id": "quantlabs",
        "goal": "Audita un cambio de servidor con backup, healthcheck local, nginx -t, reload controlado, validación pública, logs y rollback.",
    },
    {
        "id": "harness-reengineering",
        "title": "Reingeniería Harness",
        "agent": "planner",
        "workflow_id": "agentic-engineering",
        "component_id": "harness",
        "goal": "Diseña una reingeniería de Harness: agentes, herramientas, memoria, artefactos, UI, observabilidad, handoffs, métricas y plan incremental.",
    },
    {
        "id": "ecc-validation",
        "title": "Validación ECC",
        "agent": "validation",
        "workflow_id": "verification-loop",
        "component_id": "validation",
        "goal": "Ejecuta una verificación ECC: evidencia disponible, pruebas necesarias, riesgos, criterios de aceptación y siguiente acción verificable.",
    },
    {
        "id": "document-risk",
        "title": "Documento privado",
        "agent": "file_analyst",
        "workflow_id": "security-review",
        "component_id": "documents",
        "goal": "Analiza el documento indicado, resume hallazgos, riesgos, citas/evidencia, conclusiones y plan de acción. Usa file_id si está disponible.",
    },
    {
        "id": "research-thesis",
        "title": "Research profundo",
        "agent": "research",
        "workflow_id": "agentic-engineering",
        "component_id": "research",
        "goal": "Investiga el tema indicado, separa hipótesis, fuentes necesarias, evidencia, incertidumbre, contradicciones y entregable final.",
    },
    {
        "id": "rag-ingestion-chromadb",
        "title": "Ingesta LangChain + ChromaDB",
        "agent": "file_analyst",
        "workflow_id": "rag-ingestion-pipeline",
        "component_id": "rag_ingestion",
        "goal": "Diseña y valida un sistema de ingesta y consulta para aplicar cualquier entrada de datos al flujo LangChain + ChromaDB. Normaliza antes del LLM: clasifica fuente/formato, crea documento canonico, limpia, deduplica, define chunks, metadata, embeddings, colecciones ChromaDB, retriever con filtros, prompt con citas, evaluacion de calidad, privacidad, rollback y MVP incremental. No asumas que ChromaDB ya esta desplegado; separa blueprint, dependencias faltantes y pasos de implementacion.",
    },
    {
        "id": "escola-rag-ingestion",
        "title": "ESCOLA RAG ingestada",
        "agent": "file_analyst",
        "workflow_id": "rag-ingestion-pipeline",
        "component_id": "rag_ingestion",
        "goal": "Usa la ingesta ESCOLA preparada en storage/vectorstores/chromadb/escola/. Analiza ingestion_manifest.json y canonical_chunks.jsonl; valida cobertura de 6 programas, 412 chunks y 383 materias con detalle; define conexión LangChain + ChromaDB para la colección escola_curriculum; filtros por domain, program, semester, subject_code y area; política de respuesta con citas por materia/unidad/tema/subtema y separación entre evidencia documental e inferencia pedagógica. Entrega pasos para activar embeddings persistentes sin romper el RAG NoSQL actual de ESCOLA.",
    },
    {
        "id": "gpu-notebook",
        "title": "Notebook GPU",
        "agent": "coding",
        "workflow_id": "tdd-workflow",
        "component_id": "harness",
        "goal": "Valida un notebook o pipeline GPU: CUDA, librerías, datos, %%time, pruebas mínimas, resultados y ruta Jupyter visible.",
    },
    {
        "id": "escola-curriculum",
        "title": "ESCOLA curricular",
        "agent": "planner",
        "workflow_id": "harness-optimizer",
        "component_id": "escola",
        "goal": "Analiza integración curricular ESCOLA: materias, temas, subtemas, evidencias, brechas, riesgos y siguiente acción pedagógica.",
    },
]


ARTIFACT_TYPES = [
    {"id": "loop_memory", "title": "Memoria de loop", "path": str(MEMORY_DIR), "summary": "JSONL auditable con start, finish, errores y payload renderizable."},
    {"id": "trajectory", "title": "Trayectorias de agente", "path": "storage/artifacts/trajectories/", "summary": "Eventos internos, uso de herramientas, tokens y resultado por tarea."},
    {"id": "polymarket_signal", "title": "Artefactos Polymarket", "path": "storage/artifacts/", "summary": "Señales, research, snapshots y evidencia de decisión/no trade."},
    {"id": "uploads", "title": "Uploads privados", "path": "uploads/", "summary": "Archivos para file_analyst, documentos y análisis privado."},
    {"id": "vector_index", "title": "Índices vectoriales", "path": "storage/vectorstores/chromadb/", "summary": "Colecciones ChromaDB planeadas, chunks normalizados, metadata, embeddings y evidencia de recuperación."},
    {"id": "escola_ingestion", "title": "ESCOLA Chroma-ready", "path": "storage/vectorstores/chromadb/escola/", "summary": "Ingesta canónica ESCOLA: manifest, 412 chunks por materia, metadata curricular y filtros para colección escola_curriculum."},
    {"id": "notebooks", "title": "Notebooks", "path": "notebooks/", "summary": "Ejecuciones GPU/Jupyter, modelos y resultados reproducibles."},
]


class LoopRequest:
    def __init__(self, payload: dict[str, Any]):
        self.goal = str(payload.get("goal") or "").strip()
        self.agent = str(payload.get("agent") or "auto").strip()[:64] or "auto"
        self.workflow_id = str(payload.get("workflow_id") or "").strip()
        self.component_id = str(payload.get("component_id") or "").strip()
        self.template_id = str(payload.get("template_id") or "").strip()
        self.max_steps = _bounded_int(payload.get("max_steps"), 5, 1, 20)
        self.dry_run = bool(payload.get("dry_run", False))

    def validate(self) -> str | None:
        if len(self.goal) < 3:
            return "goal must be at least 3 characters"
        if len(self.goal) > 2000:
            return "goal must be at most 2000 characters"
        if self.agent != "auto" and self.agent not in _valid_agents():
            return f"unknown agent: {self.agent}"
        return None


def _utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def _bounded_int(value: Any, default: int, minimum: int, maximum: int) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        parsed = default
    return max(minimum, min(maximum, parsed))


def _valid_agents() -> set[str]:
    try:
        return set(_agents.list())
    except Exception:
        return set(AGENT_CATALOG)


def _by_id(items: list[dict[str, Any]], item_id: str) -> dict[str, Any] | None:
    return next((item for item in items if item.get("id") == item_id), None)


def _resolve_agent(loop_request: LoopRequest) -> str:
    if loop_request.agent != "auto" and loop_request.agent in _valid_agents():
        return loop_request.agent
    template = _by_id(LOOP_TEMPLATES, loop_request.template_id)
    if template and template.get("agent") in _valid_agents():
        return str(template["agent"])
    workflow = _by_id(ECC_WORKFLOW_CATALOG, loop_request.workflow_id)
    if workflow and workflow.get("agent") in _valid_agents():
        return str(workflow["agent"])
    component = _by_id(COMPONENT_CATALOG, loop_request.component_id)
    if component and component.get("agent") in _valid_agents():
        return str(component["agent"])
    return "planner"


def _build_loop_prompt(loop_request: LoopRequest, resolved_agent: str) -> str:
    workflow = _by_id(ECC_WORKFLOW_CATALOG, loop_request.workflow_id)
    component = _by_id(COMPONENT_CATALOG, loop_request.component_id)
    template = _by_id(LOOP_TEMPLATES, loop_request.template_id)
    pieces = [
        loop_request.goal,
        "",
        "[QuantLabs AI Loop]",
        f"Agente resuelto: {resolved_agent}",
        f"Pasos máximos: {loop_request.max_steps}",
        "Entrega en Markdown legible con: objetivo, evidencia, artefactos consultados/generados, riesgos, decisión y siguiente acción.",
    ]
    if template:
        pieces.extend([
            "",
            f"Plantilla: {template['title']} ({template['id']})",
        ])
    if workflow:
        pieces.extend([
            "",
            f"Workflow ECC: {workflow['title']} ({workflow['id']})",
            f"Categoría: {workflow['category']}",
            f"Criterio: {workflow['summary']}",
        ])
    if component:
        pieces.extend([
            "",
            f"Componente: {component['title']} ({component['id']})",
            f"Ruta: {component['route']}",
            f"Scope: {component['scope']}",
        ])
    pieces.extend([
        "",
        "Reglas de loop:",
        "- Si faltan datos, separa verificado vs pendiente.",
        "- No ejecutes trading live ni expongas secretos.",
        "- Prioriza evidencia concreta sobre explicación genérica.",
        "- Cierra con una sola siguiente acción.",
    ])
    return "\n".join(pieces)


def _catalog_payload(role: str | None = None) -> dict[str, Any]:
    valid = _valid_agents()
    agents = [
        {"id": agent_id, **AGENT_CATALOG.get(agent_id, {"label": agent_id, "category": "Agente", "summary": "", "best_for": []})}
        for agent_id in sorted(valid, key=lambda item: (AGENT_CATALOG.get(item, {}).get("category", "Z"), item))
    ]
    tools = _tools.visible_tools(role or "trader")
    return {
        "agents": agents,
        "workflows": ECC_WORKFLOW_CATALOG,
        "components": COMPONENT_CATALOG,
        "templates": LOOP_TEMPLATES,
        "artifact_types": ARTIFACT_TYPES,
        "tools": tools,
        "counts": {
            "agents": len(agents),
            "workflows": len(ECC_WORKFLOW_CATALOG),
            "components": len(COMPONENT_CATALOG),
            "templates": len(LOOP_TEMPLATES),
            "artifact_types": len(ARTIFACT_TYPES),
            "tools": len(tools),
        },
    }


def _append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                rows.append({"event": "raw", "payload": line})
    return rows


def _summarize_run(path: Path) -> dict[str, Any]:
    rows = _read_jsonl(path)
    first = rows[0] if rows else {}
    last = rows[-1] if rows else {}
    finish = next((row for row in reversed(rows) if row.get("event") == "finish"), None)
    validations = [row for row in rows if row.get("event") == "validate"]
    return {
        "run_id": path.stem,
        "path": str(path),
        "updated_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
        "goal": first.get("goal") or last.get("goal"),
        "agent": first.get("agent") or last.get("agent"),
        "resolved_agent": (finish or {}).get("payload", {}).get("resolved_agent") or (first.get("payload") or {}).get("resolved_agent"),
        "workflow_id": (finish or {}).get("payload", {}).get("workflow_id") or (first.get("payload") or {}).get("workflow_id"),
        "component_id": (finish or {}).get("payload", {}).get("component_id") or (first.get("payload") or {}).get("component_id"),
        "template_id": (finish or {}).get("payload", {}).get("template_id") or (first.get("payload") or {}).get("template_id"),
        "events": len(rows),
        "status": "finished" if finish else "running_or_incomplete",
        "success": (finish or {}).get("payload", {}).get("success"),
        "last_event": last.get("event"),
        "last_validation": validations[-1].get("payload") if validations else None,
    }


def _run_path(run_id: str) -> Path:
    return MEMORY_DIR / f"{run_id}.jsonl"


def _safe_run_id(run_id: str) -> str:
    return "".join(ch for ch in str(run_id or "") if ch.isalnum() or ch in "-_.")


def _find_run_path(run_id: str) -> Path | None:
    safe = _safe_run_id(run_id)
    if not safe:
        return None
    matches = list(MEMORY_DIR.glob(f"{safe}.jsonl"))
    if not matches:
        matches = list(MEMORY_DIR.glob(f"{safe}*.jsonl"))
    if not matches:
        return None
    return sorted(matches, key=lambda item: item.stat().st_mtime, reverse=True)[0]


def _public_job(job_id: str) -> dict[str, Any]:
    return dict(_jobs.get(job_id) or {})


def _run_job(job_id: str, request: LoopRequest) -> None:
    run_id = job_id
    memory_path = _run_path(run_id)
    _jobs[job_id].update({
        "status": "running",
        "started_at": _utc(),
        "run_id": run_id,
        "memory_path": str(memory_path),
    })
    _append_jsonl(memory_path, {
        "ts": _utc(),
        "run_id": run_id,
        "event": "start",
        "goal": request.goal,
        "agent": request.agent,
        "payload": {
            "resolved_agent": _resolve_agent(request),
            "workflow_id": request.workflow_id,
            "component_id": request.component_id,
            "template_id": request.template_id,
            "max_steps": request.max_steps,
            "dry_run": request.dry_run,
        },
    })
    try:
        if request.dry_run:
            result = {
                "session_id": run_id,
                "response": "Dry run completado: el loop fue validado sin ejecutar el agente.",
                "tasks": [],
                "metadata": {
                    "dry_run": True,
                    "resolved_agent": _resolve_agent(request),
                    "workflow_id": request.workflow_id,
                    "component_id": request.component_id,
                    "template_id": request.template_id,
                },
            }
        else:
            agent = _resolve_agent(request)
            prompt = _build_loop_prompt(request, agent)
            result = _engine.chat(
                run_id,
                prompt,
                agent,
                user_id="ai-loops-ui",
                role="trader",
                display_prompt=request.goal,
            )
        latest_task = (result.get("tasks") or [])[-1] if result.get("tasks") else {}
        _append_jsonl(memory_path, {
            "ts": _utc(),
            "run_id": run_id,
            "event": "finish",
            "goal": request.goal,
            "agent": request.agent,
            "payload": {
                "success": True,
                "resolved_agent": _resolve_agent(request),
                "workflow_id": request.workflow_id,
                "component_id": request.component_id,
                "template_id": request.template_id,
                "response": result.get("response"),
                "latest_task": latest_task,
                "metadata": result.get("metadata", {}),
            },
        })
        _jobs[job_id].update({
            "status": "finished",
            "finished_at": _utc(),
            "run_id": run_id,
            "success": True,
            "memory_path": str(memory_path),
        })
    except Exception as exc:
        _append_jsonl(memory_path, {
            "ts": _utc(),
            "run_id": job_id,
            "event": "error",
            "goal": request.goal,
            "agent": request.agent,
            "payload": {"error": str(exc), "traceback": traceback.format_exc()},
        })
        _append_jsonl(memory_path, {
            "ts": _utc(),
            "run_id": job_id,
            "event": "finish",
            "goal": request.goal,
            "agent": request.agent,
            "payload": {"success": False, "error": str(exc)},
        })
        _jobs[job_id].update({
            "status": "failed",
            "finished_at": _utc(),
            "error": str(exc),
            "success": False,
            "memory_path": str(memory_path),
        })


@loops_bp.get("/health")
@require_auth({"admin", "teacher", "trader"})
def health() -> dict[str, Any]:
    return jsonify({
        "ok": True,
        "memory_dir": str(MEMORY_DIR),
        "jobs": len(_jobs),
    })


@loops_bp.post("/runs")
@rate_limit(settings.rate_limit_per_minute)
@require_auth({"admin", "teacher", "trader"})
def start_run():
    payload = request.get_json(silent=True) or {}
    loop_request = LoopRequest(payload)
    error = loop_request.validate()
    if error:
        return jsonify({"error": "invalid_request", "detail": error}), 400
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    job_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-ui"
    _jobs[job_id] = {
        "job_id": job_id,
        "status": "queued",
        "created_at": _utc(),
        "goal": loop_request.goal,
        "agent": loop_request.agent,
        "resolved_agent": _resolve_agent(loop_request),
        "workflow_id": loop_request.workflow_id,
        "component_id": loop_request.component_id,
        "template_id": loop_request.template_id,
        "max_steps": loop_request.max_steps,
        "dry_run": loop_request.dry_run,
    }
    thread = threading.Thread(target=_run_job, args=(job_id, loop_request), daemon=True)
    thread.start()
    return jsonify(_public_job(job_id)), 202


@loops_bp.get("/catalog")
@require_auth({"admin", "teacher", "trader"})
def catalog():
    role = getattr(request, "identity", {}).get("role") if hasattr(request, "identity") else None
    return jsonify(_catalog_payload(role))


@loops_bp.get("/jobs/<job_id>")
@require_auth({"admin", "teacher", "trader"})
def get_job(job_id: str):
    if job_id not in _jobs:
        return jsonify({"error": "job_not_found"}), 404
    return jsonify(_public_job(job_id))


@loops_bp.get("/runs")
@require_auth({"admin", "teacher", "trader"})
def list_runs():
    limit = _bounded_int(request.args.get("limit"), 30, 1, 100)
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(MEMORY_DIR.glob("*.jsonl"), key=lambda path: path.stat().st_mtime, reverse=True)
    runs = [_summarize_run(path) for path in files[:limit]]
    return jsonify({"runs": runs, "jobs": list(_jobs.values())})


@loops_bp.get("/runs/<run_id>")
@require_auth({"admin", "teacher", "trader"})
def get_run(run_id: str):
    path = _find_run_path(run_id)
    if not path:
        return jsonify({"error": "run_not_found"}), 404
    return jsonify({"summary": _summarize_run(path), "events": _read_jsonl(path)})


@loops_bp.delete("/runs/<run_id>")
@require_auth({"admin", "teacher", "trader"})
def delete_run(run_id: str):
    path = _find_run_path(run_id)
    if not path:
        return jsonify({"error": "run_not_found"}), 404
    try:
        path.unlink()
    except OSError as exc:
        return jsonify({"error": "delete_failed", "detail": str(exc)}), 500
    safe = _safe_run_id(run_id)
    _jobs.pop(safe, None)
    return jsonify({"ok": True, "deleted_run_id": path.stem})
