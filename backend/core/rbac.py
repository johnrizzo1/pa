"""
Role-Based Access Control (RBAC) module for the AI Assistant.
Provides comprehensive role and permission management.
"""

from enum import Enum
from typing import Dict, List, Optional, Set, Union, Any, Callable
import functools

import structlog
from fastapi import Depends, HTTPException, Request, status

from backend.core.security import Role, User, get_current_user
from backend.core.security_logging import security_logger

# Setup logging
logger = structlog.get_logger(__name__)


class Permission(str, Enum):
    """Permissions for fine-grained access control."""
    # Memory permissions
    MEMORY_READ = "memory:read"
    MEMORY_WRITE = "memory:write"
    MEMORY_DELETE = "memory:delete"
    MEMORY_ADMIN = "memory:admin"
    
    # Agent permissions
    AGENT_READ = "agent:read"
    AGENT_WRITE = "agent:write"
    AGENT_DELETE = "agent:delete"
    AGENT_ADMIN = "agent:admin"
    
    # MCP permissions
    MCP_READ = "mcp:read"
    MCP_EXECUTE = "mcp:execute"
    MCP_ADMIN = "mcp:admin"
    
    # System permissions
    SYSTEM_READ = "system:read"
    SYSTEM_WRITE = "system:write"
    SYSTEM_ADMIN = "system:admin"
    
    # User permissions
    USER_READ = "user:read"
    USER_WRITE = "user:write"
    USER_DELETE = "user:delete"
    USER_ADMIN = "user:admin"


class Resource(str, Enum):
    """Resource types for access control."""
    MEMORY = "memory"
    AGENT = "agent"
    MCP = "mcp"
    SYSTEM = "system"
    USER = "user"


class Action(str, Enum):
    """Actions that can be performed on resources."""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    EXECUTE = "execute"
    ADMIN = "admin"


class RBACManager:
    """
    Role-Based Access Control manager.
    Manages roles, permissions, and access control.
    """
    
    def __init__(self):
        """Initialize the RBAC manager."""
        self.logger = logger
        
        # Role to permissions mapping
        self.role_permissions: Dict[Role, Set[Permission]] = {
            Role.ADMIN: {
                # Admin has all permissions
                Permission.MEMORY_READ, Permission.MEMORY_WRITE, Permission.MEMORY_DELETE, Permission.MEMORY_ADMIN,
                Permission.AGENT_READ, Permission.AGENT_WRITE, Permission.AGENT_DELETE, Permission.AGENT_ADMIN,
                Permission.MCP_READ, Permission.MCP_EXECUTE, Permission.MCP_ADMIN,
                Permission.SYSTEM_READ, Permission.SYSTEM_WRITE, Permission.SYSTEM_ADMIN,
                Permission.USER_READ, Permission.USER_WRITE, Permission.USER_DELETE, Permission.USER_ADMIN,
            },
            Role.USER: {
                # Regular user permissions
                Permission.MEMORY_READ, Permission.MEMORY_WRITE, Permission.MEMORY_DELETE,
                Permission.AGENT_READ, Permission.AGENT_WRITE,
                Permission.MCP_READ, Permission.MCP_EXECUTE,
                Permission.SYSTEM_READ,
                Permission.USER_READ,
            },
            Role.AGENT: {
                # Agent permissions
                Permission.MEMORY_READ, Permission.MEMORY_WRITE,
                Permission.AGENT_READ,
                Permission.MCP_READ, Permission.MCP_EXECUTE,
                Permission.SYSTEM_READ,
            },
            Role.SYSTEM: {
                # System permissions
                Permission.MEMORY_READ, Permission.MEMORY_WRITE, Permission.MEMORY_DELETE, Permission.MEMORY_ADMIN,
                Permission.AGENT_READ, Permission.AGENT_WRITE, Permission.AGENT_DELETE, Permission.AGENT_ADMIN,
                Permission.MCP_READ, Permission.MCP_EXECUTE, Permission.MCP_ADMIN,
                Permission.SYSTEM_READ, Permission.SYSTEM_WRITE, Permission.SYSTEM_ADMIN,
            },
            Role.GUEST: {
                # Guest permissions
                Permission.MEMORY_READ,
                Permission.AGENT_READ,
                Permission.MCP_READ,
                Permission.SYSTEM_READ,
            },
        }
        
        # Resource to permission mapping
        self.resource_permissions: Dict[Resource, Dict[Action, Permission]] = {
            Resource.MEMORY: {
                Action.READ: Permission.MEMORY_READ,
                Action.WRITE: Permission.MEMORY_WRITE,
                Action.DELETE: Permission.MEMORY_DELETE,
                Action.ADMIN: Permission.MEMORY_ADMIN,
            },
            Resource.AGENT: {
                Action.READ: Permission.AGENT_READ,
                Action.WRITE: Permission.AGENT_WRITE,
                Action.DELETE: Permission.AGENT_DELETE,
                Action.ADMIN: Permission.AGENT_ADMIN,
            },
            Resource.MCP: {
                Action.READ: Permission.MCP_READ,
                Action.EXECUTE: Permission.MCP_EXECUTE,
                Action.ADMIN: Permission.MCP_ADMIN,
            },
            Resource.SYSTEM: {
                Action.READ: Permission.SYSTEM_READ,
                Action.WRITE: Permission.SYSTEM_WRITE,
                Action.ADMIN: Permission.SYSTEM_ADMIN,
            },
            Resource.USER: {
                Action.READ: Permission.USER_READ,
                Action.WRITE: Permission.USER_WRITE,
                Action.DELETE: Permission.USER_DELETE,
                Action.ADMIN: Permission.USER_ADMIN,
            },
        }
        
        # Custom role permissions (for dynamic role assignment)
        self.custom_role_permissions: Dict[str, Set[Permission]] = {}
    
    def has_permission(self, role: Role, permission: Permission) -> bool:
        """
        Check if a role has a specific permission.
        
        Args:
            role: User role
            permission: Permission to check
            
        Returns:
            True if the role has the permission, False otherwise
        """
        if role in self.role_permissions:
            return permission in self.role_permissions[role]
        return False
    
    def has_resource_permission(self, role: Role, resource: Resource, action: Action) -> bool:
        """
        Check if a role has permission to perform an action on a resource.
        
        Args:
            role: User role
            resource: Resource to access
            action: Action to perform
            
        Returns:
            True if the role has permission, False otherwise
        """
        if resource in self.resource_permissions and action in self.resource_permissions[resource]:
            permission = self.resource_permissions[resource][action]
            return self.has_permission(role, permission)
        return False
    
    def add_permission_to_role(self, role: Role, permission: Permission):
        """
        Add a permission to a role.
        
        Args:
            role: Role to modify
            permission: Permission to add
        """
        if role in self.role_permissions:
            self.role_permissions[role].add(permission)
            self.logger.info(f"Added permission {permission} to role {role}")
    
    def remove_permission_from_role(self, role: Role, permission: Permission):
        """
        Remove a permission from a role.
        
        Args:
            role: Role to modify
            permission: Permission to remove
        """
        if role in self.role_permissions and permission in self.role_permissions[role]:
            self.role_permissions[role].remove(permission)
            self.logger.info(f"Removed permission {permission} from role {role}")
    
    def create_custom_role(self, role_name: str, permissions: List[Permission]):
        """
        Create a custom role with specific permissions.
        
        Args:
            role_name: Name of the custom role
            permissions: List of permissions for the role
        """
        self.custom_role_permissions[role_name] = set(permissions)
        self.logger.info(f"Created custom role {role_name} with {len(permissions)} permissions")
    
    def get_role_permissions(self, role: Union[Role, str]) -> Set[Permission]:
        """
        Get all permissions for a role.
        
        Args:
            role: Role to get permissions for (built-in or custom)
            
        Returns:
            Set of permissions for the role
        """
        if isinstance(role, Role) and role in self.role_permissions:
            return self.role_permissions[role]
        elif isinstance(role, str) and role in self.custom_role_permissions:
            return self.custom_role_permissions[role]
        return set()


# Create global instance
rbac_manager = RBACManager()


def get_rbac_manager() -> RBACManager:
    """Get the RBAC manager instance."""
    return rbac_manager


def require_permission(permission: Permission):
    """
    Dependency for requiring a specific permission.
    
    Args:
        permission: Required permission
        
    Returns:
        Dependency function
    """
    def dependency(
        request: Request,
        current_user: User = Depends(get_current_user),
    ) -> User:
        if not rbac_manager.has_permission(current_user.role, permission):
            # Log access denied
            security_logger.log_access_denied(
                user_id=current_user.username,
                ip_address=request.client.host if request.client else "unknown",
                resource=request.url.path,
                required_permission=permission,
            )
            
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {permission} required",
            )
        return current_user
    
    return dependency


def require_resource_permission(resource: Resource, action: Action):
    """
    Dependency for requiring permission to perform an action on a resource.
    
    Args:
        resource: Resource to access
        action: Action to perform
        
    Returns:
        Dependency function
    """
    def dependency(
        request: Request,
        current_user: User = Depends(get_current_user),
    ) -> User:
        if not rbac_manager.has_resource_permission(current_user.role, resource, action):
            # Get the required permission
            permission = rbac_manager.resource_permissions[resource][action]
            
            # Log access denied
            security_logger.log_access_denied(
                user_id=current_user.username,
                ip_address=request.client.host if request.client else "unknown",
                resource=f"{resource}:{request.url.path}",
                required_permission=str(permission),
            )
            
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied: {permission} required",
            )
        return current_user
    
    return dependency


def rbac_protected(resource: Resource, action: Action):
    """
    Decorator for protecting routes with RBAC.
    
    Args:
        resource: Resource to access
        action: Action to perform
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        async def wrapper(
            request: Request,
            current_user: User = Depends(get_current_user),
            *args, **kwargs
        ):
            if not rbac_manager.has_resource_permission(current_user.role, resource, action):
                # Get the required permission
                permission = rbac_manager.resource_permissions[resource][action]
                
                # Log access denied
                security_logger.log_access_denied(
                    user_id=current_user.username,
                    ip_address=request.client.host if request.client else "unknown",
                    resource=f"{resource}:{request.url.path}",
                    required_permission=str(permission),
                )
                
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Permission denied: {permission} required",
                )
            
            return await func(request=request, current_user=current_user, *args, **kwargs)
        
        return wrapper
    
    return decorator