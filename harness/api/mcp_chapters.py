from __future__ import annotations

import json
import re
from time import perf_counter
from typing import Any

from flask import Blueprint, jsonify, request

from api.auth import require_auth
from mcp_chapters import server as chapters
from runtime.llm import LlamaClient


mcp_chapters_bp = Blueprint("mcp_chapters", __name__)
TICKER_RE = re.compile(r"\b[A-Z]{1,6}(?:-[A-Z]{2,4})?\b|\^[A-Z]{3,6}")


def _tickers_from_text(text: str) -> list[str]:
    values = [item.upper() for item in TICKER_RE.findall(str(text or "").upper())]
    return values or ["BTC-USD", "SPY"]


def _metric(started: float, completion: dict[str, Any]) -> dict[str, Any]:
    usage = completion.get("usage") or {}
    return {
        "elapsed_ms": int((perf_counter() - started) * 1000),
        "tokens": usage.get("total_tokens") or usage.get("tokens") or 0,
        "model": completion.get("model") or "local_llm",
    }


def _llm(prompt: str, max_tokens: int = 220) -> dict[str, Any]:
    return LlamaClient().chat([{"role": "user", "content": prompt}], temperature=0.15, max_tokens=max_tokens)


def _chapter14_payload(question: str, data: dict[str, Any]) -> dict[str, Any]:
    tickers = data.get("tickers") or _tickers_from_text(question)
    clauses = data.get("clausulas") or [question]
    return {
        "question": question,
        "chapter": "14",
        "finance": chapters.generar_plan_financiero_supervisado(tickers[:4], data.get("tolerancia_cliente") or "media"),
        "legal_search": chapters.buscar_precedentes_legales(question, "todas", 3),
        "contract_review": chapters.analizar_contrato(clauses[:4]),
        "citation_gate": chapters.verificar_citas_legales(data.get("citas") or ["9 Exch. 341 (1854)", "cita no verificada"]),
    }


def _chapter15_payload(question: str, data: dict[str, Any]) -> dict[str, Any]:
    respuestas = data.get("respuestas") or {"variables": True, "loops": False, "mcp": True, "rag": False}
    proposals = data.get("propuestas") or [
        {"agente": "tutor", "propuesta": "Diagnosticar mastery y trabajar la ZPD.", "confianza": 0.88},
        {"agente": "diseñador", "propuesta": "Crear actividad con práctica guiada, evidencia y repaso.", "confianza": 0.86},
        {"agente": "crítico", "propuesta": "Reducir carga cognitiva y validar misconceptions.", "confianza": 0.82, "critica": "Puede faltar evidencia del estudiante."},
    ]
    return {
        "question": question,
        "chapter": "15",
        "education_diagnostic": chapters.diagnostico_adaptativo(respuestas),
        "bkt": chapters.actualizar_mastery_bkt(float(data.get("prior", 0.52)), bool(data.get("respuesta_correcta", True))),
        "spaced_repetition": chapters.programar_repaso_sm2(int(data.get("calidad", 4))),
        "feedback": chapters.detectar_misconcepcion_y_feedback(question, data.get("objetivo") or "loops"),
        "consensus": chapters.consenso_multiagente(question, proposals[:4]),
    }


@mcp_chapters_bp.get("/health")
@require_auth({"admin", "teacher", "trader"})
def health():
    return jsonify({"ok": True, "service": "mcp-chapters-split", "llm": "local", "transport": "harness-api", "mcp_port": 8001})


@mcp_chapters_bp.get("/tools")
@require_auth({"admin", "teacher", "trader"})
def tools():
    return jsonify({
        "chapter14": {
            "name": "Financiero y Legal",
            "endpoint": "/chapter14/analyze",
            "tools": ["generar_plan_financiero_supervisado", "buscar_precedentes_legales", "analizar_contrato", "verificar_citas_legales"],
        },
        "chapter15": {
            "name": "Educación y Conocimiento",
            "endpoint": "/chapter15/analyze",
            "tools": ["diagnostico_adaptativo", "actualizar_mastery_bkt", "programar_repaso_sm2", "detectar_misconcepcion_y_feedback", "consenso_multiagente"],
        },
        "resources": ["chapter14://legal-kb", "chapter15://curriculum", "server://status"],
        "llm": "local_quantlab_llm",
    })


@mcp_chapters_bp.post("/chapter14/analyze")
@require_auth({"admin", "teacher", "trader"})
def analyze_chapter14():
    started = perf_counter()
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or "Evalúa BTC-USD y SPY para perfil medio y revisa riesgos legales de un NDA con datos personales")
    tool_payload = _chapter14_payload(question, data)
    prompt = (
        "Eres QuantLabs MCP Chapter 14. Usa SOLO el payload local. "
        "Respuesta Markdown breve: Tools usadas, Resultado financiero/legal, Riesgos/limites, Siguiente accion. "
        "No asesoria financiera. Legal requiere validacion local. No menciones Anthropic.\n\n"
        + json.dumps(tool_payload, ensure_ascii=False, default=str)[:6000]
    )
    completion = _llm(prompt, max_tokens=220)
    return jsonify({"answer": completion.get("content") or "", "tools_used": tool_payload, "metrics": _metric(started, completion)})


@mcp_chapters_bp.post("/chapter15/analyze")
@require_auth({"admin", "teacher", "trader"})
def analyze_chapter15():
    started = perf_counter()
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or "Diseña una actividad educativa sobre MCP con diagnóstico adaptativo y repaso")
    tool_payload = _chapter15_payload(question, data)
    prompt = (
        "Eres QuantLabs MCP Chapter 15. Usa SOLO el payload local. "
        "Respuesta Markdown breve: Tools usadas, Diagnostico/ZPD, Actividad o conocimiento, Siguiente accion. "
        "No menciones Anthropic.\n\n"
        + json.dumps(tool_payload, ensure_ascii=False, default=str)[:6000]
    )
    completion = _llm(prompt, max_tokens=220)
    return jsonify({"answer": completion.get("content") or "", "tools_used": tool_payload, "metrics": _metric(started, completion)})


@mcp_chapters_bp.post("/analyze")
@require_auth({"admin", "teacher", "trader"})
def analyze_legacy():
    data = request.get_json(silent=True) or {}
    chapter = str(data.get("chapter") or data.get("mode") or "14").lower()
    if chapter in {"15", "education", "knowledge", "conocimiento"}:
        return analyze_chapter15()
    return analyze_chapter14()
