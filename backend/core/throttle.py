"""
Resource throttling utilities for the AI Assistant.
Provides mechanisms to limit resource usage during high-load operations.
"""

import asyncio
import logging
import time
from typing import Dict, Any, Optional, Callable, Awaitable, TypeVar, List
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

T = TypeVar('T')

class ResourceThrottler:
    """
    Resource throttling service to manage system load.
    Provides rate limiting, concurrency control, and adaptive throttling.
    """
    
    def __init__(self):
        self.logger = logger
        
        # Rate limiting configuration
        self.rate_limits: Dict[str, Dict[str, Any]] = {
            "default": {
                "max_calls": 100,  # Max calls per time window
                "window_seconds": 60,  # Time window in seconds
                "calls": 0,  # Current call count
                "window_start": datetime.utcnow()  # Start of current window
            }
        }
        
        # Concurrency control
        self.semaphores: Dict[str, asyncio.Semaphore] = {
            "default": asyncio.Semaphore(10),  # Default max concurrent operations
            "db": asyncio.Semaphore(20),  # Database operations
            "vector": asyncio.Semaphore(5),  # Vector operations (more resource intensive)
            "cache": asyncio.Semaphore(50),  # Cache operations (less resource intensive)
        }
        
        # Adaptive throttling
        self.load_metrics: Dict[str, float] = {
            "cpu": 0.0,
            "memory": 0.0,
            "io": 0.0,
            "network": 0.0
        }
        self.last_load_check = datetime.utcnow()
        self.load_check_interval = timedelta(seconds=30)
        self.high_load_threshold = 0.8  # 80% load
        self.adaptive_throttling_enabled = True
        
        # Backpressure handling
        self.backpressure_queue: List[Dict[str, Any]] = []
        self.max_queue_size = 1000
        self.backpressure_worker_running = False
        
        # Performance metrics
        self.metrics: Dict[str, Any] = {
            "throttled_operations": 0,
            "total_operations": 0,
            "queue_overflows": 0,
            "high_load_events": 0,
            "operation_latencies": {}
        }
    
    async def rate_limit(self, operation: str = "default") -> bool:
        """
        Apply rate limiting to an operation.
        
        Args:
            operation: The operation type to rate limit
            
        Returns:
            True if operation is allowed, False if throttled
        """
        # Use default if operation not configured
        if operation not in self.rate_limits:
            operation = "default"
        
        limit_config = self.rate_limits[operation]
        now = datetime.utcnow()
        
        # Reset window if needed
        if (now - limit_config["window_start"]).total_seconds() > limit_config["window_seconds"]:
            limit_config["calls"] = 0
            limit_config["window_start"] = now
        
        # Check if limit reached
        if limit_config["calls"] >= limit_config["max_calls"]:
            self.metrics["throttled_operations"] += 1
            return False
        
        # Increment call count
        limit_config["calls"] += 1
        self.metrics["total_operations"] += 1
        return True
    
    async def with_concurrency_limit(
        self, 
        resource_type: str, 
        func: Callable[..., Awaitable[T]], 
        *args, 
        **kwargs
    ) -> T:
        """
        Execute a function with concurrency limiting.
        
        Args:
            resource_type: Type of resource to limit ("db", "vector", "cache", etc.)
            func: Async function to execute
            *args, **kwargs: Arguments to pass to the function
            
        Returns:
            Result of the function
        """
        # Use default if resource type not configured
        if resource_type not in self.semaphores:
            resource_type = "default"
        
        semaphore = self.semaphores[resource_type]
        start_time = time.time()
        
        # Check if we need to update load metrics
        await self._check_update_load_metrics()
        
        # Apply adaptive throttling if enabled and under high load
        if self.adaptive_throttling_enabled and self._is_high_load():
            # Reduce concurrency temporarily
            adjusted_semaphore = asyncio.Semaphore(max(1, semaphore._value // 2))
            async with adjusted_semaphore:
                result = await func(*args, **kwargs)
        else:
            # Normal operation
            async with semaphore:
                result = await func(*args, **kwargs)
        
        # Record latency
        duration = time.time() - start_time
        if resource_type not in self.metrics["operation_latencies"]:
            self.metrics["operation_latencies"][resource_type] = []
        
        # Keep only last 100 latencies
        latencies = self.metrics["operation_latencies"][resource_type]
        latencies.append(duration)
        if len(latencies) > 100:
            latencies.pop(0)
        
        return result
    
    async def add_to_backpressure_queue(
        self, 
        func: Callable[..., Awaitable[T]], 
        *args, 
        priority: int = 5,
        **kwargs
    ) -> Optional[str]:
        """
        Add an operation to the backpressure queue when system is under high load.
        
        Args:
            func: Async function to execute
            *args: Arguments to pass to the function
            priority: Priority level (1-10, higher is more important)
            **kwargs: Keyword arguments to pass to the function
            
        Returns:
            Task ID if queued, None if queue is full
        """
        if len(self.backpressure_queue) >= self.max_queue_size:
            self.metrics["queue_overflows"] += 1
            return None
        
        task_id = f"task_{time.time()}_{len(self.backpressure_queue)}"
        
        self.backpressure_queue.append({
            "id": task_id,
            "func": func,
            "args": args,
            "kwargs": kwargs,
            "priority": priority,
            "added_at": datetime.utcnow()
        })
        
        # Sort queue by priority (higher first) and then by age (older first)
        self.backpressure_queue.sort(
            key=lambda x: (-x["priority"], x["added_at"])
        )
        
        # Start worker if not running
        if not self.backpressure_worker_running:
            asyncio.create_task(self._backpressure_worker())
        
        return task_id
    
    async def _backpressure_worker(self):
        """Worker to process backpressure queue when system load allows."""
        self.backpressure_worker_running = True
        
        try:
            while self.backpressure_queue:
                # Check system load
                await self._check_update_load_metrics()
                
                # Only process queue when load is acceptable
                if not self._is_high_load():
                    # Get next task
                    task = self.backpressure_queue.pop(0)
                    
                    try:
                        # Execute task
                        await task["func"](*task["args"], **task["kwargs"])
                    except Exception as e:
                        self.logger.error(f"Error executing queued task {task['id']}: {e}")
                
                # Wait before checking again
                await asyncio.sleep(1)
        finally:
            self.backpressure_worker_running = False
    
    async def _check_update_load_metrics(self):
        """Check and update system load metrics if needed."""
        now = datetime.utcnow()
        if now - self.last_load_check < self.load_check_interval:
            return
        
        self.last_load_check = now
        
        try:
            # In a real implementation, this would use psutil or similar
            # to get actual system metrics. For now, we'll simulate.
            import random
            
            # Simulate load metrics (replace with actual measurements)
            self.load_metrics = {
                "cpu": random.uniform(0.3, 0.9),
                "memory": random.uniform(0.4, 0.8),
                "io": random.uniform(0.2, 0.7),
                "network": random.uniform(0.1, 0.6)
            }
            
            # Log high load events
            if self._is_high_load():
                self.metrics["high_load_events"] += 1
                self.logger.warning(f"High system load detected: {self.load_metrics}")
                
        except Exception as e:
            self.logger.error(f"Error updating load metrics: {e}")
    
    def _is_high_load(self) -> bool:
        """Check if system is under high load."""
        return any(load >= self.high_load_threshold for load in self.load_metrics.values())
    
    def configure_rate_limit(self, operation: str, max_calls: int, window_seconds: int):
        """Configure rate limiting for an operation."""
        self.rate_limits[operation] = {
            "max_calls": max_calls,
            "window_seconds": window_seconds,
            "calls": 0,
            "window_start": datetime.utcnow()
        }
    
    def configure_concurrency_limit(self, resource_type: str, max_concurrent: int):
        """Configure concurrency limit for a resource type."""
        self.semaphores[resource_type] = asyncio.Semaphore(max_concurrent)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current throttling metrics."""
        metrics = self.metrics.copy()
        
        # Add average latencies
        avg_latencies = {}
        for resource_type, latencies in self.metrics["operation_latencies"].items():
            if latencies:
                avg_latencies[resource_type] = sum(latencies) / len(latencies)
            else:
                avg_latencies[resource_type] = 0
        
        metrics["avg_latencies"] = avg_latencies
        metrics["current_load"] = self.load_metrics
        metrics["queue_length"] = len(self.backpressure_queue)
        
        return metrics


# Global throttler instance
throttler = ResourceThrottler()


async def get_throttler() -> ResourceThrottler:
    """Dependency to get the throttler service."""
    return throttler