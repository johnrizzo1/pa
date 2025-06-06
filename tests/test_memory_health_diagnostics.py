"""
Tests for memory service health check and diagnostics endpoints.
"""
import pytest
import time
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
from datetime import datetime

from backend.main_memory import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


class TestHealthEndpoints:
    """Test health check endpoints."""
    
    def test_basic_health_check_success(self, client):
        """Test basic health check endpoint returns healthy status."""
        with patch('backend.core.database.check_db_health', return_value=True), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value={"status": "available", "total_embeddings": 100}), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value={"redis_available": True}):
            
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "healthy"
            assert data["service"] == "memory-service"
            assert data["version"] == "0.1.0"
            assert data["port"] == 8080
            assert "timestamp" in data
            assert "checks" in data
            
            # Check that all critical services are healthy
            assert data["checks"]["database"]["status"] == "healthy"
            assert data["checks"]["chromadb"]["status"] == "healthy"
            assert data["checks"]["redis"]["status"] == "healthy"
    
    def test_health_check_database_failure(self, client):
        """Test health check when database is unhealthy."""
        with patch('backend.api.routes.health.check_db_health', return_value=False), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats',
                   return_value={"status": "available"}), \
             patch('backend.core.cache.cache_service.get_stats',
                   return_value={"redis_available": True}):
            
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "unhealthy"
            assert data["checks"]["database"]["status"] == "unhealthy"
            assert "PostgreSQL connection failed" in data["checks"]["database"]["message"]
    
    def test_health_check_chromadb_failure(self, client):
        """Test health check when ChromaDB is unhealthy."""
        with patch('backend.core.database.check_db_health', return_value=True), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value={"status": "error", "error": "Connection failed"}), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value={"redis_available": True}):
            
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "unhealthy"
            assert data["checks"]["chromadb"]["status"] == "unhealthy"
            assert "Connection failed" in data["checks"]["chromadb"]["message"]
    
    def test_health_check_redis_degraded(self, client):
        """Test health check when Redis is unavailable (should still be healthy)."""
        with patch('backend.core.database.check_db_health', return_value=True), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value={"status": "available"}), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value={"redis_available": False}):
            
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "healthy"  # Redis failure doesn't make service unhealthy
            assert data["checks"]["redis"]["status"] == "degraded"
            assert "in-memory cache" in data["checks"]["redis"]["message"]


class TestStatsEndpoint:
    """Test diagnostics stats endpoint."""
    
    def test_stats_endpoint_success(self, client):
        """Test stats endpoint returns comprehensive diagnostics."""
        mock_memory_stats = {
            "total_memories": 150,
            "total_collections": 5,
            "memory_types": {"general": 100, "conversation": 50},
            "cache_stats": {"redis_available": True},
            "vector_search": {"status": "available", "total_embeddings": 150}
        }
        
        mock_cache_stats = {
            "redis_available": True,
            "memory_cache_size": 25,
            "memory_cache_max_size": 1000,
            "redis_used_memory": "2.5MB",
            "redis_connected_clients": 3
        }
        
        mock_vector_stats = {
            "status": "available",
            "total_embeddings": 150,
            "collection_name": "memory_embeddings",
            "embedding_model": "all-MiniLM-L6-v2",
            "embedding_dimension": 384
        }
        
        with patch('backend.memory.service.memory_service.get_memory_stats', 
                   return_value=mock_memory_stats), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value=mock_cache_stats), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value=mock_vector_stats):
            
            response = client.get("/api/v1/stats")
            assert response.status_code == 200
            
            data = response.json()
            assert data["service"] == "memory-service"
            assert "timestamp" in data
            
            # Check uptime information
            assert "uptime" in data
            assert "seconds" in data["uptime"]
            assert "human_readable" in data["uptime"]
            assert "started_at" in data["uptime"]
            
            # Check memory system stats
            assert data["memory_system"]["total_memories"] == 150
            assert data["memory_system"]["total_collections"] == 5
            assert data["memory_system"]["embeddings_count"] == 150
            assert data["memory_system"]["embeddings_sync_ratio"] == 1.0
            
            # Check vector search stats
            assert data["vector_search"]["status"] == "available"
            assert data["vector_search"]["total_embeddings"] == 150
            assert data["vector_search"]["embedding_model"] == "all-MiniLM-L6-v2"
            
            # Check cache stats
            assert data["cache"]["redis_available"] is True
            assert data["cache"]["memory_cache_size"] == 25
            assert data["cache"]["redis_used_memory"] == "2.5MB"
            
            # Check performance metrics
            assert "performance" in data
            assert "estimated_query_latency" in data["performance"]
            
            # Check database info
            assert "database" in data
    
    def test_stats_endpoint_error_handling(self, client):
        """Test stats endpoint error handling."""
        with patch('backend.memory.service.memory_service.get_memory_stats',
                   side_effect=Exception("Database error")):
            
            response = client.get("/api/v1/stats")
            assert response.status_code == 500
            response_data = response.json()
            # The error response format includes both 'error' and 'status_code' fields
            assert "Failed to retrieve diagnostics stats" in response_data.get("error", "")


class TestDetailedHealthCheck:
    """Test detailed health check endpoint."""
    
    def test_detailed_health_check_success(self, client):
        """Test detailed health check with all services healthy."""
        mock_memory_stats = {
            "total_memories": 100,
            "total_collections": 3,
            "memory_types": {"general": 80, "conversation": 20}
        }
        
        mock_vector_stats = {
            "status": "available",
            "total_embeddings": 100,
            "collection_name": "memory_embeddings",
            "embedding_model": "all-MiniLM-L6-v2"
        }
        
        mock_cache_stats = {
            "redis_available": True,
            "memory_cache_size": 10,
            "redis_used_memory": "1.2MB",
            "redis_connected_clients": 2
        }
        
        with patch('backend.core.database.check_db_health', return_value=True), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value=mock_vector_stats), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value=mock_cache_stats), \
             patch('backend.memory.service.memory_service.get_memory_stats', 
                   return_value=mock_memory_stats):
            
            response = client.get("/api/v1/health/detailed")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "healthy"
            assert data["service"] == "memory-service"
            assert "uptime_seconds" in data
            
            # Check all service checks
            checks = data["checks"]
            assert checks["database"]["status"] == "healthy"
            assert checks["database"]["critical"] is True
            assert checks["database"]["type"] == "PostgreSQL"
            
            assert checks["chromadb"]["status"] == "healthy"
            assert checks["chromadb"]["critical"] is True
            assert checks["chromadb"]["type"] == "ChromaDB Vector Database"
            assert "details" in checks["chromadb"]
            
            assert checks["redis"]["status"] == "healthy"
            assert checks["redis"]["critical"] is False
            assert checks["redis"]["type"] == "Redis Cache"
            
            assert checks["memory_service"]["status"] == "healthy"
            assert checks["memory_service"]["critical"] is True
            
            # Check summary
            assert "summary" in data
            assert data["summary"]["healthy_checks"] == 4
            assert data["summary"]["total_checks"] == 4
            assert data["summary"]["health_percentage"] == 100.0
    
    def test_detailed_health_check_mixed_status(self, client):
        """Test detailed health check with mixed service statuses."""
        with patch('backend.core.database.check_db_health', return_value=True), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value={"status": "error", "error": "Connection timeout"}), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value={"redis_available": False}), \
             patch('backend.memory.service.memory_service.get_memory_stats', 
                   return_value={"total_memories": 50}):
            
            response = client.get("/api/v1/health/detailed")
            assert response.status_code == 200
            
            data = response.json()
            assert data["status"] == "unhealthy"  # ChromaDB failure makes it unhealthy
            
            checks = data["checks"]
            assert checks["database"]["status"] == "healthy"
            assert checks["chromadb"]["status"] == "unhealthy"
            assert checks["redis"]["status"] == "degraded"
            assert checks["memory_service"]["status"] == "healthy"
            
            # Check summary reflects mixed status
            assert data["summary"]["healthy_checks"] == 2  # database and memory_service
            assert data["summary"]["total_checks"] == 4
            assert data["summary"]["health_percentage"] == 50.0


class TestKubernetesEndpoints:
    """Test Kubernetes-style health endpoints."""
    
    def test_readiness_check(self, client):
        """Test readiness endpoint."""
        response = client.get("/api/v1/ready")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "ready"
        assert data["service"] == "memory-service"
        assert "timestamp" in data
    
    def test_liveness_check(self, client):
        """Test liveness endpoint."""
        response = client.get("/api/v1/live")
        assert response.status_code == 200
        
        data = response.json()
        assert data["status"] == "alive"
        assert data["service"] == "memory-service"
        assert "timestamp" in data


class TestLoggingIntegration:
    """Test that health checks use structured logging."""
    
    def test_health_check_logging(self, client):
        """Test that health checks generate appropriate logs."""
        with patch('backend.core.database.check_db_health', return_value=True), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value={"status": "available"}), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value={"redis_available": True}), \
             patch('backend.api.routes.health.logger') as mock_logger:
            
            response = client.get("/api/v1/health")
            assert response.status_code == 200
            
            # Verify structured logging was called
            mock_logger.info.assert_called()
            call_args = mock_logger.info.call_args
            assert "Health check completed" in call_args[0]
            assert "status" in call_args[1]
            assert "checks_count" in call_args[1]
    
    def test_stats_logging(self, client):
        """Test that stats endpoint generates appropriate logs."""
        with patch('backend.memory.service.memory_service.get_memory_stats', 
                   return_value={"total_memories": 100}), \
             patch('backend.core.cache.cache_service.get_stats', 
                   return_value={"redis_available": True}), \
             patch('backend.memory.vector_service.vector_search_service.get_memory_embedding_stats', 
                   return_value={"status": "available", "total_embeddings": 100}), \
             patch('backend.api.routes.health.logger') as mock_logger:
            
            response = client.get("/api/v1/stats")
            assert response.status_code == 200
            
            # Verify structured logging was called
            mock_logger.info.assert_called()
            call_args = mock_logger.info.call_args
            assert "Diagnostics stats retrieved" in call_args[0]
            assert "total_memories" in call_args[1]
            assert "uptime_seconds" in call_args[1]


if __name__ == "__main__":
    pytest.main([__file__])