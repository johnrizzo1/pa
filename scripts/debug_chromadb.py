#!/usr/bin/env python3
"""
Debug script to investigate ChromaDB server configuration.
"""

import asyncio
import sys
import os
import requests
import chromadb

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.core.config import settings

async def debug_chromadb():
    """Debug ChromaDB server configuration."""
    print("🔍 Debugging ChromaDB Server...")
    print(f"Host: {settings.CHROMADB_HOST}")
    print(f"Port: {settings.CHROMADB_PORT}")
    print("-" * 50)
    
    # Test 1: Basic HTTP connectivity
    print("1. Testing basic HTTP connectivity...")
    try:
        url = f"http://{settings.CHROMADB_HOST}:{settings.CHROMADB_PORT}"
        response = requests.get(f"{url}/api/v1/heartbeat", timeout=10)
        print(f"✅ HTTP connectivity OK - Status: {response.status_code}")
        print(f"   Response: {response.text}")
    except Exception as e:
        print(f"❌ HTTP connectivity failed: {e}")
        return False
    
    # Test 2: Check server version and info
    print("\n2. Checking server version...")
    try:
        response = requests.get(f"{url}/api/v1/version", timeout=10)
        if response.status_code == 200:
            print(f"✅ Server version: {response.text}")
        else:
            print(f"⚠️  Version endpoint returned: {response.status_code}")
    except Exception as e:
        print(f"⚠️  Could not get version: {e}")
    
    # Test 3: Try different ChromaDB client approaches
    print("\n3. Testing ChromaDB client connections...")
    
    # Approach 1: Basic client
    print("   Approach 1: Basic HttpClient...")
    try:
        client = chromadb.HttpClient(
            host=settings.CHROMADB_HOST,
            port=settings.CHROMADB_PORT
        )
        collections = client.list_collections()
        print(f"✅ Basic client works! Collections: {len(collections)}")
        for col in collections:
            print(f"      - {col.name}")
        return True
    except Exception as e:
        print(f"❌ Basic client failed: {e}")
    
    # Approach 2: Client with explicit tenant/database
    print("   Approach 2: Client with explicit tenant...")
    try:
        client = chromadb.HttpClient(
            host=settings.CHROMADB_HOST,
            port=settings.CHROMADB_PORT,
            tenant="default_tenant",
            database="default_database"
        )
        collections = client.list_collections()
        print(f"✅ Tenant client works! Collections: {len(collections)}")
        return True
    except Exception as e:
        print(f"❌ Tenant client failed: {e}")
    
    # Approach 3: Try creating tenant first
    print("   Approach 3: Try creating tenant...")
    try:
        # First try to create a client without tenant specification
        admin_client = chromadb.HttpClient(
            host=settings.CHROMADB_HOST,
            port=settings.CHROMADB_PORT
        )
        
        # Try to create tenant
        try:
            admin_client.create_tenant("default_tenant")
            print("✅ Created default_tenant")
        except Exception as te:
            print(f"⚠️  Could not create tenant (might already exist): {te}")
        
        # Try to create database
        try:
            admin_client.create_database("default_database", "default_tenant")
            print("✅ Created default_database")
        except Exception as de:
            print(f"⚠️  Could not create database (might already exist): {de}")
        
        # Now try to connect with tenant
        client = chromadb.HttpClient(
            host=settings.CHROMADB_HOST,
            port=settings.CHROMADB_PORT,
            tenant="default_tenant",
            database="default_database"
        )
        collections = client.list_collections()
        print(f"✅ Tenant creation approach works! Collections: {len(collections)}")
        return True
        
    except Exception as e:
        print(f"❌ Tenant creation approach failed: {e}")
    
    # Approach 4: Try without tenant/database parameters
    print("   Approach 4: Minimal client...")
    try:
        client = chromadb.HttpClient(
            host=settings.CHROMADB_HOST,
            port=settings.CHROMADB_PORT
        )
        # Try to get or create a collection directly
        collection = client.get_or_create_collection("test_collection")
        print(f"✅ Minimal client works! Created/got collection: {collection.name}")
        
        # Clean up test collection
        try:
            client.delete_collection("test_collection")
            print("✅ Cleaned up test collection")
        except:
            pass
        
        return True
    except Exception as e:
        print(f"❌ Minimal client failed: {e}")
    
    print("\n❌ All connection approaches failed")
    return False

async def main():
    """Main debug function."""
    print("=" * 60)
    print("ChromaDB Debug Analysis")
    print("=" * 60)
    
    success = await debug_chromadb()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ ChromaDB debug SUCCESSFUL")
        print("Found a working connection method!")
    else:
        print("❌ ChromaDB debug FAILED")
        print("Could not establish any connection to ChromaDB.")
    print("=" * 60)
    
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)