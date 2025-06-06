"""
Tests for MCP Service on port 8082.
Tests multi-agent coordination and tool execution workflows.
"""

import asyncio
import pytest
import httpx
from datetime import datetime
from uuid import uuid4

# Test configuration
MCP_SERVICE_URL = "http://localhost:8082"
TIMEOUT = 30.0


class TestMCPService:
    """Test suite for MCP Service."""

    @pytest.mark.asyncio
    async def test_service_health(self):
        """Test MCP service health endpoint."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "healthy"
            assert data["service"] == "mcp-service-8082"
            assert "timestamp" in data
            assert "dependencies" in data
            assert "metrics" in data

    @pytest.mark.asyncio
    async def test_service_root(self):
        """Test MCP service root endpoint."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/")
            assert response.status_code == 200
            
            data = response.json()
            assert data["message"] == "MCP Service - Multi-Agent Coordination & Tool Execution"
            assert data["port"] == 8082
            assert "features" in data
            assert "capabilities" in data
            assert "multi_agent_coordination" in data["features"]
            assert "tool_execution_workflows" in data["features"]

    @pytest.mark.asyncio
    async def test_list_mcp_servers(self):
        """Test listing MCP servers."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/servers")
            assert response.status_code == 200
            
            data = response.json()
            assert "servers" in data
            assert "total" in data
            assert isinstance(data["servers"], list)
            assert data["total"] >= 0

    @pytest.mark.asyncio
    async def test_list_tools(self):
        """Test listing MCP tools."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/tools")
            assert response.status_code == 200
            
            data = response.json()
            assert "tools" in data
            assert "total" in data
            assert isinstance(data["tools"], list)
            assert data["total"] >= 0

    @pytest.mark.asyncio
    async def test_create_task(self):
        """Test creating a task."""
        task_data = {
            "task_type": "test_task",
            "payload": {"test": "data"},
            "priority": "normal",
            "required_capabilities": ["test_capability"],
            "metadata": {"test": True}
        }
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.post(
                f"{MCP_SERVICE_URL}/api/v1/mcp/tasks",
                json=task_data
            )
            assert response.status_code == 200
            
            data = response.json()
            assert data["message"] == "Task created successfully"
            assert "task" in data
            task = data["task"]
            assert task["task_type"] == "test_task"
            assert task["status"] == "pending"
            assert task["priority"] == "normal"
            assert "task_id" in task
            assert "created_at" in task
            
            return task["task_id"]

    @pytest.mark.asyncio
    async def test_list_tasks(self):
        """Test listing tasks."""
        # First create a task
        task_id = await self.test_create_task()
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/tasks")
            assert response.status_code == 200
            
            data = response.json()
            assert "tasks" in data
            assert "total" in data
            assert isinstance(data["tasks"], list)
            assert data["total"] >= 1
            
            # Check if our created task is in the list
            task_ids = [task["task_id"] for task in data["tasks"]]
            assert task_id in task_ids

    @pytest.mark.asyncio
    async def test_get_task_status(self):
        """Test getting task status."""
        # First create a task
        task_id = await self.test_create_task()
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/task/status/{task_id}")
            assert response.status_code == 200
            
            data = response.json()
            assert data["task_id"] == task_id
            assert data["task_type"] == "test_task"
            assert data["status"] == "pending"
            assert data["priority"] == "normal"
            assert "created_at" in data
            assert "metadata" in data

    @pytest.mark.asyncio
    async def test_update_task_status(self):
        """Test updating task status."""
        # First create a task
        task_id = await self.test_create_task()
        
        update_data = {
            "status": "running",
            "result": {"progress": 50}
        }
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.put(
                f"{MCP_SERVICE_URL}/api/v1/mcp/tasks/{task_id}/status",
                json=update_data
            )
            assert response.status_code == 200
            
            data = response.json()
            assert data["message"] == "Task status updated successfully"
            assert data["task_id"] == task_id
            assert data["status"] == "running"
            
            # Verify the update by getting task status
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/task/status/{task_id}")
            assert response.status_code == 200
            
            task_data = response.json()
            assert task_data["status"] == "running"
            assert task_data["result"] == {"progress": 50}
            assert task_data["started_at"] is not None

    @pytest.mark.asyncio
    async def test_create_workflow(self):
        """Test creating a workflow."""
        workflow_data = {
            "name": "Test Workflow",
            "description": "A test workflow for validation",
            "steps": [
                {
                    "step_id": "step_1",
                    "step_type": "agent_task",
                    "config": {
                        "task_type": "data_processing",
                        "payload": {"input": "test_data"}
                    }
                },
                {
                    "step_id": "step_2",
                    "step_type": "mcp_tool",
                    "depends_on": ["step_1"],
                    "config": {
                        "tool_id": "test_tool",
                        "arguments": {"data": "processed"}
                    }
                }
            ],
            "metadata": {"test": True}
        }
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.post(
                f"{MCP_SERVICE_URL}/api/v1/mcp/workflows",
                json=workflow_data
            )
            assert response.status_code == 200
            
            data = response.json()
            assert data["message"] == "Workflow created successfully"
            assert "workflow_id" in data
            assert data["status"] == "created"
            assert data["total_steps"] == 2
            
            return data["workflow_id"]

    @pytest.mark.asyncio
    async def test_list_workflows(self):
        """Test listing workflows."""
        # First create a workflow
        workflow_id = await self.test_create_workflow()
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/workflows")
            assert response.status_code == 200
            
            data = response.json()
            assert "workflows" in data
            assert "total" in data
            assert isinstance(data["workflows"], list)
            assert data["total"] >= 1
            
            # Check if our created workflow is in the list
            workflow_ids = [wf["workflow_id"] for wf in data["workflows"]]
            assert workflow_id in workflow_ids

    @pytest.mark.asyncio
    async def test_get_workflow(self):
        """Test getting workflow details."""
        # First create a workflow
        workflow_id = await self.test_create_workflow()
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/workflows/{workflow_id}")
            assert response.status_code == 200
            
            data = response.json()
            assert data["workflow_id"] == workflow_id
            assert data["name"] == "Test Workflow"
            assert data["status"] == "created"
            assert len(data["steps"]) == 2
            assert "step_results" in data

    @pytest.mark.asyncio
    async def test_get_mcp_stats(self):
        """Test getting MCP service statistics."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/stats")
            assert response.status_code == 200
            
            data = response.json()
            assert data["service"] == "mcp-service-8082"
            assert "timestamp" in data
            assert "mcp_servers" in data
            assert "tasks" in data
            assert "workflows" in data
            
            # Check task statistics structure
            task_stats = data["tasks"]
            assert "total_tasks" in task_stats
            assert "pending_tasks" in task_stats
            assert "running_tasks" in task_stats
            assert "completed_tasks" in task_stats
            assert "failed_tasks" in task_stats
            
            # Check workflow statistics structure
            workflow_stats = data["workflows"]
            assert "total_workflows" in workflow_stats
            assert "active_workflows" in workflow_stats
            assert "completed_workflows" in workflow_stats

    @pytest.mark.asyncio
    async def test_task_filtering(self):
        """Test task filtering functionality."""
        # Create multiple tasks with different types and statuses
        task_data_1 = {
            "task_type": "type_a",
            "payload": {"test": "data1"},
            "priority": "high"
        }
        
        task_data_2 = {
            "task_type": "type_b",
            "payload": {"test": "data2"},
            "priority": "low"
        }
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            # Create tasks
            response1 = await client.post(f"{MCP_SERVICE_URL}/api/v1/mcp/tasks", json=task_data_1)
            response2 = await client.post(f"{MCP_SERVICE_URL}/api/v1/mcp/tasks", json=task_data_2)
            
            assert response1.status_code == 200
            assert response2.status_code == 200
            
            task_id_1 = response1.json()["task"]["task_id"]
            task_id_2 = response2.json()["task"]["task_id"]
            
            # Test filtering by task type
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/tasks?task_type=type_a")
            assert response.status_code == 200
            
            data = response.json()
            filtered_tasks = data["tasks"]
            type_a_tasks = [task for task in filtered_tasks if task["task_type"] == "type_a"]
            assert len(type_a_tasks) >= 1
            
            # Test filtering by status
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/tasks?status_filter=pending")
            assert response.status_code == 200
            
            data = response.json()
            filtered_tasks = data["tasks"]
            pending_tasks = [task for task in filtered_tasks if task["status"] == "pending"]
            assert len(pending_tasks) >= 2

    @pytest.mark.asyncio
    async def test_error_handling(self):
        """Test error handling for invalid requests."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            # Test getting non-existent task
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/task/status/non_existent_task")
            assert response.status_code == 404
            
            # Test getting non-existent workflow
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/workflows/non_existent_workflow")
            assert response.status_code == 404
            
            # Test updating non-existent task
            response = await client.put(
                f"{MCP_SERVICE_URL}/api/v1/mcp/tasks/non_existent_task/status",
                json={"status": "completed"}
            )
            assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_tool_execution_endpoints(self):
        """Test tool execution related endpoints."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            # Test listing tool executions (should return empty list initially)
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/tools/executions")
            assert response.status_code == 200
            
            data = response.json()
            assert "executions" in data
            assert "total" in data
            assert isinstance(data["executions"], list)
            assert data["total"] == 0  # Should be empty initially

    @pytest.mark.asyncio
    async def test_server_management_endpoints(self):
        """Test MCP server management endpoints."""
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            # Test getting a specific server (should return 404 for non-existent)
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/servers/non_existent_server")
            assert response.status_code == 404
            
            # Test connecting to non-existent server
            response = await client.post(f"{MCP_SERVICE_URL}/api/v1/mcp/servers/non_existent_server/connect")
            assert response.status_code == 400 or response.status_code == 404


class TestMCPServiceIntegration:
    """Integration tests for MCP Service with other services."""

    @pytest.mark.asyncio
    async def test_service_coordination(self):
        """Test coordination between MCP service and other services."""
        # This test would verify integration with agents (8081) and memory (8080) services
        # For now, we'll test that the MCP service can handle coordination requests
        
        async with httpx.AsyncClient(timeout=TIMEOUT) as client:
            # Test health check
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/health")
            assert response.status_code == 200
            
            health_data = response.json()
            assert "dependencies" in health_data
            
            # Test stats endpoint for coordination metrics
            response = await client.get(f"{MCP_SERVICE_URL}/api/v1/mcp/stats")
            assert response.status_code == 200
            
            stats_data = response.json()
            assert "mcp_servers" in stats_data
            assert "tasks" in stats_data
            assert "workflows" in stats_data


if __name__ == "__main__":
    import asyncio
    
    async def run_tests():
        """Run basic tests to verify MCP service functionality."""
        print("Testing MCP Service on port 8082...")
        
        test_service = TestMCPService()
        
        try:
            # Test health check
            await test_service.test_service_health()
            print("✓ Health check passed")
            
            # Test root endpoint
            await test_service.test_service_root()
            print("✓ Root endpoint passed")
            
            # Test server listing
            await test_service.test_list_mcp_servers()
            print("✓ Server listing passed")
            
            # Test tool listing
            await test_service.test_list_tools()
            print("✓ Tool listing passed")
            
            # Test task creation and management
            await test_service.test_create_task()
            print("✓ Task creation passed")
            
            # Test workflow creation
            await test_service.test_create_workflow()
            print("✓ Workflow creation passed")
            
            # Test statistics
            await test_service.test_get_mcp_stats()
            print("✓ Statistics endpoint passed")
            
            print("\n🎉 All basic tests passed! MCP Service is working correctly.")
            
        except Exception as e:
            print(f"\n❌ Test failed: {e}")
            raise
    
    # Run the tests
    asyncio.run(run_tests())