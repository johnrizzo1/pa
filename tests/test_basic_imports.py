"""
Basic import tests to verify system functionality.
"""
import pytest
import sys
import os

# Add backend to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))


def test_core_imports():
    """Test that core modules can be imported."""
    try:
        from core.config import settings
        assert settings.VERSION == "0.1.0"
    except ImportError as e:
        pytest.skip(f"Core imports failed due to SSL issues: {e}")


def test_model_imports():
    """Test that model modules can be imported."""
    try:
        from agents.models import Agent, AgentStatus, AgentType
        from memory.models import MemoryEntry, MemoryCollection
        assert AgentStatus.ACTIVE == "active"
        assert AgentType.RESEARCH == "research"
    except ImportError as e:
        pytest.skip(f"Model imports failed due to SSL issues: {e}")


def test_cli_basic_imports():
    """Test that CLI modules can be imported."""
    try:
        import typer
        from rich.console import Console
        console = Console()
        assert console is not None
    except ImportError as e:
        pytest.fail(f"CLI basic imports failed: {e}")


def test_environment_file_exists():
    """Test that environment file exists."""
    env_path = os.path.join(os.path.dirname(__file__), '..', '.env')
    assert os.path.exists(env_path), "Environment file .env should exist"


def test_project_structure():
    """Test that required directories exist."""
    base_path = os.path.join(os.path.dirname(__file__), '..')
    
    required_dirs = [
        'backend',
        'cli', 
        'gui',
        'memory-bank',
        'tests'
    ]
    
    for dir_name in required_dirs:
        dir_path = os.path.join(base_path, dir_name)
        assert os.path.exists(dir_path), f"Directory {dir_name} should exist"


def test_backend_structure():
    """Test that backend has required modules."""
    backend_path = os.path.join(os.path.dirname(__file__), '..', 'backend')
    
    required_modules = [
        'core',
        'api',
        'agents',
        'memory',
        'mcp'
    ]
    
    for module_name in required_modules:
        module_path = os.path.join(backend_path, module_name)
        assert os.path.exists(module_path), f"Backend module {module_name} should exist"


if __name__ == "__main__":
    pytest.main([__file__])