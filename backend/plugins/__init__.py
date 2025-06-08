"""
Plugin system package for the AI Assistant.
"""

from backend.plugins.manager import get_plugin_manager, PluginManager
from backend.plugins.base import PluginBase, PluginMetadata

__all__ = ["get_plugin_manager", "PluginManager", "PluginBase", "PluginMetadata"]