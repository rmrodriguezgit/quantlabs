from __future__ import annotations

from datetime import datetime, timezone

from fastmcp import FastMCP

from mcp_finance.service import (
    calcular_indicadores_tecnicos,
    catalogo_activos,
    comparar_activos,
    obtener_precio_actual,
    prompt_analisis_tecnico,
)


mcp = FastMCP("QuantLabs Mercado MCP")


@mcp.tool
def obtener_precio_actual_tool(ticker: str) -> dict:
    """Devuelve precio de cierre más reciente y variación diaria."""
    return obtener_precio_actual(ticker)


@mcp.tool
def calcular_indicadores_tecnicos_tool(ticker: str, periodo: str = "3mo") -> dict:
    """Calcula SMA(20), EMA(12), RSI(14) y Bollinger(20,2)."""
    return calcular_indicadores_tecnicos(ticker, periodo)


@mcp.tool
def comparar_activos_tool(tickers: list[str], periodo: str = "6mo") -> dict:
    """Compara rendimiento acumulado entre varios activos."""
    return comparar_activos(tickers, periodo)


@mcp.resource("mercado://hora-servidor")
def hora_servidor() -> str:
    """Hora actual del servidor en UTC."""
    return datetime.now(timezone.utc).isoformat()


@mcp.resource("mercado://catalogo")
def catalogo() -> list[dict]:
    """Watchlist base del servidor financiero QuantLabs."""
    return catalogo_activos()


@mcp.prompt
def analisis_tecnico(ticker: str) -> str:
    """Prompt reusable para análisis técnico."""
    return prompt_analisis_tecnico(ticker)


if __name__ == "__main__":
    mcp.run(transport="http", host="127.0.0.1", port=8000)
