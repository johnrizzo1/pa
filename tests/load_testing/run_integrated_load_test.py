#!/usr/bin/env python3
"""
Integrated Load Test Runner

This script demonstrates the complete integration between the load testing framework
and the backend database. It includes:

1. Database storage of test results
2. Real-time metrics updates
3. Service-specific metrics collection
4. Comprehensive error handling
5. WebSocket support for live metrics (if available)

Usage:
    python tests/load_testing/run_integrated_load_test.py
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
    from tests.load_testing.integrated_load_test_framework import (
        IntegratedLoadTestFramework, IntegratedLoadTestConfig, run_integrated_load_test
    )
    import httpx
    import structlog
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're running this from the project root directory")
    print("Required dependencies: httpx, structlog")
    sys.exit(1)

# Configure logging
structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    wrapper_class=structlog.stdlib.BoundLogger,
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger(__name__)


class IntegratedLoadTestRunner:
    """Runner for integrated load testing with comprehensive reporting."""
    
    def __init__(self):
        self.backend_api_url = "http://localhost:8080"
        self.reports_dir = Path("tests/load_testing/reports")
        self.reports_dir.mkdir(exist_ok=True)
    
    async def check_services_availability(self):
        """Check if all required services are running."""
        print("🔍 Checking service availability...")
        
        services = [
            ("Backend API", f"{self.backend_api_url}/api/v1/health"),
            ("Memory Service", "http://localhost:8080/api/v1/health"),
            ("Agents Service", "http://localhost:8081/api/v1/health"),
            ("MCP Service", "http://localhost:8082/api/v1/health")
        ]
        
        available_services = []
        async with httpx.AsyncClient(timeout=5.0) as client:
            for service_name, url in services:
                try:
                    response = await client.get(url)
                    if response.status_code == 200:
                        available_services.append(service_name)
                        print(f"   ✅ {service_name}: Available")
                    else:
                        print(f"   ❌ {service_name}: HTTP {response.status_code}")
                except Exception as e:
                    print(f"   ❌ {service_name}: {str(e)}")
        
        return available_services, len(services)
    
    async def check_backend_integration(self):
        """Check if backend load testing API is available."""
        print("\n🔧 Checking backend load testing integration...")
        
        endpoints_to_check = [
            "/api/v1/load-testing/stats/summary",
            "/api/v1/load-testing/runs"
        ]
        
        integration_status = {}
        async with httpx.AsyncClient(timeout=10.0) as client:
            for endpoint in endpoints_to_check:
                try:
                    url = f"{self.backend_api_url}{endpoint}"
                    response = await client.get(url)
                    integration_status[endpoint] = {
                        "available": response.status_code in [200, 404],  # 404 is OK for empty data
                        "status_code": response.status_code
                    }
                    status_icon = "✅" if integration_status[endpoint]["available"] else "❌"
                    print(f"   {status_icon} {endpoint}: HTTP {response.status_code}")
                except Exception as e:
                    integration_status[endpoint] = {
                        "available": False,
                        "error": str(e)
                    }
                    print(f"   ❌ {endpoint}: {str(e)}")
        
        return integration_status
    
    async def run_basic_integration_test(self):
        """Run a basic integration test to verify database storage."""
        print("\n🧪 Running basic integration test...")
        
        try:
            # Run a short test to verify integration
            results = await run_integrated_load_test(
                concurrent_users=10,
                duration_seconds=30,
                ramp_up_seconds=5,
                backend_api_url=self.backend_api_url,
                enable_live_metrics=False  # Disable for basic test
            )
            
            print(f"   ✅ Basic integration test completed")
            print(f"   📊 Total requests: {results.total_requests}")
            print(f"   📈 Success rate: {(1-results.error_rate)*100:.1f}%")
            
            return True, results
            
        except Exception as e:
            print(f"   ❌ Basic integration test failed: {str(e)}")
            return False, None
    
    async def run_comprehensive_test(self):
        """Run a comprehensive integrated load test."""
        print("\n🚀 Running comprehensive integrated load test...")
        
        try:
            # Run comprehensive test with database integration
            results = await run_integrated_load_test(
                concurrent_users=50,
                duration_seconds=120,
                ramp_up_seconds=15,
                backend_api_url=self.backend_api_url,
                enable_live_metrics=True
            )
            
            # Generate comprehensive report
            await self._generate_comprehensive_report(results)
            
            return True, results
            
        except Exception as e:
            print(f"   ❌ Comprehensive test failed: {str(e)}")
            return False, None
    
    async def _generate_comprehensive_report(self, results):
        """Generate a comprehensive report of the test results."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.reports_dir / f"integrated_load_test_{timestamp}.json"
        
        # Create comprehensive report
        report_data = {
            "test_metadata": {
                "timestamp": timestamp,
                "test_type": "integrated_load_test",
                "framework_version": "1.0.0",
                "backend_integration": True
            },
            "test_configuration": {
                "concurrent_users": 50,
                "duration_seconds": 120,
                "ramp_up_seconds": 15,
                "backend_api_url": self.backend_api_url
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
            },
            "performance_assessment": self._assess_performance(results),
            "integration_verification": await self._verify_database_storage()
        }
        
        # Save report
        with open(report_file, 'w') as f:
            json.dump(report_data, f, indent=2, default=str)
        
        print(f"   📄 Comprehensive report saved to: {report_file}")
        
        # Display summary
        self._display_test_summary(report_data)
    
    def _assess_performance(self, results):
        """Assess the performance of the test results."""
        assessment = {
            "overall_grade": "unknown",
            "error_rate_assessment": "unknown",
            "response_time_assessment": "unknown",
            "throughput_assessment": "unknown",
            "recommendations": []
        }
        
        # Error rate assessment
        if results.error_rate < 0.01:
            assessment["error_rate_assessment"] = "excellent"
        elif results.error_rate < 0.05:
            assessment["error_rate_assessment"] = "good"
        else:
            assessment["error_rate_assessment"] = "poor"
            assessment["recommendations"].append("Investigate and reduce error rates")
        
        # Response time assessment
        if results.avg_response_time < 500:
            assessment["response_time_assessment"] = "excellent"
        elif results.avg_response_time < 1000:
            assessment["response_time_assessment"] = "good"
        else:
            assessment["response_time_assessment"] = "poor"
            assessment["recommendations"].append("Optimize response times through caching or scaling")
        
        # Throughput assessment
        if results.requests_per_second > 100:
            assessment["throughput_assessment"] = "excellent"
        elif results.requests_per_second > 50:
            assessment["throughput_assessment"] = "good"
        else:
            assessment["throughput_assessment"] = "poor"
            assessment["recommendations"].append("Improve throughput through optimization or scaling")
        
        # Overall grade
        scores = [assessment["error_rate_assessment"], assessment["response_time_assessment"], assessment["throughput_assessment"]]
        if all(score == "excellent" for score in scores):
            assessment["overall_grade"] = "excellent"
        elif all(score in ["excellent", "good"] for score in scores):
            assessment["overall_grade"] = "good"
        else:
            assessment["overall_grade"] = "needs_improvement"
        
        return assessment
    
    async def _verify_database_storage(self):
        """Verify that test results were stored in the database."""
        verification = {
            "database_storage_verified": False,
            "recent_test_runs_found": 0,
            "api_endpoints_accessible": False
        }
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Check if we can retrieve recent test runs
                response = await client.get(f"{self.backend_api_url}/api/v1/load-testing/runs?limit=5")
                
                if response.status_code == 200:
                    data = response.json()
                    verification["api_endpoints_accessible"] = True
                    verification["recent_test_runs_found"] = len(data) if isinstance(data, list) else 0
                    verification["database_storage_verified"] = verification["recent_test_runs_found"] > 0
                
        except Exception as e:
            verification["error"] = str(e)
        
        return verification
    
    def _display_test_summary(self, report_data):
        """Display a summary of the test results."""
        results = report_data["results"]
        assessment = report_data["performance_assessment"]
        integration = report_data["integration_verification"]
        
        print(f"\n" + "="*80)
        print(f"INTEGRATED LOAD TEST SUMMARY")
        print(f"="*80)
        
        print(f"\n📊 TEST RESULTS:")
        print(f"   Total Requests: {results['total_requests']:,}")
        print(f"   Success Rate: {(1-results['error_rate'])*100:.1f}%")
        print(f"   Average Response Time: {results['avg_response_time']:.1f}ms")
        print(f"   95th Percentile: {results['p95_response_time']:.1f}ms")
        print(f"   Throughput: {results['requests_per_second']:.1f} req/sec")
        print(f"   Duration: {results['total_duration_seconds']:.1f} seconds")
        
        print(f"\n🎯 PERFORMANCE ASSESSMENT:")
        grade_emoji = {"excellent": "🟢", "good": "🟡", "needs_improvement": "🔴", "poor": "🔴", "unknown": "⚪"}
        print(f"   Overall Grade: {grade_emoji.get(assessment['overall_grade'], '⚪')} {assessment['overall_grade'].upper()}")
        print(f"   Error Rate: {grade_emoji.get(assessment['error_rate_assessment'], '⚪')} {assessment['error_rate_assessment'].upper()}")
        print(f"   Response Time: {grade_emoji.get(assessment['response_time_assessment'], '⚪')} {assessment['response_time_assessment'].upper()}")
        print(f"   Throughput: {grade_emoji.get(assessment['throughput_assessment'], '⚪')} {assessment['throughput_assessment'].upper()}")
        
        print(f"\n🔗 DATABASE INTEGRATION:")
        integration_status = "✅ VERIFIED" if integration["database_storage_verified"] else "❌ FAILED"
        print(f"   Storage Verification: {integration_status}")
        print(f"   API Endpoints: {'✅ ACCESSIBLE' if integration['api_endpoints_accessible'] else '❌ INACCESSIBLE'}")
        print(f"   Recent Test Runs: {integration['recent_test_runs_found']}")
        
        if assessment["recommendations"]:
            print(f"\n💡 RECOMMENDATIONS:")
            for i, rec in enumerate(assessment["recommendations"], 1):
                print(f"   {i}. {rec}")
        
        print(f"\n" + "="*80)


async def main():
    """Main function to run the integrated load test."""
    print("Integrated Load Testing Framework with Backend Database Integration")
    print("="*80)
    
    runner = IntegratedLoadTestRunner()
    
    # Check service availability
    available_services, total_services = await runner.check_services_availability()
    
    if len(available_services) < 3:
        print(f"\n⚠️  Warning: Only {len(available_services)}/{total_services} services are available")
        print("   Make sure all services are running:")
        print("     python backend/main.py")
        print("     python backend/main_agents_8081.py") 
        print("     python backend/main_mcp_8082.py")
        
        response = input("\nContinue with available services? (y/N): ")
        if response.lower() != 'y':
            print("Exiting...")
            return 1
    else:
        print(f"   ✅ All services available")
    
    # Check backend integration
    integration_status = await runner.check_backend_integration()
    backend_available = all(status["available"] for status in integration_status.values())
    
    if not backend_available:
        print(f"\n⚠️  Warning: Backend load testing API may not be fully available")
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            print("Exiting...")
            return 1
async def main():
    """Main function to run the integrated load test."""
    print("Integrated Load Testing Framework with Backend Database Integration")
    print("="*80)
    
    runner = IntegratedLoadTestRunner()
    
    # Check service availability
    available_services, total_services = await runner.check_services_availability()
    
    if len(available_services) < 3:
        print(f"\n⚠️  Warning: Only {len(available_services)}/{total_services} services are available")
        print("   Make sure all services are running:")
        print("     python backend/main.py")
        print("     python backend/main_agents_8081.py") 
        print("     python backend/main_mcp_8082.py")
        
        response = input("\nContinue with available services? (y/N): ")
        if response.lower() != 'y':
            print("Exiting...")
            return 1
    else:
        print(f"   ✅ All services available")
    
    # Check backend integration
    integration_status = await runner.check_backend_integration()
    backend_available = all(status["available"] for status in integration_status.values())
    
    if not backend_available:
        print(f"\n⚠️  Warning: Backend load testing API may not be fully available")
        response = input("Continue anyway? (y/N): ")
        if response.lower() != 'y':
            print("Exiting...")
            return 1
    
    # Run basic integration test first
    print("\n" + "="*80)
    basic_success, basic_results = await runner.run_basic_integration_test()
    
    if not basic_success:
        print(f"\n❌ Basic integration test failed. Cannot proceed with comprehensive test.")
        return 1
    
    # Ask user if they want to run comprehensive test
    print(f"\n✅ Basic integration test passed!")
    response = input("Run comprehensive integrated load test? (Y/n): ")
    if response.lower() == 'n':
        print("Skipping comprehensive test.")
        return 0
    
    # Run comprehensive test
    print("\n" + "="*80)
    comprehensive_success, comprehensive_results = await runner.run_comprehensive_test()
    
    if comprehensive_success:
        print(f"\n✅ Integrated load testing completed successfully!")
        print(f"   All test results have been stored in the backend database")
        print(f"   Check the reports directory for detailed analysis")
        return 0
    else:
        print(f"\n❌ Comprehensive test failed")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)