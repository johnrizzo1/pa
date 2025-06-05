"""
Standalone MCP (Model Context Protocol) integration server.
No database dependencies - uses cache and in-memory storage only.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any, List, Optional

import structlog
import uvicorn
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.core.cache import cache_service
from backend.agents.service_simple import simple_agent_service
from backend.mcp.service import mcp_service
from backend.mcp.models import MCPServerConfig, MCPTransportType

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
    logger.info("Starting AI Assistant with MCP Integration (Standalone)...")
    
    try:
        # Initialize cache
        await cache_service.initialize()
        logger.info("Cache service initialized")
        
        # Set up demo MCP servers
        await setup_demo_mcp_servers()
        
        logger.info("AI Assistant with MCP Integration started successfully")
        
        yield
        
    except Exception as e:
        logger.error("Failed to start application", error=str(e))
        raise
    finally:
        # Shutdown
        logger.info("Shutting down AI Assistant...")
        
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
        
        logger.info("AI Assistant shutdown complete")


# Create FastAPI app
app = FastAPI(
    title="AI Assistant with MCP Integration (Standalone)",
    description="Agent coordination, task management, and MCP server integration without database dependencies",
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

# Import standalone routes
from backend.api.routes.tools import router as tools_router


# Include API routes (standalone versions)
app.include_router(tools_router, prefix="/api/v1/tools", tags=["mcp-tools"])


@app.get("/")
async def root():
    """Root endpoint with system information."""
    return {
        "message": "AI Assistant with MCP Integration (Standalone)",
        "version": settings.VERSION,
        "status": "running",
        "mode": "mcp_standalone",
        "features": [
            "agent_system",
            "mcp_integration",
            "tool_execution",
            "resource_access",
            "caching",
            "task_coordination"
        ],
        "capabilities": [
            "Multi-transport MCP support (STDIO, SSE)",
            "Dynamic tool discovery and execution",
            "Resource management and access",
            "Agent-MCP integration",
            "Tool execution tracking",
            "Server lifecycle management"
        ],
        "notes": [
            "Standalone mode without database dependencies",
            "Uses cache and in-memory storage only",
            "Full MCP protocol compliance",
            "Agent coordination capabilities"
        ]
    }


@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    from datetime import datetime
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "service": "ai-assistant-mcp-standalone"
    }


@app.get("/api/v1/status")
async def get_status():
    """Get detailed system status."""
    try:
        # Get cache stats
        cache_stats = await cache_service.get_stats()
        
        # Get agent stats
        agent_stats = await simple_agent_service.get_agent_stats()
        
        # Get MCP stats
        mcp_stats = await mcp_service.get_server_stats()
        
        from datetime import datetime
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "ai-assistant-mcp-standalone",
            "version": settings.VERSION,
            "mode": "mcp_standalone",
            "cache": cache_stats,
            "agents": agent_stats,
            "mcp": mcp_stats,
            "features": {
                "agent_system": True,
                "mcp_integration": True,
                "tool_execution": True,
                "resource_access": True,
                "caching": True,
                "task_coordination": True,
                "database_persistence": False  # Using cache-based storage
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


@app.get("/api/v1/capabilities")
async def get_capabilities():
    """Get system capabilities and available tools/resources."""
    try:
        # Get available tools
        tools = await mcp_service.list_tools()
        
        # Get available resources
        resources = await mcp_service.list_resources()
        
        # Get connected servers
        servers = await mcp_service.list_servers()
        connected_servers = [s for s in servers if s.status.value == "connected"]
        
        # Get agents
        agents = await simple_agent_service.list_agents()
        
        return {
            "system_capabilities": {
                "agent_coordination": True,
                "mcp_integration": True,
                "tool_execution": True,
                "resource_access": True,
                "multi_transport": True,
                "dynamic_discovery": True
            },
            "statistics": {
                "total_agents": len(agents),
                "active_agents": len([a for a in agents if a.status.value == "active"]),
                "total_servers": len(servers),
                "connected_servers": len(connected_servers),
                "available_tools": len(tools),
                "available_resources": len(resources)
            },
            "transport_types": [t.value for t in MCPTransportType],
            "agent_types": list(set(a.agent_type.value for a in agents)),
            "server_capabilities": [
                {
                    "server_id": server.id,
                    "name": server.name,
                    "status": server.status.value,
                    "transport": server.transport_type.value,
                    "tools_count": len(server.tools),
                    "resources_count": len(server.resources),
                    "capabilities": server.capabilities
                }
                for server in connected_servers
            ]
        }
        
    except Exception as e:
        logger.error("Error getting capabilities", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get system capabilities"
        )


@app.post("/api/v1/execute-workflow")
async def execute_workflow(workflow_request: Dict[str, Any]):
    """Execute a complex workflow involving agents and MCP tools."""
    try:
        workflow_id = workflow_request.get("workflow_id", "default")
        steps = workflow_request.get("steps", [])
        
        logger.info("Starting workflow execution", workflow_id=workflow_id, steps_count=len(steps))
        
        results = []
        
        for i, step in enumerate(steps):
            step_type = step.get("type")
            step_id = f"{workflow_id}_step_{i}"
            
            try:
                if step_type == "agent_task":
                    # Execute agent task
                    from backend.agents.service_simple import AgentTask
                    from backend.agents.enums import TaskPriority
                    from uuid import uuid4
                    
                    task = AgentTask(
                        task_id=step_id,
                        task_type=step.get("task_type", "general"),
                        payload=step.get("payload", {}),
                        priority=TaskPriority(step.get("priority", "normal")),
                        required_capabilities=step.get("required_capabilities", [])
                    )
                    
                    agent_id = await simple_agent_service.assign_task(task)
                    if agent_id:
                        result = {
                            "step_id": step_id,
                            "type": "agent_task",
                            "status": "assigned",
                            "agent_id": str(agent_id),
                            "task_id": task.task_id
                        }
                    else:
                        result = {
                            "step_id": step_id,
                            "type": "agent_task",
                            "status": "failed",
                            "error": "No suitable agent available"
                        }
                
                elif step_type == "mcp_tool":
                    # Execute MCP tool
                    tool_id = step.get("tool_id")
                    arguments = step.get("arguments", {})
                    
                    execution = await mcp_service.execute_tool(
                        tool_id=tool_id,
                        arguments=arguments,
                        metadata={"workflow_id": workflow_id, "step_id": step_id}
                    )
                    
                    result = {
                        "step_id": step_id,
                        "type": "mcp_tool",
                        "status": execution.status,
                        "execution_id": execution.execution_id,
                        "output": execution.output_data
                    }
                
                elif step_type == "mcp_resource":
                    # Access MCP resource
                    uri = step.get("uri")
                    
                    resource_data = await mcp_service.access_resource(
                        uri=uri,
                        metadata={"workflow_id": workflow_id, "step_id": step_id}
                    )
                    
                    result = {
                        "step_id": step_id,
                        "type": "mcp_resource",
                        "status": "completed",
                        "data": resource_data
                    }
                
                else:
                    result = {
                        "step_id": step_id,
                        "type": step_type,
                        "status": "skipped",
                        "error": f"Unknown step type: {step_type}"
                    }
                
                results.append(result)
                logger.info("Workflow step completed", step_id=step_id, status=result.get("status"))
                
            except Exception as e:
                error_result = {
                    "step_id": step_id,
                    "type": step_type,
                    "status": "error",
                    "error": str(e)
                }
                results.append(error_result)
                logger.error("Workflow step failed", step_id=step_id, error=str(e))
        
        logger.info("Workflow execution completed", workflow_id=workflow_id, total_steps=len(results))
        
        return {
            "workflow_id": workflow_id,
            "status": "completed",
            "total_steps": len(steps),
            "successful_steps": len([r for r in results if r.get("status") not in ["failed", "error"]]),
            "failed_steps": len([r for r in results if r.get("status") in ["failed", "error"]]),
            "results": results
        }
        
    except Exception as e:
        logger.error("Error executing workflow", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to execute workflow"
        )


# Agent endpoints (simplified, no database)
@app.get("/api/v1/agents")
async def list_agents():
    """List all registered agents."""
    try:
        agents = await simple_agent_service.list_agents()
        return [agent.to_dict() for agent in agents]
    except Exception as e:
        logger.error("Error listing agents", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list agents"
        )


@app.get("/api/v1/agents/stats")
async def get_agent_stats():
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
        "main_mcp_standalone:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )