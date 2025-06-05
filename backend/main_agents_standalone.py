"""
Standalone agent system demonstration (no database dependencies).
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, List, Optional
from uuid import UUID

import structlog
import uvicorn
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.core.config import settings
from backend.core.cache import cache_service
from backend.agents.service_simple import simple_agent_service, AgentTask
from backend.agents.enums import AgentType, AgentStatus, TaskPriority

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Configure structlog
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


# Pydantic models for API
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting AI Assistant Agent System (Standalone)...")
    
    try:
        # Initialize cache
        await cache_service.initialize()
        logger.info("Cache service initialized")
        
        logger.info("AI Assistant Agent System started successfully")
        
        yield
        
    except Exception as e:
        logger.error("Failed to start application", error=str(e))
        raise
    finally:
        # Shutdown
        logger.info("Shutting down AI Assistant...")
        
        # Close services
        await cache_service.close()
        
        logger.info("AI Assistant shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="AI Assistant Agent System (Standalone)",
    description="Agent coordination and task management system",
    version=settings.VERSION,
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint with system information."""
    return {
        "message": "AI Assistant Agent System (Standalone)",
        "version": settings.VERSION,
        "status": "running",
        "mode": "standalone",
        "features": [
            "agent_system", 
            "caching",
            "task_coordination",
            "agent_lifecycle"
        ],
        "notes": [
            "Standalone agent system without database dependencies",
            "Agent persistence limited to cache and in-memory storage",
            "Demonstrates full agent coordination capabilities"
        ]
    }


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    from datetime import datetime
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "service": "agent-system-standalone"
    }


@app.get("/api/v1/status")
async def get_status():
    """Get detailed system status."""
    try:
        # Get cache stats
        cache_stats = await cache_service.get_stats()
        
        # Get agent stats
        agent_stats = await simple_agent_service.get_agent_stats()
        
        from datetime import datetime
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "agent-system-standalone",
            "version": settings.VERSION,
            "mode": "standalone",
            "cache": cache_stats,
            "agents": agent_stats,
            "features": {
                "agent_system": True,
                "caching": True,
                "task_coordination": True,
                "agent_lifecycle": True,
                "database_persistence": False
            }
        }
        
    except Exception as e:
        logger.error("Error getting system status", error=str(e))
        from datetime import datetime
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }


# Agent endpoints
@app.get("/api/v1/agents")
async def list_agents(
    status: Optional[AgentStatus] = None,
    agent_type: Optional[AgentType] = None
) -> List[Dict[str, Any]]:
    """List all registered agents."""
    try:
        agents = await simple_agent_service.list_agents(status=status, agent_type=agent_type)
        return [agent.to_dict() for agent in agents]
    except Exception as e:
        logger.error("Error listing agents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list agents"
        )


@app.post("/api/v1/agents")
async def register_agent(agent_data: AgentRegistrationRequest) -> Dict[str, Any]:
    """Register a new agent."""
    try:
        agent = await simple_agent_service.register_agent(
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


@app.get("/api/v1/agents/{agent_id}")
async def get_agent(agent_id: UUID) -> Dict[str, Any]:
    """Get agent details by ID."""
    try:
        agent = await simple_agent_service.get_agent(agent_id)
        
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


@app.delete("/api/v1/agents/{agent_id}")
async def unregister_agent(agent_id: UUID) -> Dict[str, Any]:
    """Unregister an agent."""
    try:
        success = await simple_agent_service.unregister_agent(agent_id)
        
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


@app.post("/api/v1/agents/{agent_id}/heartbeat")
async def agent_heartbeat(agent_id: UUID, heartbeat_data: HeartbeatRequest) -> Dict[str, Any]:
    """Receive agent heartbeat."""
    try:
        success = await simple_agent_service.update_agent_heartbeat(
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


@app.post("/api/v1/agents/tasks")
async def assign_task(
    task_data: TaskRequest,
    preferred_agent_id: Optional[UUID] = None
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
        
        assigned_agent_id = await simple_agent_service.assign_task(task, preferred_agent_id)
        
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


@app.post("/api/v1/agents/tasks/{task_id}/complete")
async def complete_task(
    task_id: str,
    agent_id: UUID,
    completion_data: TaskCompletionRequest
) -> Dict[str, Any]:
    """Mark a task as completed."""
    try:
        success = await simple_agent_service.complete_task(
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


@app.get("/api/v1/agents/tasks/{task_id}")
async def get_task_status(task_id: str) -> Dict[str, Any]:
    """Get task status."""
    try:
        task = await simple_agent_service.get_task_status(task_id)
        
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


@app.get("/api/v1/stats")
async def get_agent_stats() -> Dict[str, Any]:
    """Get agent system statistics."""
    try:
        stats = await simple_agent_service.get_agent_stats()
        return stats
        
    except Exception as e:
        logger.error("Error getting agent stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get agent statistics"
        )


if __name__ == "__main__":
    uvicorn.run(
        "main_agents_standalone:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )