"""ArcticFox - CLI interface."""
import sys
import select
import tty
import termios
from typing import Optional, Tuple, List

from rich.prompt import Prompt
from rich.console import Console

from arctic_fox.agent import create_agent, run_agent

# ANSI color codes for terminal output
class Colors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BOLD = "\033[1m"
    UNDERLINE = "\033[4m"
    RESET = "\033[0m"

# Rich console for formatted output
console = Console()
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
from arctic_fox.sessions import (
    list_sessions,
    list_sessions_for_resume,
    save_session,
    load_session,
    load_session_messages,
    delete_session,
    generate_auto_save_name,
    update_current_auto_save,
    get_current_auto_save_session,
)


def read_input_escape() -> str:
    """Read input with ESC key detection and Shift+Enter for new lines.

    Returns:
        The user input, or "__ESC__" if ESC was pressed.
    """
    # Save terminal settings
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)

    try:
        # Set terminal to raw mode (no echo - we handle it manually)
        tty.setraw(fd)

        # Print prompt
        sys.stdout.write(f"{Colors.BLUE}❯{Colors.RESET} ")
        sys.stdout.flush()

        chars = []
        while True:
            char = sys.stdin.read(1)

            if char == '\x1b':  # ESC - check if it's an escape sequence or exit
                # Check if it's an escape sequence (arrow keys, etc.)
                if select.select([sys.stdin], [], [], 0)[0]:
                    next_char = sys.stdin.read(1)
                    if next_char == '[':
                        # It's an escape sequence - read the rest and ignore
                        if select.select([sys.stdin], [], [], 0)[0]:
                            sys.stdin.read(1)  # Read final char of sequence
                        continue  # Ignore escape sequences (arrow keys, etc.)
                # If not part of a sequence, it's the ESC key - exit
                print()
                return "__ESC__"
            elif char == '\r':  # Enter (carriage return)
                print()
                break
            elif char == '\n':  # Shift+Enter (newline) - new line
                sys.stdout.write("\n")
                sys.stdout.write("  ")  # Indent for continuation
                sys.stdout.flush()
                chars.append("\n  ")
            elif char == '\x7f':  # Backspace
                if chars:
                    # Check if we need to handle newline + indent
                    if len(chars) >= 3 and chars[-1] == " " and chars[-2] == " " and chars[-3] == "\n":
                        chars.pop()  # Remove space
                        chars.pop()  # Remove space
                        chars.pop()  # Remove newline
                    else:
                        chars.pop()

                    # Always redraw for simplicity
                    content = ''.join(chars)
                    num_lines = content.count('\n') + 1
                    # Clear all lines
                    for _ in range(num_lines):
                        sys.stdout.write("\r\x1b[2K")
                    sys.stdout.flush()
                    # Reprint
                    sys.stdout.write(f"{Colors.BLUE}❯{Colors.RESET} ")
                    if chars:
                        for c in chars:
                            sys.stdout.write(c)
                    sys.stdout.flush()
            else:
                chars.append(char)
                sys.stdout.write(char)
                sys.stdout.flush()

        return ''.join(chars).strip()

    finally:
        # Restore terminal settings
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


def print_header():
    """Print the session header."""
    print()
    print(f"{Colors.CYAN}╔══════════════════════════════════════════════════════════════╗")
    print(f"║  🦊 ArcticFox - Multi-Provider AI Assistant                   ║")
    print(f"╚══════════════════════════════════════════════════════════════╝{Colors.RESET}")
    print()


def print_status():
    """Print current status."""
    provider = get_active_provider()
    model = get_active_model()

    if provider:
        print(f"  {Colors.GREEN}Active Provider:{Colors.RESET} {provider.title()}")
        print(f"  {Colors.GREEN}Active Model:{Colors.RESET} {model or 'None'}")
    else:
        print(f"  {Colors.YELLOW}No active provider configured{Colors.RESET}")

    providers = list_providers()
    if providers:
        print(f"  {Colors.CYAN}Configured Providers:{Colors.RESET} {', '.join(p.title() for p in providers.keys())}")

    print()


def print_help():
    """Print available commands."""
    print("  Available Commands:")
    print("    /help          - Show this help message")
    print("    /status        - Show current status")
    print("    /models        - List available models and switch models")
    print("    /providers     - List configured providers")
    print("    /switch <provider> - Switch active provider")
    print("    /resume        - Select and load a saved session")
    print("    /save <name>   - Save current conversation")
    print("    /sessions      - List saved sessions")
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
            print(f"  {Colors.GREEN}✓ Switched to model: {model}{Colors.RESET}\n")
            # Recreate agent with new model
            return "recreate_agent"
        except Exception as e:
            print(f"  {Colors.RED}✗ Error switching model: {e}{Colors.RESET}\n")
            return True

    elif action == "add":
        if len(args) < 2:
            print("  Usage: /models add <model>")
            return True

        model = args[1]
        provider = get_active_provider()
        if not provider:
            print(f"  {Colors.RED}✗ No active provider. Use /switch <provider> first.{Colors.RESET}")
            return True

        try:
            add_model(provider, model)
            print(f"  {Colors.GREEN}✓ Added model '{model}' to provider '{provider}'{Colors.RESET}")
            # Ask if they want to switch to it
            print(f"  Use '/models switch {model}' to start using it\n")
            return True
        except Exception as e:
            print(f"  {Colors.RED}✗ Error adding model: {e}{Colors.RESET}\n")
            return True

    elif action == "remove":
        if len(args) < 2:
            print("  Usage: /models remove <model>")
            return True

        model = args[1]
        provider = get_active_provider()
        if not provider:
            print(f"  {Colors.RED}✗ No active provider.{Colors.RESET}")
            return True

        try:
            from arctic_fox.config import remove_model
            remove_model(provider, model)
            print(f"  ✓ Removed model '{model}' from provider '{provider}'\n")
            return True
        except Exception as e:
            print(f"  {Colors.RED}✗ Error removing model: {e}{Colors.RESET}\n")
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
        print(f"  {Colors.RED}✗ Provider '{provider}' not found.{Colors.RESET}")
        print(f"  Available providers: {', '.join(providers.keys())}\n")
        return True

    try:
        set_active_provider(provider)
        print(f"  {Colors.GREEN}✓ Switched to provider: {provider.title()}{Colors.RESET}\n")
        # Recreate agent with new provider
        return "recreate_agent"
    except Exception as e:
        print(f"  {Colors.RED}✗ Error switching provider: {e}{Colors.RESET}\n")
        return True


def handle_sessions_command(args: list) -> Tuple[bool, Optional[str], Optional[list]]:
    """Handle /sessions command."""
    sessions = list_sessions_for_resume()

    if not sessions:
        print("\n  No saved sessions found.")
        print("  Use /save <name> to save a conversation\n")
        return True, None, None

    print("\n  Saved Sessions\n")
    for session in sessions[:10]:  # Show last 10
        print(f"  [{session['index']}] {session['name']}")
        print(f"      {session['created']} • {session['message_count']} messages • {session['provider']}/{session['model']}")
        print()

    if len(sessions) > 10:
        print(f"  ... and {len(sessions) - 10} more sessions")
        print("  Use 'afox sessions list' to see all\n")

    return True, None, None


def handle_resume_command() -> Tuple[bool, Optional[str], Optional[List[tuple]]]:
    """Handle /resume command with interactive session selection."""
    sessions = list_sessions_for_resume()

    if not sessions:
        print("\n  No saved sessions found.")
        print("  Start a conversation and use /save <name> to save it\n")
        return True, None, None

    print("\n  Select a session to resume:\n")

    # Show sessions for selection
    for session in sessions[:10]:
        print(f"  [{session['index']}] {session['name']}")
        print(f"      {session['created']} • {session['message_count']} messages")
        print()

    if len(sessions) > 10:
        print(f"  ... showing 10 of {len(sessions)} sessions\n")

    # Get user selection
    try:
        choice = Prompt.ask(
            "  Enter session number (or 0 to cancel)",
            default="0",
            show_default=False
        )
        choice_num = int(choice)

        if choice_num == 0:
            print("  Cancelled\n")
            return True, None, None

        # Find the selected session
        selected = None
        for session in sessions:
            if session["index"] == choice_num:
                selected = session
                break

        if not selected:
            print(f"  ✗ Invalid session number: {choice_num}\n")
            return True, None, None

        # Load the session
        messages = load_session_messages(selected["name"])
        if messages is None:
            print(f"  {Colors.RED}✗ Error loading session: {selected['name']}{Colors.RESET}\n")
            return True, None, None

        print(f"  {Colors.GREEN}✓ Loaded session: {selected['name']} ({len(messages)} messages){Colors.RESET}\n")
        return True, None, messages

    except (ValueError, KeyboardInterrupt):
        print("\n  Cancelled\n")
        return True, None, None
    except Exception as e:
        print(f"  {Colors.RED}✗ Error: {e}{Colors.RESET}\n")
        return True, None, None


def handle_save_command(args: list, conversation_history: list, provider: str, model: str) -> Tuple[bool, Optional[str], Optional[list]]:
    """Handle /save command."""
    if len(args) < 1:
        print("  Usage: /save <session_name>")
        return True, None, None

    name = args[0]

    try:
        path = save_session(name, conversation_history, provider, model)
        print(f"  {Colors.GREEN}✓ Saved session '{name}' ({len(conversation_history)} messages){Colors.RESET}\n")
    except Exception as e:
        print(f"  {Colors.RED}✗ Error saving session: {e}{Colors.RESET}\n")

    return True, None, None


def handle_slash_command(input_str: str, conversation_history: list = None, provider: str = None, model: str = None) -> Tuple[bool, Optional[str], Optional[list]]:
    """
    Handle slash commands.

    Returns:
        Tuple of (should_continue, action, loaded_messages)
        - should_continue: False if we should quit, True otherwise
        - action: "recreate_agent" if we need to recreate the agent, None otherwise
        - loaded_messages: List of messages if loading a session, None otherwise
    """
    # Only process as a command if it starts with /
    if not input_str.startswith("/"):
        return True, None, None

    parts = input_str.split()
    command = parts[0].lower()
    args = parts[1:] if len(parts) > 1 else []

    if command == "/quit" or command == "/exit" or command == "/q":
        print(f"\n  {Colors.CYAN}Goodbye! 🦊{Colors.RESET}\n")
        return False, None, None

    elif command == "/help" or command == "/h" or command == "/?":
        print_help()
        return True, None, None

    elif command == "/status" or command == "/s":
        print_status()
        return True, None, None

    elif command == "/models" or command == "/m":
        action = handle_models_command(args)
        if action == "recreate_agent":
            return True, "recreate_agent", None
        return True, None, None

    elif command == "/providers" or command == "/p":
        handle_providers_command()
        return True, None, None

    elif command == "/switch":
        action = handle_switch_command(args)
        if action == "recreate_agent":
            return True, "recreate_agent", None
        return True, None, None

    elif command == "/sessions":
        handle_sessions_command(args)
        return True, None, None

    elif command == "/resume":
        return handle_resume_command()

    elif command == "/save":
        if conversation_history is None:
            print(f"  {Colors.RED}✗ Cannot save: no conversation history{Colors.RESET}\n")
            return True, None, None
        handle_save_command(args, conversation_history, provider or "unknown", model or "unknown")
        return True, None, None

    elif command == "/load":
        # Deprecated: use /resume instead
        print("  Note: /load is deprecated. Use /resume instead.\n")
        return handle_resume_command()

    elif command == "/clear" or command == "/c":
        return True, "clear_history", None

    else:
        print(f"  {Colors.YELLOW}Unknown command: {command}{Colors.RESET}")
        print("  Type /help for available commands\n")
        return True, None, None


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

    # Check if there's an existing auto-save session to resume
    current_auto_save = get_current_auto_save_session()
    if current_auto_save:
        auto_save_name = current_auto_save["name"]
        auto_save_messages = load_session_messages(auto_save_name)
        auto_save_count = len(auto_save_messages) if auto_save_messages else 0
        print(f"  Found auto-save session: {auto_save_name} ({auto_save_count} messages)")
        print(f"  Use /resume to load it, or /clear to start fresh\n")

    # Show help on first run
    print("  Type /help for available commands\n")

    # Create agent
    try:
        agent = create_agent()
    except Exception as e:
        print(f"  {Colors.RED}Error initializing agent: {e}{Colors.RESET}")
        print(f"  Run 'afox setup' to configure your API keys.\n")
        sys.exit(1)

    conversation_history = []
    current_session_name = None

    # Auto-save: create a new session on start
    current_session_name = generate_auto_save_name()
    print(f"  {Colors.CYAN}Auto-save session:{Colors.RESET} {current_session_name}")
    print()

    while True:
        try:
            user_input = read_input_escape()
        except EOFError:
            # Auto-save before exiting
            if conversation_history:
                provider = get_active_provider()
                model = get_active_model()
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                    print(f"\n  {Colors.GREEN}Session auto-saved:{Colors.RESET} {current_session_name}")
                except:
                    pass
            break
        except KeyboardInterrupt:
            print("\n  Use /quit to exit\n")
            continue

        # Handle ESC key press
        if user_input == "__ESC__":
            # Auto-save before exiting
            if conversation_history:
                provider = get_active_provider()
                model = get_active_model()
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                    print(f"\n  {Colors.GREEN}Session auto-saved:{Colors.RESET} {current_session_name}")
                except:
                    pass
            print(f"\n  {Colors.CYAN}Goodbye! 🦊{Colors.RESET}\n")
            break

        if not user_input:
            continue

        # Handle legacy exit commands
        if user_input.lower() in ["exit", "quit", "q", "esc"]:
            # Auto-save before exiting
            if conversation_history:
                provider = get_active_provider()
                model = get_active_model()
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                    print(f"\n  {Colors.GREEN}Session auto-saved:{Colors.RESET} {current_session_name}")
                except:
                    pass
            print(f"\n  {Colors.CYAN}Goodbye! 🦊{Colors.RESET}\n")
            break

        # Handle slash commands
        provider = get_active_provider()
        model = get_active_model()
        should_continue, action, loaded_messages = handle_slash_command(
            user_input, conversation_history, provider, model
        )

        if not should_continue:
            # Auto-save before exiting
            if conversation_history:
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                    print(f"  Session auto-saved: {current_session_name}")
                except:
                    pass
            break

        if action == "recreate_agent":
            # Recreate agent with new configuration
            try:
                agent = create_agent()
                print_status()
            except Exception as e:
                print(f"  {Colors.RED}Error reinitializing agent: {e}{Colors.RESET}\n")

        elif action == "clear_history":
            # Save current session before clearing
            if conversation_history:
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                    print(f"  {Colors.GREEN}Session saved:{Colors.RESET} {current_session_name}")
                except:
                    pass
            conversation_history = []
            # Start new auto-save session
            current_session_name = generate_auto_save_name()
            print(f"  {Colors.CYAN}New auto-save session:{Colors.RESET} {current_session_name}\n")

        elif loaded_messages is not None:
            # Save current session before loading
            if conversation_history:
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                    print(f"  {Colors.GREEN}Session saved:{Colors.RESET} {current_session_name}")
                except:
                    pass

            # Load session into conversation history
            conversation_history = loaded_messages
            # Update current session name to the loaded one
            current_session_name = loaded_messages[0][1] if loaded_messages else current_session_name
            print(f"  {Colors.CYAN}Now working in session:{Colors.RESET} {current_session_name}\n")

        else:
            # Regular message - process and auto-save
            conversation_history.append(("user", user_input))

            # Build context
            context = "\n".join([f"{role}: {content}" for role, content in conversation_history[-5:]])
            full_message = f"Conversation history:\n{context}\n\nCurrent request: {user_input}"

            print(f"{Colors.YELLOW}⏳ Thinking...{Colors.RESET}")

            try:
                response = run_agent(agent, full_message, show_tools=True)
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

                print(f"{Colors.GREEN}🦊 {Colors.RESET}{response}\n")

                # Auto-save after each message
                try:
                    update_current_auto_save(conversation_history, provider, model, current_session_name)
                except:
                    pass

            except Exception as e:
                print(f"{Colors.RED}Error: {e}{Colors.RESET}\n")


if __name__ == "__main__":
    run_cli()
