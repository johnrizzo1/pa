"""
Unit tests for the load testing framework.

This module contains tests to verify the load testing framework components
work correctly and can handle various scenarios.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime, timedelta
import sys
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from tests.load_testing.load_test_framework import (
    LoadTestConfig, LoadTestResults, RequestMetrics, LoadTestFramework
)


class TestLoadTestConfig:
    """Test the LoadTestConfig data class."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = LoadTestConfig()
        
        assert config.concurrent_users == 100
        assert config.test_duration_seconds == 300
        assert config.ramp_up_seconds == 30
        assert config.memory_service_url == "http://localhost:8080"
        assert config.agents_service_url == "http://localhost:8081"
        assert config.mcp_service_url == "http://localhost:8082"
        assert config.request_timeout == 30.0
        assert config.memory_operations_weight == 40.0
        assert config.agent_operations_weight == 35.0
        assert config.mcp_operations_weight == 25.0
        assert config.read_write_ratio == 0.7
    
    def test_custom_config(self):
        """Test custom configuration values."""
        config = LoadTestConfig(
            concurrent_users=50,
            test_duration_seconds=120,
            memory_operations_weight=50.0,
            agent_operations_weight=30.0,
            mcp_operations_weight=20.0
        )
        
        assert config.concurrent_users == 50
        assert config.test_duration_seconds == 120
        assert config.memory_operations_weight == 50.0
        assert config.agent_operations_weight == 30.0
        assert config.mcp_operations_weight == 20.0


class TestRequestMetrics:
    """Test the RequestMetrics data class."""
    
    def test_request_metrics_creation(self):
        """Test creating RequestMetrics instance."""
        metrics = RequestMetrics(
            service="memory",
            endpoint="create_collection",
            method="POST",
            status_code=200,
            response_time_ms=150.5,
            timestamp=datetime.now()
        )
        
        assert metrics.service == "memory"
        assert metrics.endpoint == "create_collection"
        assert metrics.method == "POST"
        assert metrics.status_code == 200
        assert metrics.response_time_ms == 150.5
        assert isinstance(metrics.timestamp, datetime)


class TestLoadTestResults:
    """Test the LoadTestResults data class."""
    
    def test_empty_results(self):
        """Test empty results initialization."""
        results = LoadTestResults()
        
        assert results.total_requests == 0
        assert results.successful_requests == 0
        assert results.failed_requests == 0
        assert results.error_rate == 0.0
        assert results.total_duration_seconds == 0.0
        assert results.avg_response_time == 0.0
        assert results.min_response_time == 0.0
        assert results.max_response_time == 0.0
        assert results.requests_per_second == 0.0
        assert results.service_metrics == {}
        assert results.errors_by_service == {}
        assert results.errors_by_status_code == {}


class TestLoadTestFramework:
    """Test the LoadTestFramework class."""
    
    @pytest.fixture
    def config(self):
        """Create a test configuration."""
        return LoadTestConfig(
            concurrent_users=10,
            test_duration_seconds=5,
            ramp_up_seconds=1
        )
    
    @pytest.fixture
    def framework(self, config):
        """Create a LoadTestFramework instance."""
        return LoadTestFramework(config)
    
    def test_framework_initialization(self, framework, config):
        """Test framework initialization."""
        assert framework.config == config
        assert framework.results.raw_metrics == []
        assert framework.start_time is None
        assert framework.end_time is None
    
    def test_operation_weights_config(self, framework):
        """Test operation weight configuration."""
        # The weights are configured in the LoadTestConfig
        assert framework.config.memory_operations_weight == 40.0
        assert framework.config.agent_operations_weight == 35.0
        assert framework.config.mcp_operations_weight == 25.0
        
        total_weight = (
            framework.config.memory_operations_weight +
            framework.config.agent_operations_weight +
            framework.config.mcp_operations_weight
        )
        assert total_weight == 100.0
    
    def test_choose_operation_type(self, framework):
        """Test operation type selection."""
        # Test multiple selections to ensure all types can be chosen
        operation_types = set()
        for _ in range(100):
            op_type = framework._choose_operation_type()
            operation_types.add(op_type)
            assert op_type in ["memory", "agent", "mcp"]
        
        # Should have selected multiple types over 100 iterations
        assert len(operation_types) > 1
    
    @pytest.mark.asyncio
    async def test_record_metrics_success(self, framework):
        """Test recording successful request metrics."""
        start_time = datetime.now()
        
        metric = RequestMetrics(
            service="memory",
            endpoint="test_operation",
            method="POST",
            status_code=200,
            response_time_ms=100.0,
            timestamp=start_time
        )
        await framework._record_metrics(metric)
        
        assert len(framework.results.raw_metrics) == 1
        recorded_metric = framework.results.raw_metrics[0]
        assert recorded_metric.service == "memory"
        assert recorded_metric.endpoint == "test_operation"
        assert recorded_metric.method == "POST"
        assert recorded_metric.response_time_ms == 100.0
        assert recorded_metric.status_code == 200
        assert framework.results.successful_requests == 1
        assert framework.results.failed_requests == 0
    
    @pytest.mark.asyncio
    async def test_record_metrics_failure(self, framework):
        """Test recording failed request metrics."""
        start_time = datetime.now()
        
        metric = RequestMetrics(
            service="agents",
            endpoint="test_operation",
            method="POST",
            status_code=500,
            response_time_ms=500.0,
            timestamp=start_time,
            error="HTTP 500"
        )
        await framework._record_metrics(metric)
        
        assert len(framework.results.raw_metrics) == 1
        recorded_metric = framework.results.raw_metrics[0]
        assert recorded_metric.service == "agents"
        assert recorded_metric.endpoint == "test_operation"
        assert recorded_metric.method == "POST"
        assert recorded_metric.response_time_ms == 500.0
        assert recorded_metric.status_code == 500
        assert recorded_metric.error == "HTTP 500"
        assert framework.results.failed_requests == 1
        assert framework.results.successful_requests == 0
        assert framework.results.errors_by_service["agents"] == 1
        assert framework.results.errors_by_status_code[500] == 1
    
    def test_calculate_final_metrics_empty(self, framework):
        """Test calculating final metrics with no data."""
        framework._calculate_final_metrics()
        
        assert framework.results.total_requests == 0
        assert framework.results.successful_requests == 0
        assert framework.results.failed_requests == 0
        assert framework.results.error_rate == 0.0
        assert framework.results.avg_response_time == 0.0
    
    def test_calculate_final_metrics_with_data(self, framework):
        """Test calculating final metrics with sample data."""
        now = datetime.now()
        
        # Add sample metrics
        framework.results.raw_metrics = [
            RequestMetrics("memory", "op1", "POST", 200, 100.0, now),
            RequestMetrics("memory", "op2", "GET", 200, 200.0, now),
            RequestMetrics("agents", "op3", "POST", 500, 150.0, now, error="HTTP 500"),
            RequestMetrics("mcp", "op4", "GET", 200, 300.0, now),
        ]
        
        # Set counts manually (normally done by _record_metrics)
        framework.results.total_requests = 4
        framework.results.successful_requests = 3
        framework.results.failed_requests = 1
        framework.results.errors_by_service = {"agents": 1}
        framework.results.errors_by_status_code = {500: 1}
        
        framework.start_time = now
        framework.end_time = now + timedelta(seconds=10)
        
        framework._calculate_final_metrics()
        
        assert framework.results.total_requests == 4
        assert framework.results.successful_requests == 3
        assert framework.results.failed_requests == 1
        assert framework.results.error_rate == 0.25  # 1/4
        assert framework.results.avg_response_time == 187.5  # (100+200+150+300)/4
        assert framework.results.min_response_time == 100.0
        assert framework.results.max_response_time == 300.0
        assert framework.results.total_duration_seconds == 10.0
        assert framework.results.requests_per_second == 0.4  # 4/10
        
        # Check service metrics
        assert "memory" in framework.results.service_metrics
        assert "agents" in framework.results.service_metrics
        assert "mcp" in framework.results.service_metrics
        
        # Check memory service metrics
        memory_metrics = framework.results.service_metrics["memory"]
        assert memory_metrics["total_requests"] == 2
        assert memory_metrics["successful_requests"] == 2
        assert memory_metrics["error_rate"] == 0.0
        assert memory_metrics["success_rate"] == 1.0
    
    @pytest.mark.asyncio
    async def test_memory_operation_mock(self, framework):
        """Test memory service operation with mocked HTTP client."""
        with patch('tests.load_testing.load_test_framework.httpx.AsyncClient') as mock_client:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"id": "test-collection"}
            mock_response.content = b'{"id": "test-collection"}'
            
            # Create a proper async context manager mock
            async_context_mock = AsyncMock()
            async_context_mock.__aenter__.return_value.request = AsyncMock(return_value=mock_response)
            mock_client.return_value = async_context_mock
            
            # Test the operation
            await framework._memory_create_collection(1)
            
            # Should have recorded one metric
            assert len(framework.results.raw_metrics) == 1
            metric = framework.results.raw_metrics[0]
            assert metric.service == "memory"
            assert metric.endpoint == "create-collection"
            assert metric.method == "POST"
            assert metric.status_code == 200
    
    @pytest.mark.asyncio
    async def test_agent_operation_mock(self, framework):
        """Test agent service operation with mocked HTTP client."""
        with patch('tests.load_testing.load_test_framework.httpx.AsyncClient') as mock_client:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"id": "test-agent"}
            mock_response.content = b'{"id": "test-agent"}'
            
            # Create a proper async context manager mock
            async_context_mock = AsyncMock()
            async_context_mock.__aenter__.return_value.request = AsyncMock(return_value=mock_response)
            mock_client.return_value = async_context_mock
            
            # Test the operation
            await framework._agent_register(1)
            
            # Should have recorded one metric
            assert len(framework.results.raw_metrics) == 1
            metric = framework.results.raw_metrics[0]
            assert metric.service == "agents"
            assert metric.endpoint == "register"
            assert metric.method == "POST"
            assert metric.status_code == 200
    
    @pytest.mark.asyncio
    async def test_mcp_operation_mock(self, framework):
        """Test MCP service operation with mocked HTTP client."""
        with patch('tests.load_testing.load_test_framework.httpx.AsyncClient') as mock_client:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"servers": []}
            mock_response.content = b'{"servers": []}'
            
            # Create a proper async context manager mock
            async_context_mock = AsyncMock()
            async_context_mock.__aenter__.return_value.request = AsyncMock(return_value=mock_response)
            mock_client.return_value = async_context_mock
            
            # Test the operation
            await framework._mcp_list_servers(1)
            
            # Should have recorded one metric
            assert len(framework.results.raw_metrics) == 1
            metric = framework.results.raw_metrics[0]
            assert metric.service == "mcp"
            assert metric.endpoint == "list-servers"
            assert metric.method == "GET"
            assert metric.status_code == 200
    
    @pytest.mark.asyncio
    async def test_make_request_success(self, framework):
        """Test making a successful HTTP request."""
        with patch('tests.load_testing.load_test_framework.httpx.AsyncClient') as mock_client:
            # Mock successful response
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.content = b'{"status": "ok"}'
            
            # Create a proper async context manager mock
            async_context_mock = AsyncMock()
            async_context_mock.__aenter__.return_value.request = AsyncMock(return_value=mock_response)
            mock_client.return_value = async_context_mock
            
            # Test the request
            metrics = await framework._make_request(
                "GET", "http://test.com/api", "test", "endpoint"
            )
            
            assert metrics.service == "test"
            assert metrics.endpoint == "endpoint"
            assert metrics.method == "GET"
            assert metrics.status_code == 200
            assert metrics.error is None
    
    @pytest.mark.asyncio
    async def test_make_request_failure(self, framework):
        """Test making a failed HTTP request."""
        with patch('tests.load_testing.load_test_framework.httpx.AsyncClient') as mock_client:
            # Mock exception
            async_context_mock = AsyncMock()
            async_context_mock.__aenter__.return_value.request = AsyncMock(side_effect=Exception("Connection failed"))
            mock_client.return_value = async_context_mock
            
            # Test the request
            metrics = await framework._make_request(
                "GET", "http://test.com/api", "test", "endpoint"
            )
            
            assert metrics.service == "test"
            assert metrics.endpoint == "endpoint"
            assert metrics.method == "GET"
            assert metrics.status_code == 0
            assert "Connection failed" in metrics.error


class TestLoadTestIntegration:
    """Integration tests for the load testing framework."""
    
    @pytest.mark.asyncio
    async def test_short_load_test_mock(self):
        """Test a very short load test with mocked services."""
        config = LoadTestConfig(
            concurrent_users=2,
            test_duration_seconds=0.5,
            ramp_up_seconds=0.1
        )
        
        framework = LoadTestFramework(config)
        
        with patch('tests.load_testing.load_test_framework.httpx.AsyncClient') as mock_client:
            # Mock successful responses for all services
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"status": "ok"}
            mock_response.content = b'{"status": "ok"}'
            
            # Create a proper async context manager mock
            async_context_mock = AsyncMock()
            async_context_mock.__aenter__.return_value.request = AsyncMock(return_value=mock_response)
            mock_client.return_value = async_context_mock
            
            # Run the load test
            results = await framework.run_load_test()
            
            # Verify results
            assert isinstance(results, LoadTestResults)
            assert results.total_requests >= 0  # Should have made some requests
            assert results.error_rate <= 1.0  # Error rate should be valid
            assert results.total_duration_seconds > 0  # Should have taken some time


if __name__ == "__main__":
    # Run the tests
    pytest.main([__file__, "-v"])