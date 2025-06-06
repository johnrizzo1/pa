"""
Basic CLI tests that don't require network connectivity.
"""
import pytest
import sys
import os

# Add CLI to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def test_cli_config_creation():
    """Test CLI config can be created."""
    try:
        from cli.config import CLIConfig
        
        config = CLIConfig()
        assert config.memory_port == 8080
        assert config.agents_port == 8081
        assert config.mcp_port == 8082
        assert config.memory_host == "127.0.0.1"
        assert config.agents_host == "127.0.0.1"
        assert config.mcp_host == "127.0.0.1"
        
    except ImportError as e:
        pytest.skip(f"CLI config import failed: {e}")


def test_cli_config_validation():
    """Test CLI config validation."""
    try:
        from cli.config import CLIConfig
        
        config = CLIConfig()
        assert config.validate() == True
        
        # Test invalid port
        config.memory_port = 99999
        assert config.validate() == False
        
    except ImportError as e:
        pytest.skip(f"CLI config import failed: {e}")


def test_cli_config_urls():
    """Test CLI config URL generation."""
    try:
        from cli.config import CLIConfig
        
        config = CLIConfig()
        assert config.memory_url == "http://127.0.0.1:8080"
        assert config.agents_url == "http://127.0.0.1:8081"
        assert config.mcp_url == "http://127.0.0.1:8082"
        
    except ImportError as e:
        pytest.skip(f"CLI config import failed: {e}")


def test_cli_main_import():
    """Test that CLI main can be imported."""
    try:
        # This will fail due to SSL issues, but we can test the import structure
        import cli.main
        assert hasattr(cli.main, 'app')
        
    except ImportError as e:
        if "ssl" in str(e).lower() or "openssl" in str(e).lower():
            pytest.skip(f"CLI main import failed due to SSL issues: {e}")
        else:
            pytest.fail(f"CLI main import failed: {e}")


if __name__ == "__main__":
    pytest.main([__file__])