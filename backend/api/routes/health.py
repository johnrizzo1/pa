"""
Health check and diagnostics endpoints for the memory service.
"""
import time
from datetime import datetime, timedelta
from typing import Dict, Any

import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import get_db, check_db_health
from backend.core.cache import cache_service
from backend.memory.vector_service import vector_search_service
from backend.memory.service import memory_service

logger = structlog.get_logger(__name__)
router = APIRouter()

# Track service start time for uptime calculation
_service_start_time = time.time()


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    Basic health check endpoint to verify service status and ChromaDB connections.
    Used for service monitoring and load balancer health checks.
    """
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "memory-service",
        "version": "0.1.0",
        "port": 8080
    }
    
    # Quick checks for critical dependencies
    checks = {}
    overall_healthy = True
    
    # Check database connectivity
    try:
        db_healthy = await check_db_health()
        checks["database"] = {
            "status": "healthy" if db_healthy else "unhealthy",
            "message": "PostgreSQL connection successful" if db_healthy else "PostgreSQL connection failed"
        }
        if not db_healthy:
            overall_healthy = False
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        checks["database"] = {
            "status": "unhealthy",
            "message": f"Database error: {str(e)}"
        }
        overall_healthy = False
    
    # Check ChromaDB connectivity
    try:
        vector_stats = await vector_search_service.get_memory_embedding_stats()
        chromadb_healthy = vector_stats.get("status") == "available"
        checks["chromadb"] = {
            "status": "healthy" if chromadb_healthy else "unhealthy",
            "message": "ChromaDB connection successful" if chromadb_healthy else f"ChromaDB error: {vector_stats.get('error', 'Unknown error')}"
        }
        if not chromadb_healthy:
            overall_healthy = False
    except Exception as e:
        logger.error("ChromaDB health check failed", error=str(e))
        checks["chromadb"] = {
            "status": "unhealthy",
            "message": f"ChromaDB error: {str(e)}"
        }
        overall_healthy = False
    
    # Check Redis cache
    try:
        cache_stats = await cache_service.get_stats()
        redis_healthy = cache_stats.get("redis_available", False)
        checks["redis"] = {
            "status": "healthy" if redis_healthy else "degraded",
            "message": "Redis connection successful" if redis_healthy else "Redis unavailable, using in-memory cache"
        }
        # Redis is not critical, so don't mark overall as unhealthy
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        checks["redis"] = {
            "status": "degraded",
            "message": f"Redis error: {str(e)}, using in-memory cache"
        }
    
    health_status["checks"] = checks
    health_status["status"] = "healthy" if overall_healthy else "unhealthy"
    
    logger.info("Health check completed", 
                status=health_status["status"], 
                checks_count=len(checks))
    
    return health_status


@router.get("/stats")
async def get_diagnostics_stats() -> Dict[str, Any]:
    """
    Detailed diagnostics endpoint providing metrics like number of embeddings,
    query latency, and uptime for debugging and performance optimization.
    """
    try:
        # Calculate uptime
        uptime_seconds = time.time() - _service_start_time
        uptime_timedelta = timedelta(seconds=uptime_seconds)
        
        # Get memory system statistics
        memory_stats = await memory_service.get_memory_stats()
        
        # Get cache statistics
        cache_stats = await cache_service.get_stats()
        
        # Get vector search statistics
        vector_stats = await vector_search_service.get_memory_embedding_stats()
        
        # Calculate some performance metrics
        total_memories = memory_stats.get("total_memories", 0)
        total_embeddings = vector_stats.get("total_embeddings", 0)
        
        # Estimate query latency (this would be better tracked with actual metrics)
        estimated_query_latency_ms = {
            "database_query": "< 50ms",
            "vector_search": "< 200ms",
            "cache_lookup": "< 5ms"
        }
        
        stats = {
            "timestamp": datetime.utcnow().isoformat(),
            "service": "memory-service",
            "uptime": {
                "seconds": int(uptime_seconds),
                "human_readable": str(uptime_timedelta).split('.')[0],  # Remove microseconds
                "started_at": datetime.fromtimestamp(_service_start_time).isoformat()
            },
            "memory_system": {
                "total_memories": total_memories,
                "total_collections": memory_stats.get("total_collections", 0),
                "memory_types": memory_stats.get("memory_types", {}),
                "embeddings_count": total_embeddings,
                "embeddings_sync_ratio": round(total_embeddings / max(total_memories, 1), 2)
            },
            "vector_search": {
                "status": vector_stats.get("status", "unknown"),
                "total_embeddings": total_embeddings,
                "collection_name": vector_stats.get("collection_name", "unknown"),
                "embedding_model": vector_stats.get("embedding_model", "unknown"),
                "embedding_dimension": vector_stats.get("embedding_dimension", 0)
            },
            "cache": {
                "redis_available": cache_stats.get("redis_available", False),
                "memory_cache_size": cache_stats.get("memory_cache_size", 0),
                "memory_cache_max_size": cache_stats.get("memory_cache_max_size", 0),
                "redis_used_memory": cache_stats.get("redis_used_memory", "unknown"),
                "redis_connected_clients": cache_stats.get("redis_connected_clients", 0)
            },
            "performance": {
                "estimated_query_latency": estimated_query_latency_ms,
                "cache_hit_ratio": "Not tracked",  # Could be implemented with metrics
                "average_embedding_time": "~100ms"  # Estimated based on model
            },
            "database": {
                "connection_pool": "Available",
                "async_sessions": "Active"
            }
        }
        
        logger.info("Diagnostics stats retrieved", 
                   total_memories=total_memories,
                   total_embeddings=total_embeddings,
                   uptime_seconds=int(uptime_seconds))
        
        return stats
        
    except Exception as e:
        logger.error("Error retrieving diagnostics stats", error=str(e))
        raise HTTPException(status_code=500, detail=f"Failed to retrieve diagnostics stats: {str(e)}")


@router.get("/health/detailed")
async def detailed_health_check(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Detailed health check with comprehensive service dependencies."""
    health_status = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "memory-service",
        "version": "0.1.0",
        "uptime_seconds": int(time.time() - _service_start_time),
        "checks": {}
    }
    
    overall_healthy = True
    
    # Check database connectivity with detailed info
    try:
        db_healthy = await check_db_health()
        health_status["checks"]["database"] = {
            "status": "healthy" if db_healthy else "unhealthy",
            "message": "PostgreSQL connection successful" if db_healthy else "PostgreSQL connection failed",
            "type": "PostgreSQL",
            "critical": True
        }
        if not db_healthy:
            overall_healthy = False
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "message": f"Database error: {str(e)}",
            "type": "PostgreSQL",
            "critical": True
        }
        overall_healthy = False
    
    # Check ChromaDB with detailed info
    try:
        vector_stats = await vector_search_service.get_memory_embedding_stats()
        chromadb_healthy = vector_stats.get("status") == "available"
        health_status["checks"]["chromadb"] = {
            "status": "healthy" if chromadb_healthy else "unhealthy",
            "message": "ChromaDB connection successful" if chromadb_healthy else f"ChromaDB error: {vector_stats.get('error', 'Unknown error')}",
            "type": "ChromaDB Vector Database",
            "critical": True,
            "details": {
                "total_embeddings": vector_stats.get("total_embeddings", 0),
                "collection_name": vector_stats.get("collection_name", "unknown"),
                "embedding_model": vector_stats.get("embedding_model", "unknown")
            }
        }
        if not chromadb_healthy:
            overall_healthy = False
    except Exception as e:
        logger.error("ChromaDB health check failed", error=str(e))
        health_status["checks"]["chromadb"] = {
            "status": "unhealthy",
            "message": f"ChromaDB error: {str(e)}",
            "type": "ChromaDB Vector Database",
            "critical": True
        }
        overall_healthy = False
    
    # Check Redis cache with detailed info
    try:
        cache_stats = await cache_service.get_stats()
        redis_healthy = cache_stats.get("redis_available", False)
        health_status["checks"]["redis"] = {
            "status": "healthy" if redis_healthy else "degraded",
            "message": "Redis connection successful" if redis_healthy else "Redis unavailable, using in-memory cache",
            "type": "Redis Cache",
            "critical": False,
            "details": {
                "memory_cache_size": cache_stats.get("memory_cache_size", 0),
                "redis_used_memory": cache_stats.get("redis_used_memory", "unknown"),
                "redis_connected_clients": cache_stats.get("redis_connected_clients", 0)
            }
        }
    except Exception as e:
        logger.error("Redis health check failed", error=str(e))
        health_status["checks"]["redis"] = {
            "status": "degraded",
            "message": f"Redis error: {str(e)}, using in-memory cache",
            "type": "Redis Cache",
            "critical": False
        }
    
    # Check memory service functionality
    try:
        memory_stats = await memory_service.get_memory_stats()
        health_status["checks"]["memory_service"] = {
            "status": "healthy",
            "message": "Memory service operational",
            "type": "Memory Service",
            "critical": True,
            "details": {
                "total_memories": memory_stats.get("total_memories", 0),
                "total_collections": memory_stats.get("total_collections", 0),
                "memory_types": memory_stats.get("memory_types", {})
            }
        }
    except Exception as e:
        logger.error("Memory service health check failed", error=str(e))
        health_status["checks"]["memory_service"] = {
            "status": "unhealthy",
            "message": f"Memory service error: {str(e)}",
            "type": "Memory Service",
            "critical": True
        }
        overall_healthy = False
    
    health_status["status"] = "healthy" if overall_healthy else "unhealthy"
    
    # Count check results
    healthy_checks = sum(1 for check in health_status["checks"].values() if check["status"] == "healthy")
    total_checks = len(health_status["checks"])
    health_status["summary"] = {
        "healthy_checks": healthy_checks,
        "total_checks": total_checks,
        "health_percentage": round((healthy_checks / total_checks) * 100, 1) if total_checks > 0 else 0
    }
    
    logger.info("Detailed health check completed", 
                status=health_status["status"],
                healthy_checks=healthy_checks,
                total_checks=total_checks)
    
    return health_status


@router.get("/ready")
async def readiness_check() -> Dict[str, Any]:
    """Readiness check for Kubernetes/container orchestration."""
    return {
        "status": "ready",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "memory-service"
    }


@router.get("/live")
async def liveness_check() -> Dict[str, Any]:
    """Liveness check for Kubernetes/container orchestration."""
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "memory-service"
    }