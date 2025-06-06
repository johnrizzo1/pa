"""
MCP Integration CLI Commands
"""

import asyncio
import json
from typing import Optional, List

import typer
from rich.table import Table
from rich.panel import Panel

from cli.config import CLIConfig
from cli.utils import (
    make_request, format_output, display_error, display_success,
    display_info, format_timestamp, truncate_text, console
)

# Create MCP command group
app = typer.Typer(help="🔧 MCP integration operations")

@app.callback(invoke_without_command=True)
def mcp_callback(ctx: typer.Context):
    """MCP integration operations callback."""
    if ctx.invoked_subcommand is None:
        # Show help and exit with success code
        print(ctx.get_help())
        raise typer.Exit(0)


@app.command()
def servers(
    ctx: typer.Context,
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status")
):
    """
    🖥️  List MCP servers
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def list_servers():
        try:
            url = f"{config.mcp_url}/api/v1/tools/servers/"
            params = {}
            if status:
                params["status_filter"] = status
            
            result = await make_request("GET", url, config, params=params)
            
            if config.output_format == "table" and result:
                table = Table(title="MCP Servers")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Name", style="white")
                table.add_column("Status", style="yellow")
                table.add_column("Transport", style="green")
                table.add_column("Tools", style="blue")
                table.add_column("Resources", style="magenta")
                
                for server in result:
                    table.add_row(
                        server["id"][:8] + "...",
                        server["name"],
                        server["status"],
                        server["transport_type"],
                        str(len(server.get("tools", []))),
                        str(len(server.get("resources", [])))
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to list MCP servers", str(e))
    
    asyncio.run(list_servers())


@app.command()
def register_server(
    ctx: typer.Context,
    name: str = typer.Argument(..., help="Server name"),
    transport: str = typer.Option(..., "--transport", "-t", help="Transport type (stdio, sse)"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Server description"),
    command: Optional[List[str]] = typer.Option(None, "--command", "-c", help="Command for STDIO transport"),
    url: Optional[str] = typer.Option(None, "--url", help="URL for SSE transport"),
    timeout: int = typer.Option(30, "--timeout", help="Connection timeout"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    ➕ Register a new MCP server
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def register_server_func():
        try:
            data = {
                "name": name,
                "transport_type": transport,
                "timeout": timeout
            }
            
            if description:
                data["description"] = description
            if command:
                data["command"] = command
            if url:
                data["url"] = url
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url_endpoint = f"{config.mcp_url}/api/v1/tools/servers/"
            result = await make_request("POST", url_endpoint, config, json=data)
            
            display_success("MCP server registered successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to register MCP server", str(e))
    
    asyncio.run(register_server_func())


@app.command()
def connect(
    ctx: typer.Context,
    server_id: str = typer.Argument(..., help="Server ID")
):
    """
    🔌 Connect to an MCP server
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def connect_server():
        try:
            url = f"{config.mcp_url}/api/v1/tools/servers/{server_id}/connect"
            result = await make_request("POST", url, config)
            
            display_success("Connected to MCP server successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to connect to MCP server", str(e))
    
    asyncio.run(connect_server())


@app.command()
def disconnect(
    ctx: typer.Context,
    server_id: str = typer.Argument(..., help="Server ID")
):
    """
    🔌 Disconnect from an MCP server
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def disconnect_server():
        try:
            url = f"{config.mcp_url}/api/v1/tools/servers/{server_id}/disconnect"
            result = await make_request("POST", url, config)
            
            display_success("Disconnected from MCP server successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to disconnect from MCP server", str(e))
    
    asyncio.run(disconnect_server())


@app.command()
def tools(
    ctx: typer.Context,
    server_id: Optional[str] = typer.Option(None, "--server-id", "-s", help="Filter by server ID")
):
    """
    🔧 List available MCP tools
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def list_tools():
        try:
            url = f"{config.mcp_url}/api/v1/tools/"
            params = {}
            if server_id:
                params["server_id"] = server_id
            
            result = await make_request("GET", url, config, params=params)
            
            if config.output_format == "table" and result:
                table = Table(title="Available MCP Tools")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Name", style="white")
                table.add_column("Description", style="dim")
                table.add_column("Server", style="green")
                
                for tool in result:
                    table.add_row(
                        tool["id"],
                        tool["name"],
                        truncate_text(tool.get("description", ""), 40),
                        tool.get("server_id", "")[:8] + "..." if tool.get("server_id") else ""
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to list MCP tools", str(e))
    
    asyncio.run(list_tools())


@app.command()
def execute_tool(
    ctx: typer.Context,
    tool_id: str = typer.Argument(..., help="Tool ID"),
    arguments: str = typer.Argument(..., help="Tool arguments as JSON string"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    ⚡ Execute an MCP tool
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def execute_tool_func():
        try:
            data = {
                "tool_input": json.loads(arguments)
            }
            
            if agent_id:
                data["agent_id"] = agent_id
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url = f"{config.mcp_url}/api/v1/tools/{tool_id}/execute"
            result = await make_request("POST", url, config, json=data)
            
            display_success("Tool executed successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to execute tool", str(e))
    
    asyncio.run(execute_tool_func())


@app.command()
def resources(
    ctx: typer.Context,
    server_id: Optional[str] = typer.Option(None, "--server-id", "-s", help="Filter by server ID")
):
    """
    📁 List available MCP resources
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def list_resources():
        try:
            url = f"{config.mcp_url}/api/v1/tools/resources/"
            params = {}
            if server_id:
                params["server_id"] = server_id
            
            result = await make_request("GET", url, config, params=params)
            
            if config.output_format == "table" and result:
                table = Table(title="Available MCP Resources")
                table.add_column("URI", style="cyan")
                table.add_column("Name", style="white")
                table.add_column("Description", style="dim")
                table.add_column("MIME Type", style="green")
                
                for resource in result:
                    table.add_row(
                        resource["uri"],
                        resource.get("name", ""),
                        truncate_text(resource.get("description", ""), 40),
                        resource.get("mimeType", "")
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to list MCP resources", str(e))
    
    asyncio.run(list_resources())


@app.command()
def access_resource(
    ctx: typer.Context,
    uri: str = typer.Argument(..., help="Resource URI"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    📖 Access an MCP resource
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def access_resource_func():
        try:
            data = {}
            if agent_id:
                data["agent_id"] = agent_id
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url = f"{config.mcp_url}/api/v1/tools/resources/access"
            params = {"uri": uri}
            
            result = await make_request("POST", url, config, json=data, params=params)
            
            display_success("Resource accessed successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to access resource", str(e))
    
    asyncio.run(access_resource_func())


@app.command()
def executions(
    ctx: typer.Context,
    tool_id: Optional[str] = typer.Option(None, "--tool-id", help="Filter by tool ID"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Filter by agent ID"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status")
):
    """
    📊 List tool executions
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def list_executions():
        try:
            url = f"{config.mcp_url}/api/v1/tools/executions/"
            params = {}
            if tool_id:
                params["tool_id"] = tool_id
            if agent_id:
                params["agent_id"] = agent_id
            if status:
                params["status_filter"] = status
            
            result = await make_request("GET", url, config, params=params)
            
            if config.output_format == "table" and result:
                table = Table(title="Tool Executions")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Tool", style="white")
                table.add_column("Status", style="yellow")
                table.add_column("Agent", style="green")
                table.add_column("Started", style="dim")
                
                for execution in result:
                    table.add_row(
                        execution["execution_id"][:8] + "...",
                        execution["tool_id"],
                        execution["status"],
                        execution.get("agent_id", "")[:8] + "..." if execution.get("agent_id") else "",
                        format_timestamp(execution["started_at"])
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to list executions", str(e))
    
    asyncio.run(list_executions())


@app.command()
def workflow(
    ctx: typer.Context,
    workflow_file: str = typer.Argument(..., help="Workflow definition file (JSON)")
):
    """
    🔄 Execute a complex workflow
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def execute_workflow():
        try:
            # Read workflow file
            with open(workflow_file, 'r') as f:
                workflow_data = json.load(f)
            
            url = f"{config.mcp_url}/api/v1/execute-workflow"
            result = await make_request("POST", url, config, json=workflow_data)
            
            display_success("Workflow executed successfully")
            format_output(result, config.output_format)
            
        except FileNotFoundError:
            display_error("Workflow file not found", f"File: {workflow_file}")
        except json.JSONDecodeError as e:
            display_error("Invalid JSON in workflow file", str(e))
        except Exception as e:
            display_error("Failed to execute workflow", str(e))
    
    asyncio.run(execute_workflow())


@app.command()
def stats(ctx: typer.Context):
    """
    📊 Get MCP system statistics
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def get_stats():
        try:
            url = f"{config.mcp_url}/api/v1/tools/stats"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get MCP statistics", str(e))
    
    asyncio.run(get_stats())


@app.command()
def capabilities(ctx: typer.Context):
    """
    🎯 Get system capabilities and overview
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def get_capabilities():
        try:
            url = f"{config.mcp_url}/api/v1/capabilities"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get system capabilities", str(e))
    
    asyncio.run(get_capabilities())