"""ArcticFox - Configuration management."""
import os
from pathlib import Path
from typing import Optional, Tuple, List, Dict

import yaml


# Support test config directory via environment variable
_TEST_CONFIG_DIR = os.environ.get("AFOX_TEST_CONFIG_DIR")
if _TEST_CONFIG_DIR:
    CONFIG_DIR = Path(_TEST_CONFIG_DIR)
else:
    CONFIG_DIR = Path.home() / ".afox"

CONFIG_FILE = CONFIG_DIR / "config.yaml"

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

    # Ensure the config has the required structure
    if "providers" not in config:
        config["providers"] = {}
    if "active_provider" not in config:
        config["active_provider"] = None
    if "active_model" not in config:
        config["active_model"] = None

    return config


def save_config(config: dict):
    """Save configuration to file."""
    ensure_config_dir()
    with open(CONFIG_FILE, "w") as f:
        yaml.dump(config, f, default_flow_style=False)


def get_active_provider_config() -> dict:
    """Get the active provider's configuration."""
    config = load_config()
    active_provider = config.get("active_provider")

    if not active_provider or active_provider not in config.get("providers", {}):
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


# Alias for backward compatibility with agent.py
get_provider_config = get_active_provider_config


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


# Skills configuration functions

def get_skills_config() -> dict:
    """Get skills configuration from config."""
    config = load_config()
    return config.get("skills", {"enabled": [], "disabled": []})


def save_skills_config(skills_config: dict):
    """Save skills configuration to config."""
    config = load_config()
    config["skills"] = skills_config
    save_config(config)


def get_enabled_skills() -> List[str]:
    """Get list of enabled skills.

    Returns:
        List of enabled skill names. Empty list means all skills are enabled.
    """
    skills_config = get_skills_config()
    return skills_config.get("enabled", [])


def get_disabled_skills() -> List[str]:
    """Get list of disabled skills."""
    skills_config = get_skills_config()
    return skills_config.get("disabled", [])


def is_skill_enabled(skill_name: str) -> bool:
    """Check if a skill is enabled.

    Args:
        skill_name: Name of the skill.

    Returns:
        True if skill is enabled, False otherwise.
    """
    enabled = get_enabled_skills()
    disabled = get_disabled_skills()

    # If we have explicit enabled list, check it
    if enabled:
        return skill_name in enabled

    # If skill is in disabled list, it's disabled
    if skill_name in disabled:
        return False

    # Default: enabled if no explicit list
    return not enabled


def enable_skill(skill_name: str):
    """Enable a skill.

    Args:
        skill_name: Name of the skill to enable.
    """
    skills_config = get_skills_config()
    enabled = skills_config.get("enabled", [])
    disabled = skills_config.get("disabled", [])

    # Remove from disabled if present
    if skill_name in disabled:
        disabled.remove(skill_name)

    # Add to enabled if not present
    if skill_name not in enabled:
        enabled.append(skill_name)

    skills_config["enabled"] = enabled
    skills_config["disabled"] = disabled
    save_skills_config(skills_config)


def disable_skill(skill_name: str):
    """Disable a skill.

    Args:
        skill_name: Name of the skill to disable.
    """
    skills_config = get_skills_config()
    enabled = skills_config.get("enabled", [])
    disabled = skills_config.get("disabled", [])

    # Remove from enabled if present
    if skill_name in enabled:
        enabled.remove(skill_name)

    # Add to disabled if not present
    if skill_name not in disabled:
        disabled.append(skill_name)

    skills_config["enabled"] = enabled
    skills_config["disabled"] = disabled
    save_skills_config(skills_config)


# MCP server configuration functions

def get_mcp_servers() -> Dict[str, dict]:
    """Get all configured MCP servers.

    Returns:
        Dict of server name to server config.
    """
    config = load_config()
    return config.get("mcp_servers", {})


def save_mcp_servers(servers: Dict[str, dict]):
    """Save MCP servers configuration."""
    config = load_config()
    config["mcp_servers"] = servers
    save_config(config)


def add_mcp_server(
    name: str,
    command: str,
    args: List[str] = None,
    env: Dict[str, str] = None,
):
    """Add an MCP server configuration.

    Args:
        name: Name of the MCP server.
        command: Command to run (e.g., "python", "node", "npx").
        args: Arguments for the command.
        env: Environment variables.
    """
    if not name:
        raise ValueError("Server name is required")

    servers = get_mcp_servers()
    servers[name] = {
        "command": command,
        "args": args or [],
        "env": env or {},
        "enabled": True,
    }
    save_mcp_servers(servers)


def remove_mcp_server(name: str):
    """Remove an MCP server configuration.

    Args:
        name: Name of the MCP server to remove.
    """
    servers = get_mcp_servers()
    if name not in servers:
        raise ValueError(f"MCP server '{name}' not found")

    del servers[name]
    save_mcp_servers(servers)


def is_mcp_server_enabled(name: str) -> bool:
    """Check if an MCP server is enabled.

    Args:
        name: Name of the MCP server.

    Returns:
        True if enabled, False otherwise.
    """
    servers = get_mcp_servers()
    if name not in servers:
        return False
    return servers[name].get("enabled", True)


def enable_mcp_server(name: str):
    """Enable an MCP server.

    Args:
        name: Name of the MCP server.
    """
    servers = get_mcp_servers()
    if name not in servers:
        raise ValueError(f"MCP server '{name}' not found")

    servers[name]["enabled"] = True
    save_mcp_servers(servers)


def disable_mcp_server(name: str):
    """Disable an MCP server.

    Args:
        name: Name of the MCP server.
    """
    servers = get_mcp_servers()
    if name not in servers:
        raise ValueError(f"MCP server '{name}' not found")

    servers[name]["enabled"] = False
    save_mcp_servers(servers)
