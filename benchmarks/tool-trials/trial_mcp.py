import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.server.mcpserver import MCPServer

server = MCPServer("workbench-trial")

@server.tool()
def stock_available(on_hand: int, reserved: int) -> int:
    """Calculate the quantity available for this stock item."""
    return on_hand - reserved

async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).resolve()), "server"])
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            names = [tool.name for tool in (await session.list_tools()).tools]
            assert names == ["stock_available"], names
            result = await session.call_tool("stock_available", {"on_hand": 12, "reserved": 8})
            assert not result.is_error and (result.structured_content or {}).get("result") == 4, result
            print("MCP stdio discovery and tool call:", result.structured_content)

if __name__ == "__main__":
    if len(sys.argv) > 1:
        server.run(transport="stdio")
    else:
        asyncio.run(main())
