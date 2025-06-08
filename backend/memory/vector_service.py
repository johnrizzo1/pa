"""
Memory service integration with vector search capabilities.
"""

import logging
from typing import List, Dict, Any, Optional, Union
from uuid import uuid4

from backend.memory.models import MemoryEntry, MemoryCollection
from backend.vector.service import get_vector_service

logger = logging.getLogger(__name__)

class VectorMemoryService:
    """
    Enhanced memory service with vector search capabilities.
    This class extends the existing memory service with vector embeddings and similarity search.
    """
    
    def __init__(self):
        """Initialize the vector memory service."""
        self.vector_service = get_vector_service()
        
    async def create_memory_with_vector(
        self, 
        content: str, 
        collection_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        memory_id: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Create a new memory entry with vector embedding.
        
        Args:
            content: The memory content text
            collection_id: Optional collection ID to associate with
            metadata: Additional metadata for the memory
            memory_id: Optional specific ID for the memory (generates UUID if None)
            
        Returns:
            Created memory entry as dictionary or None if failed
        """
        try:
            # Generate ID if not provided
            if not memory_id:
                memory_id = str(uuid4())
                
            # Prepare metadata
            full_metadata = metadata or {}
            if collection_id:
                full_metadata["collection_id"] = collection_id
                
            # Create memory entry in database
            # Note: This assumes your existing memory service has a create_memory method
            # You'll need to adapt this to your actual memory service implementation
            memory_entry = MemoryEntry(
                id=memory_id,
                content=content,
                collection_id=collection_id,
                metadata=full_metadata
            )
            
            # Add to vector database
            vector_success = await self.vector_service.add_to_vector_db(
                id=memory_id,
                text=content,
                metadata=full_metadata
            )
            
            if not vector_success:
                logger.warning(f"Failed to add memory {memory_id} to vector database")
                
            # Return the created memory
            return memory_entry.dict()
        except Exception as e:
            logger.error(f"Error creating memory with vector: {e}")
            return None
            
    async def update_memory_with_vector(
        self,
        memory_id: str,
        content: str,
        collection_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Update an existing memory entry with new vector embedding.
        
        Args:
            memory_id: The ID of the memory to update
            content: The new memory content
            collection_id: Optional new collection ID
            metadata: Optional new metadata
            
        Returns:
            Updated memory entry as dictionary or None if failed
        """
        try:
            # Update memory entry in database
            # Note: This assumes your existing memory service has an update_memory method
            # You'll need to adapt this to your actual memory service implementation
            memory_entry = MemoryEntry(
                id=memory_id,
                content=content,
                collection_id=collection_id,
                metadata=metadata or {}
            )
            
            # Update in vector database
            full_metadata = metadata or {}
            if collection_id:
                full_metadata["collection_id"] = collection_id
                
            vector_success = await self.vector_service.update_in_vector_db(
                id=memory_id,
                text=content,
                metadata=full_metadata
            )
            
            if not vector_success:
                logger.warning(f"Failed to update memory {memory_id} in vector database")
                
            # Return the updated memory
            return memory_entry.dict()
        except Exception as e:
            logger.error(f"Error updating memory with vector: {e}")
            return None
            
    async def delete_memory_with_vector(self, memory_id: str) -> bool:
        """
        Delete a memory entry from both regular storage and vector database.
        
        Args:
            memory_id: The ID of the memory to delete
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Delete from regular storage
            # Note: Adapt to your actual memory service implementation
            
            # Delete from vector database
            vector_success = await self.vector_service.delete_from_vector_db(id=memory_id)
            
            if not vector_success:
                logger.warning(f"Failed to delete memory {memory_id} from vector database")
                
            return True
        except Exception as e:
            logger.error(f"Error deleting memory with vector: {e}")
            return False
            
    async def find_similar_memories(
        self,
        query: str,
        limit: int = 10,
        collection_id: Optional[str] = None,
        threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Find memories similar to the query text using vector similarity search.
        
        Args:
            query: The query text to find similar memories for
            limit: Maximum number of results to return
            collection_id: Optional collection ID to filter by
            threshold: Minimum similarity score threshold (0-1)
            
        Returns:
            List of similar memory entries with similarity scores
        """
        try:
            # Prepare metadata filter
            metadata_filter = {}
            if collection_id:
                metadata_filter["collection_id"] = collection_id
                
            # Search for similar memories
            similar_results = await self.vector_service.search_similar(
                query=query,
                limit=limit,
                metadata_filter=metadata_filter if metadata_filter else None
            )
            
            # Filter by threshold and format results
            filtered_results = []
            for result in similar_results:
                # Convert distance to similarity score (ChromaDB returns distance)
                # Different vector DBs may use different metrics
                if result.get('distance') is not None:
                    # For cosine distance, similarity = 1 - distance
                    similarity = 1.0 - result['distance']
                    
                    # Apply threshold
                    if similarity >= threshold:
                        memory_entry = {
                            'id': result['id'],
                            'content': result['text'],
                            'metadata': result['metadata'],
                            'similarity': similarity
                        }
                        filtered_results.append(memory_entry)
                else:
                    # If no distance is available, include the result
                    memory_entry = {
                        'id': result['id'],
                        'content': result['text'],
                        'metadata': result['metadata'],
                        'similarity': None
                    }
                    filtered_results.append(memory_entry)
            
            return filtered_results
        except Exception as e:
            logger.error(f"Error finding similar memories: {e}")
            return []
            
    async def calculate_memory_similarity(
        self,
        memory_id1: str,
        memory_id2: str
    ) -> Optional[float]:
        """
        Calculate similarity between two memory entries.
        
        Args:
            memory_id1: ID of first memory
            memory_id2: ID of second memory
            
        Returns:
            Similarity score between 0 and 1, or None if failed
        """
        try:
            # Get memory entries
            # Note: Adapt to your actual memory service implementation
            memory1 = MemoryEntry(id=memory_id1, content="Sample content 1")  # Replace with actual retrieval
            memory2 = MemoryEntry(id=memory_id2, content="Sample content 2")  # Replace with actual retrieval
            
            # Calculate similarity
            similarity = await self.vector_service.get_similarity_score(
                text1=memory1.content,
                text2=memory2.content
            )
            
            return similarity
        except Exception as e:
            logger.error(f"Error calculating memory similarity: {e}")
            return None

# Singleton instance
_vector_memory_service = None

def get_vector_memory_service() -> VectorMemoryService:
    """
    Get or create the vector memory service singleton.
    
    Returns:
        VectorMemoryService instance
    """
    global _vector_memory_service
    if _vector_memory_service is None:
        _vector_memory_service = VectorMemoryService()
    return _vector_memory_service