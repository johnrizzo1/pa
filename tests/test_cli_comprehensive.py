"""
Comprehensive CLI tests for debugging and validation.
"""
import pytest
import sys
import os
import subprocess
from unittest.mock import patch, MagicMock

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def test_cli_entry_point_exists():
    """Test that the CLI entry point is properly defined."""
    try:
        from cli.main import cli_main
        assert callable(cli_main), "cli_main should be callable"
        print("✅ CLI entry point exists and is callable")
    except ImportError as e:
        pytest.fail(f"Failed to import CLI entry point: {e}")


def test_typer_app_creation():
    """Test that Typer app can be created without errors."""
    try:
        import typer
        from cli.main import app
        
        assert isinstance(app, typer.Typer), "app should be a Typer instance"
        print("✅ Typer app created successfully")
    except Exception as e:
        pytest.fail(f"Failed to create Typer app: {e}")


def test_cli_config_validation():
    """Test CLI configuration validation."""
    try:
        from cli.config import CLIConfig
        
        # Test default config
        config = CLIConfig()
        assert config.validate(), "Default config should be valid"
        
        # Test URL generation
        assert config.memory_url == "http://127.0.0.1:8080"
        assert config.agents_url == "http://127.0.0.1:8081"
        assert config.mcp_url == "http://127.0.0.1:8082"
        
        print("✅ CLI configuration validation passed")
    except Exception as e:
        pytest.fail(f"CLI configuration validation failed: {e}")


def test_command_modules_import():
    """Test that all command modules can be imported."""
    modules_to_test = [
        'cli.commands.memory',
        'cli.commands.agents', 
        'cli.commands.mcp',
        'cli.commands.interactive'
    ]
    
    for module_name in modules_to_test:
        try:
            __import__(module_name)
            print(f"✅ {module_name} imported successfully")
        except ImportError as e:
            pytest.fail(f"Failed to import {module_name}: {e}")


def test_cli_utils_functions():
    """Test CLI utility functions."""
    try:
        from cli.utils import setup_logging, format_output, display_error
        
        # Test logging setup
        setup_logging(verbose=False, quiet=False)
        print("✅ Logging setup successful")
        
        # Test format output
        test_data = {"test": "data"}
        format_output(test_data, "json")
        print("✅ Format output successful")
        
    except Exception as e:
        pytest.fail(f"CLI utils test failed: {e}")


@patch('cli.utils.httpx.AsyncClient')
def test_mock_system_health_check(mock_client):
    """Test system health check with mocked HTTP client."""
    try:
        import asyncio
        from cli.config import CLIConfig
        from cli.utils import check_system_health
        
        # Mock successful response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "status": "healthy",
            "version": "0.1.0",
            "service": "test"
        }
        mock_response.raise_for_status.return_value = None
        
        mock_client_instance = MagicMock()
        mock_client_instance.request.return_value = mock_response
        mock_client.return_value.__aenter__.return_value = mock_client_instance
        
        config = CLIConfig()
        
        async def run_test():
            result = await check_system_health(config)
            assert isinstance(result, dict)
            assert len(result) == 3  # memory, agents, mcp
            return result
        
        result = asyncio.run(run_test())
        print("✅ Mock system health check successful")
        
    except Exception as e:
        pytest.fail(f"Mock system health check failed: {e}")


def test_cli_command_structure():
    """Test that CLI commands have proper structure."""
    try:
        from cli.commands import memory, agents, mcp, interactive
        
        # Check that each module has an 'app' attribute
        for module in [memory, agents, mcp, interactive]:
            assert hasattr(module, 'app'), f"{module.__name__} should have 'app' attribute"
            print(f"✅ {module.__name__} has proper structure")
            
    except Exception as e:
        pytest.fail(f"CLI command structure test failed: {e}")


def test_typer_parameter_definitions():
    """Test that Typer parameters are properly defined."""
    try:
        from cli.commands.memory import app as memory_app
        from cli.commands.agents import app as agents_app
        from cli.commands.mcp import app as mcp_app
        
        # Test that apps are Typer instances
        import typer
        assert isinstance(memory_app, typer.Typer), "Memory app should be Typer instance"
        assert isinstance(agents_app, typer.Typer), "Agents app should be Typer instance"
        assert isinstance(mcp_app, typer.Typer), "MCP app should be Typer instance"
        
        # Test that apps have registered commands (check internal structure)
        assert hasattr(memory_app, 'registered_commands'), "Memory app should have registered commands"
        assert hasattr(agents_app, 'registered_commands'), "Agents app should have registered commands"
        assert hasattr(mcp_app, 'registered_commands'), "MCP app should have registered commands"
        
        print("✅ Typer parameter definitions are valid")
        
    except Exception as e:
        pytest.fail(f"Typer parameter definitions test failed: {e}")


def test_cli_main_function_structure():
    """Test the main CLI function structure."""
    try:
        from cli.main import cli_main, setup_command_groups
        
        # Test that functions exist
        assert callable(cli_main), "cli_main should be callable"
        assert callable(setup_command_groups), "setup_command_groups should be callable"
        
        print("✅ CLI main function structure is valid")
        
    except Exception as e:
        pytest.fail(f"CLI main function structure test failed: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])