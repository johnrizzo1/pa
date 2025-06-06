#!/usr/bin/env python3
"""
Test script to verify ChromaDB connection after authentication fix.
"""

import asyncio
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.memory.vector_service import vector_search_service
from backend.core.config import settings

async def test_chromadb_connection():
    """Test ChromaDB connection and basic operations."""
    print("🔍 Testing ChromaDB Connection...")
    print(f"Host: {settings.CHROMADB_HOST}")
    print(f"Port: {settings.CHROMADB_PORT}")
    print("-" * 50)
    
    try:
        # Initialize the vector search service
        print("1. Initializing vector search service...")
        await vector_search_service.initialize()
        
        if not vector_search_service._initialized:
            print("❌ Vector search service failed to initialize")
            return False
        
        print("✅ Vector search service initialized successfully")
        
        # Test embedding generation
        print("\n2. Testing embedding generation...")
        test_text = "This is a test message for vector embedding"
        embedding = await vector_search_service._generate_embedding(test_text)
        print(f"✅ Generated embedding with shape: {embedding.shape}")
        print(f"   Embedding dimension: {len(embedding)}")
        
        # Test collection operations
        print("\n3. Testing collection operations...")
        stats = await vector_search_service.get_memory_embedding_stats()
        print(f"✅ Collection stats: {stats}")
        
        # Test adding a memory embedding
        print("\n4. Testing memory embedding operations...")
        test_memory_id = "test-memory-123"
        test_content = "This is a test memory for ChromaDB vector search functionality"
        
        success = await vector_search_service.add_memory_embedding(
            memory_id=test_memory_id,
            content=test_content,
            metadata={"test": True, "type": "connection_test"}
        )
        
        if success:
            print("✅ Successfully added test memory embedding")
        else:
            print("❌ Failed to add test memory embedding")
            return False
        
        # Test searching
        print("\n5. Testing vector search...")
        search_query = "test memory vector search"
        results = await vector_search_service.search_similar_memories(
            query=search_query,
            limit=5,
            threshold=0.1  # Low threshold for testing
        )
        
        print(f"✅ Search completed. Found {len(results)} results")
        for i, (memory_id, score, metadata) in enumerate(results):
            print(f"   Result {i+1}: {memory_id} (score: {score:.3f})")
        
        # Clean up test data
        print("\n6. Cleaning up test data...")
        cleanup_success = await vector_search_service.remove_memory_embedding(test_memory_id)
        if cleanup_success:
            print("✅ Test data cleaned up successfully")
        else:
            print("⚠️  Warning: Could not clean up test data")
        
        print("\n🎉 All ChromaDB tests passed!")
        return True
        
    except Exception as e:
        print(f"❌ ChromaDB test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

async def main():
    """Main test function."""
    print("=" * 60)
    print("ChromaDB Connection Test")
    print("=" * 60)
    
    success = await test_chromadb_connection()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ ChromaDB connection test PASSED")
        print("Vector search is ready for use!")
    else:
        print("❌ ChromaDB connection test FAILED")
        print("Check the error messages above for troubleshooting.")
    print("=" * 60)
    
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)