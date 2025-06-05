"""
MCP (Model Context Protocol) models and data structures.
"""
from datetime import datetime
from typing import Dict, Any, List, Optional, Union
from uuid import UUID, uuid4
from enum import Enum
from dataclasses import dataclass, field
from pydantic import BaseModel, Field


class MCPTransportType(str, Enum):
    """MCP transport type enumeration."""
    STDIO = "stdio"
    SSE = "sse"
    WEBSOCKET = "websocket"


class MCPServerStatus(str, Enum):
    """MCP server status enumeration."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"
    RECONNECTING = "reconnecting"


class MCPToolType(str, Enum):
    """MCP tool type enumeration."""
    FUNCTION = "function"
    RESOURCE = "resource"
    PROMPT = "prompt"


class MCPResourceType(str, Enum):
    """MCP resource type enumeration."""
    FILE = "file"
    API = "api"
    DATABASE = "database"
    MEMORY = "memory"
    CUSTOM = "custom"


@dataclass
class MCPToolSchema:
    """Schema definition for MCP tools."""
    type: str = "object"
    properties: Dict[str, Any] = field(default_factory=dict)
    required: List[str] = field(default_factory=list)
    description: Optional[str] = None


@dataclass
class MCPTool:
    """Represents an MCP tool."""
    id: str
    name: str
    description: str
    server_id: str
    tool_type: MCPToolType = MCPToolType.FUNCTION
    schema: Optional[MCPToolSchema] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "server_id": self.server_id,
            "tool_type": self.tool_type.value,
            "schema": {
                "type": self.schema.type,
                "properties": self.schema.properties,
                "required": self.schema.required,
                "description": self.schema.description
            } if self.schema else None,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


@dataclass
class MCPResource:
    """Represents an MCP resource."""
    uri: str
    name: str
    description: str
    server_id: str
    resource_type: MCPResourceType = MCPResourceType.CUSTOM
    mime_type: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "uri": self.uri,
            "name": self.name,
            "description": self.description,
            "server_id": self.server_id,
            "resource_type": self.resource_type.value,
            "mime_type": self.mime_type,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat()
        }


@dataclass
class MCPServerConfig:
    """Configuration for an MCP server."""
    command: Optional[List[str]] = None
    args: Optional[List[str]] = None
    env: Optional[Dict[str, str]] = None
    url: Optional[str] = None
    headers: Optional[Dict[str, str]] = None
    timeout: int = 30
    retry_attempts: int = 3
    retry_delay: float = 1.0


@dataclass
class MCPServer:
    """Represents an MCP server."""
    id: str
    name: str
    description: str
    transport_type: MCPTransportType
    config: MCPServerConfig
    status: MCPServerStatus = MCPServerStatus.DISCONNECTED
    capabilities: List[str] = field(default_factory=list)
    tools: List[MCPTool] = field(default_factory=list)
    resources: List[MCPResource] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    last_heartbeat: Optional[datetime] = None
    error_count: int = 0
    last_error: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "transport_type": self.transport_type.value,
            "status": self.status.value,
            "capabilities": self.capabilities,
            "tools": [tool.to_dict() for tool in self.tools],
            "resources": [resource.to_dict() for resource in self.resources],
            "metadata": self.metadata,
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "error_count": self.error_count,
            "last_error": self.last_error,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "config": {
                "command": self.config.command,
                "args": self.config.args,
                "env": self.config.env,
                "url": self.config.url,
                "headers": self.config.headers,
                "timeout": self.config.timeout,
                "retry_attempts": self.config.retry_attempts,
                "retry_delay": self.config.retry_delay
            }
        }


@dataclass
class MCPToolExecution:
    """Represents an MCP tool execution."""
    execution_id: str = field(default_factory=lambda: str(uuid4()))
    tool_id: str = ""
    server_id: str = ""
    agent_id: Optional[UUID] = None
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Optional[Dict[str, Any]] = None
    status: str = "pending"  # pending, running, completed, failed
    error: Optional[str] = None
    execution_time: Optional[float] = None
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "execution_id": self.execution_id,
            "tool_id": self.tool_id,
            "server_id": self.server_id,
            "agent_id": str(self.agent_id) if self.agent_id else None,
            "input_data": self.input_data,
            "output_data": self.output_data,
            "status": self.status,
            "error": self.error,
            "execution_time": self.execution_time,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "metadata": self.metadata
        }


# Pydantic models for API requests/responses
class MCPServerCreateRequest(BaseModel):
    """Request model for creating MCP server."""
    name: str = Field(..., description="Server name")
    description: str = Field(..., description="Server description")
    transport_type: MCPTransportType = Field(..., description="Transport type")
    command: Optional[List[str]] = Field(None, description="Command to start server (for stdio)")
    args: Optional[List[str]] = Field(None, description="Command arguments")
    env: Optional[Dict[str, str]] = Field(None, description="Environment variables")
    url: Optional[str] = Field(None, description="Server URL (for SSE/WebSocket)")
    headers: Optional[Dict[str, str]] = Field(None, description="HTTP headers")
    timeout: int = Field(30, description="Connection timeout")
    retry_attempts: int = Field(3, description="Retry attempts")
    retry_delay: float = Field(1.0, description="Retry delay in seconds")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Additional metadata")


class MCPToolExecuteRequest(BaseModel):
    """Request model for executing MCP tool."""
    tool_input: Dict[str, Any] = Field(..., description="Tool input parameters")
    agent_id: Optional[UUID] = Field(None, description="Executing agent ID")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Execution metadata")


class MCPResourceAccessRequest(BaseModel):
    """Request model for accessing MCP resource."""
    agent_id: Optional[UUID] = Field(None, description="Requesting agent ID")
    metadata: Optional[Dict[str, Any]] = Field(None, description="Access metadata")