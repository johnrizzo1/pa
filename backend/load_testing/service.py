"""
Load Testing Service

Business logic for managing load tests, storing results, and generating analytics.
"""

import asyncio
import json
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from uuid import uuid4

import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import desc, and_, func, select

from backend.core.database import get_db
from backend.load_testing.models import (
    LoadTestRun, ServiceMetrics, RequestMetrics, LoadTestTemplate,
    LoadTestRunCreate, LoadTestRunResponse, ServiceMetricsResponse,
    LoadTestSummary, LoadTestComparison
)

logger = structlog.get_logger(__name__)


class LoadTestService:
    """Service for managing load testing operations."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def create_test_run(self, test_data: LoadTestRunCreate) -> LoadTestRun:
        """Create a new load test run."""
        test_run = LoadTestRun(
            name=test_data.name,
            description=test_data.description,
            concurrent_users=test_data.concurrent_users,
            duration_seconds=test_data.duration_seconds,
            ramp_up_seconds=test_data.ramp_up_seconds,
            start_time=datetime.utcnow(),
            config=test_data.config,
            status="running"
        )
        
        self.db.add(test_run)
        await self.db.commit()
        await self.db.refresh(test_run)
        
        logger.info("Load test run created", test_id=test_run.id, name=test_run.name)
        return test_run
    
    async def update_test_run(self, test_id: str, **updates) -> Optional[LoadTestRun]:
        """Update a load test run with new data."""
        result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.id == test_id))
        test_run = result.scalar_one_or_none()
        if not test_run:
            return None
        
        for key, value in updates.items():
            if hasattr(test_run, key):
                setattr(test_run, key, value)
        
        test_run.updated_at = datetime.utcnow()
        await self.db.commit()
        await self.db.refresh(test_run)
        
        return test_run
    
    async def complete_test_run(self, test_id: str, results_data: Dict[str, Any]) -> Optional[LoadTestRun]:
        """Mark a test run as completed and store final results."""
        result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.id == test_id))
        test_run = result.scalar_one_or_none()
        if not test_run:
            return None
        
        # Update with final results
        test_run.end_time = datetime.utcnow()
        test_run.status = "completed"
        test_run.total_requests = results_data.get("total_requests", 0)
        test_run.successful_requests = results_data.get("successful_requests", 0)
        test_run.failed_requests = results_data.get("failed_requests", 0)
        test_run.error_rate = results_data.get("error_rate", 0)
        test_run.avg_response_time = results_data.get("avg_response_time", 0)
        test_run.min_response_time = results_data.get("min_response_time", 0)
        test_run.max_response_time = results_data.get("max_response_time", 0)
        test_run.p50_response_time = results_data.get("p50_response_time", 0)
        test_run.p95_response_time = results_data.get("p95_response_time", 0)
        test_run.p99_response_time = results_data.get("p99_response_time", 0)
        test_run.requests_per_second = results_data.get("requests_per_second", 0)
        test_run.bottleneck_analysis = results_data.get("bottleneck_analysis", {})
        test_run.optimization_suggestions = results_data.get("optimization_suggestions", [])
        
        await self.db.commit()
        await self.db.refresh(test_run)
        
        logger.info("Load test run completed", test_id=test_id, 
                   total_requests=test_run.total_requests,
                   success_rate=f"{(1-test_run.error_rate)*100:.1f}%")
        
        return test_run
    
    async def store_service_metrics(self, test_id: str, service_data: Dict[str, Any]) -> ServiceMetrics:
        """Store service-specific metrics for a test run."""
        service_metrics = ServiceMetrics(
            test_run_id=test_id,
            service_name=service_data["service_name"],
            service_url=service_data.get("service_url"),
            total_requests=service_data.get("total_requests", 0),
            successful_requests=service_data.get("successful_requests", 0),
            failed_requests=service_data.get("failed_requests", 0),
            error_rate=service_data.get("error_rate", 0),
            success_rate=service_data.get("success_rate", 0),
            avg_response_time=service_data.get("avg_response_time", 0),
            min_response_time=service_data.get("min_response_time", 0),
            max_response_time=service_data.get("max_response_time", 0),
            p50_response_time=service_data.get("p50_response_time", 0),
            p95_response_time=service_data.get("p95_response_time", 0),
            p99_response_time=service_data.get("p99_response_time", 0),
            requests_per_second=service_data.get("requests_per_second", 0),
            endpoint_breakdown=service_data.get("endpoint_breakdown", {}),
            errors_by_status_code=service_data.get("errors_by_status_code", {}),
            error_details=service_data.get("error_details", {})
        )
        
        self.db.add(service_metrics)
        await self.db.commit()
        await self.db.refresh(service_metrics)
        
        return service_metrics
    
    async def store_request_metrics(self, test_id: str, request_data: List[Dict[str, Any]]) -> List[RequestMetrics]:
        """Store individual request metrics for detailed analysis."""
        request_metrics = []
        
        for req_data in request_data:
            request_metric = RequestMetrics(
                test_run_id=test_id,
                service=req_data["service"],
                endpoint=req_data["endpoint"],
                method=req_data["method"],
                status_code=req_data["status_code"],
                response_time_ms=req_data["response_time_ms"],
                payload_size=req_data.get("payload_size", 0),
                response_size=req_data.get("response_size", 0),
                error=req_data.get("error"),
                timestamp=req_data["timestamp"],
                user_id=req_data.get("user_id"),
                metadata=req_data.get("metadata", {})
            )
            request_metrics.append(request_metric)
        
        self.db.add_all(request_metrics)
        await self.db.commit()
        
        logger.info("Request metrics stored", test_id=test_id, count=len(request_metrics))
        return request_metrics
    
    async def get_test_run(self, test_id: str) -> Optional[LoadTestRun]:
        """Get a specific test run by ID."""
        result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.id == test_id))
        return result.scalar_one_or_none()
    
    async def list_test_runs(self, limit: int = 50, offset: int = 0, 
                           status: Optional[str] = None) -> List[LoadTestRun]:
        """List test runs with optional filtering."""
        query = select(LoadTestRun)
        
        if status:
            query = query.filter(LoadTestRun.status == status)
        
        query = query.order_by(desc(LoadTestRun.created_at)).offset(offset).limit(limit)
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_service_metrics(self, test_id: str) -> List[ServiceMetrics]:
        """Get service metrics for a specific test run."""
        result = await self.db.execute(select(ServiceMetrics).filter(ServiceMetrics.test_run_id == test_id))
        return result.scalars().all()
    
    async def get_request_metrics(self, test_id: str, limit: int = 1000, 
                                offset: int = 0) -> List[RequestMetrics]:
        """Get request metrics for a specific test run."""
        query = (select(RequestMetrics)
                .filter(RequestMetrics.test_run_id == test_id)
                .order_by(RequestMetrics.timestamp)
                .offset(offset)
                .limit(limit))
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def delete_test_run(self, test_id: str) -> bool:
        """Delete a test run and all associated data."""
        result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.id == test_id))
        test_run = result.scalar_one_or_none()
        if not test_run:
            return False
        
        self.db.delete(test_run)
        await self.db.commit()
        
        logger.info("Load test run deleted", test_id=test_id)
        return True
    
    async def get_summary_stats(self) -> LoadTestSummary:
        """Get summary statistics for all load tests."""
        total_tests_result = await self.db.execute(select(func.count(LoadTestRun.id)))
        total_tests = total_tests_result.scalar()
        
        successful_tests_result = await self.db.execute(select(func.count(LoadTestRun.id)).filter(LoadTestRun.status == "completed"))
        successful_tests = successful_tests_result.scalar()
        
        failed_tests_result = await self.db.execute(select(func.count(LoadTestRun.id)).filter(LoadTestRun.status == "failed"))
        failed_tests = failed_tests_result.scalar()
        
        # Calculate averages for completed tests
        completed_tests_result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.status == "completed"))
        completed_tests = completed_tests_result.scalars().all()
        
        if completed_tests:
            avg_success_rate = statistics.mean([1 - test.error_rate for test in completed_tests])
            avg_response_time = statistics.mean([test.avg_response_time for test in completed_tests])
            avg_throughput = statistics.mean([test.requests_per_second for test in completed_tests])
        else:
            avg_success_rate = avg_response_time = avg_throughput = 0
        
        # Get recent tests
        recent_tests_result = await self.db.execute(
            select(LoadTestRun)
            .order_by(desc(LoadTestRun.created_at))
            .limit(10)
        )
        recent_tests = recent_tests_result.scalars().all()
        
        return LoadTestSummary(
            total_tests=total_tests,
            successful_tests=successful_tests,
            failed_tests=failed_tests,
            avg_success_rate=avg_success_rate,
            avg_response_time=avg_response_time,
            avg_throughput=avg_throughput,
            recent_tests=[LoadTestRunResponse.from_orm(test) for test in recent_tests]
        )
    
    async def compare_test_runs(self, test_ids: List[str]) -> LoadTestComparison:
        """Compare multiple test runs and provide analysis."""
        result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.id.in_(test_ids)))
        test_runs = result.scalars().all()
        
        if len(test_runs) < 2:
            raise ValueError("At least 2 test runs required for comparison")
        
        # Calculate comparison metrics
        comparison_metrics = {
            "response_time_comparison": {
                test.id: {
                    "avg": test.avg_response_time,
                    "p95": test.p95_response_time,
                    "p99": test.p99_response_time
                } for test in test_runs
            },
            "throughput_comparison": {
                test.id: test.requests_per_second for test in test_runs
            },
            "error_rate_comparison": {
                test.id: test.error_rate for test in test_runs
            },
            "load_comparison": {
                test.id: test.concurrent_users for test in test_runs
            }
        }
        
        # Generate performance trends
        sorted_tests = sorted(test_runs, key=lambda x: x.start_time)
        performance_trends = {
            "response_time_trend": [test.avg_response_time for test in sorted_tests],
            "throughput_trend": [test.requests_per_second for test in sorted_tests],
            "error_rate_trend": [test.error_rate for test in sorted_tests],
            "timestamps": [test.start_time.isoformat() for test in sorted_tests]
        }
        
        # Generate recommendations
        recommendations = self._generate_comparison_recommendations(test_runs)
        
        return LoadTestComparison(
            test_runs=[LoadTestRunResponse.from_orm(test) for test in test_runs],
            comparison_metrics=comparison_metrics,
            performance_trends=performance_trends,
            recommendations=recommendations
        )
    
    def _generate_comparison_recommendations(self, test_runs: List[LoadTestRun]) -> List[str]:
        """Generate recommendations based on test run comparison."""
        recommendations = []
        
        # Sort by performance metrics
        best_response_time = min(test_runs, key=lambda x: x.avg_response_time)
        best_throughput = max(test_runs, key=lambda x: x.requests_per_second)
        lowest_error_rate = min(test_runs, key=lambda x: x.error_rate)
        
        if best_response_time.avg_response_time < 500:
            recommendations.append(f"Test '{best_response_time.name}' achieved excellent response times ({best_response_time.avg_response_time:.1f}ms)")
        
        if best_throughput.requests_per_second > 100:
            recommendations.append(f"Test '{best_throughput.name}' achieved high throughput ({best_throughput.requests_per_second:.1f} req/sec)")
        
        if lowest_error_rate.error_rate < 0.01:
            recommendations.append(f"Test '{lowest_error_rate.name}' maintained excellent reliability ({(1-lowest_error_rate.error_rate)*100:.1f}% success rate)")
        
        # Performance degradation warnings
        worst_response_time = max(test_runs, key=lambda x: x.avg_response_time)
        if worst_response_time.avg_response_time > 2000:
            recommendations.append(f"Test '{worst_response_time.name}' shows performance degradation - investigate bottlenecks")
        
        highest_error_rate = max(test_runs, key=lambda x: x.error_rate)
        if highest_error_rate.error_rate > 0.05:
            recommendations.append(f"Test '{highest_error_rate.name}' has high error rate ({highest_error_rate.error_rate*100:.1f}%) - review error logs")
        
        return recommendations
    
    # Template management methods
    async def create_template(self, template_data: Dict[str, Any]) -> LoadTestTemplate:
        """Create a new load test template."""
        template = LoadTestTemplate(
            name=template_data["name"],
            description=template_data.get("description"),
            config=template_data["config"],
            tags=template_data.get("tags", []),
            created_by=template_data.get("created_by")
        )
        
        self.db.add(template)
        await self.db.commit()
        await self.db.refresh(template)
        
        logger.info("Load test template created", template_id=template.id, name=template.name)
        return template
    
    async def get_templates(self, limit: int = 50, offset: int = 0) -> List[LoadTestTemplate]:
        """Get load test templates."""
        query = (select(LoadTestTemplate)
                .order_by(desc(LoadTestTemplate.created_at))
                .offset(offset)
                .limit(limit))
        result = await self.db.execute(query)
        return result.scalars().all()
    
    async def get_template(self, template_id: str) -> Optional[LoadTestTemplate]:
        """Get a specific template by ID."""
        result = await self.db.execute(select(LoadTestTemplate).filter(LoadTestTemplate.id == template_id))
        return result.scalar_one_or_none()
    
    async def delete_template(self, template_id: str) -> bool:
        """Delete a load test template."""
        result = await self.db.execute(select(LoadTestTemplate).filter(LoadTestTemplate.id == template_id))
        template = result.scalar_one_or_none()
        if not template:
            return False
        
        self.db.delete(template)
        await self.db.commit()
        
        logger.info("Load test template deleted", template_id=template_id)
        return True


class LoadTestAnalytics:
    """Analytics service for load testing data."""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    async def generate_bottleneck_analysis(self, test_id: str) -> Dict[str, Any]:
        """Generate bottleneck analysis for a test run."""
        result = await self.db.execute(select(LoadTestRun).filter(LoadTestRun.id == test_id))
        test_run = result.scalar_one_or_none()
        if not test_run:
            return {}
        
        service_metrics_result = await self.db.execute(select(ServiceMetrics).filter(ServiceMetrics.test_run_id == test_id))
        service_metrics = service_metrics_result.scalars().all()
        
        analysis = {
            "bottlenecks": [],
            "optimization_suggestions": [],
            "performance_insights": {},
            "scalability_assessment": {}
        }
        
        # Analyze response times
        if test_run.p95_response_time > 2000:  # > 2 seconds
            analysis["bottlenecks"].append({
                "type": "high_response_time",
                "severity": "high",
                "description": f"95th percentile response time is {test_run.p95_response_time:.1f}ms",
                "threshold": 2000
            })
            analysis["optimization_suggestions"].append(
                "Consider implementing caching, database optimization, or horizontal scaling"
            )
        
        # Analyze error rates
        if test_run.error_rate > 0.05:  # > 5% error rate
            analysis["bottlenecks"].append({
                "type": "high_error_rate",
                "severity": "critical",
                "description": f"Error rate is {test_run.error_rate*100:.1f}%",
                "threshold": 5.0
            })
            analysis["optimization_suggestions"].append(
                "Investigate error causes, implement circuit breakers, and improve error handling"
            )
        
        # Analyze throughput
        expected_min_throughput = 50  # requests per second
        if test_run.requests_per_second < expected_min_throughput:
            analysis["bottlenecks"].append({
                "type": "low_throughput",
                "severity": "medium",
                "description": f"Throughput is {test_run.requests_per_second:.1f} req/sec",
                "threshold": expected_min_throughput
            })
            analysis["optimization_suggestions"].append(
                "Consider connection pooling, async processing, and load balancing"
            )
        
        # Service-specific analysis
        for service_metric in service_metrics:
            service_analysis = {
                "avg_response_time": service_metric.avg_response_time,
                "error_rate": service_metric.error_rate,
                "request_volume": service_metric.total_requests
            }
            
            # Identify slowest service
            if service_metric.avg_response_time > 1000:  # > 1 second
                analysis["bottlenecks"].append({
                    "type": "slow_service",
                    "service": service_metric.service_name,
                    "severity": "medium",
                    "description": f"{service_metric.service_name} service avg response time: {service_metric.avg_response_time:.1f}ms"
                })
            
            analysis["performance_insights"][service_metric.service_name] = service_analysis
        
        # Scalability assessment
        analysis["scalability_assessment"] = {
            "current_load_handling": "good" if test_run.error_rate < 0.01 else "poor",
            "recommended_max_concurrent_users": int(test_run.requests_per_second * 2),
            "bottleneck_services": [
                sm.service_name for sm in service_metrics
                if sm.error_rate > 0.02
            ]
        }
        
        return analysis
    
    async def get_performance_trends(self, days: int = 30) -> Dict[str, Any]:
        """Get performance trends over time."""
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        query = (select(LoadTestRun)
                .filter(LoadTestRun.start_time >= cutoff_date)
                .filter(LoadTestRun.status == "completed")
                .order_by(LoadTestRun.start_time))
        result = await self.db.execute(query)
        test_runs = result.scalars().all()
        
        if not test_runs:
            return {"message": "No completed test runs found in the specified period"}
        
        trends = {
            "timestamps": [test.start_time.isoformat() for test in test_runs],
            "response_times": [test.avg_response_time for test in test_runs],
            "throughput": [test.requests_per_second for test in test_runs],
            "error_rates": [test.error_rate * 100 for test in test_runs],
            "concurrent_users": [test.concurrent_users for test in test_runs],
            "success_rates": [(1 - test.error_rate) * 100 for test in test_runs]
        }
        
        # Calculate trend indicators
        if len(test_runs) >= 2:
            latest_response_time = test_runs[-1].avg_response_time
            previous_response_time = test_runs[-2].avg_response_time
            response_time_trend = "improving" if latest_response_time < previous_response_time else "degrading"
            
            latest_throughput = test_runs[-1].requests_per_second
            previous_throughput = test_runs[-2].requests_per_second
            throughput_trend = "improving" if latest_throughput > previous_throughput else "degrading"
            
            trends["trend_indicators"] = {
                "response_time_trend": response_time_trend,
                "throughput_trend": throughput_trend,
                "response_time_change_pct": ((latest_response_time - previous_response_time) / previous_response_time) * 100,
                "throughput_change_pct": ((latest_throughput - previous_throughput) / previous_throughput) * 100
            }
        
        return trends


# Dependency injection helper
async def get_load_test_service(db: AsyncSession = None) -> LoadTestService:
    """Get LoadTestService instance with database dependency."""
    if db is None:
        async for session in get_db():
            db = session
            break
    return LoadTestService(db)


async def get_load_test_analytics(db: AsyncSession = None) -> LoadTestAnalytics:
    """Get LoadTestAnalytics instance with database dependency."""
    if db is None:
        async for session in get_db():
            db = session
            break
    return LoadTestAnalytics(db)