"""
Load Testing API Routes

FastAPI routes for load testing functionality including test runs, metrics, and analytics.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db
from backend.load_testing.service import LoadTestService, LoadTestAnalytics
from backend.load_testing.models import (
    LoadTestRunCreate, LoadTestRunResponse, LoadTestSummary,
    LoadTestComparison, ServiceMetricsResponse
)

router = APIRouter(prefix="/api/v1/load-testing", tags=["load-testing"])


@router.post("/runs", response_model=LoadTestRunResponse)
async def create_test_run(
    test_data: LoadTestRunCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new load test run."""
    service = LoadTestService(db)
    test_run = await service.create_test_run(test_data)
    return LoadTestRunResponse.from_orm(test_run)


@router.get("/runs", response_model=List[LoadTestRunResponse])
async def list_test_runs(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    """List load test runs with optional filtering."""
    service = LoadTestService(db)
    test_runs = await service.list_test_runs(limit=limit, offset=offset, status=status)
    return [LoadTestRunResponse.from_orm(run) for run in test_runs]


@router.get("/runs/{test_id}", response_model=LoadTestRunResponse)
async def get_test_run(
    test_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific test run by ID."""
    service = LoadTestService(db)
    test_run = await service.get_test_run(test_id)
    if not test_run:
        raise HTTPException(status_code=404, detail="Test run not found")
    return LoadTestRunResponse.from_orm(test_run)


@router.put("/runs/{test_id}", response_model=LoadTestRunResponse)
async def update_test_run(
    test_id: str,
    updates: dict,
    db: AsyncSession = Depends(get_db)
):
    """Update a test run with new data."""
    service = LoadTestService(db)
    test_run = await service.update_test_run(test_id, **updates)
    if not test_run:
        raise HTTPException(status_code=404, detail="Test run not found")
    return LoadTestRunResponse.from_orm(test_run)


@router.post("/runs/{test_id}/complete", response_model=LoadTestRunResponse)
async def complete_test_run(
    test_id: str,
    results_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """Mark a test run as completed and store final results."""
    service = LoadTestService(db)
    test_run = await service.complete_test_run(test_id, results_data)
    if not test_run:
        raise HTTPException(status_code=404, detail="Test run not found")
    return LoadTestRunResponse.from_orm(test_run)


@router.delete("/runs/{test_id}")
async def delete_test_run(
    test_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a test run and all associated data."""
    service = LoadTestService(db)
    success = await service.delete_test_run(test_id)
    if not success:
        raise HTTPException(status_code=404, detail="Test run not found")
    return {"message": "Test run deleted successfully"}


@router.get("/runs/{test_id}/service-metrics", response_model=List[ServiceMetricsResponse])
async def get_service_metrics(
    test_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get service metrics for a specific test run."""
    service = LoadTestService(db)
    metrics = await service.get_service_metrics(test_id)
    return [ServiceMetricsResponse.from_orm(metric) for metric in metrics]


@router.post("/runs/{test_id}/service-metrics")
async def store_service_metrics(
    test_id: str,
    service_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """Store service-specific metrics for a test run."""
    service = LoadTestService(db)
    metrics = await service.store_service_metrics(test_id, service_data)
    return ServiceMetricsResponse.from_orm(metrics)


@router.get("/summary", response_model=LoadTestSummary)
async def get_summary_stats(
    db: AsyncSession = Depends(get_db)
):
    """Get summary statistics for all load tests."""
    service = LoadTestService(db)
    return await service.get_summary_stats()


@router.post("/compare", response_model=LoadTestComparison)
async def compare_test_runs(
    test_ids: List[str],
    db: AsyncSession = Depends(get_db)
):
    """Compare multiple test runs and provide analysis."""
    if len(test_ids) < 2:
        raise HTTPException(status_code=400, detail="At least 2 test IDs required for comparison")
    
    service = LoadTestService(db)
    try:
        return await service.compare_test_runs(test_ids)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/analytics/bottlenecks/{test_id}")
async def get_bottleneck_analysis(
    test_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Generate bottleneck analysis for a test run."""
    analytics = LoadTestAnalytics(db)
    analysis = await analytics.generate_bottleneck_analysis(test_id)
    if not analysis:
        raise HTTPException(status_code=404, detail="Test run not found")
    return analysis


@router.get("/analytics/trends")
async def get_performance_trends(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db)
):
    """Get performance trends over time."""
    analytics = LoadTestAnalytics(db)
    return await analytics.get_performance_trends(days)


# Template management routes
@router.post("/templates")
async def create_template(
    template_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """Create a new load test template."""
    service = LoadTestService(db)
    template = await service.create_template(template_data)
    return template


@router.get("/templates")
async def get_templates(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db)
):
    """Get load test templates."""
    service = LoadTestService(db)
    return await service.get_templates(limit=limit, offset=offset)


@router.get("/templates/{template_id}")
async def get_template(
    template_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific template by ID."""
    service = LoadTestService(db)
    template = await service.get_template(template_id)
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template


@router.delete("/templates/{template_id}")
async def delete_template(
    template_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Delete a load test template."""
    service = LoadTestService(db)
    success = await service.delete_template(template_id)
    if not success:
        raise HTTPException(status_code=404, detail="Template not found")
    return {"message": "Template deleted successfully"}