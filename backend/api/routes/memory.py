"""
Memory management API routes.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import UUID
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field

from backend.memory.service import memory_service

router = APIRouter(prefix="/memory", tags=["memory"])


class MemoryEntryCreate(BaseModel):
    content: str = Field(..., description="Memory content")
    memory_type: str = Field(default="general", description="Type of memory")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    collection_id: Optional[UUID] = Field(default=None, description="Collection ID")
    agent_id: Optional[UUID] = Field(default=None, description="Agent ID")
    session_id: Optional[str] = Field(default=None, description="Session ID")
    importance_score: float = Field(default=0.5, ge=0.0, le=1.0, description="Importance score")
    tags: Optional[List[str]] = Field(default=None, description="Tags")


class BatchMemoryCreate(BaseModel):
    memories: List[MemoryEntryCreate] = Field(..., description="List of memory entries to create")


class MemoryEntryUpdate(BaseModel):
    content: Optional[str] = Field(default=None, description="Memory content")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    importance_score: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Importance score")
    tags: Optional[List[str]] = Field(default=None, description="Tags")


class MemoryCollectionCreate(BaseModel):
    name: str = Field(..., description="Collection name")
    description: Optional[str] = Field(default=None, description="Collection description")
    metadata: Optional[Dict[str, Any]] = Field(default=None, description="Additional metadata")
    agent_id: Optional[UUID] = Field(default=None, description="Agent ID")


class MemorySearchRequest(BaseModel):
    query: Optional[str] = Field(default=None, description="Search query")
    memory_type: Optional[str] = Field(default=None, description="Memory type filter")
    agent_id: Optional[UUID] = Field(default=None, description="Agent ID filter")
    session_id: Optional[str] = Field(default=None, description="Session ID filter")
    collection_id: Optional[UUID] = Field(default=None, description="Collection ID filter")
    tags: Optional[List[str]] = Field(default=None, description="Tag filters")
    limit: int = Field(default=50, ge=1, le=100, description="Maximum results")
    offset: int = Field(default=0, ge=0, description="Result offset")
    min_importance: Optional[float] = Field(default=None, ge=0.0, le=1.0, description="Minimum importance score")
    
    # Advanced search parameters
    created_after: Optional[datetime] = Field(default=None, description="Filter for entries created after this datetime")
    created_before: Optional[datetime] = Field(default=None, description="Filter for entries created before this datetime")
    updated_after: Optional[datetime] = Field(default=None, description="Filter for entries updated after this datetime")
    updated_before: Optional[datetime] = Field(default=None, description="Filter for entries updated before this datetime")
    accessed_after: Optional[datetime] = Field(default=None, description="Filter for entries accessed after this datetime")
    accessed_before: Optional[datetime] = Field(default=None, description="Filter for entries accessed before this datetime")
    metadata_filters: Optional[Dict[str, Any]] = Field(default=None, description="Metadata key-value pairs to filter by")
    sort_by: Optional[str] = Field(default=None, description="Field to sort by (created_at, updated_at, accessed_at, importance_score)")
    sort_order: str = Field(default="desc", description="Sort direction, either 'asc' or 'desc'")
    include_total: bool = Field(default=False, description="Whether to include total count in response")


class SemanticSearchRequest(BaseModel):
    query: str = Field(..., description="Semantic search query")
    limit: int = Field(default=10, ge=1, le=50, description="Maximum results")
    threshold: float = Field(default=0.7, ge=0.0, le=1.0, description="Similarity threshold")
    agent_id: Optional[UUID] = Field(default=None, description="Agent ID filter")
    memory_type: Optional[str] = Field(default=None, description="Memory type filter")
    session_id: Optional[str] = Field(default=None, description="Session ID filter")


class MemoryEntryResponse(BaseModel):
    id: UUID
    content: str
    memory_type: str
    metadata: Dict[str, Any]
    collection_id: Optional[UUID]
    agent_id: Optional[UUID]
    session_id: Optional[str]
    importance_score: float
    tags: List[str]
    created_at: str
    updated_at: str


class MemoryCollectionResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    metadata: Dict[str, Any]
    agent_id: Optional[UUID]
    created_at: str
    updated_at: str


@router.post("/entries", response_model=MemoryEntryResponse)
async def create_memory_entry(entry: MemoryEntryCreate):
    """Create a new memory entry."""
    try:
        memory_entry = await memory_service.create_memory_entry(
            content=entry.content,
            memory_type=entry.memory_type,
            metadata=entry.metadata,
            collection_id=entry.collection_id,
            agent_id=entry.agent_id,
            session_id=entry.session_id,
            importance_score=entry.importance_score,
            tags=entry.tags
        )
        
        return MemoryEntryResponse(
            id=memory_entry.id,
            content=memory_entry.content,
            memory_type=memory_entry.memory_type,
            metadata=memory_entry.meta_data or {},
            collection_id=memory_entry.collection_id,
            agent_id=memory_entry.agent_id,
            session_id=memory_entry.session_id,
            importance_score=memory_entry.importance_score,
            tags=memory_entry.tags or [],
            created_at=memory_entry.created_at.isoformat(),
            updated_at=memory_entry.updated_at.isoformat()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create memory entry: {str(e)}")


@router.get("/entries/{entry_id}", response_model=MemoryEntryResponse)
async def get_memory_entry(entry_id: UUID):
    """Retrieve a memory entry by ID."""
    try:
        memory_entry = await memory_service.get_memory_entry(entry_id)
        if not memory_entry:
            raise HTTPException(status_code=404, detail="Memory entry not found")
        
        return MemoryEntryResponse(
            id=memory_entry.id,
            content=memory_entry.content,
            memory_type=memory_entry.memory_type,
            metadata=memory_entry.meta_data or {},
            collection_id=memory_entry.collection_id,
            agent_id=memory_entry.agent_id,
            session_id=memory_entry.session_id,
            importance_score=memory_entry.importance_score,
            tags=memory_entry.tags or [],
            created_at=memory_entry.created_at.isoformat(),
            updated_at=memory_entry.updated_at.isoformat()
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve memory entry: {str(e)}")


@router.put("/entries/{entry_id}", response_model=MemoryEntryResponse)
async def update_memory_entry(entry_id: UUID, entry: MemoryEntryUpdate):
    """Update a memory entry."""
    try:
        memory_entry = await memory_service.update_memory_entry(
            memory_id=entry_id,
            content=entry.content,
            metadata=entry.metadata,
            importance_score=entry.importance_score,
            tags=entry.tags
        )
        
        if not memory_entry:
            raise HTTPException(status_code=404, detail="Memory entry not found")
        
        return MemoryEntryResponse(
            id=memory_entry.id,
            content=memory_entry.content,
            memory_type=memory_entry.memory_type,
            metadata=memory_entry.meta_data or {},
            collection_id=memory_entry.collection_id,
            agent_id=memory_entry.agent_id,
            session_id=memory_entry.session_id,
            importance_score=memory_entry.importance_score,
            tags=memory_entry.tags or [],
            created_at=memory_entry.created_at.isoformat(),
            updated_at=memory_entry.updated_at.isoformat()
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to update memory entry: {str(e)}")


@router.delete("/entries/{entry_id}", response_model=dict)
async def delete_memory_entry(entry_id: UUID):
    """Delete a memory entry."""
    try:
        success = await memory_service.delete_memory_entry(entry_id)
        if not success:
            raise HTTPException(status_code=404, detail="Memory entry not found")
        
        return {"id": str(entry_id), "status": "deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete memory entry: {str(e)}")


@router.post("/search", response_model=dict)
async def search_memories(search: MemorySearchRequest):
    """
    Search for memory entries with advanced filtering options.
    
    Supports:
    - Text search
    - Filtering by metadata/tags
    - Date/time range filtering
    - Sorting options
    - Pagination
    """
    try:
        search_result = await memory_service.search_memories(
            query=search.query,
            memory_type=search.memory_type,
            agent_id=search.agent_id,
            session_id=search.session_id,
            collection_id=search.collection_id,
            tags=search.tags,
            limit=search.limit,
            offset=search.offset,
            min_importance=search.min_importance,
            # Advanced search parameters
            created_after=search.created_after,
            created_before=search.created_before,
            updated_after=search.updated_after,
            updated_before=search.updated_before,
            accessed_after=search.accessed_after,
            accessed_before=search.accessed_before,
            metadata_filters=search.metadata_filters,
            sort_by=search.sort_by,
            sort_order=search.sort_order,
            include_total=search.include_total
        )
        
        # Handle both list and dict return types
        if isinstance(search_result, dict):
            memories = search_result["results"]
            total_count = search_result["total"]
        else:
            memories = search_result
            total_count = len(memories)
        
        results = []
        for memory in memories:
            results.append({
                "id": str(memory.id),
                "content": memory.content,
                "memory_type": memory.memory_type,
                "metadata": memory.meta_data or {},
                "collection_id": str(memory.collection_id) if memory.collection_id else None,
                "agent_id": str(memory.agent_id) if memory.agent_id else None,
                "session_id": memory.session_id,
                "importance_score": memory.importance_score,
                "tags": memory.tags or [],
                "created_at": memory.created_at.isoformat(),
                "updated_at": memory.updated_at.isoformat()
            })
        
        response = {
            "query": search.query,
            "results": results,
            "total": total_count,
            "limit": search.limit,
            "offset": search.offset
        }
        
        # Add advanced search parameters to response
        if search.sort_by:
            response["sort"] = {
                "field": search.sort_by,
                "order": search.sort_order
            }
            
        if any([search.created_after, search.created_before,
                search.updated_after, search.updated_before,
                search.accessed_after, search.accessed_before]):
            response["date_filters"] = {}
            if search.created_after or search.created_before:
                response["date_filters"]["created"] = {}
                if search.created_after:
                    response["date_filters"]["created"]["after"] = search.created_after.isoformat()
                if search.created_before:
                    response["date_filters"]["created"]["before"] = search.created_before.isoformat()
            
            if search.updated_after or search.updated_before:
                response["date_filters"]["updated"] = {}
                if search.updated_after:
                    response["date_filters"]["updated"]["after"] = search.updated_after.isoformat()
                if search.updated_before:
                    response["date_filters"]["updated"]["before"] = search.updated_before.isoformat()
                    
            if search.accessed_after or search.accessed_before:
                response["date_filters"]["accessed"] = {}
                if search.accessed_after:
                    response["date_filters"]["accessed"]["after"] = search.accessed_after.isoformat()
                if search.accessed_before:
                    response["date_filters"]["accessed"]["before"] = search.accessed_before.isoformat()
        
        if search.metadata_filters:
            response["metadata_filters"] = search.metadata_filters
            
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to search memories: {str(e)}")


@router.post("/collections", response_model=MemoryCollectionResponse)
async def create_memory_collection(collection: MemoryCollectionCreate):
    """Create a new memory collection."""
    try:
        memory_collection = await memory_service.create_memory_collection(
            name=collection.name,
            description=collection.description,
            metadata=collection.metadata,
            agent_id=collection.agent_id
        )
        
        return MemoryCollectionResponse(
            id=memory_collection.id,
            name=memory_collection.name,
            description=memory_collection.description,
            metadata=memory_collection.meta_data or {},
            agent_id=memory_collection.agent_id,
            created_at=memory_collection.created_at.isoformat(),
            updated_at=memory_collection.updated_at.isoformat()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create memory collection: {str(e)}")


@router.get("/collections/{collection_id}", response_model=MemoryCollectionResponse)
async def get_memory_collection(collection_id: UUID):
    """Retrieve a memory collection by ID."""
    try:
        collection = await memory_service.get_memory_collection(collection_id)
        if not collection:
            raise HTTPException(status_code=404, detail="Memory collection not found")
        
        return MemoryCollectionResponse(
            id=collection.id,
            name=collection.name,
            description=collection.description,
            metadata=collection.meta_data or {},
            agent_id=collection.agent_id,
            created_at=collection.created_at.isoformat(),
            updated_at=collection.updated_at.isoformat()
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to retrieve memory collection: {str(e)}")


@router.get("/similar", response_model=dict)
async def find_similar_memories(
    content: str = Query(..., description="Content to find similar memories for"),
    limit: int = Query(default=10, ge=1, le=50, description="Maximum results"),
    threshold: float = Query(default=0.7, ge=0.0, le=1.0, description="Similarity threshold"),
    agent_id: Optional[UUID] = Query(default=None, description="Agent ID filter"),
    memory_type: Optional[str] = Query(default=None, description="Memory type filter")
):
    """Find memories similar to the given content using vector similarity."""
    try:
        similar_memories = await memory_service.get_memories_by_similarity(
            content=content,
            limit=limit,
            threshold=threshold,
            agent_id=agent_id,
            memory_type=memory_type
        )
        
        results = []
        for memory in similar_memories:
            result = {
                "id": str(memory.id),
                "content": memory.content,
                "memory_type": memory.memory_type,
                "metadata": memory.meta_data or {},
                "collection_id": str(memory.collection_id) if memory.collection_id else None,
                "agent_id": str(memory.agent_id) if memory.agent_id else None,
                "session_id": memory.session_id,
                "importance_score": memory.importance_score,
                "tags": memory.tags or [],
                "created_at": memory.created_at.isoformat(),
                "updated_at": memory.updated_at.isoformat()
            }
            
            # Add similarity score if available
            if hasattr(memory, 'similarity_score') and memory.similarity_score is not None:
                result["similarity_score"] = memory.similarity_score
                
            results.append(result)
        
        return {
            "content": content,
            "similar_memories": results,
            "total": len(results),
            "threshold": threshold,
            "filters": {
                "agent_id": str(agent_id) if agent_id else None,
                "memory_type": memory_type
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to find similar memories: {str(e)}")


@router.post("/semantic-search", response_model=dict)
async def semantic_search(search: SemanticSearchRequest):
    """Perform semantic search using vector similarity."""
    try:
        memories = await memory_service.semantic_search(
            query=search.query,
            limit=search.limit,
            threshold=search.threshold,
            agent_id=search.agent_id,
            memory_type=search.memory_type,
            session_id=search.session_id
        )
        
        results = []
        for memory in memories:
            result = {
                "id": str(memory.id),
                "content": memory.content,
                "memory_type": memory.memory_type,
                "metadata": memory.meta_data or {},
                "collection_id": str(memory.collection_id) if memory.collection_id else None,
                "agent_id": str(memory.agent_id) if memory.agent_id else None,
                "session_id": memory.session_id,
                "importance_score": memory.importance_score,
                "tags": memory.tags or [],
                "created_at": memory.created_at.isoformat(),
                "updated_at": memory.updated_at.isoformat()
            }
            
            # Add similarity score if available
            if hasattr(memory, 'similarity_score') and memory.similarity_score is not None:
                result["similarity_score"] = memory.similarity_score
                
            results.append(result)
        
        return {
            "query": search.query,
            "results": results,
            "total": len(results),
            "threshold": search.threshold,
            "search_type": "semantic",
            "filters": {
                "agent_id": str(search.agent_id) if search.agent_id else None,
                "memory_type": search.memory_type,
                "session_id": search.session_id
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to perform semantic search: {str(e)}")


@router.post("/rebuild-index", response_model=dict)
async def rebuild_vector_index():
    """Rebuild the vector search index for all memories."""
    try:
        result = await memory_service.rebuild_vector_index()
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to rebuild vector index: {str(e)}")


@router.post("/batch", response_model=dict)
async def batch_create_memories(batch: BatchMemoryCreate):
    """
    Create multiple memory entries in a single batch operation.
    This is more efficient than creating entries one by one for large datasets.
    """
    try:
        # Convert Pydantic models to dictionaries
        memories_data = []
        for memory in batch.memories:
            memory_dict = memory.dict(exclude_unset=True)
            memories_data.append(memory_dict)
        
        result = await memory_service.batch_create_memories(memories_data)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create batch memories: {str(e)}")
