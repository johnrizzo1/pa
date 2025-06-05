#!/usr/bin/env python3
"""
Simple Memory API Server - No complex dependencies
"""
import json
import uuid
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading
import time

# In-memory storage
memory_storage = {}

class MemoryAPIHandler(BaseHTTPRequestHandler):
    def _send_cors_headers(self):
        """Send CORS headers"""
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
    
    def _send_json_response(self, data, status_code=200):
        """Send JSON response"""
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json')
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
    
    def do_OPTIONS(self):
        """Handle preflight requests"""
        self.send_response(200)
        self._send_cors_headers()
        self.end_headers()
    
    def do_GET(self):
        """Handle GET requests"""
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        query_params = parse_qs(parsed_path.query)
        
        if path == '/api/v1/health':
            self._send_json_response({
                "status": "healthy",
                "timestamp": datetime.utcnow().isoformat(),
                "service": "ai-assistant"
            })
        elif path == '/':
            self._send_json_response({
                "message": "AI Assistant API with Memory System",
                "version": "0.1.0",
                "status": "running",
                "features": ["memory_system", "caching", "search"]
            })
        elif path == '/api/v1/memory/entries':
            # List memory entries
            limit = int(query_params.get('limit', [10])[0])
            offset = int(query_params.get('offset', [0])[0])
            
            all_memories = list(memory_storage.values())
            all_memories.sort(key=lambda x: x["created_at"], reverse=True)
            paginated_memories = all_memories[offset:offset + limit]
            
            self._send_json_response({
                "entries": paginated_memories,
                "total": len(all_memories),
                "limit": limit,
                "offset": offset
            })
        elif path.startswith('/api/v1/memory/entries/'):
            # Get specific memory entry
            entry_id = path.split('/')[-1]
            if entry_id in memory_storage:
                self._send_json_response(memory_storage[entry_id])
            else:
                self._send_json_response({"error": "Memory entry not found"}, 404)
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def do_POST(self):
        """Handle POST requests"""
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        
        if path == '/api/v1/memory/entries':
            # Create memory entry
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode())
                memory_id = str(uuid.uuid4())
                memory_entry = {
                    "id": memory_id,
                    "content": data.get("content", ""),
                    "metadata": data.get("metadata", {}),
                    "created_at": datetime.utcnow().isoformat()
                }
                
                memory_storage[memory_id] = memory_entry
                self._send_json_response(memory_entry, 201)
            except json.JSONDecodeError:
                self._send_json_response({"error": "Invalid JSON"}, 400)
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def do_DELETE(self):
        """Handle DELETE requests"""
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        
        if path.startswith('/api/v1/memory/entries/'):
            entry_id = path.split('/')[-1]
            if entry_id in memory_storage:
                del memory_storage[entry_id]
                self._send_json_response({"id": entry_id, "status": "deleted"})
            else:
                self._send_json_response({"error": "Memory entry not found"}, 404)
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def log_message(self, format, *args):
        """Override to reduce logging noise"""
        return

def run_server():
    """Run the memory API server"""
    server_address = ('127.0.0.2', 8080)
    httpd = HTTPServer(server_address, MemoryAPIHandler)
    print(f"Memory API Server running on http://127.0.0.2:8080")
    print("Available endpoints:")
    print("  GET  /api/v1/health")
    print("  GET  /api/v1/memory/entries")
    print("  POST /api/v1/memory/entries")
    print("  GET  /api/v1/memory/entries/{id}")
    print("  DELETE /api/v1/memory/entries/{id}")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.shutdown()

if __name__ == "__main__":
    run_server()