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
        self._memory_cache_lru: List[str] = []  # LRU tracking list
        self._cache_max_size = 1000
        self._redis_available = False
        self._cache_stats = {
            "hits": 0,
            "misses": 0,
            "redis_hits": 0,
            "memory_hits": 0,
            "sets": 0,
            "deletes": 0,
            "errors": 0
        }
        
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
            # Try memory cache first for faster access
            if key in self._memory_cache:
                # Update LRU status
                self._update_lru(key)
                self._cache_stats["hits"] += 1
                self._cache_stats["memory_hits"] += 1
                return self._memory_cache[key]
                
            # Try Redis if available
            if self._redis_available and self.redis_client:
                value = await self.redis_client.get(key)
                if value:
                    # Store in memory cache for faster future access
                    try:
                        parsed_value = json.loads(value)
                        self._add_to_memory_cache(key, parsed_value)
                        self._cache_stats["hits"] += 1
                        self._cache_stats["redis_hits"] += 1
                        return parsed_value
                    except json.JSONDecodeError:
                        self.logger.warning(f"Failed to decode JSON for key {key}")
                        self._cache_stats["errors"] += 1
            
            self._cache_stats["misses"] += 1
            return None
            
        except Exception as e:
            self.logger.error(f"Error getting cache key {key}: {e}")
            self._cache_stats["errors"] += 1
            # Last resort fallback to memory cache
            return self._memory_cache.get(key)
    
    async def set(
        self,
        key: str,
        value: Any,
        expire: Optional[timedelta] = None,
        compress: bool = False
    ) -> bool:
        """
        Set a value in cache.
        
        Args:
            key: Cache key
            value: Value to store
            expire: Optional expiration time
            compress: Whether to compress large values (>10KB)
        """
        try:
            self._cache_stats["sets"] += 1
            
            # Serialize the value
            try:
                serialized_value = json.dumps(value, default=str)
                
                # Compress large values if requested
                if compress and len(serialized_value) > 10240:  # 10KB
                    import zlib
                    serialized_value = zlib.compress(serialized_value.encode('utf-8'))
                    # Add compression marker
                    serialized_value = b'__compressed__:' + serialized_value
                    is_compressed = True
                else:
                    is_compressed = False
            except Exception as e:
                self.logger.error(f"Error serializing value for key {key}: {e}")
                self._cache_stats["errors"] += 1
                return False
            
            # Store in Redis if available
            redis_success = False
            if self._redis_available and self.redis_client:
                try:
                    if expire:
                        if is_compressed:
                            await self.redis_client.setex(
                                key,
                                int(expire.total_seconds()),
                                serialized_value
                            )
                        else:
                            await self.redis_client.setex(
                                key,
                                int(expire.total_seconds()),
                                serialized_value
                            )
                    else:
                        if is_compressed:
                            await self.redis_client.set(key, serialized_value)
                        else:
                            await self.redis_client.set(key, serialized_value)
                    redis_success = True
                except Exception as e:
                    self.logger.error(f"Error setting Redis cache for key {key}: {e}")
                    self._cache_stats["errors"] += 1
            
            # Also store in memory cache (uncompressed value)
            self._add_to_memory_cache(key, value)
            
            return redis_success or True
            
        except Exception as e:
            self.logger.error(f"Error setting cache key {key}: {e}")
            self._cache_stats["errors"] += 1
            # Fallback to memory cache only
            self._add_to_memory_cache(key, value)
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete a value from cache."""
        try:
            self._cache_stats["deletes"] += 1
            deleted = False
            
            if self._redis_available and self.redis_client:
                try:
                    result = await self.redis_client.delete(key)
                    deleted = result > 0
                except Exception as e:
                    self.logger.error(f"Error deleting from Redis cache for key {key}: {e}")
                    self._cache_stats["errors"] += 1
            
            # Also remove from memory cache
            if key in self._memory_cache:
                del self._memory_cache[key]
                if key in self._memory_cache_lru:
                    self._memory_cache_lru.remove(key)
                deleted = True
            
            return deleted
            
        except Exception as e:
            self.logger.error(f"Error deleting cache key {key}: {e}")
            self._cache_stats["errors"] += 1
            # Last resort cleanup
            if key in self._memory_cache:
                del self._memory_cache[key]
                if key in self._memory_cache_lru:
                    self._memory_cache_lru.remove(key)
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
            "memory_cache_max_size": self._cache_max_size,
            "hit_rate": self._calculate_hit_rate(),
            "cache_stats": self._cache_stats.copy()
        }
        
        if self._redis_available and self.redis_client:
            try:
                info = await self.redis_client.info()
                stats.update({
                    "redis_used_memory": info.get("used_memory_human", "unknown"),
                    "redis_connected_clients": info.get("connected_clients", 0),
                    "redis_total_commands_processed": info.get("total_commands_processed", 0),
                    "redis_hit_rate": info.get("keyspace_hits", 0) /
                                     (info.get("keyspace_hits", 0) + info.get("keyspace_misses", 1))
                                     if info.get("keyspace_hits", 0) > 0 else 0
                })
            except Exception as e:
                self.logger.error(f"Error getting Redis stats: {e}")
                self._cache_stats["errors"] += 1
        
        return stats
    
    async def close(self):
        """Close the cache service."""
        if self.redis_client:
            await self.redis_client.close()
        self._memory_cache.clear()


    def _add_to_memory_cache(self, key: str, value: Any) -> None:
        """Add a value to the memory cache with LRU tracking."""
        # Check if key already exists
        if key in self._memory_cache:
            # Update existing key's position in LRU
            self._update_lru(key)
            self._memory_cache[key] = value
            return
            
        # Check if we need to evict
        if len(self._memory_cache) >= self._cache_max_size:
            # Remove least recently used item
            if self._memory_cache_lru:
                lru_key = self._memory_cache_lru.pop(0)
                if lru_key in self._memory_cache:
                    del self._memory_cache[lru_key]
        
        # Add new item
        self._memory_cache[key] = value
        self._memory_cache_lru.append(key)
    
    def _update_lru(self, key: str) -> None:
        """Update the LRU status of a key."""
        if key in self._memory_cache_lru:
            # Move to end (most recently used)
            self._memory_cache_lru.remove(key)
        self._memory_cache_lru.append(key)
    
    def _calculate_hit_rate(self) -> float:
        """Calculate the cache hit rate."""
        total = self._cache_stats["hits"] + self._cache_stats["misses"]
        if total == 0:
            return 0.0
        return self._cache_stats["hits"] / total
    
    async def prefetch_keys(self, keys: List[str]) -> None:
        """
        Prefetch multiple keys from Redis into memory cache.
        Useful for preparing for high-volume operations.
        """
        if not self._redis_available or not self.redis_client or not keys:
            return
            
        try:
            # Get multiple values from Redis
            values = await self.redis_client.mget(keys)
            
            # Add valid values to memory cache
            for key, value in zip(keys, values):
                if value is not None:
                    try:
                        parsed_value = json.loads(value)
                        self._add_to_memory_cache(key, parsed_value)
                    except json.JSONDecodeError:
                        continue
        except Exception as e:
            self.logger.error(f"Error prefetching keys: {e}")
            self._cache_stats["errors"] += 1
    
    async def close(self):
        """Close the cache service."""
        if self.redis_client:
            await self.redis_client.close()
        self._memory_cache.clear()
        self._memory_cache_lru.clear()


# Global cache service instance
cache_service = CacheService()


async def get_cache_service() -> CacheService:
    """Dependency to get the cache service."""
    return cache_service