"""
Vector Embedding and Search Service

This module provides vector embedding generation and similarity search 
functionality using sentence-transformers and ChromaDB.
"""

import os
import logging
import asyncio
from typing import List, Dict, Any, Optional, Union
import numpy as np
from sentence_transformers import SentenceTransformer
import chromadb
from chromadb.config import Settings
from chromadb.utils import embedding_functions

from backend.core.config import settings
from backend.core.cache import get_cache_manager

logger = logging.getLogger(__name__)

class VectorService:
    """Vector embedding and search service using sentence-transformers and ChromaDB"""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2", collection_name: str = "memories"):
        """
        Initialize the vector service
        
        Args:
            model_name: The sentence-transformers model to use
            collection_name: The ChromaDB collection name
        """
        self.model_name = model_name
        self.collection_name = collection_name
        self.cache = get_cache_manager()
        
        # Initialize embedding model
        try:
            self.embedding_model = SentenceTransformer(model_name)
            logger.info(f"Initialized sentence-transformer model: {model_name}")
        except Exception as e:
            logger.error(f"Failed to initialize sentence-transformer model: {e}")
            self.embedding_model = None
            
        # Initialize ChromaDB client
        try:
            # Check if we're using Docker or local ChromaDB
            chroma_host = os.environ.get("CHROMA_HOST", "localhost")
            chroma_port = int(os.environ.get("CHROMA_PORT", "8000"))
            
            if os.environ.get("CHROMA_USE_HTTP", "true").lower() == "true":
                # HTTP client for Docker or remote ChromaDB
                self.chroma_client = chromadb.HttpClient(
                    host=chroma_host,
                    port=chroma_port,
                    settings=Settings(
                        chroma_api_impl="rest",
                        chroma_server_host=chroma_host,
                        chroma_server_http_port=chroma_port
                    )
                )
            else:
                # Persistent client for local ChromaDB
                persist_directory = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_data")
                self.chroma_client = chromadb.PersistentClient(
                    path=persist_directory,
                    settings=Settings(
                        persist_directory=persist_directory
                    )
                )
                
            # Set up embedding function
            self.embedding_function = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name=model_name
            )
            
            # Get or create collection
            self.collection = self.chroma_client.get_or_create_collection(
                name=collection_name,
                embedding_function=self.embedding_function
            )
            
            logger.info(f"Connected to ChromaDB and initialized collection: {collection_name}")
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB: {e}")
            self.chroma_client = None
            self.collection = None
    
    async def get_embedding(self, text: str) -> Optional[List[float]]:
        """
        Generate embedding for a text string with caching
        
        Args:
            text: The text to generate embedding for
            
        Returns:
            List of embedding values or None if failed
        """
        if not self.embedding_model:
            logger.error("Embedding model not initialized")
            return None
            
        # Check cache first
        cache_key = f"embedding:{self.model_name}:{hash(text)}"
        cached_embedding = await self.cache.get(cache_key)
        if cached_embedding is not None:
            logger.debug(f"Cache hit for embedding: {cache_key}")
            return cached_embedding
            
        try:
            # Run in executor to avoid blocking
            embedding = await asyncio.to_thread(
                self.embedding_model.encode, 
                text, 
                convert_to_numpy=True
            )
            
            # Convert to list for JSON serialization
            embedding_list = embedding.tolist()
            
            # Cache the result (1 day TTL)
            await self.cache.set(cache_key, embedding_list, ttl=86400)
            
            return embedding_list
        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            return None
    
    async def add_to_vector_db(
        self, 
        id: str, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add a document to the vector database
        
        Args:
            id: Unique identifier for the document
            text: Text content to embed and store
            metadata: Additional metadata to store with the document
            
        Returns:
            True if successful, False otherwise
        """
        if not self.collection:
            logger.error("ChromaDB collection not initialized")
            return False
            
        try:
            # No need to generate embeddings manually, the collection's
            # embedding function will handle it
            self.collection.add(
                ids=[id],
                documents=[text],
                metadatas=[metadata or {}]
            )
            logger.info(f"Added document to vector DB: {id}")
            return True
        except Exception as e:
            logger.error(f"Error adding to vector DB: {e}")
            return False
    
    async def delete_from_vector_db(self, id: str) -> bool:
        """
        Delete a document from the vector database
        
        Args:
            id: Unique identifier for the document
            
        Returns:
            True if successful, False otherwise
        """
        if not self.collection:
            logger.error("ChromaDB collection not initialized")
            return False
            
        try:
            self.collection.delete(ids=[id])
            logger.info(f"Deleted document from vector DB: {id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting from vector DB: {e}")
            return False
    
    async def update_in_vector_db(
        self, 
        id: str, 
        text: str, 
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Update a document in the vector database
        
        Args:
            id: Unique identifier for the document
            text: New text content
            metadata: New metadata
            
        Returns:
            True if successful, False otherwise
        """
        if not self.collection:
            logger.error("ChromaDB collection not initialized")
            return False
            
        try:
            # ChromaDB doesn't have a direct update operation
            # Delete and add again
            self.collection.delete(ids=[id])
            self.collection.add(
                ids=[id],
                documents=[text],
                metadatas=[metadata or {}]
            )
            logger.info(f"Updated document in vector DB: {id}")
            return True
        except Exception as e:
            logger.error(f"Error updating in vector DB: {e}")
            return False
    
    async def search_similar(
        self, 
        query: str, 
        limit: int = 10, 
        metadata_filter: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for similar documents in the vector database
        
        Args:
            query: The search query text
            limit: Maximum number of results to return
            metadata_filter: Filter results by metadata fields
            
        Returns:
            List of similar documents with their metadata and similarity scores
        """
        if not self.collection:
            logger.error("ChromaDB collection not initialized")
            return []
            
        try:
            # Execute the query
            results = self.collection.query(
                query_texts=[query],
                n_results=limit,
                where=metadata_filter
            )
            
            # Format the results
            formatted_results = []
            if results and len(results['ids']) > 0:
                for i, doc_id in enumerate(results['ids'][0]):
                    formatted_results.append({
                        'id': doc_id,
                        'text': results['documents'][0][i],
                        'metadata': results['metadatas'][0][i],
                        'distance': results['distances'][0][i] if 'distances' in results else None
                    })
            
            return formatted_results
        except Exception as e:
            logger.error(f"Error searching vector DB: {e}")
            return []
    
    async def get_similarity_score(self, text1: str, text2: str) -> Optional[float]:
        """
        Calculate similarity score between two text strings
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score between 0 and 1, or None if failed
        """
        if not self.embedding_model:
            logger.error("Embedding model not initialized")
            return None
            
        try:
            # Get embeddings
            emb1 = await self.get_embedding(text1)
            emb2 = await self.get_embedding(text2)
            
            if emb1 is None or emb2 is None:
                return None
                
            # Convert to numpy arrays for calculation
            emb1_np = np.array(emb1)
            emb2_np = np.array(emb2)
            
            # Calculate cosine similarity
            similarity = np.dot(emb1_np, emb2_np) / (
                np.linalg.norm(emb1_np) * np.linalg.norm(emb2_np)
            )
            
            return float(similarity)
        except Exception as e:
            logger.error(f"Error calculating similarity: {e}")
            return None
            
    async def health_check(self) -> Dict[str, Any]:
        """
        Check the health of the vector service
        
        Returns:
            Dictionary with health status information
        """
        status = {
            "embedding_model": {
                "initialized": self.embedding_model is not None,
                "model_name": self.model_name if self.embedding_model else None
            },
            "vector_db": {
                "initialized": self.collection is not None,
                "collection_name": self.collection_name if self.collection else None,
                "document_count": None
            }
        }
        
        # Get document count if collection is available
        if self.collection:
            try:
                count_result = self.collection.count()
                status["vector_db"]["document_count"] = count_result
            except Exception as e:
                logger.error(f"Error getting document count: {e}")
                
        return status

# Singleton instance
_vector_service = None

def get_vector_service() -> VectorService:
    """
    Get or create the vector service singleton
    
    Returns:
        VectorService instance
    """
    global _vector_service
    if _vector_service is None:
        model_name = os.environ.get("VECTOR_MODEL", "all-MiniLM-L6-v2")
        collection_name = os.environ.get("VECTOR_COLLECTION", "memories")
        _vector_service = VectorService(model_name, collection_name)
    return _vector_service