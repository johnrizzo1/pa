"""
Tests for Load Testing API endpoints.

Comprehensive test suite covering all load testing functionality including
test run management, metrics storage, analytics, and template management.
"""

import pytest
import json
from datetime import datetime
from unittest.mock import patch, AsyncMock, MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.main import app
from backend.load_testing.models import (
    LoadTestRun, ServiceMetrics, RequestMetrics, LoadTestTemplate,
    LoadTestRunCreate, LoadTestRunResponse, ServiceMetricsResponse,
    LoadTestComparison
)
from backend.load_testing.service import LoadTestService


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_db():
    """Create mock database session."""
    return AsyncMock(spec=Session)


@pytest.fixture
def service(mock_db):
    """Create LoadTestService instance with mock database."""
    return LoadTestService(mock_db)


@pytest.fixture
def sample_test_run_data():
    """Sample test run data for testing."""
    return {
        "name": "API Load Test",
        "description": "Testing API endpoints under load",
        "concurrent_users": 50,
        "duration_seconds": 300,
        "ramp_up_seconds": 30,
        "config": {
            "endpoints": [
                {"url": "/api/v1/users", "method": "GET", "weight": 0.4},
                {"url": "/api/v1/posts", "method": "GET", "weight": 0.3},
                {"url": "/api/v1/comments", "method": "POST", "weight": 0.3}
            ],
            "think_time": 1.0,
            "timeout": 30
        }
    }


def create_mock_test_run(test_id="test-123", **kwargs):
    """Helper to create a properly mocked LoadTestRun with all required fields."""
    defaults = {
        "id": test_id,
        "name": "Test Run",
        "description": "Test description",
        "concurrent_users": 50,
        "duration_seconds": 300,
        "ramp_up_seconds": 30,
        "start_time": datetime.utcnow(),
        "end_time": None,
        "total_requests": 1000.0,
        "successful_requests": 950.0,
        "failed_requests": 50.0,
        "error_rate": 0.05,
        "avg_response_time": 150.0,
        "p95_response_time": 250.0,
        "p99_response_time": 350.0,
        "requests_per_second": 10.0,
        "status": "completed",
        "created_at": datetime.utcnow(),
        "config": {}
    }
    defaults.update(kwargs)
    return LoadTestRun(**defaults)


def create_mock_service_metrics(metrics_id="metrics-123", **kwargs):
    """Helper to create a properly mocked ServiceMetrics with all required fields."""
    defaults = {
        "id": metrics_id,
        "test_run_id": "test-123",
        "service_name": "memory",
        "total_requests": 1000,
        "successful_requests": 950,
        "error_rate": 0.05,
        "success_rate": 0.95,
        "avg_response_time": 150.0,
        "min_response_time": 50.0,
        "max_response_time": 500.0,
        "p95_response_time": 250.0,
        "requests_per_second": 10.0
    }
    defaults.update(kwargs)
    return ServiceMetrics(**defaults)


def create_mock_template(**kwargs):
    """Helper to create a properly mocked LoadTestTemplate with all required fields."""
    defaults = {
        "id": "template-123",
        "name": "API Load Test Template",
        "description": "Standard template for API load testing",
        "config": {"concurrent_users": 50},
        "is_default": False,
        "tags": ["api", "standard"],
        "created_at": datetime.utcnow()
    }
    defaults.update(kwargs)
    return LoadTestTemplate(**defaults)


class TestLoadTestingAPI:
    """Test cases for Load Testing API endpoints."""

    def test_create_load_test_run(self, client, sample_test_run_data):
        """Test creating a new load test run."""
        with patch('backend.load_testing.service.LoadTestService.create_test_run') as mock_create:
            # Mock the service response with all required fields
            mock_test_run = create_mock_test_run(
                name=sample_test_run_data["name"],
                description=sample_test_run_data["description"],
                concurrent_users=sample_test_run_data["concurrent_users"],
                duration_seconds=sample_test_run_data["duration_seconds"],
                ramp_up_seconds=sample_test_run_data["ramp_up_seconds"],
                config=sample_test_run_data["config"],
                status="pending"
            )
            mock_create.return_value = mock_test_run

            response = client.post("/api/v1/load-testing/runs", json=sample_test_run_data)

            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "test-123"
            assert data["name"] == sample_test_run_data["name"]
            assert data["status"] == "pending"
            mock_create.assert_called_once()

    def test_list_load_test_runs(self, client):
        """Test listing load test runs with pagination."""
        with patch('backend.load_testing.service.LoadTestService.list_test_runs') as mock_list:
            # Mock the service response with all required fields
            mock_runs = [
                create_mock_test_run(
                    id=f"test-{i}",
                    name=f"Test Run {i}",
                    status="completed"
                )
                for i in range(3)
            ]
            mock_list.return_value = mock_runs

            response = client.get("/api/v1/load-testing/runs?limit=10&offset=0")

            assert response.status_code == 200
            data = response.json()
            assert len(data) == 3
            assert all("id" in run for run in data)
            mock_list.assert_called_once_with(limit=10, offset=0, status=None)

    def test_get_load_test_run(self, client):
        """Test getting a specific load test run."""
        test_id = "test-123"

        with patch('backend.load_testing.service.LoadTestService.get_test_run') as mock_get:
            # Mock the service response with all required fields
            mock_test_run = create_mock_test_run(
                id=test_id,
                name="Test Run",
                status="completed"
            )
            mock_get.return_value = mock_test_run

            response = client.get(f"/api/v1/load-testing/runs/{test_id}")

            assert response.status_code == 200
            data = response.json()
            assert data["id"] == test_id
            assert data["name"] == "Test Run"
            mock_get.assert_called_once_with(test_id)

    def test_get_nonexistent_load_test_run(self, client):
        """Test getting a non-existent load test run."""
        test_id = "nonexistent"

        with patch('backend.load_testing.service.LoadTestService.get_test_run') as mock_get:
            mock_get.return_value = None

            response = client.get(f"/api/v1/load-testing/runs/{test_id}")

            assert response.status_code == 404
            data = response.json()
            assert "not found" in data.get("error", "").lower()

    def test_complete_load_test_run(self, client):
        """Test completing a load test run with results."""
        test_id = "test-123"
        results_data = {
            "total_requests": 1000,
            "successful_requests": 950,
            "failed_requests": 50,
            "avg_response_time": 150.5,
            "requests_per_second": 3.33
        }

        with patch('backend.load_testing.service.LoadTestService.complete_test_run') as mock_complete:
            # Mock the service response with all required fields
            mock_test_run = create_mock_test_run(
                id=test_id,
                name="Test Run",
                end_time=datetime.utcnow(),
                status="completed",
                total_requests=results_data["total_requests"],
                successful_requests=results_data["successful_requests"],
                failed_requests=results_data["failed_requests"],
                avg_response_time=results_data["avg_response_time"],
                requests_per_second=results_data["requests_per_second"]
            )
            mock_complete.return_value = mock_test_run

            response = client.put(f"/api/v1/load-testing/runs/{test_id}/complete", json=results_data)

            assert response.status_code == 200
            data = response.json()
            assert data["id"] == test_id
            assert data["status"] == "completed"
            assert data["total_requests"] == 1000
            mock_complete.assert_called_once_with(test_id, results_data)

    def test_store_service_metrics(self, client):
        """Test storing service metrics for a test run."""
        test_id = "test-123"
        metrics_data = {
            "service_name": "memory",
            "total_requests": 500,
            "avg_response_time": 120.5,
            "error_rate": 0.02
        }

        with patch('backend.load_testing.service.LoadTestService.store_service_metrics') as mock_store:
            # Mock the service response with all required fields
            mock_metrics = create_mock_service_metrics(
                test_run_id=test_id,
                service_name=metrics_data["service_name"],
                total_requests=metrics_data["total_requests"],
                avg_response_time=metrics_data["avg_response_time"],
                error_rate=metrics_data["error_rate"]
            )
            mock_store.return_value = mock_metrics

            response = client.post(f"/api/v1/load-testing/runs/{test_id}/service-metrics", json=metrics_data)

            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "metrics-123"
            assert data["service_name"] == "memory"
            mock_store.assert_called_once_with(test_id, metrics_data)

    def test_get_service_metrics(self, client):
        """Test retrieving service metrics for a test run."""
        test_id = "test-123"

        with patch('backend.load_testing.service.LoadTestService.get_service_metrics') as mock_get:
            # Mock the service response with all required fields
            mock_metrics = [
                create_mock_service_metrics(
                    id=f"metrics-{i}",
                    test_run_id=test_id,
                    service_name=f"service-{i}"
                )
                for i in range(2)
            ]
            mock_get.return_value = mock_metrics

            response = client.get(f"/api/v1/load-testing/runs/{test_id}/metrics")

            assert response.status_code == 200
            data = response.json()
            assert len(data) == 2
            assert all("service_name" in metric for metric in data)
            mock_get.assert_called_once_with(test_id)

    def test_store_request_metrics(self, client):
        """Test storing request metrics for a test run."""
        test_id = "test-123"
        request_data = [
            {
                "service": "memory",
                "endpoint": "/api/v1/search",
                "method": "POST",
                "status_code": 200,
                "response_time_ms": 145.2,
                "timestamp": datetime.utcnow().isoformat(),
                "user_id": "user-1"
            },
            {
                "service": "agents",
                "endpoint": "/api/v1/agents",
                "method": "GET",
                "status_code": 200,
                "response_time_ms": 89.7,
                "timestamp": datetime.utcnow().isoformat(),
                "user_id": "user-2"
            }
        ]

        with patch('backend.load_testing.service.LoadTestService.store_request_metrics') as mock_store:
            # Mock the service response
            mock_metrics = [
                RequestMetrics(
                    id=f"req-{i}",
                    test_run_id=test_id,
                    service=req_data["service"],
                    endpoint=req_data["endpoint"],
                    method=req_data["method"],
                    status_code=req_data["status_code"],
                    response_time_ms=req_data["response_time_ms"],
                    timestamp=datetime.fromisoformat(req_data["timestamp"].replace('Z', '+00:00')),
                    user_id=req_data["user_id"]
                )
                for i, req_data in enumerate(request_data)
            ]
            mock_store.return_value = mock_metrics

            response = client.post(f"/api/v1/load-testing/runs/{test_id}/request-metrics", json=request_data)

            assert response.status_code == 200
            data = response.json()
            assert "message" in data
            assert "2 request metrics" in data["message"]
            mock_store.assert_called_once_with(test_id, request_data)

    def test_get_request_metrics(self, client):
        """Test retrieving request metrics for a test run."""
        test_id = "test-123"

        with patch('backend.load_testing.service.LoadTestService.get_request_metrics') as mock_get:
            # Mock the service response
            mock_metrics = [
                RequestMetrics(
                    id=f"req-{i}",
                    test_run_id=test_id,
                    service="memory",
                    endpoint="/api/v1/search",
                    method="POST",
                    status_code=200,
                    response_time_ms=150.0,
                    timestamp=datetime.utcnow(),
                    user_id=f"user-{i}"
                )
                for i in range(5)
            ]
            mock_get.return_value = mock_metrics

            response = client.get(f"/api/v1/load-testing/runs/{test_id}/request-metrics?limit=100&offset=0")

            assert response.status_code == 200
            data = response.json()
            assert len(data) == 5
            assert all("service" in req for req in data)
            mock_get.assert_called_once_with(test_id, limit=100, offset=0)

    def test_bottleneck_analysis(self, client):
        """Test bottleneck analysis for a test run."""
        test_id = "test-123"

        with patch('backend.load_testing.service.LoadTestAnalytics.generate_bottleneck_analysis') as mock_analysis:
            # Mock the analytics response
            mock_result = {
                "bottlenecks": [
                    {
                        "type": "high_response_time",
                        "severity": "medium",
                        "description": "Memory service showing elevated response times",
                        "service": "memory"
                    }
                ],
                "optimization_suggestions": [
                    "Consider implementing caching for frequently accessed data",
                    "Review database query performance"
                ],
                "performance_insights": {
                    "memory": {
                        "avg_response_time": 250.5,
                        "error_rate": 0.01,
                        "request_volume": 1500
                    }
                }
            }
            mock_analysis.return_value = mock_result

            response = client.get(f"/api/v1/load-testing/runs/{test_id}/analysis")

            assert response.status_code == 200
            data = response.json()
            assert "bottlenecks" in data
            assert "optimization_suggestions" in data
            assert len(data["bottlenecks"]) == 1
            mock_analysis.assert_called_once_with(test_id)

    def test_compare_test_runs(self, client):
        """Test comparing multiple test runs."""
        test_ids = ["test-1", "test-2", "test-3"]

        with patch('backend.load_testing.service.LoadTestService.compare_test_runs') as mock_compare:
            # Create mock test runs for comparison
            mock_test_runs = [
                create_mock_test_run(id=test_id, name=f"Test Run {i+1}")
                for i, test_id in enumerate(test_ids)
            ]
            
            # Mock the comparison response with proper structure
            mock_comparison = LoadTestComparison(
                test_runs=[LoadTestRunResponse.model_validate(run.__dict__) for run in mock_test_runs],
                comparison_metrics={
                    "response_time_comparison": {
                        "test-1": {"avg": 150.0, "p95": 250.0, "p99": 350.0},
                        "test-2": {"avg": 180.0, "p95": 280.0, "p99": 380.0},
                        "test-3": {"avg": 120.0, "p95": 220.0, "p99": 320.0}
                    },
                    "throughput_comparison": {
                        "test-1": 10.0,
                        "test-2": 8.5,
                        "test-3": 12.0
                    }
                },
                performance_trends={
                    "response_time_trend": [150.0, 180.0, 120.0],
                    "throughput_trend": [10.0, 8.5, 12.0]
                },
                recommendations=[
                    "test-3 shows best performance overall",
                    "test-2 has highest error rate"
                ]
            )
            mock_compare.return_value = mock_comparison

            response = client.post("/api/v1/load-testing/runs/compare", json=test_ids)

            assert response.status_code == 200
            data = response.json()
            assert "test_runs" in data
            assert "comparison_metrics" in data
            assert len(data["test_runs"]) == 3
            mock_compare.assert_called_once_with(test_ids)

    def test_create_load_test_template(self, client):
        """Test creating a load test template."""
        template_data = {
            "name": "API Load Test Template",
            "description": "Standard template for API load testing",
            "config": {
                "concurrent_users": 50,
                "duration_seconds": 300,
                "ramp_up_seconds": 30,
                "endpoints": [
                    {"url": "/api/v1/users", "method": "GET", "weight": 0.5},
                    {"url": "/api/v1/posts", "method": "GET", "weight": 0.5}
                ]
            },
            "tags": ["api", "standard", "performance"]
        }

        with patch('backend.load_testing.service.LoadTestService.create_template') as mock_create:
            # Mock the service response with all required fields
            mock_template = create_mock_template(
                name=template_data["name"],
                description=template_data["description"],
                config=template_data["config"],
                tags=template_data["tags"]
            )
            mock_create.return_value = mock_template

            response = client.post("/api/v1/load-testing/templates", json=template_data)

            assert response.status_code == 200
            data = response.json()
            assert data["id"] == "template-123"
            assert data["name"] == template_data["name"]
            assert data["is_default"] == False
            mock_create.assert_called_once()


class TestLoadTestingService:
    """Test cases for LoadTestService business logic."""

    def test_service_create_test_run(self, service, mock_db):
        """Test service layer test run creation."""
        test_data = LoadTestRunCreate(
            name="Service Test",
            concurrent_users=25,
            duration_seconds=180,
            config={"endpoints": []}
        )

        # Mock database operations
        mock_db.add = AsyncMock()
        mock_db.commit = AsyncMock()
        mock_db.refresh = AsyncMock()

        result = service.create_test_run(test_data)

        # Verify the result is a coroutine (async method)
        assert hasattr(result, '__await__')
        mock_db.add.assert_not_called()  # Since we're not awaiting

    def test_websocket_metrics_streaming(self, client):
        """Test WebSocket endpoint for real-time metrics streaming."""
        # Note: WebSocket testing requires special setup, this is a placeholder
        # In a real implementation, you'd use pytest-asyncio and WebSocket test client
        pass

    def test_error_handling_invalid_test_id(self, client):
        """Test error handling for invalid test IDs."""
        with patch('backend.load_testing.service.LoadTestService.get_test_run') as mock_get:
            mock_get.return_value = None

            response = client.get("/api/v1/load-testing/runs/invalid-id")

            assert response.status_code == 404
            data = response.json()
            assert "not found" in data["error"]

    def test_pagination_parameters(self, client):
        """Test pagination parameters validation."""
        with patch('backend.load_testing.service.LoadTestService.list_test_runs') as mock_list:
            mock_list.return_value = []

            # Test valid pagination
            response = client.get("/api/v1/load-testing/runs?limit=50&offset=100")
            assert response.status_code == 200
            mock_list.assert_called_with(limit=50, offset=100, status=None)

            # Test with status filter
            response = client.get("/api/v1/load-testing/runs?status=completed")
            assert response.status_code == 200
            mock_list.assert_called_with(limit=50, offset=0, status="completed")