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
    load_config, set_provider, save_config, CONFIG_FILE,
    get_config_value, set_config_value, unset_config_value, test_connection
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
    from arctic_fox.config import set_provider, load_config

    config = load_config()

    console.print("\n[bold cyan]🦊 ArcticFox Setup Wizard[/bold cyan]\n")
    console.print("Let's get you configured!\n")

    # Step 1: Select provider
    provider = Prompt.ask(
        "Select provider",
        choices=["openai", "anthropic"],
        default=config.get("provider", "openai"),
    )

    # Step 2: Enter API key
    console.print(f"\n[dim]Enter your {provider.title()} API key[/dim]")
    api_key = Prompt.ask("API Key", password=True, default=config.get("api_key", ""))

    if not api_key:
        console.print("[red]Error: API key is required.[/red]")
        return

    # Step 3: Custom base URL (optional)
    base_url = Prompt.ask(
        "Custom Base URL (optional, press Enter for default)",
        default=config.get("base_url", ""),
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

    model = Prompt.ask("Model", default=config.get("model", default_model))

    # Save configuration
    set_provider(provider, api_key, base_url, model)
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
    """Configure API keys and provider settings."""
    # Handle config subcommands
    if args.config_subcommand == "get":
        if args.key:
            value = get_config_value(args.key)
            if value is not None:
                console.print(f"[cyan]{args.key}:[/cyan] {value}")
            else:
                console.print(f"[yellow]Key '{args.key}' not found[/yellow]")
        else:
            # Show all config
            config = load_config()
            table = Table(title="Current Configuration", show_header=False)
            table.add_column("Setting", style="cyan")
            table.add_column("Value", style="green")
            for key, value in config.items():
                if key == "api_key" and value:
                    value = value[:10] + "..." if len(value) > 10 else "***"
                table.add_row(key, str(value) if value else "(not set)")
            console.print(table)
        return

    elif args.config_subcommand == "set":
        if not args.key:
            console.print("[red]Error: --key required for 'set' command[/red]")
            return
        set_config_value(args.key, args.value)
        console.print(f"[green]✓ Set {args.key} = {args.value}[/green]")
        return

    elif args.config_subcommand == "unset":
        if not args.key:
            console.print("[red]Error: --key required for 'unset' command[/red]")
            return
        unset_config_value(args.key)
        console.print(f"[green]✓ Unset {args.key}[/green]")
        return

    # Original interactive config (default behavior)
    console.print("\n[bold cyan]ArcticFox Configuration[/bold cyan]\n")

    # Show current config
    config = load_config()
    table = Table(title="Current Configuration", show_header=False)
    table.add_column("Setting", style="cyan")
    table.add_column("Value")

    table.add_row("Provider", config.get("provider", "openai"))
    table.add_row("API Key", config.get("api_key", "")[:10] + "..." if config.get("api_key") else "(not set)")
    table.add_row("Base URL", config.get("base_url", ""))
    table.add_row("Model", config.get("model", ""))
    console.print(table)
    console.print()

    if not args.interactive and not args.set_key:
        console.print("[yellow]Use --interactive or --set-key to configure[/yellow]")
        console.print("[dim]Or use: afox config get/set/unset[/dim]")
        return

    # Interactive configuration
    if args.interactive or args.set_key:
        # Select provider
        if args.interactive:
            provider = Prompt.ask(
                "Select provider",
                choices=["openai", "anthropic"],
                default=config.get("provider", "openai"),
            )
        else:
            provider = args.provider or config.get("provider", "openai")

        # Get API key
        if args.set_key:
            api_key = args.set_key
        elif args.interactive:
            api_key = Prompt.ask("API Key", password=True, default=config.get("api_key", ""))
        else:
            api_key = config.get("api_key", "")

        # Get base URL (optional)
        if args.interactive:
            base_url = Prompt.ask(
                "Base URL (optional, press Enter for default)",
                default=config.get("base_url", ""),
            )
            if not base_url:
                base_url = None
        else:
            base_url = args.base_url or config.get("base_url", "")

        # Get model
        if args.interactive:
            if provider == "anthropic":
                default_model = "claude-3-haiku-20240307"
            else:
                default_model = "gpt-4o-mini"
            model = Prompt.ask("Model", default=config.get("model", default_model))
        else:
            model = args.model or config.get("model", "")

        # Save configuration
        set_provider(provider, api_key, base_url or None, model)
        console.print(f"\n[green]Configuration saved to {CONFIG_FILE}[/green]\n")


def cmd_chat(args):
    """Start the CLI chat interface."""
    # Check if API key is configured
    config = load_config()
    if not config.get("api_key"):
        console.print("[red]Error: API key not configured.[/red]")
        console.print("[yellow]Run 'afox setup' to configure your API key.[/yellow]")
        console.print("[dim]Or run 'afox chat' to start the setup wizard.[/dim]")
        sys.exit(1)

    run_cli()


def cmd_info(args):
    """Show configuration and status info."""
    config = load_config()

    table = Table(title="ArcticFox Configuration")
    table.add_column("Setting", style="cyan")
    table.add_column("Value", style="green")

    has_key = bool(config.get("api_key"))
    table.add_row("Provider", config.get("provider", "openai"))
    table.add_row("API Key", ("✓ Configured" if has_key else "✗ Not set"))
    table.add_row("Base URL", config.get("base_url", "(default)"))
    table.add_row("Model", config.get("model", "(default)"))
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
    get_parser.add_argument("key", nargs="?", help="Configuration key to get")

    # config set
    set_parser = config_subparsers.add_parser("set", help="Set configuration value")
    set_parser.add_argument("--key", "-k", required=True, help="Configuration key")
    set_parser.add_argument("--value", "-v", required=True, help="Configuration value")

    # config unset
    unset_parser = config_subparsers.add_parser("unset", help="Unset configuration value")
    unset_parser.add_argument("--key", "-k", required=True, help="Configuration key to unset")

    # Original config options (for backwards compatibility)
    config_parser.add_argument("--interactive", "-i", action="store_true", help="Interactive configuration")
    config_parser.add_argument("--set-key", "-k", help="Set API key directly")
    config_parser.add_argument("--provider", "-p", choices=["openai", "anthropic"], help="Provider to use")
    config_parser.add_argument("--base-url", "-b", help="Base URL for API")
    config_parser.add_argument("--model", "-m", help="Model name")

    # Chat command
    chat_parser = subparsers.add_parser("chat", help="Start CLI chat interface")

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
        console.print("  chat                Start CLI chat interface")
        console.print("  config              Manage configuration")
        console.print("  info                Show configuration info")
        console.print()
        console.print("[dim]Run 'afox <command> --help' for more information on a command.[/dim]")
        console.print()
        return

    # Check if API key is configured when running chat
    if args.command in [None, "chat"]:
        config = load_config()
        if not config.get("api_key") and args.command != "setup":
            console.print("[yellow]API key not configured. Running setup wizard...[/yellow]")
            console.print()
            cmd_setup(argparse.Namespace())
            return

    if args.command == "setup":
        cmd_setup(args)
    elif args.command == "config":
        cmd_config(args)
    elif args.command == "chat":
        cmd_chat(args)
    elif args.command == "info":
        cmd_info(args)
    else:
        # Default to chat if no command
        cmd_chat(args)


if __name__ == "__main__":
    main()
