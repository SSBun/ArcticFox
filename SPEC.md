# ArcticFox Agent - Specification

## 1. Project Overview
- **Project Name**: ArcticFox
- **Type**: CLI AI Agent Tool (Python)
- **Core Functionality**: A LangGraph-based AI agent with TUI interface supporting web search, file operations, and shell execution
- **Target Users**: Developers and power users who need an interactive AI assistant

## 2. Architecture

### Components
1. **Configuration Manager** - Handle API keys for OpenAI-compatible and Anthropic-compatible providers
2. **LangGraph Agent** - ReAct-based agent with tool calling
3. **TUI Interface** - Text-based chat interface using Textual
4. **Tool System** - Web search, file I/O, shell execution

### Supported LLM Providers
- OpenAI compatible (OpenAI, OpenRouter, local models via OpenAI API)
- Anthropic compatible (Anthropic API)

## 3. Functionality Specification

### Configuration
- `afox config` command to set API keys
- Store config in `~/.afox/config.yaml`
- Support setting base URLs for custom endpoints
- Validate credentials on setup

### Tools
1. **Web Search** - Search the web using DuckDuckGo
2. **File Read** - Read files from filesystem
3. **File Write** - Write content to files
4. **Shell Execute** - Run shell commands (sandboxed with timeout)

### TUI Interface
- Chat-style interface with message history
- Syntax highlighting for code
- Tool execution feedback
- Command palette for special actions

## 4. File Structure
```
arctic_fox/
├── pyproject.toml
├── arctic_fox/
│   ├── __init__.py
│   ├── main.py          # CLI entry point
│   ├── config.py        # Configuration management
│   ├── agent.py         # LangGraph agent setup
│   ├── tools.py         # Tool definitions
│   └── tui.py           # Textual TUI
```

## 5. Acceptance Criteria
- [x] User can configure API keys via `afox config`
- [x] Agent can search the web
- [x] Agent can read/write files
- [x] Agent can execute shell commands
- [x] TUI displays chat interface properly
- [x] Works with both OpenAI and Anthropic compatible APIs
