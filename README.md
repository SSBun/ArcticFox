# ArcticFox

A LangGraph-based AI agent with a TUI (Text User Interface) built in Python. Provides an interactive AI assistant with web search, file operations, and shell execution capabilities.

## Features

- **Interactive TUI** - Chat-style interface with syntax highlighting
- **Web Search** - Search the web using DuckDuckGo
- **File Operations** - Read and write files directly from the chat
- **Shell Execution** - Run shell commands with timeout protection
- **Multi-Provider Support** - Works with OpenAI-compatible and Anthropic-compatible APIs

## Installation

```bash
pip install arctic-fox
```

Or install in development mode:

```bash
pip install -e .
```

## Configuration

Before using ArcticFox, you need to configure your API keys:

```bash
afox config
```

This will prompt you to set:
- API key and base URL for OpenAI-compatible providers
- API key and base URL for Anthropic-compatible providers
- Default provider selection

Configuration is stored in `~/.afox/config.yaml`.

## Usage

Start the interactive chat:

```bash
afox chat
```

### Available Commands

- `/config` - Open configuration menu
- `/resume` - Resume a previous session
- `/clear` - Clear current conversation
- `/quit` - Exit the application

### Tool Usage

The agent can use these tools automatically:
- **Web Search**: Ask questions like "What's the latest news on..."
- **File Read**: "Read the file at /path/to/file.py"
- **File Write**: "Write to /path/to/file.txt the content: ..."
- **Shell Execute**: "Run `ls -la` in the terminal"

## Architecture

```
arctic_fox/
├── main.py         # CLI entry point (afox command)
├── config.py       # Configuration management
├── agent.py        # LangGraph agent setup
├── tools.py        # Tool definitions
├── tui.py          # Textual TUI interface
└── cli.py          # CLI argument parsing
```

### Tech Stack

- **Language**: Python 3.11+
- **Agent Framework**: LangGraph (ReAct pattern)
- **LLM Providers**: OpenAI-compatible and Anthropic-compatible APIs
- **TUI Framework**: Textual

## License

MIT License
