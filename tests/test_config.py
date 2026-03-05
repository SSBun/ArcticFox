"""Tests for ArcticFox configuration management."""
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch, Mock

import pytest
import yaml

from arctic_fox.config import (
    CONFIG_DIR,
    CONFIG_FILE,
    VALID_KEYS,
    ensure_config_dir,
    load_config,
    save_config,
    get_api_key,
    get_provider_config,
    get_active_provider_config,
    set_provider,
    get_config_value,
    set_config_value,
    unset_config_value,
    test_connection,
    add_provider,
    remove_provider,
    list_providers,
    set_active_provider,
    get_active_provider,
    get_active_model,
    set_active_model,
    add_model,
    remove_model as config_remove_model,
    list_models,
    get_default_models,
    get_all_default_models,
)


@pytest.fixture
def backup_config():
    """Backup and restore the real config file."""
    backup_path = None
    if CONFIG_FILE.exists():
        backup_path = CONFIG_FILE.with_suffix('.yaml.bak')
        shutil.copy(CONFIG_FILE, backup_path)

    yield

    # Restore backup
    if backup_path and backup_path.exists():
        shutil.copy(backup_path, CONFIG_FILE)
        backup_path.unlink()
    elif CONFIG_FILE.exists():
        CONFIG_FILE.unlink()


# Use backup_config for all tests that need a clean state
@pytest.fixture
def clean_config(backup_config):
    """Provide a clean config state."""
    # Remove existing config to start fresh
    if CONFIG_FILE.exists():
        CONFIG_FILE.unlink()
    yield


class TestEnsureConfigDir:
    """Tests for ensure_config_dir function."""

    def test_ensure_config_dir_creates_directory(self):
        """Test that ensure_config_dir creates the config directory."""
        # Remove the config directory if it exists (using rmtree to handle non-empty dirs)
        import shutil
        if CONFIG_DIR.exists():
            shutil.rmtree(CONFIG_DIR)

        ensure_config_dir()
        assert CONFIG_DIR.exists()
        assert CONFIG_DIR.is_dir()


class TestLoadConfig:
    """Tests for load_config function."""

    def test_load_config_returns_default_when_no_file(self, clean_config):
        """Test that load_config returns default config when file doesn't exist."""
        config = load_config()
        # New config format has providers, active_provider, active_model
        assert "providers" in config
        assert config["active_provider"] is None
        assert config["active_model"] is None

    def test_load_config_reads_existing_file(self, clean_config):
        """Test that load_config reads from existing config file (new format)."""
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

    def test_load_config_handles_empty_file(self, clean_config):
        """Test that load_config handles empty config file."""
        CONFIG_FILE.write_text("")
        config = load_config()
        # New format returns providers dict even for empty file
        assert "providers" in config

    def test_load_config_migrates_old_config(self, clean_config):
        """Test that load_config migrates old config format to new format."""
        old_config = {
            "provider": "openai",
            "api_key": "sk-test-key",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4o-mini"
        }
        with open(CONFIG_FILE, "w") as f:
            yaml.dump(old_config, f)

        config = load_config()
        # Should migrate to new format
        assert "providers" in config
        assert "openai" in config["providers"]
        assert config["providers"]["openai"]["api_key"] == "sk-test-key"
        assert config["active_provider"] == "openai"
        assert config["active_model"] == "gpt-4o-mini"


class TestSaveConfig:
    """Tests for save_config function."""

    def test_save_config_writes_to_file(self, clean_config):
        """Test that save_config writes config to file (new format)."""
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
        # Check that the values are correct
        assert loaded_config is not None
        assert loaded_config["providers"]["anthropic"]["api_key"] == "test-key-456"
        assert loaded_config["providers"]["anthropic"]["base_url"] == "https://api.anthropic.com"
        assert loaded_config["active_provider"] == "anthropic"
        assert loaded_config["active_model"] == "claude-3-sonnet-20240229"


class TestGetApiKey:
    """Tests for get_api_key function."""

    def test_get_api_key_returns_key_from_config(self, clean_config):
        """Test that get_api_key returns the API key from config."""
        save_config({"api_key": "my-secret-key"})
        assert get_api_key() == "my-secret-key"

    def test_get_api_key_returns_empty_string_when_missing(self, clean_config):
        """Test that get_api_key returns empty string when key not set."""
        assert get_api_key() == ""


class TestGetProviderConfig:
    """Tests for get_provider_config function."""

    def test_get_provider_config_returns_full_config(self, clean_config):
        """Test that get_provider_config returns the active provider configuration."""
        # Create new format config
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

        config = get_provider_config()
        # Returns old-style format for backward compatibility
        assert config["provider"] == "anthropic"
        assert config["api_key"] == "test-key"
        assert config["base_url"] == "https://api.example.com"
        assert config["model"] == "test-model"

    def test_get_active_provider_config(self, clean_config):
        """Test that get_active_provider_config returns active provider configuration."""
        from arctic_fox.config import add_provider
        add_provider("openai", "sk-test-key-12345", "https://custom.api.com/v1", "gpt-4")

        config = get_active_provider_config()
        assert config["provider"] == "openai"
        assert config["api_key"] == "sk-test-key-12345"
        assert config["base_url"] == "https://custom.api.com/v1"
        assert config["model"] == "gpt-4"


class TestSetProvider:
    """Tests for set_provider function."""

    def test_set_provider_openai_defaults(self, clean_config):
        """Test set_provider with OpenAI using defaults."""
        set_provider("openai", "sk-test-key")
        config = load_config()

        assert config["provider"] == "openai"
        assert config["api_key"] == "sk-test-key"
        assert config["base_url"] == "https://api.openai.com/v1"
        assert config["model"] == "gpt-4o-mini"

    def test_set_provider_openai_custom_values(self, clean_config):
        """Test set_provider with OpenAI using custom values."""
        set_provider("openai", "sk-test-key", "https://custom.api.com/v1", "gpt-4")
        config = load_config()

        assert config["provider"] == "openai"
        assert config["api_key"] == "sk-test-key"
        assert config["base_url"] == "https://custom.api.com/v1"
        assert config["model"] == "gpt-4"

    def test_set_provider_anthropic_defaults(self, clean_config):
        """Test set_provider with Anthropic using defaults."""
        set_provider("anthropic", "sk-ant-test-key")
        config = load_config()

        assert config["provider"] == "anthropic"
        assert config["api_key"] == "sk-ant-test-key"
        assert config["base_url"] == "https://api.anthropic.com"
        assert config["model"] == "claude-3-haiku-20240307"

    def test_set_provider_anthropic_custom_values(self, clean_config):
        """Test set_provider with Anthropic using custom values."""
        set_provider("anthropic", "sk-ant-test-key", "https://custom.api.com", "claude-3-opus-20240229")
        config = load_config()

        assert config["provider"] == "anthropic"
        assert config["api_key"] == "sk-ant-test-key"
        assert config["base_url"] == "https://custom.api.com"
        assert config["model"] == "claude-3-opus-20240229"


class TestGetConfigValue:
    """Tests for get_config_value function."""

    def test_get_config_value_valid_key(self, clean_config):
        """Test get_config_value with valid keys."""
        save_config({"provider": "anthropic", "api_key": "test-key"})
        assert get_config_value("provider") == "anthropic"

    def test_get_config_value_invalid_key(self, clean_config):
        """Test get_config_value with invalid key returns None."""
        assert get_config_value("invalid_key") is None

    def test_get_config_value_empty_string_returns_none(self, clean_config):
        """Test get_config_value returns None for empty string."""
        save_config({"api_key": ""})
        assert get_config_value("api_key") is None

    def test_get_config_value_none_returns_none(self, clean_config):
        """Test get_config_value returns None when value is None."""
        save_config({"api_key": None})
        assert get_config_value("api_key") is None


class TestSetConfigValue:
    """Tests for set_config_value function."""

    def test_set_config_value_valid_key(self, clean_config):
        """Test set_config_value with valid key."""
        set_config_value("provider", "anthropic")
        config = load_config()
        assert config["provider"] == "anthropic"

    def test_set_config_value_invalid_key_raises_error(self, clean_config):
        """Test set_config_value with invalid key raises ValueError."""
        with pytest.raises(ValueError, match="Invalid config key"):
            set_config_value("invalid_key", "value")

    def test_set_config_value_short_api_key_raises_error(self, clean_config):
        """Test set_config_value with short API key raises ValueError."""
        with pytest.raises(ValueError, match="API key must be at least 10 characters"):
            set_config_value("api_key", "short")

    def test_set_config_value_invalid_provider_raises_error(self, clean_config):
        """Test set_config_value with invalid provider raises ValueError."""
        with pytest.raises(ValueError, match="Provider must be"):
            set_config_value("provider", "invalid_provider")


class TestUnsetConfigValue:
    """Tests for unset_config_value function."""

    def test_unset_config_value_removes_key(self, clean_config):
        """Test unset_config_value removes the key from config."""
        save_config({"provider": "anthropic", "api_key": "test-key", "model": "test-model"})
        unset_config_value("api_key")
        config = load_config()

        assert "api_key" not in config
        assert config["provider"] == "anthropic"
        assert config["model"] == "test-model"

    def test_unset_config_value_invalid_key_raises_error(self, clean_config):
        """Test unset_config_value with invalid key raises ValueError."""
        with pytest.raises(ValueError, match="Invalid config key"):
            unset_config_value("invalid_key")


class TestConnection:
    """Tests for test_connection function."""

    @patch("arctic_fox.agent.create_agent")
    def test_connection_success(self, mock_create_agent, clean_config):
        """Test test_connection returns success when agent creates."""
        save_config({
            "provider": "openai",
            "api_key": "test-key-12345",
            "model": "gpt-4o-mini"
        })
        mock_create_agent.return_value = "mock_agent"

        success, message = test_connection()
        assert success is True
        assert "Connection successful" in message
        # provider.title() on "openai" returns "Openai", not "OpenAI"
        assert "Openai" in message or "OpenAI" in message

    @patch("arctic_fox.agent.create_agent")
    def test_connection_no_api_key(self, mock_create_agent, clean_config):
        """Test test_connection returns failure when no API key."""
        save_config({"api_key": ""})

        success, message = test_connection()
        assert success is False
        assert "No API key configured" in message

    @patch("arctic_fox.agent.create_agent")
    def test_connection_failure(self, mock_create_agent, clean_config):
        """Test test_connection returns failure on exception."""
        save_config({
            "provider": "openai",
            "api_key": "test-key-12345",
            "model": "gpt-4o-mini"
        })
        mock_create_agent.side_effect = Exception("Connection error")

        success, message = test_connection()
        assert success is False
        assert "Connection failed" in message


class TestMultiProvider:
    """Tests for multi-provider configuration functions."""

    def test_add_provider_openai(self, clean_config):
        """Test adding an OpenAI provider."""
        result = add_provider("openai", "sk-test-key-12345")

        assert result["api_key"] == "sk-test-key-12345"
        assert result["base_url"] == "https://api.openai.com/v1"
        assert "gpt-4o-mini" in result["models"]

    def test_add_provider_anthropic(self, clean_config):
        """Test adding an Anthropic provider."""
        result = add_provider("anthropic", "sk-ant-test-key-12345")

        assert result["api_key"] == "sk-ant-test-key-12345"
        assert result["base_url"] == "https://api.anthropic.com"
        assert "claude-3-haiku-20240307" in result["models"]

    def test_add_provider_with_custom_base_url(self, clean_config):
        """Test adding a provider with custom base URL."""
        result = add_provider("openai", "sk-test-key", "https://custom.api.com/v1")

        assert result["base_url"] == "https://custom.api.com/v1"

    def test_add_provider_invalid_provider_raises_error(self, clean_config):
        """Test add_provider with invalid provider raises ValueError."""
        with pytest.raises(ValueError, match="Invalid provider"):
            add_provider("invalid", "test-key")

    def test_add_provider_short_api_key_raises_error(self, clean_config):
        """Test add_provider with short API key raises ValueError."""
        with pytest.raises(ValueError, match="API key must be at least 10 characters"):
            add_provider("openai", "short")

    def test_add_provider_sets_as_active(self, clean_config):
        """Test that adding first provider sets it as active."""
        add_provider("openai", "sk-test-key-12345")

        assert get_active_provider() == "openai"
        assert get_active_model() == "gpt-4o-mini"

    def test_list_providers(self, clean_config):
        """Test listing all providers."""
        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        providers = list_providers()

        assert "openai" in providers
        assert "anthropic" in providers
        assert providers["openai"]["api_key"] == "sk-test-key-1"
        assert providers["anthropic"]["api_key"] == "sk-ant-test-key-2"

    def test_remove_provider(self, clean_config):
        """Test removing a provider."""
        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        remove_provider("openai")

        providers = list_providers()
        assert "openai" not in providers
        assert "anthropic" in providers

    def test_remove_provider_updates_active(self, clean_config):
        """Test that removing active provider updates active to remaining."""
        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        # OpenAI is active (added first), remove it
        remove_provider("openai")

        # Active should now be anthropic
        assert get_active_provider() == "anthropic"

    def test_set_active_provider(self, clean_config):
        """Test setting the active provider."""
        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        set_active_provider("anthropic")

        assert get_active_provider() == "anthropic"
        assert get_active_model() == "claude-3-haiku-20240307"

    def test_set_active_provider_invalid_raises_error(self, clean_config):
        """Test set_active_provider with invalid provider raises ValueError."""
        add_provider("openai", "sk-test-key-1")

        with pytest.raises(ValueError, match="not found"):
            set_active_provider("anthropic")

    def test_add_model(self, clean_config):
        """Test adding a model to a provider."""
        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        providers = list_providers()
        assert "gpt-4" in providers["openai"]["models"]

    def test_remove_model(self, clean_config):
        """Test removing a model from a provider."""
        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        config_remove_model("openai", "gpt-4")

        providers = list_providers()
        assert "gpt-4" not in providers["openai"]["models"]

    def test_set_active_model(self, clean_config):
        """Test setting the active model."""
        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        set_active_model("gpt-4")

        assert get_active_model() == "gpt-4"

    def test_set_active_model_adds_if_not_exists(self, clean_config):
        """Test that set_active_model adds model if it doesn't exist."""
        add_provider("openai", "sk-test-key-1")

        set_active_model("gpt-4-turbo")

        providers = list_providers()
        assert "gpt-4-turbo" in providers["openai"]["models"]
        assert get_active_model() == "gpt-4-turbo"

    def test_list_models_single_provider(self, clean_config):
        """Test listing models for a single provider."""
        add_provider("openai", "sk-test-key-1")
        add_model("openai", "gpt-4")

        models = list_models("openai")

        assert "openai" in models
        assert "gpt-4o-mini" in models["openai"]
        assert "gpt-4" in models["openai"]

    def test_list_models_all_providers(self, clean_config):
        """Test listing models for all providers."""
        add_provider("openai", "sk-test-key-1")
        add_provider("anthropic", "sk-ant-test-key-2")

        models = list_models()

        assert "openai" in models
        assert "anthropic" in models

    def test_get_default_models(self, clean_config):
        """Test getting default models for a provider."""
        openai_models = get_default_models("openai")

        assert len(openai_models) > 0
        assert any(m["id"] == "gpt-4o-mini" for m in openai_models)

    def test_get_all_default_models(self, clean_config):
        """Test getting all default models."""
        all_defaults = get_all_default_models()

        assert "openai" in all_defaults
        assert "anthropic" in all_defaults
        assert len(all_defaults["openai"]) > 0
        assert len(all_defaults["anthropic"]) > 0

    def test_get_active_provider_config(self, clean_config):
        """Test getting active provider configuration."""
        add_provider("openai", "sk-test-key-12345", "https://custom.api.com/v1", "gpt-4")

        config = get_active_provider_config()

        assert config["provider"] == "openai"
        assert config["api_key"] == "sk-test-key-12345"
        assert config["base_url"] == "https://custom.api.com/v1"
        assert config["model"] == "gpt-4"
