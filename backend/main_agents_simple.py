"""
Simplified main application with agent system (without async database).
"""

import asyncio
import logging
from contextlib import asynccontextmanager

import structlog
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.core.cache import cache_service
from backend.api.routes import health, memory
from backend.api.routes import agents_simple as agents
from backend.agents.service_simple import simple_agent_service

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
    logger.info("Starting AI Assistant with Agent System (Simplified)...")
    
    try:
        # Initialize cache
        await cache_service.initialize()
        logger.info("Cache service initialized")
        
        # Note: Database initialization skipped due to greenlet issues
        logger.info("Database initialization skipped (using in-memory operations)")
        
        # Start background tasks
        cleanup_task = asyncio.create_task(periodic_cleanup())
        
        logger.info("AI Assistant with Agent System started successfully")
        
        yield
        
    except Exception as e:
        logger.error("Failed to start application", error=str(e))
        raise
    finally:
        # Shutdown
        logger.info("Shutting down AI Assistant...")
        
        # Cancel background tasks
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        
        # Close services
        await cache_service.close()
        
        logger.info("AI Assistant shutdown complete")


async def periodic_cleanup():
    """Periodic cleanup task for stale agents."""
    while True:
        try:
            await asyncio.sleep(300)  # Run every 5 minutes
            # Note: Cleanup disabled for simplified version
            logger.debug("Periodic cleanup cycle (simplified mode)")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error("Error in periodic cleanup", error=str(e))


# Create FastAPI app
app = FastAPI(
    title="AI Assistant with Agent System (Simplified)",
    description="Advanced AI Assistant with agent coordination, memory system, and MCP integration (simplified mode)",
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
app.include_router(memory.router, prefix="/api/v1/memory", tags=["memory"])
app.include_router(agents.router, prefix="/api/v1/agents", tags=["agents"])


@app.get("/")
async def root():
    """Root endpoint with system information."""
    return {
        "message": "AI Assistant API with Agent System and Memory (Simplified)",
        "version": settings.VERSION,
        "status": "running",
        "mode": "simplified",
        "features": [
            "memory_system",
            "agent_system", 
            "caching",
            "search",
            "task_coordination",
            "agent_lifecycle"
        ],
        "notes": [
            "Database operations use in-memory storage",
            "Agent persistence limited to cache layer",
            "Full database integration available when greenlet issues resolved"
        ]
    }


@app.get("/api/v1/status")
async def get_status():
    """Get detailed system status."""
    try:
        # Get cache stats
        cache_stats = await cache_service.get_stats()
        
        # Get simplified agent stats
        agent_stats = await simple_agent_service.get_agent_stats()
        
        return {
            "status": "healthy",
            "timestamp": structlog.processors.TimeStamper(fmt="iso")(None, None, None)["timestamp"],
            "service": "ai-assistant-agents-simplified",
            "version": settings.VERSION,
            "mode": "simplified",
            "cache": cache_stats,
            "agents": agent_stats,
            "features": {
                "memory_system": True,
                "agent_system": True,
                "caching": True,
                "vector_search": False,  # Still deferred
                "embeddings": False,     # Still deferred
                "task_coordination": True,
                "agent_lifecycle": True,
                "database_persistence": False  # Disabled in simplified mode
            }
        }
        
    except Exception as e:
        logger.error("Error getting system status", error=str(e))
        return {
            "status": "error",
            "error": str(e),
            "timestamp": structlog.processors.TimeStamper(fmt="iso")(None, None, None)["timestamp"]
        }


if __name__ == "__main__":
    uvicorn.run(
        "main_agents_simple:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level=settings.LOG_LEVEL.lower()
    )