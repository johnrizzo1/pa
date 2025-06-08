"""
Example plugin for the AI Assistant.

This plugin demonstrates the basic structure and capabilities of the plugin system.
"""

import logging
from typing import Dict, Any, List, Optional
import asyncio

from backend.plugins.base import PluginBase, PluginMetadata

logger = logging.getLogger(__name__)

class ExamplePlugin(PluginBase):
    """Example plugin implementation."""
    
    def get_metadata(self) -> PluginMetadata:
        """Get plugin metadata."""
        return PluginMetadata(
            name="example-plugin",
            version="1.0.0",
            description="An example plugin demonstrating the plugin system",
            author="AI Assistant Team",
            website="https://example.com",
            license="MIT",
            requires=[],
            tags=["example", "demo"],
            capabilities=["example:hello", "example:calculate"]
        )
    
    async def initialize(self) -> bool:
        """Initialize the plugin."""
        logger.info("Initializing Example Plugin")
        
        # Register capabilities
        self.register_capability("example:hello", self.example_hello)
        self.register_capability("example:calculate", self.example_calculate)
        
        # Register hooks
        self.register_hook("system:startup", self.on_system_startup)
        self.register_hook("memory:created", self.on_memory_created)
        
        logger.info("Example Plugin initialized successfully")
        return True
    
    async def cleanup(self) -> bool:
        """Clean up the plugin."""
        logger.info("Cleaning up Example Plugin")
        # Perform any necessary cleanup here
        return True
    
    # Capability implementations
    
    async def example_hello(self, name: str = "World") -> str:
        """
        Example capability that returns a greeting message.
        
        Args:
            name: Name to greet
            
        Returns:
            str: Greeting message
        """
        logger.info(f"Example Plugin: Hello capability called with name={name}")
        return f"Hello, {name}! This is the Example Plugin."
    
    async def example_calculate(self, operation: str, a: float, b: float) -> Dict[str, Any]:
        """
        Example capability that performs a simple calculation.
        
        Args:
            operation: Operation to perform (add, subtract, multiply, divide)
            a: First number
            b: Second number
            
        Returns:
            Dict[str, Any]: Result of the calculation
        """
        logger.info(f"Example Plugin: Calculate capability called with operation={operation}, a={a}, b={b}")
        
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
        else:
            return {"error": f"Unknown operation: {operation}", "result": None}
            
        return {
            "operation": operation,
            "a": a,
            "b": b,
            "result": result,
            "error": None
        }
    
    # Hook handlers
    
    async def on_system_startup(self) -> None:
        """
        Handler for the system:startup hook.
        """
        logger.info("Example Plugin: System startup hook triggered")
    
    async def on_memory_created(self, memory_id: str, content: str) -> None:
        """
        Handler for the memory:created hook.
        
        Args:
            memory_id: ID of the created memory
            content: Content of the created memory
        """
        logger.info(f"Example Plugin: Memory created hook triggered for memory {memory_id}")
        # You could perform actions like analyzing the memory content,
        # extracting entities, or triggering other processes

# Define the plugin class for automatic discovery
plugin_class = ExamplePlugin