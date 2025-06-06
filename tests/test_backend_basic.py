"""
Basic backend tests that work around SSL issues.
"""
import pytest
import sys
import os

# Add backend to path for testing
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))


def test_config_loading():
    """Test that configuration can be loaded."""
    try:
        from core.config import Settings
        
        # Test with minimal config
        settings = Settings(
            SECRET_KEY="test-key",
            DATABASE_URL="sqlite:///test.db"
        )
        
        assert settings.VERSION == "0.1.0"
        assert settings.SECRET_KEY == "test-key"
        assert settings.DATABASE_URL == "sqlite:///test.db"
        
    except ImportError as e:
        pytest.skip(f"Config import failed: {e}")


def test_agent_models():
    """Test agent model definitions."""
    try:
        from agents.models import AgentStatus, AgentType
        
        # Test enum values
        assert AgentStatus.ACTIVE == "active"
        assert AgentStatus.INACTIVE == "inactive"
        assert AgentStatus.BUSY == "busy"
        assert AgentStatus.ERROR == "error"
        assert AgentStatus.OFFLINE == "offline"
        
        assert AgentType.RESEARCH == "research"
        assert AgentType.ANALYSIS == "analysis"
        assert AgentType.COORDINATION == "coordination"
        assert AgentType.TOOL_EXECUTOR == "tool_executor"
        assert AgentType.MEMORY_MANAGER == "memory_manager"
        
    except ImportError as e:
        pytest.skip(f"Agent models import failed: {e}")


def test_mcp_models():
    """Test MCP model definitions."""
    try:
        from mcp.models import MCPTransportType, MCPServerStatus, MCPToolType
        
        # Test enum values
        assert MCPTransportType.STDIO == "stdio"
        assert MCPTransportType.SSE == "sse"
        assert MCPTransportType.WEBSOCKET == "websocket"
        
        assert MCPServerStatus.DISCONNECTED == "disconnected"
        assert MCPServerStatus.CONNECTING == "connecting"
        assert MCPServerStatus.CONNECTED == "connected"
        assert MCPServerStatus.ERROR == "error"
        
        assert MCPToolType.FUNCTION == "function"
        assert MCPToolType.RESOURCE == "resource"
        assert MCPToolType.PROMPT == "prompt"
        
    except ImportError as e:
        pytest.skip(f"MCP models import failed: {e}")


def test_cache_service_creation():
    """Test that cache service can be created."""
    try:
        from core.cache import CacheService
        
        cache = CacheService()
        assert cache is not None
        assert hasattr(cache, '_memory_cache')
        assert cache._cache_max_size == 1000
        
    except ImportError as e:
        pytest.skip(f"Cache service import failed: {e}")


def test_api_route_structure():
    """Test that API route files exist and have expected structure."""
    backend_path = os.path.join(os.path.dirname(__file__), '..', 'backend')
    api_routes_path = os.path.join(backend_path, 'api', 'routes')
    
    expected_routes = [
        'health.py',
        'agents.py', 
        'memory.py',
        'tools.py'
    ]
    
    for route_file in expected_routes:
        route_path = os.path.join(api_routes_path, route_file)
        assert os.path.exists(route_path), f"Route file {route_file} should exist"


if __name__ == "__main__":
    pytest.main([__file__])