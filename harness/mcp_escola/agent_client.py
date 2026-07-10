from __future__ import annotations

import argparse
import asyncio
import json

from fastmcp import Client


SERVER_URL = "http://127.0.0.1:8002/mcp"


async def main(question: str) -> None:
    async with Client(SERVER_URL) as mcp_client:
        tools = await mcp_client.list_tools()
        print("[mcp-escola] tools:", [tool.name for tool in tools])
        result = await mcp_client.call_tool("consultar_escola_fast_tool", {"question": question, "top_k": 6})
        payload = result.data if result.data is not None else result.structured_content
        answer = (payload or {}).get("answer") or {}
        print(answer.get("response") or (payload or {}).get("copy_ready") or json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cliente MCP ESCOLA RAG.")
    parser.add_argument("question", nargs="*", default=["Materias de Actuaría de primer semestre"])
    args = parser.parse_args()
    asyncio.run(main(" ".join(args.question)))
