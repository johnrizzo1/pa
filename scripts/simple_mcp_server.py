#!/usr/bin/env python3
"""
Simple MCP API Server - No complex dependencies
"""
import json
import uuid
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# In-memory storage
mcp_tools = {}
mcp_resources = {}

class MCPAPIHandler(BaseHTTPRequestHandler):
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
                "service": "ai-assistant-mcp-standalone"
            })
        elif path == '/api/v1/mcp/tools':
            # List MCP tools
            tools_list = list(mcp_tools.values())
            self._send_json_response({
                "tools": tools_list,
                "total": len(tools_list)
            })
        elif path == '/api/v1/mcp/resources':
            # List MCP resources
            resources_list = list(mcp_resources.values())
            self._send_json_response({
                "resources": resources_list,
                "total": len(resources_list)
            })
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def do_POST(self):
        """Handle POST requests"""
        parsed_path = urlparse(self.path)
        path = parsed_path.path
        
        if path == '/api/v1/mcp/tools/execute':
            # Execute MCP tool
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                data = json.loads(post_data.decode())
                tool_name = data.get("tool_name", "unknown")
                arguments = data.get("arguments", {})
                
                # Simulate tool execution
                result = {
                    "tool_name": tool_name,
                    "arguments": arguments,
                    "result": f"Executed {tool_name} with arguments: {arguments}",
                    "success": True,
                    "execution_time": "0.123s",
                    "timestamp": datetime.utcnow().isoformat()
                }
                
                self._send_json_response(result)
            except json.JSONDecodeError:
                self._send_json_response({"error": "Invalid JSON"}, 400)
        else:
            self._send_json_response({"error": "Not found"}, 404)
    
    def log_message(self, format, *args):
        """Override to reduce logging noise"""
        return

def run_server():
    """Run the MCP API server"""
    server_address = ('127.0.0.1', 8082)
    httpd = HTTPServer(server_address, MCPAPIHandler)
    print(f"MCP API Server running on http://127.0.0.1:8082")
    print("Available endpoints:")
    print("  GET  /api/v1/health")
    print("  GET  /api/v1/mcp/tools")
    print("  GET  /api/v1/mcp/resources")
    print("  POST /api/v1/mcp/tools/execute")
    
    # Add some demo tools
    demo_tools = [
        {
            "id": "file_reader",
            "name": "File Reader",
            "description": "Read and analyze files",
            "schema": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "Path to the file"}
                },
                "required": ["file_path"]
            }
        },
        {
            "id": "web_search",
            "name": "Web Search",
            "description": "Search the web for information",
            "schema": {
                "type": "object", 
                "properties": {
                    "query": {"type": "string", "description": "Search query"}
                },
                "required": ["query"]
            }
        }
    ]
    
    # Add some demo resources
    demo_resources = [
        {
            "id": "config_resource",
            "name": "Configuration Resource",
            "description": "System configuration data",
            "uri": "config://system/main",
            "mime_type": "application/json"
        }
    ]
    
    for tool in demo_tools:
        mcp_tools[tool["id"]] = tool
    
    for resource in demo_resources:
        mcp_resources[resource["id"]] = resource
    
    print(f"Added {len(demo_tools)} demo tools and {len(demo_resources)} demo resources")
    
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        httpd.shutdown()

if __name__ == "__main__":
    run_server()