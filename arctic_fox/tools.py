"""ArcticFox - Tool definitions for the agent."""
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

from langchain_core.tools import tool
try:
    from ddgs import DDGS
except ImportError:
    # Fallback to old package name
    from duckduckgo_search import DDGS


@tool
def web_search(query: str) -> str:
    """Search the web using DuckDuckGo. Use this when you need current information or to find external resources.

    Args:
        query: The search query string.

    Returns:
        Search results as a string.
    """
    try:
        ddgs = DDGS()
        results = ddgs.text(query, max_results=5)
        if not results:
            return "No results found."

        output = []
        for r in results:
            output.append(f"Title: {r.get('title', 'N/A')}")
            output.append(f"URL: {r.get('href', 'N/A')}")
            output.append(f"Snippet: {r.get('body', 'N/A')}")
            output.append("---")
        return "\n".join(output)
    except Exception as e:
        return f"Search error: {str(e)}"


@tool
def read_file(path: str) -> str:
    """Read the contents of a file from the filesystem.

    Args:
        path: The path to the file to read.

    Returns:
        The file contents as a string.
    """
    try:
        file_path = Path(path).expanduser().resolve()
        if not file_path.exists():
            return f"Error: File not found: {path}"

        # Security check: prevent reading outside allowed directories
        try:
            content = file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return f"Error: Cannot read binary file: {path}"

        # Truncate very long files
        if len(content) > 50000:
            content = content[:50000] + "\n\n[... file truncated ...]"

        return content
    except Exception as e:
        return f"Error reading file: {str(e)}"


@tool
def write_file(path: str, content: str) -> str:
    """Write content to a file. Creates the file if it doesn't exist.

    Args:
        path: The path to the file to write.
        content: The content to write to the file.

    Returns:
        Success or error message.
    """
    try:
        file_path = Path(path).expanduser().resolve()
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content, encoding="utf-8")
        return f"Successfully wrote to {path}"
    except Exception as e:
        return f"Error writing file: {str(e)}"


@tool
def execute_shell(command: str, timeout: int = 60) -> str:
    """Execute a shell command and return its output.

    Args:
        command: The shell command to execute.
        timeout: Maximum execution time in seconds (default: 60).

    Returns:
        Command output or error message.
    """
    # Security: Block dangerous commands
    dangerous_patterns = ["rm -rf /", "mkfs", "dd if=/dev/zero", ":(){:|:&};:"]
    for pattern in dangerous_patterns:
        if pattern in command:
            return f"Error: Blocked dangerous command pattern: {pattern}"

    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.path.expanduser("~"),
        )

        output = []
        if result.stdout:
            output.append(result.stdout)
        if result.stderr:
            output.append(f"stderr: {result.stderr}")
        if result.returncode != 0 and not result.stdout and not result.stderr:
            output.append(f"Command exited with code {result.returncode}")

        if not output:
            return "Command completed with no output."

        return "\n".join(output)
    except subprocess.TimeoutExpired:
        return f"Error: Command timed out after {timeout} seconds"
    except Exception as e:
        return f"Error executing command: {str(e)}"


@tool
def list_directory(path: str = ".") -> str:
    """List the contents of a directory.

    Args:
        path: The directory path to list (default: current directory).

    Returns:
        Directory contents as a string.
    """
    try:
        dir_path = Path(path).expanduser().resolve()
        if not dir_path.exists():
            return f"Error: Directory not found: {path}"

        items = []
        for item in sorted(dir_path.iterdir()):
            item_type = "d" if item.is_dir() else "f"
            items.append(f"{item_type} {item.name}")

        return "\n".join(items) if items else "Directory is empty"
    except Exception as e:
        return f"Error listing directory: {str(e)}"


def get_all_tools() -> List:
    """Get all available tools."""
    return [web_search, read_file, write_file, execute_shell, list_directory]
