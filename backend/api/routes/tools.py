"""
MCP tools management endpoints.
"""
from typing import List, Dict, Any, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, HTTPException, status

from backend.mcp.service import mcp_service
from backend.mcp.models import (
    MCPServerCreateRequest, MCPToolExecuteRequest, MCPResourceAccessRequest,
    MCPServerConfig, MCPTransportType, MCPServerStatus
)

logger = structlog.get_logger(__name__)
router = APIRouter()


@router.get("/")
async def list_tools(
    server_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """List all available MCP tools."""
    try:
        tools = await mcp_service.list_tools(server_id=server_id)
        return [tool.to_dict() for tool in tools]
    except Exception as e:
        logger.error("Error listing tools", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list tools"
        )


@router.get("/{tool_id}")
async def get_tool(tool_id: str) -> Dict[str, Any]:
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


@router.post("/{tool_id}/execute")
async def execute_tool(
    tool_id: str,
    request: MCPToolExecuteRequest
) -> Dict[str, Any]:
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


@router.get("/executions/")
async def list_executions(
    tool_id: Optional[str] = None,
    agent_id: Optional[UUID] = None,
    status_filter: Optional[str] = None
) -> List[Dict[str, Any]]:
    """List tool executions with optional filtering."""
    try:
        executions = await mcp_service.list_executions(
            tool_id=tool_id,
            agent_id=agent_id,
            status=status_filter
        )
        return [execution.to_dict() for execution in executions]
    except Exception as e:
        logger.error("Error listing executions", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list executions"
        )


@router.get("/executions/{execution_id}")
async def get_execution(execution_id: str) -> Dict[str, Any]:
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
        logger.error("Error getting execution", execution_id=execution_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get execution"
        )


@router.get("/resources/")
async def list_resources(
    server_id: Optional[str] = None
) -> List[Dict[str, Any]]:
    """List all available MCP resources."""
    try:
        resources = await mcp_service.list_resources(server_id=server_id)
        return [resource.to_dict() for resource in resources]
    except Exception as e:
        logger.error("Error listing resources", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list resources"
        )


@router.post("/resources/access")
async def access_resource(
    uri: str,
    request: MCPResourceAccessRequest
) -> Dict[str, Any]:
    """Access an MCP resource."""
    try:
        result = await mcp_service.access_resource(
            uri=uri,
            agent_id=request.agent_id,
            metadata=request.metadata
        )
        return result
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error("Error accessing resource", uri=uri, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to access resource"
        )


@router.get("/servers/")
async def list_servers(
    status_filter: Optional[MCPServerStatus] = None
) -> List[Dict[str, Any]]:
    """List all MCP servers."""
    try:
        servers = await mcp_service.list_servers(status=status_filter)
        return [server.to_dict() for server in servers]
    except Exception as e:
        logger.error("Error listing servers", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list servers"
        )


@router.get("/servers/{server_id}")
async def get_server(server_id: str) -> Dict[str, Any]:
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
        logger.error("Error getting server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get server"
        )


@router.post("/servers/")
async def create_server(request: MCPServerCreateRequest) -> Dict[str, Any]:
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
        logger.error("Error creating server", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create server"
        )


@router.post("/servers/{server_id}/connect")
async def connect_server(server_id: str) -> Dict[str, Any]:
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
        logger.error("Error connecting server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to connect server"
        )


@router.post("/servers/{server_id}/disconnect")
async def disconnect_server(server_id: str) -> Dict[str, Any]:
    """Disconnect from an MCP server."""
    try:
        success = await mcp_service.disconnect_server(server_id)
        if success:
            return {
                "server_id": server_id,
                "status": "disconnected",
                "message": "Server disconnected successfully"
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to disconnect from server"
            )
    except Exception as e:
        logger.error("Error disconnecting server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to disconnect server"
        )


@router.delete("/servers/{server_id}")
async def delete_server(server_id: str) -> Dict[str, Any]:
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
        logger.error("Error deleting server", server_id=server_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete server"
        )


@router.get("/stats")
async def get_mcp_stats() -> Dict[str, Any]:
    """Get MCP system statistics."""
    try:
        stats = await mcp_service.get_server_stats()
        return stats
    except Exception as e:
        logger.error("Error getting MCP stats", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get MCP statistics"
        )