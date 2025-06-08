"""
Security module for the AI Assistant.
Provides authentication, authorization, and other security features.
"""

import time
from datetime import datetime, timedelta
from enum import Enum
from typing import Dict, List, Optional, Union, Any

import structlog
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import OAuth2PasswordBearer, SecurityScopes
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel, Field, ValidationError

from backend.core.config import settings

# Setup logging
logger = structlog.get_logger(__name__)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme for token authentication
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="api/v1/auth/token",
    scopes={
        "admin": "Full access to all resources",
        "user": "Standard user access",
        "agent": "Agent-specific operations",
        "read": "Read-only access",
        "write": "Write access",
    },
)


class Role(str, Enum):
    """User roles for RBAC."""
    ADMIN = "admin"
    USER = "user"
    AGENT = "agent"
    SYSTEM = "system"
    GUEST = "guest"


class Permission(str, Enum):
    """Permissions for fine-grained access control."""
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    EXECUTE = "execute"
    MANAGE = "manage"


class RolePermissions:
    """Role-based permission mappings."""
    MAPPINGS = {
        Role.ADMIN: [
            Permission.READ,
            Permission.WRITE,
            Permission.DELETE,
            Permission.EXECUTE,
            Permission.MANAGE,
        ],
        Role.USER: [
            Permission.READ,
            Permission.WRITE,
            Permission.EXECUTE,
        ],
        Role.AGENT: [
            Permission.READ,
            Permission.EXECUTE,
        ],
        Role.SYSTEM: [
            Permission.READ,
            Permission.WRITE,
            Permission.EXECUTE,
            Permission.MANAGE,
        ],
        Role.GUEST: [
            Permission.READ,
        ],
    }

    @classmethod
    def get_permissions(cls, role: Role) -> List[Permission]:
        """Get permissions for a role."""
        return cls.MAPPINGS.get(role, [])

    @classmethod
    def has_permission(cls, role: Role, permission: Permission) -> bool:
        """Check if a role has a specific permission."""
        return permission in cls.get_permissions(role)


class TokenData(BaseModel):
    """JWT token data."""
    sub: str
    scopes: List[str] = []
    role: Role
    exp: int
    jti: str  # JWT ID for token tracking/revocation


class User(BaseModel):
    """User model for authentication."""
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    disabled: bool = False
    role: Role = Role.USER


class TokenBlacklist:
    """Simple in-memory token blacklist for revoked tokens."""
    _blacklist: Dict[str, int] = {}  # jti -> expiration timestamp

    @classmethod
    def add(cls, jti: str, exp: int):
        """Add a token to the blacklist."""
        cls._blacklist[jti] = exp
        cls._cleanup()

    @classmethod
    def is_blacklisted(cls, jti: str) -> bool:
        """Check if a token is blacklisted."""
        cls._cleanup()
        return jti in cls._blacklist

    @classmethod
    def _cleanup(cls):
        """Remove expired tokens from blacklist."""
        now = int(time.time())
        expired = [jti for jti, exp in cls._blacklist.items() if exp < now]
        for jti in expired:
            cls._blacklist.pop(jti, None)


class SecurityEvents:
    """Security event logging."""
    @staticmethod
    def log_auth_success(username: str, ip: str):
        """Log successful authentication."""
        logger.info(
            "Authentication successful",
            username=username,
            ip=ip,
            event_type="auth_success",
        )

    @staticmethod
    def log_auth_failure(username: str, ip: str, reason: str):
        """Log failed authentication."""
        logger.warning(
            "Authentication failed",
            username=username,
            ip=ip,
            reason=reason,
            event_type="auth_failure",
        )

    @staticmethod
    def log_access_denied(username: str, ip: str, resource: str, required_permission: str):
        """Log access denied event."""
        logger.warning(
            "Access denied",
            username=username,
            ip=ip,
            resource=resource,
            required_permission=required_permission,
            event_type="access_denied",
        )

    @staticmethod
    def log_token_revoked(token_id: str, username: str):
        """Log token revocation."""
        logger.info(
            "Token revoked",
            token_id=token_id,
            username=username,
            event_type="token_revoked",
        )


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against a hash."""
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Generate password hash."""
    return pwd_context.hash(password)


def create_access_token(
    data: dict,
    expires_delta: Optional[timedelta] = None,
    scopes: List[str] = None,
    role: Role = Role.USER,
) -> str:
    """Create a new JWT token."""
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    # Add standard claims
    to_encode.update({
        "exp": expire.timestamp(),
        "iat": datetime.utcnow().timestamp(),
        "jti": f"{int(time.time())}_{data.get('sub', '')}",
        "scopes": scopes or [],
        "role": role,
    })
    
    # Create token
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    
    return encoded_jwt


def revoke_token(token: str) -> bool:
    """Revoke a JWT token by adding it to the blacklist."""
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        jti = payload.get("jti")
        exp = payload.get("exp")
        
        if jti and exp:
            TokenBlacklist.add(jti, exp)
            SecurityEvents.log_token_revoked(jti, payload.get("sub", "unknown"))
            return True
        
        return False
    except JWTError:
        return False


async def get_current_user(
    security_scopes: SecurityScopes,
    token: str = Depends(oauth2_scheme),
) -> User:
    """Get the current authenticated user from a JWT token."""
    if security_scopes.scopes:
        authenticate_value = f'Bearer scope="{security_scopes.scope_str}"'
    else:
        authenticate_value = "Bearer"
    
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": authenticate_value},
    )
    
    try:
        # Decode JWT token
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        # Extract token data
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
        
        token_scopes = payload.get("scopes", [])
        role = payload.get("role", Role.USER)
        jti = payload.get("jti")
        
        # Check if token is blacklisted
        if jti and TokenBlacklist.is_blacklisted(jti):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
                headers={"WWW-Authenticate": authenticate_value},
            )
        
        token_data = TokenData(
            sub=username,
            scopes=token_scopes,
            role=role,
            exp=payload.get("exp", 0),
            jti=jti or "",
        )
    except (JWTError, ValidationError):
        raise credentials_exception
    
    # Check scopes
    for scope in security_scopes.scopes:
        if scope not in token_data.scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Not enough permissions. Required scope: {scope}",
                headers={"WWW-Authenticate": authenticate_value},
            )
    
    # In a real application, you would fetch the user from the database
    # For now, we'll create a user object from the token data
    user = User(
        username=token_data.sub,
        role=token_data.role,
    )
    
    return user


def get_current_active_user(
    current_user: User = Security(get_current_user, scopes=["user"])
) -> User:
    """Get the current active user."""
    if current_user.disabled:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


def get_admin_user(
    current_user: User = Security(get_current_user, scopes=["admin"])
) -> User:
    """Get the current admin user."""
    if current_user.role != Role.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return current_user


def require_permission(permission: Permission):
    """Dependency for requiring a specific permission."""
    def _require_permission(current_user: User = Depends(get_current_user)) -> User:
        if not RolePermissions.has_permission(current_user.role, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission {permission} required",
            )
        return current_user
    return _require_permission


# IP-based rate limiting
class IPRateLimit:
    """IP-based rate limiting."""
    _limits: Dict[str, Dict[str, Any]] = {}
    
    @classmethod
    def check_rate_limit(cls, ip: str, limit: int = 100, window: int = 60) -> bool:
        """Check if an IP has exceeded its rate limit."""
        now = time.time()
        
        if ip not in cls._limits:
            cls._limits[ip] = {
                "count": 1,
                "window_start": now,
            }
            return True
        
        ip_data = cls._limits[ip]
        
        # Reset window if needed
        if now - ip_data["window_start"] > window:
            ip_data["count"] = 1
            ip_data["window_start"] = now
            return True
        
        # Check if limit reached
        if ip_data["count"] >= limit:
            return False
        
        # Increment count
        ip_data["count"] += 1
        return True