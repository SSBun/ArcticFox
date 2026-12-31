"""ArcticFox - Main CLI entry point."""
import sys
import os
import warnings

# Suppress Pydantic v1 deprecation warning on Python 3.14+
warnings.filterwarnings("ignore", message="Core Pydantic V1 functionality.*")

# Suppress requests dependency warnings
warnings.filterwarnings("ignore", message=".*urllib3.*")
warnings.filterwarnings("ignore", message=".*chardet.*")

# Add parent directory to path for local development
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
from pathlib import Path
from datetime import datetime

from rich.console import Console
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from arctic_fox.config import (
    load_config,
    add_provider,
    save_config,
    CONFIG_FILE,
    get_active_provider_config,
    set_active_model,
    list_providers,
    test_connection,
)
from arctic_fox.sessions import (
    list_sessions,
    save_session,
    load_session,
    delete_session,
)
from arctic_fox.skills import (
    get_available_skills,
    create_skill_template,
    SKILLS_DIR,
)
from arctic_fox.config import (
    enable_skill,
    disable_skill,
    get_mcp_servers,
    add_mcp_server,
    remove_mcp_server,
    enable_mcp_server,
    disable_mcp_server,
)
from arctic_fox.cli import run_cli
from arctic_fox import __version__

console = Console()


def print_header():
    """Print the ArcticFox header."""
    header = Text()
    header.append("🦊  ", style="bold yellow")
    header.append("ArcticFox", style="bold cyan")
    header.append(f" v{__version__}", style="dim")
    header.append("  🦊", style="bold yellow")

    console.print()
    console.print(Panel(header, border_style="cyan", padding=(0, 2)))
    console.print()


def cmd_setup(args):
    """Run the interactive setup wizard."""
    config = load_config()
    providers = list_providers()
    active_provider = config.get("active_provider")

    console.print("\n[bold cyan]🦊 ArcticFox Setup Wizard[/bold cyan]\n")
    console.print("Let's get you configured!\n")

    # Step 1: Select provider
    provider = Prompt.ask(
        "Select provider",
        choices=["openai", "anthropic"],
        default=active_provider or "openai",
    )

    # Get existing provider config if available
    existing_config = providers.get(provider, {})

    # Step 2: Enter API key
    console.print(f"\n[dim]Enter your {provider.title()} API key[/dim]")
    api_key = Prompt.ask(
        "API Key",
        password=True,
        default=existing_config.get("api_key", "") if existing_config else "",
    )

    if not api_key:
        console.print("[red]Error: API key is required.[/red]")
        return

    # Step 3: Custom base URL (optional)
    base_url = Prompt.ask(
        "Custom Base URL (optional, press Enter for default)",
        default=existing_config.get("base_url", "") if existing_config else "",
    )
    if not base_url:
        base_url = None

    # Step 4: Select model
    if provider == "anthropic":
        default_model = "claude-3-haiku-20240307"
        console.print("\n[dim]Available models:[/dim]")
        console.print("  • claude-3-haiku-20240307 (fastest, cheapest)")
        console.print("  • claude-3-sonnet-20240229 (balanced)")
        console.print("  • claude-3-opus-20240229 (most capable)")
    else:
        default_model = "gpt-4o-mini"
        console.print("\n[dim]Available models:[/dim]")
        console.print("  • gpt-4o-mini (fast, cheap)")
        console.print("  • gpt-4o (capable)")
        console.print("  • gpt-4-turbo (balanced)")

    model = Prompt.ask(
        "Model",
        default=existing_config.get("models", [default_model])[0] if existing_config else default_model,
    )

    # Save configuration
    add_provider(provider, api_key, base_url, model)
    console.print(f"\n[green]✓ Configuration saved to {CONFIG_FILE}[/green]\n")

    # Step 5: Test connection
    if Confirm.ask("Would you like to test the connection?", default=True):
        console.print("\n[cyan]Testing connection...[/cyan]")
        success, message = test_connection()
        if success:
            console.print(f"[green]✓ {message}[/green]\n")
        else:
            console.print(f"[red]✗ {message}[/red]\n")
            console.print("[yellow]You can reconfigure anytime with: afox setup[/yellow]")


def cmd_config(args):
    """Configure and display provider settings."""
    config = load_config()

    if args.config_subcommand == "get":
        if args.key:
            # Get specific value
            if args.key == "provider":
                value = config.get("active_provider")
            elif args.key == "model":
                value = config.get("active_model")
            elif args.key == "api_key":
                active_provider = config.get("active_provider")
                if active_provider and active_provider in config.get("providers", {}):
                    value = config["providers"][active_provider].get("api_key", "")
                    if value:
                        value = value[:10] + "..." if len(value) > 10 else "***"
                else:
                    value = None
            elif args.key == "base_url":
                active_provider = config.get("active_provider")
                if active_provider and active_provider in config.get("providers", {}):
                    value = config["providers"][active_provider].get("base_url", "")
                else:
                    value = None
            else:
                value = None

            if value is not None:
                console.print(f"[cyan]{args.key}:[/cyan] {value}")
            else:
                console.print(f"[yellow]Key '{args.key}' not found[/yellow]")
        else:
            # Show all config
            table = Table(title="Current Configuration", show_header=False)
            table.add_column("Setting", style="cyan")
            table.add_column("Value", style="green")

            table.add_row("Active Provider", config.get("active_provider", "None"))
            table.add_row("Active Model", config.get("active_model", "None"))

            providers = config.get("providers", {})
            if providers:
                table.add_row("", "")
                table.add_row("Configured Providers", "")
                for prov_name, prov_config in providers.items():
                    is_active = prov_name == config.get("active_provider")
                    active_mark = "✓ " if is_active else "  "
                    api_key = prov_config.get("api_key", "")
                    if api_key:
                        api_key = api_key[:10] + "..." if len(api_key) > 10 else "***"
                    table.add_row(f"{active_mark}{prov_name.title()}", f"API Key: {api_key}")
                    table.add_row("", f"Base URL: {prov_config.get('base_url', 'N/A')}")
                    table.add_row("", f"Models: {', '.join(prov_config.get('models', []))}")
                    table.add_row("", "")

            console.print(table)
        return

    elif args.config_subcommand == "model":
        # Switch model
        if not args.key:
            console.print("[red]Error: --key required with model name[/red]")
            return

        try:
            set_active_model(args.key)
            console.print(f"[green]✓ Switched to model: {args.key}[/green]\n")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]\n")
        return

    # Show current configuration
    table = Table(title="Current Configuration", show_header=False)
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Active Provider", config.get("active_provider", "None"))
    table.add_row("Active Model", config.get("active_model", "None"))
    console.print(table)
    console.print()

    providers = config.get("providers", {})
    if providers:
        console.print("[dim]Configured providers: [/dim]" + ", ".join(providers.keys()))
    else:
        console.print("[yellow]No providers configured. Run 'afox setup' to add one.[/yellow]")
    console.print()


def cmd_info(args):
    """Show configuration and status info."""
    config = load_config()

    table = Table(title="ArcticFox Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="green")

    active_provider = config.get("active_provider")
    has_key = False
    if active_provider:
        providers = config.get("providers", {})
        if active_provider in providers:
            has_key = bool(providers[active_provider].get("api_key"))

    table.add_row("Active Provider", active_provider or "✗ Not set")
    table.add_row("API Key", ("✓ Configured" if has_key else "✗ Not set"))
    table.add_row("Active Model", config.get("active_model", "(default)"))
    table.add_row("Config File", str(CONFIG_FILE))

    console.print(table)


def cmd_sessions(args):
    """Manage chat sessions."""
    from arctic_fox.sessions import SESSIONS_DIR

    if args.sessions_subcommand == "list":
        sessions = list_sessions()

        if not sessions:
            console.print("[yellow]No saved sessions found.[/yellow]")
            console.print(f"[dim]Sessions are saved to: {SESSIONS_DIR}[/dim]")
            return

        table = Table(title="Saved Sessions")
        table.add_column("Name", style="cyan")
        table.add_column("Created", style="dim")
        table.add_column("Messages", style="green")
        table.add_column("Provider", style="yellow")
        table.add_column("Model", style="yellow")

        for session in sessions:
            # Format created time
            created = session.get("created", "")
            if created:
                try:
                    dt = datetime.fromisoformat(created)
                    created = dt.strftime("%Y-%m-%d %H:%M")
                except:
                    pass

            table.add_row(
                session["name"],
                created,
                str(session["message_count"]),
                session["provider"],
                session["model"],
            )

        console.print(table)
        console.print(f"[dim]Sessions directory: {SESSIONS_DIR}[/dim]")

    elif args.sessions_subcommand == "save":
        if not args.name:
            console.print("[red]Error: --name or -n required for save[/red]")
            return

        # This is a placeholder - actual saving happens from the chat interface
        console.print(f"[yellow]Session '{args.name}' will be saved from chat interface[/yellow]")
        console.print("[dim]Use /save in chat to save the current conversation[/dim]")

    elif args.sessions_subcommand == "load":
        if not args.name:
            console.print("[red]Error: --name or -n required for load[/red]")
            return

        session = load_session(args.name)
        if not session:
            console.print(f"[red]Error: Session '{args.name}' not found[/red]")
            return

        console.print(f"[green]✓ Loaded session: {args.name}[/green]")
        console.print(f"[dim]Created: {session.get('created', 'Unknown')}[/dim]")
        console.print(f"[dim]Messages: {len(session.get('messages', []))}[/dim]")
        console.print(f"[dim]Provider: {session.get('provider', 'Unknown')}[/dim]")
        console.print(f"[dim]Model: {session.get('model', 'Unknown')}[/dim]")

    elif args.sessions_subcommand == "delete":
        if not args.name:
            console.print("[red]Error: --name or -n required for delete[/red]")
            return

        if Confirm.ask(f"Are you sure you want to delete session '{args.name}'?", default=False):
            if delete_session(args.name):
                console.print(f"[green]✓ Deleted session: {args.name}[/green]")
            else:
                console.print(f"[red]Error: Session '{args.name}' not found[/red]")


def cmd_skills(args):
    """Manage skills."""
    if args.skills_subcommand == "list":
        skills = get_available_skills()

        if not skills:
            console.print("[yellow]No skills found.[/yellow]")
            console.print(f"[dim]Create a skill in: {SKILLS_DIR}[/dim]")
            console.print("[dim]Use 'afox skills create <name>' to create a new skill[/dim]")
            return

        table = Table(title="Available Skills")
        table.add_column("Name", style="cyan")
        table.add_column("Status", style="green")
        table.add_column("Description", style="yellow")

        for skill in skills:
            status = "[green]✓ Enabled[/green]" if skill.get("enabled") else "[dim]✗ Disabled[/dim]"
            description = skill.get("description", "") or "[dim]No description[/dim]"
            if skill.get("error"):
                description = f"[red]{skill.get('error')}[/red]"

            table.add_row(skill["name"], status, description)

        console.print(table)
        console.print(f"[dim]Skills directory: {SKILLS_DIR}[/dim]")
        console.print("[dim]Use 'afox skills enable/disable <name>' to manage skills[/dim]")

    elif args.skills_subcommand == "enable":
        if not args.name:
            console.print("[red]Error: --name or -n required[/red]")
            return

        try:
            enable_skill(args.name)
            console.print(f"[green]✓ Enabled skill: {args.name}[/green]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    elif args.skills_subcommand == "disable":
        if not args.name:
            console.print("[red]Error: --name or -n required[/red]")
            return

        try:
            disable_skill(args.name)
            console.print(f"[green]✓ Disabled skill: {args.name}[/green]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    elif args.skills_subcommand == "create":
        if not args.name:
            console.print("[red]Error: --name or -n required[/red]")
            return

        try:
            skill_path = create_skill_template(args.name)
            console.print(f"[green]✓ Created skill: {args.name}[/green]")
            console.print(f"[dim]Edit: {skill_path}[/dim]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


def cmd_mcp(args):
    """Manage MCP servers."""
    if args.mcp_subcommand == "list":
        servers = get_mcp_servers()

        if not servers:
            console.print("[yellow]No MCP servers configured.[/yellow]")
            console.print(f"[dim]Config file: {CONFIG_FILE}[/dim]")
            console.print("[dim]Use 'afox mcp add --name <name> --cmd <cmd>' to add a server[/dim]")
            return

        table = Table(title="Configured MCP Servers")
        table.add_column("Name", style="cyan")
        table.add_column("Status", style="green")
        table.add_column("Command", style="yellow")

        for name, config in servers.items():
            status = "[green]✓ Enabled[/green]" if config.get("enabled", True) else "[dim]✗ Disabled[/dim]"
            cmd = f"{config.get('command', '')} {' '.join(config.get('args', []))}"
            table.add_row(name, status, cmd)

        console.print(table)
        console.print(f"[dim]Config file: {CONFIG_FILE}[/dim]")

    elif args.mcp_subcommand == "add":
        if not args.name or not args.cmd:
            console.print("[red]Error: --name and --cmd are required[/red]")
            return

        try:
            add_mcp_server(
                name=args.name,
                command=args.cmd,
                args=args.args.split() if args.args else [],
                env={},
            )
            console.print(f"[green]✓ Added MCP server: {args.name}[/green]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    elif args.mcp_subcommand == "remove":
        if not args.name:
            console.print("[red]Error: --name is required[/red]")
            return

        try:
            remove_mcp_server(args.name)
            console.print(f"[green]✓ Removed MCP server: {args.name}[/green]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    elif args.mcp_subcommand == "enable":
        if not args.name:
            console.print("[red]Error: --name is required[/red]")
            return

        try:
            enable_mcp_server(args.name)
            console.print(f"[green]✓ Enabled MCP server: {args.name}[/green]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")

    elif args.mcp_subcommand == "disable":
        if not args.name:
            console.print("[red]Error: --name is required[/red]")
            return

        try:
            disable_mcp_server(args.name)
            console.print(f"[green]✓ Disabled MCP server: {args.name}[/green]")
        except Exception as e:
            console.print(f"[red]Error: {e}[/red]")


def show_version():
    """Show version information."""
    print_header()
    console.print(f"[cyan]Version:[/cyan] {__version__}")
    console.print()


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        prog="afox",
        description="ArcticFox - A LangGraph-based AI Agent with TUI interface",
        add_help=False,  # We'll handle help manually
    )

    # Global options
    parser.add_argument("--dev", action="store_true", help="Development mode")
    parser.add_argument("--log-level", choices=["debug", "info", "warning", "error"], default="info", help="Set log level")
    parser.add_argument("--no-color", action="store_true", help="Disable colored output")
    parser.add_argument("--profile", help="Use specific config profile")
    parser.add_argument("-V", "--version", action="store_true", help="Show version information")
    parser.add_argument("-h", "--help", action="store_true", help="Show this help message")

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Setup command
    setup_parser = subparsers.add_parser("setup", help="Run interactive setup wizard")

    # Config command with subcommands
    config_parser = subparsers.add_parser("config", help="Manage configuration")
    config_subparsers = config_parser.add_subparsers(dest="config_subcommand", help="Config subcommands")

    # config get
    get_parser = config_subparsers.add_parser("get", help="Get configuration value")
    get_parser.add_argument("key", nargs="?", help="Configuration key to get (provider, model, api_key, base_url)")

    # config model (switch model)
    model_parser = config_subparsers.add_parser("model", help="Switch active model")
    model_parser.add_argument("--key", "-k", required=True, help="Model name to switch to")

    # Sessions command with subcommands
    sessions_parser = subparsers.add_parser("sessions", help="Manage chat sessions")
    sessions_subparsers = sessions_parser.add_subparsers(dest="sessions_subcommand", help="Sessions subcommands")

    # sessions list
    list_parser = sessions_subparsers.add_parser("list", help="List all saved sessions")

    # sessions save
    save_parser = sessions_subparsers.add_parser("save", help="Save a session")
    save_parser.add_argument("--name", "-n", help="Session name")

    # sessions load
    load_parser = sessions_subparsers.add_parser("load", help="Load a session")
    load_parser.add_argument("--name", "-n", help="Session name to load")

    # sessions delete
    delete_parser = sessions_subparsers.add_parser("delete", help="Delete a session")
    delete_parser.add_argument("--name", "-n", help="Session name to delete")

    # Info command
    info_parser = subparsers.add_parser("info", help="Show configuration info")

    # Skills command with subcommands
    skills_parser = subparsers.add_parser("skills", help="Manage skills")
    skills_subparsers = skills_parser.add_subparsers(dest="skills_subcommand", help="Skills subcommands")

    # skills list
    skills_list_parser = skills_subparsers.add_parser("list", help="List all available skills")

    # skills enable
    skills_enable_parser = skills_subparsers.add_parser("enable", help="Enable a skill")
    skills_enable_parser.add_argument("--name", "-n", required=True, help="Skill name to enable")

    # skills disable
    skills_disable_parser = skills_subparsers.add_parser("disable", help="Disable a skill")
    skills_disable_parser.add_argument("--name", "-n", required=True, help="Skill name to disable")

    # skills create
    skills_create_parser = skills_subparsers.add_parser("create", help="Create a new skill")
    skills_create_parser.add_argument("--name", "-n", required=True, help="Name for the new skill")

    # MCP command with subcommands
    mcp_parser = subparsers.add_parser("mcp", help="Manage MCP servers")
    mcp_subparsers = mcp_parser.add_subparsers(dest="mcp_subcommand", help="MCP subcommands")

    # mcp list
    mcp_list_parser = mcp_subparsers.add_parser("list", help="List all configured MCP servers")

    # mcp add
    mcp_add_parser = mcp_subparsers.add_parser("add", help="Add an MCP server")
    mcp_add_parser.add_argument("--name", "-n", required=True, help="Server name")
    mcp_add_parser.add_argument("--cmd", "-c", required=True, help="Command to run (e.g., python, node, npx)")
    mcp_add_parser.add_argument("--args", "-a", help="Arguments for the command (space-separated)")

    # mcp remove
    mcp_remove_parser = mcp_subparsers.add_parser("remove", help="Remove an MCP server")
    mcp_remove_parser.add_argument("--name", "-n", required=True, help="Server name to remove")

    # mcp enable
    mcp_enable_parser = mcp_subparsers.add_parser("enable", help="Enable an MCP server")
    mcp_enable_parser.add_argument("--name", "-n", required=True, help="Server name to enable")

    # mcp disable
    mcp_disable_parser = mcp_subparsers.add_parser("disable", help="Disable an MCP server")
    mcp_disable_parser.add_argument("--name", "-n", required=True, help="Server name to disable")

    args = parser.parse_args()

    # Handle --version
    if args.version:
        show_version()
        return

    # Handle --help
    if args.help:
        print_header()
        console.print("[bold cyan]Usage:[/bold cyan] afox [OPTIONS] [COMMAND]\n")
        console.print("[bold cyan]Options:[/bold cyan]")
        console.print("  -V, --version       Show version information")
        console.print("  -h, --help          Show this help message")
        console.print("  --dev               Development mode")
        console.print("  --log-level LEVEL   Set log level (debug|info|warning|error)")
        console.print("  --no-color          Disable colored output")
        console.print("  --profile PROFILE   Use specific config profile")
        console.print()
        console.print("[bold cyan]Commands:[/bold cyan]")
        console.print("  setup               Run interactive setup wizard")
        console.print("  config              Manage configuration")
        console.print("  config get [key]    Show configuration (provider, model, api_key, base_url)")
        console.print("  config model --key   Switch active model")
        console.print("  sessions            Manage chat sessions")
        console.print("  sessions list       List all saved sessions")
        console.print("  sessions save --name Save a session (from chat: /save)")
        console.print("  sessions load --name Load a session (from chat: /load)")
        console.print("  sessions delete --name Delete a session")
        console.print("  skills              Manage skills")
        console.print("  skills list         List all available skills")
        console.print("  skills enable --name Enable a skill")
        console.print("  skills disable --name Disable a skill")
        console.print("  skills create --name Create a new skill")
        console.print("  mcp                 Manage MCP servers")
        console.print("  mcp list            List all configured MCP servers")
        console.print("  mcp add --name --cmd   Add an MCP server")
        console.print("  mcp remove --name   Remove an MCP server")
        console.print("  mcp enable --name   Enable an MCP server")
        console.print("  mcp disable --name  Disable an MCP server")
        console.print("  info                Show configuration info")
        console.print()
        console.print("[bold cyan]Chat:[/bold cyan]")
        console.print("  afox                Start chat interface (default)")
        console.print()
        console.print("[dim]Run 'afox <command> --help' for more information on a command.[/dim]")
        console.print()
        return

    # Execute commands
    if args.command == "setup":
        cmd_setup(args)
    elif args.command == "config":
        cmd_config(args)
    elif args.command == "sessions":
        cmd_sessions(args)
    elif args.command == "info":
        cmd_info(args)
    elif args.command == "skills":
        cmd_skills(args)
    elif args.command == "mcp":
        cmd_mcp(args)
    else:
        # Default to chat
        run_cli()


if __name__ == "__main__":
    main()
