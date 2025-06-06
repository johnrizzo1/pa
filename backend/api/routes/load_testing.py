"""
Load Testing API Routes

FastAPI routes for managing load tests, viewing results, and generating reports.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from uuid import uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from backend.core.database import get_db
from backend.load_testing.models import (
    LoadTestRunCreate, LoadTestRunResponse, ServiceMetricsResponse,
    LoadTestSummary, LoadTestComparison, LoadTestTemplateCreate, LoadTestTemplateResponse
)
from backend.load_testing.service import LoadTestService, LoadTestAnalytics

logger = structlog.get_logger(__name__)

router = APIRouter()


# Load Test Run Management
@router.post("/runs", response_model=LoadTestRunResponse)
async def create_load_test_run(
    test_data: LoadTestRunCreate,
    db: Session = Depends(get_db)
):
    """Create a new load test run."""
    try:
        service = LoadTestService(db)
        test_run = await service.create_test_run(test_data)
        return LoadTestRunResponse.from_orm(test_run)
    except Exception as e:
        logger.error("Failed to create load test run", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to create load test run: {str(e)}")


@router.get("/runs", response_model=List[LoadTestRunResponse])
async def list_load_test_runs(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """List load test runs with optional filtering."""
    try:
        service = LoadTestService(db)
        test_runs = await service.list_test_runs(limit=limit, offset=offset, status=status)
        return [LoadTestRunResponse.from_orm(run) for run in test_runs]
    except Exception as e:
        logger.error("Failed to list load test runs", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to list load test runs: {str(e)}")


@router.get("/runs/{test_id}", response_model=LoadTestRunResponse)
async def get_load_test_run(
    test_id: str,
    db: Session = Depends(get_db)
):
    """Get a specific load test run by ID."""
    try:
        service = LoadTestService(db)
        test_run = await service.get_test_run(test_id)
        if not test_run:
            raise HTTPException(status_code=404, detail="Load test run not found")
        return LoadTestRunResponse.from_orm(test_run)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get load test run", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get load test run: {str(e)}")


@router.put("/runs/{test_id}/complete")
async def complete_load_test_run(
    test_id: str,
    results_data: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """Mark a load test run as completed and store final results."""
    try:
        service = LoadTestService(db)
        test_run = await service.complete_test_run(test_id, results_data)
        if not test_run:
            raise HTTPException(status_code=404, detail="Load test run not found")
        return LoadTestRunResponse.from_orm(test_run)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to complete load test run", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to complete load test run: {str(e)}")


@router.delete("/runs/{test_id}")
async def delete_load_test_run(
    test_id: str,
    db: Session = Depends(get_db)
):
    """Delete a load test run and all associated data."""
    try:
        service = LoadTestService(db)
        success = await service.delete_test_run(test_id)
        if not success:
            raise HTTPException(status_code=404, detail="Load test run not found")
        return {"message": "Load test run deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete load test run", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to delete load test run: {str(e)}")


# Metrics and Analytics
@router.get("/runs/{test_id}/metrics", response_model=List[ServiceMetricsResponse])
async def get_test_run_metrics(
    test_id: str,
    db: Session = Depends(get_db)
):
    """Get service metrics for a specific test run."""
    try:
        service = LoadTestService(db)
        metrics = await service.get_service_metrics(test_id)
        return [ServiceMetricsResponse.from_orm(metric) for metric in metrics]
    except Exception as e:
        logger.error("Failed to get test run metrics", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get test run metrics: {str(e)}")


@router.get("/runs/{test_id}/request-metrics")
async def get_test_run_request_metrics(
    test_id: str,
    limit: int = Query(1000, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """Get detailed request metrics for a specific test run."""
    try:
        service = LoadTestService(db)
        metrics = await service.get_request_metrics(test_id, limit=limit, offset=offset)
        return [
            {
                "id": metric.id,
                "service": metric.service,
                "endpoint": metric.endpoint,
                "method": metric.method,
                "status_code": metric.status_code,
                "response_time_ms": metric.response_time_ms,
                "timestamp": metric.timestamp.isoformat(),
                "error": metric.error,
                "payload_size": metric.payload_size,
                "response_size": metric.response_size,
                "user_id": metric.user_id,
                "request_metadata": metric.request_metadata
            }
            for metric in metrics
        ]
    except Exception as e:
        logger.error("Failed to get request metrics", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get request metrics: {str(e)}")


@router.post("/runs/{test_id}/service-metrics")
async def store_service_metrics(
    test_id: str,
    service_data: Dict[str, Any],
    db: Session = Depends(get_db)
):
    """Store service-specific metrics for a test run."""
    try:
        service = LoadTestService(db)
        metrics = await service.store_service_metrics(test_id, service_data)
        return ServiceMetricsResponse.from_orm(metrics)
    except Exception as e:
        logger.error("Failed to store service metrics", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to store service metrics: {str(e)}")


@router.post("/runs/{test_id}/request-metrics")
async def store_request_metrics(
    test_id: str,
    request_data: List[Dict[str, Any]],
    db: Session = Depends(get_db)
):
    """Store individual request metrics for detailed analysis."""
    try:
        service = LoadTestService(db)
        metrics = await service.store_request_metrics(test_id, request_data)
        return {"message": f"Stored {len(metrics)} request metrics successfully"}
    except Exception as e:
        logger.error("Failed to store request metrics", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to store request metrics: {str(e)}")


# Analytics and Reports
@router.get("/runs/{test_id}/analysis")
async def get_bottleneck_analysis(
    test_id: str,
    db: Session = Depends(get_db)
):
    """Get bottleneck analysis for a specific test run."""
    try:
        analytics = LoadTestAnalytics(db)
        analysis = await analytics.generate_bottleneck_analysis(test_id)
        return analysis
    except Exception as e:
        logger.error("Failed to generate bottleneck analysis", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to generate analysis: {str(e)}")


@router.post("/runs/compare", response_model=LoadTestComparison)
async def compare_test_runs(
    test_ids: List[str],
    db: Session = Depends(get_db)
):
    """Compare multiple test runs and provide analysis."""
    try:
        if len(test_ids) < 2:
            raise HTTPException(status_code=400, detail="At least 2 test runs required for comparison")
        
        service = LoadTestService(db)
        comparison = await service.compare_test_runs(test_ids)
        return comparison
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to compare test runs", test_ids=test_ids, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to compare test runs: {str(e)}")


@router.get("/stats/summary", response_model=LoadTestSummary)
async def get_summary_stats(
    db: Session = Depends(get_db)
):
    """Get summary statistics for all load tests."""
    try:
        service = LoadTestService(db)
        summary = await service.get_summary_stats()
        return summary
    except Exception as e:
        logger.error("Failed to get summary stats", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get summary stats: {str(e)}")


@router.get("/stats/trends")
async def get_performance_trends(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """Get performance trends over time."""
    try:
        analytics = LoadTestAnalytics(db)
        trends = await analytics.get_performance_trends(days=days)
        return trends
    except Exception as e:
        logger.error("Failed to get performance trends", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get performance trends: {str(e)}")


# Template Management
@router.post("/templates", response_model=LoadTestTemplateResponse)
async def create_load_test_template(
    template_data: LoadTestTemplateCreate,
    db: Session = Depends(get_db)
):
    """Create a new load test template."""
    try:
        service = LoadTestService(db)
        template = await service.create_template(template_data.dict())
        return LoadTestTemplateResponse.from_orm(template)
    except Exception as e:
        logger.error("Failed to create load test template", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to create template: {str(e)}")


@router.get("/templates", response_model=List[LoadTestTemplateResponse])
async def list_load_test_templates(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db)
):
    """List load test templates."""
    try:
        service = LoadTestService(db)
        templates = await service.get_templates(limit=limit, offset=offset)
        return [LoadTestTemplateResponse.from_orm(template) for template in templates]
    except Exception as e:
        logger.error("Failed to list load test templates", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to list templates: {str(e)}")


@router.get("/templates/{template_id}", response_model=LoadTestTemplateResponse)
async def get_load_test_template(
    template_id: str,
    db: Session = Depends(get_db)
):
    """Get a specific load test template by ID."""
    try:
        service = LoadTestService(db)
        template = await service.get_template(template_id)
        if not template:
            raise HTTPException(status_code=404, detail="Load test template not found")
        return LoadTestTemplateResponse.from_orm(template)
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get load test template", template_id=template_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to get template: {str(e)}")


@router.delete("/templates/{template_id}")
async def delete_load_test_template(
    template_id: str,
    db: Session = Depends(get_db)
):
    """Delete a load test template."""
    try:
        service = LoadTestService(db)
        success = await service.delete_template(template_id)
        if not success:
            raise HTTPException(status_code=404, detail="Load test template not found")
        return {"message": "Load test template deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to delete load test template", template_id=template_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to delete template: {str(e)}")


# Real-time WebSocket endpoint for live metrics
@router.websocket("/ws/runs/{test_id}")
async def websocket_live_metrics(websocket: WebSocket, test_id: str):
    """WebSocket endpoint for streaming live metrics during test execution."""
    await websocket.accept()
    logger.info("WebSocket connection established", test_id=test_id)
    
    try:
        while True:
            # In a real implementation, this would stream live metrics
            # For now, we'll send periodic updates
            await websocket.receive_text()  # Wait for client ping
            
            # Send current test status (placeholder)
            await websocket.send_json({
                "test_id": test_id,
                "timestamp": datetime.utcnow().isoformat(),
                "status": "running",
                "current_metrics": {
                    "active_users": 50,
                    "requests_completed": 1000,
                    "current_rps": 25.5,
                    "avg_response_time": 150.2,
                    "error_rate": 0.02
                }
            })
            
    except WebSocketDisconnect:
        logger.info("WebSocket connection closed", test_id=test_id)
    except Exception as e:
        logger.error("WebSocket error", test_id=test_id, error=str(e))
        await websocket.close()


# Report Generation
@router.get("/runs/{test_id}/report")
async def generate_test_report(
    test_id: str,
    format: str = Query("json", regex="^(json|html|pdf)$"),
    db: Session = Depends(get_db)
):
    """Generate a comprehensive report for a test run."""
    try:
        service = LoadTestService(db)
        analytics = LoadTestAnalytics(db)
        
        # Get test run data
        test_run = await service.get_test_run(test_id)
        if not test_run:
            raise HTTPException(status_code=404, detail="Load test run not found")
        
        # Get metrics and analysis
        service_metrics = await service.get_service_metrics(test_id)
        bottleneck_analysis = await analytics.generate_bottleneck_analysis(test_id)
        
        # Generate report based on format
        if format == "json":
            return {
                "test_run": LoadTestRunResponse.from_orm(test_run).dict(),
                "service_metrics": [ServiceMetricsResponse.from_orm(m).dict() for m in service_metrics],
                "bottleneck_analysis": bottleneck_analysis,
                "generated_at": datetime.utcnow().isoformat()
            }
        elif format == "html":
            # In a real implementation, this would generate an HTML report
            return {"message": "HTML report generation not yet implemented"}
        elif format == "pdf":
            # In a real implementation, this would generate a PDF report
            return {"message": "PDF report generation not yet implemented"}
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to generate test report", test_id=test_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {str(e)}")