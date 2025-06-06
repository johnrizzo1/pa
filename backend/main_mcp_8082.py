"""
MCP (Model Context Protocol) service on port 8082.
Provides multi-agent coordination and tool execution workflows.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, List, Optional
from uuid import UUID, uuid4
from datetime import datetime

import structlog
import uvicorn
from fastapi import FastAPI, HTTPException, status, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.core.config import settings
from backend.core.cache import cache_service
from backend.mcp.service import mcp_service
from backend.mcp.models import (
    MCPServerConfig, MCPTransportType, MCPServerStatus,
    MCPServerCreateRequest, MCPToolExecuteRequest, MCPResourceAccessRequest
)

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


# Task and Agent Coordination Models
class TaskStatus(str):
    """Task status enumeration."""
    PENDING = "pending"
    ASSIGNED = "assigned"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class AgentTask(BaseModel):
    """Agent task model for coordination."""
    task_id: str = Field(default_factory=lambda: str(uuid4()))
    task_type: str = Field(..., description="Type of task")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Task payload")
    priority: str = Field(default="normal", description="Task priority")
    required_capabilities: List[str] = Field(default_factory=list, description="Required agent capabilities")
    assigned_agent_id: Optional[UUID] = Field(None, description="Assigned agent ID")
    status: str = Field(default=TaskStatus.PENDING, description="Task status")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class TaskCreateRequest(BaseModel):
    """Request model for creating tasks."""
    task_type: str = Field(..., description="Type of task")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Task payload")
    priority: str = Field(default="normal", description="Task priority")
    required_capabilities: List[str] = Field(default_factory=list, description="Required capabilities")
    preferred_agent_id: Optional[UUID] = Field(None, description="Preferred agent ID")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Task metadata")


class WorkflowStep(BaseModel):
    """Workflow step model."""
    step_id: str = Field(..., description="Step identifier")
    step_type: str = Field(..., description="Type of step (agent_task, mcp_tool, mcp_resource)")
    depends_on: List[str] = Field(default_factory=list, description="Dependencies on other steps")
    config: Dict[str, Any] = Field(default_factory=dict, description="Step configuration")
    timeout: Optional[int] = Field(None, description="Step timeout in seconds")


class WorkflowRequest(BaseModel):
    """Workflow execution request."""
    workflow_id: str = Field(default_factory=lambda: str(uuid4()))
    name: str = Field(..., description="Workflow name")
    description: Optional[str] = Field(None, description="Workflow description")
    steps: List[WorkflowStep] = Field(..., description="Workflow steps")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Workflow metadata")


# In-memory storage for tasks and workflows
tasks_storage: Dict[str, AgentTask] = {}
workflows_storage: Dict[str, Dict[str, Any]] = {}


async def setup_demo_mcp_servers():
    """Set up demo MCP servers for testing."""
    try:
        # Demo STDIO server (mock)
        demo_stdio_config = MCPServerConfig(
            command=["python", "-c", "print('Demo MCP Server')"],
            timeout=10
        )
        
        await mcp_service.register_server(
            name="Demo STDIO Server",
            description="A demo MCP server using STDIO transport",
            transport_type=MCPTransportType.STDIO,
            config=demo_stdio_config,
            metadata={"demo": True, "type": "stdio"}
        )
        
        # Demo SSE server (mock)
        demo_sse_config = MCPServerConfig(
            url="http://localhost:3001",
            timeout=10
        )
        
        await mcp_service.register_server(
            name="Demo SSE Server",
            description="A demo MCP server using SSE transport",
            transport_type=MCPTransportType.SSE,
            config=demo_sse_config,
            metadata={"demo": True, "type": "sse"}
        )
        
        logger.info("Demo MCP servers registered successfully")
        
    except Exception as e:
        logger.warning("Failed to set up demo MCP servers", error=str(e))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting MCP Service on port 8082...")
    
    try:
        # Initialize cache
        await cache_service.initialize()
        logger.info("Cache service initialized")
        
        # Set up demo MCP servers
        await setup_demo_mcp_servers()
        
        logger.info("MCP Service started successfully on port 8082")
        
        yield
        
    except Exception as e:
        logger.error("Failed to start MCP service", error=str(e))
        raise
    finally:
        # Shutdown
        logger.info("Shutting down MCP Service...")
        
        # Disconnect all MCP servers
        try:
            servers = await mcp_service.list_servers()
            for server in servers:
                await mcp_service.disconnect_server(server.id)
            logger.info("All MCP servers disconnected")
        except Exception as e:
            logger.warning("Error disconnecting MCP servers", error=str(e))
        
        # Close services
        await cache_service.close()
        
        logger.info("MCP Service shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="MCP Service - Multi-Agent Coordination & Tool Execution",
    description="MCP service for orchestrating tools and agents with advanced multi-agent workflows",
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
    """Root endpoint with service information."""
    return {
        "message": "MCP Service - Multi-Agent Coordination & Tool Execution",
        "version": settings.VERSION,
        "status": "running",
        "port": 8082,
        "features": [
            "multi_agent_coordination",
            "tool_execution_workflows",
            "dynamic_tool_discovery",
            "task_queue_management",
            "workflow_orchestration",
            "resilience_monitoring"
        ],
        "capabilities": [
            "Multi-transport MCP support (STDIO, SSE)",
            "UUID-based tool and task identifiers",
            "Synchronous and asynchronous tool execution",
            "Agent task distribution and coordination",
            "Task queue and scheduling mechanisms",
            "Dynamic tool registration and discovery",
            "Health monitoring and logging"
        ]
    }


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    try:
        # Check cache service
        cache_stats = await cache_service.get_stats()
        
        # Check MCP service
        mcp_stats = await mcp_service.get_server_stats()
        
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "mcp-service-8082",
            "version": settings.VERSION,
            "dependencies": {
                "cache_service": "healthy" if cache_stats else "unavailable",
                "mcp_servers": mcp_stats.get("total_servers", 0),
                "connected_servers": len([s for s in await mcp_service.list_servers() if s.status == MCPServerStatus.CONNECTED])
            },
            "metrics": {
                "total_tasks": len(tasks_storage),
                "active_workflows": len(workflows_storage),
                "cache_stats": cache_stats,
                "mcp_stats": mcp_stats
            }
        }
        
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        return {
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "mcp-service-8082",
            "error": str(e)
        }


# MCP Server Management Endpoints
@app.get("/api/v1/mcp/servers")
async def list_mcp_servers(
    status_filter: Optional[MCPServerStatus] = Query(None, description="Filter by server status")
):
    """List all MCP servers."""
    try:
        servers = await mcp_service.list_servers(status=status_filter)
        return {
            "servers": [server.to_dict() for server in servers],
            "total": len(servers)
        }
    except Exception as e:
        logger.error("Error listing MCP servers", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list MCP servers"
        )


@app.post("/api/v1/mcp/servers")
async def register_mcp_server(request: MCPServerCreateRequest):
    """Register a new MCP server."""
    try:
        config = MCPServerConfig(
            command=request.command,
            args=request.args,
            env=request.env,
            url=request.url,
            headers=request.headers,
            timeout=request.timeout,
            retry_attempts=request.retry_attempts,
            retry_delay=request.retry_delay
        )
        
        server = await mcp_service.register_server(
            name=request.name,
            description=request.description,
            transport_type=request.transport_type,
            config=config,
            metadata=request.metadata
        )
        
        return {
            "message": "MCP server registered successfully",
            "server": server.to_dict()
        }
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Error registering MCP server", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register MCP server"
        )


@app.get("/api/v1/mcp/servers/{server_id}")
async def get_mcp_server(server_id: str):
    """Get details about a specific MCP server."""
    try:
        server = await mcp_service.get_server(server_id)
        if not server:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Server {server_id} not found"
            )
        return server.to_dict()
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting MCP server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get MCP server"
        )


@app.post("/api/v1/mcp/servers/{server_id}/connect")
async def connect_mcp_server(server_id: str):
    """Connect to an MCP server."""
    try:
        success = await mcp_service.connect_server(server_id)
        if success:
            return {
                "server_id": server_id,
                "status": "connected",
                "message": "Server connected successfully"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to connect to server"
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Error connecting MCP server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to connect MCP server"
        )


@app.delete("/api/v1/mcp/servers/{server_id}")
async def unregister_mcp_server(server_id: str):
    """Unregister an MCP server."""
    try:
        success = await mcp_service.unregister_server(server_id)
        if success:
            return {
                "server_id": server_id,
                "message": "Server unregistered successfully"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Server {server_id} not found"
            )
    except Exception as e:
        logger.error("Error unregistering MCP server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to unregister MCP server"
        )


# Tool Management Endpoints
@app.get("/api/v1/mcp/tools")
async def list_tools(
    server_id: Optional[str] = Query(None, description="Filter by server ID")
):
    """List all available MCP tools."""
    try:
        tools = await mcp_service.list_tools(server_id=server_id)
        return {
            "tools": [tool.to_dict() for tool in tools],
            "total": len(tools)
        }
    except Exception as e:
        logger.error("Error listing tools", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list tools"
        )

@app.get("/api/v1/mcp/tools/executions")
async def list_tool_executions(
    tool_id: Optional[str] = Query(None, description="Filter by tool ID"),
    agent_id: Optional[UUID] = Query(None, description="Filter by agent ID"),
    status_filter: Optional[str] = Query(None, description="Filter by execution status")
):
    """List tool executions with optional filtering."""
    try:
        executions = await mcp_service.list_executions(
            tool_id=tool_id,
            agent_id=agent_id,
            status=status_filter
        )
        return {
            "executions": [execution.to_dict() for execution in executions],
            "total": len(executions)
        }
    except Exception as e:
        logger.error("Error listing tool executions", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list tool executions"
        )


@app.get("/api/v1/mcp/tools/executions/{execution_id}")
async def get_tool_execution(execution_id: str):
    """Get a specific tool execution."""
    try:
        execution = await mcp_service.get_execution(execution_id)
        if not execution:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Execution {execution_id} not found"
            )
        return execution.to_dict()
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting tool execution", execution_id=execution_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get tool execution"
        )


@app.get("/api/v1/mcp/tools/{tool_id}")
async def get_tool(tool_id: str):
    """Get details about a specific tool."""
    try:
        tool = await mcp_service.get_tool(tool_id)
        if not tool:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Tool {tool_id} not found"
            )
        return tool.to_dict()
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting tool", tool_id=tool_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get tool"
        )


@app.post("/api/v1/mcp/tools/{tool_id}/execute")
async def execute_tool(
    tool_id: str,
    request: MCPToolExecuteRequest
):
    """Execute a specific MCP tool."""
    try:
        execution = await mcp_service.execute_tool(
            tool_id=tool_id,
            arguments=request.tool_input,
            agent_id=request.agent_id,
            metadata=request.metadata
        )
        
        return execution.to_dict()
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Error executing tool", tool_id=tool_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute tool"
        )


# Task Management Endpoints
@app.post("/api/v1/mcp/tasks")
async def create_task(request: TaskCreateRequest):
    """Create a new task for agent coordination."""
    try:
        task = AgentTask(
            task_type=request.task_type,
            payload=request.payload,
            priority=request.priority,
            required_capabilities=request.required_capabilities,
            metadata=request.metadata
        )
        
        # Store task
        tasks_storage[task.task_id] = task
        
        # Try to assign to preferred agent or find suitable agent
        # This would integrate with the agents service on port 8081
        if request.preferred_agent_id:
            task.assigned_agent_id = request.preferred_agent_id
            task.status = TaskStatus.ASSIGNED
        
        logger.info("Task created", task_id=task.task_id, task_type=task.task_type)
        
        return {
            "message": "Task created successfully",
            "task": {
                "task_id": task.task_id,
                "task_type": task.task_type,
                "status": task.status,
                "priority": task.priority,
                "assigned_agent_id": str(task.assigned_agent_id) if task.assigned_agent_id else None,
                "created_at": task.created_at.isoformat()
            }
        }
        
    except Exception as e:
        logger.error("Error creating task", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create task"
        )


@app.get("/api/v1/mcp/tasks")
async def list_tasks(
    status_filter: Optional[str] = Query(None, description="Filter by task status"),
    task_type: Optional[str] = Query(None, description="Filter by task type"),
    agent_id: Optional[UUID] = Query(None, description="Filter by assigned agent ID")
):
    """List all tasks with optional filtering."""
    try:
        tasks = list(tasks_storage.values())
        
        # Apply filters
        if status_filter:
            tasks = [t for t in tasks if t.status == status_filter]
        if task_type:
            tasks = [t for t in tasks if t.task_type == task_type]
        if agent_id:
            tasks = [t for t in tasks if t.assigned_agent_id == agent_id]
        
        # Sort by creation time (newest first)
        tasks.sort(key=lambda t: t.created_at, reverse=True)
        
        return {
            "tasks": [
                {
                    "task_id": task.task_id,
                    "task_type": task.task_type,
                    "status": task.status,
                    "priority": task.priority,
                    "assigned_agent_id": str(task.assigned_agent_id) if task.assigned_agent_id else None,
                    "created_at": task.created_at.isoformat(),
                    "started_at": task.started_at.isoformat() if task.started_at else None,
                    "completed_at": task.completed_at.isoformat() if task.completed_at else None
                }
                for task in tasks
            ],
            "total": len(tasks)
        }
        
    except Exception as e:
        logger.error("Error listing tasks", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list tasks"
        )


@app.get("/api/v1/mcp/task/status/{task_id}")
async def get_task_status(task_id: str):
    """Get task status and progress."""
    try:
        task = tasks_storage.get(task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task {task_id} not found"
            )
        
        return {
            "task_id": task.task_id,
            "task_type": task.task_type,
            "status": task.status,
            "priority": task.priority,
            "assigned_agent_id": str(task.assigned_agent_id) if task.assigned_agent_id else None,
            "created_at": task.created_at.isoformat(),
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
            "result": task.result,
            "error": task.error,
            "metadata": task.metadata
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting task status", task_id=task_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get task status"
        )


@app.put("/api/v1/mcp/tasks/{task_id}/status")
async def update_task_status(
    task_id: str,
    status_update: Dict[str, Any] = Body(...)
):
    """Update task status (used by agents)."""
    try:
        task = tasks_storage.get(task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task {task_id} not found"
            )
        
        # Update task fields
        if "status" in status_update:
            task.status = status_update["status"]
            
        if "result" in status_update:
            task.result = status_update["result"]
            
        if "error" in status_update:
            task.error = status_update["error"]
            
        if task.status == TaskStatus.RUNNING and not task.started_at:
            task.started_at = datetime.utcnow()
            
        if task.status in [TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]:
            task.completed_at = datetime.utcnow()
        
        logger.info("Task status updated", task_id=task_id, status=task.status)
        
        return {
            "message": "Task status updated successfully",
            "task_id": task_id,
            "status": task.status
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error updating task status", task_id=task_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update task status"
        )


# Workflow Management Endpoints
@app.post("/api/v1/mcp/workflows")
async def create_workflow(request: WorkflowRequest):
    """Create and execute a workflow."""
    try:
        workflow_id = request.workflow_id
        
        workflow_data = {
            "workflow_id": workflow_id,
            "name": request.name,
            "description": request.description,
            "steps": [step.dict() for step in request.steps],
            "metadata": request.metadata,
            "status": "created",
            "created_at": datetime.utcnow().isoformat(),
            "step_results": {},
            "current_step": 0
        }
        
        workflows_storage[workflow_id] = workflow_data
        
        logger.info("Workflow created", workflow_id=workflow_id, steps_count=len(request.steps))
        
        return {
            "message": "Workflow created successfully",
            "workflow_id": workflow_id,
            "status": "created",
            "total_steps": len(request.steps)
        }
        
    except Exception as e:
        logger.error("Error creating workflow", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create workflow"
        )


@app.get("/api/v1/mcp/workflows")
async def list_workflows():
    """List all workflows."""
    try:
        workflows = list(workflows_storage.values())
        workflows.sort(key=lambda w: w["created_at"], reverse=True)
        
        return {
            "workflows": workflows,
            "total": len(workflows)
        }
        
    except Exception as e:
        logger.error("Error listing workflows", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list workflows"
        )


@app.get("/api/v1/mcp/workflows/{workflow_id}")
async def get_workflow(workflow_id: str):
    """Get workflow details."""
    try:
        workflow = workflows_storage.get(workflow_id)
        if not workflow:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Workflow {workflow_id} not found"
            )
        
        return workflow
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Error getting workflow", workflow_id=workflow_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get workflow"
        )


@app.get("/api/v1/mcp/stats")
async def get_mcp_stats():
    """Get MCP service statistics."""
    try:
        mcp_stats = await mcp_service.get_server_stats()
        
        # Task statistics
        task_stats = {
            "total_tasks": len(tasks_storage),
            "pending_tasks": len([t for t in tasks_storage.values() if t.status == TaskStatus.PENDING]),
            "running_tasks": len([t for t in tasks_storage.values() if t.status == TaskStatus.RUNNING]),
            "completed_tasks": len([t for t in tasks_storage.values() if t.status == TaskStatus.COMPLETED]),
            "failed_tasks": len([t for t in tasks_storage.values() if t.status == TaskStatus.FAILED])
        }
        
        # Workflow statistics
        workflow_stats = {
            "total_workflows": len(workflows_storage),
            "active_workflows": len([w for w in workflows_storage.values() if w["status"] == "running"]),
            "completed_workflows": len([w for w in workflows_storage.values() if w["status"] == "completed"])
        }
        
        return {
            "service": "mcp-service-8082",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "mcp_servers": mcp_stats,
            "tasks": task_stats,
            "workflows": workflow_stats
        }
        
    except Exception as e:
        logger.error("Error getting MCP stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get MCP statistics"
        )


if __name__ == "__main__":
    uvicorn.run(
        "main_mcp_8082:app",
        host=settings.HOST,
        port=8082,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )