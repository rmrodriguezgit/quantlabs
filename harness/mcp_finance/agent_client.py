from __future__ import annotations

import argparse
import asyncio
import json
import re
from typing import Any

from fastmcp import Client

from runtime.llm import LlamaClient


SERVER_URL = "http://127.0.0.1:8000/mcp"
TICKER_RE = re.compile(r"\b[A-Z]{1,6}(?:-[A-Z]{2,4})?\b|\^[A-Z]{3,6}")


def infer_tickers(question: str) -> list[str]:
    found = [item.upper() for item in TICKER_RE.findall(question.upper())]
    return found or ["BTC-USD"]


async def main(question: str) -> None:
    tickers = infer_tickers(question)
    ticker = tickers[0]
    async with Client(SERVER_URL) as mcp_client:
        tools = await mcp_client.list_tools()
        print("[mcp] tools:", [tool.name for tool in tools])
        price = await mcp_client.call_tool("obtener_precio_actual_tool", {"ticker": ticker})
        indicators = await mcp_client.call_tool("calcular_indicadores_tecnicos_tool", {"ticker": ticker, "periodo": "3mo"})
        comparison = None
        if len(tickers) > 1:
            comparison = await mcp_client.call_tool("comparar_activos_tool", {"tickers": tickers, "periodo": "6mo"})
        payload: dict[str, Any] = {
            "pregunta": question,
            "ticker_principal": ticker,
            "precio": price.data,
            "indicadores": indicators.data,
            "comparacion": comparison.data if comparison else None,
        }
        prompt = (
            "Eres un analista técnico cuantitativo de QuantLabs. Usa sólo estos datos MCP. "
            "Entrega lectura breve en español con Datos, Señales, Postura y Riesgo. "
            "No uses Anthropic ni APIs externas de LLM.\n\n"
            + json.dumps(payload, ensure_ascii=False, default=str)
        )
        completion = LlamaClient().chat([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=320)
        print(completion["content"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agente MCP financiero con LLM local QuantLabs.")
    parser.add_argument("question", nargs="*", default=["Analiza técnicamente BTC-USD"])
    args = parser.parse_args()
    asyncio.run(main(" ".join(args.question)))
