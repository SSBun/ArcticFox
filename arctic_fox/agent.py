"""ArcticFox - LangGraph agent setup."""
import os
import atexit
from typing import List, Optional, Any
from contextlib import contextmanager

import httpx
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage
from langchain_core.callbacks import BaseCallbackHandler
from langgraph.prebuilt import create_react_agent

from arctic_fox.config import get_provider_config
from arctic_fox.tools import get_all_tools


class ToolInvocationCallback(BaseCallbackHandler):
    """Callback handler for tool invocation messages."""

    def __init__(self, show_tools: bool = True):
        """Initialize the callback handler.

        Args:
            show_tools: Whether to show tool invocation messages.
        """
        super().__init__()
        self.show_tools = show_tools
        self._tool_colors = {
            "web_search": "\033[93m",  # yellow
            "read_file": "\033[96m",   # cyan
            "write_file": "\033[95m",  # magenta
            "execute_shell": "\033[92m",  # green
            "list_directory": "\033[94m",  # blue
        }
        self._reset = "\033[0m"

    def _get_color(self, tool_name: str) -> str:
        """Get color for a tool name."""
        for key, color in self._tool_colors.items():
            if key in tool_name:
                return color
        return "\033[97m"  # white default

    def on_llm_start(self, serialized: Optional[dict], prompts: list[str], **kwargs: Any) -> Any:
        """Called when LLM starts processing."""
        pass

    def on_tool_start(self, serialized: Optional[dict], input_str: str, **kwargs: Any) -> Any:
        """Called when a tool starts running."""
        if self.show_tools and serialized:
            tool_name = serialized.get("name", "unknown_tool")
            color = self._get_color(tool_name)
            print(f"{color}🔧 Using {tool_name}...{self._reset}")

    def on_tool_end(self, output: str, **kwargs: Any) -> Any:
        """Called when a tool finishes."""
        if self.show_tools:
            # Show a brief checkmark to indicate completion
            print(f"\033[90m✓\033[0m", end="\r")  # Dark gray, overwrites the tool message

    def on_tool_error(self, error: Exception, **kwargs: Any) -> Any:
        """Called when a tool errors."""
        if self.show_tools:
            print(f"\033[91m❌ Tool error: {error}{self._reset}")

# Module-level reference to the http_client for cleanup
_http_client = None


# Disable proxy for all API calls
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("http_proxy", None)
os.environ.pop("https_proxy", None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"


def create_http_client():
    """Create HTTP client that bypasses proxy."""
    return httpx.Client(timeout=120.0, trust_env=False)


def close_http_client():
    """Close the global HTTP client."""
    global _http_client
    if _http_client is not None:
        try:
            _http_client.close()
        except:
            pass
        _http_client = None


def create_agent():
    """Create a LangGraph agent with tools."""
    config = get_provider_config()
    provider = config.get("provider", "openai")
    api_key = config.get("api_key", "")
    base_url = config.get("base_url", "")
    model_name = config.get("model", "gpt-4o-mini")

    if not api_key:
        raise ValueError("API key not configured. Run 'afox setup' first.")

    # Create HTTP client that bypasses proxy
    global _http_client
    _http_client = create_http_client()

    # Register cleanup on exit
    atexit.register(close_http_client)

    # Create the appropriate LLM
    if provider == "anthropic":
        llm = ChatAnthropic(
            model=model_name,
            api_key=api_key,
            base_url=base_url if base_url else None,
            timeout=120,
            max_tokens=4096,
            http_client=_http_client,
        )
    else:
        # Default to OpenAI compatible (works with zenmux, etc.)
        # Ensure base_url ends with /v1
        if base_url and not base_url.endswith("/v1"):
            base_url = base_url.rstrip("/") + "/v1"

        llm = ChatOpenAI(
            model=model_name,
            api_key=api_key,
            base_url=base_url if base_url else "https://api.openai.com/v1",
            temperature=0.7,
            http_client=_http_client,
        )

    # Get tools
    tools = get_all_tools()

    # Create ReAct agent
    agent = create_react_agent(llm, tools)

    return agent


def run_agent(agent, user_message: str, system_prompt: str = None, show_tools: bool = True) -> str:
    """Run the agent with a user message.

    Args:
        agent: The LangGraph agent instance.
        user_message: The user's message.
        system_prompt: Optional system prompt.
        show_tools: Whether to show tool invocation messages.

    Returns:
        The agent's response as a string.
    """
    messages = []
    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))
    messages.append(HumanMessage(content=user_message))

    # Create callback handler for tool invocations
    callbacks = [ToolInvocationCallback(show_tools=show_tools)] if show_tools else None
    config = {"callbacks": callbacks} if callbacks else {}

    result = agent.invoke({"messages": messages}, config=config)

    # Get the last message from the assistant
    for msg in reversed(result["messages"]):
        if hasattr(msg, "content"):
            # Handle tool messages
            if msg.type == "tool":
                return str(msg.content)
            # Handle AI messages
            if msg.type == "ai":
                content = msg.content
                # Handle list-style content (common with Anthropic and newer LangChain)
                if isinstance(content, list):
                    text_parts = []
                    for item in content:
                        if isinstance(item, dict):
                            if item.get("type") == "text":
                                text_parts.append(item.get("text", ""))
                            # Ignore other block types like thinking, images, etc.
                        elif isinstance(item, str):
                            text_parts.append(item)
                        else:
                            # Fallback for other content types
                            text_parts.append(str(item))
                    return " ".join(text_parts) if text_parts else str(content)
                # Handle string content
                return str(content)

    return "No response generated."
