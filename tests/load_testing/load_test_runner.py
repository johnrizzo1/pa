"""
Load Test Runner and Reporting Module

This module completes the load testing framework with:
- Complete agent service operations
- MCP service operations  
- Comprehensive reporting
- Bottleneck analysis
- Optimization suggestions
"""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Any, Optional
from uuid import uuid4
import random
import time
import statistics

from load_test_framework import (
    LoadTestFramework, LoadTestConfig, LoadTestResults, 
    RequestMetrics, LoadTestReporter
)


class ExtendedLoadTestFramework(LoadTestFramework):
    """Extended load test framework with complete implementations."""
    
    # Agent Service Operations (completing the framework)
    async def _agent_list_agents(self, user_id: int):
        """List agents."""
        url = f"{self.config.agents_service_url}/api/v1/agents/"
        await self._make_request("GET", url, "agents", "list-agents")
    
    async def _agent_register(self, user_id: int):
        """Register agent."""
        url = f"{self.config.agents_service_url}/api/v1/agents/"
        
        capabilities = random.choice(self.sample_agent_capabilities)
        payload = {
            "name": f"LoadTestAgent-{user_id}-{int(time.time())}",
            "agent_type": random.choice(["WORKER", "COORDINATOR", "SPECIALIST"]),
            "capabilities": capabilities,
            "description": f"Load test agent created by user {user_id}",
            "version": "1.0.0",
            "metadata": {"load_test": True, "user_id": user_id}
        }
        
        await self._make_request("POST", url, "agents", "register", json=payload)
    
    async def _agent_heartbeat(self, user_id: int):
        """Send agent heartbeat (simulated)."""
        # Generate a random agent ID for simulation
        agent_id = str(uuid4())
        url = f"{self.config.agents_service_url}/api/v1/agents/{agent_id}/heartbeat"
        
        payload = {
            "status": random.choice(["ACTIVE", "IDLE", "BUSY"]),
            "metadata": {"last_activity": datetime.utcnow().isoformat()}
        }
        
        await self._make_request("POST", url, "agents", "heartbeat", json=payload)
    
    async def _agent_create_task(self, user_id: int):
        """Create agent task."""
        url = f"{self.config.agents_service_url}/api/v1/agents/tasks"
        
        payload = {
            "task_type": random.choice(["data_analysis", "web_scraping", "report_generation"]),
            "payload": {
                "description": f"Load test task from user {user_id}",
                "priority": random.choice(["LOW", "NORMAL", "HIGH"]),
                "data": {"test": True, "user_id": user_id}
            },
            "priority": random.choice(["LOW", "NORMAL", "HIGH"]),
            "required_capabilities": random.choice(self.sample_agent_capabilities),
            "metadata": {"load_test": True}
        }
        
        await self._make_request("POST", url, "agents", "create-task", json=payload)
    
    async def _agent_get_stats(self, user_id: int):
        """Get agent statistics."""
        url = f"{self.config.agents_service_url}/api/v1/agents/stats"
        await self._make_request("GET", url, "agents", "get-stats")
    
    # MCP Service Operations
    async def _mcp_list_servers(self, user_id: int):
        """List MCP servers."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/servers"
        await self._make_request("GET", url, "mcp", "list-servers")
    
    async def _mcp_list_tools(self, user_id: int):
        """List MCP tools."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/tools"
        await self._make_request("GET", url, "mcp", "list-tools")
    
    async def _mcp_create_task(self, user_id: int):
        """Create MCP task."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/tasks"
        
        payload = {
            "task_type": random.choice(["tool_execution", "workflow_step", "coordination"]),
            "payload": {
                "description": f"MCP task from user {user_id}",
                "tool_name": random.choice(["file_reader", "web_scraper", "data_processor"]),
                "parameters": {"test": True, "user_id": user_id}
            },
            "priority": random.choice(["normal", "high", "low"]),
            "required_capabilities": ["tool_execution"],
            "metadata": {"load_test": True}
        }
        
        await self._make_request("POST", url, "mcp", "create-task", json=payload)
    
    async def _mcp_get_stats(self, user_id: int):
        """Get MCP statistics."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/stats"
        await self._make_request("GET", url, "mcp", "get-stats")
    
    async def _mcp_create_workflow(self, user_id: int):
        """Create MCP workflow."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/workflows"
        
        payload = {
            "name": f"LoadTestWorkflow-{user_id}-{int(time.time())}",
            "description": f"Load test workflow from user {user_id}",
            "steps": [
                {
                    "step_id": "step1",
                    "step_type": "agent_task",
                    "config": {"task_type": "data_collection"},
                    "depends_on": []
                },
                {
                    "step_id": "step2", 
                    "step_type": "mcp_tool",
                    "config": {"tool_name": "data_processor"},
                    "depends_on": ["step1"]
                }
            ],
            "metadata": {"load_test": True, "user_id": user_id}
        }
        
        await self._make_request("POST", url, "mcp", "create-workflow", json=payload)


class ComprehensiveLoadTestReporter(LoadTestReporter):
    """Extended reporter with bottleneck analysis and optimization suggestions."""
    
    @staticmethod
    def generate_bottleneck_analysis(results: LoadTestResults) -> Dict[str, Any]:
        """Analyze bottlenecks and provide optimization suggestions."""
        analysis = {
            "bottlenecks": [],
            "optimization_suggestions": [],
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
            analysis["optimization_suggestions"].append(
                "Consider implementing caching, database optimization, or horizontal scaling"
            )
        
        # Analyze error rates
        if results.error_rate > 0.05:  # > 5% error rate
            analysis["bottlenecks"].append({
                "type": "high_error_rate",
                "severity": "critical",
                "description": f"Error rate is {results.error_rate*100:.1f}%",
                "threshold": 5.0
            })
            analysis["optimization_suggestions"].append(
                "Investigate error causes, implement circuit breakers, and improve error handling"
            )
        
        # Analyze throughput
        expected_min_throughput = 50  # requests per second
        if results.requests_per_second < expected_min_throughput:
            analysis["bottlenecks"].append({
                "type": "low_throughput",
                "severity": "medium",
                "description": f"Throughput is {results.requests_per_second:.1f} req/sec",
                "threshold": expected_min_throughput
            })
            analysis["optimization_suggestions"].append(
                "Consider connection pooling, async processing, and load balancing"
            )
        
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
    
    @staticmethod
    def generate_detailed_report(results: LoadTestResults) -> str:
        """Generate a comprehensive detailed report."""
        report = []
        report.append("=" * 100)
        report.append("COMPREHENSIVE LOAD TEST ANALYSIS REPORT")
        report.append("=" * 100)
        
        # Executive Summary
        report.append(f"\n🎯 EXECUTIVE SUMMARY:")
        report.append(f"   Test Duration: {results.total_duration_seconds:.1f} seconds")
        report.append(f"   Total Requests: {results.total_requests:,}")
        report.append(f"   Success Rate: {(1-results.error_rate)*100:.1f}%")
        report.append(f"   Average Throughput: {results.requests_per_second:.1f} req/sec")
        report.append(f"   System Health: {'HEALTHY' if results.error_rate < 0.01 else 'DEGRADED' if results.error_rate < 0.05 else 'CRITICAL'}")
        
        # Performance Metrics
        report.append(f"\n📈 PERFORMANCE METRICS:")
        report.append(f"   Response Time Analysis:")
        report.append(f"     • Average: {results.avg_response_time:.1f}ms")
        report.append(f"     • 50th percentile: {results.p50_response_time:.1f}ms")
        report.append(f"     • 95th percentile: {results.p95_response_time:.1f}ms")
        report.append(f"     • 99th percentile: {results.p99_response_time:.1f}ms")
        report.append(f"     • Range: {results.min_response_time:.1f}ms - {results.max_response_time:.1f}ms")
        
        # Service Analysis
        report.append(f"\n🔧 SERVICE PERFORMANCE ANALYSIS:")
        for service_name, stats in results.service_metrics.items():
            report.append(f"\n   {service_name.upper()} SERVICE:")
            report.append(f"     • Total Requests: {stats['total_requests']:,}")
            report.append(f"     • Success Rate: {stats['success_rate']*100:.1f}%")
            report.append(f"     • Average Response Time: {stats['avg_response_time']:.1f}ms")
            report.append(f"     • 95th Percentile: {stats['p95_response_time']:.1f}ms")
            
            # Endpoint breakdown
            endpoints = sorted(
                stats['endpoints'].items(), 
                key=lambda x: x[1]['requests'], 
                reverse=True
            )[:3]  # Top 3 endpoints
            
            if endpoints:
                report.append(f"     • Top Endpoints:")
                for endpoint_name, endpoint_stats in endpoints:
                    report.append(f"       - {endpoint_name}: {endpoint_stats['requests']} requests, "
                                f"{endpoint_stats['avg_response_time']:.1f}ms avg, "
                                f"{endpoint_stats['error_rate']*100:.1f}% errors")
        
        # Bottleneck Analysis
        bottleneck_analysis = ComprehensiveLoadTestReporter.generate_bottleneck_analysis(results)
        
        if bottleneck_analysis["bottlenecks"]:
            report.append(f"\n⚠️  IDENTIFIED BOTTLENECKS:")
            for bottleneck in bottleneck_analysis["bottlenecks"]:
                severity_emoji = "🔴" if bottleneck["severity"] == "critical" else "🟡" if bottleneck["severity"] == "high" else "🟠"
                report.append(f"   {severity_emoji} {bottleneck['type'].upper()}: {bottleneck['description']}")
        
        # Optimization Recommendations
        if bottleneck_analysis["optimization_suggestions"]:
            report.append(f"\n💡 OPTIMIZATION RECOMMENDATIONS:")
            for i, suggestion in enumerate(bottleneck_analysis["optimization_suggestions"], 1):
                report.append(f"   {i}. {suggestion}")
        
        # Scalability Assessment
        scalability = bottleneck_analysis["scalability_assessment"]
        report.append(f"\n📊 SCALABILITY ASSESSMENT:")
        report.append(f"   • Current Load Handling: {scalability['current_load_handling'].upper()}")
        report.append(f"   • Recommended Max Concurrent Users: {scalability['recommended_max_concurrent_users']}")
        if scalability['bottleneck_services']:
            report.append(f"   • Services Requiring Attention: {', '.join(scalability['bottleneck_services'])}")
        
        # Error Analysis
        if results.errors_by_status_code:
            report.append(f"\n❌ ERROR BREAKDOWN:")
            for status_code, count in sorted(results.errors_by_status_code.items()):
                percentage = (count / results.total_requests) * 100
                report.append(f"   • HTTP {status_code}: {count:,} errors ({percentage:.1f}%)")
        
        report.append("\n" + "=" * 100)
        return "\n".join(report)


async def run_comprehensive_load_test(
    concurrent_users: int = 100,
    duration_seconds: int = 300,
    ramp_up_seconds: int = 30
) -> LoadTestResults:
    """Run a comprehensive load test with the specified parameters."""
    
    config = LoadTestConfig(
        concurrent_users=concurrent_users,
        test_duration_seconds=duration_seconds,
        ramp_up_seconds=ramp_up_seconds,
        memory_service_url="http://localhost:8080",
        agents_service_url="http://localhost:8081",
        mcp_service_url="http://localhost:8082",
        request_timeout=30.0
    )
    
    framework = ExtendedLoadTestFramework(config)
    results = await framework.run_load_test()
    
    return results


async def main():
    """Main function to run load tests with different configurations."""
    print("🚀 Starting Comprehensive Load Testing for Multi-Service Architecture")
    print("=" * 80)
    
    # Test configurations
    test_configs = [
        {"users": 50, "duration": 120, "name": "Light Load Test"},
        {"users": 100, "duration": 300, "name": "Standard Load Test"},
        {"users": 200, "duration": 300, "name": "Heavy Load Test"},
        {"users": 500, "duration": 180, "name": "Stress Test"}
    ]
    
    all_results = []
    
    for i, test_config in enumerate(test_configs, 1):
        print(f"\n📊 Running Test {i}/4: {test_config['name']}")
        print(f"   Concurrent Users: {test_config['users']}")
        print(f"   Duration: {test_config['duration']} seconds")
        print("-" * 50)
        
        try:
            results = await run_comprehensive_load_test(
                concurrent_users=test_config['users'],
                duration_seconds=test_config['duration'],
                ramp_up_seconds=30
            )
            
            all_results.append({
                "config": test_config,
                "results": results
            })
            
            # Generate and display report
            console_report = ComprehensiveLoadTestReporter.generate_console_report(results)
            print(console_report)
            
            # Generate bottleneck analysis
            bottleneck_analysis = ComprehensiveLoadTestReporter.generate_bottleneck_analysis(results)
            
            if bottleneck_analysis["bottlenecks"]:
                print(f"\n⚠️  BOTTLENECKS IDENTIFIED:")
                for bottleneck in bottleneck_analysis["bottlenecks"]:
                    print(f"   • {bottleneck['type']}: {bottleneck['description']}")
            
            if bottleneck_analysis["optimization_suggestions"]:
                print(f"\n💡 OPTIMIZATION SUGGESTIONS:")
                for suggestion in bottleneck_analysis["optimization_suggestions"]:
                    print(f"   • {suggestion}")
            
            # Save detailed report to file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            report_filename = f"load_test_report_{test_config['name'].lower().replace(' ', '_')}_{timestamp}.json"
            
            json_report = ComprehensiveLoadTestReporter.generate_json_report(results)
            json_report["test_config"] = test_config
            json_report["bottleneck_analysis"] = bottleneck_analysis
            
            with open(f"tests/load_testing/reports/{report_filename}", "w") as f:
                json.dump(json_report, f, indent=2, default=str)
            
            print(f"\n📄 Detailed report saved to: {report_filename}")
            
        except Exception as e:
            print(f"❌ Test failed: {str(e)}")
            continue
        
        # Wait between tests
        if i < len(test_configs):
            print(f"\n⏳ Waiting 60 seconds before next test...")
            await asyncio.sleep(60)
    
    # Generate summary report
    print("\n" + "=" * 80)
    print("📈 LOAD TESTING SUMMARY")
    print("=" * 80)
    
    for i, result_data in enumerate(all_results, 1):
        config = result_data["config"]
        results = result_data["results"]
        
        print(f"\n{i}. {config['name']} ({config['users']} users):")
        print(f"   Success Rate: {(1-results.error_rate)*100:.1f}%")
        print(f"   Avg Response Time: {results.avg_response_time:.1f}ms")
        print(f"   Throughput: {results.requests_per_second:.1f} req/sec")
        print(f"   Total Requests: {results.total_requests:,}")
    
    print(f"\n✅ Load testing completed. {len(all_results)} tests executed successfully.")


if __name__ == "__main__":
    # Create reports directory if it doesn't exist
    import os
    os.makedirs("tests/load_testing/reports", exist_ok=True)
    
    # Run the load tests
    asyncio.run(main())