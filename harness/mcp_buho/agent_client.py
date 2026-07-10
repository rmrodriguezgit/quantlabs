from __future__ import annotations
import argparse, asyncio
from fastmcp import Client
SERVER_URL="http://127.0.0.1:8005/mcp"
async def main(q:str):
    async with Client(SERVER_URL) as c:
        print("[mcp-buho] tools:", [t.name for t in await c.list_tools()])
        r=await c.call_tool("buho_query_tool", {"question": q, "top_k": 6})
        print(((r.data or {}).get("answer") or {}).get("response") or r.data)
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("question", nargs="*", default=["Analiza riesgo legal de contrato de datos personales"]); a=p.parse_args(); asyncio.run(main(" ".join(a.question)))
