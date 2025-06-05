"""
Simplified agent service layer (without database operations).
This provides agent functionality using in-memory storage and cache only.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from uuid import UUID, uuid4
from enum import Enum

from backend.agents.enums import AgentStatus, AgentType, TaskStatus, TaskPriority
from backend.core.cache import cache_service

logger = logging.getLogger(__name__)


class AgentTask:
    """Represents a task that can be assigned to an agent."""
    
    def __init__(
        self,
        task_id: str,
        task_type: str,
        payload: Dict[str, Any],
        priority: TaskPriority = TaskPriority.NORMAL,
        timeout: Optional[timedelta] = None,
        required_capabilities: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.task_id = task_id
        self.task_type = task_type
        self.payload = payload
        self.priority = priority
        self.timeout = timeout or timedelta(minutes=30)
        self.required_capabilities = required_capabilities or []
        self.metadata = metadata or {}
        self.status = TaskStatus.PENDING
        self.assigned_agent_id: Optional[UUID] = None
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None


class SimpleAgent:
    """Simplified agent representation for in-memory operations."""
    
    def __init__(
        self,
        agent_id: UUID,
        name: str,
        agent_type: AgentType,
        capabilities: List[str],
        configuration: Optional[Dict[str, Any]] = None,
        host: Optional[str] = None,
        port: Optional[str] = None,
        grpc_endpoint: Optional[str] = None,
        description: Optional[str] = None,
        version: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.id = agent_id
        self.name = name
        self.agent_type = agent_type
        self.status = AgentStatus.ACTIVE
        self.capabilities = capabilities
        self.configuration = configuration or {}
        self.host = host
        self.port = port
        self.grpc_endpoint = grpc_endpoint
        self.description = description
        self.version = version
        self.metadata = metadata or {}
        self.last_heartbeat = datetime.utcnow()
        self.error_count = "0"
        self.created_at = datetime.utcnow()
        self.updated_at = datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "name": self.name,
            "type": self.agent_type.value if self.agent_type else None,
            "status": self.status.value if self.status else None,
            "capabilities": self.capabilities or [],
            "configuration": self.configuration or {},
            "host": self.host,
            "port": self.port,
            "grpc_endpoint": self.grpc_endpoint,
            "description": self.description,
            "version": self.version,
            "metadata": self.metadata or {},
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "error_count": self.error_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class SimpleAgentService:
    """Simplified service for managing agent operations (in-memory only)."""
    
    def __init__(self):
        self.logger = logger
        self.cache_ttl = timedelta(hours=1)
        self.heartbeat_timeout = timedelta(minutes=5)
        self.task_queue: Dict[str, AgentTask] = {}
        self.agents: Dict[UUID, SimpleAgent] = {}
        self._coordination_lock = asyncio.Lock()
    
    async def register_agent(
        self,
        name: str,
        agent_type: AgentType,
        capabilities: List[str],
        configuration: Optional[Dict[str, Any]] = None,
        host: Optional[str] = None,
        port: Optional[str] = None,
        grpc_endpoint: Optional[str] = None,
        description: Optional[str] = None,
        version: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> SimpleAgent:
        """Register a new agent in the system."""
        try:
            # Check if agent with same name already exists
            existing_agent = None
            for agent in self.agents.values():
                if agent.name == name:
                    existing_agent = agent
                    break
            
            if existing_agent:
                # Update existing agent
                existing_agent.agent_type = agent_type
                existing_agent.capabilities = capabilities
                existing_agent.configuration = configuration or {}
                existing_agent.host = host
                existing_agent.port = port
                existing_agent.grpc_endpoint = grpc_endpoint
                existing_agent.description = description
                existing_agent.version = version
                existing_agent.metadata = metadata or {}
                existing_agent.status = AgentStatus.ACTIVE
                existing_agent.last_heartbeat = datetime.utcnow()
                existing_agent.updated_at = datetime.utcnow()
                
                # Cache the agent
                await self._cache_agent(existing_agent)
                
                self.logger.info(f"Updated existing agent: {existing_agent.id}")
                return existing_agent
            
            # Create new agent
            agent_id = uuid4()
            agent = SimpleAgent(
                agent_id=agent_id,
                name=name,
                agent_type=agent_type,
                capabilities=capabilities,
                configuration=configuration,
                host=host,
                port=port,
                grpc_endpoint=grpc_endpoint,
                description=description,
                version=version,
                metadata=metadata
            )
            
            self.agents[agent_id] = agent
            
            # Cache the agent
            await self._cache_agent(agent)
            
            self.logger.info(f"Registered new agent: {agent.id}")
            return agent
            
        except Exception as e:
            self.logger.error(f"Error registering agent: {e}")
            raise
    
    async def unregister_agent(self, agent_id: UUID) -> bool:
        """Unregister an agent from the system."""
        try:
            if agent_id not in self.agents:
                return False
            
            agent = self.agents[agent_id]
            agent.status = AgentStatus.OFFLINE
            agent.updated_at = datetime.utcnow()
            
            # Remove from cache
            await self._remove_agent_from_cache(agent_id)
            
            self.logger.info(f"Unregistered agent: {agent_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error unregistering agent {agent_id}: {e}")
            raise
    
    async def get_agent(self, agent_id: UUID) -> Optional[SimpleAgent]:
        """Retrieve an agent by ID."""
        try:
            # Check cache first
            cache_key = f"agent:{agent_id}"
            cached_data = await cache_service.get(cache_key)
            if cached_data:
                self.logger.debug(f"Cache hit for agent: {agent_id}")
                return self._deserialize_agent(cached_data)
            
            # Check in-memory storage
            agent = self.agents.get(agent_id)
            if agent:
                await self._cache_agent(agent)
            
            return agent
            
        except Exception as e:
            self.logger.error(f"Error retrieving agent {agent_id}: {e}")
            raise
    
    async def list_agents(
        self,
        status: Optional[AgentStatus] = None,
        agent_type: Optional[AgentType] = None,
        capabilities: Optional[List[str]] = None
    ) -> List[SimpleAgent]:
        """List agents with optional filtering."""
        try:
            agents = list(self.agents.values())
            
            # Apply filters
            if status:
                agents = [a for a in agents if a.status == status]
            
            if agent_type:
                agents = [a for a in agents if a.agent_type == agent_type]
            
            if capabilities:
                filtered_agents = []
                for agent in agents:
                    agent_capabilities = set(agent.capabilities or [])
                    required_capabilities = set(capabilities)
                    if required_capabilities.issubset(agent_capabilities):
                        filtered_agents.append(agent)
                agents = filtered_agents
            
            # Sort by last heartbeat
            agents.sort(key=lambda a: a.last_heartbeat or datetime.min, reverse=True)
            
            return agents
            
        except Exception as e:
            self.logger.error(f"Error listing agents: {e}")
            raise
    
    async def update_agent_heartbeat(
        self,
        agent_id: UUID,
        status: Optional[AgentStatus] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Update agent heartbeat and status."""
        try:
            if agent_id not in self.agents:
                return False
            
            agent = self.agents[agent_id]
            agent.last_heartbeat = datetime.utcnow()
            
            if status:
                agent.status = status
            
            if metadata:
                agent.metadata.update(metadata)
            
            agent.updated_at = datetime.utcnow()
            
            # Update cache
            await self._cache_agent(agent)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error updating agent heartbeat {agent_id}: {e}")
            raise
    
    async def assign_task(
        self,
        task: AgentTask,
        preferred_agent_id: Optional[UUID] = None
    ) -> Optional[UUID]:
        """Assign a task to an appropriate agent."""
        try:
            async with self._coordination_lock:
                # Find suitable agents
                suitable_agents = await self._find_suitable_agents(task)
                
                if not suitable_agents:
                    self.logger.warning(f"No suitable agents found for task {task.task_id}")
                    return None
                
                # Select agent (prefer specified agent if available and suitable)
                selected_agent = None
                if preferred_agent_id:
                    for agent in suitable_agents:
                        if agent.id == preferred_agent_id:
                            selected_agent = agent
                            break
                
                if not selected_agent:
                    # Select best available agent (by status and load)
                    selected_agent = self._select_best_agent(suitable_agents)
                
                if not selected_agent:
                    return None
                
                # Assign task
                task.assigned_agent_id = selected_agent.id
                task.status = TaskStatus.ASSIGNED
                self.task_queue[task.task_id] = task
                
                # Update agent status
                selected_agent.status = AgentStatus.BUSY
                selected_agent.updated_at = datetime.utcnow()
                
                self.logger.info(f"Assigned task {task.task_id} to agent {selected_agent.id}")
                return selected_agent.id
                
        except Exception as e:
            self.logger.error(f"Error assigning task {task.task_id}: {e}")
            raise
    
    async def complete_task(
        self,
        task_id: str,
        result: Dict[str, Any],
        agent_id: UUID
    ) -> bool:
        """Mark a task as completed."""
        try:
            if task_id not in self.task_queue:
                return False
            
            task = self.task_queue[task_id]
            
            if task.assigned_agent_id != agent_id:
                self.logger.warning(f"Agent {agent_id} tried to complete task {task_id} not assigned to them")
                return False
            
            task.status = TaskStatus.COMPLETED
            task.completed_at = datetime.utcnow()
            task.result = result
            
            # Update agent status back to active
            if agent_id in self.agents:
                self.agents[agent_id].status = AgentStatus.ACTIVE
                self.agents[agent_id].updated_at = datetime.utcnow()
            
            self.logger.info(f"Task {task_id} completed by agent {agent_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error completing task {task_id}: {e}")
            raise
    
    async def get_task_status(self, task_id: str) -> Optional[AgentTask]:
        """Get the status of a task."""
        return self.task_queue.get(task_id)
    
    async def get_agent_stats(self) -> Dict[str, Any]:
        """Get agent system statistics."""
        try:
            # Count agents by status
            agent_status_counts = {}
            for agent in self.agents.values():
                status = agent.status.value if agent.status else "unknown"
                agent_status_counts[status] = agent_status_counts.get(status, 0) + 1
            
            # Count agents by type
            agent_type_counts = {}
            for agent in self.agents.values():
                agent_type = agent.agent_type.value if agent.agent_type else "unknown"
                agent_type_counts[agent_type] = agent_type_counts.get(agent_type, 0) + 1
            
            # Task queue stats
            task_stats = {
                "total_tasks": len(self.task_queue),
                "pending_tasks": len([t for t in self.task_queue.values() if t.status == TaskStatus.PENDING]),
                "assigned_tasks": len([t for t in self.task_queue.values() if t.status == TaskStatus.ASSIGNED]),
                "in_progress_tasks": len([t for t in self.task_queue.values() if t.status == TaskStatus.IN_PROGRESS]),
                "completed_tasks": len([t for t in self.task_queue.values() if t.status == TaskStatus.COMPLETED]),
                "failed_tasks": len([t for t in self.task_queue.values() if t.status == TaskStatus.FAILED])
            }
            
            return {
                "total_agents": len(self.agents),
                "agent_status_counts": agent_status_counts,
                "agent_type_counts": agent_type_counts,
                "task_stats": task_stats
            }
            
        except Exception as e:
            self.logger.error(f"Error getting agent stats: {e}")
            raise
    
    # Private helper methods
    
    async def _find_suitable_agents(self, task: AgentTask) -> List[SimpleAgent]:
        """Find agents suitable for a task based on capabilities and status."""
        try:
            agents = await self.list_agents(status=AgentStatus.ACTIVE)
            
            suitable_agents = []
            for agent in agents:
                # Check if agent has required capabilities
                if task.required_capabilities:
                    agent_capabilities = set(agent.capabilities or [])
                    required_capabilities = set(task.required_capabilities)
                    if not required_capabilities.issubset(agent_capabilities):
                        continue
                
                suitable_agents.append(agent)
            
            return suitable_agents
            
        except Exception as e:
            self.logger.error(f"Error finding suitable agents: {e}")
            return []
    
    def _select_best_agent(self, agents: List[SimpleAgent]) -> Optional[SimpleAgent]:
        """Select the best agent from a list of suitable agents."""
        if not agents:
            return None
        
        # Simple selection: prefer agents with recent heartbeats
        agents.sort(key=lambda a: a.last_heartbeat or datetime.min, reverse=True)
        return agents[0]
    
    async def _cache_agent(self, agent: SimpleAgent):
        """Cache an agent."""
        try:
            cache_key = f"agent:{agent.id}"
            cache_data = self._serialize_agent(agent)
            await cache_service.set(cache_key, cache_data, expire=self.cache_ttl)
        except Exception as e:
            self.logger.warning(f"Failed to cache agent {agent.id}: {e}")
    
    async def _remove_agent_from_cache(self, agent_id: UUID):
        """Remove an agent from cache."""
        try:
            cache_key = f"agent:{agent_id}"
            await cache_service.delete(cache_key)
        except Exception as e:
            self.logger.warning(f"Failed to remove agent {agent_id} from cache: {e}")
    
    def _serialize_agent(self, agent: SimpleAgent) -> Dict[str, Any]:
        """Serialize an agent for caching."""
        return {
            "id": str(agent.id),
            "name": agent.name,
            "agent_type": agent.agent_type.value if agent.agent_type else None,
            "status": agent.status.value if agent.status else None,
            "capabilities": agent.capabilities or [],
            "configuration": agent.configuration or {},
            "host": agent.host,
            "port": agent.port,
            "grpc_endpoint": agent.grpc_endpoint,
            "description": agent.description,
            "version": agent.version,
            "metadata": agent.metadata or {},
            "last_heartbeat": agent.last_heartbeat.isoformat() if agent.last_heartbeat else None,
            "error_count": agent.error_count,
            "created_at": agent.created_at.isoformat() if agent.created_at else None,
            "updated_at": agent.updated_at.isoformat() if agent.updated_at else None
        }
    
    def _deserialize_agent(self, data: Dict[str, Any]) -> SimpleAgent:
        """Deserialize an agent from cache data."""
        agent = SimpleAgent(
            agent_id=UUID(data["id"]),
            name=data["name"],
            agent_type=AgentType(data["agent_type"]) if data["agent_type"] else AgentType.RESEARCH,
            capabilities=data["capabilities"]
        )
        agent.status = AgentStatus(data["status"]) if data["status"] else AgentStatus.ACTIVE
        agent.configuration = data["configuration"]
        agent.host = data["host"]
        agent.port = data["port"]
        agent.grpc_endpoint = data["grpc_endpoint"]
        agent.description = data["description"]
        agent.version = data["version"]
        agent.metadata = data["metadata"]
        agent.last_heartbeat = datetime.fromisoformat(data["last_heartbeat"]) if data["last_heartbeat"] else None
        agent.error_count = data["error_count"]
        agent.created_at = datetime.fromisoformat(data["created_at"]) if data["created_at"] else None
        agent.updated_at = datetime.fromisoformat(data["updated_at"]) if data["updated_at"] else None
        return agent


# Global simplified agent service instance
simple_agent_service = SimpleAgentService()