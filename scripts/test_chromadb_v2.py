#!/usr/bin/env python3
"""
Test ChromaDB v2 API directly to understand server configuration.
"""

import asyncio
import sys
import os
import requests
import json

# Add the project root to the Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.core.config import settings

async def test_chromadb_v2_api():
    """Test ChromaDB v2 API endpoints directly."""
    print("🔍 Testing ChromaDB v2 API...")
    print(f"Host: {settings.CHROMADB_HOST}")
    print(f"Port: {settings.CHROMADB_PORT}")
    print("-" * 50)
    
    base_url = f"http://{settings.CHROMADB_HOST}:{settings.CHROMADB_PORT}"
    
    # Test 1: Check v2 heartbeat
    print("1. Testing v2 heartbeat...")
    try:
        response = requests.get(f"{base_url}/api/v2/heartbeat", timeout=10)
        print(f"✅ v2 heartbeat OK - Status: {response.status_code}")
        if response.text:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"❌ v2 heartbeat failed: {e}")
        return False
    
    # Test 2: Check v2 version
    print("\n2. Testing v2 version...")
    try:
        response = requests.get(f"{base_url}/api/v2/version", timeout=10)
        print(f"✅ v2 version OK - Status: {response.status_code}")
        if response.text:
            print(f"   Version info: {response.text}")
    except Exception as e:
        print(f"⚠️  v2 version failed: {e}")
    
    # Test 3: List tenants
    print("\n3. Testing tenant listing...")
    try:
        response = requests.get(f"{base_url}/api/v2/tenants", timeout=10)
        print(f"✅ Tenants endpoint - Status: {response.status_code}")
        if response.status_code == 200:
            tenants = response.json()
            print(f"   Available tenants: {tenants}")
        else:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"⚠️  Tenants listing failed: {e}")
    
    # Test 4: List databases
    print("\n4. Testing database listing...")
    try:
        # Try with default tenant
        response = requests.get(f"{base_url}/api/v2/databases?tenant=default_tenant", timeout=10)
        print(f"✅ Databases endpoint - Status: {response.status_code}")
        if response.status_code == 200:
            databases = response.json()
            print(f"   Available databases: {databases}")
        else:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"⚠️  Databases listing failed: {e}")
    
    # Test 5: Try to create tenant
    print("\n5. Testing tenant creation...")
    try:
        tenant_data = {"name": "default_tenant"}
        response = requests.post(
            f"{base_url}/api/v2/tenants",
            json=tenant_data,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        print(f"✅ Tenant creation - Status: {response.status_code}")
        if response.status_code in [200, 201]:
            print("   Tenant created successfully")
        elif response.status_code == 409:
            print("   Tenant already exists (good!)")
        else:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"⚠️  Tenant creation failed: {e}")
    
    # Test 6: Try to create database
    print("\n6. Testing database creation...")
    try:
        db_data = {"name": "default_database"}
        response = requests.post(
            f"{base_url}/api/v2/databases?tenant=default_tenant",
            json=db_data,
            headers={"Content-Type": "application/json"},
            timeout=10
        )
        print(f"✅ Database creation - Status: {response.status_code}")
        if response.status_code in [200, 201]:
            print("   Database created successfully")
        elif response.status_code == 409:
            print("   Database already exists (good!)")
        else:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"⚠️  Database creation failed: {e}")
    
    # Test 7: List collections
    print("\n7. Testing collection listing...")
    try:
        response = requests.get(
            f"{base_url}/api/v2/collections?tenant=default_tenant&database=default_database",
            timeout=10
        )
        print(f"✅ Collections endpoint - Status: {response.status_code}")
        if response.status_code == 200:
            collections = response.json()
            print(f"   Available collections: {collections}")
            return True
        else:
            print(f"   Response: {response.text}")
    except Exception as e:
        print(f"⚠️  Collections listing failed: {e}")
    
    return False

async def main():
    """Main test function."""
    print("=" * 60)
    print("ChromaDB v2 API Test")
    print("=" * 60)
    
    success = await test_chromadb_v2_api()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ ChromaDB v2 API test SUCCESSFUL")
        print("Server is accessible via v2 API!")
    else:
        print("❌ ChromaDB v2 API test FAILED")
        print("Check the error messages above.")
    print("=" * 60)
    
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)