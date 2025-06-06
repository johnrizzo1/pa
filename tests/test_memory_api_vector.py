"""
Tests for memory API endpoints with vector search functionality.
"""

import pytest
import json
from unittest.mock import AsyncMock, patch
from uuid import uuid4
from fastapi.testclient import TestClient

from backend.main import app


class TestMemoryAPIVectorSearch:
    """Test memory API endpoints with vector search."""
    
    @pytest.fixture
    def client(self):
        """Create test client."""
        return TestClient(app)
    
    @pytest.fixture
    def mock_memory_service(self):
        """Mock memory service."""
        return AsyncMock()
    
    def test_semantic_search_endpoint(self, client, mock_memory_service):
        """Test semantic search endpoint."""
        # Mock memory entry with similarity score
        mock_memory = type('MockMemory', (), {
            'id': uuid4(),
            'content': 'Test content',
            'memory_type': 'test',
            'metadata': {},
            'collection_id': None,
            'agent_id': None,
            'session_id': None,
            'importance_score': 0.8,
            'tags': ['test'],
            'created_at': '2024-01-01T00:00:00',
            'updated_at': '2024-01-01T00:00:00',
            'similarity_score': 0.95
        })()
        
        mock_memory_service.semantic_search.return_value = [mock_memory]
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.post(
                "/api/v1/memory/semantic-search",
                json={
                    "query": "test query",
                    "limit": 10,
                    "threshold": 0.7,
                    "memory_type": "test"
                }
            )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["query"] == "test query"
        assert data["search_type"] == "semantic"
        assert len(data["results"]) == 1
        assert data["results"][0]["similarity_score"] == 0.95
        assert data["filters"]["memory_type"] == "test"
        
        # Verify service was called correctly
        mock_memory_service.semantic_search.assert_called_once_with(
            query="test query",
            limit=10,
            threshold=0.7,
            agent_id=None,
            memory_type="test",
            session_id=None
        )
    
    def test_enhanced_similar_memories_endpoint(self, client, mock_memory_service):
        """Test enhanced similar memories endpoint with filters."""
        # Mock memory entry
        mock_memory = type('MockMemory', (), {
            'id': uuid4(),
            'content': 'Similar content',
            'memory_type': 'general',
            'metadata': {},
            'collection_id': None,
            'agent_id': str(uuid4()),
            'session_id': 'session123',
            'importance_score': 0.7,
            'tags': [],
            'created_at': '2024-01-01T00:00:00',
            'updated_at': '2024-01-01T00:00:00',
            'similarity_score': 0.82
        })()
        
        mock_memory_service.get_memories_by_similarity.return_value = [mock_memory]
        
        agent_id = str(uuid4())
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.get(
                f"/api/v1/memory/similar?content=test content&limit=5&threshold=0.8&agent_id={agent_id}&memory_type=general"
            )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["content"] == "test content"
        assert data["threshold"] == 0.8
        assert len(data["similar_memories"]) == 1
        assert data["similar_memories"][0]["similarity_score"] == 0.82
        assert data["filters"]["agent_id"] == agent_id
        assert data["filters"]["memory_type"] == "general"
    
    def test_rebuild_index_endpoint(self, client, mock_memory_service):
        """Test rebuild vector index endpoint."""
        mock_memory_service.rebuild_vector_index.return_value = {
            "status": "success",
            "total_memories": 100,
            "processed": 95,
            "message": "Successfully indexed 95 out of 100 memories"
        }
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.post("/api/v1/memory/rebuild-index")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["status"] == "success"
        assert data["total_memories"] == 100
        assert data["processed"] == 95
        
        mock_memory_service.rebuild_vector_index.assert_called_once()
    
    def test_memory_stats_with_vector_info(self, client, mock_memory_service):
        """Test memory stats endpoint includes vector search information."""
        mock_memory_service.get_memory_stats.return_value = {
            "total_memories": 150,
            "total_collections": 5,
            "memory_types": {"general": 100, "conversation": 50},
            "cache_stats": {"hits": 80, "misses": 20},
            "vector_search": {
                "status": "available",
                "total_embeddings": 145,
                "collection_name": "memory_embeddings",
                "embedding_model": "all-MiniLM-L6-v2",
                "embedding_dimension": 384
            }
        }
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.get("/api/v1/memory/stats")
        
        assert response.status_code == 200
        data = response.json()
        
        assert data["total_memories"] == 150
        assert "vector_search" in data
        assert data["vector_search"]["status"] == "available"
        assert data["vector_search"]["total_embeddings"] == 145
        assert data["vector_search"]["embedding_model"] == "all-MiniLM-L6-v2"
    
    def test_semantic_search_validation(self, client):
        """Test semantic search request validation."""
        # Test missing query
        response = client.post(
            "/api/v1/memory/semantic-search",
            json={"limit": 10}
        )
        assert response.status_code == 422
        
        # Test invalid threshold
        response = client.post(
            "/api/v1/memory/semantic-search",
            json={
                "query": "test",
                "threshold": 1.5  # Invalid: > 1.0
            }
        )
        assert response.status_code == 422
        
        # Test invalid limit
        response = client.post(
            "/api/v1/memory/semantic-search",
            json={
                "query": "test",
                "limit": 100  # Invalid: > 50
            }
        )
        assert response.status_code == 422
    
    def test_semantic_search_error_handling(self, client, mock_memory_service):
        """Test semantic search error handling."""
        mock_memory_service.semantic_search.side_effect = Exception("Vector search failed")
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.post(
                "/api/v1/memory/semantic-search",
                json={"query": "test query"}
            )
        
        assert response.status_code == 500
        assert "Failed to perform semantic search" in response.json()["detail"]
    
    def test_rebuild_index_error_handling(self, client, mock_memory_service):
        """Test rebuild index error handling."""
        mock_memory_service.rebuild_vector_index.side_effect = Exception("Database error")
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.post("/api/v1/memory/rebuild-index")
        
        assert response.status_code == 500
        assert "Failed to rebuild vector index" in response.json()["detail"]
    
    def test_create_memory_with_vector_embedding(self, client, mock_memory_service):
        """Test that creating memory triggers vector embedding."""
        # Mock memory entry
        mock_memory = type('MockMemory', (), {
            'id': uuid4(),
            'content': 'New memory content',
            'memory_type': 'general',
            'metadata': {},
            'collection_id': None,
            'agent_id': None,
            'session_id': None,
            'importance_score': 0.5,
            'tags': [],
            'created_at': '2024-01-01T00:00:00',
            'updated_at': '2024-01-01T00:00:00'
        })()
        
        mock_memory_service.create_memory_entry.return_value = mock_memory
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.post(
                "/api/v1/memory/entries",
                json={
                    "content": "New memory content",
                    "memory_type": "general",
                    "importance_score": 0.5
                }
            )
        
        assert response.status_code == 200
        
        # Verify memory service was called (which should trigger vector embedding)
        mock_memory_service.create_memory_entry.assert_called_once()
        call_args = mock_memory_service.create_memory_entry.call_args
        assert call_args[1]["content"] == "New memory content"
    
    def test_update_memory_with_vector_update(self, client, mock_memory_service):
        """Test that updating memory content triggers vector embedding update."""
        memory_id = str(uuid4())
        
        # Mock updated memory entry
        mock_memory = type('MockMemory', (), {
            'id': memory_id,
            'content': 'Updated memory content',
            'memory_type': 'general',
            'metadata': {},
            'collection_id': None,
            'agent_id': None,
            'session_id': None,
            'importance_score': 0.8,
            'tags': ['updated'],
            'created_at': '2024-01-01T00:00:00',
            'updated_at': '2024-01-01T01:00:00'
        })()
        
        mock_memory_service.update_memory_entry.return_value = mock_memory
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.put(
                f"/api/v1/memory/entries/{memory_id}",
                json={
                    "content": "Updated memory content",
                    "importance_score": 0.8,
                    "tags": ["updated"]
                }
            )
        
        assert response.status_code == 200
        
        # Verify memory service was called (which should trigger vector embedding update)
        mock_memory_service.update_memory_entry.assert_called_once()
        call_args = mock_memory_service.update_memory_entry.call_args
        assert call_args[1]["content"] == "Updated memory content"
    
    def test_delete_memory_with_vector_cleanup(self, client, mock_memory_service):
        """Test that deleting memory triggers vector embedding cleanup."""
        memory_id = str(uuid4())
        
        mock_memory_service.delete_memory_entry.return_value = True
        
        with patch('backend.api.routes.memory.memory_service', mock_memory_service):
            response = client.delete(f"/api/v1/memory/entries/{memory_id}")
        
        assert response.status_code == 200
        assert response.json()["status"] == "deleted"
        
        # Verify memory service was called (which should trigger vector embedding cleanup)
        mock_memory_service.delete_memory_entry.assert_called_once_with(memory_id)


if __name__ == "__main__":
    pytest.main([__file__])