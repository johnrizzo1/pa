import React, { useState, useEffect, useRef } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, BarChart, Bar, PieChart, Pie, Cell } from 'recharts';

// Types for load testing data
interface LoadTestRun {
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

interface ServiceMetrics {
  id: string;
  service_name: string;
  total_requests: number;
  successful_requests: number;
  error_rate: number;
  success_rate: number;
  avg_response_time: number;
  min_response_time: number;
  max_response_time: number;
  p95_response_time: number;
  requests_per_second: number;
  endpoint_breakdown?: Record<string, any>;
  errors_by_status_code?: Record<string, any>;
}

interface LiveMetrics {
  test_id: string;
  timestamp: string;
  status: string;
  current_metrics: {
    active_users: number;
    requests_completed: number;
    current_rps: number;
    avg_response_time: number;
    error_rate: number;
  };
}

interface LoadTestSummary {
  total_tests: number;
  successful_tests: number;
  failed_tests: number;
  avg_success_rate: number;
  avg_response_time: number;
  avg_throughput: number;
  recent_tests: LoadTestRun[];
}

interface PerformanceTrends {
  timestamps: string[];
  response_times: number[];
  throughput: number[];
  error_rates: number[];
  concurrent_users: number[];
  success_rates: number[];
  trend_indicators?: {
    response_time_trend: string;
    throughput_trend: string;
    response_time_change_pct: number;
    throughput_change_pct: number;
  };
}

const LoadTestingDashboard: React.FC = () => {
  const [activeView, setActiveView] = useState<'overview' | 'runs' | 'live' | 'analytics'>('overview');
  const [loadTestRuns, setLoadTestRuns] = useState<LoadTestRun[]>([]);
  const [selectedTestRun, setSelectedTestRun] = useState<LoadTestRun | null>(null);
  const [serviceMetrics, setServiceMetrics] = useState<ServiceMetrics[]>([]);
  const [summary, setSummary] = useState<LoadTestSummary | null>(null);
  const [trends, setTrends] = useState<PerformanceTrends | null>(null);
  const [liveMetrics, setLiveMetrics] = useState<LiveMetrics | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isConnectedToLive, setIsConnectedToLive] = useState(false);
  
  const wsRef = useRef<WebSocket | null>(null);

  const API_BASE_URL = 'http://127.0.0.1:8080/api/v1/load-testing';

  // Fetch load test runs
  const fetchLoadTestRuns = async () => {
    try {
      setLoading(true);
      const response = await fetch(`${API_BASE_URL}/runs?limit=20`);
      if (response.ok) {
        const runs = await response.json();
        setLoadTestRuns(runs);
      } else {
        throw new Error('Failed to fetch load test runs');
      }
    } catch (err) {
      setError(`Failed to load test runs: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setLoading(false);
    }
  };

  // Fetch summary statistics
  const fetchSummary = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/stats/summary`);
      if (response.ok) {
        const summaryData = await response.json();
        setSummary(summaryData);
      }
    } catch (err) {
      console.error('Failed to fetch summary:', err);
    }
  };

  // Fetch performance trends
  const fetchTrends = async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/stats/trends?days=30`);
      if (response.ok) {
        const trendsData = await response.json();
        setTrends(trendsData);
      }
    } catch (err) {
      console.error('Failed to fetch trends:', err);
    }
  };

  // Fetch service metrics for a specific test run
  const fetchServiceMetrics = async (testId: string) => {
    try {
      const response = await fetch(`${API_BASE_URL}/runs/${testId}/metrics`);
      if (response.ok) {
        const metrics = await response.json();
        setServiceMetrics(metrics);
      }
    } catch (err) {
      console.error('Failed to fetch service metrics:', err);
    }
  };

  // Connect to WebSocket for live metrics
  const connectToLiveMetrics = (testId: string) => {
    if (wsRef.current) {
      wsRef.current.close();
    }

    const wsUrl = `ws://127.0.0.1:8080/api/v1/load-testing/ws/runs/${testId}`;
    wsRef.current = new WebSocket(wsUrl);

    wsRef.current.onopen = () => {
      setIsConnectedToLive(true);
      console.log('Connected to live metrics WebSocket');
    };

    wsRef.current.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        setLiveMetrics(data);
      } catch (err) {
        console.error('Failed to parse WebSocket message:', err);
      }
    };

    wsRef.current.onclose = () => {
      setIsConnectedToLive(false);
      console.log('Disconnected from live metrics WebSocket');
    };

    wsRef.current.onerror = (error) => {
      console.error('WebSocket error:', error);
      setIsConnectedToLive(false);
    };

    // Send periodic pings to keep connection alive
    const pingInterval = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send('ping');
      }
    }, 5000);

    return () => {
      clearInterval(pingInterval);
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  };

  // Disconnect from live metrics
  const disconnectFromLiveMetrics = () => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    setIsConnectedToLive(false);
    setLiveMetrics(null);
  };

  useEffect(() => {
    fetchLoadTestRuns();
    fetchSummary();
    fetchTrends();

    return () => {
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, []);

  useEffect(() => {
    if (selectedTestRun) {
      fetchServiceMetrics(selectedTestRun.id);
    }
  }, [selectedTestRun]);

  // Format data for charts
  const formatTrendsData = () => {
    if (!trends) return [];
    
    return trends.timestamps.map((timestamp, index) => ({
      timestamp: new Date(timestamp).toLocaleDateString(),
      responseTime: trends.response_times[index],
      throughput: trends.throughput[index],
      errorRate: trends.error_rates[index],
      successRate: trends.success_rates[index],
    }));
  };

  const formatServiceMetricsData = () => {
    return serviceMetrics.map(metric => ({
      service: metric.service_name,
      responseTime: metric.avg_response_time,
      throughput: metric.requests_per_second,
      errorRate: metric.error_rate * 100,
      successRate: metric.success_rate * 100,
    }));
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed': return '#10b981';
      case 'running': return '#f59e0b';
      case 'failed': return '#ef4444';
      case 'cancelled': return '#6b7280';
      default: return '#8b5cf6';
    }
  };

  const COLORS = ['#667eea', '#764ba2', '#f093fb', '#f5576c', '#4facfe', '#00f2fe'];

  return (
    <div className="load-testing-dashboard">
      <div className="dashboard-header">
        <h2>Load Testing Dashboard</h2>
        <div className="view-tabs">
          {(['overview', 'runs', 'live', 'analytics'] as const).map(view => (
            <button
              key={view}
              className={`view-tab ${activeView === view ? 'active' : ''}`}
              onClick={() => setActiveView(view)}
              aria-label={`Switch to ${view} view`}
            >
              {view.charAt(0).toUpperCase() + view.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="error-banner" role="alert">
          {error}
          <button onClick={() => setError(null)} aria-label="Dismiss error">×</button>
        </div>
      )}

      {activeView === 'overview' && (
        <div className="overview-section">
          {summary && (
            <div className="summary-stats">
              <div className="stat-card">
                <h3>Total Tests</h3>
                <div className="stat-number">{summary.total_tests}</div>
              </div>
              <div className="stat-card">
                <h3>Success Rate</h3>
                <div className="stat-number">{(summary.avg_success_rate * 100).toFixed(1)}%</div>
              </div>
              <div className="stat-card">
                <h3>Avg Response Time</h3>
                <div className="stat-number">{summary.avg_response_time.toFixed(0)}ms</div>
              </div>
              <div className="stat-card">
                <h3>Avg Throughput</h3>
                <div className="stat-number">{summary.avg_throughput.toFixed(1)} req/s</div>
              </div>
            </div>
          )}

          {trends && (
            <div className="trends-section">
              <h3>Performance Trends (Last 30 Days)</h3>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={300}>
                  <LineChart data={formatTrendsData()}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="timestamp" />
                    <YAxis yAxisId="left" />
                    <YAxis yAxisId="right" orientation="right" />
                    <Tooltip />
                    <Legend />
                    <Line 
                      yAxisId="left" 
                      type="monotone" 
                      dataKey="responseTime" 
                      stroke="#667eea" 
                      name="Response Time (ms)"
                      strokeWidth={2}
                    />
                    <Line 
                      yAxisId="right" 
                      type="monotone" 
                      dataKey="throughput" 
                      stroke="#764ba2" 
                      name="Throughput (req/s)"
                      strokeWidth={2}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {summary?.recent_tests && (
            <div className="recent-tests">
              <h3>Recent Test Runs</h3>
              <div className="test-runs-grid">
                {summary.recent_tests.slice(0, 6).map(test => (
                  <div key={test.id} className="test-run-card" onClick={() => setSelectedTestRun(test)}>
                    <div className="test-header">
                      <h4>{test.name}</h4>
                      <div 
                        className="status-indicator"
                        style={{ backgroundColor: getStatusColor(test.status) }}
                        title={test.status}
                      />
                    </div>
                    <p>Users: {test.concurrent_users}</p>
                    <p>Duration: {test.duration_seconds}s</p>
                    <p>Success Rate: {((1 - test.error_rate) * 100).toFixed(1)}%</p>
                    <small>{new Date(test.created_at).toLocaleString()}</small>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {activeView === 'runs' && (
        <div className="runs-section">
          <div className="runs-header">
            <h3>Test Runs</h3>
            <button onClick={fetchLoadTestRuns} disabled={loading} className="refresh-btn">
              {loading ? '🔄 Loading...' : '🔄 Refresh'}
            </button>
          </div>

          <div className="runs-list">
            {loadTestRuns.map(run => (
              <div 
                key={run.id} 
                className={`run-item ${selectedTestRun?.id === run.id ? 'selected' : ''}`}
                onClick={() => setSelectedTestRun(run)}
              >
                <div className="run-header">
                  <h4>{run.name}</h4>
                  <span className={`status-badge ${run.status}`}>{run.status}</span>
                </div>
                <div className="run-details">
                  <span>Users: {run.concurrent_users}</span>
                  <span>RPS: {run.requests_per_second.toFixed(1)}</span>
                  <span>Avg RT: {run.avg_response_time.toFixed(0)}ms</span>
                  <span>Success: {((1 - run.error_rate) * 100).toFixed(1)}%</span>
                </div>
                <small>{new Date(run.created_at).toLocaleString()}</small>
              </div>
            ))}
          </div>

          {selectedTestRun && serviceMetrics.length > 0 && (
            <div className="service-metrics-section">
              <h3>Service Metrics - {selectedTestRun.name}</h3>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={formatServiceMetricsData()}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="service" />
                    <YAxis yAxisId="left" />
                    <YAxis yAxisId="right" orientation="right" />
                    <Tooltip />
                    <Legend />
                    <Bar yAxisId="left" dataKey="responseTime" fill="#667eea" name="Response Time (ms)" />
                    <Bar yAxisId="right" dataKey="throughput" fill="#764ba2" name="Throughput (req/s)" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      )}

      {activeView === 'live' && (
        <div className="live-section">
          <div className="live-header">
            <h3>Live Metrics</h3>
            <div className="live-controls">
              {!isConnectedToLive ? (
                <select
                  onChange={(e) => e.target.value && connectToLiveMetrics(e.target.value)}
                  defaultValue=""
                  className="test-select"
                >
                  <option value="">Select running test...</option>
                  {loadTestRuns.filter(run => run.status === 'running').map(run => (
                    <option key={run.id} value={run.id}>{run.name}</option>
                  ))}
                </select>
              ) : (
                <button onClick={disconnectFromLiveMetrics} className="disconnect-btn">
                  Disconnect
                </button>
              )}
              <div className={`connection-status ${isConnectedToLive ? 'connected' : 'disconnected'}`}>
                {isConnectedToLive ? '🟢 Connected' : '🔴 Disconnected'}
              </div>
            </div>
          </div>

          {liveMetrics ? (
            <div className="live-metrics">
              <div className="live-stats">
                <div className="live-stat-card">
                  <h4>Active Users</h4>
                  <div className="live-stat-number">{liveMetrics.current_metrics.active_users}</div>
                </div>
                <div className="live-stat-card">
                  <h4>Requests Completed</h4>
                  <div className="live-stat-number">{liveMetrics.current_metrics.requests_completed.toLocaleString()}</div>
                </div>
                <div className="live-stat-card">
                  <h4>Current RPS</h4>
                  <div className="live-stat-number">{liveMetrics.current_metrics.current_rps.toFixed(1)}</div>
                </div>
                <div className="live-stat-card">
                  <h4>Avg Response Time</h4>
                  <div className="live-stat-number">{liveMetrics.current_metrics.avg_response_time.toFixed(0)}ms</div>
                </div>
                <div className="live-stat-card">
                  <h4>Error Rate</h4>
                  <div className="live-stat-number">{(liveMetrics.current_metrics.error_rate * 100).toFixed(2)}%</div>
                </div>
              </div>
              <div className="live-status">
                <p>Test Status: <span className={`status ${liveMetrics.status}`}>{liveMetrics.status}</span></p>
                <p>Last Update: {new Date(liveMetrics.timestamp).toLocaleTimeString()}</p>
              </div>
            </div>
          ) : (
            <div className="no-live-data">
              <p>No live metrics available. Connect to a running test to see real-time data.</p>
            </div>
          )}
        </div>
      )}

      {activeView === 'analytics' && (
        <div className="analytics-section">
          <h3>Performance Analytics</h3>
          
          {serviceMetrics.length > 0 && (
            <div className="service-comparison">
              <h4>Service Performance Comparison</h4>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={formatServiceMetricsData()}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ service, responseTime }) => `${service}: ${responseTime.toFixed(0)}ms`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="responseTime"
                    >
                      {formatServiceMetricsData().map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {trends && trends.trend_indicators && (
            <div className="trend-indicators">
              <h4>Performance Trends</h4>
              <div className="indicators-grid">
                <div className="indicator-card">
                  <h5>Response Time Trend</h5>
                  <div className={`trend-value ${trends.trend_indicators.response_time_trend}`}>
                    {trends.trend_indicators.response_time_trend === 'improving' ? '📈' : '📉'}
                    {trends.trend_indicators.response_time_trend}
                  </div>
                  <small>{trends.trend_indicators.response_time_change_pct.toFixed(1)}% change</small>
                </div>
                <div className="indicator-card">
                  <h5>Throughput Trend</h5>
                  <div className={`trend-value ${trends.trend_indicators.throughput_trend}`}>
                    {trends.trend_indicators.throughput_trend === 'improving' ? '📈' : '📉'}
                    {trends.trend_indicators.throughput_trend}
                  </div>
                  <small>{trends.trend_indicators.throughput_change_pct.toFixed(1)}% change</small>
                </div>
              </div>
            </div>
          )}

          {trends && (
            <div className="error-rate-trends">
              <h4>Error Rate Trends</h4>
              <div className="chart-container">
                <ResponsiveContainer width="100%" height={250}>
                  <LineChart data={formatTrendsData()}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="timestamp" />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey="errorRate"
                      stroke="#ef4444"
                      name="Error Rate (%)"
                      strokeWidth={2}
                    />
                    <Line
                      type="monotone"
                      dataKey="successRate"
                      stroke="#10b981"
                      name="Success Rate (%)"
                      strokeWidth={2}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      )}

      {loading && (
        <div className="loading-overlay">
          <div className="loading-spinner">Loading...</div>
        </div>
      )}
    </div>
  );
};

export default LoadTestingDashboard;