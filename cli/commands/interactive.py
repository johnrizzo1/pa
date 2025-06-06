"""
Interactive CLI Mode
"""

import asyncio
import json
import shlex
from typing import Dict, List, Optional, Any
from datetime import datetime

import typer
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt, Confirm
from rich.table import Table
from rich.text import Text
from rich.live import Live
from rich.layout import Layout

from cli.config import CLIConfig
from cli.utils import (
    make_request, check_system_health, display_error, display_success,
    display_info, format_output, create_status_table
)

console = Console()
app = typer.Typer(help="🎯 Interactive mode")

@app.callback(invoke_without_command=True)
def interactive_callback(ctx: typer.Context):
    """Interactive mode callback."""
    if ctx.invoked_subcommand is None:
        # Show help and exit with success code
        print(ctx.get_help())
        raise typer.Exit(0)


class InteractiveSession:
    """Interactive CLI session manager."""
    
    def __init__(self, config: CLIConfig):
        self.config = config
        self.running = True
        self.command_history: List[str] = []
        self.context: Dict[str, Any] = {}
        
    async def start(self):
        """Start the interactive session."""
        console.print(Panel.fit(
            Text.assemble(
                ("🤖 AI Assistant Interactive Mode\n", "bold blue"),
                ("Type 'help' for available commands, 'exit' to quit\n", "dim"),
                ("Use 'status' to check system health", "dim")
            ),
            title="Interactive Session",
            border_style="blue"
        ))
        
        # Check initial system health
        await self.check_systems()
        
        # Main interactive loop
        while self.running:
            try:
                # Get user input
                command = Prompt.ask(
                    "[bold cyan]ai-assistant[/bold cyan]",
                    default=""
                )
                
                if not command.strip():
                    continue
                
                # Add to history
                self.command_history.append(command)
                
                # Process command
                await self.process_command(command.strip())
                
            except KeyboardInterrupt:
                if Confirm.ask("\nAre you sure you want to exit?"):
                    self.running = False
                else:
                    console.print()
            except EOFError:
                self.running = False
        
        console.print("[yellow]Goodbye![/yellow]")
    
    async def process_command(self, command: str):
        """Process a user command."""
        try:
            # Parse command
            parts = shlex.split(command)
            if not parts:
                return
            
            cmd = parts[0].lower()
            args = parts[1:] if len(parts) > 1 else []
            
            # Handle built-in commands
            if cmd == "help":
                self.show_help()
            elif cmd == "exit" or cmd == "quit":
                self.running = False
            elif cmd == "status":
                await self.check_systems()
            elif cmd == "clear":
                console.clear()
            elif cmd == "history":
                self.show_history()
            elif cmd == "context":
                self.show_context()
            elif cmd == "config":
                self.show_config()
            
            # Handle system commands
            elif cmd == "memory":
                await self.handle_memory_command(args)
            elif cmd == "agents":
                await self.handle_agents_command(args)
            elif cmd == "mcp":
                await self.handle_mcp_command(args)
            elif cmd == "workflow":
                await self.handle_workflow_command(args)
            
            else:
                display_error("Unknown command", f"'{cmd}' is not recognized. Type 'help' for available commands.")
        
        except Exception as e:
            display_error("Command error", str(e))
    
    def show_help(self):
        """Show available commands."""
        help_table = Table(title="Available Commands")
        help_table.add_column("Command", style="cyan", no_wrap=True)
        help_table.add_column("Description", style="white")
        help_table.add_column("Example", style="dim")
        
        commands = [
            ("help", "Show this help message", "help"),
            ("status", "Check system health", "status"),
            ("exit/quit", "Exit interactive mode", "exit"),
            ("clear", "Clear the screen", "clear"),
            ("history", "Show command history", "history"),
            ("context", "Show current context", "context"),
            ("config", "Show configuration", "config"),
            ("", "", ""),
            ("memory list", "List memory entries", "memory list --limit 5"),
            ("memory create", "Create memory entry", "memory create 'Hello world'"),
            ("memory search", "Search memories", "memory search --query 'hello'"),
            ("", "", ""),
            ("agents list", "List agents", "agents list"),
            ("agents register", "Register agent", "agents register MyAgent --type worker"),
            ("agents task", "Assign task", "agents task process '{\"data\": \"test\"}'"),
            ("", "", ""),
            ("mcp servers", "List MCP servers", "mcp servers"),
            ("mcp tools", "List available tools", "mcp tools"),
            ("mcp execute", "Execute tool", "mcp execute tool_id '{\"arg\": \"value\"}'"),
            ("", "", ""),
            ("workflow run", "Run workflow file", "workflow run workflow.json"),
        ]
        
        for cmd, desc, example in commands:
            help_table.add_row(cmd, desc, example)
        
        console.print(help_table)
    
    async def check_systems(self):
        """Check and display system health."""
        console.print("[dim]Checking system health...[/dim]")
        
        health_results = await check_system_health(self.config)
        table = create_status_table(health_results)
        console.print(table)
        
        # Update context
        self.context["last_health_check"] = datetime.now().isoformat()
        self.context["systems_healthy"] = all(r["healthy"] for r in health_results.values())
    
    def show_history(self):
        """Show command history."""
        if not self.command_history:
            display_info("No command history")
            return
        
        history_table = Table(title="Command History")
        history_table.add_column("#", style="cyan", no_wrap=True)
        history_table.add_column("Command", style="white")
        
        for i, cmd in enumerate(self.command_history[-10:], 1):  # Show last 10
            history_table.add_row(str(i), cmd)
        
        console.print(history_table)
    
    def show_context(self):
        """Show current session context."""
        if not self.context:
            display_info("No context data")
            return
        
        format_output(self.context, "json")
    
    def show_config(self):
        """Show current configuration."""
        config_data = {
            "memory_url": self.config.memory_url,
            "agents_url": self.config.agents_url,
            "mcp_url": self.config.mcp_url,
            "output_format": self.config.output_format,
            "timeout": self.config.timeout,
            "verbose": self.config.verbose
        }
        format_output(config_data, "json")
    
    async def handle_memory_command(self, args: List[str]):
        """Handle memory system commands."""
        if not args:
            display_error("Memory command requires subcommand", "Try: memory list, memory create, memory search")
            return
        
        subcmd = args[0].lower()
        
        if subcmd == "list":
            limit = 10
            if len(args) > 1 and args[1].startswith("--limit"):
                try:
                    limit = int(args[2]) if len(args) > 2 else 10
                except ValueError:
                    limit = 10
            
            url = f"{self.config.memory_url}/api/v1/memory/search"
            data = {"limit": limit, "offset": 0}
            result = await make_request("POST", url, self.config, json=data)
            
            if result.get("results"):
                table = Table(title=f"Recent Memory Entries (showing {len(result['results'])})")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Content", style="white")
                table.add_column("Type", style="green")
                table.add_column("Created", style="dim")
                
                for memory in result["results"]:
                    table.add_row(
                        memory["id"][:8] + "...",
                        memory["content"][:50] + "..." if len(memory["content"]) > 50 else memory["content"],
                        memory["memory_type"],
                        memory["created_at"][:10]
                    )
                
                console.print(table)
            else:
                display_info("No memory entries found")
        
        elif subcmd == "create":
            if len(args) < 2:
                display_error("Create requires content", "Usage: memory create 'content text'")
                return
            
            content = " ".join(args[1:]).strip("'\"")
            data = {"content": content, "memory_type": "general", "importance_score": 0.5}
            
            url = f"{self.config.memory_url}/api/v1/memory/entries"
            result = await make_request("POST", url, self.config, json=data)
            
            display_success("Memory entry created", f"ID: {result['id']}")
        
        elif subcmd == "search":
            if len(args) < 2:
                display_error("Search requires query", "Usage: memory search 'query text'")
                return
            
            query = " ".join(args[1:]).strip("'\"")
            data = {"query": query, "limit": 10}
            
            url = f"{self.config.memory_url}/api/v1/memory/search"
            result = await make_request("POST", url, self.config, json=data)
            
            if result.get("results"):
                console.print(f"[green]Found {len(result['results'])} results for '{query}'[/green]")
                for i, memory in enumerate(result["results"], 1):
                    console.print(f"{i}. {memory['content'][:100]}...")
            else:
                display_info(f"No results found for '{query}'")
        
        else:
            display_error("Unknown memory subcommand", f"'{subcmd}' not recognized")
    
    async def handle_agents_command(self, args: List[str]):
        """Handle agent system commands."""
        if not args:
            display_error("Agents command requires subcommand", "Try: agents list, agents register, agents task")
            return
        
        subcmd = args[0].lower()
        
        if subcmd == "list":
            url = f"{self.config.agents_url}/api/v1/agents"
            result = await make_request("GET", url, self.config)
            
            if result:
                table = Table(title="Registered Agents")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Name", style="white")
                table.add_column("Type", style="green")
                table.add_column("Status", style="yellow")
                
                for agent in result:
                    table.add_row(
                        agent["id"][:8] + "...",
                        agent["name"],
                        agent["agent_type"],
                        agent["status"]
                    )
                
                console.print(table)
            else:
                display_info("No agents registered")
        
        elif subcmd == "register":
            if len(args) < 2:
                display_error("Register requires agent name", "Usage: agents register AgentName --type worker")
                return
            
            name = args[1]
            agent_type = "worker"  # default
            capabilities = ["general"]  # default
            
            # Parse additional arguments
            for i, arg in enumerate(args[2:], 2):
                if arg == "--type" and i + 1 < len(args):
                    agent_type = args[i + 1]
                elif arg == "--capability" and i + 1 < len(args):
                    capabilities = [args[i + 1]]
            
            data = {
                "name": name,
                "agent_type": agent_type,
                "capabilities": capabilities
            }
            
            url = f"{self.config.agents_url}/api/v1/agents"
            result = await make_request("POST", url, self.config, json=data)
            
            display_success("Agent registered", f"ID: {result['agent']['id']}")
        
        else:
            display_error("Unknown agents subcommand", f"'{subcmd}' not recognized")
    
    async def handle_mcp_command(self, args: List[str]):
        """Handle MCP system commands."""
        if not args:
            display_error("MCP command requires subcommand", "Try: mcp servers, mcp tools, mcp execute")
            return
        
        subcmd = args[0].lower()
        
        if subcmd == "servers":
            url = f"{self.config.mcp_url}/api/v1/tools/servers/"
            result = await make_request("GET", url, self.config)
            
            if result:
                table = Table(title="MCP Servers")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Name", style="white")
                table.add_column("Status", style="yellow")
                table.add_column("Transport", style="green")
                
                for server in result:
                    table.add_row(
                        server["id"][:8] + "...",
                        server["name"],
                        server["status"],
                        server["transport_type"]
                    )
                
                console.print(table)
            else:
                display_info("No MCP servers registered")
        
        elif subcmd == "tools":
            url = f"{self.config.mcp_url}/api/v1/tools/"
            result = await make_request("GET", url, self.config)
            
            if result:
                table = Table(title="Available Tools")
                table.add_column("ID", style="cyan")
                table.add_column("Name", style="white")
                table.add_column("Description", style="dim")
                
                for tool in result:
                    table.add_row(
                        tool["id"],
                        tool["name"],
                        tool.get("description", "")[:50] + "..." if len(tool.get("description", "")) > 50 else tool.get("description", "")
                    )
                
                console.print(table)
            else:
                display_info("No tools available")
        
        else:
            display_error("Unknown MCP subcommand", f"'{subcmd}' not recognized")
    
    async def handle_workflow_command(self, args: List[str]):
        """Handle workflow commands."""
        if not args:
            display_error("Workflow command requires subcommand", "Try: workflow run filename.json")
            return
        
        subcmd = args[0].lower()
        
        if subcmd == "run":
            if len(args) < 2:
                display_error("Run requires workflow file", "Usage: workflow run workflow.json")
                return
            
            filename = args[1]
            try:
                with open(filename, 'r') as f:
                    workflow_data = json.load(f)
                
                url = f"{self.config.mcp_url}/api/v1/execute-workflow"
                result = await make_request("POST", url, self.config, json=workflow_data)
                
                display_success("Workflow executed", f"Steps: {result.get('total_steps', 0)}")
                format_output(result, self.config.output_format)
                
            except FileNotFoundError:
                display_error("File not found", f"Workflow file '{filename}' not found")
            except json.JSONDecodeError:
                display_error("Invalid JSON", f"Workflow file '{filename}' contains invalid JSON")
            except Exception as e:
                display_error("Workflow execution failed", str(e))
        
        else:
            display_error("Unknown workflow subcommand", f"'{subcmd}' not recognized")


@app.command()
def start(ctx: typer.Context):
    """
    🎯 Start interactive mode
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def run_interactive():
        session = InteractiveSession(config)
        await session.start()
    
    asyncio.run(run_interactive())