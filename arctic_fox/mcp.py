"""ArcticFox - MCP client integration."""
import asyncio
import os
import sys
from typing import Any, Dict, List, Optional
from contextlib import AsyncExitStack

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_core.tools import BaseTool, StructuredTool

from arctic_fox.config import CONFIG_DIR


def _get_python_command() -> str:
    """Get the Python command to use for MCP servers."""
    return sys.executable

# MCP config directory
MCP_CONFIG_DIR = CONFIG_DIR / "mcp"


class MCPClient:
    """MCP client for connecting to MCP servers."""

    def __init__(self):
        self.sessions: Dict[str, ClientSession] = {}
        self.exit_stack: Optional[AsyncExitStack] = None

    async def connect_to_server(
        self,
        server_name: str,
        command: str,
        args: List[str] = None,
        env: Dict[str, str] = None,
    ) -> List[BaseTool]:
        """Connect to an MCP server and return its tools.

        Args:
            server_name: Name of the server configuration.
            command: Command to run (e.g., "python", "node", "npx").
            args: Arguments for the command.
            env: Environment variables.

        Returns:
            List of LangChain tools from the MCP server.
        """
        if args is None:
            args = []
        if env is None:
            env = {}

        # Set up server parameters
        server_params = StdioServerParameters(
            command=command,
            args=args,
            env=env,
        )

        # Create exit stack for this connection
        exit_stack = AsyncExitStack()

        try:
            # Connect to the server
            stdio_transport = await exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            stdio, write = stdio_transport

            session = await exit_stack.enter_async_context(
                ClientSession(stdio, write)
            )

            await session.initialize()

            # Get available tools
            response = await session.list_tools()
            tools = response.tools

            # Convert MCP tools to LangChain tools
            langchain_tools = []
            for tool in tools:
                langchain_tool = self._create_tool_wrapper(
                    session, tool.name, tool.description, tool.inputSchema
                )
                # Set server config for reconnecting on each call
                if hasattr(langchain_tool, "_set_server_config"):
                    langchain_tool._set_server_config(server_name, command, args, env)
                langchain_tools.append(langchain_tool)

            # Store the session
            self.sessions[server_name] = session
            self.exit_stack = exit_stack

            return langchain_tools

        except Exception as e:
            await exit_stack.aclose()
            raise ValueError(f"Failed to connect to MCP server '{server_name}': {e}")

    async def connect_to_sse_server(
        self, server_name: str, url: str
    ) -> List[BaseTool]:
        """Connect to an MCP server via SSE.

        Args:
            server_name: Name of the server configuration.
            url: URL of the SSE endpoint.

        Returns:
            List of LangChain tools from the MCP server.
        """
        import httpx

        async with httpx.AsyncClient() as client:
            # This is a simplified version - full SSE support would need more setup
            raise NotImplementedError("SSE support coming soon")

    def _create_tool_wrapper(
        self,
        session: ClientSession,
        tool_name: str,
        tool_description: str,
        input_schema: Dict[str, Any],
    ) -> BaseTool:
        """Create a LangChain tool wrapper for an MCP tool.

        Args:
            session: The MCP client session.
            tool_name: Name of the tool.
            tool_description: Description of the tool.
            input_schema: Input schema for the tool.

        Returns:
            A LangChain StructuredTool.
        """
        import asyncio

        # Store server info in the tool
        tool._mcp_server_name = server_name
        tool._mcp_command = command
        tool._mcp_args = args
        tool._mcp_env = env

        return tool

    async def close(self):
        """Close all MCP connections."""
        if self.exit_stack:
            await self.exit_stack.aclose()
            self.sessions.clear()
            self.exit_stack = None


# Global MCP client instance
_mcp_client: Optional[MCPClient] = None


def get_mcp_client() -> MCPClient:
    """Get the global MCP client instance."""
    global _mcp_client
    if _mcp_client is None:
        _mcp_client = MCPClient()
    return _mcp_client


async def load_mcp_tools() -> List[BaseTool]:
    """Load tools from all configured MCP servers.

    Returns:
        List of LangChain tools from MCP servers.
    """
    from arctic_fox.config import get_mcp_servers, is_mcp_server_enabled

    all_tools = []
    servers = get_mcp_servers()

    for server_name, server_config in servers.items():
        if not is_mcp_server_enabled(server_name):
            continue

        try:
            client = get_mcp_client()
            command = server_config.get("command", "python")
            # Use sys.executable if command is "python"
            if command == "python":
                command = _get_python_command()

            tools = await client.connect_to_server(
                server_name=server_name,
                command=command,
                args=server_config.get("args", []),
                env=server_config.get("env", {}),
            )
            all_tools.extend(tools)
        except Exception as e:
            print(f"Warning: Failed to load MCP server '{server_name}': {e}")

    return all_tools


def get_mcp_tools_sync() -> List[BaseTool]:
    """Load tools from all configured MCP servers synchronously.

    Returns:
        List of LangChain tools from MCP servers.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If we're in an async context, we need to create a new loop
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, load_mcp_tools())
                return future.result()
        else:
            return loop.run_until_complete(load_mcp_tools())
    except RuntimeError:
        return asyncio.run(load_mcp_tools())
