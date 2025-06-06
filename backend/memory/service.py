"""
Memory service layer for handling memory operations.
This provides an abstraction layer for memory storage and retrieval.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc
from sqlalchemy.orm import selectinload

from backend.memory.models import MemoryEntry, MemoryCollection
from backend.memory.vector_service import vector_search_service
from backend.core.database import AsyncSessionLocal
from backend.core.cache import cache_service

# Import agents models to ensure they are registered with SQLAlchemy
try:
    from backend.agents.models import Agent, AgentSession
except ImportError:
    # Agents models not available, continue without them
    pass

logger = logging.getLogger(__name__)


class MemoryService:
    """Service for managing memory operations."""
    
    def __init__(self):
        self.logger = logger
        self.cache_ttl = timedelta(hours=1)  # Cache TTL for memory entries
        self.search_cache_ttl = timedelta(minutes=15)  # Cache TTL for search results
    
    async def create_memory_entry(
        self,
        content: str,
        memory_type: str = "general",
        metadata: Optional[Dict[str, Any]] = None,
        collection_id: Optional[UUID] = None,
        agent_id: Optional[UUID] = None,
        session_id: Optional[str] = None,
        importance_score: float = 0.5,
        tags: Optional[List[str]] = None
    ) -> MemoryEntry:
        """Create a new memory entry."""
        try:
            async with AsyncSessionLocal() as session:
                # Create the memory entry
                memory_entry = MemoryEntry(
                    id=uuid4(),
                    content=content,
                    memory_type=memory_type,
                    meta_data=metadata or {},
                    collection_id=collection_id,
                    agent_id=agent_id,
                    session_id=session_id,
                    importance_score=importance_score,
                    tags=tags or [],
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                
                session.add(memory_entry)
                await session.commit()
                await session.refresh(memory_entry)
                
                # Add to cache
                await self._cache_memory_entry(memory_entry)
                
                # Add to vector database for semantic search
                metadata = {
                    "memory_type": memory_type,
                    "importance_score": importance_score,
                    "tags": ",".join(tags) if tags else ""  # Convert list to comma-separated string
                }
                # Only add non-None values to metadata
                if agent_id:
                    metadata["agent_id"] = str(agent_id)
                if session_id:
                    metadata["session_id"] = session_id
                
                await vector_search_service.add_memory_embedding(
                    memory_id=str(memory_entry.id),
                    content=content,
                    metadata=metadata
                )
                
                self.logger.info(f"Created memory entry: {memory_entry.id}")
                return memory_entry
                
        except Exception as e:
            self.logger.error(f"Error creating memory entry: {e}")
            raise
    
    async def get_memory_entry(self, memory_id: UUID) -> Optional[MemoryEntry]:
        """Retrieve a memory entry by ID."""
        try:
            # Check cache first
            cache_key = f"memory_entry:{memory_id}"
            cached_data = await cache_service.get(cache_key)
            if cached_data:
                self.logger.debug(f"Cache hit for memory entry: {memory_id}")
                return self._deserialize_memory_entry(cached_data)
            
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(MemoryEntry)
                    .options(selectinload(MemoryEntry.collection))
                    .where(MemoryEntry.id == memory_id)
                )
                memory_entry = result.scalar_one_or_none()
                
                if memory_entry:
                    await self._cache_memory_entry(memory_entry)
                
                return memory_entry
                
        except Exception as e:
            self.logger.error(f"Error retrieving memory entry {memory_id}: {e}")
            raise
    
    async def search_memories(
        self,
        query: Optional[str] = None,
        memory_type: Optional[str] = None,
        agent_id: Optional[UUID] = None,
        session_id: Optional[str] = None,
        collection_id: Optional[UUID] = None,
        tags: Optional[List[str]] = None,
        limit: int = 50,
        offset: int = 0,
        min_importance: Optional[float] = None
    ) -> List[MemoryEntry]:
        """Search for memory entries based on various criteria."""
        try:
            async with AsyncSessionLocal() as session:
                # Build the query
                query_stmt = select(MemoryEntry).options(
                    selectinload(MemoryEntry.collection)
                )
                
                conditions = []
                
                # Add filters
                if memory_type:
                    conditions.append(MemoryEntry.memory_type == memory_type)
                
                if agent_id:
                    conditions.append(MemoryEntry.agent_id == agent_id)
                
                if session_id:
                    conditions.append(MemoryEntry.session_id == session_id)
                
                if collection_id:
                    conditions.append(MemoryEntry.collection_id == collection_id)
                
                if min_importance is not None:
                    conditions.append(MemoryEntry.importance_score >= min_importance)
                
                # Text search (simple contains for now, can be enhanced with full-text search)
                if query:
                    conditions.append(MemoryEntry.content.ilike(f"%{query}%"))
                
                # Tag search
                if tags:
                    for tag in tags:
                        conditions.append(MemoryEntry.tags.contains([tag]))
                
                if conditions:
                    query_stmt = query_stmt.where(and_(*conditions))
                
                # Order by importance and recency
                query_stmt = query_stmt.order_by(
                    desc(MemoryEntry.importance_score),
                    desc(MemoryEntry.created_at)
                ).limit(limit).offset(offset)
                
                result = await session.execute(query_stmt)
                memories = result.scalars().all()
                
                self.logger.info(f"Found {len(memories)} memories for search")
                return list(memories)
                
        except Exception as e:
            self.logger.error(f"Error searching memories: {e}")
            raise
    
    async def update_memory_entry(
        self,
        memory_id: UUID,
        content: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        importance_score: Optional[float] = None,
        tags: Optional[List[str]] = None
    ) -> Optional[MemoryEntry]:
        """Update an existing memory entry."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(MemoryEntry).where(MemoryEntry.id == memory_id)
                )
                memory_entry = result.scalar_one_or_none()
                
                if not memory_entry:
                    return None
                
                # Update fields
                if content is not None:
                    memory_entry.content = content
                
                if metadata is not None:
                    memory_entry.metadata = metadata
                
                if importance_score is not None:
                    memory_entry.importance_score = importance_score
                
                if tags is not None:
                    memory_entry.tags = tags
                
                memory_entry.updated_at = datetime.utcnow()
                
                await session.commit()
                await session.refresh(memory_entry)
                
                # Update cache
                await self._cache_memory_entry(memory_entry)
                
                # Update vector database if content changed
                if content is not None:
                    metadata = {
                        "memory_type": memory_entry.memory_type,
                        "importance_score": memory_entry.importance_score,
                        "tags": ",".join(memory_entry.tags) if memory_entry.tags else ""  # Convert list to comma-separated string
                    }
                    # Only add non-None values to metadata
                    if memory_entry.agent_id:
                        metadata["agent_id"] = str(memory_entry.agent_id)
                    if memory_entry.session_id:
                        metadata["session_id"] = memory_entry.session_id
                    
                    await vector_search_service.update_memory_embedding(
                        memory_id=str(memory_id),
                        content=content,
                        metadata=metadata
                    )
                
                self.logger.info(f"Updated memory entry: {memory_id}")
                return memory_entry
                
        except Exception as e:
            self.logger.error(f"Error updating memory entry {memory_id}: {e}")
            raise
    
    async def delete_memory_entry(self, memory_id: UUID) -> bool:
        """Delete a memory entry."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(MemoryEntry).where(MemoryEntry.id == memory_id)
                )
                memory_entry = result.scalar_one_or_none()
                
                if not memory_entry:
                    return False
                
                await session.delete(memory_entry)
                await session.commit()
                
                # Remove from cache
                await self._remove_memory_from_cache(memory_id)
                
                # Remove from vector database
                await vector_search_service.remove_memory_embedding(str(memory_id))
                
                self.logger.info(f"Deleted memory entry: {memory_id}")
                return True
                
        except Exception as e:
            self.logger.error(f"Error deleting memory entry {memory_id}: {e}")
            raise
    
    async def create_memory_collection(
        self,
        name: str,
        description: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        agent_id: Optional[UUID] = None
    ) -> MemoryCollection:
        """Create a new memory collection."""
        try:
            async with AsyncSessionLocal() as session:
                collection = MemoryCollection(
                    id=uuid4(),
                    name=name,
                    description=description,
                    metadata=metadata or {},
                    agent_id=agent_id,
                    created_at=datetime.utcnow(),
                    updated_at=datetime.utcnow()
                )
                
                session.add(collection)
                await session.commit()
                await session.refresh(collection)
                
                self.logger.info(f"Created memory collection: {collection.id}")
                return collection
                
        except Exception as e:
            self.logger.error(f"Error creating memory collection: {e}")
            raise
    
    async def get_memory_collection(self, collection_id: UUID) -> Optional[MemoryCollection]:
        """Retrieve a memory collection by ID."""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(
                    select(MemoryCollection)
                    .options(selectinload(MemoryCollection.memories))
                    .where(MemoryCollection.id == collection_id)
                )
                return result.scalar_one_or_none()
                
        except Exception as e:
            self.logger.error(f"Error retrieving memory collection {collection_id}: {e}")
            raise
    
    async def get_memories_by_similarity(
        self,
        content: str,
        limit: int = 10,
        threshold: float = 0.7,
        agent_id: Optional[UUID] = None,
        memory_type: Optional[str] = None
    ) -> List[MemoryEntry]:
        """
        Get memories similar to the given content using vector similarity search.
        Falls back to keyword-based search if vector search is unavailable.
        """
        try:
            # Try vector-based similarity search first
            filter_metadata = {}
            if agent_id:
                filter_metadata["agent_id"] = str(agent_id)
            if memory_type:
                filter_metadata["memory_type"] = memory_type
            
            similar_results = await vector_search_service.search_similar_memories(
                query=content,
                limit=limit,
                threshold=threshold,
                filter_metadata=filter_metadata if filter_metadata else None
            )
            
            if similar_results:
                # Get full memory entries for the similar results
                # similar_results is a list of tuples: (memory_id_str, similarity_score, metadata)
                memory_ids = [UUID(memory_id) for memory_id, _, _ in similar_results]
                memories = []
                
                async with AsyncSessionLocal() as session:
                    for memory_id in memory_ids:
                        result = await session.execute(
                            select(MemoryEntry)
                            .options(selectinload(MemoryEntry.collection))
                            .where(MemoryEntry.id == memory_id)
                        )
                        memory = result.scalar_one_or_none()
                        if memory:
                            # Set similarity score for display
                            similarity_score = next(
                                (score for mid, score, _ in similar_results if mid == str(memory_id)),
                                0.0
                            )
                            memory.similarity_score = similarity_score
                            memories.append(memory)
                
                self.logger.info(f"Found {len(memories)} similar memories using vector search")
                return memories
            
            # Fall back to keyword-based similarity if vector search fails or returns no results
            self.logger.info("Falling back to keyword-based similarity search")
            keywords = content.lower().split()
            
            # Build search conditions
            search_kwargs = {"limit": limit * 2}
            if agent_id:
                search_kwargs["agent_id"] = agent_id
            if memory_type:
                search_kwargs["memory_type"] = memory_type
                
            memories = await self.search_memories(**search_kwargs)
            
            # Score memories based on keyword overlap
            scored_memories = []
            for memory in memories:
                memory_words = memory.content.lower().split()
                overlap = len(set(keywords) & set(memory_words))
                if overlap > 0:
                    similarity = overlap / max(len(keywords), len(memory_words))
                    if similarity >= threshold:
                        memory.similarity_score = similarity
                        scored_memories.append((memory, similarity))
            
            # Sort by similarity and return top results
            scored_memories.sort(key=lambda x: x[1], reverse=True)
            result_memories = [memory for memory, _ in scored_memories[:limit]]
            
            self.logger.info(f"Found {len(result_memories)} similar memories using keyword search")
            return result_memories
            
        except Exception as e:
            self.logger.error(f"Error finding similar memories: {e}")
            raise
    
    async def _cache_memory_entry(self, memory: MemoryEntry):
        """Cache a memory entry."""
        try:
            cache_key = f"memory_entry:{memory.id}"
            cache_data = self._serialize_memory_entry(memory)
            await cache_service.set(cache_key, cache_data, expire=self.cache_ttl)
        except Exception as e:
            self.logger.warning(f"Failed to cache memory entry {memory.id}: {e}")
    
    async def _remove_memory_from_cache(self, memory_id: UUID):
        """Remove a memory entry from cache."""
        try:
            cache_key = f"memory_entry:{memory_id}"
            await cache_service.delete(cache_key)
        except Exception as e:
            self.logger.warning(f"Failed to remove memory entry {memory_id} from cache: {e}")
    
    def _serialize_memory_entry(self, memory: MemoryEntry) -> Dict[str, Any]:
        """Serialize a memory entry for caching."""
        return {
            "id": str(memory.id),
            "content": memory.content,
            "memory_type": memory.memory_type,
            "metadata": memory.metadata,
            "collection_id": str(memory.collection_id) if memory.collection_id else None,
            "agent_id": str(memory.agent_id) if memory.agent_id else None,
            "session_id": memory.session_id,
            "importance_score": memory.importance_score,
            "tags": memory.tags,
            "created_at": memory.created_at.isoformat(),
            "updated_at": memory.updated_at.isoformat()
        }
    
    def _deserialize_memory_entry(self, data: Dict[str, Any]) -> MemoryEntry:
        """Deserialize a memory entry from cache data."""
        # Note: This creates a detached object, not connected to any session
        memory = MemoryEntry()
        memory.id = UUID(data["id"])
        memory.content = data["content"]
        memory.memory_type = data["memory_type"]
        memory.metadata = data["metadata"]
        memory.collection_id = UUID(data["collection_id"]) if data["collection_id"] else None
        memory.agent_id = UUID(data["agent_id"]) if data["agent_id"] else None
        memory.session_id = data["session_id"]
        memory.importance_score = data["importance_score"]
        memory.tags = data["tags"]
        memory.created_at = datetime.fromisoformat(data["created_at"])
        memory.updated_at = datetime.fromisoformat(data["updated_at"])
        return memory
    
    async def get_memory_stats(self) -> Dict[str, Any]:
        """Get memory system statistics."""
        try:
            async with AsyncSessionLocal() as session:
                # Count total memories
                from sqlalchemy import func
                total_result = await session.execute(
                    select(func.count(MemoryEntry.id))
                )
                total_memories = total_result.scalar()
                
                # Count by type
                type_result = await session.execute(
                    select(MemoryEntry.memory_type, func.count(MemoryEntry.id))
                    .group_by(MemoryEntry.memory_type)
                )
                memory_types = dict(type_result.all())
                
                # Count collections
                collection_result = await session.execute(
                    select(func.count(MemoryCollection.id))
                )
                total_collections = collection_result.scalar()
                
                # Get cache stats
                cache_stats = await cache_service.get_stats()
                
                # Get vector search stats
                vector_stats = await vector_search_service.get_memory_embedding_stats()
                
                return {
                    "total_memories": total_memories,
                    "total_collections": total_collections,
                    "memory_types": memory_types,
                    "cache_stats": cache_stats,
                    "vector_search": vector_stats
                }
                
        except Exception as e:
            self.logger.error(f"Error getting memory stats: {e}")
            raise
    
    async def semantic_search(
        self,
        query: str,
        limit: int = 10,
        threshold: float = 0.7,
        agent_id: Optional[UUID] = None,
        memory_type: Optional[str] = None,
        session_id: Optional[str] = None
    ) -> List[MemoryEntry]:
        """
        Perform semantic search using vector similarity.
        This is an alias for get_memories_by_similarity with additional filtering options.
        """
        return await self.get_memories_by_similarity(
            content=query,
            limit=limit,
            threshold=threshold,
            agent_id=agent_id,
            memory_type=memory_type
        )
    
    async def rebuild_vector_index(self) -> Dict[str, Any]:
        """
        Rebuild the vector index for all memories.
        Useful for maintenance or after vector service updates.
        """
        try:
            async with AsyncSessionLocal() as session:
                # Get all memories
                result = await session.execute(
                    select(MemoryEntry).options(selectinload(MemoryEntry.collection))
                )
                memories = result.scalars().all()
                
                if not memories:
                    return {"status": "success", "processed": 0, "message": "No memories to index"}
                
                # Prepare data for batch processing
                memory_data = []
                for memory in memories:
                    metadata = {
                        "memory_type": memory.memory_type,
                        "importance_score": memory.importance_score,
                        "tags": ",".join(memory.tags) if memory.tags else ""  # Convert list to comma-separated string
                    }
                    # Only add non-None values to metadata
                    if memory.agent_id:
                        metadata["agent_id"] = str(memory.agent_id)
                    if memory.session_id:
                        metadata["session_id"] = memory.session_id
                    
                    memory_data.append((str(memory.id), memory.content, metadata))
                
                # Add embeddings in batch
                processed = await vector_search_service.batch_add_embeddings(memory_data)
                
                self.logger.info(f"Rebuilt vector index for {processed}/{len(memories)} memories")
                
                return {
                    "status": "success",
                    "total_memories": len(memories),
                    "processed": processed,
                    "message": f"Successfully indexed {processed} out of {len(memories)} memories"
                }
                
        except Exception as e:
            self.logger.error(f"Error rebuilding vector index: {e}")
            return {
                "status": "error",
                "error": str(e),
                "message": "Failed to rebuild vector index"
            }


# Global memory service instance
memory_service = MemoryService()