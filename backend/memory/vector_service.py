"""
Vector search service for semantic memory retrieval using ChromaDB.
"""

import asyncio
import logging
import uuid
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

import chromadb
from chromadb.config import Settings as ChromaSettings
from sentence_transformers import SentenceTransformer
import numpy as np

from backend.core.config import settings

logger = logging.getLogger(__name__)


class VectorSearchService:
    """Service for vector-based semantic search using ChromaDB."""
    
    def __init__(self):
        self.logger = logger
        self.client = None
        self.collection = None
        self.embedding_model = None
        self._initialized = False
        
    async def initialize(self):
        """Initialize ChromaDB client and embedding model."""
        if self._initialized:
            return
            
        try:
            # Initialize ChromaDB client for v1.0.0 server
            # Based on testing, the server supports v2 API but may have tenant issues
            try:
                # Try approach 1: Simple client without tenant/database
                self.client = chromadb.HttpClient(
                    host=settings.CHROMADB_HOST,
                    port=settings.CHROMADB_PORT
                )
                
                # Test the connection by attempting to get heartbeat via client
                # This will help us understand if the client can communicate
                try:
                    collections = self.client.list_collections()
                    self.logger.info(f"Connected to ChromaDB successfully. Found {len(collections)} collections.")
                except Exception as list_error:
                    self.logger.warning(f"Client created but list_collections failed: {list_error}")
                    
                    # Try creating a test collection to verify functionality
                    try:
                        test_collection = self.client.get_or_create_collection(
                            name="connection_test",
                            metadata={"description": "Test collection for connection verification"}
                        )
                        self.logger.info("Successfully created/accessed test collection")
                        
                        # Clean up test collection
                        try:
                            self.client.delete_collection("connection_test")
                            self.logger.info("Cleaned up test collection")
                        except:
                            pass  # Ignore cleanup errors
                            
                    except Exception as create_error:
                        self.logger.error(f"Cannot create collections: {create_error}")
                        raise create_error
                        
            except Exception as e:
                self.logger.error(f"Failed to initialize ChromaDB client: {e}")
                raise e
            
            # Get or create collection for memories
            try:
                self.collection = self.client.get_collection("memory_embeddings")
                self.logger.info("Connected to existing ChromaDB collection")
            except Exception:
                self.collection = self.client.create_collection(
                    name="memory_embeddings",
                    metadata={"description": "Memory embeddings for semantic search"}
                )
                self.logger.info("Created new ChromaDB collection")
            
            # Initialize embedding model
            self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
            self.logger.info("Initialized sentence transformer model")
            
            self._initialized = True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize vector search service: {e}")
            # Fall back to basic functionality without vector search
            self._initialized = False
    
    async def add_memory_embedding(
        self,
        memory_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Add a memory embedding to the vector database."""
        if not self._initialized:
            await self.initialize()
            
        if not self._initialized:
            self.logger.warning("Vector search not available, skipping embedding")
            return False
            
        try:
            # Generate embedding
            embedding = await self._generate_embedding(content)
            
            # Prepare metadata
            doc_metadata = {
                "memory_id": memory_id,
                "content_preview": content[:200] + "..." if len(content) > 200 else content,
                "created_at": datetime.utcnow().isoformat(),
                **(metadata or {})
            }
            
            # Add to ChromaDB
            self.collection.add(
                embeddings=[embedding.tolist()],
                documents=[content],
                metadatas=[doc_metadata],
                ids=[memory_id]
            )
            
            self.logger.debug(f"Added embedding for memory: {memory_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error adding memory embedding {memory_id}: {e}")
            return False
    
    async def update_memory_embedding(
        self,
        memory_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Update an existing memory embedding."""
        if not self._initialized:
            await self.initialize()
            
        if not self._initialized:
            return False
            
        try:
            # Generate new embedding
            embedding = await self._generate_embedding(content)
            
            # Prepare metadata
            doc_metadata = {
                "memory_id": memory_id,
                "content_preview": content[:200] + "..." if len(content) > 200 else content,
                "updated_at": datetime.utcnow().isoformat(),
                **(metadata or {})
            }
            
            # Update in ChromaDB
            self.collection.update(
                embeddings=[embedding.tolist()],
                documents=[content],
                metadatas=[doc_metadata],
                ids=[memory_id]
            )
            
            self.logger.debug(f"Updated embedding for memory: {memory_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error updating memory embedding {memory_id}: {e}")
            return False
    
    async def remove_memory_embedding(self, memory_id: str) -> bool:
        """Remove a memory embedding from the vector database."""
        if not self._initialized:
            await self.initialize()
            
        if not self._initialized:
            return False
            
        try:
            self.collection.delete(ids=[memory_id])
            self.logger.debug(f"Removed embedding for memory: {memory_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error removing memory embedding {memory_id}: {e}")
            return False
    
    async def search_similar_memories(
        self,
        query: str,
        limit: int = 10,
        threshold: float = 0.7,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        """
        Search for memories similar to the query.
        
        Returns:
            List of tuples: (memory_id, similarity_score, metadata)
        """
        if not self._initialized:
            await self.initialize()
            
        if not self._initialized:
            self.logger.warning("Vector search not available, returning empty results")
            return []
            
        try:
            # Generate query embedding
            query_embedding = await self._generate_embedding(query)
            
            # Prepare where clause for filtering
            where_clause = None
            if filter_metadata:
                where_clause = filter_metadata
            
            # Search in ChromaDB
            results = self.collection.query(
                query_embeddings=[query_embedding.tolist()],
                n_results=limit,
                where=where_clause,
                include=["metadatas", "distances"]
            )
            
            # Process results
            similar_memories = []
            if results['ids'] and results['ids'][0]:
                for i, memory_id in enumerate(results['ids'][0]):
                    distance = results['distances'][0][i]
                    # Convert distance to similarity score (1 - normalized_distance)
                    similarity = max(0, 1 - distance)
                    
                    if similarity >= threshold:
                        metadata = results['metadatas'][0][i] if results['metadatas'] else {}
                        similar_memories.append((memory_id, similarity, metadata))
            
            self.logger.debug(f"Found {len(similar_memories)} similar memories for query")
            return similar_memories
            
        except Exception as e:
            self.logger.error(f"Error searching similar memories: {e}")
            return []
    
    async def get_memory_embedding_stats(self) -> Dict[str, Any]:
        """Get statistics about the vector database."""
        if not self._initialized:
            await self.initialize()
            
        if not self._initialized:
            return {"status": "unavailable", "error": "Vector search not initialized"}
            
        try:
            # Get collection info
            collection_info = self.collection.get()
            total_embeddings = len(collection_info['ids']) if collection_info['ids'] else 0
            
            return {
                "status": "available",
                "total_embeddings": total_embeddings,
                "collection_name": self.collection.name,
                "embedding_model": "all-MiniLM-L6-v2",
                "embedding_dimension": 384  # Dimension of all-MiniLM-L6-v2
            }
            
        except Exception as e:
            self.logger.error(f"Error getting embedding stats: {e}")
            return {"status": "error", "error": str(e)}
    
    async def _generate_embedding(self, text: str) -> np.ndarray:
        """Generate embedding for the given text."""
        if not self.embedding_model:
            raise RuntimeError("Embedding model not initialized")
            
        # Run embedding generation in thread pool to avoid blocking
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None, 
            self.embedding_model.encode, 
            text
        )
        return embedding
    
    async def batch_add_embeddings(
        self,
        memory_data: List[Tuple[str, str, Optional[Dict[str, Any]]]]
    ) -> int:
        """
        Add multiple memory embeddings in batch.
        
        Args:
            memory_data: List of (memory_id, content, metadata) tuples
            
        Returns:
            Number of successfully added embeddings
        """
        if not self._initialized:
            await self.initialize()
            
        if not self._initialized:
            return 0
            
        try:
            if not memory_data:
                return 0
                
            # Generate embeddings for all content
            contents = [data[1] for data in memory_data]
            embeddings = []
            
            for content in contents:
                embedding = await self._generate_embedding(content)
                embeddings.append(embedding.tolist())
            
            # Prepare data for ChromaDB
            ids = [data[0] for data in memory_data]
            documents = contents
            metadatas = []
            
            for memory_id, content, metadata in memory_data:
                doc_metadata = {
                    "memory_id": memory_id,
                    "content_preview": content[:200] + "..." if len(content) > 200 else content,
                    "created_at": datetime.utcnow().isoformat(),
                    **(metadata or {})
                }
                metadatas.append(doc_metadata)
            
            # Add to ChromaDB in batch
            self.collection.add(
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
                ids=ids
            )
            
            self.logger.info(f"Added {len(memory_data)} embeddings in batch")
            return len(memory_data)
            
        except Exception as e:
            self.logger.error(f"Error in batch adding embeddings: {e}")
            return 0


# Global vector search service instance
vector_search_service = VectorSearchService()