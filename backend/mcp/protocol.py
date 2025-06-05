"""
MCP (Model Context Protocol) implementation with transport layers.
"""
import asyncio
import json
import logging
import subprocess
import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Dict, Any, List, Optional, Union, AsyncIterator
from uuid import uuid4

import httpx
import structlog
from pydantic import BaseModel

from backend.mcp.models import (
    MCPServer, MCPTool, MCPResource, MCPToolExecution,
    MCPTransportType, MCPServerStatus, MCPToolSchema, MCPToolType, MCPResourceType
)

logger = structlog.get_logger(__name__)


class MCPMessage(BaseModel):
    """Base MCP message structure."""
    jsonrpc: str = "2.0"
    id: Optional[Union[str, int]] = None
    method: Optional[str] = None
    params: Optional[Dict[str, Any]] = None
    result: Optional[Any] = None
    error: Optional[Dict[str, Any]] = None


class MCPTransport(ABC):
    """Abstract base class for MCP transport implementations."""
    
    def __init__(self, server: MCPServer):
        self.server = server
        self.logger = logger.bind(server_id=server.id, transport=server.transport_type.value)
        self._connected = False
        self._message_id_counter = 0
    
    @property
    def connected(self) -> bool:
        """Check if transport is connected."""
        return self._connected
    
    def _next_message_id(self) -> int:
        """Generate next message ID."""
        self._message_id_counter += 1
        return self._message_id_counter
    
    @abstractmethod
    async def connect(self) -> bool:
        """Connect to the MCP server."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> bool:
        """Disconnect from the MCP server."""
        pass
    
    @abstractmethod
    async def send_message(self, message: MCPMessage) -> Optional[MCPMessage]:
        """Send a message and optionally wait for response."""
        pass
    
    @abstractmethod
    async def receive_messages(self) -> AsyncIterator[MCPMessage]:
        """Receive messages from the server."""
        pass
    
    async def initialize(self) -> Dict[str, Any]:
        """Initialize the MCP connection."""
        try:
            init_message = MCPMessage(
                id=self._next_message_id(),
                method="initialize",
                params={
                    "protocolVersion": "2024-11-05",
                    "capabilities": {
                        "tools": {},
                        "resources": {},
                        "prompts": {}
                    },
                    "clientInfo": {
                        "name": "ai-assistant",
                        "version": "0.1.0"
                    }
                }
            )
            
            response = await self.send_message(init_message)
            if response and response.result:
                self.logger.info("MCP server initialized successfully")
                return response.result
            else:
                self.logger.error("Failed to initialize MCP server", response=response)
                return {}
                
        except Exception as e:
            self.logger.error("Error initializing MCP server", error=str(e))
            return {}
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List available tools from the server."""
        try:
            message = MCPMessage(
                id=self._next_message_id(),
                method="tools/list",
                params={}
            )
            
            response = await self.send_message(message)
            if response and response.result:
                return response.result.get("tools", [])
            return []
            
        except Exception as e:
            self.logger.error("Error listing tools", error=str(e))
            return []
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool on the server."""
        try:
            message = MCPMessage(
                id=self._next_message_id(),
                method="tools/call",
                params={
                    "name": tool_name,
                    "arguments": arguments
                }
            )
            
            response = await self.send_message(message)
            if response and response.result:
                return response.result
            elif response and response.error:
                raise Exception(f"Tool call failed: {response.error}")
            else:
                raise Exception("No response from tool call")
                
        except Exception as e:
            self.logger.error("Error calling tool", tool_name=tool_name, error=str(e))
            raise
    
    async def list_resources(self) -> List[Dict[str, Any]]:
        """List available resources from the server."""
        try:
            message = MCPMessage(
                id=self._next_message_id(),
                method="resources/list",
                params={}
            )
            
            response = await self.send_message(message)
            if response and response.result:
                return response.result.get("resources", [])
            return []
            
        except Exception as e:
            self.logger.error("Error listing resources", error=str(e))
            return []
    
    async def read_resource(self, uri: str) -> Dict[str, Any]:
        """Read a resource from the server."""
        try:
            message = MCPMessage(
                id=self._next_message_id(),
                method="resources/read",
                params={"uri": uri}
            )
            
            response = await self.send_message(message)
            if response and response.result:
                return response.result
            elif response and response.error:
                raise Exception(f"Resource read failed: {response.error}")
            else:
                raise Exception("No response from resource read")
                
        except Exception as e:
            self.logger.error("Error reading resource", uri=uri, error=str(e))
            raise


class StdioTransport(MCPTransport):
    """STDIO transport implementation for MCP."""
    
    def __init__(self, server: MCPServer):
        super().__init__(server)
        self.process: Optional[subprocess.Popen] = None
        self._read_task: Optional[asyncio.Task] = None
        self._response_futures: Dict[Union[str, int], asyncio.Future] = {}
    
    async def connect(self) -> bool:
        """Connect to the MCP server via STDIO."""
        try:
            if not self.server.config.command:
                raise ValueError("No command specified for STDIO transport")
            
            # Build command with arguments
            cmd = self.server.config.command.copy()
            if self.server.config.args:
                cmd.extend(self.server.config.args)
            
            # Start the process
            self.process = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                env=self.server.config.env
            )
            
            # Start reading messages
            self._read_task = asyncio.create_task(self._read_messages())
            
            self._connected = True
            self.logger.info("Connected to MCP server via STDIO", command=cmd)
            return True
            
        except Exception as e:
            self.logger.error("Failed to connect via STDIO", error=str(e))
            return False
    
    async def disconnect(self) -> bool:
        """Disconnect from the MCP server."""
        try:
            self._connected = False
            
            # Cancel read task
            if self._read_task:
                self._read_task.cancel()
                try:
                    await self._read_task
                except asyncio.CancelledError:
                    pass
            
            # Terminate process
            if self.process:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            
            self.logger.info("Disconnected from MCP server")
            return True
            
        except Exception as e:
            self.logger.error("Error disconnecting from MCP server", error=str(e))
            return False
    
    async def send_message(self, message: MCPMessage) -> Optional[MCPMessage]:
        """Send a message via STDIO."""
        try:
            if not self.process or not self._connected:
                raise Exception("Not connected to MCP server")
            
            # Serialize message
            message_json = message.model_dump(exclude_none=True)
            message_str = json.dumps(message_json) + "\n"
            
            # Send message
            self.process.stdin.write(message_str)
            self.process.stdin.flush()
            
            # If this is a request (has ID), wait for response
            if message.id is not None:
                future = asyncio.Future()
                self._response_futures[message.id] = future
                
                try:
                    response = await asyncio.wait_for(future, timeout=self.server.config.timeout)
                    return response
                except asyncio.TimeoutError:
                    self._response_futures.pop(message.id, None)
                    raise Exception("Request timeout")
            
            return None
            
        except Exception as e:
            self.logger.error("Error sending message", error=str(e))
            raise
    
    async def receive_messages(self) -> AsyncIterator[MCPMessage]:
        """Receive messages from STDIO."""
        if self._read_task:
            async for message in self._message_generator():
                yield message
    
    async def _read_messages(self):
        """Read messages from the process stdout."""
        try:
            while self._connected and self.process:
                line = await asyncio.get_event_loop().run_in_executor(
                    None, self.process.stdout.readline
                )
                
                if not line:
                    break
                
                try:
                    message_data = json.loads(line.strip())
                    message = MCPMessage(**message_data)
                    
                    # Handle response to a request
                    if message.id and message.id in self._response_futures:
                        future = self._response_futures.pop(message.id)
                        if not future.cancelled():
                            future.set_result(message)
                    
                except json.JSONDecodeError as e:
                    self.logger.warning("Invalid JSON received", line=line, error=str(e))
                except Exception as e:
                    self.logger.error("Error processing message", error=str(e))
                    
        except Exception as e:
            self.logger.error("Error reading messages", error=str(e))
    
    async def _message_generator(self) -> AsyncIterator[MCPMessage]:
        """Generate messages from the read task."""
        # This is a placeholder - in a real implementation,
        # you'd need a proper message queue/buffer
        while self._connected:
            await asyncio.sleep(0.1)
            # Yield any buffered messages
            yield  # This needs proper implementation


class SSETransport(MCPTransport):
    """Server-Sent Events transport implementation for MCP."""
    
    def __init__(self, server: MCPServer):
        super().__init__(server)
        self.client: Optional[httpx.AsyncClient] = None
        self._response_futures: Dict[Union[str, int], asyncio.Future] = {}
    
    async def connect(self) -> bool:
        """Connect to the MCP server via SSE."""
        try:
            if not self.server.config.url:
                raise ValueError("No URL specified for SSE transport")
            
            headers = self.server.config.headers or {}
            headers.update({
                "Accept": "text/event-stream",
                "Cache-Control": "no-cache"
            })
            
            self.client = httpx.AsyncClient(
                timeout=self.server.config.timeout,
                headers=headers
            )
            
            # Test connection
            response = await self.client.get(f"{self.server.config.url}/health")
            if response.status_code == 200:
                self._connected = True
                self.logger.info("Connected to MCP server via SSE", url=self.server.config.url)
                return True
            else:
                raise Exception(f"Server returned status {response.status_code}")
                
        except Exception as e:
            self.logger.error("Failed to connect via SSE", error=str(e))
            return False
    
    async def disconnect(self) -> bool:
        """Disconnect from the MCP server."""
        try:
            self._connected = False
            
            if self.client:
                await self.client.aclose()
            
            self.logger.info("Disconnected from MCP server")
            return True
            
        except Exception as e:
            self.logger.error("Error disconnecting from MCP server", error=str(e))
            return False
    
    async def send_message(self, message: MCPMessage) -> Optional[MCPMessage]:
        """Send a message via HTTP POST."""
        try:
            if not self.client or not self._connected:
                raise Exception("Not connected to MCP server")
            
            message_data = message.model_dump(exclude_none=True)
            
            response = await self.client.post(
                f"{self.server.config.url}/mcp",
                json=message_data
            )
            
            if response.status_code == 200:
                response_data = response.json()
                return MCPMessage(**response_data)
            else:
                raise Exception(f"Server returned status {response.status_code}")
                
        except Exception as e:
            self.logger.error("Error sending message", error=str(e))
            raise
    
    async def receive_messages(self) -> AsyncIterator[MCPMessage]:
        """Receive messages via SSE."""
        try:
            if not self.client or not self._connected:
                return
            
            async with self.client.stream(
                "GET", f"{self.server.config.url}/events"
            ) as response:
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        try:
                            data = json.loads(line[6:])
                            yield MCPMessage(**data)
                        except json.JSONDecodeError:
                            continue
                            
        except Exception as e:
            self.logger.error("Error receiving messages", error=str(e))


def create_transport(server: MCPServer) -> MCPTransport:
    """Factory function to create appropriate transport."""
    if server.transport_type == MCPTransportType.STDIO:
        return StdioTransport(server)
    elif server.transport_type == MCPTransportType.SSE:
        return SSETransport(server)
    else:
        raise ValueError(f"Unsupported transport type: {server.transport_type}")