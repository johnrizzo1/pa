"""
AI Assistant - FastAPI Application with Memory System
"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.core.config import settings
from backend.core.cache import cache_service
from backend.api.routes import health, memory


# Configure structured logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting AI Assistant with Memory System")
    
    # Initialize cache service
    await cache_service.initialize()
    logger.info("Cache service initialized")
    
    yield
    
    # Shutdown
    logger.info("Shutting down AI Assistant")
    await cache_service.close()
    logger.info("Cache service closed")


# Create FastAPI application
app = FastAPI(
    title="AI Assistant",
    description="Advanced AI Assistant with agent coordination and MCP integration",
    version=settings.VERSION,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions with structured logging."""
    logger.warning(
        "HTTP exception occurred",
        status_code=exc.status_code,
        detail=exc.detail,
        path=request.url.path,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.detail, "status_code": exc.status_code},
    )


@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle general exceptions with structured logging."""
    logger.error(
        "Unexpected error occurred",
        error=str(exc),
        path=request.url.path,
        exc_info=True,
    )
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "status_code": 500},
    )


# Include API routes
app.include_router(health.router, prefix="/api/v1")
app.include_router(memory.router, prefix="/api/v1")


# Basic endpoints
@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "message": "AI Assistant API with Memory System",
        "version": settings.VERSION,
        "status": "running",
        "features": ["memory_system", "caching", "search"]
    }


@app.get("/api/v1/status")
async def get_status():
    """Get detailed system status."""
    try:
        # Get cache stats
        cache_stats = await cache_service.get_stats()
        
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat(),
            "service": "ai-assistant",
            "version": settings.VERSION,
            "cache": cache_stats,
            "features": {
                "memory_system": True,
                "caching": cache_stats["redis_available"],
                "vector_search": False,  # Will be enabled when ChromaDB is added
                "embeddings": False      # Will be enabled when sentence-transformers is added
            }
        }
    except Exception as e:
        logger.error(f"Error getting system status: {e}")
        return {
            "status": "degraded",
            "timestamp": datetime.utcnow().isoformat(),
            "service": "ai-assistant",
            "version": settings.VERSION,
            "error": str(e)
        }


if __name__ == "__main__":
    import uvicorn
    
    logger.info("Starting AI Assistant with Memory System", version=settings.VERSION)
    
    uvicorn.run(
        "main_memory:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_config=None,  # Use structlog configuration
    )