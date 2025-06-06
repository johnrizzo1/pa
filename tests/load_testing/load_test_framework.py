"""
Comprehensive Load Testing Framework for Multi-Service Architecture

This framework tests the scalability and stability of:
- Memory Service (8080): Semantic search, memory operations
- Agents Service (8081): Agent registration, task management
- MCP Service (8082): Tool execution, workflow operations

Requirements:
- Simulate 100-500 concurrent requests
- Mix of read, write, and compute-intensive operations
- Collect metrics: response time, throughput, error rates
- Identify bottlenecks and optimization opportunities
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


@dataclass
class RequestMetrics:
    """Metrics for individual requests."""
    service: str
    endpoint: str
    method: str
    status_code: int
    response_time_ms: float
    timestamp: datetime
    error: Optional[str] = None
    payload_size: int = 0
    response_size: int = 0


@dataclass
class LoadTestConfig:
    """Configuration for load testing."""
    concurrent_users: int = 100
    test_duration_seconds: int = 300  # 5 minutes
    ramp_up_seconds: int = 30
    memory_service_url: str = "http://localhost:8080"
    agents_service_url: str = "http://localhost:8081"
    mcp_service_url: str = "http://localhost:8082"
    request_timeout: float = 30.0
    
    # Operation weights (percentages)
    memory_operations_weight: float = 40.0
    agent_operations_weight: float = 35.0
    mcp_operations_weight: float = 25.0
    
    # Read/Write ratios
    read_write_ratio: float = 0.7  # 70% reads, 30% writes


@dataclass
class LoadTestResults:
    """Aggregated load test results."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_duration_seconds: float = 0.0
    
    # Response time metrics (ms)
    avg_response_time: float = 0.0
    min_response_time: float = 0.0
    max_response_time: float = 0.0
    p50_response_time: float = 0.0
    p95_response_time: float = 0.0
    p99_response_time: float = 0.0
    
    # Throughput metrics
    requests_per_second: float = 0.0
    
    # Error analysis
    error_rate: float = 0.0
    errors_by_service: Dict[str, int] = field(default_factory=dict)
    errors_by_status_code: Dict[int, int] = field(default_factory=dict)
    
    # Service-specific metrics
    service_metrics: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    
    # Raw metrics for detailed analysis
    raw_metrics: List[RequestMetrics] = field(default_factory=list)


class LoadTestFramework:
    """Main load testing framework."""
    
    def __init__(self, config: LoadTestConfig):
        self.config = config
        self.results = LoadTestResults()
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.active_users = 0
        self.metrics_lock = asyncio.Lock()
        
        # Sample data for testing
        self.sample_memories = [
            "Machine learning algorithms for data analysis",
            "Python programming best practices and patterns",
            "Database optimization techniques for PostgreSQL",
            "Microservices architecture design principles",
            "Vector embeddings and semantic search implementation",
            "API rate limiting and throttling strategies",
            "Distributed systems fault tolerance patterns",
            "Real-time data processing with streaming",
            "Container orchestration with Kubernetes",
            "Security best practices for web applications"
        ]
        
        self.sample_agent_capabilities = [
            ["data_analysis", "machine_learning"],
            ["web_development", "api_design"],
            ["database_management", "optimization"],
            ["system_administration", "monitoring"],
            ["security_analysis", "penetration_testing"]
        ]
    
    async def run_load_test(self) -> LoadTestResults:
        """Execute the complete load test."""
        logger.info("Starting load test", config=self.config.__dict__)
        
        self.start_time = datetime.utcnow()
        
        try:
            # Create semaphore to limit concurrent requests
            semaphore = asyncio.Semaphore(self.config.concurrent_users)
            
            # Create user tasks
            user_tasks = []
            for user_id in range(self.config.concurrent_users):
                task = asyncio.create_task(
                    self._simulate_user(user_id, semaphore)
                )
                user_tasks.append(task)
                
                # Ramp up gradually
                if self.config.ramp_up_seconds > 0:
                    delay = (self.config.ramp_up_seconds / self.config.concurrent_users) * user_id
                    await asyncio.sleep(delay)
            
            # Wait for test duration
            await asyncio.sleep(self.config.test_duration_seconds)
            
            # Cancel all user tasks
            for task in user_tasks:
                task.cancel()
            
            # Wait for tasks to complete
            await asyncio.gather(*user_tasks, return_exceptions=True)
            
        except Exception as e:
            logger.error("Load test execution failed", error=str(e))
            raise
        finally:
            self.end_time = datetime.utcnow()
            self._calculate_final_metrics()
        
        logger.info("Load test completed", 
                   total_requests=self.results.total_requests,
                   success_rate=f"{(1 - self.results.error_rate) * 100:.1f}%")
        
        return self.results
    
    async def _simulate_user(self, user_id: int, semaphore: asyncio.Semaphore):
        """Simulate a single user's behavior."""
        async with semaphore:
            self.active_users += 1
            logger.debug("User started", user_id=user_id)
            
            try:
                while True:
                    # Choose operation type based on weights
                    operation_type = self._choose_operation_type()
                    
                    # Execute operation
                    if operation_type == "memory":
                        await self._execute_memory_operation(user_id)
                    elif operation_type == "agent":
                        await self._execute_agent_operation(user_id)
                    elif operation_type == "mcp":
                        await self._execute_mcp_operation(user_id)
                    
                    # Random delay between requests (0.1 to 2 seconds)
                    await asyncio.sleep(random.uniform(0.1, 2.0))
                    
            except asyncio.CancelledError:
                logger.debug("User simulation cancelled", user_id=user_id)
            except Exception as e:
                logger.error("User simulation error", user_id=user_id, error=str(e))
            finally:
                self.active_users -= 1
    
    def _choose_operation_type(self) -> str:
        """Choose operation type based on configured weights."""
        rand = random.random() * 100
        
        if rand < self.config.memory_operations_weight:
            return "memory"
        elif rand < self.config.memory_operations_weight + self.config.agent_operations_weight:
            return "agent"
        else:
            return "mcp"
    
    async def _execute_memory_operation(self, user_id: int):
        """Execute memory service operations."""
        # Choose read vs write operation
        if random.random() < self.config.read_write_ratio:
            # Read operations
            operation = random.choice([
                self._memory_semantic_search,
                self._memory_search_memories
            ])
        else:
            # Write operations
            operation = random.choice([
                self._memory_create_entry,
                self._memory_create_collection
            ])
        
        await operation(user_id)
    
    async def _execute_agent_operation(self, user_id: int):
        """Execute agent service operations."""
        if random.random() < self.config.read_write_ratio:
            # Read operations
            operation = random.choice([
                self._agent_list_agents,
                self._agent_get_stats
            ])
        else:
            # Write operations
            operation = random.choice([
                self._agent_register,
                self._agent_heartbeat,
                self._agent_create_task
            ])
        
        await operation(user_id)
    
    async def _execute_mcp_operation(self, user_id: int):
        """Execute MCP service operations."""
        if random.random() < self.config.read_write_ratio:
            # Read operations
            operation = random.choice([
                self._mcp_list_servers,
                self._mcp_list_tools,
                self._mcp_get_stats
            ])
        else:
            # Write operations
            operation = random.choice([
                self._mcp_create_task,
                self._mcp_create_workflow
            ])
        
        await operation(user_id)
    
    async def _make_request(self, method: str, url: str, service: str, 
                          endpoint: str, **kwargs) -> RequestMetrics:
        """Make HTTP request and collect metrics."""
        start_time = time.time()
        timestamp = datetime.utcnow()
        
        payload_size = 0
        if 'json' in kwargs:
            payload_size = len(json.dumps(kwargs['json']).encode())
        
        try:
            timeout = httpx.Timeout(self.config.request_timeout)
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.request(method, url, **kwargs)
                
                response_time_ms = (time.time() - start_time) * 1000
                response_size = len(response.content) if response.content else 0
                
                metrics = RequestMetrics(
                    service=service,
                    endpoint=endpoint,
                    method=method,
                    status_code=response.status_code,
                    response_time_ms=response_time_ms,
                    timestamp=timestamp,
                    payload_size=payload_size,
                    response_size=response_size
                )
                
                if response.status_code >= 400:
                    metrics.error = f"HTTP {response.status_code}"
                
                await self._record_metrics(metrics)
                return metrics
                
        except Exception as e:
            response_time_ms = (time.time() - start_time) * 1000
            metrics = RequestMetrics(
                service=service,
                endpoint=endpoint,
                method=method,
                status_code=0,
                response_time_ms=response_time_ms,
                timestamp=timestamp,
                error=str(e),
                payload_size=payload_size
            )
            await self._record_metrics(metrics)
            return metrics
    
    async def _record_metrics(self, metrics: RequestMetrics):
        """Record metrics in thread-safe manner."""
        async with self.metrics_lock:
            self.results.raw_metrics.append(metrics)
            self.results.total_requests += 1
            
            if metrics.status_code == 0 or metrics.status_code >= 400:
                self.results.failed_requests += 1
                
                # Track errors by service
                if metrics.service not in self.results.errors_by_service:
                    self.results.errors_by_service[metrics.service] = 0
                self.results.errors_by_service[metrics.service] += 1
                
                # Track errors by status code
                if metrics.status_code not in self.results.errors_by_status_code:
                    self.results.errors_by_status_code[metrics.status_code] = 0
                self.results.errors_by_status_code[metrics.status_code] += 1
            else:
                self.results.successful_requests += 1
    
    # Memory Service Operations
    async def _memory_semantic_search(self, user_id: int):
        """Perform semantic search on memory service."""
        query = random.choice(self.sample_memories)
        url = f"{self.config.memory_service_url}/api/v1/memory/semantic-search"
        
        payload = {
            "query": query,
            "limit": random.randint(5, 20),
            "threshold": random.uniform(0.6, 0.9)
        }
        
        await self._make_request("POST", url, "memory", "semantic-search", json=payload)
    
    async def _memory_create_entry(self, user_id: int):
        """Create memory entry."""
        content = random.choice(self.sample_memories)
        url = f"{self.config.memory_service_url}/api/v1/memory/entries"
        
        payload = {
            "content": f"{content} - User {user_id} - {datetime.utcnow().isoformat()}",
            "memory_type": random.choice(["general", "technical", "personal"]),
            "importance_score": random.uniform(0.1, 1.0),
            "tags": random.sample(["ai", "ml", "python", "database", "api"], random.randint(1, 3))
        }
        
        await self._make_request("POST", url, "memory", "create-entry", json=payload)
    
    async def _memory_search_memories(self, user_id: int):
        """Search memories."""
        url = f"{self.config.memory_service_url}/api/v1/memory/search"
        
        payload = {
            "memory_type": random.choice(["general", "technical", "personal"]),
            "limit": random.randint(5, 20),
            "offset": random.randint(0, 5)
        }
        
        await self._make_request("POST", url, "memory", "search", json=payload)
    
    async def _memory_create_collection(self, user_id: int):
        """Create memory collection."""
        url = f"{self.config.memory_service_url}/api/v1/memory/collections"
        
        payload = {
            "name": f"Collection-{user_id}-{int(time.time())}",
            "description": f"Test collection created by user {user_id}",
            "metadata": {"created_by": f"load_test_user_{user_id}"}
        }
        
        await self._make_request("POST", url, "memory", "create-collection", json=payload)
    
    # Agent Service Operations
    async def _agent_list_agents(self, user_id: int):
        """List agents."""
        url = f"{self.config.agents_service_url}/api/v1/agents/"
        await self._make_request("GET", url, "agents", "list-agents")
    
    async def _agent_register(self, user_id: int):
        """Register a new agent."""
        url = f"{self.config.agents_service_url}/api/v1/agents/"
        
        capabilities = random.choice(self.sample_agent_capabilities)
        payload = {
            "name": f"LoadTestAgent-{user_id}-{int(time.time())}",
            "agent_type": random.choice(["WORKER", "COORDINATOR", "SPECIALIST"]),
            "capabilities": capabilities,
            "host": "localhost",
            "port": random.randint(9000, 9999),
            "description": f"Load test agent created by user {user_id}",
            "version": "1.0.0"
        }
        
        await self._make_request("POST", url, "agents", "register", json=payload)
    
    async def _agent_heartbeat(self, user_id: int):
        """Send agent heartbeat."""
        # First get list of agents to find one to send heartbeat for
        url = f"{self.config.agents_service_url}/api/v1/agents/"
        response = await self._make_request("GET", url, "agents", "list-agents")
        
        # For simplicity, just send a heartbeat request (even if no specific agent)
        heartbeat_url = f"{self.config.agents_service_url}/api/v1/agents/heartbeat"
        payload = {
            "agent_id": f"test-agent-{user_id}",
            "status": "ACTIVE",
            "timestamp": datetime.utcnow().isoformat()
        }
        
        await self._make_request("POST", heartbeat_url, "agents", "heartbeat", json=payload)
    
    async def _agent_create_task(self, user_id: int):
        """Create agent task."""
        url = f"{self.config.agents_service_url}/api/v1/agents/tasks"
        
        payload = {
            "task_type": random.choice(["data_processing", "analysis", "monitoring"]),
            "priority": random.choice(["LOW", "MEDIUM", "HIGH"]),
            "parameters": {
                "user_id": user_id,
                "created_at": datetime.utcnow().isoformat(),
                "test_data": random.choice(self.sample_memories)
            },
            "timeout_seconds": random.randint(30, 300)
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
    
    async def _mcp_get_stats(self, user_id: int):
        """Get MCP statistics."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/stats"
        await self._make_request("GET", url, "mcp", "get-stats")
    
    async def _mcp_create_task(self, user_id: int):
        """Create MCP task."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/tasks"
        
        payload = {
            "task_name": f"load_test_task_{user_id}_{int(time.time())}",
            "tool_name": random.choice(["file_operations", "data_processing", "analysis"]),
            "parameters": {
                "input_data": random.choice(self.sample_memories),
                "user_id": user_id,
                "timestamp": datetime.utcnow().isoformat()
            },
            "priority": random.choice(["low", "medium", "high"])
        }
        
        await self._make_request("POST", url, "mcp", "create-task", json=payload)
    
    async def _mcp_create_workflow(self, user_id: int):
        """Create MCP workflow."""
        url = f"{self.config.mcp_service_url}/api/v1/mcp/workflows"
        
        payload = {
            "workflow_name": f"load_test_workflow_{user_id}_{int(time.time())}",
            "steps": [
                {
                    "step_name": "data_input",
                    "tool_name": "file_operations",
                    "parameters": {"action": "read", "source": "test_data"}
                },
                {
                    "step_name": "process_data",
                    "tool_name": "data_processing",
                    "parameters": {"operation": "transform", "format": "json"}
                }
            ],
            "metadata": {
                "created_by": f"load_test_user_{user_id}",
                "test_run": True
            }
        }
        
        await self._make_request("POST", url, "mcp", "create-workflow", json=payload)
    
    def _calculate_final_metrics(self):
        """Calculate final aggregated metrics."""
        if not self.results.raw_metrics:
            return
        
        # Calculate duration
        if self.start_time and self.end_time:
            self.results.total_duration_seconds = (self.end_time - self.start_time).total_seconds()
        
        # Calculate error rate
        if self.results.total_requests > 0:
            self.results.error_rate = self.results.failed_requests / self.results.total_requests
        
        # Calculate response time metrics
        response_times = [m.response_time_ms for m in self.results.raw_metrics]
        if response_times:
            self.results.avg_response_time = statistics.mean(response_times)
            self.results.min_response_time = min(response_times)
            self.results.max_response_time = max(response_times)
            
            # Calculate percentiles
            sorted_times = sorted(response_times)
            n = len(sorted_times)
            self.results.p50_response_time = sorted_times[int(n * 0.5)]
            self.results.p95_response_time = sorted_times[int(n * 0.95)]
            self.results.p99_response_time = sorted_times[int(n * 0.99)]
        
        # Calculate throughput
        if self.results.total_duration_seconds > 0:
            self.results.requests_per_second = self.results.total_requests / self.results.total_duration_seconds
        
        # Calculate service-specific metrics
        service_stats = {}
        for service in ["memory", "agents", "mcp"]:
            service_metrics = [m for m in self.results.raw_metrics if m.service == service]
            if service_metrics:
                successful = len([m for m in service_metrics if m.status_code < 400 and m.status_code > 0])
                total = len(service_metrics)
                response_times = [m.response_time_ms for m in service_metrics]
                
                service_stats[service] = {
                    "total_requests": total,
                    "successful_requests": successful,
                    "error_rate": (total - successful) / total if total > 0 else 0,
                    "success_rate": successful / total if total > 0 else 0,
                    "avg_response_time": statistics.mean(response_times) if response_times else 0,
                    "min_response_time": min(response_times) if response_times else 0,
                    "max_response_time": max(response_times) if response_times else 0
                }
        
        self.results.service_metrics = service_stats