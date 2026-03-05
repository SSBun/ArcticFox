"""ArcticFox - Main CLI entry point."""
import sys
import os
import warnings

# Suppress Pydantic v1 deprecation warning on Python 3.14+
warnings.filterwarnings("ignore", message="Core Pydantic V1 functionality.*")

# Add parent directory to path for local development
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import argparse
from pathlib import Path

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

    # Info command
    info_parser = subparsers.add_parser("info", help="Show configuration info")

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
    elif args.command == "info":
        cmd_info(args)
    else:
        # Default to chat
        run_cli()


if __name__ == "__main__":
    main()
