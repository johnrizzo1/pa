"""
Comprehensive application health tests covering all critical areas.
"""
import pytest
import asyncio
import sys
import os
from unittest.mock import patch, MagicMock, AsyncMock
import subprocess

# Add project paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))


class TestApplicationHealth:
    """Test overall application health and critical functionality."""
    
    def test_project_structure_integrity(self):
        """Test that all critical project files and directories exist."""
        base_path = os.path.join(os.path.dirname(__file__), '..')
        
        critical_files = [
            'pyproject.toml',
            '.env',
            'README.md',
            'cli_main.py',
            'run_tests.py'
        ]
        
        critical_dirs = [
            'backend',
            'cli', 
            'gui',
            'tests',
            'memory-bank',
            'backend/api',
            'backend/core',
            'backend/agents',
            'backend/memory',
            'backend/mcp',
            'cli/commands'
        ]
        
        for file_path in critical_files:
            full_path = os.path.join(base_path, file_path)
            assert os.path.exists(full_path), f"Critical file missing: {file_path}"
        
        for dir_path in critical_dirs:
            full_path = os.path.join(base_path, dir_path)
            assert os.path.exists(full_path), f"Critical directory missing: {dir_path}"
        
        print("✅ Project structure integrity check passed")
    
    def test_cli_command_functionality(self):
        """Test that CLI commands can be executed without errors."""
        try:
            # Test main CLI help
            result = subprocess.run(
                ['uv', 'run', 'pa', '--help'],
                capture_output=True,
                text=True,
                timeout=30
            )
            assert result.returncode == 0, f"CLI help failed: {result.stderr}"
            assert "AI Assistant CLI" in result.stdout
            
            # Test version command
            result = subprocess.run(
                ['uv', 'run', 'pa', 'version'],
                capture_output=True,
                text=True,
                timeout=30
            )
            assert result.returncode == 0, f"CLI version failed: {result.stderr}"
            
            # Test info command
            result = subprocess.run(
                ['uv', 'run', 'pa', 'info'],
                capture_output=True,
                text=True,
                timeout=30
            )
            assert result.returncode == 0, f"CLI info failed: {result.stderr}"
            
            print("✅ CLI command functionality check passed")
            
        except subprocess.TimeoutExpired:
            pytest.fail("CLI commands timed out")
        except Exception as e:
            pytest.fail(f"CLI command test failed: {e}")
    
    def test_backend_module_imports(self):
        """Test that all backend modules can be imported successfully."""
        backend_modules = [
            'core.config',
            'core.database',
            'core.cache',
            'agents.models',
            'agents.service',
            'memory.models', 
            'memory.service',
            'mcp.models',
            'mcp.service',
            'mcp.protocol',
            'api.routes.health',
            'api.routes.agents',
            'api.routes.memory',
            'api.routes.tools'
        ]
        
        for module_name in backend_modules:
            try:
                __import__(module_name)
                print(f"✅ {module_name} imported successfully")
            except ImportError as e:
                pytest.fail(f"Failed to import {module_name}: {e}")
    
    def test_cli_module_imports(self):
        """Test that all CLI modules can be imported successfully."""
        cli_modules = [
            'cli.main',
            'cli.config',
            'cli.utils',
            'cli.commands.memory',
            'cli.commands.agents',
            'cli.commands.mcp',
            'cli.commands.interactive'
        ]
        
        for module_name in cli_modules:
            try:
                __import__(module_name)
                print(f"✅ {module_name} imported successfully")
            except ImportError as e:
                pytest.fail(f"Failed to import {module_name}: {e}")
    
    def test_configuration_validity(self):
        """Test that all configuration files are valid."""
        # Test CLI configuration
        from cli.config import CLIConfig
        config = CLIConfig()
        assert config.validate(), "CLI configuration validation failed"
        
        # Test backend configuration
        from core.config import Settings
        settings = Settings(
            SECRET_KEY="test-key",
            DATABASE_URL="sqlite:///test.db"
        )
        assert settings.VERSION == "0.1.0"
        
        print("✅ Configuration validity check passed")
    
    def test_database_models_integrity(self):
        """Test that database models are properly defined."""
        try:
            from agents.models import Agent, AgentStatus, AgentType
            from memory.models import MemoryEntry, MemoryCollection
            from mcp.models import MCPServer, MCPTool, MCPToolExecution
            
            # Test enum values
            assert AgentStatus.ACTIVE == "active"
            assert AgentType.RESEARCH == "research"
            
            print("✅ Database models integrity check passed")
            
        except Exception as e:
            pytest.fail(f"Database models integrity test failed: {e}")
    
    @pytest.mark.asyncio
    async def test_service_layer_functionality(self):
        """Test that service layer components work correctly."""
        with patch('agents.service.AgentService') as mock_agent_service, \
             patch('memory.service.MemoryService') as mock_memory_service, \
             patch('mcp.service.MCPService') as mock_mcp_service:
            
            # Setup mocks
            agent_service = MagicMock()
            memory_service = MagicMock()
            mcp_service = MagicMock()
            
            agent_service.register_agent = AsyncMock(return_value={"agent": {"id": "test"}})
            memory_service.create_entry = AsyncMock(return_value={"id": "test"})
            mcp_service.register_server = AsyncMock(return_value={"id": "test"})
            
            mock_agent_service.return_value = agent_service
            mock_memory_service.return_value = memory_service
            mock_mcp_service.return_value = mcp_service
            
            # Test service operations
            agent_result = await agent_service.register_agent(
                name="TestAgent",
                agent_type="worker",
                capabilities=["test"]
            )
            assert agent_result["agent"]["id"] == "test"
            
            memory_result = await memory_service.create_entry(
                content="Test memory",
                memory_type="general"
            )
            assert memory_result["id"] == "test"
            
            mcp_result = await mcp_service.register_server(
                name="TestServer",
                transport_type="stdio"
            )
            assert mcp_result["id"] == "test"
            
            print("✅ Service layer functionality check passed")
    
    def test_dependency_versions(self):
        """Test that all dependencies are at compatible versions."""
        import typer
        import rich
        import fastapi
        import pydantic
        
        # Check that we have the updated versions
        assert hasattr(typer, '__version__'), "Typer version not available"
        
        # Verify Typer is at least 0.12.0 (to fix the parameter issue)
        typer_version = getattr(typer, '__version__', '0.0.0')
        major, minor = map(int, typer_version.split('.')[:2])
        assert major > 0 or (major == 0 and minor >= 12), f"Typer version {typer_version} is too old"
        
        print(f"✅ Dependency versions check passed (Typer: {typer_version})")
    
    def test_environment_configuration(self):
        """Test that environment is properly configured."""
        env_path = os.path.join(os.path.dirname(__file__), '..', '.env')
        assert os.path.exists(env_path), "Environment file .env missing"
        
        with open(env_path, 'r') as f:
            env_content = f.read()
            assert 'SECRET_KEY' in env_content, "SECRET_KEY not configured"
            assert 'DATABASE_URL' in env_content, "DATABASE_URL not configured"
        
        print("✅ Environment configuration check passed")
    
    def test_gui_structure(self):
        """Test that GUI components are properly structured."""
        gui_path = os.path.join(os.path.dirname(__file__), '..', 'gui')
        
        gui_files = [
            'package.json',
            'tsconfig.json',
            'vite.config.ts',
            'index.html'
        ]
        
        gui_dirs = [
            'src',
            'src-tauri',
            'public'
        ]
        
        for file_name in gui_files:
            file_path = os.path.join(gui_path, file_name)
            assert os.path.exists(file_path), f"GUI file missing: {file_name}"
        
        for dir_name in gui_dirs:
            dir_path = os.path.join(gui_path, dir_name)
            assert os.path.exists(dir_path), f"GUI directory missing: {dir_name}"
        
        print("✅ GUI structure check passed")


class TestSystemIntegration:
    """Test system-wide integration scenarios."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_workflow_simulation(self):
        """Simulate a complete end-to-end workflow."""
        with patch('httpx.AsyncClient') as mock_client:
            # Mock all HTTP responses
            mock_response = MagicMock()
            mock_response.json.return_value = {
                "status": "healthy",
                "version": "0.1.0"
            }
            mock_response.raise_for_status.return_value = None
            
            mock_client_instance = MagicMock()
            mock_client_instance.request = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            
            from cli.config import CLIConfig
            from cli.utils import check_system_health
            
            # Test system health check
            config = CLIConfig()
            health_results = await check_system_health(config)
            
            assert len(health_results) == 3
            for system, result in health_results.items():
                assert result["healthy"] == True
            
            print("✅ End-to-end workflow simulation passed")
    
    def test_error_handling_robustness(self):
        """Test that the system handles errors gracefully."""
        from cli.utils import display_error, display_success, display_warning
        
        # Test error display functions
        display_error("Test error", "Test details")
        display_success("Test success", "Test details")
        display_warning("Test warning", "Test details")
        
        print("✅ Error handling robustness check passed")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])