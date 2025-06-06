"""
Agent management endpoints.
"""
from typing import List, Dict, Any, Optional
from uuid import UUID
from datetime import datetime

import structlog
import httpx
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.core.config import settings
from backend.agents.service import agent_service, AgentTask, TaskPriority
from backend.agents.models import AgentType, AgentStatus

logger = structlog.get_logger(__name__)
router = APIRouter()


class AgentRegistrationRequest(BaseModel):
    """Agent registration request model."""
    name: str
    agent_type: AgentType
    capabilities: List[str]
    configuration: Optional[Dict[str, Any]] = None
    host: Optional[str] = None
    port: Optional[str] = None
    grpc_endpoint: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class HeartbeatRequest(BaseModel):
    """Agent heartbeat request model."""
    status: Optional[AgentStatus] = None
    metadata: Optional[Dict[str, Any]] = None


class TaskRequest(BaseModel):
    """Task assignment request model."""
    task_type: str
    payload: Dict[str, Any]
    priority: TaskPriority = TaskPriority.NORMAL
    required_capabilities: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None


class TaskCompletionRequest(BaseModel):
    """Task completion request model."""
    result: Dict[str, Any]


class TaskFailureRequest(BaseModel):
    """Task failure request model."""
    error: str


@router.get("/")
async def list_agents(
    status: Optional[AgentStatus] = None,
    agent_type: Optional[AgentType] = None,
    db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    """List all registered agents."""
    try:
        agents = await agent_service.list_agents(status=status, agent_type=agent_type)
        return [agent.to_dict() for agent in agents]
    except Exception as e:
        logger.error("Error listing agents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list agents"
        )


@router.post("/")
async def register_agent(
    agent_data: AgentRegistrationRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Register a new agent."""
    try:
        agent = await agent_service.register_agent(
            name=agent_data.name,
            agent_type=agent_data.agent_type,
            capabilities=agent_data.capabilities,
            configuration=agent_data.configuration,
            host=agent_data.host,
            port=agent_data.port,
            grpc_endpoint=agent_data.grpc_endpoint,
            description=agent_data.description,
            version=agent_data.version,
            metadata=agent_data.metadata
        )
        
        logger.info("Agent registered successfully", agent_id=str(agent.id), name=agent.name)
        
        return {
            "message": "Agent registered successfully",
            "agent": agent.to_dict()
        }
        
    except Exception as e:
        logger.error("Error registering agent", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register agent"
        )


@router.get("/{agent_id}")
async def get_agent(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get agent details by ID."""
    try:
        agent = await agent_service.get_agent(agent_id)
        
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
        
        return agent.to_dict()
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error retrieving agent", agent_id=str(agent_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve agent"
        )


@router.delete("/{agent_id}")
async def unregister_agent(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Unregister an agent."""
    try:
        success = await agent_service.unregister_agent(agent_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
        
        logger.info("Agent unregistered successfully", agent_id=str(agent_id))
        
        return {
            "message": "Agent unregistered successfully",
            "agent_id": str(agent_id)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error unregistering agent", agent_id=str(agent_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to unregister agent"
        )


@router.post("/{agent_id}/heartbeat")
async def agent_heartbeat(
    agent_id: UUID,
    heartbeat_data: HeartbeatRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Receive agent heartbeat."""
    try:
        success = await agent_service.update_agent_heartbeat(
            agent_id=agent_id,
            status=heartbeat_data.status,
            metadata=heartbeat_data.metadata
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
        
        logger.debug("Agent heartbeat received", agent_id=str(agent_id))
        
        return {
            "status": "acknowledged",
            "agent_id": str(agent_id)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error processing heartbeat", agent_id=str(agent_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to process heartbeat"
        )


@router.post("/{agent_id}/sessions")
async def create_agent_session(
    agent_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Create a new agent session."""
    try:
        session = await agent_service.create_agent_session(agent_id)
        
        return {
            "message": "Session created successfully",
            "session": session.to_dict()
        }
        
    except Exception as e:
        logger.error("Error creating agent session", agent_id=str(agent_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create agent session"
        )


@router.delete("/sessions/{session_id}")
async def end_agent_session(
    session_id: UUID,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """End an agent session."""
    try:
        success = await agent_service.end_agent_session(session_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Session {session_id} not found"
            )
        
        return {
            "message": "Session ended successfully",
            "session_id": str(session_id)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error ending agent session", session_id=str(session_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to end agent session"
        )


@router.post("/tasks")
async def assign_task(
    task_data: TaskRequest,
    preferred_agent_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Assign a task to an agent."""
    try:
        from uuid import uuid4
        
        task = AgentTask(
            task_id=f"task_{uuid4().hex}",
            task_type=task_data.task_type,
            payload=task_data.payload,
            priority=task_data.priority,
            required_capabilities=task_data.required_capabilities,
            metadata=task_data.metadata
        )
        
        assigned_agent_id = await agent_service.assign_task(task, preferred_agent_id)
        
        if not assigned_agent_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No suitable agent available for task"
            )
        
        return {
            "message": "Task assigned successfully",
            "task_id": task.task_id,
            "assigned_agent_id": str(assigned_agent_id),
            "status": task.status.value
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error assigning task", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign task"
        )


@router.post("/tasks/{task_id}/complete")
async def complete_task(
    task_id: str,
    agent_id: UUID,
    completion_data: TaskCompletionRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Mark a task as completed."""
    try:
        success = await agent_service.complete_task(
            task_id=task_id,
            result=completion_data.result,
            agent_id=agent_id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Task not found or not assigned to this agent"
            )
        
        return {
            "message": "Task completed successfully",
            "task_id": task_id,
            "agent_id": str(agent_id)
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error completing task", task_id=task_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to complete task"
        )


@router.get("/tasks/{task_id}")
async def get_task_status(
    task_id: str,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get task status."""
    try:
        task = await agent_service.get_task_status(task_id)
        
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task {task_id} not found"
            )
        
        return {
            "task_id": task.task_id,
            "task_type": task.task_type,
            "status": task.status.value,
            "priority": task.priority.value,
            "assigned_agent_id": str(task.assigned_agent_id) if task.assigned_agent_id else None,
            "created_at": task.created_at.isoformat(),
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "result": task.result,
            "error": task.error
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting task status", task_id=task_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get task status"
        )


@router.get("/stats")
async def get_agent_stats(
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get agent system statistics."""
    try:
        stats = await agent_service.get_agent_stats()
        return stats
        
    except Exception as e:
        logger.error("Error getting agent stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get agent statistics"
        )


@router.post("/cleanup")
async def cleanup_stale_agents(
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Clean up stale agents."""
    try:
        cleaned_count = await agent_service.cleanup_stale_agents()
        
        return {
            "message": f"Cleaned up {cleaned_count} stale agents",
            "cleaned_count": cleaned_count
        }
        
    except Exception as e:
        logger.error("Error cleaning up stale agents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cleanup stale agents"
        )


class MemoryQueryRequest(BaseModel):
    """Memory query request model."""
    memory_type: Optional[str] = None
    session_id: Optional[str] = None
    tags: Optional[List[str]] = None
    limit: int = 50
    offset: int = 0
    min_importance: Optional[float] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None


@router.get("/{agent_id}/memories")
async def get_agent_memories(
    agent_id: UUID,
    memory_type: Optional[str] = Query(None, description="Filter by memory type"),
    session_id: Optional[str] = Query(None, description="Filter by session ID"),
    tags: Optional[str] = Query(None, description="Comma-separated tags to filter by"),
    limit: int = Query(50, ge=1, le=100, description="Maximum number of results"),
    offset: int = Query(0, ge=0, description="Offset for pagination"),
    min_importance: Optional[float] = Query(None, ge=0.0, le=1.0, description="Minimum importance score"),
    start_date: Optional[str] = Query(None, description="Start date filter (ISO format)"),
    end_date: Optional[str] = Query(None, description="End date filter (ISO format)"),
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Get memories associated with a specific agent by querying the memory service."""
    try:
        # Verify agent exists
        agent = await agent_service.get_agent(agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
        
        # Prepare query parameters for memory service
        params = {
            "agent_id": str(agent_id),
            "limit": limit,
            "offset": offset
        }
        
        if memory_type:
            params["memory_type"] = memory_type
        if session_id:
            params["session_id"] = session_id
        if min_importance is not None:
            params["min_importance"] = min_importance
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        if tags:
            params["tags"] = tags.split(",")
        
        # Query memory service (assuming it's running on port 8080)
        memory_service_url = f"http://localhost:8080/api/v1/memory/search"
        
        timeout = httpx.Timeout(30.0, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(
                    memory_service_url,
                    json=params,
                    headers={"Content-Type": "application/json"}
                )
                response.raise_for_status()
                memory_data = response.json()
                
                logger.info(
                    "Successfully queried memory service",
                    agent_id=str(agent_id),
                    results_count=memory_data.get("total", 0)
                )
                
                return {
                    "agent_id": str(agent_id),
                    "agent_name": agent.name,
                    "memories": memory_data.get("results", []),
                    "total": memory_data.get("total", 0),
                    "limit": limit,
                    "offset": offset,
                    "filters": {
                        "memory_type": memory_type,
                        "session_id": session_id,
                        "tags": tags.split(",") if tags else None,
                        "min_importance": min_importance,
                        "start_date": start_date,
                        "end_date": end_date
                    }
                }
                
            except httpx.TimeoutException:
                logger.error("Timeout querying memory service", agent_id=str(agent_id))
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="Memory service request timed out"
                )
            except httpx.ConnectError:
                logger.error("Failed to connect to memory service", agent_id=str(agent_id))
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Memory service is unavailable"
                )
            except httpx.HTTPStatusError as e:
                logger.error(
                    "Memory service returned error",
                    agent_id=str(agent_id),
                    status_code=e.response.status_code,
                    error=str(e)
                )
                if e.response.status_code == 404:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="No memories found for this agent"
                    )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Memory service error: {e.response.status_code}"
                    )
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error querying agent memories", agent_id=str(agent_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to query agent memories"
        )


@router.post("/{agent_id}/memories/search")
async def search_agent_memories(
    agent_id: UUID,
    query_request: MemoryQueryRequest,
    db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    """Search memories for a specific agent with advanced filtering."""
    try:
        # Verify agent exists
        agent = await agent_service.get_agent(agent_id)
        if not agent:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Agent {agent_id} not found"
            )
        
        # Prepare search payload
        search_payload = {
            "agent_id": str(agent_id),
            "memory_type": query_request.memory_type,
            "session_id": query_request.session_id,
            "tags": query_request.tags,
            "limit": query_request.limit,
            "offset": query_request.offset,
            "min_importance": query_request.min_importance
        }
        
        # Add date filters if provided
        if query_request.start_date:
            search_payload["start_date"] = query_request.start_date
        if query_request.end_date:
            search_payload["end_date"] = query_request.end_date
        
        # Query memory service
        memory_service_url = f"http://localhost:8080/api/v1/memory/search"
        
        timeout = httpx.Timeout(30.0, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                response = await client.post(
                    memory_service_url,
                    json=search_payload,
                    headers={"Content-Type": "application/json"}
                )
                response.raise_for_status()
                memory_data = response.json()
                
                logger.info(
                    "Successfully searched agent memories",
                    agent_id=str(agent_id),
                    results_count=memory_data.get("total", 0)
                )
                
                return {
                    "agent_id": str(agent_id),
                    "agent_name": agent.name,
                    "search_results": memory_data.get("results", []),
                    "total": memory_data.get("total", 0),
                    "limit": query_request.limit,
                    "offset": query_request.offset,
                    "search_criteria": search_payload
                }
                
            except httpx.TimeoutException:
                logger.error("Timeout searching agent memories", agent_id=str(agent_id))
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="Memory service search request timed out"
                )
            except httpx.ConnectError:
                logger.error("Failed to connect to memory service for search", agent_id=str(agent_id))
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Memory service is unavailable"
                )
            except httpx.HTTPStatusError as e:
                logger.error(
                    "Memory service search returned error",
                    agent_id=str(agent_id),
                    status_code=e.response.status_code,
                    error=str(e)
                )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Memory service search error: {e.response.status_code}"
                )
                    
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error searching agent memories", agent_id=str(agent_id), error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to search agent memories"
        )