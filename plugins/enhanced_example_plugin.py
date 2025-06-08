"""
Enhanced example plugin for the AI Assistant.

This plugin demonstrates the advanced features of the enhanced plugin system.
"""

import logging
import asyncio
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from backend.plugins.base import PluginBase, PluginMetadata, PluginConfigSchema

logger = logging.getLogger(__name__)

class EnhancedPluginConfig(PluginConfigSchema):
    """Configuration schema for the enhanced example plugin."""
    
    greeting_template: str = Field(
        default="Hello, {name}! This is the Enhanced Example Plugin.",
        description="Template for greeting messages"
    )
    
    enable_advanced_features: bool = Field(
        default=True,
        description="Enable advanced plugin features"
    )
    
    log_level: str = Field(
        default="INFO",
        description="Logging level for the plugin"
    )
    
    calculation_precision: int = Field(
        default=2,
        description="Decimal precision for calculations",
        ge=0,
        le=10
    )

class EnhancedExamplePlugin(PluginBase[EnhancedPluginConfig]):
    """Enhanced example plugin implementation."""
    
    def get_metadata(self) -> PluginMetadata:
        """Get plugin metadata."""
        return PluginMetadata(
            name="enhanced-example-plugin",
            version="1.0.0",
            description="An enhanced example plugin demonstrating the improved plugin system",
            author="AI Assistant Team",
            website="https://example.com",
            license="MIT",
            requires=[],
            optional_requires=[{"name": "example-plugin", "version": ">=1.0.0"}],
            conflicts=[],
            tags=["example", "demo", "enhanced"],
            capabilities=[
                "enhanced:hello", 
                "enhanced:calculate",
                "enhanced:memory_stats",
                "enhanced:agent_info",
                "enhanced:mcp_tools"
            ],
            category="utility",
            min_system_version="1.0.0"
        )
    
    def get_config_schema(self) -> type[EnhancedPluginConfig]:
        """Get the configuration schema for the plugin."""
        return EnhancedPluginConfig
    
    def get_default_config(self) -> Dict[str, Any]:
        """Get the default configuration for the plugin."""
        return {
            "greeting_template": "Hello, {name}! Welcome to the Enhanced Example Plugin.",
            "enable_advanced_features": True,
            "log_level": "INFO",
            "calculation_precision": 3
        }
    
    async def initialize(self) -> bool:
        """Initialize the plugin."""
        logger.info("Initializing Enhanced Example Plugin")
        
        # Set up logging based on configuration
        if self.config:
            log_level = getattr(logging, self.config.log_level, logging.INFO)
            logger.setLevel(log_level)
        
        # Register capabilities
        self.register_capability("enhanced:hello", self.enhanced_hello)
        self.register_capability("enhanced:calculate", self.enhanced_calculate)
        self.register_capability("enhanced:memory_stats", self.memory_stats)
        self.register_capability("enhanced:agent_info", self.agent_info)
        self.register_capability("enhanced:mcp_tools", self.mcp_tools)
        
        # Register hooks
        self.register_hook("system:startup", self.on_system_startup)
        self.register_hook("memory:created", self.on_memory_created)
        self.register_hook("agent:registered", self.on_agent_registered)
        self.register_hook("plugin:loaded", self.on_plugin_loaded)
        
        logger.info("Enhanced Example Plugin initialized successfully")
        return True
    
    async def activate(self) -> bool:
        """Activate the plugin."""
        logger.info("Activating Enhanced Example Plugin")
        
        # Perform any activation tasks here
        # For example, start background tasks, connect to external services, etc.
        
        return await super().activate()
    
    async def deactivate(self) -> bool:
        """Deactivate the plugin."""
        logger.info("Deactivating Enhanced Example Plugin")
        
        # Perform any deactivation tasks here
        # For example, stop background tasks, disconnect from external services, etc.
        
        return await super().deactivate()
    
    async def cleanup(self) -> bool:
        """Clean up the plugin."""
        logger.info("Cleaning up Enhanced Example Plugin")
        
        # Perform any cleanup tasks here
        # For example, close connections, release resources, etc.
        
        return True
    
    # Capability implementations
    
    async def enhanced_hello(self, name: str = "World") -> Dict[str, Any]:
        """
        Enhanced greeting capability that returns a greeting message.
        
        Args:
            name: Name to greet
            
        Returns:
            Dict[str, Any]: Response with greeting message and metadata
        """
        logger.info(f"Enhanced Plugin: Hello capability called with name={name}")
        
        # Use the configured greeting template
        greeting = self.config.greeting_template.format(name=name)
        
        return {
            "greeting": greeting,
            "timestamp": asyncio.get_event_loop().time(),
            "advanced_features": self.config.enable_advanced_features
        }
    
    async def enhanced_calculate(self, operation: str, a: float, b: float) -> Dict[str, Any]:
        """
        Enhanced calculation capability with configurable precision.
        
        Args:
            operation: Operation to perform (add, subtract, multiply, divide, power)
            a: First number
            b: Second number
            
        Returns:
            Dict[str, Any]: Result of the calculation with metadata
        """
        logger.info(f"Enhanced Plugin: Calculate capability called with operation={operation}, a={a}, b={b}")
        
        result = None
        if operation == "add":
            result = a + b
        elif operation == "subtract":
            result = a - b
        elif operation == "multiply":
            result = a * b
        elif operation == "divide":
            if b == 0:
                return {"error": "Division by zero", "result": None}
            result = a / b
        elif operation == "power":
            result = a ** b
        else:
            return {"error": f"Unknown operation: {operation}", "result": None}
        
        # Apply configured precision
        if self.config.calculation_precision > 0:
            result = round(result, self.config.calculation_precision)
            
        return {
            "operation": operation,
            "a": a,
            "b": b,
            "result": result,
            "precision": self.config.calculation_precision,
            "error": None
        }
    
    async def memory_stats(self) -> Dict[str, Any]:
        """
        Get memory system statistics using the memory service.
        
        Returns:
            Dict[str, Any]: Memory system statistics
        """
        logger.info("Enhanced Plugin: Memory stats capability called")
        
        memory_service = self.get_memory_service()
        if not memory_service:
            return {"error": "Memory service not available"}
        
        try:
            # This is a placeholder - in a real plugin, you would call the memory service API
            stats = await memory_service.get_stats() if hasattr(memory_service, 'get_stats') else {"entries": 0}
            
            return {
                "stats": stats,
                "service_available": True
            }
        except Exception as e:
            logger.error(f"Error getting memory stats: {e}")
            return {"error": str(e), "service_available": True}
    
    async def agent_info(self, agent_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Get agent information using the agent service.
        
        Args:
            agent_id: Optional agent ID to get specific agent info
            
        Returns:
            Dict[str, Any]: Agent information
        """
        logger.info(f"Enhanced Plugin: Agent info capability called with agent_id={agent_id}")
        
        agent_service = self.get_agent_service()
        if not agent_service:
            return {"error": "Agent service not available"}
        
        try:
            # This is a placeholder - in a real plugin, you would call the agent service API
            if agent_id:
                agent = await agent_service.get_agent(agent_id) if hasattr(agent_service, 'get_agent') else None
                return {
                    "agent": agent or {"id": agent_id, "status": "unknown"},
                    "service_available": True
                }
            else:
                agents = await agent_service.list_agents() if hasattr(agent_service, 'list_agents') else []
                return {
                    "agents": agents or [],
                    "count": len(agents) if agents else 0,
                    "service_available": True
                }
        except Exception as e:
            logger.error(f"Error getting agent info: {e}")
            return {"error": str(e), "service_available": True}
    
    async def mcp_tools(self) -> Dict[str, Any]:
        """
        List available MCP tools using the MCP service.
        
        Returns:
            Dict[str, Any]: List of available MCP tools
        """
        logger.info("Enhanced Plugin: MCP tools capability called")
        
        mcp_service = self.get_mcp_service()
        if not mcp_service:
            return {"error": "MCP service not available"}
        
        try:
            # This is a placeholder - in a real plugin, you would call the MCP service API
            tools = await mcp_service.list_tools() if hasattr(mcp_service, 'list_tools') else []
            
            return {
                "tools": tools or [],
                "count": len(tools) if tools else 0,
                "service_available": True
            }
        except Exception as e:
            logger.error(f"Error listing MCP tools: {e}")
            return {"error": str(e), "service_available": True}
    
    # Hook handlers
    
    async def on_system_startup(self) -> None:
        """
        Handler for the system:startup hook.
        """
        logger.info("Enhanced Plugin: System startup hook triggered")
    
    async def on_memory_created(self, memory_id: str, content: str) -> None:
        """
        Handler for the memory:created hook.
        
        Args:
            memory_id: ID of the created memory
            content: Content of the created memory
        """
        logger.info(f"Enhanced Plugin: Memory created hook triggered for memory {memory_id}")
        
        # If advanced features are enabled, perform additional processing
        if self.config.enable_advanced_features:
            logger.info(f"Enhanced Plugin: Processing memory content: {content[:50]}...")
            # In a real plugin, you might analyze the content, extract entities, etc.
    
    async def on_agent_registered(self, agent_id: str, capabilities: List[str]) -> None:
        """
        Handler for the agent:registered hook.
        
        Args:
            agent_id: ID of the registered agent
            capabilities: List of agent capabilities
        """
        logger.info(f"Enhanced Plugin: Agent registered hook triggered for agent {agent_id}")
        logger.info(f"Enhanced Plugin: Agent capabilities: {capabilities}")
    
    async def on_plugin_loaded(self, plugin_name: str) -> None:
        """
        Handler for the plugin:loaded hook.
        
        Args:
            plugin_name: Name of the loaded plugin
        """
        logger.info(f"Enhanced Plugin: Plugin loaded hook triggered for plugin {plugin_name}")

# Define the plugin class for automatic discovery
plugin_class = EnhancedExamplePlugin