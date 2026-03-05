"""ArcticFox - Configuration management."""
import os
from pathlib import Path
from typing import Optional, Tuple, List, Dict

import yaml


CONFIG_DIR = Path.home() / ".afox"
CONFIG_FILE = CONFIG_DIR / "config.yaml"

# Valid config keys
VALID_KEYS = {"provider", "api_key", "base_url", "model"}

# Default models for each provider
DEFAULT_MODELS = {
    "openai": [
        {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "description": "Fast and cost-effective"},
        {"id": "gpt-4o", "name": "GPT-4o", "description": "Balanced performance"},
        {"id": "gpt-4-turbo", "name": "GPT-4 Turbo", "description": "High capability"},
        {"id": "gpt-4", "name": "GPT-4", "description": "Legacy model"},
    ],
    "anthropic": [
        {"id": "claude-3-haiku-20240307", "name": "Claude 3 Haiku", "description": "Fastest and most economical"},
        {"id": "claude-3-sonnet-20240229", "name": "Claude 3 Sonnet", "description": "Balanced performance"},
        {"id": "claude-3-opus-20240229", "name": "Claude 3 Opus", "description": "Highest capability"},
        {"id": "claude-3-5-sonnet-20241022", "name": "Claude 3.5 Sonnet", "description": "Latest and most capable"},
    ],
}


def ensure_config_dir():
    """Ensure config directory exists."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict:
    """Load configuration from file."""
    ensure_config_dir()
    if not CONFIG_FILE.exists():
        return {
            "providers": {},
            "active_provider": None,
            "active_model": None,
        }
    with open(CONFIG_FILE) as f:
        config = yaml.safe_load(f) or {}
    # Ensure new structure exists
    if "providers" not in config:
        # Migrate old config to new structure
        old_provider = config.get("provider", "openai")
        old_api_key = config.get("api_key", "")
        old_base_url = config.get("base_url", "")
        old_model = config.get("model", "gpt-4o-mini" if old_provider == "openai" else "claude-3-haiku-20240307")

        config["providers"] = {}
        if old_api_key:
            config["providers"][old_provider] = {
                "api_key": old_api_key,
                "base_url": old_base_url,
                "models": [old_model] if old_model else []
            }
        config["active_provider"] = old_provider if old_api_key else None
        config["active_model"] = old_model if old_api_key else None

    return config


def get_active_provider_config() -> dict:
    """Get the active provider's configuration."""
    config = load_config()
    active_provider = config.get("active_provider")

    if not active_provider or active_provider not in config.get("providers", {}):
        # Return empty config if no active provider
        return {
            "provider": "",
            "api_key": "",
            "base_url": "",
            "model": "",
        }

    provider_config = config["providers"][active_provider]
    return {
        "provider": active_provider,
        "api_key": provider_config.get("api_key", ""),
        "base_url": provider_config.get("base_url", ""),
        "model": config.get("active_model", provider_config.get("models", [""])[0] if provider_config.get("models") else ""),
    }


def get_provider_config() -> dict:
    """Get full provider configuration (for backward compatibility)."""
    return get_active_provider_config()


def save_config(config: dict):
    """Save configuration to file."""
    ensure_config_dir()
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(config, f, default_flow_style=False)


def get_api_key() -> Optional[str]:
    """Get API key from config (backward compatible)."""
    config = get_active_provider_config()
    return config.get("api_key", "")


def set_provider(provider: str, api_key: str, base_url: str = None, model: str = None):
    """Set the LLM provider configuration (backward compatible wrapper)."""
    # Use add_provider for the new multi-provider format
    return add_provider(provider, api_key, base_url, model)


def get_config_value(key: str) -> Optional[str]:
    """Get a configuration value by key (backward compatible)."""
    if key not in VALID_KEYS:
        return None
    config = get_active_provider_config()
    value = config.get(key)
    if value is None or value == "":
        return None
    return str(value)


def set_config_value(key: str, value: str):
    """Set a configuration value for the active provider (backward compatible)."""
    if key not in VALID_KEYS:
        raise ValueError(f"Invalid config key: {key}. Valid keys: {', '.join(VALID_KEYS)}")

    config = load_config()
    active_provider = config.get("active_provider")

    if not active_provider:
        raise ValueError("No active provider. Use 'afox setup' to configure a provider.")

    if active_provider not in config.get("providers", {}):
        raise ValueError(f"Provider '{active_provider}' not found in configuration")

    provider_config = config["providers"][active_provider]

    # Validate API key format if setting api_key
    if key == "api_key":
        if not value or len(value) < 10:
            raise ValueError("API key must be at least 10 characters")
        provider_config["api_key"] = value
    elif key == "base_url":
        provider_config["base_url"] = value
    elif key == "model":
        provider_config.setdefault("models", []).append(value)
        config["active_model"] = value
    elif key == "provider":
        # Switch to a different provider
        if value not in ["openai", "anthropic"]:
            raise ValueError("Provider must be 'openai' or 'anthropic'")
        if value in config.get("providers", {}):
            config["active_provider"] = value
            config["active_model"] = config["providers"][value]["models"][0]
        else:
            raise ValueError(f"Provider '{value}' not configured. Use 'afox setup' to add it.")

    save_config(config)


def unset_config_value(key: str):
    """Unset a configuration value for the active provider (backward compatible)."""
    if key not in VALID_KEYS:
        raise ValueError(f"Invalid config key: {key}. Valid keys: {', '.join(VALID_KEYS)}")

    config = load_config()
    active_provider = config.get("active_provider")

    if not active_provider or active_provider not in config.get("providers", {}):
        raise ValueError("No active provider configured")

    provider_config = config["providers"][active_provider]

    if key == "api_key":
        provider_config["api_key"] = ""
    elif key == "base_url":
        provider_config["base_url"] = ""
    elif key == "model":
        config["active_model"] = None

    save_config(config)


def test_connection() -> Tuple[bool, str]:
    """Test the API connection with current config."""
    from arctic_fox.agent import create_agent

    config = get_active_provider_config()
    provider = config.get("provider", "openai")
    api_key = config.get("api_key", "")
    model = config.get("model", "")

    if not api_key:
        return False, "No API key configured"

    try:
        # Try to create an agent (lightweight test)
        agent = create_agent()
        return True, f"Connection successful with {provider.title()} ({model})"
    except Exception as e:
        return False, f"Connection failed: {str(e)}"


# Multi-provider management functions

def add_provider(provider: str, api_key: str, base_url: str = None, models: List[str] = None):
    """Add a provider configuration."""
    if provider not in ["openai", "anthropic"]:
        raise ValueError(f"Invalid provider: {provider}. Must be 'openai' or 'anthropic'")

    if not api_key or len(api_key) < 10:
        raise ValueError("API key must be at least 10 characters")

    config = load_config()
    if "providers" not in config:
        config["providers"] = {}

    # Set default base URL
    if provider == "openai":
        base_url = base_url or "https://api.openai.com/v1"
        default_model = "gpt-4o-mini"
    else:  # anthropic
        base_url = base_url or "https://api.anthropic.com"
        default_model = "claude-3-haiku-20240307"

    # Use provided models or default to the default model
    # Handle both string (single model) and list (multiple models)
    if models:
        if isinstance(models, str):
            provider_models = [models]
        else:
            provider_models = models
    else:
        provider_models = [default_model]

    config["providers"][provider] = {
        "api_key": api_key,
        "base_url": base_url,
        "models": provider_models,
    }

    # Set as active if no active provider
    if not config.get("active_provider"):
        config["active_provider"] = provider
        config["active_model"] = provider_models[0]

    save_config(config)
    return config["providers"][provider]


def remove_provider(provider: str):
    """Remove a provider configuration."""
    config = load_config()
    if "providers" not in config or provider not in config["providers"]:
        raise ValueError(f"Provider '{provider}' not found in configuration")

    del config["providers"][provider]

    # Update active provider if we removed the active one
    if config.get("active_provider") == provider:
        remaining = list(config.get("providers", {}).keys())
        config["active_provider"] = remaining[0] if remaining else None
        if config["active_provider"]:
            config["active_model"] = config["providers"][config["active_provider"]]["models"][0]
        else:
            config["active_model"] = None

    save_config(config)


def list_providers() -> Dict[str, dict]:
    """List all configured providers."""
    config = load_config()
    return config.get("providers", {})


def set_active_provider(provider: str):
    """Set the active provider."""
    config = load_config()
    if "providers" not in config or provider not in config["providers"]:
        raise ValueError(f"Provider '{provider}' not found in configuration")

    config["active_provider"] = provider
    # Set first model as active
    config["active_model"] = config["providers"][provider]["models"][0]

    save_config(config)


def get_active_provider() -> Optional[str]:
    """Get the active provider name."""
    config = load_config()
    return config.get("active_provider")


def get_active_model() -> Optional[str]:
    """Get the active model."""
    config = load_config()
    return config.get("active_model")


def set_active_model(model: str):
    """Set the active model."""
    config = load_config()
    active_provider = config.get("active_provider")

    if not active_provider:
        raise ValueError("No active provider set")

    if active_provider not in config.get("providers", {}):
        raise ValueError(f"Provider '{active_provider}' not found")

    provider_config = config["providers"][active_provider]
    if model not in provider_config.get("models", []):
        # Add the model if it doesn't exist
        provider_config.setdefault("models", []).append(model)

    config["active_model"] = model
    save_config(config)


def add_model(provider: str, model: str):
    """Add a model to a provider."""
    config = load_config()
    if "providers" not in config or provider not in config["providers"]:
        raise ValueError(f"Provider '{provider}' not found in configuration")

    provider_config = config["providers"][provider]
    if "models" not in provider_config:
        provider_config["models"] = []

    if model not in provider_config["models"]:
        provider_config["models"].append(model)

    save_config(config)


def remove_model(provider: str, model: str):
    """Remove a model from a provider."""
    config = load_config()
    if "providers" not in config or provider not in config["providers"]:
        raise ValueError(f"Provider '{provider}' not found in configuration")

    provider_config = config["providers"][provider]
    if "models" not in provider_config:
        return

    if model in provider_config["models"]:
        provider_config["models"].remove(model)

        # Update active model if we removed it
        if config.get("active_model") == model:
            config["active_model"] = provider_config["models"][0] if provider_config["models"] else None

    save_config(config)


def list_models(provider: str = None) -> Dict[str, List[dict]]:
    """List available models for a provider or all providers."""
    if provider:
        config = load_config()
        if provider not in config.get("providers", {}):
            return {}
        provider_config = config["providers"][provider]
        return {provider: provider_config.get("models", [])}

    # Return all providers' models
    config = load_config()
    result = {}
    for prov_name, prov_config in config.get("providers", {}).items():
        result[prov_name] = prov_config.get("models", [])
    return result


def get_default_models(provider: str) -> List[dict]:
    """Get default models for a provider."""
    return DEFAULT_MODELS.get(provider, [])


def get_all_default_models() -> Dict[str, List[dict]]:
    """Get all default models for all providers."""
    return DEFAULT_MODELS
