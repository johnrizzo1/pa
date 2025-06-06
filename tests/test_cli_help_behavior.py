"""
Test CLI Help Behavior
Tests that CLI commands properly display help when invoked without required arguments.
"""

import subprocess
import pytest
from typing import List, Tuple


class TestCLIHelpBehavior:
    """Test suite for CLI help behavior."""
    
    def run_cli_command(self, cmd: str) -> Tuple[int, str, str]:
        """Run a CLI command and return exit code, stdout, stderr."""
        try:
            result = subprocess.run(
                cmd.split(),
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            pytest.fail(f"Command timed out: {cmd}")
        except Exception as e:
            pytest.fail(f"Command failed: {cmd}, Error: {e}")
    
    def assert_shows_help(self, stdout: str, stderr: str) -> None:
        """Assert that output contains help information."""
        output_text = stdout + stderr
        help_indicators = ["Usage:", "Commands", "Options", "--help"]
        
        assert any(indicator in output_text for indicator in help_indicators), \
            f"Output does not contain help information. Output: {output_text[:200]}..."
        
        assert "Missing command" not in output_text, \
            f"Output contains 'Missing command' error. Output: {output_text[:200]}..."
    
    def assert_shows_error(self, stdout: str, stderr: str, error_type: str = "missing") -> None:
        """Assert that output contains appropriate error information."""
        output_text = stdout + stderr
        error_indicators = ["error", "missing", "required"]
        
        assert any(indicator.lower() in output_text.lower() for indicator in error_indicators), \
            f"Output does not contain error information. Output: {output_text[:200]}..."
    
    @pytest.mark.parametrize("command", [
        "uv run pa memory",
        "uv run pa agents", 
        "uv run pa mcp",
        "uv run pa interactive"
    ])
    def test_subcommands_show_help_without_args(self, command: str):
        """Test that subcommands show help when invoked without arguments."""
        exit_code, stdout, stderr = self.run_cli_command(command)
        
        # Should show help with exit code 0 (success) - no error indication
        assert exit_code == 0, f"Expected exit code 0, got {exit_code}"
        self.assert_shows_help(stdout, stderr)
    
    @pytest.mark.parametrize("command", [
        "uv run pa memory --help",
        "uv run pa agents --help",
        "uv run pa mcp --help", 
        "uv run pa interactive --help"
    ])
    def test_subcommands_help_flag_works(self, command: str):
        """Test that --help flag works correctly for subcommands."""
        exit_code, stdout, stderr = self.run_cli_command(command)
        
        # Should show help with exit code 0
        assert exit_code == 0, f"Expected exit code 0, got {exit_code}"
        self.assert_shows_help(stdout, stderr)
    
    @pytest.mark.parametrize("command", [
        "uv run pa memory create",  # Missing required content argument
        "uv run pa agents register",  # Missing required name argument
        "uv run pa mcp execute-tool"  # Missing required tool_id and arguments
    ])
    def test_commands_with_missing_required_args_show_error(self, command: str):
        """Test that commands with missing required arguments show appropriate errors."""
        exit_code, stdout, stderr = self.run_cli_command(command)
        
        # Should show error (non-zero exit code expected)
        assert exit_code != 0, f"Expected non-zero exit code, got {exit_code}"
        self.assert_shows_error(stdout, stderr)
    
    def test_main_command_behavior(self):
        """Test main command behavior."""
        exit_code, stdout, stderr = self.run_cli_command("uv run pa")
        
        # Main command should show help
        self.assert_shows_help(stdout, stderr)
    
    def test_main_command_help_flag(self):
        """Test main command --help flag."""
        exit_code, stdout, stderr = self.run_cli_command("uv run pa --help")
        
        # Should show help with exit code 0
        assert exit_code == 0, f"Expected exit code 0, got {exit_code}"
        self.assert_shows_help(stdout, stderr)
    
    def test_invalid_command_shows_error(self):
        """Test that invalid commands show appropriate errors."""
        exit_code, stdout, stderr = self.run_cli_command("uv run pa nonexistent")
        
        # Should show error
        assert exit_code != 0, f"Expected non-zero exit code, got {exit_code}"
        output_text = stdout + stderr
        assert any(word in output_text.lower() for word in ["error", "command", "not found"]), \
            f"Output does not contain error information. Output: {output_text[:200]}..."


class TestCLIHelpContent:
    """Test suite for CLI help content quality."""
    
    def run_cli_command(self, cmd: str) -> Tuple[int, str, str]:
        """Run a CLI command and return exit code, stdout, stderr."""
        try:
            result = subprocess.run(
                cmd.split(),
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            pytest.fail(f"Command timed out: {cmd}")
        except Exception as e:
            pytest.fail(f"Command failed: {cmd}, Error: {e}")
    
    @pytest.mark.parametrize("command,expected_commands", [
        ("uv run pa memory", ["create", "get", "update", "delete", "search", "similar", "stats"]),
        ("uv run pa agents", ["list", "register", "get", "unregister", "heartbeat", "assign-task"]),
        ("uv run pa mcp", ["servers", "register-server", "connect", "tools", "execute-tool", "resources"]),
        ("uv run pa interactive", ["start"])
    ])
    def test_help_contains_expected_commands(self, command: str, expected_commands: List[str]):
        """Test that help output contains expected commands."""
        exit_code, stdout, stderr = self.run_cli_command(command)
        output_text = stdout + stderr
        
        for expected_cmd in expected_commands:
            assert expected_cmd in output_text, \
                f"Expected command '{expected_cmd}' not found in help output for '{command}'"
    
    def test_help_contains_emojis_and_descriptions(self):
        """Test that help output contains emojis and descriptions for better UX."""
        commands = [
            "uv run pa memory",
            "uv run pa agents", 
            "uv run pa mcp",
            "uv run pa interactive"
        ]
        
        for command in commands:
            exit_code, stdout, stderr = self.run_cli_command(command)
            output_text = stdout + stderr
            
            # Should contain emojis (basic check for Unicode characters)
            assert any(ord(char) > 127 for char in output_text), \
                f"Help output for '{command}' does not contain emojis"
            
            # Should contain descriptions
            assert "operations" in output_text.lower() or "mode" in output_text.lower(), \
                f"Help output for '{command}' does not contain descriptive text"


if __name__ == "__main__":
    # Run tests directly
    pytest.main([__file__, "-v"])