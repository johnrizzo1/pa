#!/usr/bin/env python3
"""
Benchmark script for measuring memory system performance.
This script tests various operations with and without optimizations.
"""

import asyncio
import json
import time
import uuid
import random
import statistics
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

import sys
import os

# Add parent directory to path to import backend modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.memory.service import memory_service
from backend.core.cache import cache_service
from backend.core.database import init_db


# Configuration
NUM_ENTRIES = 1000  # Number of test entries to create
BATCH_SIZE = 100    # Batch size for batch operations
NUM_QUERIES = 50    # Number of search queries to run
QUERY_COMPLEXITY = 3  # Number of conditions in each query


async def initialize():
    """Initialize services."""
    print("Initializing services...")
    await init_db()
    await cache_service.initialize()
    print("Services initialized.")


async def generate_test_data(count: int) -> List[Dict[str, Any]]:
    """Generate test data for benchmarking."""
    print(f"Generating {count} test entries...")
    
    memory_types = ["note", "conversation", "fact", "code", "reference"]
    tags_options = [
        ["important", "work"],
        ["personal", "reminder"],
        ["code", "python", "example"],
        ["meeting", "notes"],
        ["research", "paper"],
        ["todo", "urgent"],
        ["documentation", "reference"],
    ]
    
    test_data = []
    for i in range(count):
        memory_type = random.choice(memory_types)
        tags = random.choice(tags_options)
        importance = round(random.uniform(0.1, 1.0), 2)
        
        # Create memory with varying content length
        content_length = random.randint(50, 500)
        content = f"Test memory {i} with type {memory_type} and tags {tags}. " + "Lorem ipsum " * (content_length // 10)
        
        # Add some metadata
        metadata = {
            "source": random.choice(["user", "system", "agent", "external"]),
            "context": {
                "location": random.choice(["home", "work", "meeting", "travel"]),
                "device": random.choice(["desktop", "mobile", "tablet"]),
                "application": random.choice(["browser", "terminal", "editor", "chat"])
            },
            "priority": random.randint(1, 5),
            "word_count": len(content.split()),
            "created_timestamp": datetime.utcnow().isoformat()
        }
        
        test_data.append({
            "content": content,
            "memory_type": memory_type,
            "metadata": metadata,
            "importance_score": importance,
            "tags": tags
        })
    
    return test_data


async def benchmark_individual_creation(test_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Benchmark individual memory creation."""
    print("Benchmarking individual memory creation...")
    
    start_time = time.time()
    created_entries = []
    
    for i, memory_data in enumerate(test_data):
        if i % 100 == 0 and i > 0:
            print(f"Created {i} entries...")
        
        entry = await memory_service.create_memory_entry(
            content=memory_data["content"],
            memory_type=memory_data["memory_type"],
            metadata=memory_data["metadata"],
            importance_score=memory_data["importance_score"],
            tags=memory_data["tags"]
        )
        created_entries.append(entry)
    
    end_time = time.time()
    duration = end_time - start_time
    
    return {
        "operation": "individual_creation",
        "count": len(test_data),
        "total_duration": duration,
        "avg_duration_per_item": duration / len(test_data),
        "entries_per_second": len(test_data) / duration
    }


async def benchmark_batch_creation(test_data: List[Dict[str, Any]], batch_size: int) -> Dict[str, Any]:
    """Benchmark batch memory creation."""
    print(f"Benchmarking batch memory creation (batch size: {batch_size})...")
    
    start_time = time.time()
    
    # Split data into batches
    batches = [test_data[i:i+batch_size] for i in range(0, len(test_data), batch_size)]
    
    total_created = 0
    for i, batch in enumerate(batches):
        print(f"Processing batch {i+1}/{len(batches)}...")
        result = await memory_service.batch_create_memories(batch)
        total_created += result.get("created", 0)
    
    end_time = time.time()
    duration = end_time - start_time
    
    return {
        "operation": "batch_creation",
        "count": total_created,
        "batch_size": batch_size,
        "total_duration": duration,
        "avg_duration_per_item": duration / total_created if total_created else 0,
        "entries_per_second": total_created / duration if duration else 0
    }


async def benchmark_search_performance(num_queries: int, complexity: int) -> Dict[str, Any]:
    """Benchmark search performance with and without caching."""
    print(f"Benchmarking search performance ({num_queries} queries)...")
    
    memory_types = ["note", "conversation", "fact", "code", "reference"]
    tags = ["important", "work", "personal", "reminder", "code", "python", "meeting", "notes", "research", "todo", "urgent", "documentation"]
    
    # Generate random search queries
    search_queries = []
    for _ in range(num_queries):
        query = {
            "memory_type": random.choice(memory_types) if random.random() > 0.3 else None,
            "tags": random.sample(tags, random.randint(1, 3)) if random.random() > 0.5 else None,
            "min_importance": round(random.uniform(0.1, 0.9), 2) if random.random() > 0.7 else None,
            "limit": random.randint(10, 50),
            "sort_by": random.choice(["created_at", "updated_at", "importance_score"]) if random.random() > 0.5 else None,
            "sort_order": random.choice(["asc", "desc"]),
            "include_total": random.choice([True, False])
        }
        
        # Add date filters based on complexity
        if complexity > 1 and random.random() > 0.7:
            days_ago = random.randint(1, 30)
            query["created_after"] = datetime.utcnow() - timedelta(days=days_ago)
        
        if complexity > 2 and random.random() > 0.8:
            query["metadata_filters"] = {
                "source": random.choice(["user", "system", "agent", "external"]),
                "priority": random.randint(1, 5)
            }
        
        search_queries.append(query)
    
    # Benchmark without cache
    uncached_durations = []
    start_time = time.time()
    
    for i, query in enumerate(search_queries):
        if i % 10 == 0:
            print(f"Running uncached query {i+1}/{len(search_queries)}...")
        
        query_start = time.time()
        await memory_service.search_memories(
            memory_type=query.get("memory_type"),
            tags=query.get("tags"),
            min_importance=query.get("min_importance"),
            limit=query.get("limit", 50),
            sort_by=query.get("sort_by"),
            sort_order=query.get("sort_order", "desc"),
            include_total=query.get("include_total", False),
            created_after=query.get("created_after"),
            metadata_filters=query.get("metadata_filters"),
            use_cache=False  # Disable cache
        )
        query_duration = time.time() - query_start
        uncached_durations.append(query_duration)
    
    uncached_total_duration = time.time() - start_time
    
    # Benchmark with cache
    cached_durations = []
    start_time = time.time()
    
    for i, query in enumerate(search_queries):
        if i % 10 == 0:
            print(f"Running cached query {i+1}/{len(search_queries)}...")
        
        query_start = time.time()
        await memory_service.search_memories(
            memory_type=query.get("memory_type"),
            tags=query.get("tags"),
            min_importance=query.get("min_importance"),
            limit=query.get("limit", 50),
            sort_by=query.get("sort_by"),
            sort_order=query.get("sort_order", "desc"),
            include_total=query.get("include_total", False),
            created_after=query.get("created_after"),
            metadata_filters=query.get("metadata_filters"),
            use_cache=True  # Enable cache
        )
        query_duration = time.time() - query_start
        cached_durations.append(query_duration)
    
    cached_total_duration = time.time() - start_time
    
    # Run the same queries again to measure cache hit performance
    cache_hit_durations = []
    start_time = time.time()
    
    for i, query in enumerate(search_queries):
        if i % 10 == 0:
            print(f"Running cache hit query {i+1}/{len(search_queries)}...")
        
        query_start = time.time()
        await memory_service.search_memories(
            memory_type=query.get("memory_type"),
            tags=query.get("tags"),
            min_importance=query.get("min_importance"),
            limit=query.get("limit", 50),
            sort_by=query.get("sort_by"),
            sort_order=query.get("sort_order", "desc"),
            include_total=query.get("include_total", False),
            created_after=query.get("created_after"),
            metadata_filters=query.get("metadata_filters"),
            use_cache=True  # Enable cache
        )
        query_duration = time.time() - query_start
        cache_hit_durations.append(query_duration)
    
    cache_hit_total_duration = time.time() - start_time
    
    return {
        "operation": "search_performance",
        "query_count": num_queries,
        "complexity": complexity,
        "uncached": {
            "total_duration": uncached_total_duration,
            "avg_duration": statistics.mean(uncached_durations),
            "median_duration": statistics.median(uncached_durations),
            "min_duration": min(uncached_durations),
            "max_duration": max(uncached_durations),
            "queries_per_second": num_queries / uncached_total_duration
        },
        "cached_first_run": {
            "total_duration": cached_total_duration,
            "avg_duration": statistics.mean(cached_durations),
            "median_duration": statistics.median(cached_durations),
            "min_duration": min(cached_durations),
            "max_duration": max(cached_durations),
            "queries_per_second": num_queries / cached_total_duration
        },
        "cached_hit": {
            "total_duration": cache_hit_total_duration,
            "avg_duration": statistics.mean(cache_hit_durations),
            "median_duration": statistics.median(cache_hit_durations),
            "min_duration": min(cache_hit_durations),
            "max_duration": max(cache_hit_durations),
            "queries_per_second": num_queries / cache_hit_total_duration
        },
        "improvement_factor": uncached_total_duration / cache_hit_total_duration
    }


async def benchmark_vector_indexing() -> Dict[str, Any]:
    """Benchmark vector index rebuilding."""
    print("Benchmarking vector index rebuilding...")
    
    start_time = time.time()
    result = await memory_service.rebuild_vector_index()
    end_time = time.time()
    
    duration = end_time - start_time
    processed = result.get("processed", 0)
    total = result.get("total_memories", 0)
    
    return {
        "operation": "vector_indexing",
        "total_memories": total,
        "processed": processed,
        "total_duration": duration,
        "entries_per_second": processed / duration if duration else 0
    }


async def run_benchmarks():
    """Run all benchmarks and report results."""
    await initialize()
    
    results = {}
    
    # Generate test data
    test_data = await generate_test_data(NUM_ENTRIES)
    
    # Benchmark individual creation
    individual_results = await benchmark_individual_creation(test_data[:NUM_ENTRIES//2])
    results["individual_creation"] = individual_results
    
    # Benchmark batch creation
    batch_results = await benchmark_batch_creation(test_data[NUM_ENTRIES//2:], BATCH_SIZE)
    results["batch_creation"] = batch_results
    
    # Benchmark search performance
    search_results = await benchmark_search_performance(NUM_QUERIES, QUERY_COMPLEXITY)
    results["search_performance"] = search_results
    
    # Benchmark vector indexing
    vector_results = await benchmark_vector_indexing()
    results["vector_indexing"] = vector_results
    
    # Get cache stats
    cache_stats = await cache_service.get_stats()
    results["cache_stats"] = cache_stats
    
    # Print and save results
    print("\n=== BENCHMARK RESULTS ===\n")
    print(json.dumps(results, indent=2, default=str))
    
    with open("benchmark_results.json", "w") as f:
        json.dump(results, f, indent=2, default=str)
    
    print("\nResults saved to benchmark_results.json")
    
    # Print summary
    print("\n=== PERFORMANCE SUMMARY ===\n")
    print(f"Individual Creation: {individual_results['entries_per_second']:.2f} entries/sec")
    print(f"Batch Creation: {batch_results['entries_per_second']:.2f} entries/sec")
    print(f"Speed Improvement: {batch_results['entries_per_second'] / individual_results['entries_per_second']:.2f}x")
    print(f"Search (Uncached): {search_results['uncached']['queries_per_second']:.2f} queries/sec")
    print(f"Search (Cache Hit): {search_results['cached_hit']['queries_per_second']:.2f} queries/sec")
    print(f"Search Speed Improvement: {search_results['improvement_factor']:.2f}x")
    print(f"Vector Indexing: {vector_results['entries_per_second']:.2f} entries/sec")


if __name__ == "__main__":
    asyncio.run(run_benchmarks())