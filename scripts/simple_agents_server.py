#!/usr/bin/env python3
"""
Simple Agents API Server - No complex dependencies
"""
import json
import uuid
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# In-memory storage
agents_storage = {}

class AgentsAPIHandler(BaseHTTPRequestHandler):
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
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "service": "agent-system-standalone"
            })
        elif path == '/api/v1/agents':
            # List agents
            agents_list = list(agents_storage.values())
            self._send_json_response({
                "agents": agents_list,
                "total": len(agents_list)
            })
        elif path.startswith('/api/v1/agents/'):
            # Get specific agent
            agent_id = path.split('/')[-1]
            if agent_id in agents_storage:
                self._send_json_response(agents_storage[agent_id])
            else:
                self._send_json_response({"error": "Agent not found"}, 404)
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def do_POST(self):
        """Handle POST requests"""
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        
        if path == '/api/v1/agents':
            # Register agent
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode())
                agent_id = str(uuid.uuid4())
                agent = {
                    "id": agent_id,
                    "name": data.get("name", f"Agent-{agent_id[:8]}"),
                    "type": data.get("type", "worker"),
                    "status": "active",
                    "capabilities": data.get("capabilities", ["general"]),
                    "created_at": datetime.utcnow().isoformat()
                }
                
                agents_storage[agent_id] = agent
                self._send_json_response(agent, 201)
            except json.JSONDecodeError:
                self._send_json_response({"error": "Invalid JSON"}, 400)
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def log_message(self, format, *args):
        """Override to reduce logging noise"""
        return

def run_server():
    """Run the agents API server"""
    server_address = ('127.0.0.1', 8081)
    httpd = HTTPServer(server_address, AgentsAPIHandler)
    print(f"Agents API Server running on http://127.0.0.1:8081")
    print("Available endpoints:")
    print("  GET  /api/v1/health")
    print("  GET  /api/v1/agents")
    print("  POST /api/v1/agents")
    print("  GET  /api/v1/agents/{id}")
    
    # Add some demo agents
    demo_agents = [
        {
            "id": "demo-agent-1",
            "name": "Demo Worker Agent",
            "type": "worker",
            "status": "active",
            "capabilities": ["data_processing", "analysis"],
            "created_at": datetime.utcnow().isoformat()
        },
        {
            "id": "demo-agent-2", 
            "name": "Demo Coordinator Agent",
            "type": "coordinator",
            "status": "active",
            "capabilities": ["task_coordination", "workflow_management"],
            "created_at": datetime.utcnow().isoformat()
        }
    ]
    
    for agent in demo_agents:
        agents_storage[agent["id"]] = agent
    
    print(f"Added {len(demo_agents)} demo agents")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.shutdown()

if __name__ == "__main__":
    run_server()