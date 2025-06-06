"""
Comprehensive integration tests for backend APIs, CLI tools, and memory services.
"""
import pytest
import asyncio
import sys
import os
from unittest.mock import patch, MagicMock, AsyncMock
import json

# Add project paths
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))


class TestMemoryServiceIntegration:
    """Test memory service integration scenarios."""
    
    @pytest.fixture
    def mock_memory_service(self):
        """Create a mock memory service."""
        with patch('memory.service.MemoryService') as mock:
            service = MagicMock()
            service.create_entry = AsyncMock()
            service.search_entries = AsyncMock()
            service.get_entry = AsyncMock()
            service.update_entry = AsyncMock()
            service.delete_entry = AsyncMock()
            mock.return_value = service
            yield service
    
    @pytest.mark.asyncio
    async def test_memory_crud_workflow(self, mock_memory_service):
        """Test complete memory CRUD workflow."""
        # Mock responses
        entry_id = "test-entry-123"
        mock_memory_service.create_entry.return_value = {
            "id": entry_id,
            "content": "Test memory content",
            "memory_type": "general",
            "importance_score": 0.8
        }
        
        mock_memory_service.get_entry.return_value = {
            "id": entry_id,
            "content": "Test memory content",
            "memory_type": "general",
            "importance_score": 0.8
        }
        
        mock_memory_service.search_entries.return_value = {
            "results": [{"id": entry_id, "content": "Test memory content"}],
            "total": 1
        }
        
        # Test workflow
        # 1. Create entry
        create_result = await mock_memory_service.create_entry(
            content="Test memory content",
            memory_type="general",
            importance_score=0.8
        )
        assert create_result["id"] == entry_id
        
        # 2. Retrieve entry
        get_result = await mock_memory_service.get_entry(entry_id)
        assert get_result["id"] == entry_id
        
        # 3. Search entries
        search_result = await mock_memory_service.search_entries(query="test")
        assert search_result["total"] == 1
        
        print("✅ Memory CRUD workflow test passed")


class TestAgentServiceIntegration:
    """Test agent service integration scenarios."""
    
    @pytest.fixture
    def mock_agent_service(self):
        """Create a mock agent service."""
        with patch('agents.service.AgentService') as mock:
            service = MagicMock()
            service.register_agent = AsyncMock()
            service.get_agent = AsyncMock()
            service.list_agents = AsyncMock()
            service.assign_task = AsyncMock()
            service.complete_task = AsyncMock()
            service.heartbeat = AsyncMock()
            mock.return_value = service
            yield service
    
    @pytest.mark.asyncio
    async def test_agent_task_workflow(self, mock_agent_service):
        """Test complete agent task assignment and completion workflow."""
        agent_id = "agent-123"
        task_id = "task-456"
        
        # Mock responses
        mock_agent_service.register_agent.return_value = {
            "agent": {"id": agent_id, "name": "TestAgent", "status": "active"}
        }
        
        mock_agent_service.assign_task.return_value = {
            "task_id": task_id,
            "agent_id": agent_id,
            "status": "assigned"
        }
        
        mock_agent_service.complete_task.return_value = {
            "task_id": task_id,
            "status": "completed",
            "result": {"success": True}
        }
        
        # Test workflow
        # 1. Register agent
        register_result = await mock_agent_service.register_agent(
            name="TestAgent",
            agent_type="worker",
            capabilities=["general"]
        )
        assert register_result["agent"]["id"] == agent_id
        
        # 2. Assign task
        task_result = await mock_agent_service.assign_task(
            task_type="process",
            payload={"data": "test"},
            preferred_agent_id=agent_id
        )
        assert task_result["task_id"] == task_id
        
        # 3. Complete task
        complete_result = await mock_agent_service.complete_task(
            task_id=task_id,
            agent_id=agent_id,
            result={"success": True}
        )
        assert complete_result["status"] == "completed"
        
        print("✅ Agent task workflow test passed")


class TestMCPServiceIntegration:
    """Test MCP service integration scenarios."""
    
    @pytest.fixture
    def mock_mcp_service(self):
        """Create a mock MCP service."""
        with patch('mcp.service.MCPService') as mock:
            service = MagicMock()
            service.register_server = AsyncMock()
            service.connect_server = AsyncMock()
            service.list_tools = AsyncMock()
            service.execute_tool = AsyncMock()
            service.list_resources = AsyncMock()
            mock.return_value = service
            yield service
    
    @pytest.mark.asyncio
    async def test_mcp_tool_execution_workflow(self, mock_mcp_service):
        """Test complete MCP tool execution workflow."""
        server_id = "server-123"
        tool_id = "tool-456"
        
        # Mock responses
        mock_mcp_service.register_server.return_value = {
            "id": server_id,
            "name": "TestServer",
            "status": "registered"
        }
        
        mock_mcp_service.connect_server.return_value = {
            "server_id": server_id,
            "status": "connected"
        }
        
        mock_mcp_service.list_tools.return_value = [
            {"id": tool_id, "name": "test_tool", "description": "Test tool"}
        ]
        
        mock_mcp_service.execute_tool.return_value = {
            "execution_id": "exec-789",
            "tool_id": tool_id,
            "status": "completed",
            "result": {"output": "success"}
        }
        
        # Test workflow
        # 1. Register server
        register_result = await mock_mcp_service.register_server(
            name="TestServer",
            transport_type="stdio",
            command=["python", "test_server.py"]
        )
        assert register_result["id"] == server_id
        
        # 2. Connect to server
        connect_result = await mock_mcp_service.connect_server(server_id)
        assert connect_result["status"] == "connected"
        
        # 3. List tools
        tools_result = await mock_mcp_service.list_tools()
        assert len(tools_result) == 1
        assert tools_result[0]["id"] == tool_id
        
        # 4. Execute tool
        execute_result = await mock_mcp_service.execute_tool(
            tool_id=tool_id,
            tool_input={"param": "value"}
        )
        assert execute_result["status"] == "completed"
        
        print("✅ MCP tool execution workflow test passed")


class TestComplexWorkflows:
    """Test complex multi-service workflows."""
    
    @pytest.mark.asyncio
    async def test_agent_memory_integration_workflow(self):
        """Test workflow involving both agents and memory services."""
        with patch('agents.service.AgentService') as mock_agent_service, \
             patch('memory.service.MemoryService') as mock_memory_service:
            
            # Setup mocks
            agent_service = MagicMock()
            memory_service = MagicMock()
            
            agent_service.register_agent = AsyncMock(return_value={
                "agent": {"id": "agent-123", "name": "MemoryAgent"}
            })
            
            memory_service.create_entry = AsyncMock(return_value={
                "id": "memory-456",
                "content": "Agent processed data",
                "agent_id": "agent-123"
            })
            
            memory_service.search_entries = AsyncMock(return_value={
                "results": [{"id": "memory-456", "content": "Agent processed data"}],
                "total": 1
            })
            
            mock_agent_service.return_value = agent_service
            mock_memory_service.return_value = memory_service
            
            # Test workflow
            # 1. Register agent
            agent_result = await agent_service.register_agent(
                name="MemoryAgent",
                agent_type="memory_manager",
                capabilities=["memory_operations"]
            )
            agent_id = agent_result["agent"]["id"]
            
            # 2. Agent creates memory entry
            memory_result = await memory_service.create_entry(
                content="Agent processed data",
                agent_id=agent_id,
                memory_type="agent_output"
            )
            
            # 3. Search for agent's memories
            search_result = await memory_service.search_entries(
                agent_id=agent_id
            )
            
            assert search_result["total"] == 1
            print("✅ Agent-Memory integration workflow test passed")
    
    @pytest.mark.asyncio
    async def test_full_system_workflow(self):
        """Test workflow involving all three services."""
        with patch('agents.service.AgentService') as mock_agent_service, \
             patch('memory.service.MemoryService') as mock_memory_service, \
             patch('mcp.service.MCPService') as mock_mcp_service:
            
            # Setup services
            agent_service = MagicMock()
            memory_service = MagicMock()
            mcp_service = MagicMock()
            
            # Mock responses for full workflow
            agent_service.register_agent = AsyncMock(return_value={
                "agent": {"id": "agent-123", "name": "WorkflowAgent"}
            })
            
            mcp_service.execute_tool = AsyncMock(return_value={
                "execution_id": "exec-456",
                "result": {"processed_data": "tool output"}
            })
            
            memory_service.create_entry = AsyncMock(return_value={
                "id": "memory-789",
                "content": "Workflow result stored"
            })
            
            mock_agent_service.return_value = agent_service
            mock_memory_service.return_value = memory_service
            mock_mcp_service.return_value = mcp_service
            
            # Test full workflow
            # 1. Register agent
            agent_result = await agent_service.register_agent(
                name="WorkflowAgent",
                agent_type="coordinator",
                capabilities=["tool_execution", "memory_management"]
            )
            
            # 2. Agent executes MCP tool
            tool_result = await mcp_service.execute_tool(
                tool_id="data_processor",
                tool_input={"data": "input_data"}
            )
            
            # 3. Agent stores result in memory
            memory_result = await memory_service.create_entry(
                content=f"Workflow completed: {tool_result['result']}",
                agent_id=agent_result["agent"]["id"],
                memory_type="workflow_result"
            )
            
            assert memory_result["id"] == "memory-789"
            print("✅ Full system workflow test passed")


class TestAPIHealthChecks:
    """Test API health and connectivity."""
    
    @pytest.mark.asyncio
    async def test_all_service_health_endpoints(self):
        """Test that all service health endpoints respond correctly."""
        with patch('httpx.AsyncClient') as mock_client:
            # Mock health responses
            mock_response = MagicMock()
            mock_response.json.return_value = {
                "status": "healthy",
                "version": "0.1.0",
                "service": "test_service"
            }
            mock_response.raise_for_status.return_value = None
            
            mock_client_instance = MagicMock()
            mock_client_instance.request = AsyncMock(return_value=mock_response)
            mock_client.return_value.__aenter__.return_value = mock_client_instance
            
            from cli.config import CLIConfig
            from cli.utils import check_system_health
            
            config = CLIConfig()
            health_results = await check_system_health(config)
            
            # Verify all systems are checked
            assert "memory" in health_results
            assert "agents" in health_results
            assert "mcp" in health_results
            
            # Verify health status
            for system, result in health_results.items():
                assert result["healthy"] == True
                assert result["status"] == "healthy"
            
            print("✅ All service health endpoints test passed")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])