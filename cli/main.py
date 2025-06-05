"""
AI Assistant CLI - Main Entry Point
Comprehensive command-line interface for Memory System, Agent System, and MCP Integration
"""

import asyncio
import sys
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from cli.config import CLIConfig
from cli.utils import setup_logging, check_system_health

# Initialize Rich console
console = Console()

# Create main Typer app
app = typer.Typer(
    name="ai-assistant",
    help="AI Assistant CLI - Unified interface for Memory, Agent, and MCP systems",
    no_args_is_help=True
)

# Global options
@app.callback()
def main(
    ctx: typer.Context,
    config_file: Optional[str] = typer.Option(None, "--config", "-c", help="Configuration file path"),
    memory_port: int = typer.Option(8080, "--memory-port", help="Memory system port"),
    agents_port: int = typer.Option(8081, "--agents-port", help="Agent system port"),
    mcp_port: int = typer.Option(8082, "--mcp-port", help="MCP system port"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Enable verbose output"),
    quiet: bool = typer.Option(False, "--quiet", "-q", help="Suppress non-essential output"),
    output_format: str = typer.Option("rich", "--format", "-f", help="Output format: rich, json, table")
):
    """
    AI Assistant CLI - Unified interface for all backend systems
    
    This CLI provides comprehensive access to:
    - Memory System (port 8080) - Memory management and search
    - Agent System (port 8081) - Agent coordination and tasks  
    - MCP Integration (port 8082) - Tool execution and resources
    
    Use --help with any command for detailed information.
    """
    # Initialize CLI configuration
    ctx.ensure_object(dict)
    ctx.obj["config"] = CLIConfig(
        config_file=config_file,
        memory_port=memory_port,
        agents_port=agents_port,
        mcp_port=mcp_port,
        verbose=verbose,
        quiet=quiet,
        output_format=output_format
    )
    
    # Setup logging
    setup_logging(verbose, quiet)


@app.command()
def status(
    ctx: typer.Context,
    detailed: bool = typer.Option(False, "--detailed", "-d", help="Show detailed system information")
):
    """Check the status of all backend systems"""
    config: CLIConfig = ctx.obj["config"]
    
    async def check_status():
        console.print(Panel.fit(
            "[bold blue]AI Assistant System Status[/bold blue]",
            border_style="blue"
        ))
        
        # Check system health
        health_results = await check_system_health(config)
        
        for system, result in health_results.items():
            if result["healthy"]:
                status_icon = "✅"
                status_color = "green"
            else:
                status_icon = "❌"
                status_color = "red"
            
            console.print(f"{status_icon} [bold]{system.title()} System[/bold] "
                         f"([{status_color}]{result['status']}[/{status_color}]) "
                         f"- Port {result['port']}")
            
            if detailed and result["healthy"]:
                if "features" in result.get("data", {}):
                    features = result["data"]["features"]
                    console.print(f"   Features: {', '.join(features)}")
                if "version" in result.get("data", {}):
                    console.print(f"   Version: {result['data']['version']}")
    
    asyncio.run(check_status())


@app.command()
def info():
    """Show system information and available commands"""
    console.print(Panel.fit(
        Text.assemble(
            ("AI Assistant CLI\n", "bold blue"),
            ("Version: 0.1.0\n\n", "dim"),
            ("Available Systems:\n", "bold"),
            ("• Memory System (port 8080) - Memory management and search\n", "green"),
            ("• Agent System (port 8081) - Agent coordination and tasks\n", "yellow"),
            ("• MCP Integration (port 8082) - Tool execution and resources\n", "magenta"),
            ("\nQuick Start:\n", "bold"),
            ("  ai-assistant status          # Check system health\n", "dim"),
            ("  ai-assistant memory --help   # Memory commands\n", "dim"),
            ("  ai-assistant agents --help   # Agent commands\n", "dim"),
            ("  ai-assistant mcp --help      # MCP commands\n", "dim"),
            ("  ai-assistant interactive     # Interactive mode\n", "dim"),
        ),
        title="System Information",
        border_style="blue"
    ))


@app.command()
def version():
    """Show version information"""
    console.print(Panel.fit(
        Text.assemble(
            ("AI Assistant CLI\n", "bold blue"),
            ("Version: 0.1.0\n", "green"),
            ("Build: Week 9-10 Development\n", "dim"),
            ("Systems: Memory, Agents, MCP Integration", "dim")
        ),
        title="Version Information",
        border_style="green"
    ))


# Add command groups after app creation to avoid import issues
def setup_command_groups():
    """Setup command groups after app initialization."""
    try:
        from cli.commands import memory, agents, mcp, interactive
        
        app.add_typer(memory.app, name="memory", help="Memory system operations")
        app.add_typer(agents.app, name="agents", help="Agent system operations")
        app.add_typer(mcp.app, name="mcp", help="MCP integration operations")
        app.add_typer(interactive.app, name="interactive", help="Interactive mode")
        
    except ImportError as e:
        console.print(f"[red]Warning: Could not load command modules: {e}[/red]")


def cli_main():
    """Main entry point for the CLI."""
    try:
        # Setup command groups
        setup_command_groups()
        
        # Run the app
        app()
    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user[/yellow]")
        sys.exit(1)
    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        sys.exit(1)


if __name__ == "__main__":
    cli_main()