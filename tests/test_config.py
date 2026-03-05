"""Tests for ArcticFox configuration management."""
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml


@pytest.fixture
def temp_config_dir(monkeypatch, tmp_path):
    """Use a temporary config directory for tests."""
    # Set environment variable to use temp directory
    monkeypatch.setenv("AFOX_TEST_CONFIG_DIR", str(tmp_path))
    # Reload the config module to pick up the new directory
    import importlib
    import arctic_fox.config as config_module
    importlib.reload(config_module)

    yield tmp_path

    # Reload again to restore original
    monkeypatch.delenv("AFOX_TEST_CONFIG_DIR", raising=False)
    importlib.reload(config_module)


# Helper function to get current config values (for use in tests)
def get_config_values():
    """Get config values from the currently loaded config module."""
    import arctic_fox.config as config_module
    return {
        "CONFIG_DIR": config_module.CONFIG_DIR,
        "CONFIG_FILE": config_module.CONFIG_FILE,
    }


class TestEnsureConfigDir:
    """Tests for ensure_config_dir function."""

    def test_ensure_config_dir_creates_directory(self, temp_config_dir):
        """Test that ensure_config_dir creates the config directory."""
        from arctic_fox.config import CONFIG_DIR, ensure_config_dir

        # Remove the config directory if it exists
        if CONFIG_DIR.exists():
            shutil.rmtree(CONFIG_DIR)

        ensure_config_dir()
        assert CONFIG_DIR.exists()
        assert CONFIG_DIR.is_dir()


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_config_returns_default_when_no_file(self, temp_config_dir):
        """Test that load_config returns default config when file doesn't exist."""
        from arctic_fox.config import load_config, CONFIG_DIR

        # Make sure file doesn't exist
        if CONFIG_DIR.exists():
            shutil.rmtree(CONFIG_DIR)

        config = load_config()
        assert "providers" in config
        assert config["active_provider"] is None
        assert config["active_model"] is None

    def test_load_config_reads_existing_file(self, temp_config_dir):
        """Test that load_config reads from existing config file (new format)."""
        from arctic_fox.config import load_config, CONFIG_FILE

        test_config = {
            "providers": {
                "anthropic": {
                    "api_key": "test-key-123",
                    "base_url": "https://api.anthropic.com",
                    "models": ["claude-3-opus-20240229"]
                }
            },
            "active_provider": "anthropic",
            "active_model": "claude-3-opus-20240229"
        }
        with open(CONFIG_FILE, "w") as f:
            yaml.dump(test_config, f)

        config = load_config()
        assert config["providers"]["anthropic"]["api_key"] == "test-key-123"
        assert config["active_provider"] == "anthropic"
        assert config["active_model"] == "claude-3-opus-20240229"

    def test_load_config_handles_empty_file(self, temp_config_dir):
        """Test that load_config handles empty config file."""
        from arctic_fox.config import load_config, CONFIG_FILE

        CONFIG_FILE.write_text("")
        config = load_config()
        assert "providers" in config


class TestSaveConfig:
    """Tests for save_config function."""

    def test_save_config_writes_to_file(self, temp_config_dir):
        """Test that save_config writes config to file (new format)."""
        from arctic_fox.config import save_config, CONFIG_FILE

        test_config = {
            "providers": {
                "anthropic": {
                    "api_key": "test-key-456",
                    "base_url": "https://api.anthropic.com",
                    "models": ["claude-3-sonnet-20240229"]
                }
            },
            "active_provider": "anthropic",
            "active_model": "claude-3-sonnet-20240229"
        }
        save_config(test_config)

        assert CONFIG_FILE.exists()
        with open(CONFIG_FILE) as f:
            loaded_config = yaml.safe_load(f)
        assert loaded_config is not None
        assert loaded_config["providers"]["anthropic"]["api_key"] == "test-key-456"
        assert loaded_config["active_provider"] == "anthropic"
        assert loaded_config["active_model"] == "claude-3-sonnet-20240229"


class TestGetActiveProviderConfig:
    """Tests for get_active_provider_config function."""

    def test_get_active_provider_config_returns_config(self, temp_config_dir):
        """Test that get_active_provider_config returns the active provider configuration."""
        from arctic_fox.config import get_active_provider_config, CONFIG_FILE

        test_config = {
            "providers": {
                "anthropic": {
                    "api_key": "test-key",
                    "base_url": "https://api.example.com",
                    "models": ["test-model"]
                }
            },
            "active_provider": "anthropic",
            "active_model": "test-model"
        }
        with open(CONFIG_FILE, "w") as f:
            yaml.dump(test_config, f)

        config = get_active_provider_config()
        assert config["provider"] == "anthropic"
        assert config["api_key"] == "test-key"
        assert config["base_url"] == "https://api.example.com"
        assert config["model"] == "test-model"

    def test_get_active_provider_config_empty_when_no_provider(self, temp_config_dir):
        """Test that get_active_provider_config returns empty config when no provider."""
        from arctic_fox.config import get_active_provider_config

        config = get_active_provider_config()
        assert config["provider"] == ""
        assert config["api_key"] == ""


class TestConnection:
    """Tests for test_connection function."""

    @patch("arctic_fox.agent.create_agent")
    def test_connection_success(self, mock_create_agent, temp_config_dir):
        """Test test_connection returns success when agent creates."""
        from arctic_fox.config import add_provider, test_connection

        add_provider("openai", "test-key-12345")
        mock_create_agent.return_value = "mock_agent"

        success, message = test_connection()
        assert success is True
        assert "Connection successful" in message
        assert "Openai" in message or "OpenAI" in message

    @patch("arctic_fox.agent.create_agent")
    def test_connection_no_api_key(self, mock_create_agent, temp_config_dir):
        """Test test_connection returns failure when no API key."""
        from arctic_fox.config import test_connection

        success, message = test_connection()
        assert success is False
        assert "No API key configured" in message

    @patch("arctic_fox.agent.create_agent")
    def test_connection_failure(self, mock_create_agent, temp_config_dir):
        """Test test_connection returns failure on exception."""
        from arctic_fox.config import add_provider, test_connection

        add_provider("openai", "test-key-12345")
        mock_create_agent.side_effect = Exception("Connection error")

        success, message = test_connection()
        assert success is False
        assert "Connection failed" in message


class TestMultiProvider:
    """Tests for multi-provider configuration functions."""

    def test_add_provider_openai(self, temp_config_dir):
        """Test adding an OpenAI provider."""
        from arctic_fox.config import add_provider

        result = add_provider("openai", "sk-test-key-12345")

        assert result["api_key"] == "sk-test-key-12345"
        assert result["base_url"] == "https://api.openai.com/v1"
        assert "gpt-4o-mini" in result["models"]

    def test_add_provider_anthropic(self, temp_config_dir):
        """Test adding an Anthropic provider."""
        from arctic_fox.config import add_provider

        result = add_provider("anthropic", "sk-ant-test-key-12345")

        assert result["api_key"] == "sk-ant-test-key-12345"
        assert result["base_url"] == "https://api.anthropic.com"
        assert "claude-3-haiku-20240307" in result["models"]

    def test_add_provider_with_custom_base_url(self, temp_config_dir):
        """Test adding a provider with custom base URL."""
        from arctic_fox.config import add_provider

        result = add_provider("openai", "sk-test-key", "https://custom.api.com/v1")

        assert result["base_url"] == "https://custom.api.com/v1"

    def test_add_provider_invalid_provider_raises_error(self, temp_config_dir):
        """Test add_provider with invalid provider raises ValueError."""
        from arctic_fox.config import add_provider

        with pytest.raises(ValueError, match="Invalid provider"):
            add_provider("invalid", "test-key")

    def test_add_provider_short_api_key_raises_error(self, temp_config_dir):
        """Test add_provider with short API key raises ValueError."""
        from arctic_fox.config import add_provider

        with pytest.raises(ValueError, match="API key must be at least 10 characters"):
            add_provider("openai", "short")

    def test_add_provider_sets_as_active(self, temp_config_dir):
        """Test that adding first provider sets it as active."""
        from arctic_fox.config import add_provider, get_active_provider, get_active_model

        add_provider("openai", "sk-test-key-12345")

        assert get_active_provider() == "openai"
        assert get_active_model() == "gpt-4o-mini"

    def test_list_providers(self, temp_config_dir):
        """Test listing all providers."""
        from arctic_fox.config import add_provider, list_providers

        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        providers = list_providers()

        assert "openai" in providers
        assert "anthropic" in providers
        assert providers["openai"]["api_key"] == "sk-test-key-1"
        assert providers["anthropic"]["api_key"] == "sk-ant-test-key-2"

    def test_remove_provider(self, temp_config_dir):
        """Test removing a provider."""
        from arctic_fox.config import add_provider, remove_provider, list_providers

        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        remove_provider("openai")

        providers = list_providers()
        assert "openai" not in providers
        assert "anthropic" in providers

    def test_remove_provider_updates_active(self, temp_config_dir):
        """Test that removing active provider updates active to remaining."""
        from arctic_fox.config import (
            add_provider, remove_provider, get_active_provider
        )

        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        remove_provider("openai")

        assert get_active_provider() == "anthropic"

    def test_set_active_provider(self, temp_config_dir):
        """Test setting the active provider."""
        from arctic_fox.config import (
            add_provider, set_active_provider, get_active_provider, get_active_model
        )

        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        set_active_provider("anthropic")

        assert get_active_provider() == "anthropic"
        assert get_active_model() == "claude-3-haiku-20240307"

    def test_set_active_provider_invalid_raises_error(self, temp_config_dir):
        """Test set_active_provider with invalid provider raises ValueError."""
        from arctic_fox.config import add_provider, set_active_provider

        add_provider("openai", "sk-test-key-1")

        with pytest.raises(ValueError, match="not found"):
            set_active_provider("anthropic")

    def test_add_model(self, temp_config_dir):
        """Test adding a model to a provider."""
        from arctic_fox.config import add_provider, add_model, list_providers

        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        providers = list_providers()
        assert "gpt-4" in providers["openai"]["models"]

    def test_remove_model(self, temp_config_dir):
        """Test removing a model from a provider."""
        from arctic_fox.config import add_provider, add_model, remove_model, list_providers

        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        remove_model("openai", "gpt-4")

        providers = list_providers()
        assert "gpt-4" not in providers["openai"]["models"]

    def test_set_active_model(self, temp_config_dir):
        """Test setting the active model."""
        from arctic_fox.config import add_provider, add_model, set_active_model, get_active_model

        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        set_active_model("gpt-4")

        assert get_active_model() == "gpt-4"

    def test_set_active_model_adds_if_not_exists(self, temp_config_dir):
        """Test that set_active_model adds model if it doesn't exist."""
        from arctic_fox.config import add_provider, set_active_model, list_providers, get_active_model

        add_provider("openai", "sk-test-key-1")

        set_active_model("gpt-4-turbo")

        providers = list_providers()
        assert "gpt-4-turbo" in providers["openai"]["models"]
        assert get_active_model() == "gpt-4-turbo"

    def test_list_models_single_provider(self, temp_config_dir):
        """Test listing models for a single provider."""
        from arctic_fox.config import add_provider, add_model, list_models

        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        models = list_models("openai")

        assert "openai" in models
        assert "gpt-4o-mini" in models["openai"]
        assert "gpt-4" in models["openai"]

    def test_list_models_all_providers(self, temp_config_dir):
        """Test listing models for all providers."""
        from arctic_fox.config import add_provider, list_models

        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        models = list_models()

        assert "openai" in models
        assert "anthropic" in models

    def test_get_default_models(self, temp_config_dir):
        """Test getting default models for a provider."""
        from arctic_fox.config import get_default_models

        openai_models = get_default_models("openai")

        assert len(openai_models) > 0
        assert any(m["id"] == "gpt-4o-mini" for m in openai_models)

    def test_get_all_default_models(self, temp_config_dir):
        """Test getting all default models."""
        from arctic_fox.config import get_all_default_models

        all_defaults = get_all_default_models()

        assert "openai" in all_defaults
        assert "anthropic" in all_defaults
        assert len(all_defaults["openai"]) > 0
        assert len(all_defaults["anthropic"]) > 0
