"""ArcticFox - CLI interface."""
import sys
from typing import Optional, Tuple

from arctic_fox.agent import create_agent, run_agent
from arctic_fox.config import (
    load_config,
    get_active_provider_config,
    get_active_provider,
    get_active_model,
    set_active_provider,
    set_active_model,
    list_providers,
    list_models,
    get_default_models,
    get_all_default_models,
    add_model,
)


def print_header():
    """Print the session header."""
    print()
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║  🦊 ArcticFox - Multi-Provider AI Assistant                   ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print()


def print_status():
    """Print current status."""
    provider = get_active_provider()
    model = get_active_model()

    if provider:
        print(f"  Active Provider: {provider.title()}")
        print(f"  Active Model: {model or 'None'}")
    else:
        print("  No active provider configured")

    providers = list_providers()
    if providers:
        print(f"  Configured Providers: {', '.join(p.title() for p in providers.keys())}")

    print()


def print_help():
    """Print available commands."""
    print("  Available Commands:")
    print("    /help          - Show this help message")
    print("    /status        - Show current status")
    print("    /models        - List available models and switch models")
    print("    /providers     - List configured providers")
    print("    /switch <provider> - Switch active provider")
    print("    /clear         - Clear conversation history")
    print("    /quit          - Quit the session")
    print()


def print_models():
    """Print available models."""
    print("\n  Available Models\n")

    active_provider = get_active_provider()
    active_model = get_active_model()

    providers = list_providers()

    if not providers:
        print("  No providers configured. Use 'afox setup' to add a provider.")
        return

    for provider_name, provider_config in providers.items():
        is_active = provider_name == active_provider
        active_prefix = "✓ " if is_active else "  "

        print(f"  {active_prefix}[{provider_name.title()}]")

        models = provider_config.get("models", [])
        if models:
            for model in models:
                is_model_active = is_active and model == active_model
                model_prefix = "→ " if is_model_active else "    "
                print(f"  {model_prefix}{model}")
        else:
            print("       No models configured")

        print()

    # Show default models for each provider type
    print("  Default Available Models (add these with /models add <model>):\n")

    all_defaults = get_all_default_models()
    for provider_name, default_models in all_defaults.items():
        if provider_name in providers:
            print(f"    [{provider_name.title()}]")
            for model_info in default_models:
                print(f"      {model_info['id']} - {model_info['name']}")
                print(f"        ({model_info['description']})")
            print()

    print("  Usage:")
    print("    /models switch <model>     - Switch to a different model")
    print("    /models add <model>        - Add a new model")
    print("    /models remove <model>     - Remove a model")
    print()


def handle_models_command(args: list) -> bool:
    """Handle /models command."""
    if not args:
        print_models()
        return True

    action = args[0].lower()

    if action == "switch":
        if len(args) < 2:
            print("  Usage: /models switch <model>")
            return True

        model = args[1]
        try:
            set_active_model(model)
            print(f"  ✓ Switched to model: {model}\n")
            # Recreate agent with new model
            return "recreate_agent"
        except Exception as e:
            print(f"  ✗ Error switching model: {e}\n")
            return True

    elif action == "add":
        if len(args) < 2:
            print("  Usage: /models add <model>")
            return True

        model = args[1]
        provider = get_active_provider()
        if not provider:
            print("  ✗ No active provider. Use /switch <provider> first.")
            return True

        try:
            add_model(provider, model)
            print(f"  ✓ Added model '{model}' to provider '{provider}'")
            # Ask if they want to switch to it
            print(f"  Use '/models switch {model}' to start using it\n")
            return True
        except Exception as e:
            print(f"  ✗ Error adding model: {e}\n")
            return True

    elif action == "remove":
        if len(args) < 2:
            print("  Usage: /models remove <model>")
            return True

        model = args[1]
        provider = get_active_provider()
        if not provider:
            print("  ✗ No active provider.")
            return True

        try:
            from arctic_fox.config import remove_model
            remove_model(provider, model)
            print(f"  ✓ Removed model '{model}' from provider '{provider}'\n")
            return True
        except Exception as e:
            print(f"  ✗ Error removing model: {e}\n")
            return True

    else:
        print(f"  Unknown action: {action}")
        print("  Usage: /models [switch|add|remove] <model>\n")
        return True


def handle_providers_command():
    """Handle /providers command."""
    providers = list_providers()
    active = get_active_provider()

    print("\n  Configured Providers\n")

    if not providers:
        print("  No providers configured.")
        print("  Run 'afox setup' to add a provider.\n")
        return

    for provider_name, provider_config in providers.items():
        is_active = provider_name == active
        status = " [ACTIVE]" if is_active else ""
        print(f"  {provider_name.title()}{status}")
        print(f"    API Key: {provider_config['api_key'][:10]}...")
        print(f"    Base URL: {provider_config.get('base_url', 'N/A')}")
        print(f"    Models: {', '.join(provider_config.get('models', []))}")
        print()


def handle_switch_command(args: list) -> bool:
    """Handle /switch command."""
    if len(args) < 1:
        print("  Usage: /switch <provider>")
        return True

    provider = args[0].lower()
    providers = list_providers()

    if provider not in providers:
        print(f"  ✗ Provider '{provider}' not found.")
        print(f"  Available providers: {', '.join(providers.keys())}\n")
        return True

    try:
        set_active_provider(provider)
        print(f"  ✓ Switched to provider: {provider.title()}\n")
        # Recreate agent with new provider
        return "recreate_agent"
    except Exception as e:
        print(f"  ✗ Error switching provider: {e}\n")
        return True


def handle_slash_command(input_str: str) -> Tuple[bool, Optional[str]]:
    """
    Handle slash commands.

    Returns:
        Tuple of (should_continue, action)
        - should_continue: False if we should quit, True otherwise
        - action: "recreate_agent" if we need to recreate the agent, None otherwise
    """
    parts = input_str.split()
    command = parts[0].lower()
    args = parts[1:] if len(parts) > 1 else []

    if command == "/quit" or command == "/exit" or command == "/q":
        print("\n  Goodbye! 🦊\n")
        return False, None

    elif command == "/help" or command == "/h" or command == "/?":
        print_help()
        return True, None

    elif command == "/status" or command == "/s":
        print_status()
        return True, None

    elif command == "/models" or command == "/m":
        action = handle_models_command(args)
        if action == "recreate_agent":
            return True, "recreate_agent"
        return True, None

    elif command == "/providers" or command == "/p":
        handle_providers_command()
        return True, None

    elif command == "/switch":
        action = handle_switch_command(args)
        if action == "recreate_agent":
            return True, "recreate_agent"
        return True, None

    elif command == "/clear" or command == "/c":
        return True, "clear_history"

    else:
        print(f"  Unknown command: {command}")
        print("  Type /help for available commands\n")
        return True, None


def run_cli():
    """Run the CLI chat interface."""
    print_header()

    # Check if we have any providers configured
    config = load_config()
    providers = list_providers()

    if not providers:
        print("  No providers configured. Run 'afox setup' to add a provider.\n")
        sys.exit(1)

    # Check active provider
    active_provider = get_active_provider()
    if not active_provider:
        print("  No active provider set. Setting first available provider as active.\n")
        first_provider = list(providers.keys())[0]
        set_active_provider(first_provider)

    print_status()

    # Show help on first run
    print("  Type /help for available commands\n")

    # Create agent
    try:
        agent = create_agent()
    except Exception as e:
        print(f"  Error initializing agent: {e}")
        print(f"  Run 'afox setup' to configure your API keys.\n")
        sys.exit(1)

    conversation_history = []

    while True:
        try:
            user_input = input("❯ ").strip()
        except EOFError:
            break
        except KeyboardInterrupt:
            print("\n  Use /quit to exit\n")
            continue

        if not user_input:
            continue

        # Handle legacy exit commands
        if user_input.lower() in ["exit", "quit", "q"]:
            print("\n  Goodbye! 🦊\n")
            break

        # Handle slash commands
        if user_input.startswith("/"):
            should_continue, action = handle_slash_command(user_input)

            if not should_continue:
                break

            if action == "recreate_agent":
                # Recreate agent with new configuration
                try:
                    agent = create_agent()
                    print_status()
                except Exception as e:
                    print(f"  Error reinitializing agent: {e}\n")

            elif action == "clear_history":
                conversation_history = []
                print("  ✓ Conversation history cleared\n")

            continue

        # Add to history
        conversation_history.append(("user", user_input))

        # Build context
        context = "\n".join([f"{role}: {content}" for role, content in conversation_history[-5:]])
        full_message = f"Conversation history:\n{context}\n\nCurrent request: {user_input}"

        print("⏳ Thinking...")

        try:
            response = run_agent(agent, full_message)
            conversation_history.append(("assistant", response))

            # Extract text from response if it's a list (Claude style)
            if isinstance(response, list):
                text_parts = []
                for item in response:
                    if isinstance(item, dict):
                        if item.get("type") == "text":
                            text_parts.append(item.get("text", ""))
                        elif item.get("type") == "thinking":
                            pass
                response = " ".join(text_parts) if text_parts else str(response)

            print(f"🦊 {response}\n")
        except Exception as e:
            print(f"Error: {e}\n")


if __name__ == "__main__":
    run_cli()
