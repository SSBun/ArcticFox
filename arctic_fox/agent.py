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
from arctic_fox.skills import get_skill_metadata, get_skill_instructions, get_skill_names
from arctic_fox.mcp import get_mcp_tools_sync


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


def _build_skills_prompt(skills_metadata: list) -> str:
    """Build system prompt section for skills.

    Args:
        skills_metadata: List of dicts with name and description.

    Returns:
        Formatted skills section for system prompt.
    """
    if not skills_metadata:
        return ""

    lines = ["\n## Available Skills"]
    for skill in skills_metadata:
        lines.append(f"- **{skill['name']}**: {skill['description']}")

    lines.append("\nWhen a skill matches the user's request, use it to complete the task.")
    return "\n".join(lines)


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

    # Load MCP tools (disabled by default due to async complexity)
    # TODO: Fix async MCP tool integration
    mcp_tools = []
    mcp_tools_prompt = ""
    # try:
    #     mcp_tools = get_mcp_tools_sync()
    #     tools.extend(mcp_tools)
    #
    #     # Build MCP tools prompt from the loaded tools
    #     if mcp_tools:
    #         lines = ["\n## Available MCP Tools"]
    #         for tool in mcp_tools:
    #             lines.append(f"- **{tool.name}**: {tool.description}")
    #         mcp_tools_prompt = "\n".join(lines)
    # except Exception as e:
    #     print(f"Warning: Failed to load MCP tools: {e}")

    # Build system prompt with skills
    skills_metadata = get_skill_metadata()
    skills_prompt = _build_skills_prompt(skills_metadata)

    # Combine prompts
    combined_prompt = skills_prompt
    if mcp_tools_prompt:
        if combined_prompt:
            combined_prompt += "\n" + mcp_tools_prompt
        else:
            combined_prompt = mcp_tools_prompt

    # Create ReAct agent
    agent = create_react_agent(llm, tools)

    # Attach prompt to agent for use in run_agent
    try:
        agent.skills_prompt = combined_prompt
    except (AttributeError, TypeError):
        # In tests or other contexts where agent is mocked, this may fail
        pass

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
    # Build system prompt with skills
    final_prompt = system_prompt or ""
    skills_prompt = getattr(agent, "skills_prompt", None)
    if skills_prompt and isinstance(skills_prompt, str) and skills_prompt.strip():
        if final_prompt:
            final_prompt += "\n" + skills_prompt
        else:
            final_prompt = skills_prompt

    messages = []
    if final_prompt:
        messages.append(SystemMessage(content=final_prompt))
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
