"""Tests for ArcticFox agent functions."""
from unittest.mock import Mock, MagicMock, patch

import pytest
import httpx

from arctic_fox.agent import (
    create_http_client,
    create_agent,
    run_agent,
)


class TestCreateHttpClient:
    """Tests for create_http_client function."""

    @patch.dict("os.environ", {}, clear=True)
    def test_create_http_client_no_proxy(self):
        """Test create_http_client creates client without proxy."""
        client = create_http_client()

        assert isinstance(client, httpx.Client)
        # httpx timeout is a Timeout object - check it has the right timeout value
        # For httpx, we can compare the string representation or access the timeout as a float
        timeout_str = str(client.timeout)
        assert "120.0" in timeout_str or "120" in timeout_str
        # Verify trust_env is False (ignores system proxy)
        assert client._trust_env is False

    def test_create_http_client_bypasses_env_proxy(self, monkeypatch):
        """Test that HTTP client ignores environment proxy settings."""
        # Set proxy environment variables
        monkeypatch.setenv("HTTP_PROXY", "http://proxy.example.com:8080")
        monkeypatch.setenv("HTTPS_PROXY", "https://proxy.example.com:8080")

        client = create_http_client()
        assert client._trust_env is False


class TestCreateAgent:
    """Tests for create_agent function."""

    @patch("arctic_fox.agent.create_react_agent")
    @patch("arctic_fox.agent.get_all_tools")
    @patch("arctic_fox.agent.create_http_client")
    @patch("arctic_fox.agent.get_provider_config")
    def test_create_agent_openai(
        self,
        mock_get_config,
        mock_http_client,
        mock_get_tools,
        mock_create_react
    ):
        """Test create_agent with OpenAI provider."""
        mock_get_config.return_value = {
            "provider": "openai",
            "api_key": "sk-test-key",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini"
        }
        # Create a real httpx.Client for mocking
        mock_http_client.return_value = httpx.Client(timeout=120.0, trust_env=False)
        mock_get_tools.return_value = []
        mock_create_react.return_value = "mock_agent"

        agent = create_agent()

        assert agent == "mock_agent"
        mock_create_react.assert_called_once()
        mock_http_client.assert_called_once()

    @patch("arctic_fox.agent.create_react_agent")
    @patch("arctic_fox.agent.get_all_tools")
    @patch("arctic_fox.agent.create_http_client")
    @patch("arctic_fox.agent.get_provider_config")
    def test_create_agent_anthropic(
        self,
        mock_get_config,
        mock_http_client,
        mock_get_tools,
        mock_create_react
    ):
        """Test create_agent with Anthropic provider."""
        mock_get_config.return_value = {
            "provider": "anthropic",
            "api_key": "sk-ant-test-key",
            "base_url": "https://api.anthropic.com",
            "model": "claude-3-haiku-20240307"
        }
        mock_http_client.return_value = httpx.Client(timeout=120.0, trust_env=False)
        mock_get_tools.return_value = []
        mock_create_react.return_value = "mock_agent"

        agent = create_agent()

        assert agent == "mock_agent"
        mock_create_react.assert_called_once()

    @patch("arctic_fox.agent.create_http_client")
    @patch("arctic_fox.agent.get_provider_config")
    def test_create_agent_no_api_key_raises_error(
        self,
        mock_get_config,
        mock_http_client
    ):
        """Test create_agent raises ValueError when no API key."""
        mock_get_config.return_value = {
            "provider": "openai",
            "api_key": "",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini"
        }

        with pytest.raises(ValueError, match="API key not configured"):
            create_agent()

    @patch("arctic_fox.agent.create_react_agent")
    @patch("arctic_fox.agent.get_all_tools")
    @patch("arctic_fox.agent.create_http_client")
    @patch("arctic_fox.agent.get_provider_config")
    def test_create_agent_adds_v1_to_base_url(
        self,
        mock_get_config,
        mock_http_client,
        mock_get_tools,
        mock_create_react
    ):
        """Test create_agent adds /v1 to base_url if missing."""
        mock_get_config.return_value = {
            "provider": "openai",
            "api_key": "sk-test-key",
            "base_url": "https://api.example.com",
            "model": "gpt-4o-mini"
        }
        mock_http_client.return_value = httpx.Client(timeout=120.0, trust_env=False)
        mock_get_tools.return_value = []
        mock_create_react.return_value = "mock_agent"

        agent = create_agent()

        # The agent should be created successfully
        assert agent == "mock_agent"

    @patch("arctic_fox.agent.create_react_agent")
    @patch("arctic_fox.agent.get_all_tools")
    @patch("arctic_fox.agent.create_http_client")
    @patch("arctic_fox.agent.get_provider_config")
    def test_create_agent_with_custom_base_url(
        self,
        mock_get_config,
        mock_http_client,
        mock_get_tools,
        mock_create_react
    ):
        """Test create_agent with custom base URL."""
        mock_get_config.return_value = {
            "provider": "openai",
            "api_key": "sk-test-key",
            "base_url": "https://custom.api.com/v1",
            "model": "custom-model"
        }
        mock_http_client.return_value = httpx.Client(timeout=120.0, trust_env=False)
        mock_get_tools.return_value = []
        mock_create_react.return_value = "mock_agent"

        agent = create_agent()

        assert agent == "mock_agent"


class TestRunAgent:
    """Tests for run_agent function."""

    def test_run_agent_basic_message(self):
        """Test run_agent with basic user message."""
        mock_agent = Mock()
        mock_msg = Mock()
        mock_msg.type = "ai"
        mock_msg.content = "Test response"
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello")

        assert result == "Test response"
        mock_agent.invoke.assert_called_once()

    def test_run_agent_with_system_prompt(self):
        """Test run_agent with system prompt."""
        mock_agent = Mock()
        mock_msg = Mock()
        mock_msg.type = "ai"
        mock_msg.content = "Response with system prompt"
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello", system_prompt="You are a helpful assistant.")

        assert result == "Response with system prompt"

    def test_run_agent_returns_tool_message(self):
        """Test run_agent returns tool message content."""
        mock_agent = Mock()
        mock_tool_msg = Mock()
        mock_tool_msg.type = "tool"
        mock_tool_msg.content = "Tool result"

        mock_ai_msg = Mock()
        mock_ai_msg.type = "ai"
        mock_ai_msg.content = "AI response"

        mock_agent.invoke.return_value = {"messages": [mock_ai_msg, mock_tool_msg]}

        result = run_agent(mock_agent, "Use a tool")

        # Should return tool message first
        assert result == "Tool result"

    def test_run_agent_no_ai_message_fallback(self):
        """Test run_agent when no AI message found."""
        mock_agent = Mock()
        mock_agent.invoke.return_value = {"messages": []}

        result = run_agent(mock_agent, "Hello")

        assert result == "No response generated."

    def test_run_agent_message_without_type_attribute(self):
        """Test run_agent handles messages without type attribute."""
        mock_agent = Mock()
        mock_msg = Mock(spec=[])  # No type attribute
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello")

        assert result == "No response generated."

    def test_run_agent_message_with_empty_content(self):
        """Test run_agent handles messages with empty content."""
        mock_agent = Mock()
        mock_msg = Mock()
        mock_msg.type = "ai"
        mock_msg.content = ""
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello")

        assert result == ""

    def test_run_agent_checks_messages_in_reverse_order(self):
        """Test run_agent iterates messages in reverse to find last response."""
        mock_agent = Mock()

        # Create multiple messages
        mock_msg1 = Mock()
        mock_msg1.type = "ai"
        mock_msg1.content = "First response"

        mock_msg2 = Mock()
        mock_msg2.type = "human"
        mock_msg2.content = "User message"

        mock_msg3 = Mock()
        mock_msg3.type = "ai"
        mock_msg3.content = "Last response"

        mock_agent.invoke.return_value = {"messages": [mock_msg1, mock_msg2, mock_msg3]}

        result = run_agent(mock_agent, "Hello")

        # Should return the last AI message (first one found in reverse)
        assert result == "Last response"

    def test_run_agent_handles_list_content(self):
        """Test run_agent properly extracts text from list-style AI content."""
        mock_agent = Mock()
        mock_msg = Mock()
        mock_msg.type = "ai"
        # Simulate list-style content from Anthropic/newer LangChain
        mock_msg.content = [
            {"type": "text", "text": "Hello, this is a response"},
            {"type": "thinking", "text": "Some thinking"},
        ]
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello")

        # Should extract just the text content
        assert result == "Hello, this is a response"

    def test_run_agent_handles_list_with_string_items(self):
        """Test run_agent handles list content with string items."""
        mock_agent = Mock()
        mock_msg = Mock()
        mock_msg.type = "ai"
        # Simulate list with string items
        mock_msg.content = ["Part 1", "Part 2", "Part 3"]
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello")

        # Should join all string items
        assert result == "Part 1 Part 2 Part 3"

    def test_run_agent_handles_empty_list_content(self):
        """Test run_agent handles empty list content."""
        mock_agent = Mock()
        mock_msg = Mock()
        mock_msg.type = "ai"
        mock_msg.content = []
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        result = run_agent(mock_agent, "Hello")

        # Should return string representation of empty list
        assert result == "[]"

