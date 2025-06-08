"""
API routes for vector search functionality.
"""

from typing import List, Dict, Any, Optional
from fastapi import APIRouter, HTTPException, Depends, Query, Body, Path
from pydantic import BaseModel, Field

from backend.memory.vector_service import get_vector_memory_service
from backend.vector.service import get_vector_service

router = APIRouter(prefix="/api/v1/vector", tags=["vector"])

class VectorSearchRequest(BaseModel):
    """Vector search request model."""
    query: str = Field(..., description="The search query text")
    limit: int = Field(10, description="Maximum number of results to return")
    collection_id: Optional[str] = Field(None, description="Optional collection ID to filter by")
    threshold: float = Field(0.7, description="Minimum similarity score threshold (0-1)")

class VectorSearchResponse(BaseModel):
    """Vector search response model."""
    results: List[Dict[str, Any]] = Field(..., description="Search results")
    count: int = Field(..., description="Number of results returned")
    query: str = Field(..., description="Original search query")

class SimilarityRequest(BaseModel):
    """Similarity calculation request model."""
    text1: str = Field(..., description="First text to compare")
    text2: str = Field(..., description="Second text to compare")

class SimilarityResponse(BaseModel):
    """Similarity calculation response model."""
    similarity: float = Field(..., description="Similarity score between 0 and 1")
    text1: str = Field(..., description="First text")
    text2: str = Field(..., description="Second text")

class VectorHealthResponse(BaseModel):
    """Vector service health response model."""
    status: str = Field(..., description="Overall status of the vector service")
    embedding_model: Dict[str, Any] = Field(..., description="Embedding model status")
    vector_db: Dict[str, Any] = Field(..., description="Vector database status")
    document_count: Optional[int] = Field(None, description="Number of documents in the vector database")

@router.post("/search", response_model=VectorSearchResponse)
async def search_vector(request: VectorSearchRequest):
    """
    Search for memories similar to the query text using vector similarity.
    """
    vector_memory_service = get_vector_memory_service()
    
    try:
        results = await vector_memory_service.find_similar_memories(
            query=request.query,
            limit=request.limit,
            collection_id=request.collection_id,
            threshold=request.threshold
        )
        
        return {
            "results": results,
            "count": len(results),
            "query": request.query
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vector search failed: {str(e)}")

@router.post("/similarity", response_model=SimilarityResponse)
async def calculate_similarity(request: SimilarityRequest):
    """
    Calculate similarity between two text strings.
    """
    vector_service = get_vector_service()
    
    try:
        similarity = await vector_service.get_similarity_score(
            text1=request.text1,
            text2=request.text2
        )
        
        if similarity is None:
            raise HTTPException(status_code=500, detail="Failed to calculate similarity")
            
        return {
            "similarity": similarity,
            "text1": request.text1,
            "text2": request.text2
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Similarity calculation failed: {str(e)}")

@router.get("/health", response_model=VectorHealthResponse)
async def vector_health():
    """
    Check the health of the vector service.
    """
    vector_service = get_vector_service()
    
    try:
        health_data = await vector_service.health_check()
        
        # Determine overall status
        if (health_data["embedding_model"]["initialized"] and 
            health_data["vector_db"]["initialized"]):
            status = "healthy"
        elif health_data["embedding_model"]["initialized"]:
            status = "partial - vector DB unavailable"
        elif health_data["vector_db"]["initialized"]:
            status = "partial - embedding model unavailable"
        else:
            status = "unhealthy"
            
        return {
            "status": status,
            "embedding_model": health_data["embedding_model"],
            "vector_db": health_data["vector_db"],
            "document_count": health_data["vector_db"].get("document_count")
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")

@router.post("/memories/{memory_id}/similar", response_model=VectorSearchResponse)
async def find_similar_to_memory(
    memory_id: str = Path(..., description="Memory ID to find similar memories for"),
    limit: int = Query(10, description="Maximum number of results to return"),
    threshold: float = Query(0.7, description="Minimum similarity score threshold (0-1)"),
    collection_id: Optional[str] = Query(None, description="Optional collection ID to filter by")
):
    """
    Find memories similar to a specific memory by ID.
    """
    vector_memory_service = get_vector_memory_service()
    
    try:
        # Get the memory content first
        # Note: This needs to be adapted to your actual memory service implementation
        # This is a placeholder implementation
        memory_content = "Sample memory content"  # Replace with actual retrieval
        
        # Find similar memories
        results = await vector_memory_service.find_similar_memories(
            query=memory_content,
            limit=limit + 1,  # +1 because the memory itself will be included
            collection_id=collection_id,
            threshold=threshold
        )
        
        # Filter out the original memory
        filtered_results = [r for r in results if r["id"] != memory_id]
        
        return {
            "results": filtered_results[:limit],
            "count": len(filtered_results[:limit]),
            "query": f"Memory ID: {memory_id}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Similar memory search failed: {str(e)}")

@router.get("/status")
async def vector_status():
    """
    Get detailed status of the vector search system.
    """
    vector_service = get_vector_service()
    
    try:
        health_data = await vector_service.health_check()
        
        # Add more detailed information
        status_info = {
            "health": health_data,
            "model_info": {
                "name": health_data["embedding_model"]["model_name"],
                "dimensions": 384,  # This is specific to all-MiniLM-L6-v2, adjust if using a different model
                "max_sequence_length": 256  # This is specific to all-MiniLM-L6-v2, adjust if using a different model
            },
            "performance": {
                "average_embedding_time_ms": None,  # Would require actual measurements
                "average_search_time_ms": None      # Would require actual measurements
            }
        }
        
        return status_info
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Status check failed: {str(e)}")