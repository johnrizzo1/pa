"""
Memory service layer for handling memory operations.
This provides an abstraction layer for memory storage and retrieval.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Union
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, desc, func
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
        self.batch_size = 100  # Default batch size for bulk operations
        self._query_cache = {}  # In-memory cache for frequent queries
        self._query_cache_ttl = timedelta(minutes=5)  # Short TTL for query cache
        self._query_cache_last_cleanup = datetime.utcnow()
        self._query_cache_cleanup_interval = timedelta(minutes=10)
    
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
        min_importance: Optional[float] = None,
        # Advanced search parameters
        created_after: Optional[datetime] = None,
        created_before: Optional[datetime] = None,
        updated_after: Optional[datetime] = None,
        updated_before: Optional[datetime] = None,
        accessed_after: Optional[datetime] = None,
        accessed_before: Optional[datetime] = None,
        metadata_filters: Optional[Dict[str, Any]] = None,
        sort_by: Optional[str] = None,
        sort_order: str = "desc",
        include_total: bool = False,
        use_cache: bool = True
    ) -> Union[List[MemoryEntry], Dict[str, Any]]:
        """
        Search for memory entries based on various criteria with advanced filtering options.
        
        Args:
            query: Optional text to search for in content
            memory_type: Optional memory type filter
            agent_id: Optional agent ID filter
            session_id: Optional session ID filter
            collection_id: Optional collection ID filter
            tags: Optional list of tags to filter by
            limit: Maximum number of results to return
            offset: Number of results to skip
            min_importance: Optional minimum importance score
            created_after: Optional filter for entries created after this datetime
            created_before: Optional filter for entries created before this datetime
            updated_after: Optional filter for entries updated after this datetime
            updated_before: Optional filter for entries updated before this datetime
            accessed_after: Optional filter for entries accessed after this datetime
            accessed_before: Optional filter for entries accessed before this datetime
            metadata_filters: Optional dict of metadata key-value pairs to filter by
            sort_by: Optional field to sort by (created_at, updated_at, accessed_at, importance_score)
            sort_order: Sort direction, either "asc" or "desc"
            include_total: Whether to include total count in response
            
        Returns:
            List of memory entries or dict with results and total count
        """
        try:
            # Check query cache for frequent identical queries
            if use_cache:
                cache_key = self._generate_search_cache_key(
                    query, memory_type, agent_id, session_id, collection_id,
                    tags, limit, offset, min_importance, created_after,
                    created_before, updated_after, updated_before, accessed_after,
                    accessed_before, metadata_filters, sort_by, sort_order, include_total
                )
                
                cached_result = self._get_from_query_cache(cache_key)
                if cached_result is not None:
                    self.logger.debug(f"Query cache hit for search")
                    return cached_result
            
            # Clean up query cache periodically
            self._cleanup_query_cache_if_needed()
            
            async with AsyncSessionLocal() as session:
                # Build the query with optimized loading strategy
                query_stmt = select(MemoryEntry)
                
                # Only load collections when needed
                if collection_id is not None:
                    query_stmt = query_stmt.options(selectinload(MemoryEntry.collection))
                
                conditions = []
                
                # Add basic filters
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
                    # Split query into words for better matching
                    query_words = query.strip().split()
                    if len(query_words) > 1:
                        # For multi-word queries, try to match all words
                        word_conditions = []
                        for word in query_words:
                            if len(word) > 2:  # Skip very short words
                                word_conditions.append(MemoryEntry.content.ilike(f"%{word}%"))
                        if word_conditions:
                            conditions.append(and_(*word_conditions))
                    else:
                        # For single word queries, use simple matching
                        conditions.append(MemoryEntry.content.ilike(f"%{query}%"))
                
                # Tag search - support exact match or any match
                if tags:
                    for tag in tags:
                        conditions.append(MemoryEntry.tags.contains([tag]))
                
                # Date range filters
                if created_after:
                    conditions.append(MemoryEntry.created_at >= created_after)
                if created_before:
                    conditions.append(MemoryEntry.created_at <= created_before)
                if updated_after:
                    conditions.append(MemoryEntry.updated_at >= updated_after)
                if updated_before:
                    conditions.append(MemoryEntry.updated_at <= updated_before)
                if accessed_after:
                    conditions.append(MemoryEntry.accessed_at >= accessed_after)
                if accessed_before:
                    conditions.append(MemoryEntry.accessed_at <= accessed_before)
                
                # Metadata filters - support nested fields with dot notation
                if metadata_filters:
                    for key, value in metadata_filters.items():
                        if '.' in key:
                            # Handle nested fields with JSON path operators
                            path_parts = key.split('.')
                            json_path = '->'.join([f"'{part}'" for part in path_parts[:-1]])
                            field = path_parts[-1]
                            conditions.append(MemoryEntry.meta_data[json_path][field].astext == str(value))
                        else:
                            # Simple key-value match
                            conditions.append(MemoryEntry.meta_data[key].astext == str(value))
                
                # Apply all conditions
                if conditions:
                    query_stmt = query_stmt.where(and_(*conditions))
                
                # Get total count if requested - use optimized count query
                total_count = None
                if include_total:
                    # Use a simpler query for counting to improve performance
                    count_stmt = select(func.count()).select_from(MemoryEntry)
                    if conditions:
                        count_stmt = count_stmt.where(and_(*conditions))
                    total_count_result = await session.execute(count_stmt)
                    total_count = total_count_result.scalar_one()
                
                # Apply sorting
                if sort_by == "created_at":
                    sort_field = MemoryEntry.created_at
                elif sort_by == "updated_at":
                    sort_field = MemoryEntry.updated_at
                elif sort_by == "accessed_at":
                    sort_field = MemoryEntry.accessed_at
                elif sort_by == "importance_score":
                    sort_field = MemoryEntry.importance_score
                else:
                    # Default sorting by importance and recency
                    if sort_order.lower() == "asc":
                        query_stmt = query_stmt.order_by(
                            MemoryEntry.importance_score,
                            MemoryEntry.created_at
                        )
                    else:
                        query_stmt = query_stmt.order_by(
                            desc(MemoryEntry.importance_score),
                            desc(MemoryEntry.created_at)
                        )
                
                # Apply explicit sorting if specified
                if sort_by:
                    if sort_order.lower() == "asc":
                        query_stmt = query_stmt.order_by(sort_field)
                    else:
                        query_stmt = query_stmt.order_by(desc(sort_field))
                
                # Apply pagination
                query_stmt = query_stmt.limit(limit).offset(offset)
                
                # Execute query
                result = await session.execute(query_stmt)
                memories = result.scalars().all()
                
                self.logger.info(f"Found {len(memories)} memories for search")
                
                # Prepare result
                if include_total:
                    result = {
                        "results": list(memories),
                        "total": total_count,
                        "limit": limit,
                        "offset": offset
                    }
                else:
                    result = list(memories)
                
                # Cache the result for future identical queries
                if use_cache:
                    self._add_to_query_cache(cache_key, result)
                
                return result
                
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
            
            # Call search_memories with explicit parameters
            memories = await self.search_memories(
                query=content,
                limit=limit * 2,
                agent_id=agent_id,
                memory_type=memory_type
            )
            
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
        Uses efficient batching for better performance.
        """
        try:
            total_processed = 0
            total_memories = 0
            batch_size = self.batch_size
            
            async with AsyncSessionLocal() as session:
                # Count total memories for progress tracking
                count_result = await session.execute(select(func.count(MemoryEntry.id)))
                total_count = count_result.scalar_one()
                
                if total_count == 0:
                    return {"status": "success", "processed": 0, "message": "No memories to index"}
                
                # Process in batches to avoid memory issues with large datasets
                offset = 0
                
                while offset < total_count:
                    # Get batch of memories with optimized loading
                    result = await session.execute(
                        select(MemoryEntry)
                        .options(selectinload(MemoryEntry.collection))
                        .order_by(MemoryEntry.id)
                        .limit(batch_size)
                        .offset(offset)
                    )
                    memories_batch = result.scalars().all()
                    
                    if not memories_batch:
                        break
                        
                    # Prepare data for batch processing
                    memory_data = []
                    for memory in memories_batch:
                        metadata = {
                            "memory_type": memory.memory_type,
                            "importance_score": memory.importance_score,
                            "tags": ",".join(memory.tags) if memory.tags else ""
                        }
                        # Only add non-None values to metadata
                        if memory.agent_id:
                            metadata["agent_id"] = str(memory.agent_id)
                        if memory.session_id:
                            metadata["session_id"] = memory.session_id
                        
                        memory_data.append((str(memory.id), memory.content, metadata))
                    
                    # Add embeddings in batch
                    batch_processed = await vector_search_service.batch_add_embeddings(memory_data)
                    
                    total_processed += batch_processed
                    total_memories += len(memories_batch)
                    offset += batch_size
                    
                    # Log progress
                    progress_pct = min(100, round((offset / total_count) * 100))
                    self.logger.info(f"Vector indexing progress: {progress_pct}% ({offset}/{total_count})")
                
                self.logger.info(f"Rebuilt vector index for {total_processed}/{total_memories} memories")
                
                return {
                    "status": "success",
                    "total_memories": total_memories,
                    "processed": total_processed,
                    "message": f"Successfully indexed {total_processed} out of {total_memories} memories"
                }
                
        except Exception as e:
            self.logger.error(f"Error rebuilding vector index: {e}")
            return {
                "status": "error",
                "error": str(e),
                "message": "Failed to rebuild vector index"
            }


    def _generate_search_cache_key(self, *args, **kwargs) -> str:
        """Generate a cache key for search queries."""
        # Create a stable representation of the search parameters
        key_parts = []
        
        # Add positional args
        for arg in args:
            if isinstance(arg, (list, dict, set)):
                # Sort to ensure stable representation
                key_parts.append(str(sorted(arg) if isinstance(arg, (list, set)) else sorted(arg.items())))
            else:
                key_parts.append(str(arg))
        
        # Add keyword args (sorted by key)
        for key, value in sorted(kwargs.items()):
            if isinstance(value, (list, dict, set)):
                # Sort to ensure stable representation
                key_parts.append(f"{key}:{str(sorted(value) if isinstance(value, (list, set)) else sorted(value.items()))}")
            else:
                key_parts.append(f"{key}:{value}")
        
        # Join and hash to create a compact key
        import hashlib
        return f"search_query:{hashlib.md5(':'.join(key_parts).encode()).hexdigest()}"
    
    def _get_from_query_cache(self, key: str) -> Optional[Any]:
        """Get a value from the query cache."""
        if key not in self._query_cache:
            return None
            
        entry = self._query_cache[key]
        if entry["expires_at"] < datetime.utcnow():
            # Expired entry
            del self._query_cache[key]
            return None
            
        return entry["value"]
    
    def _add_to_query_cache(self, key: str, value: Any) -> None:
        """Add a value to the query cache."""
        # Limit cache size
        if len(self._query_cache) >= 100:  # Max 100 cached queries
            # Remove oldest entries
            oldest_keys = sorted(
                self._query_cache.keys(),
                key=lambda k: self._query_cache[k]["created_at"]
            )[:10]  # Remove 10 oldest
            
            for old_key in oldest_keys:
                del self._query_cache[old_key]
        
        self._query_cache[key] = {
            "value": value,
            "expires_at": datetime.utcnow() + self._query_cache_ttl,
            "created_at": datetime.utcnow()
        }
    
    def _cleanup_query_cache_if_needed(self) -> None:
        """Clean up expired entries in the query cache."""
        now = datetime.utcnow()
        if now - self._query_cache_last_cleanup < self._query_cache_cleanup_interval:
            return
            
        # Time to clean up
        expired_keys = [
            key for key, entry in self._query_cache.items()
            if entry["expires_at"] < now
        ]
        
        for key in expired_keys:
            del self._query_cache[key]
            
        self._query_cache_last_cleanup = now
    
    async def batch_create_memories(
        self,
        memories: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Create multiple memory entries in a single batch operation.
        
        Args:
            memories: List of memory entry data dictionaries
            
        Returns:
            Dictionary with results
        """
        try:
            created_count = 0
            error_count = 0
            created_ids = []
            
            async with AsyncSessionLocal() as session:
                # Process in smaller batches for better performance
                for i in range(0, len(memories), self.batch_size):
                    batch = memories[i:i+self.batch_size]
                    memory_entries = []
                    vector_data = []
                    
                    for memory_data in batch:
                        try:
                            memory_id = memory_data.get("id", uuid4())
                            if isinstance(memory_id, str):
                                memory_id = UUID(memory_id)
                                
                            memory_entry = MemoryEntry(
                                id=memory_id,
                                content=memory_data["content"],
                                memory_type=memory_data.get("memory_type", "general"),
                                meta_data=memory_data.get("metadata", {}),
                                collection_id=memory_data.get("collection_id"),
                                agent_id=memory_data.get("agent_id"),
                                session_id=memory_data.get("session_id"),
                                importance_score=memory_data.get("importance_score", 0.5),
                                tags=memory_data.get("tags", []),
                                created_at=datetime.utcnow(),
                                updated_at=datetime.utcnow()
                            )
                            
                            memory_entries.append(memory_entry)
                            
                            # Prepare vector data
                            metadata = {
                                "memory_type": memory_entry.memory_type,
                                "importance_score": memory_entry.importance_score,
                                "tags": ",".join(memory_entry.tags) if memory_entry.tags else ""
                            }
                            if memory_entry.agent_id:
                                metadata["agent_id"] = str(memory_entry.agent_id)
                            if memory_entry.session_id:
                                metadata["session_id"] = memory_entry.session_id
                                
                            vector_data.append((str(memory_entry.id), memory_entry.content, metadata))
                            created_ids.append(str(memory_entry.id))
                            
                        except Exception as e:
                            self.logger.error(f"Error preparing memory entry: {e}")
                            error_count += 1
                    
                    if memory_entries:
                        # Bulk insert memory entries
                        session.add_all(memory_entries)
                        await session.commit()
                        created_count += len(memory_entries)
                        
                        # Add to vector database in batch
                        if vector_data:
                            await vector_search_service.batch_add_embeddings(vector_data)
                        
                        # Cache entries
                        for entry in memory_entries:
                            await self._cache_memory_entry(entry)
            
            return {
                "status": "success",
                "created": created_count,
                "errors": error_count,
                "ids": created_ids
            }
            
        except Exception as e:
            self.logger.error(f"Error in batch memory creation: {e}")
            return {
                "status": "error",
                "message": str(e),
                "created": created_count,
                "errors": error_count + (len(memories) - created_count),
                "ids": created_ids
            }


# Global memory service instance
memory_service = MemoryService()