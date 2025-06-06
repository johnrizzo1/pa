"""
MCP (Model Context Protocol) service layer for managing servers and tools.
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from uuid import UUID

import structlog

from backend.mcp.models import (
    MCPServer, MCPTool, MCPResource, MCPToolExecution, MCPServerConfig,
    MCPTransportType, MCPServerStatus, MCPToolSchema, MCPToolType, MCPResourceType
)
from backend.mcp.protocol import create_transport, MCPTransport
from backend.core.cache import cache_service

logger = structlog.get_logger(__name__)


class MCPService:
    """Service for managing MCP servers, tools, and resources."""
    
    def __init__(self):
        self.logger = logger
        self.servers: Dict[str, MCPServer] = {}
        self.transports: Dict[str, MCPTransport] = {}
        self.executions: Dict[str, MCPToolExecution] = {}
        self.cache_ttl = timedelta(hours=1)
        self._connection_lock = asyncio.Lock()
    
    async def register_server(
        self,
        name: str,
        description: str,
        transport_type: MCPTransportType,
        config: MCPServerConfig,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MCPServer:
        """Register a new MCP server."""
        try:
            server_id = f"mcp_server_{name.lower().replace(' ', '_')}"
            
            # Check if server already exists
            if server_id in self.servers:
                raise ValueError(f"Server with ID {server_id} already exists")
            
            server = MCPServer(
                id=server_id,
                name=name,
                description=description,
                transport_type=transport_type,
                config=config,
                metadata=metadata or {}
            )
            
            self.servers[server_id] = server
            
            # Cache the server
            await self._cache_server(server)
            
            self.logger.info("MCP server registered", server_id=server_id, name=name)
            return server
            
        except Exception as e:
            self.logger.error("Error registering MCP server", error=str(e))
            raise
    
    async def unregister_server(self, server_id: str) -> bool:
        """Unregister an MCP server."""
        try:
            if server_id not in self.servers:
                return False
            
            # Disconnect if connected
            await self.disconnect_server(server_id)
            
            # Remove from cache
            await self._remove_server_from_cache(server_id)
            
            # Remove from memory
            del self.servers[server_id]
            
            self.logger.info("MCP server unregistered", server_id=server_id)
            return True
            
        except Exception as e:
            self.logger.error("Error unregistering MCP server", server_id=server_id, error=str(e))
            raise
    
    async def connect_server(self, server_id: str) -> bool:
        """Connect to an MCP server."""
        try:
            async with self._connection_lock:
                if server_id not in self.servers:
                    raise ValueError(f"Server {server_id} not found")
                
                server = self.servers[server_id]
                
                if server.status == MCPServerStatus.CONNECTED:
                    self.logger.info("Server already connected", server_id=server_id)
                    return True
                
                # Update status
                server.status = MCPServerStatus.CONNECTING
                server.updated_at = datetime.utcnow()
                
                try:
                    # Create transport
                    transport = create_transport(server)
                    
                    # Connect
                    if await transport.connect():
                        # Initialize MCP protocol
                        init_result = await transport.initialize()
                        
                        # Discover tools and resources
                        await self._discover_server_capabilities(server, transport)
                        
                        # Store transport
                        self.transports[server_id] = transport
                        
                        # Update server status
                        server.status = MCPServerStatus.CONNECTED
                        server.last_heartbeat = datetime.utcnow()
                        server.error_count = 0
                        server.last_error = None
                        server.updated_at = datetime.utcnow()
                        
                        # Update cache
                        await self._cache_server(server)
                        
                        self.logger.info("MCP server connected successfully", server_id=server_id)
                        return True
                    else:
                        raise Exception("Failed to establish transport connection")
                        
                except Exception as e:
                    server.status = MCPServerStatus.ERROR
                    server.error_count += 1
                    server.last_error = str(e)
                    server.updated_at = datetime.utcnow()
                    
                    self.logger.error("Failed to connect to MCP server", server_id=server_id, error=str(e))
                    raise
                    
        except Exception as e:
            self.logger.error("Error connecting to MCP server", server_id=server_id, error=str(e))
            raise
    
    async def disconnect_server(self, server_id: str) -> bool:
        """Disconnect from an MCP server."""
        try:
            if server_id not in self.servers:
                return False
            
            server = self.servers[server_id]
            
            # Disconnect transport
            if server_id in self.transports:
                transport = self.transports[server_id]
                await transport.disconnect()
                del self.transports[server_id]
            
            # Update server status
            server.status = MCPServerStatus.DISCONNECTED
            server.updated_at = datetime.utcnow()
            
            # Update cache
            await self._cache_server(server)
            
            self.logger.info("MCP server disconnected", server_id=server_id)
            return True
            
        except Exception as e:
            self.logger.error("Error disconnecting from MCP server", server_id=server_id, error=str(e))
            return False
    
    async def list_servers(self, status: Optional[MCPServerStatus] = None) -> List[MCPServer]:
        """List all registered MCP servers."""
        try:
            servers = list(self.servers.values())
            
            if status:
                servers = [s for s in servers if s.status == status]
            
            # Sort by name
            servers.sort(key=lambda s: s.name)
            
            return servers
            
        except Exception as e:
            self.logger.error("Error listing MCP servers", error=str(e))
            raise
    
    async def get_server(self, server_id: str) -> Optional[MCPServer]:
        """Get a specific MCP server."""
        try:
            # Check cache first
            cache_key = f"mcp_server:{server_id}"
            cached_data = await cache_service.get(cache_key)
            if cached_data:
                return self._deserialize_server(cached_data)
            
            # Check memory
            server = self.servers.get(server_id)
            if server:
                await self._cache_server(server)
            
            return server
            
        except Exception as e:
            self.logger.error("Error getting MCP server", server_id=server_id, error=str(e))
            return None
    
    async def list_tools(self, server_id: Optional[str] = None) -> List[MCPTool]:
        """List all available MCP tools."""
        try:
            tools = []
            
            servers_to_check = [self.servers[server_id]] if server_id else self.servers.values()
            
            for server in servers_to_check:
                if server.status == MCPServerStatus.CONNECTED:
                    tools.extend(server.tools)
            
            return tools
            
        except Exception as e:
            self.logger.error("Error listing MCP tools", error=str(e))
            raise
    
    async def get_tool(self, tool_id: str) -> Optional[MCPTool]:
        """Get a specific MCP tool."""
        try:
            for server in self.servers.values():
                for tool in server.tools:
                    if tool.id == tool_id:
                        return tool
            return None
            
        except Exception as e:
            self.logger.error("Error getting MCP tool", tool_id=tool_id, error=str(e))
            return None
    
    async def execute_tool(
        self,
        tool_id: str,
        arguments: Dict[str, Any],
        agent_id: Optional[UUID] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> MCPToolExecution:
        """Execute an MCP tool."""
        try:
            # Find the tool
            tool = await self.get_tool(tool_id)
            if not tool:
                raise ValueError(f"Tool {tool_id} not found")
            
            # Get the server
            server = self.servers.get(tool.server_id)
            if not server:
                raise ValueError(f"Server {tool.server_id} not found")
            
            if server.status != MCPServerStatus.CONNECTED:
                raise ValueError(f"Server {tool.server_id} is not connected")
            
            # Get the transport
            transport = self.transports.get(tool.server_id)
            if not transport:
                raise ValueError(f"No transport for server {tool.server_id}")
            
            # Create execution record
            execution = MCPToolExecution(
                tool_id=tool_id,
                server_id=tool.server_id,
                agent_id=agent_id,
                input_data=arguments,
                metadata=metadata or {}
            )
            
            self.executions[execution.execution_id] = execution
            
            try:
                # Update execution status
                execution.status = "running"
                execution.started_at = datetime.utcnow()
                
                start_time = datetime.utcnow()
                
                # Execute the tool
                result = await transport.call_tool(tool.name, arguments)
                
                end_time = datetime.utcnow()
                execution_time = (end_time - start_time).total_seconds()
                
                # Update execution with results
                execution.status = "completed"
                execution.output_data = result
                execution.execution_time = execution_time
                execution.completed_at = end_time
                
                self.logger.info(
                    "Tool executed successfully",
                    tool_id=tool_id,
                    execution_id=execution.execution_id,
                    execution_time=execution_time
                )
                
                return execution
                
            except Exception as e:
                # Update execution with error
                execution.status = "failed"
                execution.error = str(e)
                execution.completed_at = datetime.utcnow()
                
                self.logger.error(
                    "Tool execution failed",
                    tool_id=tool_id,
                    execution_id=execution.execution_id,
                    error=str(e)
                )
                
                raise
                
        except Exception as e:
            self.logger.error("Error executing MCP tool", tool_id=tool_id, error=str(e))
            raise
    
    async def list_resources(self, server_id: Optional[str] = None) -> List[MCPResource]:
        """List all available MCP resources."""
        try:
            resources = []
            
            servers_to_check = [self.servers[server_id]] if server_id else self.servers.values()
            
            for server in servers_to_check:
                if server.status == MCPServerStatus.CONNECTED:
                    resources.extend(server.resources)
            
            return resources
            
        except Exception as e:
            self.logger.error("Error listing MCP resources", error=str(e))
            raise
    
    async def access_resource(
        self,
        uri: str,
        agent_id: Optional[UUID] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Access an MCP resource."""
        try:
            # Find the resource
            resource = None
            server = None
            
            for srv in self.servers.values():
                for res in srv.resources:
                    if res.uri == uri:
                        resource = res
                        server = srv
                        break
                if resource:
                    break
            
            if not resource or not server:
                raise ValueError(f"Resource {uri} not found")
            
            if server.status != MCPServerStatus.CONNECTED:
                raise ValueError(f"Server {server.id} is not connected")
            
            # Get the transport
            transport = self.transports.get(server.id)
            if not transport:
                raise ValueError(f"No transport for server {server.id}")
            
            # Access the resource
            result = await transport.read_resource(uri)
            
            self.logger.info("Resource accessed successfully", uri=uri, agent_id=str(agent_id) if agent_id else None)
            
            return result
            
        except Exception as e:
            self.logger.error("Error accessing MCP resource", uri=uri, error=str(e))
            raise
    
    async def get_execution(self, execution_id: str) -> Optional[MCPToolExecution]:
        """Get a tool execution by ID."""
        return self.executions.get(execution_id)
    
    async def list_executions(
        self,
        tool_id: Optional[str] = None,
        agent_id: Optional[UUID] = None,
        status: Optional[str] = None
    ) -> List[MCPToolExecution]:
        """List tool executions with optional filtering."""
        try:
            executions = list(self.executions.values())
            
            if tool_id:
                executions = [e for e in executions if e.tool_id == tool_id]
            
            if agent_id:
                executions = [e for e in executions if e.agent_id == agent_id]
            
            if status:
                executions = [e for e in executions if e.status == status]
            
            # Sort by start time (newest first), handle None values
            executions.sort(key=lambda e: e.started_at or datetime.min, reverse=True)
            
            return executions
            
        except Exception as e:
            self.logger.error("Error listing tool executions", error=str(e))
            raise
    
    async def get_server_stats(self) -> Dict[str, Any]:
        """Get MCP server statistics."""
        try:
            # Count servers by status
            status_counts = {}
            for server in self.servers.values():
                status = server.status.value
                status_counts[status] = status_counts.get(status, 0) + 1
            
            # Count tools and resources
            total_tools = sum(len(server.tools) for server in self.servers.values())
            total_resources = sum(len(server.resources) for server in self.servers.values())
            
            # Execution stats
            execution_stats = {
                "total_executions": len(self.executions),
                "completed_executions": len([e for e in self.executions.values() if e.status == "completed"]),
                "failed_executions": len([e for e in self.executions.values() if e.status == "failed"]),
                "running_executions": len([e for e in self.executions.values() if e.status == "running"])
            }
            
            return {
                "total_servers": len(self.servers),
                "server_status_counts": status_counts,
                "total_tools": total_tools,
                "total_resources": total_resources,
                "execution_stats": execution_stats
            }
            
        except Exception as e:
            self.logger.error("Error getting MCP server stats", error=str(e))
            raise
    
    # Private helper methods
    
    async def _discover_server_capabilities(self, server: MCPServer, transport: MCPTransport):
        """Discover tools and resources from the server."""
        try:
            # Discover tools
            tools_data = await transport.list_tools()
            server.tools = []
            
            for tool_data in tools_data:
                tool = MCPTool(
                    id=f"{server.id}_{tool_data.get('name', 'unknown')}",
                    name=tool_data.get('name', 'Unknown'),
                    description=tool_data.get('description', ''),
                    server_id=server.id,
                    tool_type=MCPToolType.FUNCTION,
                    schema=MCPToolSchema(
                        type=tool_data.get('inputSchema', {}).get('type', 'object'),
                        properties=tool_data.get('inputSchema', {}).get('properties', {}),
                        required=tool_data.get('inputSchema', {}).get('required', []),
                        description=tool_data.get('inputSchema', {}).get('description')
                    ) if tool_data.get('inputSchema') else None
                )
                server.tools.append(tool)
            
            # Discover resources
            resources_data = await transport.list_resources()
            server.resources = []
            
            for resource_data in resources_data:
                resource = MCPResource(
                    uri=resource_data.get('uri', ''),
                    name=resource_data.get('name', 'Unknown'),
                    description=resource_data.get('description', ''),
                    server_id=server.id,
                    resource_type=MCPResourceType.CUSTOM,
                    mime_type=resource_data.get('mimeType')
                )
                server.resources.append(resource)
            
            self.logger.info(
                "Discovered server capabilities",
                server_id=server.id,
                tools_count=len(server.tools),
                resources_count=len(server.resources)
            )
            
        except Exception as e:
            self.logger.warning("Error discovering server capabilities", server_id=server.id, error=str(e))
    
    async def _cache_server(self, server: MCPServer):
        """Cache a server."""
        try:
            cache_key = f"mcp_server:{server.id}"
            cache_data = self._serialize_server(server)
            await cache_service.set(cache_key, cache_data, expire=self.cache_ttl)
        except Exception as e:
            self.logger.warning(f"Failed to cache server {server.id}: {e}")
    
    async def _remove_server_from_cache(self, server_id: str):
        """Remove a server from cache."""
        try:
            cache_key = f"mcp_server:{server_id}"
            await cache_service.delete(cache_key)
        except Exception as e:
            self.logger.warning(f"Failed to remove server {server_id} from cache: {e}")
    
    def _serialize_server(self, server: MCPServer) -> Dict[str, Any]:
        """Serialize a server for caching."""
        return server.to_dict()
    
    def _deserialize_server(self, data: Dict[str, Any]) -> MCPServer:
        """Deserialize a server from cache data."""
        # Reconstruct server config
        config_data = data.get("config", {})
        config = MCPServerConfig(
            command=config_data.get("command"),
            args=config_data.get("args"),
            env=config_data.get("env"),
            url=config_data.get("url"),
            headers=config_data.get("headers"),
            timeout=config_data.get("timeout", 30),
            retry_attempts=config_data.get("retry_attempts", 3),
            retry_delay=config_data.get("retry_delay", 1.0)
        )
        
        # Reconstruct server
        server = MCPServer(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            transport_type=MCPTransportType(data["transport_type"]),
            config=config,
            status=MCPServerStatus(data["status"]),
            capabilities=data.get("capabilities", []),
            metadata=data.get("metadata", {})
        )
        
        # Reconstruct tools
        for tool_data in data.get("tools", []):
            schema_data = tool_data.get("schema")
            schema = MCPToolSchema(
                type=schema_data.get("type", "object"),
                properties=schema_data.get("properties", {}),
                required=schema_data.get("required", []),
                description=schema_data.get("description")
            ) if schema_data else None
            
            tool = MCPTool(
                id=tool_data["id"],
                name=tool_data["name"],
                description=tool_data["description"],
                server_id=tool_data["server_id"],
                tool_type=MCPToolType(tool_data["tool_type"]),
                schema=schema,
                metadata=tool_data.get("metadata", {}),
                created_at=datetime.fromisoformat(tool_data["created_at"]),
                updated_at=datetime.fromisoformat(tool_data["updated_at"])
            )
            server.tools.append(tool)
        
        # Reconstruct resources
        for resource_data in data.get("resources", []):
            resource = MCPResource(
                uri=resource_data["uri"],
                name=resource_data["name"],
                description=resource_data["description"],
                server_id=resource_data["server_id"],
                resource_type=MCPResourceType(resource_data["resource_type"]),
                mime_type=resource_data.get("mime_type"),
                metadata=resource_data.get("metadata", {}),
                created_at=datetime.fromisoformat(resource_data["created_at"]),
                updated_at=datetime.fromisoformat(resource_data["updated_at"])
            )
            server.resources.append(resource)
        
        # Set timestamps
        if data.get("last_heartbeat"):
            server.last_heartbeat = datetime.fromisoformat(data["last_heartbeat"])
        server.error_count = data.get("error_count", 0)
        server.last_error = data.get("last_error")
        server.created_at = datetime.fromisoformat(data["created_at"])
        server.updated_at = datetime.fromisoformat(data["updated_at"])
        
        return server


# Global MCP service instance
mcp_service = MCPService()