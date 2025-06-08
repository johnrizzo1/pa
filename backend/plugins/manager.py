"""
Plugin manager for discovering, loading, and managing plugins.
"""

import os
import sys
import logging
import importlib.util
import inspect
import asyncio
import json
from typing import Dict, List, Any, Optional, Set, Tuple, Callable, Type, TypeVar, Generic
from pathlib import Path

from backend.plugins.base import PluginBase, PluginMetadata, PluginState, PluginConfigSchema

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=PluginBase)

class PluginManager:
    """
    Manager for discovering, loading, and managing plugins.
    """
    
    def __init__(self, plugin_dirs: Optional[List[str]] = None, config_dir: Optional[str] = None):
        """
        Initialize the plugin manager.
        
        Args:
            plugin_dirs: List of directories to search for plugins
            config_dir: Directory to store plugin configurations
        """
        self.plugin_dirs = plugin_dirs or ["plugins"]
        self.config_dir = config_dir or os.path.join(os.path.expanduser("~"), ".ai_assistant", "plugin_configs")
        self.plugins: Dict[str, Type[PluginBase]] = {}
        self.plugin_modules: Dict[str, Any] = {}
        self.loaded_plugins: Dict[str, PluginBase] = {}
        self.capabilities: Dict[str, Tuple[str, PluginBase]] = {}
        self.hooks: Dict[str, List[Tuple[PluginBase, Callable]]] = {}
        self.services: Dict[str, Any] = {}
        
        # Create config directory if it doesn't exist
        os.makedirs(self.config_dir, exist_ok=True)
        
    def register_service(self, service_name: str, service_instance: Any) -> bool:
        """
        Register a service that can be used by plugins.
        
        Args:
            service_name: Name of the service
            service_instance: Service instance
            
        Returns:
            bool: True if registration was successful
        """
        if service_name in self.services:
            logger.warning(f"Service {service_name} already registered, replacing")
            
        self.services[service_name] = service_instance
        logger.info(f"Registered service: {service_name}")
        return True
        
    async def discover_plugins(self) -> Dict[str, PluginMetadata]:
        """
        Discover available plugins in the plugin directories and entry points.
        
        Returns:
            Dict[str, PluginMetadata]: Dictionary of plugin name to metadata
        """
        discovered_plugins = {}
        
        # Ensure plugin directories exist
        for plugin_dir in self.plugin_dirs:
            if not os.path.exists(plugin_dir):
                os.makedirs(plugin_dir, exist_ok=True)
                logger.info(f"Created plugin directory: {plugin_dir}")
        
        # Search for plugins in all plugin directories
        for plugin_dir in self.plugin_dirs:
            if not os.path.isdir(plugin_dir):
                logger.warning(f"Plugin directory not found: {plugin_dir}")
                continue
                
            logger.info(f"Searching for plugins in: {plugin_dir}")
            
            # Look for Python files and directories with __init__.py
            for item in os.listdir(plugin_dir):
                plugin_path = os.path.join(plugin_dir, item)
                
                # Skip hidden files and directories
                if item.startswith('.'):
                    continue
                    
                # Check if it's a Python file
                if os.path.isfile(plugin_path) and item.endswith('.py') and not item.startswith('__'):
                    module_name = item[:-3]  # Remove .py extension
                    plugin_info = await self._inspect_plugin_file(plugin_path, module_name)
                    if plugin_info:
                        plugin_class, metadata = plugin_info
                        discovered_plugins[metadata.name] = metadata
                        self.plugins[metadata.name] = plugin_class
                        
                # Check if it's a directory with __init__.py
                elif os.path.isdir(plugin_path) and os.path.exists(os.path.join(plugin_path, '__init__.py')):
                    module_name = item
                    plugin_info = await self._inspect_plugin_package(plugin_path, module_name)
                    if plugin_info:
                        plugin_class, metadata = plugin_info
                        discovered_plugins[metadata.name] = metadata
                        self.plugins[metadata.name] = plugin_class
        
        # Try to discover plugins from entry points if pkg_resources is available
        try:
            import pkg_resources
            for entry_point in pkg_resources.iter_entry_points('ai_assistant.plugins'):
                try:
                    plugin_class = entry_point.load()
                    if (inspect.isclass(plugin_class) and 
                        issubclass(plugin_class, PluginBase) and 
                        plugin_class != PluginBase):
                        
                        # Create an instance to get metadata
                        instance = plugin_class()
                        metadata = instance.get_metadata()
                        logger.info(f"Found plugin from entry point: {metadata.name} (v{metadata.version})")
                        
                        discovered_plugins[metadata.name] = metadata
                        self.plugins[metadata.name] = plugin_class
                except Exception as e:
                    logger.error(f"Error loading plugin from entry point {entry_point.name}: {e}")
        except ImportError:
            logger.debug("pkg_resources not available, skipping entry point discovery")
        
        logger.info(f"Discovered {len(discovered_plugins)} plugins")
        return discovered_plugins
    
    async def _inspect_plugin_file(self, file_path: str, module_name: str) -> Optional[Tuple[type, PluginMetadata]]:
        """
        Inspect a Python file for plugin classes.
        
        Args:
            file_path: Path to the Python file
            module_name: Name to use for the module
            
        Returns:
            Optional[Tuple[type, PluginMetadata]]: Tuple of plugin class and metadata if found
        """
        try:
            # Import the module
            spec = importlib.util.spec_from_file_location(module_name, file_path)
            if spec is None or spec.loader is None:
                logger.warning(f"Could not load spec for {file_path}")
                return None
                
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
            self.plugin_modules[module_name] = module
            
            # Find plugin classes in the module
            for name, obj in inspect.getmembers(module):
                if (inspect.isclass(obj) and 
                    issubclass(obj, PluginBase) and 
                    obj != PluginBase):
                    
                    # Create an instance to get metadata
                    try:
                        instance = obj()
                        metadata = instance.get_metadata()
                        logger.info(f"Found plugin: {metadata.name} (v{metadata.version})")
                        return obj, metadata
                    except Exception as e:
                        logger.error(f"Error instantiating plugin class {name}: {e}")
            
            return None
        except Exception as e:
            logger.error(f"Error inspecting plugin file {file_path}: {e}")
            return None
    
    async def _inspect_plugin_package(self, package_path: str, package_name: str) -> Optional[Tuple[type, PluginMetadata]]:
        """
        Inspect a Python package for plugin classes.
        
        Args:
            package_path: Path to the package directory
            package_name: Name of the package
            
        Returns:
            Optional[Tuple[type, PluginMetadata]]: Tuple of plugin class and metadata if found
        """
        try:
            # Import the package
            spec = importlib.util.spec_from_file_location(
                package_name, 
                os.path.join(package_path, '__init__.py')
            )
            if spec is None or spec.loader is None:
                logger.warning(f"Could not load spec for {package_path}")
                return None
                
            package = importlib.util.module_from_spec(spec)
            sys.modules[package_name] = package
            spec.loader.exec_module(package)
            self.plugin_modules[package_name] = package
            
            # Check if the package has a plugin class
            if hasattr(package, 'plugin_class'):
                plugin_class = getattr(package, 'plugin_class')
                if (inspect.isclass(plugin_class) and 
                    issubclass(plugin_class, PluginBase) and 
                    plugin_class != PluginBase):
                    
                    # Create an instance to get metadata
                    try:
                        instance = plugin_class()
                        metadata = instance.get_metadata()
                        logger.info(f"Found plugin: {metadata.name} (v{metadata.version})")
                        return plugin_class, metadata
                    except Exception as e:
                        logger.error(f"Error instantiating plugin class: {e}")
            
            return None
        except Exception as e:
            logger.error(f"Error inspecting plugin package {package_path}: {e}")
            return None
    
    def _get_plugin_config_path(self, plugin_name: str) -> str:
        """
        Get the path to the plugin configuration file.
        
        Args:
            plugin_name: Name of the plugin
            
        Returns:
            str: Path to the configuration file
        """
        return os.path.join(self.config_dir, f"{plugin_name}.json")
    
    async def _check_plugin_compatibility(self, plugin_name: str) -> Tuple[bool, Optional[str]]:
        """
        Check if a plugin is compatible with the system and other loaded plugins.
        
        Args:
            plugin_name: Name of the plugin to check
            
        Returns:
            Tuple[bool, Optional[str]]: (is_compatible, error_message)
        """
        if plugin_name not in self.plugins:
            return False, f"Plugin not found: {plugin_name}"
            
        try:
            # Create plugin instance
            plugin_class = self.plugins[plugin_name]
            plugin = plugin_class()
            metadata = plugin.get_metadata()
            
            # Check system version compatibility
            # In a real system, you would have a system version to compare against
            system_version = "1.0.0"
            if not self._check_version_constraint(system_version, metadata.min_system_version):
                return False, f"Plugin {plugin_name} requires system version {metadata.min_system_version}, but {system_version} is installed"
            
            # Check dependencies
            for dependency in metadata.requires:
                dep_name = dependency["name"]
                dep_version_constraint = dependency["version"]
                
                if dep_name not in self.plugins and dep_name not in self.loaded_plugins:
                    return False, f"Required plugin not found: {dep_name}"
                    
                if dep_name in self.loaded_plugins:
                    dep_plugin = self.loaded_plugins[dep_name]
                    dep_version = dep_plugin.metadata.version
                    
                    if not self._check_version_constraint(dep_version, dep_version_constraint):
                        return False, f"Plugin {plugin_name} requires {dep_name} {dep_version_constraint}, but {dep_version} is installed"
                else:
                    # Create an instance to get metadata
                    dep_class = self.plugins[dep_name]
                    dep_instance = dep_class()
                    dep_metadata = dep_instance.get_metadata()
                    dep_version = dep_metadata.version
                    
                    if not self._check_version_constraint(dep_version, dep_version_constraint):
                        return False, f"Plugin {plugin_name} requires {dep_name} {dep_version_constraint}, but {dep_version} is available"
            
            # Check conflicts
            for conflict in metadata.conflicts:
                conflict_name = conflict["name"]
                conflict_version_constraint = conflict["version"]
                
                if conflict_name in self.loaded_plugins:
                    conflict_plugin = self.loaded_plugins[conflict_name]
                    conflict_version = conflict_plugin.metadata.version
                    
                    if self._check_version_constraint(conflict_version, conflict_version_constraint):
                        return False, f"Plugin {plugin_name} conflicts with {conflict_name} {conflict_version_constraint}"
            
            return True, None
        except Exception as e:
            return False, f"Error checking plugin compatibility: {e}"
    
    def _check_version_constraint(self, version_str: str, constraint: str) -> bool:
        """
        Check if a version satisfies a constraint.
        
        Args:
            version_str: Version string to check
            constraint: Version constraint (e.g., ">=1.0.0")
            
        Returns:
            bool: True if the version satisfies the constraint
        """
        try:
            # Handle wildcard
            if constraint == "*":
                return True
                
            # Try to use packaging.version if available
            try:
                from packaging import version as pkg_version
                ver = pkg_version.parse(version_str)
                
                # Handle different constraint formats
                if constraint.startswith(">="):
                    min_ver = pkg_version.parse(constraint[2:])
                    return ver >= min_ver
                elif constraint.startswith(">"):
                    min_ver = pkg_version.parse(constraint[1:])
                    return ver > min_ver
                elif constraint.startswith("<="):
                    max_ver = pkg_version.parse(constraint[2:])
                    return ver <= max_ver
                elif constraint.startswith("<"):
                    max_ver = pkg_version.parse(constraint[1:])
                    return ver < max_ver
                elif constraint.startswith("=="):
                    req_ver = pkg_version.parse(constraint[2:])
                    return ver == req_ver
                elif constraint.startswith("!="):
                    req_ver = pkg_version.parse(constraint[2:])
                    return ver != req_ver
                else:
                    # Assume exact version match
                    req_ver = pkg_version.parse(constraint)
                    return ver == req_ver
            except ImportError:
                # Fall back to simple string comparison if packaging is not available
                logger.warning("packaging.version not available, falling back to simple version comparison")
                
                # Simple version comparison (not as robust)
                if constraint.startswith(">="):
                    return version_str >= constraint[2:]
                elif constraint.startswith(">"):
                    return version_str > constraint[1:]
                elif constraint.startswith("<="):
                    return version_str <= constraint[2:]
                elif constraint.startswith("<"):
                    return version_str < constraint[1:]
                elif constraint.startswith("=="):
                    return version_str == constraint[2:]
                elif constraint.startswith("!="):
                    return version_str != constraint[2:]
                else:
                    # Assume exact version match
                    return version_str == constraint
                
        except Exception as e:
            logger.error(f"Error checking version constraint {version_str} against {constraint}: {e}")
            return False
    
    async def load_plugin(self, plugin_name: str) -> Optional[PluginBase]:
        """
        Load a plugin by name.
        
        Args:
            plugin_name: Name of the plugin to load
            
        Returns:
            Optional[PluginBase]: Loaded plugin instance or None if failed
        """
        if plugin_name not in self.plugins:
            logger.error(f"Plugin not found: {plugin_name}")
            return None
            
        if plugin_name in self.loaded_plugins:
            logger.warning(f"Plugin already loaded: {plugin_name}")
            return self.loaded_plugins[plugin_name]
            
        # Check compatibility
        compatible, error = await self._check_plugin_compatibility(plugin_name)
        if not compatible:
            logger.error(f"Plugin compatibility check failed: {error}")
            return None
            
        try:
            # Create plugin instance
            plugin_class = self.plugins[plugin_name]
            plugin = plugin_class()
            
            # Load dependencies
            for dependency in plugin.metadata.requires:
                dep_name = dependency["name"]
                if dep_name not in self.loaded_plugins:
                    # Try to load the required plugin
                    if dep_name in self.plugins:
                        dep_plugin = await self.load_plugin(dep_name)
                        if not dep_plugin:
                            logger.error(f"Failed to load required plugin: {dep_name}")
                            return None
                    else:
                        logger.error(f"Required plugin not found: {dep_name}")
                        return None
            
            # Try to load optional dependencies
            for dependency in plugin.metadata.optional_requires:
                dep_name = dependency["name"]
                if dep_name not in self.loaded_plugins and dep_name in self.plugins:
                    await self.load_plugin(dep_name)
            
            # Set up plugin context
            plugin.context = {
                "services": self.services,
                "plugin_manager": self
            }
            
            # Load configuration
            config_path = self._get_plugin_config_path(plugin_name)
            if os.path.exists(config_path):
                if not plugin.load_config_from_file(config_path):
                    logger.warning(f"Failed to load configuration for plugin {plugin_name}, using defaults")
                    plugin.set_config(plugin.get_default_config())
            else:
                # Use default configuration
                plugin.set_config(plugin.get_default_config())
                # Save default configuration
                plugin.save_config_to_file(config_path)
            
            # Initialize the plugin
            success = await plugin.initialize()
            if not success:
                logger.error(f"Failed to initialize plugin: {plugin_name}")
                return None
                
            # Register the plugin
            self.loaded_plugins[plugin_name] = plugin
            
            # Register capabilities
            for capability in plugin.metadata.capabilities:
                handler = plugin.get_capability_handler(capability)
                if handler:
                    self.capabilities[capability] = (plugin_name, plugin)
                    logger.info(f"Registered capability: {capability} from {plugin_name}")
            
            # Activate the plugin
            await plugin.activate()
            
            logger.info(f"Loaded plugin: {plugin_name} (v{plugin.metadata.version})")
            return plugin
        except Exception as e:
            logger.error(f"Error loading plugin {plugin_name}: {e}")
            return None
    
    async def unload_plugin(self, plugin_name: str) -> bool:
        """
        Unload a plugin by name.
        
        Args:
            plugin_name: Name of the plugin to unload
            
        Returns:
            bool: True if successful, False otherwise
        """
        if plugin_name not in self.loaded_plugins:
            logger.warning(f"Plugin not loaded: {plugin_name}")
            return False
            
        # Check if other plugins depend on this one
        for name, plugin in self.loaded_plugins.items():
            if name != plugin_name:
                for dependency in plugin.metadata.requires:
                    if dependency["name"] == plugin_name:
                        logger.error(f"Cannot unload {plugin_name}: required by {name}")
                        return False
        
        try:
            plugin = self.loaded_plugins[plugin_name]
            
            # Deactivate the plugin if it's activated
            if plugin.state == PluginState.ACTIVATED:
                await plugin.deactivate()
            
            # Unregister capabilities
            for capability in plugin.metadata.capabilities:
                if capability in self.capabilities:
                    del self.capabilities[capability]
                    logger.info(f"Unregistered capability: {capability}")
            
            # Unregister hooks
            for hook_name in list(self.hooks.keys()):
                self.hooks[hook_name] = [
                    (p, h) for p, h in self.hooks[hook_name] 
                    if p != plugin
                ]
                if not self.hooks[hook_name]:
                    del self.hooks[hook_name]
            
            # Save configuration
            config_path = self._get_plugin_config_path(plugin_name)
            if plugin.config:
                plugin.save_config_to_file(config_path)
            
            # Clean up the plugin
            success = await plugin.cleanup()
            if not success:
                logger.warning(f"Plugin cleanup reported failure: {plugin_name}")
            
            # Remove from loaded plugins
            del self.loaded_plugins[plugin_name]
            
            logger.info(f"Unloaded plugin: {plugin_name}")
            return True
        except Exception as e:
            logger.error(f"Error unloading plugin {plugin_name}: {e}")
            return False
    
    async def load_all_plugins(self) -> Dict[str, PluginBase]:
        """
        Load all discovered plugins.
        
        Returns:
            Dict[str, PluginBase]: Dictionary of loaded plugin instances
        """
        # Discover plugins first
        await self.discover_plugins()
        
        # Sort plugins by dependencies
        sorted_plugins = self._sort_plugins_by_dependencies()
        
        # Load plugins in order
        for plugin_name in sorted_plugins:
            await self.load_plugin(plugin_name)
            
        return self.loaded_plugins
    
    async def unload_all_plugins(self) -> bool:
        """
        Unload all loaded plugins.
        
        Returns:
            bool: True if all plugins were unloaded successfully
        """
        # Sort plugins in reverse dependency order
        sorted_plugins = self._sort_plugins_by_dependencies()
        sorted_plugins.reverse()
        
        # Unload plugins in order
        success = True
        for plugin_name in sorted_plugins:
            if plugin_name in self.loaded_plugins:
                if not await self.unload_plugin(plugin_name):
                    success = False
                    
        return success
    
    def _sort_plugins_by_dependencies(self) -> List[str]:
        """
        Sort plugins by dependencies to determine load order.
        
        Returns:
            List[str]: Sorted list of plugin names
        """
        # Build dependency graph
        graph = {}
        for name, plugin_class in self.plugins.items():
            # Create an instance to get metadata
            try:
                instance = plugin_class()
                requires = [dep["name"] for dep in instance.get_metadata().requires]
                graph[name] = requires
            except Exception as e:
                logger.error(f"Error getting plugin dependencies for {name}: {e}")
                graph[name] = []
        
        # Topological sort
        result = []
        visited = set()
        temp_visited = set()
        
        def visit(node):
            if node in temp_visited:
                # Circular dependency detected
                logger.warning(f"Circular dependency detected involving {node}")
                return
            if node in visited:
                return
                
            temp_visited.add(node)
            
            for dependency in graph.get(node, []):
                if dependency in graph:
                    visit(dependency)
                    
            temp_visited.remove(node)
            visited.add(node)
            result.append(node)
        
        # Visit all nodes
        for node in graph:
            if node not in visited:
                visit(node)
                
        return result
    
    async def execute_capability(self, capability_name: str, **kwargs) -> Any:
        """
        Execute a capability by name.
        
        Args:
            capability_name: Name of the capability to execute
            **kwargs: Arguments to pass to the capability handler
            
        Returns:
            Any: Result of the capability execution
        """
        if capability_name not in self.capabilities:
            logger.error(f"Capability not found: {capability_name}")
            return None
            
        try:
            plugin_name, plugin = self.capabilities[capability_name]
            
            # Check if plugin is activated
            if plugin.state != PluginState.ACTIVATED:
                logger.error(f"Plugin {plugin_name} is not activated, cannot execute capability {capability_name}")
                return None
                
            handler = plugin.get_capability_handler(capability_name)
            
            if handler:
                logger.info(f"Executing capability: {capability_name} from {plugin_name}")
                return await handler(**kwargs)
            else:
                logger.error(f"Handler not found for capability: {capability_name}")
                return None
        except Exception as e:
            logger.error(f"Error executing capability {capability_name}: {e}")
            return None
    
    async def register_hook(self, plugin_name: str, hook_name: str, handler: Callable) -> bool:
        """
        Register a hook handler for a plugin.
        
        Args:
            plugin_name: Name of the plugin
            hook_name: Name of the hook
            handler: Function to call when the hook is triggered
            
        Returns:
            bool: True if registration was successful
        """
        if plugin_name not in self.loaded_plugins:
            logger.error(f"Plugin not loaded: {plugin_name}")
            return False
            
        plugin = self.loaded_plugins[plugin_name]
        
        if hook_name not in self.hooks:
            self.hooks[hook_name] = []
            
        self.hooks[hook_name].append((plugin, handler))
        logger.info(f"Registered hook {hook_name} for plugin {plugin_name}")
        return True
    
    async def trigger_hook(self, hook_name: str, **kwargs) -> List[Any]:
        """
        Trigger a hook and collect results from all handlers.
        
        Args:
            hook_name: Name of the hook to trigger
            **kwargs: Arguments to pass to the hook handlers
            
        Returns:
            List[Any]: Results from all hook handlers
        """
        if hook_name not in self.hooks:
            logger.debug(f"No handlers registered for hook: {hook_name}")
            return []
            
        results = []
        for plugin, handler in self.hooks[hook_name]:
            # Only trigger hooks for activated plugins
            if plugin.state == PluginState.ACTIVATED:
                try:
                    logger.debug(f"Triggering hook {hook_name} for plugin {plugin.metadata.name}")
                    result = await handler(**kwargs)
                    results.append(result)
                except Exception as e:
                    logger.error(f"Error in hook handler for {hook_name} in plugin {plugin.metadata.name}: {e}")
                    
        return results
    
    async def get_plugin_info(self, plugin_name: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a plugin.
        
        Args:
            plugin_name: Name of the plugin
            
        Returns:
            Optional[Dict[str, Any]]: Plugin information or None if not found
        """
        if plugin_name not in self.plugins:
            logger.error(f"Plugin not found: {plugin_name}")
            return None
            
        try:
            plugin_class = self.plugins[plugin_name]
            instance = plugin_class()
            metadata = instance.get_metadata()
            
            # Check if plugin is loaded
            is_loaded = plugin_name in self.loaded_plugins
            state = self.loaded_plugins[plugin_name].state if is_loaded else PluginState.DISCOVERED
            
            return {
                "name": metadata.name,
                "version": metadata.version,
                "description": metadata.description,
                "author": metadata.author,
                "website": metadata.website,
                "license": metadata.license,
                "requires": metadata.requires,
                "optional_requires": metadata.optional_requires,
                "conflicts": metadata.conflicts,
                "tags": metadata.tags,
                "capabilities": metadata.capabilities,
                "category": metadata.category,
                "min_system_version": metadata.min_system_version,
                "loaded": is_loaded,
                "state": state
            }
        except Exception as e:
            logger.error(f"Error getting plugin info for {plugin_name}: {e}")
            return None
    
    async def get_all_plugin_info(self) -> Dict[str, Dict[str, Any]]:
        """
        Get information about all discovered plugins.
        
        Returns:
            Dict[str, Dict[str, Any]]: Dictionary of plugin name to plugin information
        """
        result = {}
        for plugin_name in self.plugins:
            info = await self.get_plugin_info(plugin_name)
            if info:
                result[plugin_name] = info
                
        return result
    
    async def reload_plugin(self, plugin_name: str) -> Optional[PluginBase]:
        """
        Reload a plugin by name.
        
        Args:
            plugin_name: Name of the plugin to reload
            
        Returns:
            Optional[PluginBase]: Reloaded plugin instance or None if failed
        """
        if plugin_name not in self.plugins:
            logger.error(f"Plugin not found: {plugin_name}")
            return None
            
        # Unload the plugin if it's loaded
        if plugin_name in self.loaded_plugins:
            if not await self.unload_plugin(plugin_name):
                logger.error(f"Failed to unload plugin: {plugin_name}")
                return None
        
        # Reload the module
        if plugin_name in self.plugin_modules:
            try:
                module = self.plugin_modules[plugin_name]
                importlib.reload(module)
                
                # Find plugin class in the reloaded module
                for name, obj in inspect.getmembers(module):
                    if (inspect.isclass(obj) and 
                        issubclass(obj, PluginBase) and 
                        obj != PluginBase):
                        
                        self.plugins[plugin_name] = obj
                        break
            except Exception as e:
                logger.error(f"Error reloading plugin module {plugin_name}: {e}")
                return None
        
        # Load the plugin
        return await self.load_plugin(plugin_name)
    
    async def check_plugin_updates(self) -> Dict[str, Dict[str, Any]]:
        """
        Check for updates to installed plugins.
        
        Returns:
            Dict[str, Dict[str, Any]]: Dictionary of plugin name to update information
        """
        # This is a placeholder implementation
        # In a real system, you would check a plugin repository or registry
        updates = {}
        for plugin_name, plugin_class in self.plugins.items():
            try:
                instance = plugin_class()
                metadata = instance.get_metadata()
                
                # Simulate checking for updates
                # In a real system, you would check against a registry
                updates[plugin_name] = {
                    "current_version": metadata.version,
                    "latest_version": metadata.version,  # Same in this placeholder
                    "update_available": False,
                    "update_url": None
                }
            except Exception as e:
                logger.error(f"Error checking updates for plugin {plugin_name}: {e}")
                
        return updates
    
    async def activate_plugin(self, plugin_name: str) -> bool:
        """
        Activate a loaded plugin.
        
        Args:
            plugin_name: Name of the plugin to activate
            
        Returns:
            bool: True if activation was successful
        """
        if plugin_name not in self.loaded_plugins:
            logger.error(f"Plugin not loaded: {plugin_name}")
            return False
            
        plugin = self.loaded_plugins[plugin_name]
        return await plugin.activate()
    
    async def deactivate_plugin(self, plugin_name: str) -> bool:
        """
        Deactivate a loaded plugin.
        
        Args:
            plugin_name: Name of the plugin to deactivate
            
        Returns:
            bool: True if deactivation was successful
        """
        if plugin_name not in self.loaded_plugins:
            logger.error(f"Plugin not loaded: {plugin_name}")
            return False
            
        plugin = self.loaded_plugins[plugin_name]
        return await plugin.deactivate()
    
    async def get_plugin_config(self, plugin_name: str) -> Optional[Dict[str, Any]]:
        """
        Get the configuration for a plugin.
        
        Args:
            plugin_name: Name of the plugin
            
        Returns:
            Optional[Dict[str, Any]]: Plugin configuration or None if not found
        """
        if plugin_name not in self.loaded_plugins:
            logger.error(f"Plugin not loaded: {plugin_name}")
            return None
            
        plugin = self.loaded_plugins[plugin_name]
        if plugin.config:
            return plugin.config.dict()
        return None
    
    async def set_plugin_config(self, plugin_name: str, config: Dict[str, Any]) -> bool:
        """
        Set the configuration for a plugin.
        
        Args:
            plugin_name: Name of the plugin
            config: Configuration values
            
        Returns:
            bool: True if configuration was set successfully
        """
        if plugin_name not in self.loaded_plugins:
            logger.error(f"Plugin not loaded: {plugin_name}")
            return False
            
        plugin = self.loaded_plugins[plugin_name]
        if plugin.set_config(config):
            # Save configuration to file
            config_path = self._get_plugin_config_path(plugin_name)
            return plugin.save_config_to_file(config_path)
        return False

# Singleton instance
_plugin_manager = None

def get_plugin_manager(plugin_dirs: Optional[List[str]] = None, config_dir: Optional[str] = None) -> PluginManager:
    """
    Get or create the plugin manager singleton.
    
    Args:
        plugin_dirs: List of directories to search for plugins
        config_dir: Directory to store plugin configurations
        
    Returns:
        PluginManager: Plugin manager instance
    """
    global _plugin_manager
    if _plugin_manager is None:
        _plugin_manager = PluginManager(plugin_dirs, config_dir)
    return _plugin_manager