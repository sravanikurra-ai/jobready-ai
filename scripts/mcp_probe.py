"""Talk to an MCP server directly, as an MCP client.

    python -m scripts.mcp_probe                 # list the server's tools
    python -m scripts.mcp_probe "python docs"   # also call its search tool

Uses MCP_SEARCH_COMMAND / MCP_SEARCH_ARGS / MCP_SEARCH_TOOL from .env.
"""

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import get_settings


async def main(query: str | None) -> None:
    s = get_settings()
    params = StdioServerParameters(command=s.mcp_search_command, args=s.mcp_search_args.split())
    async with (
        stdio_client(params) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        listing = await session.list_tools()
        print(f"Server offers {len(listing.tools)} tool(s):")
        for tool in listing.tools:
            print(f"  - {tool.name}: {(tool.description or '')[:90]}")
            schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}
            print(f"      inputs: {json.dumps(schema.get('properties', {}))[:200]}")
        if query:
            result = await session.call_tool(
                s.mcp_search_tool, {"query": query, "max_results": 3}
            )
            print("\nRaw answer from the tool:\n")
            for part in result.content:
                print(getattr(part, "text", part))

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main(" ".join(sys.argv[1:]) or None))