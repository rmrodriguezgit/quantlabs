from __future__ import annotations
import argparse, asyncio
from fastmcp import Client
SERVER_URL="http://127.0.0.1:8004/mcp"
async def main(q:str):
    async with Client(SERVER_URL) as c:
        print("[mcp-harness] tools:", [t.name for t in await c.list_tools()])
        r=await c.call_tool("harness_status_tool", {})
        print(r.data)
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("question", nargs="*", default=["status"]); a=p.parse_args(); asyncio.run(main(" ".join(a.question)))
