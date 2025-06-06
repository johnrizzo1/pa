"""
Integrated Load Testing Framework with Backend Database Integration

This framework extends the existing load testing capabilities by:
1. Storing test results in the backend database via API endpoints
2. Supporting real-time metrics updates during test execution
3. Integrating WebSocket support for live metrics streaming
4. Providing comprehensive error handling for backend API failures
"""

import asyncio
import time
import json
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from uuid import uuid4
import random

import httpx
import structlog

# Optional websockets import
try:
    import websockets
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False
    websockets = None

# Import the base framework
from load_test_framework import (
    LoadTestFramework, LoadTestConfig, LoadTestResults, RequestMetrics
)

logger = structlog.get_logger(__name__)


@dataclass
class IntegratedLoadTestConfig(LoadTestConfig):
    """Extended configuration for integrated load testing."""
    backend_api_url: str = "http://localhost:8080"
    store_results_in_db: bool = True
    enable_live_metrics: bool = True
    websocket_url: Optional[str] = None
    batch_metrics_size: int = 100  # Number of metrics to batch before sending
    metrics_update_interval: float = 5.0  # Seconds between metrics updates


class IntegratedLoadTestFramework(LoadTestFramework):
    """Enhanced load testing framework with backend database integration."""
    
    def __init__(self, config: IntegratedLoadTestConfig):
        super().__init__(config)
        self.config: IntegratedLoadTestConfig = config
        self.test_run_id: Optional[str] = None
        self.backend_client: Optional[httpx.AsyncClient] = None
        self.websocket_connection: Optional[websockets.WebSocketServerProtocol] = None
        self.metrics_batch: List[Dict[str, Any]] = []
        self.last_metrics_update = time.time()
        
    async def run_load_test(self) -> LoadTestResults:
        """Execute the complete load test with backend integration."""
        logger.info("Starting integrated load test", config=self.config.__dict__)
        
        # Initialize backend client
        if self.config.store_results_in_db:
            await self._initialize_backend_client()
            
        # Create test run in database
        if self.config.store_results_in_db:
            await self._create_test_run()
            
        # Initialize WebSocket connection for live metrics
        if self.config.enable_live_metrics and self.config.websocket_url:
            await self._initialize_websocket()
        
        try:
            # Run the base load test
            results = await super().run_load_test()
            
            # Store final results in database
            if self.config.store_results_in_db and self.test_run_id:
                await self._complete_test_run(results)
                
            return results
            
        except Exception as e:
            logger.error("Integrated load test execution failed", error=str(e))
            
            # Mark test as failed in database
            if self.config.store_results_in_db and self.test_run_id:
                await self._mark_test_failed(str(e))
                
            raise
        finally:
            # Cleanup connections
            await self._cleanup()
    
    async def _initialize_backend_client(self):
        """Initialize HTTP client for backend API communication."""
        timeout = httpx.Timeout(30.0, connect=10.0)
        self.backend_client = httpx.AsyncClient(
            base_url=self.config.backend_api_url,
            timeout=timeout
        )
        
        # Test backend connectivity
        try:
            response = await self.backend_client.get("/api/v1/health")
            if response.status_code != 200:
                logger.warning("Backend health check failed", status_code=response.status_code)
        except Exception as e:
            logger.error("Failed to connect to backend", error=str(e))
            raise
    
    async def _create_test_run(self):
        """Create a new test run in the backend database."""
        if not self.backend_client:
            return
            
        test_data = {
            "name": f"Load Test {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}",
            "description": f"Integrated load test with {self.config.concurrent_users} users for {self.config.test_duration_seconds}s",
            "concurrent_users": self.config.concurrent_users,
            "duration_seconds": self.config.test_duration_seconds,
            "ramp_up_seconds": self.config.ramp_up_seconds,
            "config": {
                "memory_service_url": self.config.memory_service_url,
                "agents_service_url": self.config.agents_service_url,
                "mcp_service_url": self.config.mcp_service_url,
                "request_timeout": self.config.request_timeout,
                "memory_operations_weight": self.config.memory_operations_weight,
                "agent_operations_weight": self.config.agent_operations_weight,
                "mcp_operations_weight": self.config.mcp_operations_weight,
                "read_write_ratio": self.config.read_write_ratio
            }
        }
        
        try:
            response = await self.backend_client.post("/api/v1/load-testing/runs", json=test_data)
            if response.status_code in [200, 201]:
                result = response.json()
                self.test_run_id = result["id"]
                logger.info("Test run created in database", test_id=self.test_run_id)
            else:
                logger.error("Failed to create test run", status_code=response.status_code, response=response.text)
        except Exception as e:
            logger.error("Error creating test run", error=str(e))
    
    async def _initialize_websocket(self):
        """Initialize WebSocket connection for live metrics."""
        if not self.config.websocket_url or not self.test_run_id:
            return
            
        try:
            ws_url = f"{self.config.websocket_url}/ws/runs/{self.test_run_id}"
            self.websocket_connection = await websockets.connect(ws_url)
            logger.info("WebSocket connection established", url=ws_url)
        except Exception as e:
            logger.warning("Failed to establish WebSocket connection", error=str(e))
    
    async def _record_metrics(self, metrics: RequestMetrics):
        """Enhanced metrics recording with backend integration."""
        # Call parent method for local storage
        await super()._record_metrics(metrics)
        
        # Add to batch for backend storage
        if self.config.store_results_in_db:
            metrics_dict = {
                "service": metrics.service,
                "endpoint": metrics.endpoint,
                "method": metrics.method,
                "status_code": metrics.status_code,
                "response_time_ms": metrics.response_time_ms,
                "timestamp": metrics.timestamp.isoformat(),
                "error": metrics.error,
                "payload_size": metrics.payload_size,
                "response_size": metrics.response_size,
                "user_id": f"user_{random.randint(1, self.config.concurrent_users)}"
            }
            
            self.metrics_batch.append(metrics_dict)
            
            # Send batch if it's full or enough time has passed
            current_time = time.time()
            if (len(self.metrics_batch) >= self.config.batch_metrics_size or 
                current_time - self.last_metrics_update >= self.config.metrics_update_interval):
                await self._send_metrics_batch()
        
        # Send live metrics via WebSocket
        if self.config.enable_live_metrics and self.websocket_connection:
            await self._send_live_metrics()
    
    async def _send_metrics_batch(self):
        """Send batched metrics to backend database."""
        if not self.backend_client or not self.test_run_id or not self.metrics_batch:
            return
            
        try:
            response = await self.backend_client.post(
                f"/api/v1/load-testing/runs/{self.test_run_id}/request-metrics",
                json=self.metrics_batch
            )
            
            if response.status_code in [200, 201]:
                logger.debug("Metrics batch sent successfully", count=len(self.metrics_batch))
                self.metrics_batch.clear()
                self.last_metrics_update = time.time()
            else:
                logger.warning("Failed to send metrics batch", 
                             status_code=response.status_code, 
                             response=response.text)
        except Exception as e:
            logger.error("Error sending metrics batch", error=str(e))
    
    async def _send_live_metrics(self):
        """Send live metrics via WebSocket."""
        if not self.websocket_connection:
            return
            
        try:
            # Calculate current metrics
            current_metrics = {
                "test_id": self.test_run_id,
                "timestamp": datetime.utcnow().isoformat(),
                "status": "running",
                "current_metrics": {
                    "active_users": self.active_users,
                    "requests_completed": self.results.total_requests,
                    "current_rps": self._calculate_current_rps(),
                    "avg_response_time": self._calculate_current_avg_response_time(),
                    "error_rate": self.results.error_rate if self.results.total_requests > 0 else 0
                }
            }
            
            await self.websocket_connection.send(json.dumps(current_metrics))
        except Exception as e:
            logger.warning("Failed to send live metrics", error=str(e))
    
    def _calculate_current_rps(self) -> float:
        """Calculate current requests per second."""
        if not self.start_time:
            return 0.0
        
        elapsed = (datetime.utcnow() - self.start_time).total_seconds()
        return self.results.total_requests / elapsed if elapsed > 0 else 0.0
    
    def _calculate_current_avg_response_time(self) -> float:
        """Calculate current average response time."""
        if not self.results.raw_metrics:
            return 0.0
        
        # Use last 100 metrics for current average
        recent_metrics = self.results.raw_metrics[-100:]
        response_times = [m.response_time_ms for m in recent_metrics]
        return statistics.mean(response_times) if response_times else 0.0
    
    async def _complete_test_run(self, results: LoadTestResults):
        """Mark test run as completed and store final results."""
        if not self.backend_client or not self.test_run_id:
            return
            
        # Send any remaining metrics
        if self.metrics_batch:
            await self._send_metrics_batch()
        
        # Store service-specific metrics
        await self._store_service_metrics(results)
        
        # Complete the test run with final results
        final_results = {
            "total_requests": results.total_requests,
            "successful_requests": results.successful_requests,
            "failed_requests": results.failed_requests,
            "error_rate": results.error_rate,
            "avg_response_time": results.avg_response_time,
            "min_response_time": results.min_response_time,
            "max_response_time": results.max_response_time,
            "p50_response_time": results.p50_response_time,
            "p95_response_time": results.p95_response_time,
            "p99_response_time": results.p99_response_time,
            "requests_per_second": results.requests_per_second,
            "bottleneck_analysis": self._generate_bottleneck_analysis(results),
            "optimization_suggestions": self._generate_optimization_suggestions(results)
        }
        
        try:
            response = await self.backend_client.put(
                f"/api/v1/load-testing/runs/{self.test_run_id}/complete",
                json=final_results
            )
            
            if response.status_code == 200:
                logger.info("Test run completed successfully", test_id=self.test_run_id)
            else:
                logger.error("Failed to complete test run", 
                           status_code=response.status_code, 
                           response=response.text)
        except Exception as e:
            logger.error("Error completing test run", error=str(e))
    
    async def _store_service_metrics(self, results: LoadTestResults):
        """Store service-specific metrics in the database."""
        if not self.backend_client or not self.test_run_id:
            return
            
        for service_name, metrics in results.service_metrics.items():
            service_data = {
                "service_name": service_name,
                "service_url": getattr(self.config, f"{service_name}_service_url", ""),
                "total_requests": metrics.get("total_requests", 0),
                "successful_requests": metrics.get("successful_requests", 0),
                "failed_requests": metrics.get("total_requests", 0) - metrics.get("successful_requests", 0),
                "error_rate": metrics.get("error_rate", 0),
                "success_rate": metrics.get("success_rate", 0),
                "avg_response_time": metrics.get("avg_response_time", 0),
                "min_response_time": metrics.get("min_response_time", 0),
                "max_response_time": metrics.get("max_response_time", 0),
                "p50_response_time": metrics.get("p50_response_time", 0),
                "p95_response_time": metrics.get("p95_response_time", 0),
                "p99_response_time": metrics.get("p99_response_time", 0),
                "requests_per_second": metrics.get("requests_per_second", 0),
                "endpoint_breakdown": self._calculate_endpoint_breakdown(service_name, results.raw_metrics),
                "errors_by_status_code": self._calculate_errors_by_status_code(service_name, results.raw_metrics),
                "error_details": self._calculate_error_details(service_name, results.raw_metrics)
            }
            
            try:
                response = await self.backend_client.post(
                    f"/api/v1/load-testing/runs/{self.test_run_id}/service-metrics",
                    json=service_data
                )
                
                if response.status_code in [200, 201]:
                    logger.debug("Service metrics stored", service=service_name)
                else:
                    logger.warning("Failed to store service metrics", 
                                 service=service_name,
                                 status_code=response.status_code)
            except Exception as e:
                logger.error("Error storing service metrics", service=service_name, error=str(e))
    
    def _calculate_endpoint_breakdown(self, service_name: str, raw_metrics: List[RequestMetrics]) -> Dict[str, Any]:
        """Calculate endpoint-specific metrics for a service."""
        service_metrics = [m for m in raw_metrics if m.service == service_name]
        endpoint_stats = {}
        
        for metric in service_metrics:
            endpoint = metric.endpoint
            if endpoint not in endpoint_stats:
                endpoint_stats[endpoint] = {
                    "requests": 0,
                    "response_times": [],
                    "errors": 0
                }
            
            endpoint_stats[endpoint]["requests"] += 1
            endpoint_stats[endpoint]["response_times"].append(metric.response_time_ms)
            if metric.status_code >= 400 or metric.error:
                endpoint_stats[endpoint]["errors"] += 1
        
        # Calculate statistics for each endpoint
        for endpoint, stats in endpoint_stats.items():
            response_times = stats["response_times"]
            endpoint_stats[endpoint] = {
                "requests": stats["requests"],
                "avg_response_time": statistics.mean(response_times) if response_times else 0,
                "min_response_time": min(response_times) if response_times else 0,
                "max_response_time": max(response_times) if response_times else 0,
                "error_rate": stats["errors"] / stats["requests"] if stats["requests"] > 0 else 0,
                "errors": stats["errors"]
            }
        
        return endpoint_stats
    
    def _calculate_errors_by_status_code(self, service_name: str, raw_metrics: List[RequestMetrics]) -> Dict[str, int]:
        """Calculate error distribution by status code for a service."""
        service_metrics = [m for m in raw_metrics if m.service == service_name]
        status_code_counts = {}
        
        for metric in service_metrics:
            if metric.status_code >= 400 or metric.status_code == 0:
                status_code = str(metric.status_code)
                status_code_counts[status_code] = status_code_counts.get(status_code, 0) + 1
        
        return status_code_counts
    
    def _calculate_error_details(self, service_name: str, raw_metrics: List[RequestMetrics]) -> Dict[str, Any]:
        """Calculate detailed error information for a service."""
        service_metrics = [m for m in raw_metrics if m.service == service_name and (m.error or m.status_code >= 400)]
        
        error_details = {
            "total_errors": len(service_metrics),
            "error_types": {},
            "error_endpoints": {},
            "recent_errors": []
        }
        
        for metric in service_metrics:
            # Group by error type
            error_type = metric.error if metric.error else f"HTTP {metric.status_code}"
            error_details["error_types"][error_type] = error_details["error_types"].get(error_type, 0) + 1
            
            # Group by endpoint
            endpoint = metric.endpoint
            error_details["error_endpoints"][endpoint] = error_details["error_endpoints"].get(endpoint, 0) + 1
            
            # Keep recent errors (last 10)
            if len(error_details["recent_errors"]) < 10:
                error_details["recent_errors"].append({
                    "timestamp": metric.timestamp.isoformat(),
                    "endpoint": metric.endpoint,
                    "status_code": metric.status_code,
                    "error": metric.error,
                    "response_time_ms": metric.response_time_ms
                })
        
        return error_details
    
    def _generate_bottleneck_analysis(self, results: LoadTestResults) -> Dict[str, Any]:
        """Generate bottleneck analysis from test results."""
        analysis = {
            "bottlenecks": [],
            "performance_insights": {},
            "scalability_assessment": {}
        }
        
        # Analyze response times
        if results.p95_response_time > 2000:  # > 2 seconds
            analysis["bottlenecks"].append({
                "type": "high_response_time",
                "severity": "high",
                "description": f"95th percentile response time is {results.p95_response_time:.1f}ms",
                "threshold": 2000
            })
        
        # Analyze error rates
        if results.error_rate > 0.05:  # > 5% error rate
            analysis["bottlenecks"].append({
                "type": "high_error_rate",
                "severity": "critical",
                "description": f"Error rate is {results.error_rate*100:.1f}%",
                "threshold": 5.0
            })
        
        # Analyze throughput
        expected_min_throughput = 50  # requests per second
        if results.requests_per_second < expected_min_throughput:
            analysis["bottlenecks"].append({
                "type": "low_throughput",
                "severity": "medium",
                "description": f"Throughput is {results.requests_per_second:.1f} req/sec",
                "threshold": expected_min_throughput
            })
        
        # Service-specific analysis
        for service_name, stats in results.service_metrics.items():
            service_analysis = {
                "avg_response_time": stats.get("avg_response_time", 0),
                "error_rate": stats.get("error_rate", 0),
                "request_volume": stats.get("total_requests", 0)
            }
            
            # Identify slowest service
            if stats.get("avg_response_time", 0) > 1000:  # > 1 second
                analysis["bottlenecks"].append({
                    "type": "slow_service",
                    "service": service_name,
                    "severity": "medium",
                    "description": f"{service_name} service avg response time: {stats.get('avg_response_time', 0):.1f}ms"
                })
            
            analysis["performance_insights"][service_name] = service_analysis
        
        # Scalability assessment
        analysis["scalability_assessment"] = {
            "current_load_handling": "good" if results.error_rate < 0.01 else "poor",
            "recommended_max_concurrent_users": int(results.requests_per_second * 2),
            "bottleneck_services": [
                service for service, stats in results.service_metrics.items()
                if stats.get("error_rate", 0) > 0.02
            ]
        }
        
        return analysis
    
    def _generate_optimization_suggestions(self, results: LoadTestResults) -> List[str]:
        """Generate optimization suggestions based on test results."""
        suggestions = []
        
        if results.error_rate > 0.05:
            suggestions.append("Investigate error causes, implement circuit breakers, and improve error handling")
        
        if results.avg_response_time > 1000:
            suggestions.append("Consider implementing caching, database optimization, or horizontal scaling")
        
        if results.requests_per_second < 50:
            suggestions.append("Consider connection pooling, async processing, and load balancing")
        
        # Service-specific suggestions
        for service_name, stats in results.service_metrics.items():
            if stats.get("error_rate", 0) > 0.05:
                suggestions.append(f"Optimize {service_name} service error handling and reliability")
            
            if stats.get("avg_response_time", 0) > 1000:
                suggestions.append(f"Optimize {service_name} service response times through caching or optimization")
        
        return suggestions
    
    async def _mark_test_failed(self, error_message: str):
        """Mark test run as failed in the database."""
        if not self.backend_client or not self.test_run_id:
            return
            
        try:
            # Send any remaining metrics first
            if self.metrics_batch:
                await self._send_metrics_batch()
            
            # Update test run status
            failure_data = {
                "status": "failed",
                "error_message": error_message,
                "end_time": datetime.utcnow().isoformat()
            }
            
            response = await self.backend_client.put(
                f"/api/v1/load-testing/runs/{self.test_run_id}",
                json=failure_data
            )
            
            if response.status_code == 200:
                logger.info("Test run marked as failed", test_id=self.test_run_id)
            else:
                logger.error("Failed to mark test run as failed",
                           status_code=response.status_code,
                           response=response.text)
        except Exception as e:
            logger.error("Error marking test run as failed", error=str(e))
    
    async def _cleanup(self):
        """Cleanup connections and resources."""
        # Close WebSocket connection
        if self.websocket_connection:
            try:
                await self.websocket_connection.close()
            except Exception as e:
                logger.warning("Error closing WebSocket connection", error=str(e))
        
        # Close HTTP client
        if self.backend_client:
            try:
                await self.backend_client.aclose()
            except Exception as e:
                logger.warning("Error closing HTTP client", error=str(e))


# Enhanced runner function for integrated testing
async def run_integrated_load_test(
    concurrent_users: int = 100,
    duration_seconds: int = 300,
    ramp_up_seconds: int = 30,
    backend_api_url: str = "http://localhost:8080",
    enable_live_metrics: bool = True,
    websocket_url: Optional[str] = None
) -> LoadTestResults:
    """Run an integrated load test with backend database storage."""
    
    config = IntegratedLoadTestConfig(
        concurrent_users=concurrent_users,
        test_duration_seconds=duration_seconds,
        ramp_up_seconds=ramp_up_seconds,
        memory_service_url="http://localhost:8080",
        agents_service_url="http://localhost:8081",
        mcp_service_url="http://localhost:8082",
        request_timeout=30.0,
        backend_api_url=backend_api_url,
        store_results_in_db=True,
        enable_live_metrics=enable_live_metrics,
        websocket_url=websocket_url,
        batch_metrics_size=100,
        metrics_update_interval=5.0
    )
    
    framework = IntegratedLoadTestFramework(config)
    results = await framework.run_load_test()
    
    return results


# Example usage and testing
async def main():
    """Main function for testing the integrated framework."""
    print("🚀 Starting Integrated Load Testing Framework")
    print("=" * 80)
    
    try:
        # Run integrated load test
        results = await run_integrated_load_test(
            concurrent_users=50,
            duration_seconds=120,
            ramp_up_seconds=15,
            backend_api_url="http://localhost:8080",
            enable_live_metrics=True,
            websocket_url="ws://localhost:8080"
        )
        
        print(f"\n✅ Integrated load test completed successfully!")
        print(f"   Test ID: {results}")
        print(f"   Total requests: {results.total_requests:,}")
        print(f"   Success rate: {(1-results.error_rate)*100:.1f}%")
        print(f"   Average response time: {results.avg_response_time:.1f}ms")
        print(f"   Throughput: {results.requests_per_second:.1f} req/sec")
        
    except Exception as e:
        print(f"❌ Integrated load test failed: {str(e)}")
        return 1
    
    return 0


if __name__ == "__main__":
    import sys
    exit_code = asyncio.run(main())
    sys.exit(exit_code)