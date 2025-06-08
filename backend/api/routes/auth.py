"""
Authentication routes for the AI Assistant.
Provides endpoints for user authentication and token management.
"""

from datetime import timedelta
from typing import Dict, Optional

import structlog
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field

from backend.core.config import settings
from backend.core.security import (
    Role,
    User,
    create_access_token,
    get_current_active_user,
    get_current_user,
    get_password_hash,
    revoke_token,
    verify_password,
)
from backend.core.security_logging import security_logger

# Setup logging
logger = structlog.get_logger(__name__)

# Create router
router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

# OAuth2 scheme
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/v1/auth/token")


# Models
class Token(BaseModel):
    """Token response model."""
    access_token: str
    token_type: str
    expires_in: int
    role: str


class TokenData(BaseModel):
    """Token data model."""
    username: Optional[str] = None
    scopes: list[str] = []


class UserCreate(BaseModel):
    """User creation model."""
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., regex=r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None


class UserResponse(BaseModel):
    """User response model."""
    username: str
    email: str
    full_name: Optional[str] = None
    role: str
    disabled: bool = False


# Fake user database for demonstration
# In a real application, this would be stored in a database
fake_users_db = {
    "admin": {
        "username": "admin",
        "email": "admin@example.com",
        "full_name": "Admin User",
        "hashed_password": get_password_hash("adminpassword"),
        "role": Role.ADMIN,
        "disabled": False,
    },
    "user": {
        "username": "user",
        "email": "user@example.com",
        "full_name": "Regular User",
        "hashed_password": get_password_hash("userpassword"),
        "role": Role.USER,
        "disabled": False,
    },
    "agent": {
        "username": "agent",
        "email": "agent@example.com",
        "full_name": "Agent User",
        "hashed_password": get_password_hash("agentpassword"),
        "role": Role.AGENT,
        "disabled": False,
    },
}


def get_user(username: str) -> Optional[Dict]:
    """
    Get a user from the database.
    
    Args:
        username: Username to look up
        
    Returns:
        User data or None if not found
    """
    if username in fake_users_db:
        user_data = fake_users_db[username]
        return user_data
    return None


def authenticate_user(username: str, password: str) -> Optional[User]:
    """
    Authenticate a user.
    
    Args:
        username: Username to authenticate
        password: Password to verify
        
    Returns:
        User object if authentication successful, None otherwise
    """
    user_data = get_user(username)
    if not user_data:
        return None
    
    if not verify_password(password, user_data["hashed_password"]):
        return None
    
    return User(
        username=user_data["username"],
        email=user_data["email"],
        full_name=user_data["full_name"],
        role=user_data["role"],
        disabled=user_data["disabled"],
    )


@router.post("/token", response_model=Token)
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
):
    """
    Authenticate user and issue JWT token.
    
    Args:
        request: FastAPI request object
        form_data: OAuth2 form data with username and password
        
    Returns:
        JWT token response
        
    Raises:
        HTTPException: If authentication fails
    """
    user = authenticate_user(form_data.username, form_data.password)
    if not user:
        # Log failed authentication
        security_logger.log_auth_failure(
            user_id=form_data.username,
            ip_address=request.client.host,
            reason="Invalid username or password",
        )
        
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Determine scopes based on role
    scopes = []
    if user.role == Role.ADMIN:
        scopes = ["admin", "user", "read", "write"]
    elif user.role == Role.USER:
        scopes = ["user", "read", "write"]
    elif user.role == Role.AGENT:
        scopes = ["agent", "read"]
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username},
        expires_delta=access_token_expires,
        scopes=scopes,
        role=user.role,
    )
    
    # Log successful authentication
    security_logger.log_auth_success(
        user_id=user.username,
        ip_address=request.client.host,
    )
    
    # Log token issuance
    security_logger.log_token_issued(
        user_id=user.username,
        ip_address=request.client.host,
        token_id=f"{int(time.time())}_{user.username}",
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "role": user.role,
    }


@router.post("/revoke", status_code=status.HTTP_200_OK)
async def revoke_access_token(
    request: Request,
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
):
    """
    Revoke an access token.
    
    Args:
        request: FastAPI request object
        token: JWT token to revoke
        current_user: Current authenticated user
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If token revocation fails
    """
    success = revoke_token(token)
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to revoke token",
        )
    
    # Log token revocation
    security_logger.log_token_revoked(
        user_id=current_user.username,
        token_id=f"token_{current_user.username}",
    )
    
    return {"message": "Token revoked successfully"}


@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: User = Depends(get_current_active_user)):
    """
    Get current user information.
    
    Args:
        current_user: Current authenticated user
        
    Returns:
        User information
    """
    return {
        "username": current_user.username,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
        "disabled": current_user.disabled,
    }


# Import time module for token issuance logging
import time