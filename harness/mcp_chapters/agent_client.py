from __future__ import annotations

import argparse
import asyncio
import json
import re
from typing import Any

from fastmcp import Client

from runtime.llm import LlamaClient


SERVER_URL = "http://127.0.0.1:8001/mcp"
TICKER_RE = re.compile(r"\b[A-Z]{1,6}(?:-[A-Z]{2,4})?\b|\^[A-Z]{3,6}")


def infer_tickers(question: str) -> list[str]:
    found = [item.upper() for item in TICKER_RE.findall(question.upper())]
    return found or ["BTC-USD", "SPY"]


async def main(question: str) -> None:
    tickers = infer_tickers(question)
    async with Client(SERVER_URL) as mcp_client:
        tools = await mcp_client.list_tools()
        print("[mcp-chapters] tools:", [tool.name for tool in tools])
        finance = await mcp_client.call_tool(
            "generar_plan_financiero_supervisado",
            {"tickers": tickers, "tolerancia_cliente": "media"},
        )
        legal = await mcp_client.call_tool(
            "buscar_precedentes_legales",
            {"consulta": question, "jurisdiccion": "todas", "top_k": 3},
        )
        education = await mcp_client.call_tool(
            "diagnostico_adaptativo",
            {"respuestas": {"variables": True, "loops": False, "mcp": True}},
        )
        payload: dict[str, Any] = {
            "pregunta": question,
            "finance": finance.data,
            "legal": legal.data,
            "education": education.data,
        }
        prompt = (
            "Eres QuantLabs MCP Chapters 14-15. Usa solo estas salidas MCP locales. "
            "No uses Anthropic ni APIs externas de LLM. Entrega Markdown breve en español "
            "con secciones: Tools usadas, Hallazgos, Riesgos/limites y Siguiente accion.\n\n"
            + json.dumps(payload, ensure_ascii=False, default=str)
        )
        completion = LlamaClient().chat([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=460)
        print(completion.get("content") or "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Agente MCP Chapter 14/15 con LLM local QuantLabs.")
    parser.add_argument("question", nargs="*", default=["Evalúa BTC-USD y diseña una actividad educativa sobre MCP"])
    args = parser.parse_args()
    asyncio.run(main(" ".join(args.question)))
