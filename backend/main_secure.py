"""
Enhanced AI Assistant with comprehensive security features.
Integrates JWT authentication, RBAC, rate limiting, input validation, and security logging.
"""

import structlog
from fastapi import FastAPI, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api.routes import auth, health, memory, agents, plugins, tools
from backend.core.config import settings
from backend.core.database import init_db, close_db
from backend.core.rate_limit import RateLimitMiddleware, rate_limiter
from backend.core.security import get_current_user, User
from backend.core.security_logging import security_logger, SecurityEventType, SecurityEventSeverity, SecurityEvent
from backend.core.validation import ValidationMiddleware

# Setup logging
logger = structlog.get_logger(__name__)

# Create FastAPI application
app = FastAPI(
    title="AI Assistant API",
    description="Advanced AI Assistant with comprehensive security features",
    version=settings.VERSION,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiting middleware
app.add_middleware(RateLimitMiddleware, rate_limiter=rate_limiter)

# Include routers
app.include_router(auth.router)
app.include_router(health.router)
app.include_router(memory.router)
app.include_router(agents.router)
app.include_router(plugins.router)
app.include_router(tools.router)


@app.on_event("startup")
async def startup_event():
    """Initialize services on startup."""
    logger.info("Starting AI Assistant with enhanced security")
    await init_db()


@app.on_event("shutdown")
async def shutdown_event():
    """Clean up resources on shutdown."""
    logger.info("Shutting down AI Assistant")
    await close_db()


@app.middleware("http")
async def security_logging_middleware(request: Request, call_next):
    """
    Middleware for security logging.
    Logs all requests and responses for security auditing.
    """
    # Log request
    logger.info(
        "Request received",
        method=request.method,
        url=str(request.url),
        client=request.client.host if request.client else "unknown",
        headers={k: v for k, v in request.headers.items() if k.lower() not in ["authorization"]},
    )
    
    # Process request
    response = await call_next(request)
    
    # Log response
    logger.info(
        "Response sent",
        method=request.method,
        url=str(request.url),
        status_code=response.status_code,
    )
    
    return response


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """
    Middleware for adding security headers.
    Adds various security headers to responses.
    """
    response = await call_next(request)
    
    # Add security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """
    Global exception handler.
    Logs all exceptions and returns appropriate responses.
    """
    # Log the exception
    logger.error(
        "Unhandled exception",
        method=request.method,
        url=str(request.url),
        client=request.client.host if request.client else "unknown",
        error=str(exc),
        error_type=type(exc).__name__,
    )
    
    # Log security event for unexpected errors
    event = SecurityEvent(
        event_type=SecurityEventType.SYSTEM_ERROR,
        message=f"Unhandled exception: {str(exc)}",
        severity=SecurityEventSeverity.HIGH,
        ip_address=request.client.host if request.client else "unknown",
        resource=str(request.url),
        details={"error_type": type(exc).__name__},
    )
    security_logger.log_event(event)
    
    # Return generic error response
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred"},
    )


@app.get("/")
async def root(current_user: User = Depends(get_current_user)):
    """
    Root endpoint.
    Returns basic information about the API.
    """
    return {
        "name": "AI Assistant API",
        "version": settings.VERSION,
        "user": current_user.username,
        "role": current_user.role,
    }


if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "backend.main_secure:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower(),
    )