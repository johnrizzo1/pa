"""
Base classes for the plugin system.
"""

import logging
import json
import os
from enum import Enum
from typing import Dict, Any, List, Optional, Set, Callable, Union, TypeVar, Generic
from abc import ABC, abstractmethod
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger(__name__)

class PluginState(str, Enum):
    """Plugin lifecycle states."""
    DISCOVERED = "discovered"
    LOADED = "loaded"
    ACTIVATED = "activated"
    DEACTIVATED = "deactivated"
    UNLOADED = "unloaded"
    ERROR = "error"

class PluginMetadata(BaseModel):
    """Metadata for a plugin."""
    
    name: str = Field(..., description="Unique name of the plugin")
    version: str = Field(..., description="Version of the plugin (semver)")
    description: str = Field(..., description="Description of the plugin")
    author: str = Field(..., description="Author of the plugin")
    website: Optional[str] = Field(None, description="Website URL for the plugin")
    license: str = Field("MIT", description="License of the plugin")
    requires: List[Dict[str, str]] = Field(default_factory=list, description="Required plugins with version constraints")
    optional_requires: List[Dict[str, str]] = Field(default_factory=list, description="Optional plugin dependencies")
    conflicts: List[Dict[str, str]] = Field(default_factory=list, description="Plugins that conflict with this one")
    tags: List[str] = Field(default_factory=list, description="Tags for categorizing the plugin")
    capabilities: List[str] = Field(default_factory=list, description="Capabilities provided by the plugin")
    category: str = Field("general", description="Category of the plugin")
    min_system_version: str = Field("1.0.0", description="Minimum system version required")
    
    class Config:
        """Pydantic config."""
        schema_extra = {
            "example": {
                "name": "example-plugin",
                "version": "1.0.0",
                "description": "An example plugin",
                "author": "AI Assistant Team",
                "website": "https://example.com",
                "license": "MIT",
                "requires": [{"name": "core-plugin", "version": ">=1.0.0"}],
                "optional_requires": [{"name": "optional-plugin", "version": ">=0.5.0"}],
                "conflicts": [{"name": "conflicting-plugin", "version": "*"}],
                "tags": ["example", "demo"],
                "capabilities": ["example:function"],
                "category": "utility",
                "min_system_version": "1.0.0"
            }
        }

class PluginConfigSchema(BaseModel):
    """Base class for plugin configuration schemas."""
    pass

T = TypeVar('T', bound=PluginConfigSchema)

class PluginBase(Generic[T], ABC):
    """Base class for all plugins."""
    
    def __init__(self):
        """Initialize the plugin."""
        self._metadata = None
        self._state = PluginState.DISCOVERED
        self._registered_hooks = {}
        self._registered_capabilities = set()
        self._config = None
        self._config_schema = None
        self._context = None
        self._error = None
        
    @property
    def metadata(self) -> PluginMetadata:
        """Get plugin metadata."""
        if self._metadata is None:
            self._metadata = self.get_metadata()
        return self._metadata
    
    @property
    def state(self) -> PluginState:
        """Get the current state of the plugin."""
        return self._state
    
    @property
    def error(self) -> Optional[str]:
        """Get the last error message if the plugin is in an error state."""
        return self._error
    
    @property
    def context(self) -> Optional[Dict[str, Any]]:
        """Get the plugin context."""
        return self._context
    
    @context.setter
    def context(self, value: Dict[str, Any]):
        """Set the plugin context."""
        self._context = value
    
    @abstractmethod
    def get_metadata(self) -> PluginMetadata:
        """
        Get metadata for the plugin.
        
        Returns:
            PluginMetadata: Metadata for the plugin
        """
        pass
    
    @abstractmethod
    def get_config_schema(self) -> type[T]:
        """
        Get the configuration schema for the plugin.
        
        Returns:
            type[T]: Configuration schema class
        """
        pass
    
    def get_default_config(self) -> Dict[str, Any]:
        """
        Get the default configuration for the plugin.
        
        Returns:
            Dict[str, Any]: Default configuration values
        """
        return {}
    
    @property
    def config(self) -> Optional[T]:
        """Get the current configuration."""
        return self._config
    
    def set_config(self, config: Union[Dict[str, Any], T]) -> bool:
        """
        Set the configuration for the plugin.
        
        Args:
            config: Configuration values as dict or schema instance
            
        Returns:
            bool: True if configuration was set successfully
        """
        schema_class = self.get_config_schema()
        
        try:
            if isinstance(config, dict):
                self._config = schema_class(**config)
            elif isinstance(config, schema_class):
                self._config = config
            else:
                logger.error(f"Invalid configuration type for {self.metadata.name}: {type(config)}")
                return False
                
            return True
        except ValidationError as e:
            logger.error(f"Configuration validation error for {self.metadata.name}: {e}")
            return False
    
    def load_config_from_file(self, file_path: str) -> bool:
        """
        Load configuration from a JSON file.
        
        Args:
            file_path: Path to the configuration file
            
        Returns:
            bool: True if configuration was loaded successfully
        """
        try:
            if not os.path.exists(file_path):
                logger.warning(f"Configuration file not found: {file_path}")
                return False
                
            with open(file_path, 'r') as f:
                config_data = json.load(f)
                
            return self.set_config(config_data)
        except Exception as e:
            logger.error(f"Error loading configuration from {file_path}: {e}")
            return False
    
    def save_config_to_file(self, file_path: str) -> bool:
        """
        Save configuration to a JSON file.
        
        Args:
            file_path: Path to the configuration file
            
        Returns:
            bool: True if configuration was saved successfully
        """
        try:
            if self._config is None:
                logger.warning(f"No configuration to save for {self.metadata.name}")
                return False
                
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
                
            with open(file_path, 'w') as f:
                json.dump(self._config.dict(), f, indent=2)
                
            return True
        except Exception as e:
            logger.error(f"Error saving configuration to {file_path}: {e}")
            return False
    
    @abstractmethod
    async def initialize(self) -> bool:
        """
        Initialize the plugin. This is called when the plugin is loaded.
        
        Returns:
            bool: True if initialization was successful, False otherwise
        """
        pass
    
    async def activate(self) -> bool:
        """
        Activate the plugin. This is called after initialization or when
        reactivating a deactivated plugin.
        
        Returns:
            bool: True if activation was successful, False otherwise
        """
        try:
            if self._state != PluginState.LOADED and self._state != PluginState.DEACTIVATED:
                logger.warning(f"Cannot activate plugin {self.metadata.name} in state {self._state}")
                return False
                
            # Set state to activated
            self._state = PluginState.ACTIVATED
            logger.info(f"Plugin {self.metadata.name} activated")
            return True
        except Exception as e:
            self._state = PluginState.ERROR
            self._error = str(e)
            logger.error(f"Error activating plugin {self.metadata.name}: {e}")
            return False
    
    async def deactivate(self) -> bool:
        """
        Deactivate the plugin. This is called when the plugin is temporarily
        disabled but not unloaded.
        
        Returns:
            bool: True if deactivation was successful, False otherwise
        """
        try:
            if self._state != PluginState.ACTIVATED:
                logger.warning(f"Cannot deactivate plugin {self.metadata.name} in state {self._state}")
                return False
                
            # Set state to deactivated
            self._state = PluginState.DEACTIVATED
            logger.info(f"Plugin {self.metadata.name} deactivated")
            return True
        except Exception as e:
            self._state = PluginState.ERROR
            self._error = str(e)
            logger.error(f"Error deactivating plugin {self.metadata.name}: {e}")
            return False
    
    @abstractmethod
    async def cleanup(self) -> bool:
        """
        Clean up the plugin. This is called when the plugin is unloaded.
        
        Returns:
            bool: True if cleanup was successful, False otherwise
        """
        pass
    
    def register_capability(self, capability_name: str, handler: Callable) -> bool:
        """
        Register a capability provided by this plugin.
        
        Args:
            capability_name: Name of the capability
            handler: Function that implements the capability
            
        Returns:
            bool: True if registration was successful, False otherwise
        """
        if capability_name in self._registered_capabilities:
            logger.warning(f"Capability {capability_name} already registered for {self.metadata.name}")
            return False
            
        self._registered_capabilities.add(capability_name)
        logger.info(f"Registered capability {capability_name} for plugin {self.metadata.name}")
        return True
    
    def register_hook(self, hook_name: str, handler: Callable) -> bool:
        """
        Register a hook handler for this plugin.
        
        Args:
            hook_name: Name of the hook to register for
            handler: Function to call when the hook is triggered
            
        Returns:
            bool: True if registration was successful, False otherwise
        """
        if hook_name not in self._registered_hooks:
            self._registered_hooks[hook_name] = []
            
        self._registered_hooks[hook_name].append(handler)
        logger.info(f"Registered hook {hook_name} for plugin {self.metadata.name}")
        return True
    
    def get_capability_handler(self, capability_name: str) -> Optional[Callable]:
        """
        Get the handler for a capability.
        
        Args:
            capability_name: Name of the capability
            
        Returns:
            Optional[Callable]: Handler function or None if not found
        """
        if capability_name not in self._registered_capabilities:
            return None
            
        # This is a simple implementation - in a real system, you'd have a mapping
        # of capability names to handler functions
        method_name = capability_name.replace(":", "_")
        if hasattr(self, method_name):
            return getattr(self, method_name)
        return None
    
    def get_hook_handlers(self, hook_name: str) -> List[Callable]:
        """
        Get all handlers for a hook.
        
        Args:
            hook_name: Name of the hook
            
        Returns:
            List[Callable]: List of handler functions
        """
        return self._registered_hooks.get(hook_name, [])
    
    def get_service(self, service_name: str) -> Any:
        """
        Get a service from the plugin context.
        
        Args:
            service_name: Name of the service
            
        Returns:
            Any: Service instance or None if not found
        """
        if self._context is None:
            logger.warning(f"Plugin context not set for {self.metadata.name}")
            return None
            
        return self._context.get("services", {}).get(service_name)
    
    def get_memory_service(self):
        """Get the memory service."""
        return self.get_service("memory")
    
    def get_agent_service(self):
        """Get the agent service."""
        return self.get_service("agent")
    
    def get_mcp_service(self):
        """Get the MCP service."""
        return self.get_service("mcp")