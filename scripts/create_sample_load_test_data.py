#!/usr/bin/env python3
"""
Create sample load testing data for testing the dashboard
"""

import asyncio
import json
import random
from datetime import datetime, timedelta
from typing import Dict, Any

import httpx
import structlog

logger = structlog.get_logger(__name__)

API_BASE_URL = "http://127.0.0.1:8080/api/v1/load-testing"

async def create_sample_data():
    """Create sample load testing data."""
    
    sample_tests = [
        {
            "name": "Memory Service Load Test",
            "description": "Testing memory service under load",
            "concurrent_users": 50,
            "duration_seconds": 300,
            "ramp_up_seconds": 30,
            "config": {
                "target_services": ["memory"],
                "endpoints": ["/api/v1/memory/entries", "/api/v1/memory/search"],
                "request_patterns": ["read_heavy", "mixed"]
            }
        },
        {
            "name": "Agents Service Stress Test",
            "description": "High load test for agents service",
            "concurrent_users": 100,
            "duration_seconds": 600,
            "ramp_up_seconds": 60,
            "config": {
                "target_services": ["agents"],
                "endpoints": ["/api/v1/agents", "/api/v1/agents/tasks"],
                "request_patterns": ["create_agents", "task_execution"]
            }
        },
        {
            "name": "MCP Integration Test",
            "description": "Testing MCP service performance",
            "concurrent_users": 25,
            "duration_seconds": 180,
            "ramp_up_seconds": 15,
            "config": {
                "target_services": ["mcp"],
                "endpoints": ["/api/v1/mcp/tools", "/api/v1/mcp/resources"],
                "request_patterns": ["tool_calls", "resource_access"]
            }
        },
        {
            "name": "Full System Integration Test",
            "description": "Testing all services together",
            "concurrent_users": 75,
            "duration_seconds": 450,
            "ramp_up_seconds": 45,
            "config": {
                "target_services": ["memory", "agents", "mcp"],
                "endpoints": ["/api/v1/memory/entries", "/api/v1/agents", "/api/v1/mcp/tools"],
                "request_patterns": ["mixed_workload"]
            }
        },
        {
            "name": "Peak Load Simulation",
            "description": "Simulating peak traffic conditions",
            "concurrent_users": 200,
            "duration_seconds": 900,
            "ramp_up_seconds": 120,
            "config": {
                "target_services": ["memory", "agents"],
                "endpoints": ["/api/v1/memory/entries", "/api/v1/agents/tasks"],
                "request_patterns": ["peak_traffic"]
            }
        }
    ]

    async with httpx.AsyncClient() as client:
        for i, test_data in enumerate(sample_tests):
            try:
                # Create test run
                logger.info("Creating test run", name=test_data["name"])
                response = await client.post(f"{API_BASE_URL}/runs", json=test_data)
                response.raise_for_status()
                test_run = response.json()
                test_id = test_run["id"]
                
                logger.info("Created test run", test_id=test_id, name=test_data["name"])

                # Generate realistic sample results based on test characteristics
                base_error_rate = random.uniform(0.001, 0.05)  # 0.1% to 5% error rate
                base_response_time = random.uniform(80, 300)   # 80ms to 300ms base response time
                
                # Adjust metrics based on load
                load_factor = test_data["concurrent_users"] / 50  # Normalize to 50 users
                adjusted_response_time = base_response_time * (1 + (load_factor - 1) * 0.3)
                adjusted_error_rate = min(base_error_rate * load_factor, 0.15)  # Cap at 15%
                
                total_requests = int(test_data["concurrent_users"] * test_data["duration_seconds"] * random.uniform(0.8, 1.2))
                failed_requests = int(total_requests * adjusted_error_rate)
                successful_requests = total_requests - failed_requests

                sample_results = {
                    "total_requests": total_requests,
                    "successful_requests": successful_requests,
                    "failed_requests": failed_requests,
                    "error_rate": adjusted_error_rate,
                    "avg_response_time": adjusted_response_time,
                    "min_response_time": adjusted_response_time * 0.3,
                    "max_response_time": adjusted_response_time * 4.5,
                    "p50_response_time": adjusted_response_time * 0.8,
                    "p95_response_time": adjusted_response_time * 2.1,
                    "p99_response_time": adjusted_response_time * 3.2,
                    "requests_per_second": total_requests / test_data["duration_seconds"],
                    "bottleneck_analysis": {
                        "bottlenecks": [
                            {
                                "type": "high_response_time" if adjusted_response_time > 200 else "acceptable_performance",
                                "severity": "medium" if adjusted_response_time > 200 else "low",
                                "description": f"Average response time: {adjusted_response_time:.1f}ms"
                            }
                        ] if adjusted_response_time > 200 else [],
                        "optimization_suggestions": [
                            "Consider implementing caching for frequently accessed data",
                            "Optimize database queries and add proper indexing",
                            "Implement connection pooling for better resource utilization"
                        ] if adjusted_error_rate > 0.02 else [
                            "Performance is within acceptable limits",
                            "Consider monitoring for sustained load patterns"
                        ],
                        "performance_insights": {
                            "load_handling": "good" if adjusted_error_rate < 0.02 else "needs_improvement",
                            "response_time_stability": "stable" if adjusted_response_time < 250 else "variable"
                        },
                        "scalability_assessment": {
                            "current_load_handling": "good" if adjusted_error_rate < 0.02 else "poor",
                            "recommended_max_concurrent_users": int(test_data["concurrent_users"] * (2 if adjusted_error_rate < 0.02 else 1.2)),
                            "bottleneck_services": []
                        }
                    }
                }

                # Complete the test run
                response = await client.put(f"{API_BASE_URL}/runs/{test_id}/complete", json=sample_results)
                response.raise_for_status()
                logger.info("Completed test run", test_id=test_id)

                # Add service metrics for each target service
                for service in test_data["config"]["target_services"]:
                    service_port_map = {"memory": "8080", "agents": "8081", "mcp": "8082"}
                    service_requests = int(total_requests / len(test_data["config"]["target_services"]))
                    service_failed = int(service_requests * adjusted_error_rate * random.uniform(0.8, 1.2))
                    service_successful = service_requests - service_failed
                    
                    service_metrics = {
                        "service_name": service,
                        "service_url": f"http://127.0.0.1:{service_port_map[service]}",
                        "total_requests": service_requests,
                        "successful_requests": service_successful,
                        "failed_requests": service_failed,
                        "error_rate": service_failed / service_requests if service_requests > 0 else 0,
                        "success_rate": service_successful / service_requests if service_requests > 0 else 1,
                        "avg_response_time": adjusted_response_time * random.uniform(0.8, 1.2),
                        "min_response_time": adjusted_response_time * 0.3 * random.uniform(0.8, 1.2),
                        "max_response_time": adjusted_response_time * 4.5 * random.uniform(0.8, 1.2),
                        "p50_response_time": adjusted_response_time * 0.8 * random.uniform(0.8, 1.2),
                        "p95_response_time": adjusted_response_time * 2.1 * random.uniform(0.8, 1.2),
                        "p99_response_time": adjusted_response_time * 3.2 * random.uniform(0.8, 1.2),
                        "requests_per_second": service_requests / test_data["duration_seconds"],
                        "endpoint_breakdown": {
                            endpoint: {
                                "requests": int(service_requests * random.uniform(0.3, 0.7)),
                                "avg_response_time": adjusted_response_time * random.uniform(0.7, 1.3),
                                "error_rate": adjusted_error_rate * random.uniform(0.5, 1.5)
                            } for endpoint in test_data["config"]["endpoints"][:2]  # Limit to 2 endpoints
                        },
                        "errors_by_status_code": {
                            "500": int(service_failed * 0.3),
                            "503": int(service_failed * 0.4),
                            "timeout": int(service_failed * 0.3)
                        } if service_failed > 0 else {}
                    }

                    response = await client.post(f"{API_BASE_URL}/runs/{test_id}/service-metrics", json=service_metrics)
                    response.raise_for_status()
                    logger.info("Added service metrics", test_id=test_id, service=service)

                # Add some delay between test creation to simulate realistic timing
                await asyncio.sleep(0.5)

            except Exception as e:
                logger.error("Failed to create sample test", name=test_data["name"], error=str(e))

    logger.info("Sample data creation completed")

async def main():
    """Main function."""
    logger.info("Starting sample data creation for load testing dashboard")
    
    try:
        # Check if the API is available
        async with httpx.AsyncClient() as client:
            response = await client.get("http://127.0.0.1:8080/api/v1/health")
            response.raise_for_status()
            logger.info("API is available, proceeding with data creation")
        
        await create_sample_data()
        logger.info("Sample data creation completed successfully")
        
    except httpx.ConnectError:
        logger.error("Cannot connect to API server. Make sure the backend is running on port 8080")
    except Exception as e:
        logger.error("Failed to create sample data", error=str(e))

if __name__ == "__main__":
    asyncio.run(main())