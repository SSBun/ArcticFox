"""Tests for ArcticFox tool functions."""
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

from arctic_fox.tools import (
    web_search,
    read_file,
    write_file,
    execute_shell,
    list_directory,
    get_all_tools,
)


class TestWebSearch:
    """Tests for web_search function."""

    @patch("arctic_fox.tools.DDGS")
    def test_web_search_returns_results(self, mock_ddgs_class):
        """Test web_search returns formatted results."""
        # Mock the DDGS instance and its text method
        mock_ddgs = Mock()
        mock_ddgs_class.return_value = mock_ddgs
        mock_ddgs.text.return_value = [
            {
                "title": "Test Result",
                "href": "https://example.com",
                "body": "Test snippet"
            }
        ]

        result = web_search.invoke({"query": "test query"})
        assert "Test Result" in result
        assert "https://example.com" in result
        assert "Test snippet" in result

    @patch("arctic_fox.tools.DDGS")
    def test_web_search_no_results(self, mock_ddgs_class):
        """Test web_search handles no results."""
        mock_ddgs = Mock()
        mock_ddgs_class.return_value = mock_ddgs
        mock_ddgs.text.return_value = []

        result = web_search.invoke({"query": "test query"})
        assert result == "No results found."

    @patch("arctic_fox.tools.DDGS")
    def test_web_search_exception(self, mock_ddgs_class):
        """Test web_search handles exceptions."""
        mock_ddgs_class.side_effect = Exception("Search error")

        result = web_search.invoke({"query": "test query"})
        assert "Search error" in result


class TestReadFile:
    """Tests for read_file function."""

    def test_read_file_success(self, tmp_path):
        """Test read_file reads file content successfully."""
        test_file = tmp_path / "test.txt"
        test_file.write_text("Hello, World!", encoding="utf-8")

        result = read_file.invoke({"path": str(test_file)})
        assert result == "Hello, World!"

    def test_read_file_not_found(self, tmp_path):
        """Test read_file handles file not found."""
        result = read_file.invoke({"path": str(tmp_path / "nonexistent.txt")})
        assert "Error: File not found" in result

    def test_read_file_expands_tilde(self, tmp_path, monkeypatch):
        """Test read_file expands tilde in path."""
        # Set up a mock home directory
        monkeypatch.setenv("HOME", str(tmp_path))

        test_file = tmp_path / "test.txt"
        test_file.write_text("Home file content", encoding="utf-8")

        result = read_file.invoke({"path": "~/test.txt"})
        assert result == "Home file content"

    def test_read_file_binary_file(self, tmp_path):
        """Test read_file handles binary files."""
        test_file = tmp_path / "binary.bin"
        # Use invalid UTF-8 sequence that can't be decoded
        test_file.write_bytes(b"\xff\xfe\xfd\xfc")

        result = read_file.invoke({"path": str(test_file)})
        assert "Error: Cannot read binary file" in result

    def test_read_file_truncates_long_content(self, tmp_path):
        """Test read_file truncates files longer than 50000 chars."""
        test_file = tmp_path / "long.txt"
        long_content = "x" * 60000
        test_file.write_text(long_content, encoding="utf-8")

        result = read_file.invoke({"path": str(test_file)})
        assert len(result) < 60000
        assert "[... file truncated ...]" in result

    def test_read_file_exception_handling(self, tmp_path):
        """Test read_file handles other exceptions."""
        # Create a directory instead of a file
        test_dir = tmp_path / "test_dir"
        test_dir.mkdir()

        result = read_file.invoke({"path": str(test_dir)})
        assert "Error reading file" in result


class TestWriteFile:
    """Tests for write_file function."""

    def test_write_file_creates_new_file(self, tmp_path):
        """Test write_file creates a new file."""
        test_file = tmp_path / "new.txt"
        result = write_file.invoke({"path": str(test_file), "content": "New content"})

        assert "Successfully wrote" in result
        assert test_file.read_text(encoding="utf-8") == "New content"

    def test_write_file_overwrites_existing(self, tmp_path):
        """Test write_file overwrites existing file."""
        test_file = tmp_path / "existing.txt"
        test_file.write_text("Old content", encoding="utf-8")

        result = write_file.invoke({"path": str(test_file), "content": "New content"})
        assert test_file.read_text(encoding="utf-8") == "New content"

    def test_write_file_creates_parent_directories(self, tmp_path):
        """Test write_file creates parent directories."""
        test_file = tmp_path / "subdir" / "nested" / "file.txt"
        result = write_file.invoke({"path": str(test_file), "content": "Nested content"})

        assert test_file.exists()
        assert test_file.read_text(encoding="utf-8") == "Nested content"

    def test_write_file_expands_tilde(self, tmp_path, monkeypatch):
        """Test write_file expands tilde in path."""
        monkeypatch.setenv("HOME", str(tmp_path))

        result = write_file.invoke({"path": "~/tilde_test.txt", "content": "Tilde content"})
        assert (tmp_path / "tilde_test.txt").read_text(encoding="utf-8") == "Tilde content"


class TestExecuteShell:
    """Tests for execute_shell function."""

    def test_execute_shell_success(self):
        """Test execute_shell runs command successfully."""
        result = execute_shell.invoke({"command": "echo 'hello'"})
        assert "hello" in result

    def test_execute_shell_with_timeout(self):
        """Test execute_shell uses custom timeout."""
        result = execute_shell.invoke({"command": "sleep 0.1 && echo 'done'", "timeout": 5})
        assert "done" in result

    def test_execute_shell_stderr_captured(self):
        """Test execute_shell captures stderr."""
        result = execute_shell.invoke({"command": "python3 -c 'import sys; sys.stderr.write(\"error\\n\")'"})
        assert "stderr: error" in result

    def test_execute_shell_non_zero_exit_code(self):
        """Test execute_shell handles non-zero exit codes."""
        result = execute_shell.invoke({"command": "exit 42"})
        assert "exited with code 42" in result

    def test_execute_shell_timeout(self):
        """Test execute_shell handles timeout."""
        result = execute_shell.invoke({"command": "sleep 10", "timeout": 1})
        assert "timed out" in result

    def test_execute_shell_no_output(self):
        """Test execute_shell handles commands with no output."""
        result = execute_shell.invoke({"command": "true"})
        assert result == "Command completed with no output."

    def test_execute_shell_blocks_dangerous_commands(self):
        """Test execute_shell blocks dangerous command patterns."""
        dangerous_commands = [
            "rm -rf /",
            "mkfs /dev/sda",
            "dd if=/dev/zero of=/dev/sda",
            ":(){:|:&};:",
        ]

        for cmd in dangerous_commands:
            result = execute_shell.invoke({"command": cmd})
            assert "Blocked dangerous command" in result


class TestListDirectory:
    """Tests for list_directory function."""

    def test_list_directory_success(self, tmp_path):
        """Test list_directory lists directory contents."""
        (tmp_path / "file1.txt").write_text("content1")
        (tmp_path / "file2.py").write_text("content2")
        (tmp_path / "subdir").mkdir()

        result = list_directory.invoke({"path": str(tmp_path)})
        assert "f file1.txt" in result
        assert "f file2.py" in result
        assert "d subdir" in result

    def test_list_directory_default_current_dir(self):
        """Test list_directory defaults to current directory."""
        result = list_directory.invoke({"path": "."})
        assert "f" in result or "d" in result  # At least some items

    def test_list_directory_not_found(self, tmp_path):
        """Test list_directory handles non-existent directory."""
        result = list_directory.invoke({"path": str(tmp_path / "nonexistent")})
        assert "Error: Directory not found" in result

    def test_list_directory_empty(self, tmp_path):
        """Test list_directory handles empty directory."""
        empty_dir = tmp_path / "empty"
        empty_dir.mkdir()

        result = list_directory.invoke({"path": str(empty_dir)})
        assert result == "Directory is empty"

    def test_list_directory_expands_tilde(self, tmp_path, monkeypatch):
        """Test list_directory expands tilde in path."""
        monkeypatch.setenv("HOME", str(tmp_path))
        (tmp_path / "test_file.txt").write_text("content")

        result = list_directory.invoke({"path": "~"})
        assert "test_file.txt" in result

    def test_list_directory_sorted(self, tmp_path):
        """Test list_directory returns sorted results."""
        (tmp_path / "z_file.txt").write_text("z")
        (tmp_path / "a_file.txt").write_text("a")
        (tmp_path / "m_file.txt").write_text("m")

        result = list_directory.invoke({"path": str(tmp_path)})
        lines = result.strip().split("\n")
        # Check that a comes before z
        a_index = next(i for i, line in enumerate(lines) if "a_file.txt" in line)
        z_index = next(i for i, line in enumerate(lines) if "z_file.txt" in line)
        assert a_index < z_index


class TestGetAllTools:
    """Tests for get_all_tools function."""

    def test_get_all_tools_returns_all_tools(self):
        """Test get_all_tools returns all expected tools."""
        tools = get_all_tools()
        assert len(tools) == 5

        tool_names = [tool.name for tool in tools]
        assert "web_search" in tool_names
        assert "read_file" in tool_names
        assert "write_file" in tool_names
        assert "execute_shell" in tool_names
        assert "list_directory" in tool_names

    def test_tools_have_descriptions(self):
        """Test that all tools have descriptions."""
        tools = get_all_tools()
        for tool in tools:
            assert tool.description
            assert len(tool.description) > 0

    def test_tools_have_schema(self):
        """Test that all tools have argument schemas."""
        tools = get_all_tools()
        for tool in tools:
            assert hasattr(tool, "args_schema")
