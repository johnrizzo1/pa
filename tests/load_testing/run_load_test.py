#!/usr/bin/env python3
"""
Simple Load Test Runner

This script runs a basic load test to verify the multi-service architecture
can handle concurrent requests and provides performance metrics.

Usage:
    python tests/load_testing/run_load_test.py
"""

import asyncio
import sys
import os
import json
from datetime import datetime
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

try:
    from tests.load_testing.load_test_framework import (
        LoadTestFramework, LoadTestConfig, LoadTestResults
    )
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running this from the project root directory")
    sys.exit(1)


class SimpleLoadTestReporter:
    """Simple reporter for basic load test results."""
    
    @staticmethod
    def generate_simple_report(results: LoadTestResults) -> str:
        """Generate a simple console report."""
        report = []
        report.append("=" * 60)
        report.append("LOAD TEST RESULTS")
        report.append("=" * 60)
        
        # Overall metrics
        report.append(f"\n📊 SUMMARY:")
        report.append(f"   Total Requests: {results.total_requests:,}")
        report.append(f"   Successful: {results.successful_requests:,}")
        report.append(f"   Failed: {results.failed_requests:,}")
        report.append(f"   Success Rate: {(1-results.error_rate)*100:.1f}%")
        report.append(f"   Duration: {results.total_duration_seconds:.1f} seconds")
        report.append(f"   Throughput: {results.requests_per_second:.1f} req/sec")
        
        # Response time metrics
        if results.avg_response_time > 0:
            report.append(f"\n⏱️  RESPONSE TIMES:")
            report.append(f"   Average: {results.avg_response_time:.1f}ms")
            report.append(f"   95th percentile: {results.p95_response_time:.1f}ms")
            report.append(f"   Range: {results.min_response_time:.1f}ms - {results.max_response_time:.1f}ms")
        
        # Service breakdown
        if results.service_metrics:
            report.append(f"\n🔧 SERVICE PERFORMANCE:")
            for service_name, stats in results.service_metrics.items():
                report.append(f"   {service_name.upper()}:")
                report.append(f"     Requests: {stats.get('total_requests', 0):,}")
                report.append(f"     Success Rate: {stats.get('success_rate', 0)*100:.1f}%")
                report.append(f"     Avg Response: {stats.get('avg_response_time', 0):.1f}ms")
        
        # Error analysis
        if results.errors_by_status_code:
            report.append(f"\n❌ ERRORS:")
            for status_code, count in sorted(results.errors_by_status_code.items()):
                report.append(f"   HTTP {status_code}: {count:,}")
        
        report.append("\n" + "=" * 60)
        return "\n".join(report)


async def run_basic_load_test():
    """Run a basic load test with moderate settings."""
    print("🚀 Starting Basic Load Test")
    print("Testing multi-service architecture scalability...")
    print("-" * 50)
    
    # Create reports directory
    reports_dir = Path("tests/load_testing/reports")
    reports_dir.mkdir(exist_ok=True)
    
    # Configure test
    config = LoadTestConfig(
        concurrent_users=50,  # Start with moderate load
        test_duration_seconds=120,  # 2 minutes
        ramp_up_seconds=15,  # 15 second ramp-up
        memory_service_url="http://localhost:8080",
        agents_service_url="http://localhost:8081",
        mcp_service_url="http://localhost:8082",
        request_timeout=30.0,
        memory_operations_weight=40.0,
        agent_operations_weight=35.0,
        mcp_operations_weight=25.0,
        read_write_ratio=0.7
    )
    
    print(f"Configuration:")
    print(f"  Concurrent Users: {config.concurrent_users}")
    print(f"  Test Duration: {config.test_duration_seconds} seconds")
    print(f"  Services: Memory (8080), Agents (8081), MCP (8082)")
    print(f"  Operation Mix: {config.memory_operations_weight}% Memory, "
          f"{config.agent_operations_weight}% Agents, {config.mcp_operations_weight}% MCP")
    print()
    
    # Run the test
    framework = LoadTestFramework(config)
    
    try:
        print("⏳ Running load test...")
        results = await framework.run_load_test()
        
        # Generate and display report
        report = SimpleLoadTestReporter.generate_simple_report(results)
        print(report)
        
        # Save results to file
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = reports_dir / f"load_test_basic_{timestamp}.json"
        
        # Convert results to dict for JSON serialization
        results_dict = {
            "test_config": {
                "concurrent_users": config.concurrent_users,
                "test_duration_seconds": config.test_duration_seconds,
                "ramp_up_seconds": config.ramp_up_seconds,
                "timestamp": timestamp
            },
            "results": {
                "total_requests": results.total_requests,
                "successful_requests": results.successful_requests,
                "failed_requests": results.failed_requests,
                "error_rate": results.error_rate,
                "total_duration_seconds": results.total_duration_seconds,
                "avg_response_time": results.avg_response_time,
                "min_response_time": results.min_response_time,
                "max_response_time": results.max_response_time,
                "p50_response_time": results.p50_response_time,
                "p95_response_time": results.p95_response_time,
                "p99_response_time": results.p99_response_time,
                "requests_per_second": results.requests_per_second,
                "service_metrics": results.service_metrics,
                "errors_by_service": results.errors_by_service,
                "errors_by_status_code": results.errors_by_status_code
            }
        }
        
        with open(report_file, 'w') as f:
            json.dump(results_dict, f, indent=2, default=str)
        
        print(f"📄 Detailed results saved to: {report_file}")
        
        # Performance assessment
        print(f"\n🎯 PERFORMANCE ASSESSMENT:")
        if results.error_rate < 0.01:
            print("   ✅ Excellent: Error rate < 1%")
        elif results.error_rate < 0.05:
            print("   ⚠️  Good: Error rate < 5%")
        else:
            print("   ❌ Poor: Error rate >= 5%")
        
        if results.avg_response_time < 500:
            print("   ✅ Excellent: Average response time < 500ms")
        elif results.avg_response_time < 1000:
            print("   ⚠️  Good: Average response time < 1s")
        else:
            print("   ❌ Poor: Average response time >= 1s")
        
        if results.requests_per_second > 100:
            print("   ✅ Excellent: Throughput > 100 req/sec")
        elif results.requests_per_second > 50:
            print("   ⚠️  Good: Throughput > 50 req/sec")
        else:
            print("   ❌ Poor: Throughput <= 50 req/sec")
        
        # Recommendations
        print(f"\n💡 RECOMMENDATIONS:")
        if results.error_rate > 0.05:
            print("   • Investigate error causes and improve error handling")
        if results.avg_response_time > 1000:
            print("   • Consider implementing caching and database optimization")
        if results.requests_per_second < 50:
            print("   • Consider horizontal scaling and load balancing")
        
        # Service-specific recommendations
        for service_name, stats in results.service_metrics.items():
            if stats.get('error_rate', 0) > 0.05:
                print(f"   • {service_name} service needs attention (high error rate)")
            if stats.get('avg_response_time', 0) > 1000:
                print(f"   • {service_name} service is slow (optimize response time)")
        
        return results
        
    except Exception as e:
        print(f"❌ Load test failed: {str(e)}")
        return None


async def main():
    """Main function."""
    print("Load Testing Framework for Multi-Service Architecture")
    print("=" * 60)
    
    # Check if services are running
    print("🔍 Checking service availability...")
    
    import httpx
    services = [
        ("Memory Service", "http://localhost:8080/api/v1/health"),
        ("Agents Service", "http://localhost:8081/api/v1/health"),
        ("MCP Service", "http://localhost:8082/api/v1/health")
    ]
    
    available_services = []
    for service_name, url in services:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(url)
                if response.status_code == 200:
                    available_services.append(service_name)
                    print(f"   ✅ {service_name}: Available")
                else:
                    print(f"   ❌ {service_name}: HTTP {response.status_code}")
        except Exception as e:
            print(f"   ❌ {service_name}: {str(e)}")
    
    if len(available_services) < 3:
        print(f"\n⚠️  Warning: Only {len(available_services)}/3 services are available")
        print("   Make sure all services are running before load testing")
        print("   Start services with:")
        print("     python backend/main.py")
        print("     python backend/main_agents_8081.py") 
        print("     python backend/main_mcp_8082.py")
        
        response = input("\nContinue with available services? (y/N): ")
        if response.lower() != 'y':
            print("Exiting...")
            return
    else:
        print(f"   ✅ All services available")
    
    print()
    
    # Run the load test
    results = await run_basic_load_test()
    
    if results:
        print(f"\n✅ Load test completed successfully!")
        print(f"   Total requests processed: {results.total_requests:,}")
        print(f"   Overall success rate: {(1-results.error_rate)*100:.1f}%")
    else:
        print(f"\n❌ Load test failed")


if __name__ == "__main__":
    asyncio.run(main())