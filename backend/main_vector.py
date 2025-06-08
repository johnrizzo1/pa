"""
Main FastAPI application with vector search capabilities.
"""

import logging
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.core.config import settings
from backend.api.routes import memory, agents, mcp, vector

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="AI Assistant API",
    description="Advanced AI Assistant with Memory, Agent, MCP, and Vector Search capabilities",
    version="0.2.0",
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

@app.get("/")
async def root():
    """Root endpoint with system information."""
    return {
        "message": "AI Assistant API with Memory, Agent, MCP, and Vector Search Systems",
        "version": "0.2.0",
        "status": "running",
        "features": ["memory_system", "agent_system", "mcp_integration", "vector_search"]
    }

@app.get("/api/v1/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}

@app.get("/api/v1/status")
async def system_status():
    """Detailed system status endpoint."""
    from backend.vector.service import get_vector_service
    
    # Get vector service status
    vector_service = get_vector_service()
    vector_status = await vector_service.health_check()
    
    return {
        "status": "healthy",
        "timestamp": settings.get_current_timestamp(),
        "service": "ai-assistant",
        "version": "0.2.0",
        "features": {
            "memory_system": True,
            "agent_system": True,
            "mcp_integration": True,
            "vector_search": vector_status["embedding_model"]["initialized"] and 
                            vector_status["vector_db"]["initialized"],
            "embeddings": vector_status["embedding_model"]["initialized"]
        },
        "vector_system": vector_status
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main_vector:app", host="0.0.0.0", port=8080, reload=True)