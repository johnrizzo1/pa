"""
Agent System CLI Commands
"""

import asyncio
import json
from typing import Optional, List
from uuid import UUID

import typer
from rich.table import Table
from rich.panel import Panel

from cli.config import CLIConfig
from cli.utils import (
    make_request, format_output, display_error, display_success,
    display_info, format_timestamp, truncate_text, console, validate_uuid
)

# Create agents command group
app = typer.Typer(help="🤖 Agent system operations")

@app.callback(invoke_without_command=True)
def agents_callback(ctx: typer.Context):
    """Agent system operations callback."""
    if ctx.invoked_subcommand is None:
        # Show help and exit with success code
        print(ctx.get_help())
        raise typer.Exit(0)


@app.command()
def list(
    ctx: typer.Context,
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status"),
    agent_type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by agent type")
):
    """
    📋 List all registered agents
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def list_agents():
        try:
            url = f"{config.agents_url}/api/v1/agents"
            params = {}
            if status:
                params["status"] = status
            if agent_type:
                params["agent_type"] = agent_type
            
            result = await make_request("GET", url, config, params=params)
            
            if config.output_format == "table" and result:
                table = Table(title="Registered Agents")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Name", style="white")
                table.add_column("Type", style="green")
                table.add_column("Status", style="yellow")
                table.add_column("Capabilities", style="blue")
                table.add_column("Last Seen", style="dim")
                
                for agent in result:
                    capabilities = ", ".join(agent.get("capabilities", []))
                    table.add_row(
                        agent["id"][:8] + "...",
                        agent["name"],
                        agent["agent_type"],
                        agent["status"],
                        truncate_text(capabilities, 30),
                        format_timestamp(agent["last_heartbeat"])
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to list agents", str(e))
    
    asyncio.run(list_agents())


@app.command()
def register(
    ctx: typer.Context,
    name: str = typer.Argument(..., help="Agent name"),
    agent_type: str = typer.Option(..., "--type", "-t", help="Agent type"),
    capabilities: List[str] = typer.Option(..., "--capability", "-c", help="Agent capabilities"),
    host: Optional[str] = typer.Option(None, "--host", help="Agent host"),
    port: Optional[str] = typer.Option(None, "--port", help="Agent port"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Agent description"),
    version: Optional[str] = typer.Option(None, "--version", "-v", help="Agent version"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    ➕ Register a new agent
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def register_agent():
        try:
            data = {
                "name": name,
                "agent_type": agent_type,
                "capabilities": capabilities
            }
            
            if host:
                data["host"] = host
            if port:
                data["port"] = port
            if description:
                data["description"] = description
            if version:
                data["version"] = version
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url = f"{config.agents_url}/api/v1/agents"
            result = await make_request("POST", url, config, json=data)
            
            display_success("Agent registered successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to register agent", str(e))
    
    asyncio.run(register_agent())


@app.command()
def get(
    ctx: typer.Context,
    agent_id: str = typer.Argument(..., help="Agent ID")
):
    """
    📖 Get agent details by ID
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not validate_uuid(agent_id):
        display_error("Invalid agent ID", "Agent ID must be a valid UUID")
        return
    
    async def get_agent():
        try:
            url = f"{config.agents_url}/api/v1/agents/{agent_id}"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get agent", str(e))
    
    asyncio.run(get_agent())


@app.command()
def unregister(
    ctx: typer.Context,
    agent_id: str = typer.Argument(..., help="Agent ID"),
    confirm: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation")
):
    """
    ➖ Unregister an agent
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not validate_uuid(agent_id):
        display_error("Invalid agent ID", "Agent ID must be a valid UUID")
        return
    
    if not confirm:
        confirm = typer.confirm(f"Are you sure you want to unregister agent {agent_id}?")
        if not confirm:
            display_info("Operation cancelled")
            return
    
    async def unregister_agent():
        try:
            url = f"{config.agents_url}/api/v1/agents/{agent_id}"
            result = await make_request("DELETE", url, config)
            
            display_success("Agent unregistered successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to unregister agent", str(e))
    
    asyncio.run(unregister_agent())


@app.command()
def heartbeat(
    ctx: typer.Context,
    agent_id: str = typer.Argument(..., help="Agent ID"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Agent status"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    💓 Send agent heartbeat
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not validate_uuid(agent_id):
        display_error("Invalid agent ID", "Agent ID must be a valid UUID")
        return
    
    async def send_heartbeat():
        try:
            data = {}
            if status:
                data["status"] = status
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url = f"{config.agents_url}/api/v1/agents/{agent_id}/heartbeat"
            result = await make_request("POST", url, config, json=data)
            
            display_success("Heartbeat sent successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to send heartbeat", str(e))
    
    asyncio.run(send_heartbeat())


@app.command()
def assign_task(
    ctx: typer.Context,
    task_type: str = typer.Argument(..., help="Task type"),
    payload: str = typer.Argument(..., help="Task payload as JSON string"),
    priority: str = typer.Option("normal", "--priority", "-p", help="Task priority"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Preferred agent ID"),
    capabilities: Optional[List[str]] = typer.Option(None, "--capability", "-c", help="Required capabilities"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    📋 Assign a task to an agent
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def assign_task_func():
        try:
            data = {
                "task_type": task_type,
                "payload": json.loads(payload),
                "priority": priority
            }
            
            if capabilities:
                data["required_capabilities"] = capabilities
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url = f"{config.agents_url}/api/v1/agents/tasks"
            params = {}
            if agent_id:
                if not validate_uuid(agent_id):
                    display_error("Invalid agent ID", "Agent ID must be a valid UUID")
                    return
                params["preferred_agent_id"] = agent_id
            
            result = await make_request("POST", url, config, json=data, params=params)
            
            display_success("Task assigned successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to assign task", str(e))
    
    asyncio.run(assign_task_func())


@app.command()
def complete_task(
    ctx: typer.Context,
    task_id: str = typer.Argument(..., help="Task ID"),
    agent_id: str = typer.Argument(..., help="Agent ID"),
    result: str = typer.Argument(..., help="Task result as JSON string")
):
    """
    ✅ Mark a task as completed
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not validate_uuid(agent_id):
        display_error("Invalid agent ID", "Agent ID must be a valid UUID")
        return
    
    async def complete_task_func():
        try:
            data = {
                "result": json.loads(result)
            }
            
            url = f"{config.agents_url}/api/v1/agents/tasks/{task_id}/complete"
            params = {"agent_id": agent_id}
            
            result_data = await make_request("POST", url, config, json=data, params=params)
            
            display_success("Task completed successfully")
            format_output(result_data, config.output_format)
            
        except Exception as e:
            display_error("Failed to complete task", str(e))
    
    asyncio.run(complete_task_func())


@app.command()
def task_status(
    ctx: typer.Context,
    task_id: str = typer.Argument(..., help="Task ID")
):
    """
    📊 Get task status
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def get_task_status():
        try:
            url = f"{config.agents_url}/api/v1/agents/tasks/{task_id}"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get task status", str(e))
    
    asyncio.run(get_task_status())


@app.command()
def stats(ctx: typer.Context):
    """
    📊 Get agent system statistics
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def get_stats():
        try:
            url = f"{config.agents_url}/api/v1/stats"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get agent statistics", str(e))
    
    asyncio.run(get_stats())


@app.command()
def cleanup(
    ctx: typer.Context,
    confirm: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation")
):
    """
    🧹 Clean up stale agents
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not confirm:
        confirm = typer.confirm("Are you sure you want to clean up stale agents?")
        if not confirm:
            display_info("Operation cancelled")
            return
    
    async def cleanup_agents():
        try:
            url = f"{config.agents_url}/api/v1/agents/cleanup"
            result = await make_request("POST", url, config)
            
            display_success("Agent cleanup completed")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to cleanup agents", str(e))
    
    asyncio.run(cleanup_agents())