"""
Main application for the agents service on port 8081.
This service handles agent management and provides cross-service communication with the memory service.
"""

import asyncio
import logging
from contextlib import asynccontextmanager

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.core.database import init_db, close_db
from backend.core.cache import cache_service
from backend.api.routes import health, agents
from backend.agents.service import agent_service

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

# Configure structlog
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
    logger.info("Starting Agents Service on Port 8081...")
    
    try:
        # Initialize cache
        await cache_service.initialize()
        logger.info("Cache service initialized")
        
        # Initialize database
        await init_db()
        logger.info("Database initialized")
        
        # Start background tasks
        cleanup_task = asyncio.create_task(periodic_cleanup())
        
        logger.info("Agents Service started successfully on port 8081")
        
        yield
        
    except Exception as e:
        logger.error("Failed to start agents service", error=str(e))
        raise
    finally:
        # Shutdown
        logger.info("Shutting down Agents Service...")
        
        # Cancel background tasks
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        
        # Close services
        await cache_service.close()
        await close_db()
        
        logger.info("Agents Service shutdown complete")


async def periodic_cleanup():
    """Periodic cleanup task for stale agents."""
    while True:
        try:
            await asyncio.sleep(300)  # Run every 5 minutes
            cleaned_count = await agent_service.cleanup_stale_agents()
            if cleaned_count > 0:
                logger.info(f"Periodic cleanup: removed {cleaned_count} stale agents")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error("Error in periodic cleanup", error=str(e))


# Create FastAPI app
app = FastAPI(
    title="AI Assistant Agents Service",
    description="Agent management service with memory integration and cross-service communication",
    version=settings.VERSION,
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

# Include routers
app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])


@app.get("/")
async def root():
    """Root endpoint with service information."""
    return {
        "message": "AI Assistant Agents Service",
        "version": settings.VERSION,
        "status": "running",
        "port": 8081,
        "features": [
            "agent_management",
            "agent_lifecycle", 
            "task_coordination",
            "memory_integration",
            "cross_service_communication",
            "caching",
            "heartbeat_monitoring"
        ]
    }


@app.get("/api/v1/status")
async def get_status():
    """Get detailed service status."""
    try:
        from datetime import datetime
        
        # Get cache stats
        cache_stats = await cache_service.get_stats()
        
        # Get agent stats
        agent_stats = await agent_service.get_agent_stats()
        
        return {
            "status": "healthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "service": "agents-service",
            "version": settings.VERSION,
            "port": 8081,
            "cache": cache_stats,
            "agents": agent_stats,
            "features": {
                "agent_management": True,
                "agent_lifecycle": True,
                "task_coordination": True,
                "memory_integration": True,
                "cross_service_communication": True,
                "caching": True,
                "heartbeat_monitoring": True
            },
            "external_services": {
                "memory_service": {
                    "url": "http://localhost:8080",
                    "status": "configured"
                }
            }
        }
        
    except Exception as e:
        logger.error("Error getting service status", error=str(e))
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }


@app.get("/api/v1/health/memory-service")
async def check_memory_service_health():
    """Check the health of the memory service."""
    import httpx
    
    try:
        timeout = httpx.Timeout(10.0, connect=3.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get("http://localhost:8080/api/v1/health")
            response.raise_for_status()
            
            return {
                "memory_service": {
                    "status": "healthy",
                    "url": "http://localhost:8080",
                    "response_time_ms": response.elapsed.total_seconds() * 1000,
                    "data": response.json()
                }
            }
            
    except httpx.TimeoutException:
        return {
            "memory_service": {
                "status": "timeout",
                "url": "http://localhost:8080",
                "error": "Request timed out"
            }
        }
    except httpx.ConnectError:
        return {
            "memory_service": {
                "status": "unavailable",
                "url": "http://localhost:8080",
                "error": "Connection failed"
            }
        }
    except Exception as e:
        return {
            "memory_service": {
                "status": "error",
                "url": "http://localhost:8080",
                "error": str(e)
            }
        }


if __name__ == "__main__":
    uvicorn.run(
        "main_agents_8081:app",
        host=settings.HOST,
        port=8081,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )