"""
Advanced rate limiting middleware for the AI Assistant.
Provides IP-based, user-based, and endpoint-based rate limiting.
"""

import time
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, List, Optional, Set, Tuple, Union, Any
import asyncio
import ipaddress

import structlog
from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from starlette.middleware.base import BaseHTTPMiddleware

from backend.core.config import settings
from backend.core.security_logging import security_logger, SecurityEventType, SecurityEventSeverity

# Setup logging
logger = structlog.get_logger(__name__)


class RateLimitStrategy(str, Enum):
    """Rate limiting strategies."""
    FIXED_WINDOW = "fixed_window"
    SLIDING_WINDOW = "sliding_window"
    TOKEN_BUCKET = "token_bucket"
    LEAKY_BUCKET = "leaky_bucket"


class RateLimitScope(str, Enum):
    """Rate limiting scopes."""
    IP = "ip"
    USER = "user"
    ENDPOINT = "endpoint"
    COMBINED = "combined"


class RateLimitTier(str, Enum):
    """Rate limit tiers for different user types."""
    DEFAULT = "default"
    BASIC = "basic"
    PREMIUM = "premium"
    ADMIN = "admin"
    SYSTEM = "system"


class RateLimitConfig:
    """Rate limit configuration."""
    
    def __init__(
        self,
        requests: int,
        period: int,
        strategy: RateLimitStrategy = RateLimitStrategy.SLIDING_WINDOW,
        scope: RateLimitScope = RateLimitScope.IP,
    ):
        """
        Initialize rate limit configuration.
        
        Args:
            requests: Maximum number of requests allowed
            period: Time period in seconds
            strategy: Rate limiting strategy
            scope: Rate limiting scope
        """
        self.requests = requests
        self.period = period
        self.strategy = strategy
        self.scope = scope


class RateLimiter:
    """
    Advanced rate limiter with multiple strategies and scopes.
    """
    
    def __init__(self):
        """Initialize the rate limiter."""
        self.logger = logger
        
        # Default rate limits for different tiers
        self.tier_limits: Dict[RateLimitTier, RateLimitConfig] = {
            RateLimitTier.DEFAULT: RateLimitConfig(
                requests=100,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.IP,
            ),
            RateLimitTier.BASIC: RateLimitConfig(
                requests=300,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.USER,
            ),
            RateLimitTier.PREMIUM: RateLimitConfig(
                requests=1000,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.USER,
            ),
            RateLimitTier.ADMIN: RateLimitConfig(
                requests=5000,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.USER,
            ),
            RateLimitTier.SYSTEM: RateLimitConfig(
                requests=10000,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.USER,
            ),
        }
        
        # Endpoint-specific rate limits
        self.endpoint_limits: Dict[str, RateLimitConfig] = {
            # Memory endpoints
            "/api/v1/memory/entries": RateLimitConfig(
                requests=50,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.COMBINED,
            ),
            "/api/v1/memory/search": RateLimitConfig(
                requests=30,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.COMBINED,
            ),
            
            # Agent endpoints
            "/api/v1/agents": RateLimitConfig(
                requests=20,
                period=60,
                strategy=RateLimitStrategy.SLIDING_WINDOW,
                scope=RateLimitScope.COMBINED,
            ),
            
            # MCP endpoints
            "/api/v1/mcp/tools/execute": RateLimitConfig(
                requests=10,
                period=60,
                strategy=RateLimitStrategy.TOKEN_BUCKET,
                scope=RateLimitScope.COMBINED,
            ),
        }
        
        # Storage for different rate limiting strategies
        self.fixed_window_counters: Dict[str, Dict[str, Any]] = {}
        self.sliding_window_requests: Dict[str, List[float]] = {}
        self.token_buckets: Dict[str, Dict[str, Any]] = {}
        self.leaky_buckets: Dict[str, Dict[str, Any]] = {}
        
        # Whitelist and blacklist
        self.ip_whitelist: Set[str] = set()
        self.ip_blacklist: Set[str] = set()
        self.user_whitelist: Set[str] = set()
        self.user_blacklist: Set[str] = set()
        
        # Lock for thread safety
        self.lock = asyncio.Lock()
    
    async def is_rate_limited(
        self,
        key: str,
        config: RateLimitConfig,
    ) -> Tuple[bool, Dict[str, Any]]:
        """
        Check if a request is rate limited.
        
        Args:
            key: Rate limit key (IP, user ID, endpoint, etc.)
            config: Rate limit configuration
            
        Returns:
            Tuple of (is_limited, limit_info)
        """
        async with self.lock:
            if config.strategy == RateLimitStrategy.FIXED_WINDOW:
                return await self._check_fixed_window(key, config)
            elif config.strategy == RateLimitStrategy.SLIDING_WINDOW:
                return await self._check_sliding_window(key, config)
            elif config.strategy == RateLimitStrategy.TOKEN_BUCKET:
                return await self._check_token_bucket(key, config)
            elif config.strategy == RateLimitStrategy.LEAKY_BUCKET:
                return await self._check_leaky_bucket(key, config)
            else:
                # Default to sliding window
                return await self._check_sliding_window(key, config)
    
    async def _check_fixed_window(
        self,
        key: str,
        config: RateLimitConfig,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check rate limit using fixed window strategy."""
        now = int(time.time())
        window_start = now - (now % config.period)
        window_key = f"{key}:{window_start}"
        
        if window_key not in self.fixed_window_counters:
            self.fixed_window_counters[window_key] = {
                "count": 0,
                "window_start": window_start,
                "window_end": window_start + config.period,
            }
        
        counter = self.fixed_window_counters[window_key]
        
        # Clean up old windows
        for old_key in list(self.fixed_window_counters.keys()):
            if old_key.startswith(f"{key}:") and old_key != window_key:
                self.fixed_window_counters.pop(old_key, None)
        
        # Check if limit exceeded
        is_limited = counter["count"] >= config.requests
        
        # Increment counter if not limited
        if not is_limited:
            counter["count"] += 1
        
        # Calculate remaining requests and reset time
        remaining = max(0, config.requests - counter["count"])
        reset_time = counter["window_end"]
        
        return is_limited, {
            "limit": config.requests,
            "remaining": remaining,
            "reset": reset_time,
            "window": config.period,
        }
    
    async def _check_sliding_window(
        self,
        key: str,
        config: RateLimitConfig,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check rate limit using sliding window strategy."""
        now = time.time()
        window_start = now - config.period
        
        if key not in self.sliding_window_requests:
            self.sliding_window_requests[key] = []
        
        # Remove requests outside the window
        self.sliding_window_requests[key] = [
            t for t in self.sliding_window_requests[key] if t > window_start
        ]
        
        # Check if limit exceeded
        is_limited = len(self.sliding_window_requests[key]) >= config.requests
        
        # Add current request if not limited
        if not is_limited:
            self.sliding_window_requests[key].append(now)
        
        # Calculate remaining requests and reset time
        remaining = max(0, config.requests - len(self.sliding_window_requests[key]))
        
        # Calculate reset time (when the oldest request will expire)
        if self.sliding_window_requests[key]:
            oldest_request = min(self.sliding_window_requests[key])
            reset_time = int(oldest_request + config.period)
        else:
            reset_time = int(now + config.period)
        
        return is_limited, {
            "limit": config.requests,
            "remaining": remaining,
            "reset": reset_time,
            "window": config.period,
        }
    
    async def _check_token_bucket(
        self,
        key: str,
        config: RateLimitConfig,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check rate limit using token bucket strategy."""
        now = time.time()
        
        if key not in self.token_buckets:
            self.token_buckets[key] = {
                "tokens": config.requests,
                "last_refill": now,
                "capacity": config.requests,
                "refill_rate": config.requests / config.period,
            }
        
        bucket = self.token_buckets[key]
        
        # Refill tokens based on time elapsed
        time_elapsed = now - bucket["last_refill"]
        tokens_to_add = time_elapsed * bucket["refill_rate"]
        bucket["tokens"] = min(bucket["capacity"], bucket["tokens"] + tokens_to_add)
        bucket["last_refill"] = now
        
        # Check if we have a token available
        is_limited = bucket["tokens"] < 1
        
        # Consume a token if not limited
        if not is_limited:
            bucket["tokens"] -= 1
        
        # Calculate time until next token
        time_until_next_token = 0 if bucket["tokens"] > 0 else 1 / bucket["refill_rate"]
        reset_time = int(now + time_until_next_token)
        
        return is_limited, {
            "limit": config.requests,
            "remaining": int(bucket["tokens"]),
            "reset": reset_time,
            "window": config.period,
        }
    
    async def _check_leaky_bucket(
        self,
        key: str,
        config: RateLimitConfig,
    ) -> Tuple[bool, Dict[str, Any]]:
        """Check rate limit using leaky bucket strategy."""
        now = time.time()
        
        if key not in self.leaky_buckets:
            self.leaky_buckets[key] = {
                "water_level": 0,
                "last_leak": now,
                "capacity": config.requests,
                "leak_rate": config.requests / config.period,
            }
        
        bucket = self.leaky_buckets[key]
        
        # Leak water based on time elapsed
        time_elapsed = now - bucket["last_leak"]
        water_to_leak = time_elapsed * bucket["leak_rate"]
        bucket["water_level"] = max(0, bucket["water_level"] - water_to_leak)
        bucket["last_leak"] = now
        
        # Check if adding a drop would overflow
        is_limited = (bucket["water_level"] + 1) > bucket["capacity"]
        
        # Add a drop if not limited
        if not is_limited:
            bucket["water_level"] += 1
        
        # Calculate time until enough water leaks for a new request
        if is_limited:
            water_to_leak = bucket["water_level"] + 1 - bucket["capacity"]
            time_until_available = water_to_leak / bucket["leak_rate"]
            reset_time = int(now + time_until_available)
        else:
            reset_time = int(now)
        
        # Calculate remaining capacity
        remaining = max(0, int(bucket["capacity"] - bucket["water_level"]))
        
        return is_limited, {
            "limit": config.requests,
            "remaining": remaining,
            "reset": reset_time,
            "window": config.period,
        }
    
    def get_rate_limit_key(
        self,
        request: Request,
        scope: RateLimitScope,
        user_id: Optional[str] = None,
    ) -> str:
        """
        Generate a rate limit key based on scope.
        
        Args:
            request: FastAPI request object
            scope: Rate limiting scope
            user_id: User ID (if available)
            
        Returns:
            Rate limit key
        """
        if scope == RateLimitScope.IP:
            return f"ip:{self._get_client_ip(request)}"
        elif scope == RateLimitScope.USER and user_id:
            return f"user:{user_id}"
        elif scope == RateLimitScope.ENDPOINT:
            return f"endpoint:{request.url.path}"
        elif scope == RateLimitScope.COMBINED:
            ip = self._get_client_ip(request)
            endpoint = request.url.path
            if user_id:
                return f"combined:{user_id}:{endpoint}"
            else:
                return f"combined:{ip}:{endpoint}"
        else:
            # Default to IP
            return f"ip:{self._get_client_ip(request)}"
    
    def _get_client_ip(self, request: Request) -> str:
        """
        Get client IP address from request.
        Handles X-Forwarded-For and other proxy headers.
        
        Args:
            request: FastAPI request object
            
        Returns:
            Client IP address
        """
        # Try X-Forwarded-For first (for proxies)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Get the first IP in the chain (client IP)
            ip = forwarded_for.split(",")[0].strip()
            try:
                # Validate IP address
                ipaddress.ip_address(ip)
                return ip
            except ValueError:
                pass
        
        # Fall back to direct client IP
        return request.client.host if request.client else "unknown"
    
    def is_whitelisted(self, ip: str, user_id: Optional[str] = None) -> bool:
        """
        Check if an IP or user is whitelisted.
        
        Args:
            ip: IP address
            user_id: User ID (if available)
            
        Returns:
            True if whitelisted, False otherwise
        """
        if ip in self.ip_whitelist:
            return True
        
        if user_id and user_id in self.user_whitelist:
            return True
        
        return False
    
    def is_blacklisted(self, ip: str, user_id: Optional[str] = None) -> bool:
        """
        Check if an IP or user is blacklisted.
        
        Args:
            ip: IP address
            user_id: User ID (if available)
            
        Returns:
            True if blacklisted, False otherwise
        """
        if ip in self.ip_blacklist:
            return True
        
        if user_id and user_id in self.user_blacklist:
            return True
        
        return False
    
    def add_to_whitelist(self, ip: Optional[str] = None, user_id: Optional[str] = None):
        """Add an IP or user to the whitelist."""
        if ip:
            self.ip_whitelist.add(ip)
        
        if user_id:
            self.user_whitelist.add(user_id)
    
    def add_to_blacklist(self, ip: Optional[str] = None, user_id: Optional[str] = None):
        """Add an IP or user to the blacklist."""
        if ip:
            self.ip_blacklist.add(ip)
        
        if user_id:
            self.user_blacklist.add(user_id)
    
    def remove_from_whitelist(self, ip: Optional[str] = None, user_id: Optional[str] = None):
        """Remove an IP or user from the whitelist."""
        if ip and ip in self.ip_whitelist:
            self.ip_whitelist.remove(ip)
        
        if user_id and user_id in self.user_whitelist:
            self.user_whitelist.remove(user_id)
    
    def remove_from_blacklist(self, ip: Optional[str] = None, user_id: Optional[str] = None):
        """Remove an IP or user from the blacklist."""
        if ip and ip in self.ip_blacklist:
            self.ip_blacklist.remove(ip)
        
        if user_id and user_id in self.user_blacklist:
            self.user_blacklist.remove(user_id)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware for rate limiting.
    """
    
    def __init__(
        self,
        app: FastAPI,
        rate_limiter: Optional[RateLimiter] = None,
    ):
        """
        Initialize the middleware.
        
        Args:
            app: FastAPI application
            rate_limiter: Rate limiter instance (creates a new one if None)
        """
        super().__init__(app)
        self.rate_limiter = rate_limiter or RateLimiter()
        self.logger = logger
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Process the request and apply rate limiting.
        
        Args:
            request: FastAPI request object
            call_next: Next middleware in the chain
            
        Returns:
            Response object
        """
        # Get client IP
        client_ip = self.rate_limiter._get_client_ip(request)
        
        # Check blacklist/whitelist
        if self.rate_limiter.is_blacklisted(client_ip):
            # Log the blocked request
            security_logger.log_rate_limit_exceeded(
                ip_address=client_ip,
                endpoint=request.url.path,
                details={"reason": "blacklisted"}
            )
            
            return Response(
                content={"detail": "IP address is blacklisted"},
                status_code=status.HTTP_403_FORBIDDEN,
                media_type="application/json"
            )
        
        if self.rate_limiter.is_whitelisted(client_ip):
            # Whitelisted IPs bypass rate limiting
            return await call_next(request)
        
        # Get user ID if available (from auth header)
        user_id = None
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            # In a real implementation, you would decode the JWT token
            # For now, we'll just use a placeholder
            user_id = "user_from_token"
        
        # Check endpoint-specific rate limits
        endpoint = request.url.path
        if endpoint in self.rate_limiter.endpoint_limits:
            config = self.rate_limiter.endpoint_limits[endpoint]
            key = self.rate_limiter.get_rate_limit_key(request, config.scope, user_id)
            
            is_limited, limit_info = await self.rate_limiter.is_rate_limited(key, config)
            
            if is_limited:
                # Log the rate limit exceeded event
                security_logger.log_rate_limit_exceeded(
                    ip_address=client_ip,
                    endpoint=endpoint,
                    details={
                        "user_id": user_id,
                        "limit": limit_info["limit"],
                        "reset": limit_info["reset"],
                    }
                )
                
                # Return rate limit exceeded response
                return Response(
                    content={"detail": "Rate limit exceeded"},
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={
                        "X-RateLimit-Limit": str(limit_info["limit"]),
                        "X-RateLimit-Remaining": str(limit_info["remaining"]),
                        "X-RateLimit-Reset": str(limit_info["reset"]),
                        "Retry-After": str(limit_info["reset"] - int(time.time())),
                    },
                    media_type="application/json"
                )
        
        # Apply default rate limit based on user tier
        tier = RateLimitTier.DEFAULT
        if user_id:
            # In a real implementation, you would get the user's tier from the database
            # For now, we'll just use a placeholder
            tier = RateLimitTier.BASIC
        
        config = self.rate_limiter.tier_limits[tier]
        key = self.rate_limiter.get_rate_limit_key(request, config.scope, user_id)
        
        is_limited, limit_info = await self.rate_limiter.is_rate_limited(key, config)
        
        if is_limited:
            # Log the rate limit exceeded event
            security_logger.log_rate_limit_exceeded(
                ip_address=client_ip,
                endpoint=endpoint,
                details={
                    "user_id": user_id,
                    "tier": tier,
                    "limit": limit_info["limit"],
                    "reset": limit_info["reset"],
                }
            )
            
            # Return rate limit exceeded response
            return Response(
                content={"detail": "Rate limit exceeded"},
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={
                    "X-RateLimit-Limit": str(limit_info["limit"]),
                    "X-RateLimit-Remaining": str(limit_info["remaining"]),
                    "X-RateLimit-Reset": str(limit_info["reset"]),
                    "Retry-After": str(limit_info["reset"] - int(time.time())),
                },
                media_type="application/json"
            )
        
        # If not rate limited, proceed with the request
        response = await call_next(request)
        
        # Add rate limit headers to the response
        response.headers["X-RateLimit-Limit"] = str(limit_info["limit"])
        response.headers["X-RateLimit-Remaining"] = str(limit_info["remaining"])
        response.headers["X-RateLimit-Reset"] = str(limit_info["reset"])
        
        return response


# Create global instance
rate_limiter = RateLimiter()


def get_rate_limiter() -> RateLimiter:
    """Get the rate limiter instance."""
    return rate_limiter