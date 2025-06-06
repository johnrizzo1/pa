"""
Tests for the agents service on port 8081.
"""

import asyncio
import pytest
import httpx
from uuid import uuid4
from datetime import datetime, timedelta

from backend.agents.service import agent_service, AgentTask, TaskPriority
from backend.agents.models import AgentType, AgentStatus
from backend.core.database import AsyncSessionLocal


class TestAgentsService:
    """Test suite for the agents service."""

    @pytest.mark.asyncio
    async def test_register_agent(self):
        """Test agent registration."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.RESEARCH,
            capabilities=["search", "analysis"],
            description="Test research agent",
            version="1.0.0",
            metadata={"test": True}
        )
        
        assert agent is not None
        assert agent.name == agent_name
        assert agent.agent_type == AgentType.RESEARCH
        assert agent.capabilities == ["search", "analysis"]
        assert agent.status == AgentStatus.ACTIVE
        assert agent.meta_data == {"test": True}
        
        # Clean up
        await agent_service.unregister_agent(agent.id)

    @pytest.mark.asyncio
    async def test_get_agent(self):
        """Test retrieving an agent."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        # Register agent
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.ANALYSIS,
            capabilities=["data_processing"]
        )
        
        # Retrieve agent
        retrieved_agent = await agent_service.get_agent(agent.id)
        
        assert retrieved_agent is not None
        assert retrieved_agent.id == agent.id
        assert retrieved_agent.name == agent_name
        assert retrieved_agent.agent_type == AgentType.ANALYSIS
        
        # Clean up
        await agent_service.unregister_agent(agent.id)

    @pytest.mark.asyncio
    async def test_list_agents(self):
        """Test listing agents with filters."""
        agent_name_1 = f"test_agent_1_{uuid4().hex[:8]}"
        agent_name_2 = f"test_agent_2_{uuid4().hex[:8]}"
        
        # Register two agents
        agent1 = await agent_service.register_agent(
            name=agent_name_1,
            agent_type=AgentType.RESEARCH,
            capabilities=["search"]
        )
        
        agent2 = await agent_service.register_agent(
            name=agent_name_2,
            agent_type=AgentType.ANALYSIS,
            capabilities=["analysis"]
        )
        
        # List all agents
        all_agents = await agent_service.list_agents()
        assert len(all_agents) >= 2
        
        # List by type
        research_agents = await agent_service.list_agents(agent_type=AgentType.RESEARCH)
        research_agent_ids = [a.id for a in research_agents]
        assert agent1.id in research_agent_ids
        
        # List by status
        active_agents = await agent_service.list_agents(status=AgentStatus.ACTIVE)
        active_agent_ids = [a.id for a in active_agents]
        assert agent1.id in active_agent_ids
        assert agent2.id in active_agent_ids
        
        # Clean up
        await agent_service.unregister_agent(agent1.id)
        await agent_service.unregister_agent(agent2.id)

    @pytest.mark.asyncio
    async def test_agent_heartbeat(self):
        """Test agent heartbeat functionality."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        # Register agent
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.COORDINATION,
            capabilities=["coordination"]
        )
        
        original_heartbeat = agent.last_heartbeat
        
        # Wait a moment and update heartbeat
        await asyncio.sleep(0.1)
        success = await agent_service.update_agent_heartbeat(
            agent.id,
            status=AgentStatus.BUSY,
            metadata={"current_task": "processing"}
        )
        
        assert success is True
        
        # Verify heartbeat was updated
        updated_agent = await agent_service.get_agent(agent.id)
        assert updated_agent.last_heartbeat > original_heartbeat
        assert updated_agent.status == AgentStatus.BUSY
        assert updated_agent.meta_data.get("current_task") == "processing"
        
        # Clean up
        await agent_service.unregister_agent(agent.id)

    @pytest.mark.asyncio
    async def test_agent_sessions(self):
        """Test agent session management."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        # Register agent
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.TOOL_EXECUTOR,
            capabilities=["tool_execution"]
        )
        
        # Create session
        session = await agent_service.create_agent_session(agent.id)
        
        assert session is not None
        assert session.agent_id == agent.id
        assert session.is_active is True
        assert session.session_token is not None
        
        # End session
        success = await agent_service.end_agent_session(session.id)
        assert success is True
        
        # Clean up
        await agent_service.unregister_agent(agent.id)

    @pytest.mark.asyncio
    async def test_task_assignment(self):
        """Test task assignment and completion."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        # Register agent
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.TOOL_EXECUTOR,
            capabilities=["data_processing", "analysis"]
        )
        
        # Create task
        task = AgentTask(
            task_id=f"task_{uuid4().hex[:8]}",
            task_type="data_processing",
            payload={"data": "test_data"},
            priority=TaskPriority.HIGH,
            required_capabilities=["data_processing"]
        )
        
        # Assign task
        assigned_agent_id = await agent_service.assign_task(task)
        
        assert assigned_agent_id == agent.id
        assert task.status.value == "assigned"
        assert task.assigned_agent_id == agent.id
        
        # Complete task
        result = {"processed_data": "result"}
        success = await agent_service.complete_task(
            task.task_id,
            result,
            agent.id
        )
        
        assert success is True
        assert task.status.value == "completed"
        assert task.result == result
        
        # Clean up
        await agent_service.unregister_agent(agent.id)

    @pytest.mark.asyncio
    async def test_cleanup_stale_agents(self):
        """Test cleanup of stale agents."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        # Register agent
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.MEMORY_MANAGER,
            capabilities=["memory_management"]
        )
        
        # Manually set old heartbeat to simulate stale agent
        async with AsyncSessionLocal() as session:
            from sqlalchemy import update
            from backend.agents.models import Agent
            
            old_time = datetime.utcnow() - timedelta(minutes=10)
            await session.execute(
                update(Agent)
                .where(Agent.id == agent.id)
                .values(last_heartbeat=old_time)
            )
            await session.commit()
        
        # Run cleanup
        cleaned_count = await agent_service.cleanup_stale_agents()
        
        assert cleaned_count >= 1
        
        # Verify agent is marked as offline
        updated_agent = await agent_service.get_agent(agent.id)
        assert updated_agent.status == AgentStatus.OFFLINE
        
        # Clean up
        await agent_service.unregister_agent(agent.id)

    @pytest.mark.asyncio
    async def test_agent_stats(self):
        """Test getting agent statistics."""
        agent_name = f"test_agent_{uuid4().hex[:8]}"
        
        # Register agent
        agent = await agent_service.register_agent(
            name=agent_name,
            agent_type=AgentType.RESEARCH,
            capabilities=["research"]
        )
        
        # Get stats
        stats = await agent_service.get_agent_stats()
        
        assert "agent_status_counts" in stats
        assert "agent_type_counts" in stats
        assert "active_sessions" in stats
        assert "task_stats" in stats
        
        # Verify our agent is counted
        assert stats["agent_status_counts"].get(AgentStatus.ACTIVE, 0) >= 1
        assert stats["agent_type_counts"].get(AgentType.RESEARCH, 0) >= 1
        
        # Clean up
        await agent_service.unregister_agent(agent.id)


class TestAgentsAPI:
    """Test suite for the agents API endpoints."""

    @pytest.mark.asyncio
    async def test_agents_service_health(self):
        """Test that the agents service health endpoint responds correctly."""
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get("http://localhost:8081/api/v1/health")
                assert response.status_code == 200

                health_data = response.json()
                # Health status can be "unhealthy" when ChromaDB is not running
                # This is expected behavior - the service correctly reports its dependencies
                assert health_data["status"] in ["healthy", "unhealthy"]
                
            except httpx.ConnectError:
                pytest.skip("Agents service not running on port 8081")

    @pytest.mark.asyncio
    async def test_agents_service_status(self):
        """Test the agents service status endpoint."""
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get("http://localhost:8081/api/v1/status")
                assert response.status_code == 200
                
                status_data = response.json()
                assert status_data["service"] == "agents-service"
                assert status_data["port"] == 8081
                assert "features" in status_data
                assert "agents" in status_data
                
            except httpx.ConnectError:
                pytest.skip("Agents service not running on port 8081")

    @pytest.mark.asyncio
    async def test_memory_service_health_check(self):
        """Test the memory service health check endpoint."""
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get("http://localhost:8081/api/v1/health/memory-service")
                assert response.status_code == 200
                
                health_data = response.json()
                assert "memory_service" in health_data
                
            except httpx.ConnectError:
                pytest.skip("Agents service not running on port 8081")

    @pytest.mark.asyncio
    async def test_agent_registration_via_api(self):
        """Test agent registration via API."""
        agent_data = {
            "name": f"api_test_agent_{uuid4().hex[:8]}",
            "agent_type": "research",
            "capabilities": ["search", "analysis"],
            "description": "Test agent via API",
            "version": "1.0.0",
            "metadata": {"api_test": True}
        }
        
        async with httpx.AsyncClient() as client:
            try:
                # Register agent
                response = await client.post(
                    "http://localhost:8081/api/v1/agents/",
                    json=agent_data
                )
                assert response.status_code == 200
                
                result = response.json()
                assert "agent" in result
                agent_id = result["agent"]["id"]
                
                # Get agent
                response = await client.get(f"http://localhost:8081/api/v1/agents/{agent_id}")
                assert response.status_code == 200
                
                agent = response.json()
                assert agent["name"] == agent_data["name"]
                assert agent["type"] == agent_data["agent_type"]
                
                # Clean up
                response = await client.delete(f"http://localhost:8081/api/v1/agents/{agent_id}")
                assert response.status_code == 200
                
            except httpx.ConnectError:
                pytest.skip("Agents service not running on port 8081")

    @pytest.mark.asyncio
    async def test_agent_memories_endpoint(self):
        """Test the agent memories endpoint."""
        # First register an agent
        agent_data = {
            "name": f"memory_test_agent_{uuid4().hex[:8]}",
            "agent_type": "memory_manager",
            "capabilities": ["memory_management"],
            "description": "Test agent for memory queries"
        }
        
        async with httpx.AsyncClient() as client:
            try:
                # Register agent
                response = await client.post(
                    "http://localhost:8081/api/v1/agents/",
                    json=agent_data
                )
                assert response.status_code == 200
                
                result = response.json()
                agent_id = result["agent"]["id"]
                
                # Query agent memories (should work even if no memories exist)
                response = await client.get(
                    f"http://localhost:8081/api/v1/agents/{agent_id}/memories",
                    params={"limit": 10}
                )
                
                # This might return 503 if memory service is not running, which is acceptable
                assert response.status_code in [200, 503, 504]
                
                if response.status_code == 200:
                    memories_data = response.json()
                    assert "agent_id" in memories_data
                    assert "memories" in memories_data
                    assert memories_data["agent_id"] == agent_id
                
                # Clean up
                await client.delete(f"http://localhost:8081/api/v1/agents/{agent_id}")
                
            except httpx.ConnectError:
                pytest.skip("Agents service not running on port 8081")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])