"""
Redis caching service for the AI Assistant.
"""

import json
import logging
from typing import Any, Optional, Dict, List
from datetime import timedelta

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from backend.core.config import settings

logger = logging.getLogger(__name__)


class CacheService:
    """Redis-based caching service with fallback to in-memory cache."""
    
    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
        self.logger = logger
        self._memory_cache: Dict[str, Any] = {}
        self._cache_max_size = 1000
        self._redis_available = False
        
    async def initialize(self):
        """Initialize the cache service."""
        if not REDIS_AVAILABLE:
            self.logger.warning("Redis not available, using in-memory cache only")
            return
            
        try:
            self.redis_client = redis.from_url(
                settings.REDIS_URL,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            
            # Test connection
            await self.redis_client.ping()
            self._redis_available = True
            self.logger.info("Redis cache initialized successfully")
            
        except Exception as e:
            self.logger.warning(f"Failed to connect to Redis: {e}. Using in-memory cache.")
            self.redis_client = None
            self._redis_available = False
    
    async def get(self, key: str) -> Optional[Any]:
        """Get a value from cache."""
        try:
            if self._redis_available and self.redis_client:
                value = await self.redis_client.get(key)
                if value:
                    return json.loads(value)
            
            # Fallback to memory cache
            return self._memory_cache.get(key)
            
        except Exception as e:
            self.logger.error(f"Error getting cache key {key}: {e}")
            return self._memory_cache.get(key)
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire: Optional[timedelta] = None
    ) -> bool:
        """Set a value in cache."""
        try:
            serialized_value = json.dumps(value, default=str)
            
            if self._redis_available and self.redis_client:
                if expire:
                    await self.redis_client.setex(
                        key, 
                        int(expire.total_seconds()), 
                        serialized_value
                    )
                else:
                    await self.redis_client.set(key, serialized_value)
            
            # Also store in memory cache
            if len(self._memory_cache) >= self._cache_max_size:
                # Remove oldest entry
                oldest_key = next(iter(self._memory_cache))
                del self._memory_cache[oldest_key]
            
            self._memory_cache[key] = value
            return True
            
        except Exception as e:
            self.logger.error(f"Error setting cache key {key}: {e}")
            # Fallback to memory cache only
            if len(self._memory_cache) >= self._cache_max_size:
                oldest_key = next(iter(self._memory_cache))
                del self._memory_cache[oldest_key]
            self._memory_cache[key] = value
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete a value from cache."""
        try:
            deleted = False
            
            if self._redis_available and self.redis_client:
                result = await self.redis_client.delete(key)
                deleted = result > 0
            
            # Also remove from memory cache
            if key in self._memory_cache:
                del self._memory_cache[key]
                deleted = True
            
            return deleted
            
        except Exception as e:
            self.logger.error(f"Error deleting cache key {key}: {e}")
            if key in self._memory_cache:
                del self._memory_cache[key]
                return True
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if a key exists in cache."""
        try:
            if self._redis_available and self.redis_client:
                return await self.redis_client.exists(key) > 0
            
            return key in self._memory_cache
            
        except Exception as e:
            self.logger.error(f"Error checking cache key {key}: {e}")
            return key in self._memory_cache
    
    async def clear(self) -> bool:
        """Clear all cache entries."""
        try:
            if self._redis_available and self.redis_client:
                await self.redis_client.flushdb()
            
            self._memory_cache.clear()
            return True
            
        except Exception as e:
            self.logger.error(f"Error clearing cache: {e}")
            self._memory_cache.clear()
            return False
    
    async def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """Get multiple values from cache."""
        result = {}
        
        try:
            if self._redis_available and self.redis_client:
                values = await self.redis_client.mget(keys)
                for key, value in zip(keys, values):
                    if value:
                        result[key] = json.loads(value)
            
            # Fill in missing values from memory cache
            for key in keys:
                if key not in result and key in self._memory_cache:
                    result[key] = self._memory_cache[key]
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error getting multiple cache keys: {e}")
            # Fallback to memory cache
            for key in keys:
                if key in self._memory_cache:
                    result[key] = self._memory_cache[key]
            return result
    
    async def set_many(
        self, 
        mapping: Dict[str, Any], 
        expire: Optional[timedelta] = None
    ) -> bool:
        """Set multiple values in cache."""
        try:
            if self._redis_available and self.redis_client:
                # Serialize all values
                serialized_mapping = {
                    key: json.dumps(value, default=str) 
                    for key, value in mapping.items()
                }
                
                await self.redis_client.mset(serialized_mapping)
                
                # Set expiration if specified
                if expire:
                    expire_seconds = int(expire.total_seconds())
                    for key in mapping.keys():
                        await self.redis_client.expire(key, expire_seconds)
            
            # Also store in memory cache
            for key, value in mapping.items():
                if len(self._memory_cache) >= self._cache_max_size:
                    oldest_key = next(iter(self._memory_cache))
                    del self._memory_cache[oldest_key]
                self._memory_cache[key] = value
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error setting multiple cache keys: {e}")
            # Fallback to memory cache
            for key, value in mapping.items():
                if len(self._memory_cache) >= self._cache_max_size:
                    oldest_key = next(iter(self._memory_cache))
                    del self._memory_cache[oldest_key]
                self._memory_cache[key] = value
            return False
    
    async def increment(self, key: str, amount: int = 1) -> int:
        """Increment a numeric value in cache."""
        try:
            if self._redis_available and self.redis_client:
                return await self.redis_client.incrby(key, amount)
            
            # Fallback to memory cache
            current = self._memory_cache.get(key, 0)
            new_value = current + amount
            self._memory_cache[key] = new_value
            return new_value
            
        except Exception as e:
            self.logger.error(f"Error incrementing cache key {key}: {e}")
            current = self._memory_cache.get(key, 0)
            new_value = current + amount
            self._memory_cache[key] = new_value
            return new_value
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = {
            "redis_available": self._redis_available,
            "memory_cache_size": len(self._memory_cache),
            "memory_cache_max_size": self._cache_max_size
        }
        
        if self._redis_available and self.redis_client:
            try:
                info = await self.redis_client.info()
                stats.update({
                    "redis_used_memory": info.get("used_memory_human", "unknown"),
                    "redis_connected_clients": info.get("connected_clients", 0),
                    "redis_total_commands_processed": info.get("total_commands_processed", 0)
                })
            except Exception as e:
                self.logger.error(f"Error getting Redis stats: {e}")
        
        return stats
    
    async def close(self):
        """Close the cache service."""
        if self.redis_client:
            await self.redis_client.close()
        self._memory_cache.clear()


# Global cache service instance
cache_service = CacheService()


async def get_cache_service() -> CacheService:
    """Dependency to get the cache service."""
    return cache_service