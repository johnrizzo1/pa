"""
Test script for advanced search capabilities in the memory system.
"""

import asyncio
import json
from datetime import datetime, timedelta
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.main_memory_with_api import app
from backend.memory.service import memory_service


@pytest.fixture
def client():
    """Create a test client for the FastAPI app."""
    return TestClient(app)


@pytest.fixture
async def setup_test_data():
    """Set up test data for advanced search testing."""
    # Create test data with various attributes for testing search capabilities
    test_data = []
    
    # Create memories with different creation dates
    base_date = datetime.utcnow()
    
    # Memory 1: Created 10 days ago, high importance
    memory1 = await memory_service.create_memory_entry(
        content="Important information about project architecture",
        memory_type="technical",
        metadata={
            "project": "AI Assistant",
            "category": "architecture",
            "priority": "high",
            "details": {
                "component": "memory",
                "version": "1.0"
            }
        },
        importance_score=0.9,
        tags=["architecture", "important", "technical"]
    )
    memory1.created_at = base_date - timedelta(days=10)
    test_data.append(memory1)
    
    # Memory 2: Created 5 days ago, medium importance
    memory2 = await memory_service.create_memory_entry(
        content="Meeting notes about feature planning",
        memory_type="meeting",
        metadata={
            "project": "AI Assistant",
            "category": "planning",
            "priority": "medium",
            "details": {
                "component": "general",
                "version": "1.0"
            }
        },
        importance_score=0.6,
        tags=["meeting", "planning"]
    )
    memory2.created_at = base_date - timedelta(days=5)
    test_data.append(memory2)
    
    # Memory 3: Created 2 days ago, low importance
    memory3 = await memory_service.create_memory_entry(
        content="Daily standup notes",
        memory_type="meeting",
        metadata={
            "project": "AI Assistant",
            "category": "standup",
            "priority": "low",
            "details": {
                "component": "general",
                "version": "1.0"
            }
        },
        importance_score=0.3,
        tags=["meeting", "standup", "daily"]
    )
    memory3.created_at = base_date - timedelta(days=2)
    test_data.append(memory3)
    
    # Memory 4: Created today, high importance
    memory4 = await memory_service.create_memory_entry(
        content="Critical bug found in memory system",
        memory_type="technical",
        metadata={
            "project": "AI Assistant",
            "category": "bug",
            "priority": "high",
            "details": {
                "component": "memory",
                "version": "1.1"
            }
        },
        importance_score=0.95,
        tags=["bug", "critical", "technical"]
    )
    test_data.append(memory4)
    
    # Memory 5: Created today, medium importance, different project
    memory5 = await memory_service.create_memory_entry(
        content="Feature request for CLI interface",
        memory_type="feature",
        metadata={
            "project": "CLI Tool",
            "category": "enhancement",
            "priority": "medium",
            "details": {
                "component": "interface",
                "version": "0.5"
            }
        },
        importance_score=0.7,
        tags=["feature", "cli", "enhancement"]
    )
    test_data.append(memory5)
    
    return test_data


@pytest.mark.asyncio
async def test_basic_search(client, setup_test_data):
    """Test basic search functionality."""
    response = client.post(
        "/api/v1/memory/search",
        json={"query": "memory"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    print(f"Basic search found {len(data['results'])} results")


@pytest.mark.asyncio
async def test_metadata_filtering(client, setup_test_data):
    """Test filtering by metadata."""
    response = client.post(
        "/api/v1/memory/search",
        json={
            "metadata_filters": {
                "project": "AI Assistant",
                "details.component": "memory"
            }
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    print(f"Metadata filtering found {len(data['results'])} results")
    
    # Verify all results have the correct metadata
    for result in data["results"]:
        assert result["metadata"]["project"] == "AI Assistant"
        assert result["metadata"]["details"]["component"] == "memory"


@pytest.mark.asyncio
async def test_date_range_filtering(client, setup_test_data):
    """Test filtering by date range."""
    base_date = datetime.utcnow()
    
    response = client.post(
        "/api/v1/memory/search",
        json={
            "created_after": (base_date - timedelta(days=7)).isoformat(),
            "created_before": (base_date - timedelta(days=1)).isoformat()
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    print(f"Date range filtering found {len(data['results'])} results")


@pytest.mark.asyncio
async def test_tag_filtering(client, setup_test_data):
    """Test filtering by tags."""
    response = client.post(
        "/api/v1/memory/search",
        json={
            "tags": ["technical"]
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    print(f"Tag filtering found {len(data['results'])} results")
    
    # Verify all results have the correct tag
    for result in data["results"]:
        assert "technical" in result["tags"]


@pytest.mark.asyncio
async def test_importance_filtering(client, setup_test_data):
    """Test filtering by importance score."""
    response = client.post(
        "/api/v1/memory/search",
        json={
            "min_importance": 0.8
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    print(f"Importance filtering found {len(data['results'])} results")
    
    # Verify all results have high importance
    for result in data["results"]:
        assert result["importance_score"] >= 0.8


@pytest.mark.asyncio
async def test_sorting(client, setup_test_data):
    """Test sorting options."""
    # Test sorting by importance score ascending
    response = client.post(
        "/api/v1/memory/search",
        json={
            "sort_by": "importance_score",
            "sort_order": "asc"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    
    # Verify sorting is correct
    importance_scores = [result["importance_score"] for result in data["results"]]
    assert importance_scores == sorted(importance_scores)
    
    # Test sorting by created_at descending
    response = client.post(
        "/api/v1/memory/search",
        json={
            "sort_by": "created_at",
            "sort_order": "desc"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) > 0
    
    # Verify sorting is correct (newest first)
    created_dates = [datetime.fromisoformat(result["created_at"]) for result in data["results"]]
    assert created_dates == sorted(created_dates, reverse=True)


@pytest.mark.asyncio
async def test_pagination(client, setup_test_data):
    """Test pagination functionality."""
    # Get first page
    response = client.post(
        "/api/v1/memory/search",
        json={
            "limit": 2,
            "offset": 0,
            "include_total": True
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data["results"]) == 2
    total_count = data["total"]
    
    # Get second page
    response = client.post(
        "/api/v1/memory/search",
        json={
            "limit": 2,
            "offset": 2,
            "include_total": True
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == total_count
    
    # Verify we got different results
    assert len(data["results"]) > 0
    if len(data["results"]) == 2:  # If we have enough data for a full second page
        assert data["results"][0]["id"] != response.json()["results"][0]["id"]


@pytest.mark.asyncio
async def test_combined_search(client, setup_test_data):
    """Test combining multiple search criteria."""
    response = client.post(
        "/api/v1/memory/search",
        json={
            "query": "memory",
            "memory_type": "technical",
            "tags": ["technical"],
            "min_importance": 0.8,
            "metadata_filters": {
                "project": "AI Assistant",
                "priority": "high"
            },
            "sort_by": "importance_score",
            "sort_order": "desc",
            "include_total": True
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    print(f"Combined search found {len(data['results'])} results out of {data['total']} total")
    
    # Verify results meet all criteria
    for result in data["results"]:
        assert "memory" in result["content"].lower()
        assert result["memory_type"] == "technical"
        assert "technical" in result["tags"]
        assert result["importance_score"] >= 0.8
        assert result["metadata"]["project"] == "AI Assistant"
        assert result["metadata"]["priority"] == "high"


if __name__ == "__main__":
    pytest.main(["-xvs", __file__])