from __future__ import annotations

import json
import re
from time import perf_counter

from flask import Blueprint, jsonify, request

from api.auth import require_auth
from mcp_finance.service import (
    calcular_indicadores_tecnicos,
    catalogo_activos,
    comparar_activos,
    obtener_precio_actual,
)
from runtime.llm import LlamaClient


mcp_finance_bp = Blueprint("mcp_finance", __name__)
TICKER_RE = re.compile(r"\b[A-Z]{1,6}(?:-[A-Z]{2,4})?\b|\^[A-Z]{3,6}")


def _tickers_from_text(text: str) -> list[str]:
    values = [item.upper() for item in TICKER_RE.findall(str(text or "").upper())]
    return values or ["BTC-USD"]


@mcp_finance_bp.get("/health")
@require_auth({"admin", "teacher", "trader"})
def health():
    return jsonify({"ok": True, "service": "mcp-finance", "llm": "local", "transport": "harness-api"})


@mcp_finance_bp.get("/tools")
@require_auth({"admin", "teacher", "trader"})
def tools():
    return jsonify({
        "tools": [
            {"name": "obtener_precio_actual", "description": "Precio reciente y variación diaria."},
            {"name": "calcular_indicadores_tecnicos", "description": "SMA, EMA, RSI y Bollinger."},
            {"name": "comparar_activos", "description": "Rendimiento acumulado multi-activo."},
        ],
        "resources": ["mercado://hora-servidor", "mercado://catalogo"],
        "prompts": ["analisis_tecnico"],
        "llm": "local_quantlab_llm",
    })


@mcp_finance_bp.get("/catalog")
@require_auth({"admin", "teacher", "trader"})
def catalog():
    return jsonify({"assets": catalogo_activos()})


@mcp_finance_bp.post("/quote")
@require_auth({"admin", "teacher", "trader"})
def quote():
    data = request.get_json(silent=True) or {}
    return jsonify({"result": obtener_precio_actual(data.get("ticker") or "BTC-USD")})


@mcp_finance_bp.post("/indicators")
@require_auth({"admin", "teacher", "trader"})
def indicators():
    data = request.get_json(silent=True) or {}
    return jsonify({"result": calcular_indicadores_tecnicos(data.get("ticker") or "BTC-USD", data.get("periodo") or "3mo")})


@mcp_finance_bp.post("/compare")
@require_auth({"admin", "teacher", "trader"})
def compare():
    data = request.get_json(silent=True) or {}
    tickers = data.get("tickers") or ["BTC-USD", "SPY"]
    return jsonify({"result": comparar_activos(tickers, data.get("periodo") or "6mo")})


@mcp_finance_bp.post("/analyze")
@require_auth({"admin", "teacher", "trader"})
def analyze():
    started = perf_counter()
    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or "Analiza técnicamente BTC-USD")
    tickers = _tickers_from_text(question)
    ticker = str(data.get("ticker") or tickers[0])
    periodo = str(data.get("periodo") or "3mo")
    price = obtener_precio_actual(ticker)
    indicators = calcular_indicadores_tecnicos(ticker, periodo)
    comparison = comparar_activos(tickers, "6mo") if len(tickers) > 1 else None
    tool_payload = {
        "pregunta": question,
        "ticker_principal": ticker,
        "precio": price,
        "indicadores": indicators,
        "comparacion": comparison,
    }
    prompt = (
        "Eres QuantLabs MCP Finance. Usa sólo los datos MCP adjuntos y el LLM local. "
        "No menciones Anthropic. Entrega Markdown breve con: Datos, Señales, Postura, Riesgo, No es recomendación financiera.\n\n"
        + json.dumps(tool_payload, ensure_ascii=False, default=str)
    )
    completion = LlamaClient().chat([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=340)
    elapsed_ms = int((perf_counter() - started) * 1000)
    usage = completion.get("usage") or {}
    return jsonify({
        "answer": completion.get("content") or "",
        "tools_used": {
            "obtener_precio_actual": price,
            "calcular_indicadores_tecnicos": indicators,
            "comparar_activos": comparison,
        },
        "metrics": {
            "elapsed_ms": elapsed_ms,
            "tokens": usage.get("total_tokens") or usage.get("tokens") or 0,
            "model": completion.get("model") or "local_llm",
        },
    })
