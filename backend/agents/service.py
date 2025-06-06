"""
Agent service layer for handling agent operations.
This provides an abstraction layer for agent lifecycle management, communication, and coordination.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Callable
from uuid import UUID, uuid4
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, update
from sqlalchemy.orm import selectinload

from backend.agents.models import Agent, AgentSession, AgentStatus, AgentType
from backend.memory.models import MemoryEntry
from backend.core.database import AsyncSessionLocal
from backend.core.cache import cache_service
from backend.memory.service import memory_service

logger = logging.getLogger(__name__)


class TaskStatus(str, Enum):
    """Task status enumeration."""
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(str, Enum):
    """Task priority enumeration."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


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


class AgentService:
    """Service for managing agent operations and coordination."""
    
    def __init__(self):
        self.logger = logger
        self.cache_ttl = timedelta(hours=1)
        self.heartbeat_timeout = timedelta(minutes=5)
        self.task_queue: Dict[str, AgentTask] = {}
        self.agent_callbacks: Dict[UUID, Callable] = {}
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
    ) -> Agent:
        """Register a new agent in the system."""
        try:
            async with AsyncSessionLocal() as session:
                # Check if agent with same name already exists
                existing_result = await session.execute(
                    select(Agent).where(Agent.name == name)
                )
                existing_agent = existing_result.scalar_one_or_none()
                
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
                    existing_agent.meta_data = metadata or {}
                    existing_agent.status = AgentStatus.ACTIVE
                    existing_agent.last_heartbeat = datetime.utcnow()
                    existing_agent.updated_at = datetime.utcnow()
                    
                    await session.commit()
                    await session.refresh(existing_agent)
                    
                    # Cache the agent
                    await self._cache_agent(existing_agent)
                    
                    self.logger.info(f"Updated existing agent: {existing_agent.id}")
                    return existing_agent
                
                # Create new agent
                agent = Agent(
                    id=uuid4(),
                    name=name,
                    agent_type=agent_type,
                    status=AgentStatus.ACTIVE,
                    capabilities=capabilities,
                    configuration=configuration or {},
                    host=host,
                    port=port,
                    grpc_endpoint=grpc_endpoint,
                    description=description,
                    version=version,
                    meta_data=metadata or {},
                    last_heartbeat=datetime.utcnow(),
                    error_count="0",
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                
                session.add(agent)
                await session.commit()
                await session.refresh(agent)
                
                # Cache the agent
                await self._cache_agent(agent)
                
                # Create memory entry for agent registration
                await memory_service.create_memory_entry(
                    content=f"Agent '{name}' registered with type '{agent_type.value}' and capabilities: {capabilities}",
                    memory_type="agent_lifecycle",
                    metadata={
                        "event": "agent_registered",
                        "agent_id": str(agent.id),
                        "agent_name": name,
                        "agent_type": agent_type.value,
                        "capabilities": capabilities
                    },
                    agent_id=agent.id,
                    importance_score=0.7,
                    tags=["agent", "registration", agent_type.value]
                )
                
                self.logger.info(f"Registered new agent: {agent.id}")
                return agent
                
        except Exception as e:
            self.logger.error(f"Error registering agent: {e}")
            raise
    
    async def unregister_agent(self, agent_id: UUID) -> bool:
        """Unregister an agent from the system."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(Agent).where(Agent.id == agent_id)
                )
                agent = result.scalar_one_or_none()
                
                if not agent:
                    return False
                
                # Update status to offline
                agent.status = AgentStatus.OFFLINE
                agent.updated_at = datetime.utcnow()
                
                # End all active sessions
                await session.execute(
                    update(AgentSession)
                    .where(and_(
                        AgentSession.agent_id == agent_id,
                        AgentSession.is_active == True
                    ))
                    .values(
                        is_active=False,
                        ended_at=datetime.utcnow()
                    )
                )
                
                await session.commit()
                
                # Remove from cache
                await self._remove_agent_from_cache(agent_id)
                
                # Create memory entry for agent unregistration
                await memory_service.create_memory_entry(
                    content=f"Agent '{agent.name}' unregistered",
                    memory_type="agent_lifecycle",
                    metadata={
                        "event": "agent_unregistered",
                        "agent_id": str(agent.id),
                        "agent_name": agent.name
                    },
                    agent_id=agent.id,
                    importance_score=0.6,
                    tags=["agent", "unregistration"]
                )
                
                self.logger.info(f"Unregistered agent: {agent_id}")
                return True
                
        except Exception as e:
            self.logger.error(f"Error unregistering agent {agent_id}: {e}")
            raise
    
    async def get_agent(self, agent_id: UUID) -> Optional[Agent]:
        """Retrieve an agent by ID."""
        try:
            # Check cache first
            cache_key = f"agent:{agent_id}"
            cached_data = await cache_service.get(cache_key)
            if cached_data:
                self.logger.debug(f"Cache hit for agent: {agent_id}")
                return self._deserialize_agent(cached_data)
            
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(Agent)
                    .options(selectinload(Agent.sessions))
                    .where(Agent.id == agent_id)
                )
                agent = result.scalar_one_or_none()
                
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
    ) -> List[Agent]:
        """List agents with optional filtering."""
        try:
            async with AsyncSessionLocal() as session:
                query = select(Agent).options(selectinload(Agent.sessions))
                
                conditions = []
                
                if status:
                    conditions.append(Agent.status == status)
                
                if agent_type:
                    conditions.append(Agent.agent_type == agent_type)
                
                if capabilities:
                    for capability in capabilities:
                        conditions.append(Agent.capabilities.contains([capability]))
                
                if conditions:
                    query = query.where(and_(*conditions))
                
                query = query.order_by(desc(Agent.last_heartbeat))
                
                result = await session.execute(query)
                agents = result.scalars().all()
                
                return list(agents)
                
        except Exception as e:
            self.logger.error(f"Error listing agents: {e}")
            raise
    
    async def update_agent_heartbeat(
        self,
        agent_id: UUID,
        status: Optional[AgentStatus] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Update agent heartbeat and optionally status and metadata."""
        try:
            async with AsyncSessionLocal() as session:
                agent = await session.get(Agent, agent_id)
                if not agent:
                    return False
                
                # Prepare update values
                update_values = {
                    "last_heartbeat": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
                
                if status is not None:
                    update_values["status"] = status
                
                # Update metadata if provided
                if metadata is not None:
                    current_metadata = agent.meta_data or {}
                    current_metadata.update(metadata)
                    update_values["meta_data"] = current_metadata
                
                # Use update query for better reliability
                await session.execute(
                    update(Agent)
                    .where(Agent.id == agent_id)
                    .values(**update_values)
                )
                
                await session.commit()
                
                # Update cache
                await self._remove_agent_from_cache(agent_id)
                
                return True
                
        except Exception as e:
            logger.error(f"Error updating agent heartbeat: {e}")
            return False
    
    async def create_agent_session(self, agent_id: UUID) -> AgentSession:
        """Create a new agent session."""
        try:
            async with AsyncSessionLocal() as session:
                # Generate unique session token
                session_token = f"session_{uuid4().hex}"
                
                agent_session = AgentSession(
                    id=uuid4(),
                    session_token=session_token,
                    agent_id=agent_id,
                    started_at=datetime.utcnow(),
                    is_active=True,
                    tasks_completed="0",
                    tasks_failed="0"
                )
                
                session.add(agent_session)
                await session.commit()
                await session.refresh(agent_session)
                
                self.logger.info(f"Created session {agent_session.id} for agent {agent_id}")
                return agent_session
                
        except Exception as e:
            self.logger.error(f"Error creating agent session: {e}")
            raise
    
    async def end_agent_session(self, session_id: UUID) -> bool:
        """End an agent session."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(AgentSession).where(AgentSession.id == session_id)
                )
                agent_session = result.scalar_one_or_none()
                
                if not agent_session:
                    return False
                
                agent_session.is_active = False
                agent_session.ended_at = datetime.utcnow()
                
                await session.commit()
                
                self.logger.info(f"Ended session {session_id}")
                return True
                
        except Exception as e:
            self.logger.error(f"Error ending agent session {session_id}: {e}")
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
                    selected_agent = await self._select_best_agent(suitable_agents)
                
                if not selected_agent:
                    return None
                
                # Assign task
                task.assigned_agent_id = selected_agent.id
                task.status = TaskStatus.ASSIGNED
                self.task_queue[task.task_id] = task
                
                # Update agent status
                await self._update_agent_status(selected_agent.id, AgentStatus.BUSY)
                
                # Create memory entry for task assignment
                await memory_service.create_memory_entry(
                    content=f"Task '{task.task_type}' assigned to agent '{selected_agent.name}'",
                    memory_type="task_coordination",
                    metadata={
                        "event": "task_assigned",
                        "task_id": task.task_id,
                        "task_type": task.task_type,
                        "agent_id": str(selected_agent.id),
                        "agent_name": selected_agent.name,
                        "priority": task.priority.value
                    },
                    agent_id=selected_agent.id,
                    importance_score=0.6,
                    tags=["task", "assignment", task.task_type]
                )
                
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
            await self._update_agent_status(agent_id, AgentStatus.ACTIVE)
            
            # Update session task count
            await self._increment_session_tasks(agent_id, completed=True)
            
            # Create memory entry for task completion
            await memory_service.create_memory_entry(
                content=f"Task '{task.task_type}' completed successfully",
                memory_type="task_coordination",
                metadata={
                    "event": "task_completed",
                    "task_id": task.task_id,
                    "task_type": task.task_type,
                    "agent_id": str(agent_id),
                    "result": result,
                    "duration_seconds": (task.completed_at - task.started_at).total_seconds() if task.started_at else None
                },
                agent_id=agent_id,
                importance_score=0.5,
                tags=["task", "completion", task.task_type]
            )
            
            self.logger.info(f"Task {task_id} completed by agent {agent_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error completing task {task_id}: {e}")
            raise
    
    async def get_task_status(self, task_id: str) -> Optional[AgentTask]:
        """Get task status by ID."""
        return self.task_queue.get(task_id)
    
    async def cleanup_stale_agents(self) -> int:
        """Clean up stale agents that haven't sent heartbeats."""
        try:
            cutoff_time = datetime.utcnow() - self.heartbeat_timeout
            cleaned_count = 0
            
            async with AsyncSessionLocal() as session:
                # Find stale agents
                result = await session.execute(
                    select(Agent).where(
                        and_(
                            Agent.status.in_([AgentStatus.ACTIVE, AgentStatus.BUSY]),
                            or_(
                                Agent.last_heartbeat < cutoff_time,
                                Agent.last_heartbeat.is_(None)
                            )
                        )
                    )
                )
                stale_agents = result.scalars().all()
                
                for agent in stale_agents:
                    # Mark as offline
                    agent.status = AgentStatus.OFFLINE
                    agent.updated_at = datetime.utcnow()
                    
                    # End active sessions
                    await session.execute(
                        update(AgentSession)
                        .where(and_(
                            AgentSession.agent_id == agent.id,
                            AgentSession.is_active == True
                        ))
                        .values(
                            is_active=False,
                            ended_at=datetime.utcnow()
                        )
                    )
                    
                    # Remove from cache
                    await self._remove_agent_from_cache(agent.id)
                    
                    cleaned_count += 1
                
                await session.commit()
                
                if cleaned_count > 0:
                    self.logger.info(f"Cleaned up {cleaned_count} stale agents")
                
                return cleaned_count
                
        except Exception as e:
            self.logger.error(f"Error cleaning up stale agents: {e}")
            return 0

    async def get_agent_stats(self) -> Dict[str, Any]:
        """Get agent system statistics."""
        try:
            async with AsyncSessionLocal() as session:
                from sqlalchemy import func
                
                # Count agents by status
                status_result = await session.execute(
                    select(Agent.status, func.count(Agent.id))
                    .group_by(Agent.status)
                )
                agent_status_counts = dict(status_result.all())
                
                # Count agents by type
                type_result = await session.execute(
                    select(Agent.agent_type, func.count(Agent.id))
                    .group_by(Agent.agent_type)
                )
                agent_type_counts = dict(type_result.all())
                
                # Count active sessions
                session_result = await session.execute(
                    select(func.count(AgentSession.id)).where(AgentSession.is_active == True)
                )
                active_sessions = session_result.scalar() or 0
                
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
                    "agent_status_counts": agent_status_counts,
                    "agent_type_counts": agent_type_counts,
                    "active_sessions": active_sessions,
                    "task_stats": task_stats
                }
                
        except Exception as e:
            self.logger.error(f"Error getting agent stats: {e}")
            raise
    
    # Private helper methods
    
    async def _find_suitable_agents(self, task: AgentTask) -> List[Agent]:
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
    
    async def _select_best_agent(self, agents: List[Agent]) -> Optional[Agent]:
        """Select the best agent from a list of suitable agents."""
        if not agents:
            return None
        
        # Simple selection: prefer agents with recent heartbeats
        agents.sort(key=lambda a: a.last_heartbeat or datetime.min, reverse=True)
        return agents[0]
    
    async def _update_agent_status(self, agent_id: UUID, status: AgentStatus) -> bool:
        """Update an agent's status."""
        try:
            async with AsyncSessionLocal() as session:
                await session.execute(
                    update(Agent)
                    .where(Agent.id == agent_id)
                    .values(
                        status=status,
                        updated_at=datetime.utcnow()
                    )
                )
                await session.commit()
                
                # Update cache
                await self._remove_agent_from_cache(agent_id)
                
                return True
                
        except Exception as e:
            self.logger.error(f"Error updating agent status: {e}")
            return False
    
    async def _increment_session_tasks(self, agent_id: UUID, completed: bool) -> bool:
        """Increment task counts for the agent's active session."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(AgentSession).where(
                        and_(
                            AgentSession.agent_id == agent_id,
                            AgentSession.is_active == True
                        )
                    )
                )
                agent_session = result.scalar_one_or_none()
                
                if agent_session:
                    if completed:
                        current_count = int(agent_session.tasks_completed or "0")
                        agent_session.tasks_completed = str(current_count + 1)
                    else:
                        current_count = int(agent_session.tasks_failed or "0")
                        agent_session.tasks_failed = str(current_count + 1)
                    
                    await session.commit()
                    return True
                
                return False
                
        except Exception as e:
            self.logger.error(f"Error incrementing session tasks: {e}")
            return False
    
    async def _cache_agent(self, agent: Agent):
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
    
    def _serialize_agent(self, agent: Agent) -> Dict[str, Any]:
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
            "metadata": agent.meta_data or {},
            "last_heartbeat": agent.last_heartbeat.isoformat() if agent.last_heartbeat else None,
            "error_count": agent.error_count,
            "created_at": agent.created_at.isoformat() if agent.created_at else None,
            "updated_at": agent.updated_at.isoformat() if agent.updated_at else None
        }
    
    def _deserialize_agent(self, data: Dict[str, Any]) -> Agent:
        """Deserialize an agent from cache data."""
        # Note: This creates a detached object, not connected to any session
        agent = Agent()
        agent.id = UUID(data["id"])
        agent.name = data["name"]
        agent.agent_type = AgentType(data["agent_type"]) if data["agent_type"] else None
        agent.status = AgentStatus(data["status"]) if data["status"] else None
        agent.capabilities = data["capabilities"]
        agent.configuration = data["configuration"]
        agent.host = data["host"]
        agent.port = data["port"]
        agent.grpc_endpoint = data["grpc_endpoint"]
        agent.description = data["description"]
        agent.version = data["version"]
        agent.meta_data = data["metadata"]
        agent.last_heartbeat = datetime.fromisoformat(data["last_heartbeat"]) if data["last_heartbeat"] else None
        agent.error_count = data["error_count"]
        agent.created_at = datetime.fromisoformat(data["created_at"]) if data["created_at"] else None
        agent.updated_at = datetime.fromisoformat(data["updated_at"]) if data["updated_at"] else None
        return agent


# Global agent service instance
agent_service = AgentService()