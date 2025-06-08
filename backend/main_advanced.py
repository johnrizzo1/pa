"""
Main FastAPI application with advanced features.

This version includes:
- Memory system with vector search
- Agent coordination
- MCP integration
- Plugin system
"""

import logging
import asyncio
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.api.routes import memory, agents, mcp, vector, plugins
from backend.plugins.manager import get_plugin_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="AI Assistant API",
    description="Advanced AI Assistant with Memory, Agent, MCP, Vector Search, and Plugin capabilities",
    version="0.3.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(memory.router)
app.include_router(agents.router)
app.include_router(mcp.router)
app.include_router(vector.router)
app.include_router(plugins.router)

@app.get("/")
async def root():
    """Root endpoint with system information."""
    return {
        "message": "AI Assistant API with Advanced Features",
        "version": "0.3.0",
        "status": "running",
        "features": [
            "memory_system", 
            "agent_system", 
            "mcp_integration", 
            "vector_search",
            "plugin_system"
        ]
    }

@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}

@app.get("/api/v1/status")
async def system_status():
    """Detailed system status endpoint."""
    from backend.vector.service import get_vector_service
    from backend.plugins.manager import get_plugin_manager
    
    # Get vector service status
    vector_service = get_vector_service()
    vector_status = await vector_service.health_check()
    
    # Get plugin system status
    plugin_manager = get_plugin_manager()
    plugin_count = len(plugin_manager.plugins)
    loaded_plugin_count = len(plugin_manager.loaded_plugins)
    
    return {
        "status": "healthy",
        "timestamp": settings.get_current_timestamp(),
        "service": "ai-assistant",
        "version": "0.3.0",
        "features": {
            "memory_system": True,
            "agent_system": True,
            "mcp_integration": True,
            "vector_search": vector_status["embedding_model"]["initialized"] and 
                            vector_status["vector_db"]["initialized"],
            "embeddings": vector_status["embedding_model"]["initialized"],
            "plugin_system": True
        },
        "vector_system": vector_status,
        "plugin_system": {
            "discovered_plugins": plugin_count,
            "loaded_plugins": loaded_plugin_count
        }
    }

@app.on_event("startup")
async def startup_event():
    """
    Startup event handler.
    Initialize components that require async initialization.
    """
    logger.info("Starting up AI Assistant API with Advanced Features")
    
    # Initialize plugin system
    plugin_manager = get_plugin_manager()
    await plugin_manager.discover_plugins()
    
    # Load all plugins
    try:
        loaded_plugins = await plugin_manager.load_all_plugins()
        logger.info(f"Loaded {len(loaded_plugins)} plugins")
    except Exception as e:
        logger.error(f"Error loading plugins: {e}")
    
    # Trigger system:startup hook
    try:
        await plugin_manager.trigger_hook("system:startup")
    except Exception as e:
        logger.error(f"Error triggering system:startup hook: {e}")
    
    logger.info("AI Assistant API startup complete")

@app.on_event("shutdown")
async def shutdown_event():
    """
    Shutdown event handler.
    Clean up resources and perform graceful shutdown.
    """
    logger.info("Shutting down AI Assistant API")
    
    # Trigger system:shutdown hook
    plugin_manager = get_plugin_manager()
    try:
        await plugin_manager.trigger_hook("system:shutdown")
    except Exception as e:
        logger.error(f"Error triggering system:shutdown hook: {e}")
    
    # Unload all plugins
    try:
        success = await plugin_manager.unload_all_plugins()
        logger.info(f"Unloaded all plugins: {'success' if success else 'some failed'}")
    except Exception as e:
        logger.error(f"Error unloading plugins: {e}")
    
    logger.info("AI Assistant API shutdown complete")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main_advanced:app", host="0.0.0.0", port=8080, reload=True)