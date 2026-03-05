"""ArcticFox - LangGraph agent setup."""
import os
from typing import List

import httpx
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent

from arctic_fox.config import get_provider_config
from arctic_fox.tools import get_all_tools

# Disable proxy for all API calls
os.environ.pop("HTTP_PROXY", None)
os.environ.pop("HTTPS_PROXY", None)
os.environ.pop("http_proxy", None)
os.environ.pop("https_proxy", None)
os.environ["NO_PROXY"] = "*"
os.environ["no_proxy"] = "*"


def create_http_client():
    """Create HTTP client that bypasses proxy."""
    # Create client with trust_env=False to ignore system proxy settings
    return httpx.Client(timeout=120.0, trust_env=False)


def create_agent():
    """Create a LangGraph agent with tools."""
    config = get_provider_config()
    provider = config.get("provider", "openai")
    api_key = config.get("api_key", "")
    base_url = config.get("base_url", "")
    model_name = config.get("model", "gpt-4o-mini")

    if not api_key:
        raise ValueError("API key not configured. Run 'afox config' first.")

    # Create HTTP client that bypasses proxy
    http_client = create_http_client()

    # Create the appropriate LLM
    if provider == "anthropic":
        llm = ChatAnthropic(
            model=model_name,
            api_key=api_key,
            base_url=base_url if base_url else None,
            timeout=120,
            max_tokens=4096,
            http_client=http_client,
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
            http_client=http_client,
        )

    # Get tools
    tools = get_all_tools()

    # Create ReAct agent
    agent = create_react_agent(llm, tools)

    return agent


def run_agent(agent, user_message: str, system_prompt: str = None) -> str:
    """Run the agent with a user message."""
    messages = []
    if system_prompt:
        messages.append(SystemMessage(content=system_prompt))
    messages.append(HumanMessage(content=user_message))

    result = agent.invoke({"messages": messages})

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
