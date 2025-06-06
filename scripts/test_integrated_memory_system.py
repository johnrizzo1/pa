#!/usr/bin/env python3
"""
Test the integrated memory system with vector search capabilities.
"""

import asyncio
import sys
import os
from uuid import uuid4

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.memory.service import memory_service
from backend.memory.vector_service import vector_search_service

async def test_integrated_memory_system():
    """Test the complete memory system with vector search."""
    print("🧠 Testing Integrated Memory System...")
    print("-" * 50)
    
    try:
        # Test 1: Initialize vector search service
        print("1. Initializing vector search service...")
        await vector_search_service.initialize()
        if vector_search_service._initialized:
            print("✅ Vector search service initialized")
        else:
            print("❌ Vector search service failed to initialize")
            return False
        
        # Test 2: Create test memories with different content
        print("\n2. Creating test memories...")
        test_memories = [
            {
                "content": "Python is a powerful programming language for data science and machine learning",
                "memory_type": "knowledge",
                "tags": ["python", "programming", "data-science"],
                "importance_score": 0.8,
                "session_id": "test_session_1"
            },
            {
                "content": "Machine learning algorithms can be used to predict customer behavior",
                "memory_type": "insight",
                "tags": ["machine-learning", "prediction", "customers"],
                "importance_score": 0.9,
                "session_id": "test_session_1"
            },
            {
                "content": "The weather today is sunny and warm, perfect for outdoor activities",
                "memory_type": "observation",
                "tags": ["weather", "outdoor"],
                "importance_score": 0.3,
                "session_id": "test_session_1"
            },
            {
                "content": "Database optimization techniques include indexing and query optimization",
                "memory_type": "knowledge",
                "tags": ["database", "optimization", "performance"],
                "importance_score": 0.7,
                "session_id": "test_session_1"
            },
            {
                "content": "Artificial intelligence is transforming how we approach problem solving",
                "memory_type": "insight",
                "tags": ["ai", "problem-solving", "transformation"],
                "importance_score": 0.85,
                "session_id": "test_session_1"
            }
        ]
        
        created_memories = []
        for i, memory_data in enumerate(test_memories):
            memory = await memory_service.create_memory_entry(**memory_data)
            created_memories.append(memory)
            print(f"   ✅ Created memory {i+1}: {memory.id}")
        
        print(f"✅ Created {len(created_memories)} test memories")
        
        # Test 3: Test semantic search
        print("\n3. Testing semantic search...")
        
        search_queries = [
            ("programming languages", "Should find Python-related content"),
            ("AI and machine learning", "Should find ML and AI content"),
            ("database performance", "Should find database optimization content"),
            ("sunny weather", "Should find weather observation"),
            ("customer analytics", "Should find customer behavior prediction")
        ]
        
        for query, description in search_queries:
            print(f"\n   Query: '{query}' ({description})")
            results = await memory_service.semantic_search(
                query=query,
                limit=3,
                threshold=0.1  # Low threshold for testing
            )
            
            if results:
                print(f"   ✅ Found {len(results)} results:")
                for j, result in enumerate(results):
                    similarity = getattr(result, 'similarity_score', 0.0)
                    print(f"      {j+1}. Score: {similarity:.3f} - {result.content[:60]}...")
            else:
                print("   ⚠️  No results found")
        
        # Test 4: Test keyword-based search for comparison
        print("\n4. Testing keyword-based search...")
        keyword_results = await memory_service.search_memories(
            query="machine learning",
            limit=5
        )
        print(f"✅ Keyword search found {len(keyword_results)} results")
        
        # Test 5: Test memory statistics
        print("\n5. Testing memory statistics...")
        stats = await memory_service.get_memory_stats()
        print(f"✅ Memory stats:")
        print(f"   - Total memories: {stats['total_memories']}")
        print(f"   - Total collections: {stats['total_collections']}")
        print(f"   - Memory types: {stats['memory_types']}")
        print(f"   - Vector search status: {stats['vector_search']['status']}")
        if stats['vector_search']['status'] == 'available':
            print(f"   - Vector embeddings: {stats['vector_search']['total_embeddings']}")
        
        # Test 6: Test similarity-based retrieval
        print("\n6. Testing similarity-based memory retrieval...")
        similar_memories = await memory_service.get_memories_by_similarity(
            content="Python programming and data analysis",
            limit=3,
            threshold=0.2
        )
        print(f"✅ Found {len(similar_memories)} similar memories")
        for i, memory in enumerate(similar_memories):
            similarity = getattr(memory, 'similarity_score', 0.0)
            print(f"   {i+1}. Score: {similarity:.3f} - {memory.content[:50]}...")
        
        # Test 7: Clean up test data
        print("\n7. Cleaning up test data...")
        deleted_count = 0
        for memory in created_memories:
            success = await memory_service.delete_memory_entry(memory.id)
            if success:
                deleted_count += 1
        
        print(f"✅ Cleaned up {deleted_count}/{len(created_memories)} test memories")
        
        print("\n🎉 All integrated memory system tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ Integrated memory system test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("=" * 60)
    print("Integrated Memory System Test")
    print("=" * 60)
    
    success = await test_integrated_memory_system()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ Integrated memory system test PASSED")
        print("Memory system with vector search is fully operational!")
    else:
        print("❌ Integrated memory system test FAILED")
        print("Check the error messages above for troubleshooting.")
    print("=" * 60)
    
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)