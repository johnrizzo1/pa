// Load Testing API utilities
export interface LoadTestRunCreate {
  name: string;
  description?: string;
  concurrent_users: number;
  duration_seconds: number;
  ramp_up_seconds?: number;
  config: Record<string, any>;
}

export interface LoadTestRun {
  id: string;
  name: string;
  description?: string;
  concurrent_users: number;
  duration_seconds: number;
  start_time: string;
  end_time?: string;
  total_requests: number;
  successful_requests: number;
  failed_requests: number;
  error_rate: number;
  avg_response_time: number;
  p95_response_time: number;
  p99_response_time: number;
  requests_per_second: number;
  status: string;
  created_at: string;
}

const API_BASE_URL = 'http://127.0.0.1:8080/api/v1/load-testing';

export class LoadTestingAPI {
  static async createTestRun(data: LoadTestRunCreate): Promise<LoadTestRun> {
    const response = await fetch(`${API_BASE_URL}/runs`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(data),
    });

    if (!response.ok) {
      throw new Error(`Failed to create test run: ${response.statusText}`);
    }

    return response.json();
  }

  static async getTestRuns(limit = 20, offset = 0): Promise<LoadTestRun[]> {
    const response = await fetch(`${API_BASE_URL}/runs?limit=${limit}&offset=${offset}`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch test runs: ${response.statusText}`);
    }

    return response.json();
  }

  static async getTestRun(id: string): Promise<LoadTestRun> {
    const response = await fetch(`${API_BASE_URL}/runs/${id}`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch test run: ${response.statusText}`);
    }

    return response.json();
  }

  static async getSummaryStats() {
    const response = await fetch(`${API_BASE_URL}/stats/summary`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch summary stats: ${response.statusText}`);
    }

    return response.json();
  }

  static async getPerformanceTrends(days = 30) {
    const response = await fetch(`${API_BASE_URL}/stats/trends?days=${days}`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch performance trends: ${response.statusText}`);
    }

    return response.json();
  }

  static async getServiceMetrics(testId: string) {
    const response = await fetch(`${API_BASE_URL}/runs/${testId}/metrics`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch service metrics: ${response.statusText}`);
    }

    return response.json();
  }

  static async completeTestRun(testId: string, results: Record<string, any>) {
    const response = await fetch(`${API_BASE_URL}/runs/${testId}/complete`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(results),
    });

    if (!response.ok) {
      throw new Error(`Failed to complete test run: ${response.statusText}`);
    }

    return response.json();
  }

  static async storeServiceMetrics(testId: string, serviceData: Record<string, any>) {
    const response = await fetch(`${API_BASE_URL}/runs/${testId}/service-metrics`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(serviceData),
    });

    if (!response.ok) {
      throw new Error(`Failed to store service metrics: ${response.statusText}`);
    }

    return response.json();
  }

  // Helper method to create sample test data
  static async createSampleData(): Promise<void> {
    const sampleTests = [
      {
        name: "Memory Service Load Test",
        description: "Testing memory service under load",
        concurrent_users: 50,
        duration_seconds: 300,
        ramp_up_seconds: 30,
        config: {
          target_services: ["memory"],
          endpoints: ["/api/v1/memory/entries", "/api/v1/memory/search"],
          request_patterns: ["read_heavy", "mixed"]
        }
      },
      {
        name: "Agents Service Stress Test",
        description: "High load test for agents service",
        concurrent_users: 100,
        duration_seconds: 600,
        ramp_up_seconds: 60,
        config: {
          target_services: ["agents"],
          endpoints: ["/api/v1/agents", "/api/v1/agents/tasks"],
          request_patterns: ["create_agents", "task_execution"]
        }
      },
      {
        name: "MCP Integration Test",
        description: "Testing MCP service performance",
        concurrent_users: 25,
        duration_seconds: 180,
        ramp_up_seconds: 15,
        config: {
          target_services: ["mcp"],
          endpoints: ["/api/v1/mcp/tools", "/api/v1/mcp/resources"],
          request_patterns: ["tool_calls", "resource_access"]
        }
      }
    ];

    for (const testData of sampleTests) {
      try {
        const testRun = await this.createTestRun(testData);
        console.log(`Created test run: ${testRun.name} (${testRun.id})`);

        // Simulate completed test with sample results
        const sampleResults = {
          total_requests: Math.floor(Math.random() * 10000) + 5000,
          successful_requests: Math.floor(Math.random() * 9500) + 4500,
          failed_requests: Math.floor(Math.random() * 500) + 50,
          error_rate: Math.random() * 0.1,
          avg_response_time: Math.random() * 500 + 100,
          min_response_time: Math.random() * 50 + 10,
          max_response_time: Math.random() * 2000 + 500,
          p50_response_time: Math.random() * 200 + 80,
          p95_response_time: Math.random() * 800 + 200,
          p99_response_time: Math.random() * 1500 + 400,
          requests_per_second: Math.random() * 100 + 20,
          bottleneck_analysis: {
            bottlenecks: [],
            optimization_suggestions: ["Consider implementing caching", "Optimize database queries"],
            performance_insights: {},
            scalability_assessment: {
              current_load_handling: "good",
              recommended_max_concurrent_users: testData.concurrent_users * 2
            }
          }
        };

        await this.completeTestRun(testRun.id, sampleResults);

        // Add sample service metrics
        const serviceMetrics = {
          service_name: testData.config.target_services[0],
          service_url: `http://127.0.0.1:808${testData.config.target_services[0] === 'memory' ? '0' : testData.config.target_services[0] === 'agents' ? '1' : '2'}`,
          total_requests: sampleResults.total_requests,
          successful_requests: sampleResults.successful_requests,
          failed_requests: sampleResults.failed_requests,
          error_rate: sampleResults.error_rate,
          success_rate: 1 - sampleResults.error_rate,
          avg_response_time: sampleResults.avg_response_time,
          min_response_time: sampleResults.min_response_time,
          max_response_time: sampleResults.max_response_time,
          p50_response_time: sampleResults.p50_response_time,
          p95_response_time: sampleResults.p95_response_time,
          p99_response_time: sampleResults.p99_response_time,
          requests_per_second: sampleResults.requests_per_second,
          endpoint_breakdown: {
            [testData.config.endpoints[0]]: {
              requests: Math.floor(sampleResults.total_requests * 0.6),
              avg_response_time: sampleResults.avg_response_time * 0.8
            },
            [testData.config.endpoints[1]]: {
              requests: Math.floor(sampleResults.total_requests * 0.4),
              avg_response_time: sampleResults.avg_response_time * 1.2
            }
          },
          errors_by_status_code: {
            "500": Math.floor(sampleResults.failed_requests * 0.3),
            "503": Math.floor(sampleResults.failed_requests * 0.4),
            "timeout": Math.floor(sampleResults.failed_requests * 0.3)
          }
        };

        await this.storeServiceMetrics(testRun.id, serviceMetrics);
        console.log(`Added service metrics for test: ${testRun.name}`);

      } catch (error) {
        console.error(`Failed to create sample test: ${testData.name}`, error);
      }
    }
  }
}