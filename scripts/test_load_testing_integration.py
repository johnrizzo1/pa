#!/usr/bin/env python3
"""
Load Testing Integration Test

This script tests the complete load testing functionality:
1. Backend API endpoints
2. Database operations
3. Data retrieval and formatting
4. Frontend API compatibility
"""

import asyncio
import json
import sys
from datetime import datetime
from typing import Dict, Any

import aiohttp
import structlog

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

API_BASE_URL = "http://localhost:8080/api/v1/load-testing"

class LoadTestingIntegrationTest:
    def __init__(self):
        self.session = None
        self.test_results = {
            "api_endpoints": {},
            "data_validation": {},
            "frontend_compatibility": {},
            "overall_status": "unknown"
        }

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()

    async def test_api_endpoint(self, endpoint: str, method: str = "GET", data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Test a specific API endpoint."""
        url = f"{API_BASE_URL}{endpoint}"
        
        try:
            if method == "GET":
                async with self.session.get(url) as response:
                    result = {
                        "status_code": response.status,
                        "success": response.status == 200,
                        "response_time": 0,  # Could add timing if needed
                        "data": await response.json() if response.status == 200 else None,
                        "error": await response.text() if response.status != 200 else None
                    }
            elif method == "POST":
                async with self.session.post(url, json=data) as response:
                    result = {
                        "status_code": response.status,
                        "success": response.status in [200, 201],
                        "response_time": 0,
                        "data": await response.json() if response.status in [200, 201] else None,
                        "error": await response.text() if response.status not in [200, 201] else None
                    }
            else:
                result = {"success": False, "error": f"Unsupported method: {method}"}
                
            logger.info("API endpoint test completed", endpoint=endpoint, method=method, success=result["success"])
            return result
            
        except Exception as e:
            logger.error("API endpoint test failed", endpoint=endpoint, method=method, error=str(e))
            return {
                "success": False,
                "error": str(e),
                "status_code": None,
                "data": None
            }

    async def test_summary_stats(self):
        """Test the summary stats endpoint."""
        logger.info("Testing summary stats endpoint")
        result = await self.test_api_endpoint("/stats/summary")
        
        if result["success"] and result["data"]:
            data = result["data"]
            # Validate expected fields
            expected_fields = ["total_tests", "successful_tests", "failed_tests", "avg_success_rate", "recent_tests"]
            validation = {
                "has_required_fields": all(field in data for field in expected_fields),
                "total_tests_positive": data.get("total_tests", 0) > 0,
                "recent_tests_is_list": isinstance(data.get("recent_tests"), list),
                "recent_tests_count": len(data.get("recent_tests", [])) if isinstance(data.get("recent_tests"), list) else 0
            }
            
            result["validation"] = validation
            result["frontend_compatible"] = all(validation.values())
            
        self.test_results["api_endpoints"]["summary_stats"] = result
        return result

    async def test_test_runs_list(self):
        """Test the test runs list endpoint."""
        logger.info("Testing test runs list endpoint")
        result = await self.test_api_endpoint("/runs")
        
        if result["success"] and result["data"]:
            data = result["data"]
            validation = {
                "is_list": isinstance(data, list),
                "has_items": len(data) > 0 if isinstance(data, list) else False,
                "items_have_required_fields": False
            }
            
            if validation["is_list"] and validation["has_items"]:
                # Check first item for required fields
                first_item = data[0]
                required_fields = ["id", "name", "status", "created_at", "concurrent_users", "duration_seconds"]
                validation["items_have_required_fields"] = all(field in first_item for field in required_fields)
                
            result["validation"] = validation
            result["frontend_compatible"] = all(validation.values())
            
        self.test_results["api_endpoints"]["test_runs_list"] = result
        return result

    async def test_performance_trends(self):
        """Test the performance trends endpoint."""
        logger.info("Testing performance trends endpoint")
        result = await self.test_api_endpoint("/stats/trends?days=7")
        
        if result["success"] and result["data"]:
            data = result["data"]
            validation = {
                "has_data": data is not None,
                "is_dict_or_list": isinstance(data, (dict, list))
            }
            
            result["validation"] = validation
            result["frontend_compatible"] = all(validation.values())
            
        self.test_results["api_endpoints"]["performance_trends"] = result
        return result

    async def test_specific_test_run(self):
        """Test getting a specific test run."""
        logger.info("Testing specific test run endpoint")
        
        # First get the list to find a test ID
        runs_result = await self.test_api_endpoint("/runs?limit=1")
        
        if runs_result["success"] and runs_result["data"] and len(runs_result["data"]) > 0:
            test_id = runs_result["data"][0]["id"]
            result = await self.test_api_endpoint(f"/runs/{test_id}")
            
            if result["success"] and result["data"]:
                data = result["data"]
                validation = {
                    "has_id": "id" in data,
                    "id_matches": data.get("id") == test_id,
                    "has_metrics": any(field in data for field in ["avg_response_time", "total_requests", "error_rate"])
                }
                
                result["validation"] = validation
                result["frontend_compatible"] = all(validation.values())
        else:
            result = {"success": False, "error": "No test runs available to test specific endpoint"}
            
        self.test_results["api_endpoints"]["specific_test_run"] = result
        return result

    async def test_service_metrics(self):
        """Test service metrics endpoint."""
        logger.info("Testing service metrics endpoint")
        
        # First get a test ID
        runs_result = await self.test_api_endpoint("/runs?limit=1")
        
        if runs_result["success"] and runs_result["data"] and len(runs_result["data"]) > 0:
            test_id = runs_result["data"][0]["id"]
            result = await self.test_api_endpoint(f"/runs/{test_id}/metrics")
            
            if result["success"]:
                data = result["data"]
                validation = {
                    "is_list": isinstance(data, list),
                    "has_service_data": len(data) > 0 if isinstance(data, list) else False
                }
                
                if validation["is_list"] and validation["has_service_data"]:
                    # Check first metric for required fields
                    first_metric = data[0]
                    required_fields = ["service_name", "total_requests", "avg_response_time", "error_rate"]
                    validation["has_required_fields"] = all(field in first_metric for field in required_fields)
                else:
                    validation["has_required_fields"] = True  # Empty list is acceptable
                    
                result["validation"] = validation
                result["frontend_compatible"] = all(validation.values())
        else:
            result = {"success": False, "error": "No test runs available to test metrics endpoint"}
            
        self.test_results["api_endpoints"]["service_metrics"] = result
        return result

    async def run_all_tests(self):
        """Run all integration tests."""
        logger.info("Starting load testing integration tests")
        
        tests = [
            self.test_summary_stats,
            self.test_test_runs_list,
            self.test_performance_trends,
            self.test_specific_test_run,
            self.test_service_metrics
        ]
        
        for test in tests:
            try:
                await test()
            except Exception as e:
                logger.error("Test failed", test=test.__name__, error=str(e))
                
        # Calculate overall status
        api_results = self.test_results["api_endpoints"]
        successful_tests = sum(1 for result in api_results.values() if result.get("success", False))
        total_tests = len(api_results)
        
        if successful_tests == total_tests:
            self.test_results["overall_status"] = "success"
        elif successful_tests > 0:
            self.test_results["overall_status"] = "partial"
        else:
            self.test_results["overall_status"] = "failure"
            
        logger.info("Integration tests completed", 
                   successful=successful_tests, 
                   total=total_tests, 
                   status=self.test_results["overall_status"])

    def print_results(self):
        """Print test results in a readable format."""
        print("\n" + "="*80)
        print("LOAD TESTING INTEGRATION TEST RESULTS")
        print("="*80)
        
        print(f"\nOverall Status: {self.test_results['overall_status'].upper()}")
        
        print("\nAPI Endpoint Tests:")
        print("-" * 40)
        
        for endpoint, result in self.test_results["api_endpoints"].items():
            status = "✅ PASS" if result.get("success", False) else "❌ FAIL"
            print(f"{endpoint:25} {status}")
            
            if not result.get("success", False):
                print(f"  Error: {result.get('error', 'Unknown error')}")
                
            if "validation" in result:
                validation = result["validation"]
                frontend_compatible = result.get("frontend_compatible", False)
                compat_status = "✅" if frontend_compatible else "⚠️"
                print(f"  Frontend Compatible: {compat_status}")
                
                for check, passed in validation.items():
                    check_status = "✅" if passed else "❌"
                    print(f"    {check}: {check_status}")
                    
        print("\n" + "="*80)

async def main():
    """Main test execution."""
    async with LoadTestingIntegrationTest() as test:
        await test.run_all_tests()
        test.print_results()
        
        # Return appropriate exit code
        if test.test_results["overall_status"] == "success":
            return 0
        elif test.test_results["overall_status"] == "partial":
            return 1
        else:
            return 2

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)