"""
Tests for vector search functionality.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from uuid import uuid4

from backend.memory.vector_service import VectorSearchService
from backend.memory.service import MemoryService
from backend.memory.models import MemoryEntry


class TestVectorSearchService:
    """Test cases for VectorSearchService."""
    
    @pytest.fixture
    def vector_service(self):
        """Create a vector search service instance."""
        return VectorSearchService()
    
    @pytest.fixture
    def mock_chroma_client(self):
        """Mock ChromaDB client."""
        mock_client = Mock()
        mock_collection = Mock()
        mock_client.get_collection.return_value = mock_collection
        mock_client.create_collection.return_value = mock_collection
        return mock_client, mock_collection
    
    @pytest.fixture
    def mock_embedding_model(self):
        """Mock sentence transformer model."""
        mock_model = Mock()
        mock_model.encode.return_value = [0.1, 0.2, 0.3, 0.4] * 96  # 384 dimensions
        return mock_model
    
    @pytest.mark.asyncio
    async def test_initialize_success(self, vector_service, mock_chroma_client, mock_embedding_model):
        """Test successful initialization."""
        mock_client, mock_collection = mock_chroma_client
        
        with patch('chromadb.HttpClient', return_value=mock_client), \
             patch('sentence_transformers.SentenceTransformer', return_value=mock_embedding_model):
            
            await vector_service.initialize()
            
            assert vector_service._initialized is True
            assert vector_service.client == mock_client
            assert vector_service.collection == mock_collection
            assert vector_service.embedding_model == mock_embedding_model
    
    @pytest.mark.asyncio
    async def test_initialize_failure(self, vector_service):
        """Test initialization failure."""
        with patch('chromadb.HttpClient', side_effect=Exception("Connection failed")):
            await vector_service.initialize()
            
            assert vector_service._initialized is False
    
    @pytest.mark.asyncio
    async def test_add_memory_embedding(self, vector_service, mock_chroma_client, mock_embedding_model):
        """Test adding memory embedding."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service.embedding_model = mock_embedding_model
        vector_service._initialized = True
        
        memory_id = str(uuid4())
        content = "Test memory content"
        metadata = {"type": "test"}
        
        result = await vector_service.add_memory_embedding(memory_id, content, metadata)
        
        assert result is True
        mock_collection.add.assert_called_once()
        
        # Check the call arguments
        call_args = mock_collection.add.call_args
        assert call_args[1]['ids'] == [memory_id]
        assert call_args[1]['documents'] == [content]
        assert len(call_args[1]['embeddings']) == 1
        assert len(call_args[1]['metadatas']) == 1
    
    @pytest.mark.asyncio
    async def test_search_similar_memories(self, vector_service, mock_chroma_client, mock_embedding_model):
        """Test searching for similar memories."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service.embedding_model = mock_embedding_model
        vector_service._initialized = True
        
        # Mock search results
        mock_collection.query.return_value = {
            'ids': [['mem1', 'mem2']],
            'distances': [[0.2, 0.4]],
            'metadatas': [[{'memory_id': 'mem1'}, {'memory_id': 'mem2'}]]
        }
        
        results = await vector_service.search_similar_memories("test query", limit=2, threshold=0.5)
        
        assert len(results) == 2
        assert results[0][0] == 'mem1'  # memory_id
        assert results[0][1] == 0.8     # similarity score (1 - 0.2)
        assert results[1][0] == 'mem2'
        assert results[1][1] == 0.6     # similarity score (1 - 0.4)
    
    @pytest.mark.asyncio
    async def test_search_with_threshold_filter(self, vector_service, mock_chroma_client, mock_embedding_model):
        """Test search with similarity threshold filtering."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service.embedding_model = mock_embedding_model
        vector_service._initialized = True
        
        # Mock search results with one below threshold
        mock_collection.query.return_value = {
            'ids': [['mem1', 'mem2']],
            'distances': [[0.2, 0.8]],  # Second one will be below 0.7 threshold
            'metadatas': [[{'memory_id': 'mem1'}, {'memory_id': 'mem2'}]]
        }
        
        results = await vector_service.search_similar_memories("test query", threshold=0.7)
        
        assert len(results) == 1  # Only one result above threshold
        assert results[0][0] == 'mem1'
    
    @pytest.mark.asyncio
    async def test_update_memory_embedding(self, vector_service, mock_chroma_client, mock_embedding_model):
        """Test updating memory embedding."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service.embedding_model = mock_embedding_model
        vector_service._initialized = True
        
        memory_id = str(uuid4())
        content = "Updated content"
        
        result = await vector_service.update_memory_embedding(memory_id, content)
        
        assert result is True
        mock_collection.update.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_remove_memory_embedding(self, vector_service, mock_chroma_client):
        """Test removing memory embedding."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service._initialized = True
        
        memory_id = str(uuid4())
        
        result = await vector_service.remove_memory_embedding(memory_id)
        
        assert result is True
        mock_collection.delete.assert_called_once_with(ids=[memory_id])
    
    @pytest.mark.asyncio
    async def test_batch_add_embeddings(self, vector_service, mock_chroma_client, mock_embedding_model):
        """Test batch adding embeddings."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service.embedding_model = mock_embedding_model
        vector_service._initialized = True
        
        memory_data = [
            (str(uuid4()), "Content 1", {"type": "test1"}),
            (str(uuid4()), "Content 2", {"type": "test2"})
        ]
        
        result = await vector_service.batch_add_embeddings(memory_data)
        
        assert result == 2
        mock_collection.add.assert_called_once()
        
        # Check batch call
        call_args = mock_collection.add.call_args
        assert len(call_args[1]['ids']) == 2
        assert len(call_args[1]['documents']) == 2
        assert len(call_args[1]['embeddings']) == 2
        assert len(call_args[1]['metadatas']) == 2
    
    @pytest.mark.asyncio
    async def test_get_memory_embedding_stats(self, vector_service, mock_chroma_client):
        """Test getting embedding statistics."""
        mock_client, mock_collection = mock_chroma_client
        vector_service.client = mock_client
        vector_service.collection = mock_collection
        vector_service._initialized = True
        
        mock_collection.get.return_value = {'ids': ['id1', 'id2', 'id3']}
        mock_collection.name = "test_collection"
        
        stats = await vector_service.get_memory_embedding_stats()
        
        assert stats['status'] == 'available'
        assert stats['total_embeddings'] == 3
        assert stats['collection_name'] == 'test_collection'
        assert stats['embedding_model'] == 'all-MiniLM-L6-v2'
        assert stats['embedding_dimension'] == 384


class TestMemoryServiceWithVectorSearch:
    """Test memory service integration with vector search."""
    
    @pytest.fixture
    def memory_service(self):
        """Create memory service instance."""
        return MemoryService()
    
    @pytest.fixture
    def mock_vector_service(self):
        """Mock vector search service."""
        mock_service = AsyncMock()
        return mock_service
    
    @pytest.mark.asyncio
    async def test_create_memory_with_vector_embedding(self, memory_service, mock_vector_service):
        """Test creating memory entry with vector embedding."""
        with patch('backend.memory.service.vector_search_service', mock_vector_service), \
             patch('backend.memory.service.AsyncSessionLocal') as mock_session:
            
            # Mock database session
            mock_db_session = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_db_session
            
            # Mock memory entry
            mock_memory = Mock()
            mock_memory.id = uuid4()
            mock_memory.content = "Test content"
            mock_db_session.refresh = AsyncMock()
            
            # Mock vector service response
            mock_vector_service.add_memory_embedding.return_value = True
            
            # This would normally create a memory, but we're mocking the database
            # The test verifies that vector service is called correctly
            try:
                await memory_service.create_memory_entry("Test content")
            except:
                pass  # Expected due to mocking
            
            # Verify vector service was called
            mock_vector_service.add_memory_embedding.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_semantic_search_with_vector_results(self, memory_service, mock_vector_service):
        """Test semantic search using vector similarity."""
        with patch('backend.memory.service.vector_search_service', mock_vector_service), \
             patch('backend.memory.service.AsyncSessionLocal') as mock_session:
            
            # Mock vector search results
            memory_id = str(uuid4())
            mock_vector_service.search_similar_memories.return_value = [
                (memory_id, 0.85, {"memory_type": "test"})
            ]
            
            # Mock database session and query
            mock_db_session = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_db_session
            
            mock_memory = Mock()
            mock_memory.id = memory_id
            mock_memory.content = "Test content"
            mock_memory.similarity_score = None
            
            mock_result = Mock()
            mock_result.scalar_one_or_none.return_value = mock_memory
            mock_db_session.execute.return_value = mock_result
            
            results = await memory_service.semantic_search("test query")
            
            # Verify vector service was called
            mock_vector_service.search_similar_memories.assert_called_once()
            
            # Verify results processing
            assert len(results) == 1
            assert results[0].similarity_score == 0.85
    
    @pytest.mark.asyncio
    async def test_rebuild_vector_index(self, memory_service, mock_vector_service):
        """Test rebuilding vector index."""
        with patch('backend.memory.service.vector_search_service', mock_vector_service), \
             patch('backend.memory.service.AsyncSessionLocal') as mock_session:
            
            # Mock database session
            mock_db_session = AsyncMock()
            mock_session.return_value.__aenter__.return_value = mock_db_session
            
            # Mock memories from database
            mock_memory1 = Mock()
            mock_memory1.id = uuid4()
            mock_memory1.content = "Content 1"
            mock_memory1.memory_type = "test"
            mock_memory1.agent_id = None
            mock_memory1.session_id = None
            mock_memory1.importance_score = 0.5
            mock_memory1.tags = []
            
            mock_memory2 = Mock()
            mock_memory2.id = uuid4()
            mock_memory2.content = "Content 2"
            mock_memory2.memory_type = "test"
            mock_memory2.agent_id = None
            mock_memory2.session_id = None
            mock_memory2.importance_score = 0.7
            mock_memory2.tags = ["tag1"]
            
            mock_result = Mock()
            mock_result.scalars.return_value.all.return_value = [mock_memory1, mock_memory2]
            mock_db_session.execute.return_value = mock_result
            
            # Mock vector service batch response
            mock_vector_service.batch_add_embeddings.return_value = 2
            
            result = await memory_service.rebuild_vector_index()
            
            # Verify vector service was called with correct data
            mock_vector_service.batch_add_embeddings.assert_called_once()
            call_args = mock_vector_service.batch_add_embeddings.call_args[0][0]
            assert len(call_args) == 2
            
            # Verify result
            assert result['status'] == 'success'
            assert result['total_memories'] == 2
            assert result['processed'] == 2


if __name__ == "__main__":
    pytest.main([__file__])