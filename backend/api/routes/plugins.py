"""
API routes for plugin system management.
"""

from typing import Dict, List, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, Query, Body, Path
from pydantic import BaseModel, Field

from backend.plugins.manager import get_plugin_manager
from backend.plugins.base import PluginMetadata, PluginState

router = APIRouter(prefix="/api/v1/plugins", tags=["plugins"])

class PluginInfoResponse(BaseModel):
    """Plugin information response model."""
    name: str = Field(..., description="Name of the plugin")
    version: str = Field(..., description="Version of the plugin")
    description: str = Field(..., description="Description of the plugin")
    author: str = Field(..., description="Author of the plugin")
    website: Optional[str] = Field(None, description="Website URL for the plugin")
    license: str = Field(..., description="License of the plugin")
    requires: List[Dict[str, str]] = Field(..., description="Required plugins with version constraints")
    optional_requires: List[Dict[str, str]] = Field(default_factory=list, description="Optional plugin dependencies")
    conflicts: List[Dict[str, str]] = Field(default_factory=list, description="Plugins that conflict with this one")
    tags: List[str] = Field(..., description="Tags for categorizing the plugin")
    capabilities: List[str] = Field(..., description="Capabilities provided by the plugin")
    category: str = Field("general", description="Category of the plugin")
    min_system_version: str = Field("1.0.0", description="Minimum system version required")
    loaded: bool = Field(..., description="Whether the plugin is currently loaded")
    state: str = Field(..., description="Current state of the plugin")

class PluginListResponse(BaseModel):
    """Plugin list response model."""
    plugins: Dict[str, PluginInfoResponse] = Field(..., description="Dictionary of plugin name to plugin information")
    count: int = Field(..., description="Number of plugins")

class PluginLoadRequest(BaseModel):
    """Plugin load request model."""
    name: str = Field(..., description="Name of the plugin to load")

class PluginUnloadRequest(BaseModel):
    """Plugin unload request model."""
    name: str = Field(..., description="Name of the plugin to unload")

class PluginActivateRequest(BaseModel):
    """Plugin activate request model."""
    name: str = Field(..., description="Name of the plugin to activate")

class PluginDeactivateRequest(BaseModel):
    """Plugin deactivate request model."""
    name: str = Field(..., description="Name of the plugin to deactivate")

class PluginExecuteRequest(BaseModel):
    """Plugin capability execution request model."""
    capability: str = Field(..., description="Name of the capability to execute")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Parameters to pass to the capability")

class PluginExecuteResponse(BaseModel):
    """Plugin capability execution response model."""
    capability: str = Field(..., description="Name of the executed capability")
    result: Any = Field(..., description="Result of the capability execution")
    plugin: str = Field(..., description="Name of the plugin that provided the capability")

class PluginHookTriggerRequest(BaseModel):
    """Plugin hook trigger request model."""
    hook: str = Field(..., description="Name of the hook to trigger")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Parameters to pass to the hook handlers")

class PluginHookTriggerResponse(BaseModel):
    """Plugin hook trigger response model."""
    hook: str = Field(..., description="Name of the triggered hook")
    results: List[Any] = Field(..., description="Results from all hook handlers")
    count: int = Field(..., description="Number of handlers that processed the hook")

class PluginConfigResponse(BaseModel):
    """Plugin configuration response model."""
    name: str = Field(..., description="Name of the plugin")
    config: Dict[str, Any] = Field(..., description="Plugin configuration")

class PluginConfigUpdateRequest(BaseModel):
    """Plugin configuration update request model."""
    config: Dict[str, Any] = Field(..., description="New configuration values")

@router.get("/", response_model=PluginListResponse)
async def list_plugins(
    category: Optional[str] = Query(None, description="Filter plugins by category"),
    tag: Optional[str] = Query(None, description="Filter plugins by tag"),
    state: Optional[str] = Query(None, description="Filter plugins by state")
):
    """
    List all discovered plugins with optional filtering.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        # Ensure plugins are discovered
        await plugin_manager.discover_plugins()
        
        # Get plugin information
        plugins_info = await plugin_manager.get_all_plugin_info()
        
        # Apply filters if specified
        if category:
            plugins_info = {
                name: info for name, info in plugins_info.items()
                if info.get("category") == category
            }
            
        if tag:
            plugins_info = {
                name: info for name, info in plugins_info.items()
                if tag in info.get("tags", [])
            }
            
        if state:
            plugins_info = {
                name: info for name, info in plugins_info.items()
                if info.get("state") == state
            }
        
        return {
            "plugins": plugins_info,
            "count": len(plugins_info)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list plugins: {str(e)}")

@router.get("/loaded", response_model=PluginListResponse)
async def list_loaded_plugins():
    """
    List all currently loaded plugins.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        loaded_plugins = {}
        for name, plugin in plugin_manager.loaded_plugins.items():
            info = await plugin_manager.get_plugin_info(name)
            if info:
                loaded_plugins[name] = info
        
        return {
            "plugins": loaded_plugins,
            "count": len(loaded_plugins)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list loaded plugins: {str(e)}")

@router.get("/activated", response_model=PluginListResponse)
async def list_activated_plugins():
    """
    List all currently activated plugins.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        activated_plugins = {}
        for name, plugin in plugin_manager.loaded_plugins.items():
            if plugin.state == PluginState.ACTIVATED:
                info = await plugin_manager.get_plugin_info(name)
                if info:
                    activated_plugins[name] = info
        
        return {
            "plugins": activated_plugins,
            "count": len(activated_plugins)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list activated plugins: {str(e)}")

@router.get("/{plugin_name}", response_model=PluginInfoResponse)
async def get_plugin_info(plugin_name: str = Path(..., description="Name of the plugin")):
    """
    Get detailed information about a specific plugin.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        info = await plugin_manager.get_plugin_info(plugin_name)
        if not info:
            raise HTTPException(status_code=404, detail=f"Plugin not found: {plugin_name}")
            
        return info
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get plugin info: {str(e)}")

@router.post("/load", response_model=PluginInfoResponse)
async def load_plugin(request: PluginLoadRequest):
    """
    Load a plugin by name.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        plugin = await plugin_manager.load_plugin(request.name)
        if not plugin:
            raise HTTPException(status_code=500, detail=f"Failed to load plugin: {request.name}")
            
        info = await plugin_manager.get_plugin_info(request.name)
        if not info:
            raise HTTPException(status_code=500, detail=f"Plugin loaded but info not available: {request.name}")
            
        return info
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load plugin: {str(e)}")

@router.post("/unload", response_model=Dict[str, Any])
async def unload_plugin(request: PluginUnloadRequest):
    """
    Unload a plugin by name.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        success = await plugin_manager.unload_plugin(request.name)
        if not success:
            raise HTTPException(status_code=500, detail=f"Failed to unload plugin: {request.name}")
            
        return {
            "name": request.name,
            "unloaded": True,
            "message": f"Plugin {request.name} unloaded successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to unload plugin: {str(e)}")

@router.post("/activate", response_model=Dict[str, Any])
async def activate_plugin(request: PluginActivateRequest):
    """
    Activate a loaded plugin.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        success = await plugin_manager.activate_plugin(request.name)
        if not success:
            raise HTTPException(status_code=500, detail=f"Failed to activate plugin: {request.name}")
            
        return {
            "name": request.name,
            "activated": True,
            "message": f"Plugin {request.name} activated successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to activate plugin: {str(e)}")

@router.post("/deactivate", response_model=Dict[str, Any])
async def deactivate_plugin(request: PluginDeactivateRequest):
    """
    Deactivate a loaded plugin.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        success = await plugin_manager.deactivate_plugin(request.name)
        if not success:
            raise HTTPException(status_code=500, detail=f"Failed to deactivate plugin: {request.name}")
            
        return {
            "name": request.name,
            "deactivated": True,
            "message": f"Plugin {request.name} deactivated successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to deactivate plugin: {str(e)}")

@router.post("/load-all", response_model=PluginListResponse)
async def load_all_plugins():
    """
    Discover and load all available plugins.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        loaded_plugins = await plugin_manager.load_all_plugins()
        
        # Get plugin information
        plugins_info = {}
        for name in loaded_plugins:
            info = await plugin_manager.get_plugin_info(name)
            if info:
                plugins_info[name] = info
        
        return {
            "plugins": plugins_info,
            "count": len(plugins_info)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load all plugins: {str(e)}")

@router.post("/unload-all", response_model=Dict[str, Any])
async def unload_all_plugins():
    """
    Unload all currently loaded plugins.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        success = await plugin_manager.unload_all_plugins()
        
        return {
            "unloaded": success,
            "message": "All plugins unloaded successfully" if success else "Some plugins failed to unload"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to unload all plugins: {str(e)}")

@router.post("/execute", response_model=PluginExecuteResponse)
async def execute_capability(request: PluginExecuteRequest):
    """
    Execute a plugin capability by name.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        # Check if the capability exists
        if request.capability not in plugin_manager.capabilities:
            raise HTTPException(status_code=404, detail=f"Capability not found: {request.capability}")
            
        # Get the plugin that provides the capability
        plugin_name, plugin = plugin_manager.capabilities[request.capability]
        
        # Check if plugin is activated
        if plugin.state != PluginState.ACTIVATED:
            raise HTTPException(
                status_code=400, 
                detail=f"Plugin {plugin_name} is not activated (current state: {plugin.state})"
            )
        
        # Execute the capability
        result = await plugin_manager.execute_capability(
            request.capability, 
            **request.parameters
        )
        
        return {
            "capability": request.capability,
            "result": result,
            "plugin": plugin_name
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to execute capability: {str(e)}")

@router.post("/trigger-hook", response_model=PluginHookTriggerResponse)
async def trigger_hook(request: PluginHookTriggerRequest):
    """
    Trigger a hook and collect results from all handlers.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        # Trigger the hook
        results = await plugin_manager.trigger_hook(
            request.hook,
            **request.parameters
        )
        
        return {
            "hook": request.hook,
            "results": results,
            "count": len(results)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to trigger hook: {str(e)}")

@router.get("/capabilities", response_model=Dict[str, Any])
async def list_capabilities():
    """
    List all available capabilities from loaded plugins.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        capabilities = {}
        for capability, (plugin_name, plugin) in plugin_manager.capabilities.items():
            # Only include capabilities from activated plugins
            if plugin.state == PluginState.ACTIVATED:
                capabilities[capability] = {
                    "plugin": plugin_name,
                    "description": f"Capability provided by {plugin_name}",
                    "state": plugin.state
                }
        
        return {
            "capabilities": capabilities,
            "count": len(capabilities)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list capabilities: {str(e)}")

@router.get("/hooks", response_model=Dict[str, Any])
async def list_hooks():
    """
    List all registered hooks and the plugins that handle them.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        hooks = {}
        for hook_name, handlers in plugin_manager.hooks.items():
            hooks[hook_name] = [
                {
                    "plugin": plugin.metadata.name,
                    "state": plugin.state
                }
                for plugin, _ in handlers
            ]
        
        return {
            "hooks": hooks,
            "count": len(hooks)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list hooks: {str(e)}")

@router.post("/reload/{plugin_name}", response_model=PluginInfoResponse)
async def reload_plugin(plugin_name: str = Path(..., description="Name of the plugin to reload")):
    """
    Reload a plugin by name.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        plugin = await plugin_manager.reload_plugin(plugin_name)
        if not plugin:
            raise HTTPException(status_code=500, detail=f"Failed to reload plugin: {plugin_name}")
            
        info = await plugin_manager.get_plugin_info(plugin_name)
        if not info:
            raise HTTPException(status_code=500, detail=f"Plugin reloaded but info not available: {plugin_name}")
            
        return info
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload plugin: {str(e)}")

@router.get("/updates", response_model=Dict[str, Any])
async def check_updates():
    """
    Check for updates to installed plugins.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        updates = await plugin_manager.check_plugin_updates()
        
        return {
            "updates": updates,
            "count": len(updates)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to check for updates: {str(e)}")

@router.get("/config/{plugin_name}", response_model=PluginConfigResponse)
async def get_plugin_config(plugin_name: str = Path(..., description="Name of the plugin")):
    """
    Get the configuration for a plugin.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        config = await plugin_manager.get_plugin_config(plugin_name)
        if config is None:
            raise HTTPException(status_code=404, detail=f"Plugin not loaded or no configuration available: {plugin_name}")
            
        return {
            "name": plugin_name,
            "config": config
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get plugin configuration: {str(e)}")

@router.post("/config/{plugin_name}", response_model=Dict[str, Any])
async def update_plugin_config(
    plugin_name: str = Path(..., description="Name of the plugin"),
    request: PluginConfigUpdateRequest = Body(...)
):
    """
    Update the configuration for a plugin.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        success = await plugin_manager.set_plugin_config(plugin_name, request.config)
        if not success:
            raise HTTPException(status_code=500, detail=f"Failed to update plugin configuration: {plugin_name}")
            
        return {
            "name": plugin_name,
            "updated": True,
            "message": f"Configuration for plugin {plugin_name} updated successfully"
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update plugin configuration: {str(e)}")

@router.get("/status", response_model=Dict[str, Any])
async def plugin_system_status():
    """
    Get the status of the plugin system.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        # Count plugins by state
        state_counts = {}
        for name, plugin in plugin_manager.loaded_plugins.items():
            state = plugin.state
            if state not in state_counts:
                state_counts[state] = 0
            state_counts[state] += 1
        
        return {
            "discovered_plugins": len(plugin_manager.plugins),
            "loaded_plugins": len(plugin_manager.loaded_plugins),
            "plugin_states": state_counts,
            "registered_capabilities": len(plugin_manager.capabilities),
            "registered_hooks": len(plugin_manager.hooks),
            "registered_services": len(plugin_manager.services),
            "plugin_directories": plugin_manager.plugin_dirs,
            "config_directory": plugin_manager.config_dir
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get plugin system status: {str(e)}")

@router.get("/categories", response_model=Dict[str, Any])
async def list_plugin_categories():
    """
    List all plugin categories and count plugins in each category.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        # Ensure plugins are discovered
        await plugin_manager.discover_plugins()
        
        # Get plugin information
        plugins_info = await plugin_manager.get_all_plugin_info()
        
        # Count plugins by category
        categories = {}
        for info in plugins_info.values():
            category = info.get("category", "general")
            if category not in categories:
                categories[category] = 0
            categories[category] += 1
        
        return {
            "categories": categories,
            "count": len(categories)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list plugin categories: {str(e)}")

@router.get("/tags", response_model=Dict[str, Any])
async def list_plugin_tags():
    """
    List all plugin tags and count plugins with each tag.
    """
    plugin_manager = get_plugin_manager()
    
    try:
        # Ensure plugins are discovered
        await plugin_manager.discover_plugins()
        
        # Get plugin information
        plugins_info = await plugin_manager.get_all_plugin_info()
        
        # Count plugins by tag
        tags = {}
        for info in plugins_info.values():
            for tag in info.get("tags", []):
                if tag not in tags:
                    tags[tag] = 0
                tags[tag] += 1
        
        return {
            "tags": tags,
            "count": len(tags)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list plugin tags: {str(e)}")