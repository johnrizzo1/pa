#!/usr/bin/env python3
"""
Start multiple backend services for testing the status command.
"""
import asyncio
import subprocess
import sys
import time
from pathlib import Path
import os

def start_service(script_name, port, service_name):
    """Start a backend service."""
    backend_dir = Path(__file__).parent / "backend"
    script_path = backend_dir / script_name
    
    if not script_path.exists():
        print(f"❌ Script not found: {script_path}")
        return None
    
    print(f"🚀 Starting {service_name} on port {port}...")
    
    # Start the service
    process = subprocess.Popen([
        sys.executable, str(script_path)
    ], env={
        **dict(os.environ),
        "PORT": str(port),
        "HOST": "127.0.0.1"
    })
    
    return process

def main():
    import os
    
    services = [
        ("main_memory.py", 8080, "Memory Service"),
        ("main_agents.py", 8081, "Agents Service"),
        ("main_mcp.py", 8082, "MCP Service"),
        ("main.py", 8083, "Main Application")  # Added for load testing and diagnostics
    ]
    
    processes = []
    
    try:
        for script, port, name in services:
            proc = start_service(script, port, name)
            if proc:
                processes.append((proc, name, port))
                time.sleep(2)  # Give each service time to start
        
        print(f"\n✅ Started {len(processes)} services")
        print("Services running:")
        for proc, name, port in processes:
            print(f"  - {name} on port {port} (PID: {proc.pid})")
        
        print("\n🔍 Testing status command...")
        time.sleep(3)  # Wait for services to fully initialize
        
        # Test the status command
        result = subprocess.run([sys.executable, "-m", "cli.main", "status"], 
                              capture_output=True, text=True)
        print("Status command output:")
        print(result.stdout)
        if result.stderr:
            print("Errors:")
            print(result.stderr)
        
        print("\nPress Ctrl+C to stop all services...")
        
        # Keep running until interrupted
        while True:
            time.sleep(1)
            # Check if any process died
            for proc, name, port in processes:
                if proc.poll() is not None:
                    print(f"⚠️  {name} (port {port}) has stopped")
    
    except KeyboardInterrupt:
        print("\n🛑 Stopping all services...")
        for proc, name, port in processes:
            print(f"Stopping {name}...")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        print("All services stopped.")

if __name__ == "__main__":
    main()