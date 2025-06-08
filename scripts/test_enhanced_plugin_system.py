#!/usr/bin/env python3
"""
Test script for the enhanced plugin system.

This script demonstrates how to use the enhanced plugin system by:
1. Registering services
2. Discovering and loading plugins
3. Configuring plugins
4. Executing plugin capabilities
5. Triggering hooks
"""

import asyncio
import logging
import os
import sys
from typing import Dict, Any, List

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.plugins.manager import get_plugin_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Mock services for demonstration
class MockMemoryService:
    async def get_stats(self) -> Dict[str, Any]:
        return {
            "entries": 42,
            "collections": 5,
            "size_bytes": 1024 * 1024
        }

class MockAgentService:
    async def list_agents(self) -> List[Dict[str, Any]]:
        return [
            {"id": "agent1", "type": "worker", "status": "active"},
            {"id": "agent2", "type": "researcher", "status": "idle"}
        ]
    
    async def get_agent(self, agent_id: str) -> Dict[str, Any]:
        agents = {
            "agent1": {"id": "agent1", "type": "worker", "status": "active"},
            "agent2": {"id": "agent2", "type": "researcher", "status": "idle"}
        }
        return agents.get(agent_id, {"id": agent_id, "status": "unknown"})

class MockMCPService:
    async def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {"id": "tool1", "name": "Search Tool", "description": "Search the web"},
            {"id": "tool2", "name": "Calculator", "description": "Perform calculations"}
        ]

async def main():
    """Main function to demonstrate the enhanced plugin system."""
    logger.info("Starting enhanced plugin system test")
    
    # Get the plugin manager
    plugin_manager = get_plugin_manager()
    
    # Register mock services
    logger.info("Registering mock services")
    plugin_manager.register_service("memory", MockMemoryService())
    plugin_manager.register_service("agent", MockAgentService())
    plugin_manager.register_service("mcp", MockMCPService())
    
    # Discover available plugins
    logger.info("Discovering plugins")
    discovered_plugins = await plugin_manager.discover_plugins()
    logger.info(f"Discovered {len(discovered_plugins)} plugins")
    
    # Load the enhanced example plugin
    plugin_name = "enhanced-example-plugin"
    logger.info(f"Loading plugin: {plugin_name}")
    plugin = await plugin_manager.load_plugin(plugin_name)
    
    if not plugin:
        logger.error(f"Failed to load plugin: {plugin_name}")
        return
    
    logger.info(f"Plugin loaded successfully: {plugin_name} (state: {plugin.state})")
    
    # Get the current plugin configuration
    logger.info("Current plugin configuration:")
    logger.info(plugin.config.dict() if plugin.config else "No configuration")
    
    # Update the plugin configuration
    logger.info("Updating plugin configuration")
    new_config = {
        "greeting_template": "Greetings, {name}! Welcome to the Enhanced Plugin System.",
        "enable_advanced_features": True,
        "log_level": "DEBUG",
        "calculation_precision": 5
    }
    
    if plugin.set_config(new_config):
        logger.info("Configuration updated successfully")
    else:
        logger.error("Failed to update configuration")
    
    # Execute plugin capabilities
    logger.info("Executing plugin capabilities")
    
    # Hello capability
    hello_result = await plugin_manager.execute_capability(
        "enhanced:hello",
        name="Plugin Tester"
    )
    logger.info(f"Hello capability result: {hello_result}")
    
    # Calculate capability
    calculate_result = await plugin_manager.execute_capability(
        "enhanced:calculate",
        operation="power",
        a=2.0,
        b=3.0
    )
    logger.info(f"Calculate capability result: {calculate_result}")
    
    # Memory stats capability
    memory_stats_result = await plugin_manager.execute_capability(
        "enhanced:memory_stats"
    )
    logger.info(f"Memory stats capability result: {memory_stats_result}")
    
    # Agent info capability
    agent_info_result = await plugin_manager.execute_capability(
        "enhanced:agent_info"
    )
    logger.info(f"Agent info capability result: {agent_info_result}")
    
    # MCP tools capability
    mcp_tools_result = await plugin_manager.execute_capability(
        "enhanced:mcp_tools"
    )
    logger.info(f"MCP tools capability result: {mcp_tools_result}")
    
    # Trigger hooks
    logger.info("Triggering hooks")
    
    # System startup hook
    await plugin_manager.trigger_hook("system:startup")
    
    # Memory created hook
    await plugin_manager.trigger_hook(
        "memory:created",
        memory_id="memory123",
        content="This is a test memory entry"
    )
    
    # Agent registered hook
    await plugin_manager.trigger_hook(
        "agent:registered",
        agent_id="agent3",
        capabilities=["search", "analyze", "summarize"]
    )
    
    # Plugin loaded hook
    await plugin_manager.trigger_hook(
        "plugin:loaded",
        plugin_name="another-plugin"
    )
    
    # Deactivate the plugin
    logger.info(f"Deactivating plugin: {plugin_name}")
    if await plugin_manager.deactivate_plugin(plugin_name):
        logger.info(f"Plugin deactivated successfully: {plugin_name} (state: {plugin.state})")
    else:
        logger.error(f"Failed to deactivate plugin: {plugin_name}")
    
    # Try to execute a capability when the plugin is deactivated
    logger.info("Trying to execute a capability when the plugin is deactivated")
    try:
        result = await plugin_manager.execute_capability(
            "enhanced:hello",
            name="Should Fail"
        )
        logger.info(f"Result (should be None): {result}")
    except Exception as e:
        logger.error(f"Error executing capability: {e}")
    
    # Activate the plugin again
    logger.info(f"Activating plugin: {plugin_name}")
    if await plugin_manager.activate_plugin(plugin_name):
        logger.info(f"Plugin activated successfully: {plugin_name} (state: {plugin.state})")
    else:
        logger.error(f"Failed to activate plugin: {plugin_name}")
    
    # Execute a capability after reactivation
    logger.info("Executing a capability after reactivation")
    hello_result = await plugin_manager.execute_capability(
        "enhanced:hello",
        name="Reactivated Plugin"
    )
    logger.info(f"Hello capability result: {hello_result}")
    
    # Unload the plugin
    logger.info(f"Unloading plugin: {plugin_name}")
    if await plugin_manager.unload_plugin(plugin_name):
        logger.info(f"Plugin unloaded successfully: {plugin_name}")
    else:
        logger.error(f"Failed to unload plugin: {plugin_name}")
    
    logger.info("Enhanced plugin system test completed")

if __name__ == "__main__":
    asyncio.run(main())