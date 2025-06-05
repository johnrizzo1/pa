"""
AI Assistant - FastAPI Application with Memory System (Simplified)
"""
import logging
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Dict, Any

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from core.config import settings
from core.cache import cache_service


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


# Basic health endpoints
@app.get("/api/v1/health")
async def health_check() -> Dict[str, Any]:
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "ai-assistant",
    }


@app.get("/api/v1/ready")
async def readiness_check() -> Dict[str, Any]:
    """Readiness check for Kubernetes/container orchestration."""
    return {
        "status": "ready",
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/api/v1/live")
async def liveness_check() -> Dict[str, Any]:
    """Liveness check for Kubernetes/container orchestration."""
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat(),
    }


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


# Simple cache test endpoints
@app.post("/api/v1/cache/test")
async def test_cache(key: str, value: str):
    """Test cache functionality."""
    try:
        success = await cache_service.set(key, value)
        return {
            "status": "success" if success else "failed",
            "key": key,
            "value": value,
            "cached": success
        }
    except Exception as e:
        logger.error(f"Cache test error: {e}")
        raise HTTPException(status_code=500, detail=f"Cache test failed: {str(e)}")


@app.get("/api/v1/cache/test/{key}")
async def get_cache_test(key: str):
    """Get cached value."""
    try:
        value = await cache_service.get(key)
        return {
            "key": key,
            "value": value,
            "found": value is not None
        }
    except Exception as e:
        logger.error(f"Cache get error: {e}")
        raise HTTPException(status_code=500, detail=f"Cache get failed: {str(e)}")


# Memory API endpoints for GUI compatibility
from typing import List, Optional
from pydantic import BaseModel, Field
from uuid import uuid4
import json

# In-memory storage for demo purposes
memory_storage: Dict[str, Dict[str, Any]] = {}

class MemoryEntryCreate(BaseModel):
    content: str = Field(..., description="Memory content")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")

class MemoryEntryResponse(BaseModel):
    id: str
    content: str
    metadata: Dict[str, Any]
    created_at: str

@app.post("/api/v1/memory/entries", response_model=MemoryEntryResponse)
async def create_memory_entry(entry: MemoryEntryCreate):
    """Create a new memory entry."""
    try:
        memory_id = str(uuid4())
        memory_data = {
            "id": memory_id,
            "content": entry.content,
            "metadata": entry.metadata or {},
            "created_at": datetime.utcnow().isoformat()
        }
        
        # Store in memory
        memory_storage[memory_id] = memory_data
        
        # Cache it
        await cache_service.set(f"memory:{memory_id}", json.dumps(memory_data))
        
        logger.info("Memory entry created", memory_id=memory_id)
        
        return MemoryEntryResponse(**memory_data)
    except Exception as e:
        logger.error("Failed to create memory entry", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to create memory entry: {str(e)}")

@app.get("/api/v1/memory/entries")
async def list_memory_entries(limit: int = 10, offset: int = 0):
    """List memory entries."""
    try:
        # Get all memories from storage
        all_memories = list(memory_storage.values())
        
        # Sort by created_at (newest first)
        all_memories.sort(key=lambda x: x["created_at"], reverse=True)
        
        # Apply pagination
        paginated_memories = all_memories[offset:offset + limit]
        
        return {
            "entries": paginated_memories,
            "total": len(all_memories),
            "limit": limit,
            "offset": offset
        }
    except Exception as e:
        logger.error("Failed to list memory entries", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to list memory entries: {str(e)}")

@app.get("/api/v1/memory/entries/{entry_id}", response_model=MemoryEntryResponse)
async def get_memory_entry(entry_id: str):
    """Retrieve a memory entry by ID."""
    try:
        # Try to get from cache first
        cached_data = await cache_service.get(f"memory:{entry_id}")
        if cached_data:
            memory_data = json.loads(cached_data)
            return MemoryEntryResponse(**memory_data)
        
        # Get from storage
        if entry_id not in memory_storage:
            raise HTTPException(status_code=404, detail="Memory entry not found")
        
        memory_data = memory_storage[entry_id]
        return MemoryEntryResponse(**memory_data)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to retrieve memory entry", error=str(e), entry_id=entry_id)
        raise HTTPException(status_code=500, detail=f"Failed to retrieve memory entry: {str(e)}")

@app.delete("/api/v1/memory/entries/{entry_id}")
async def delete_memory_entry(entry_id: str):
    """Delete a memory entry."""
    try:
        if entry_id not in memory_storage:
            raise HTTPException(status_code=404, detail="Memory entry not found")
        
        # Remove from storage
        del memory_storage[entry_id]
        
        # Remove from cache
        await cache_service.delete(f"memory:{entry_id}")
        
        logger.info("Memory entry deleted", memory_id=entry_id)
        
        return {"id": entry_id, "status": "deleted"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete memory entry", error=str(e), entry_id=entry_id)
        raise HTTPException(status_code=500, detail=f"Failed to delete memory entry: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    
    logger.info("Starting AI Assistant with Memory System", version=settings.VERSION)
    
    uvicorn.run(
        "main_memory_simple:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_config=None,  # Use structlog configuration
    )