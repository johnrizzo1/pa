"""
CLI Utilities and Helper Functions
"""

import asyncio
import logging
import sys
from typing import Dict, Any, Optional, List
from datetime import datetime

import httpx
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.json import JSON

from cli.config import CLIConfig

console = Console()


def setup_logging(verbose: bool = False, quiet: bool = False):
    """Setup logging configuration."""
    if quiet:
        level = logging.ERROR
    elif verbose:
        level = logging.DEBUG
    else:
        level = logging.INFO
    
    logging.basicConfig(
        level=level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(sys.stderr)]
    )


async def make_request(
    method: str,
    url: str,
    config: CLIConfig,
    **kwargs
) -> Dict[str, Any]:
    """Make HTTP request with error handling and retries."""
    async with httpx.AsyncClient(timeout=config.timeout) as client:
        for attempt in range(config.max_retries):
            try:
                response = await client.request(method, url, **kwargs)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                if attempt == config.max_retries - 1:
                    raise Exception(f"HTTP {e.response.status_code}: {e.response.text}")
            except httpx.RequestError as e:
                if attempt == config.max_retries - 1:
                    raise Exception(f"Request failed: {str(e)}")
            except Exception as e:
                if attempt == config.max_retries - 1:
                    raise Exception(f"Unexpected error: {str(e)}")
            
            # Wait before retry
            await asyncio.sleep(0.5 * (attempt + 1))


async def check_system_health(config: CLIConfig) -> Dict[str, Dict[str, Any]]:
    """Check health of all backend systems with robust endpoint discovery."""
    systems = {
        "memory": {"port": config.memory_port, "host_attr": "memory_host"},
        "agents": {"port": config.agents_port, "host_attr": "agents_host"},
        "mcp": {"port": config.mcp_port, "host_attr": "mcp_host"}
    }
    
    results = {}
    
    for system_name, system_info in systems.items():
        port = system_info["port"]
        primary_host = getattr(config, system_info["host_attr"])
        
        # Define endpoint patterns to try
        endpoint_patterns = [
            "/api/v1/health",
            "/health",
            "/api/v1/status",
            "/"
        ]
        
        # Define hosts to try
        hosts_to_try = [primary_host] + [h for h in config.alternative_hosts if h != primary_host]
        
        found_healthy = False
        attempted_endpoints = []
        
        for host in hosts_to_try:
            if found_healthy:
                break
                
            for endpoint in endpoint_patterns:
                url = f"http://{host}:{port}{endpoint}"
                
                try:
                    if config.verbose:
                        console.print(f"[dim]Checking {system_name}: {url}[/dim]")
                    
                    data = await make_request("GET", url, config)
                    
                    # Validate response contains health information
                    if isinstance(data, dict) and ("status" in data or "healthy" in data):
                        results[system_name] = {
                            "healthy": True,
                            "status": "healthy",
                            "port": port,
                            "data": data,
                            "actual_endpoint": url,
                            "discovered_host": host
                        }
                        found_healthy = True
                        attempted_endpoints.append(f"✓ {url}")
                        break
                    else:
                        attempted_endpoints.append(f"? {url} (invalid response)")
                        
                except Exception as e:
                    attempted_endpoints.append(f"✗ {url} ({str(e)[:50]})")
        
        if not found_healthy:
            results[system_name] = {
                "healthy": False,
                "status": "unhealthy",
                "port": port,
                "error": f"No healthy endpoint found for {system_name}",
                "attempted_endpoints": attempted_endpoints
            }
    
    return results


def format_output(data: Any, format_type: str = "rich") -> None:
    """Format and display output based on format type."""
    if format_type == "json":
        if isinstance(data, dict) or isinstance(data, list):
            console.print(JSON.from_data(data))
        else:
            console.print(JSON.from_data({"result": data}))
    
    elif format_type == "table" and isinstance(data, list):
        if not data:
            console.print("[yellow]No data to display[/yellow]")
            return
        
        # Create table from list of dictionaries
        if isinstance(data[0], dict):
            table = Table()
            
            # Add columns
            for key in data[0].keys():
                table.add_column(str(key).title(), style="cyan")
            
            # Add rows
            for item in data:
                row = [str(item.get(key, "")) for key in data[0].keys()]
                table.add_row(*row)
            
            console.print(table)
        else:
            console.print(str(data))
    
    else:  # rich format (default)
        if isinstance(data, dict):
            console.print(JSON.from_data(data))
        elif isinstance(data, list):
            for i, item in enumerate(data):
                console.print(f"[bold cyan]{i + 1}.[/bold cyan] {item}")
        else:
            console.print(str(data))


def create_progress_bar(description: str = "Processing...") -> Progress:
    """Create a Rich progress bar."""
    return Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    )


def display_error(message: str, details: Optional[str] = None):
    """Display error message with optional details."""
    error_text = Text()
    error_text.append("❌ Error: ", style="bold red")
    error_text.append(message, style="red")
    
    if details:
        error_text.append(f"\nDetails: {details}", style="dim red")
    
    console.print(Panel(error_text, border_style="red", title="Error"))


def display_success(message: str, details: Optional[str] = None):
    """Display success message with optional details."""
    success_text = Text()
    success_text.append("✅ Success: ", style="bold green")
    success_text.append(message, style="green")
    
    if details:
        success_text.append(f"\n{details}", style="dim green")
    
    console.print(Panel(success_text, border_style="green", title="Success"))


def display_warning(message: str, details: Optional[str] = None):
    """Display warning message with optional details."""
    warning_text = Text()
    warning_text.append("⚠️  Warning: ", style="bold yellow")
    warning_text.append(message, style="yellow")
    
    if details:
        warning_text.append(f"\n{details}", style="dim yellow")
    
    console.print(Panel(warning_text, border_style="yellow", title="Warning"))


def display_info(message: str, details: Optional[str] = None):
    """Display info message with optional details."""
    info_text = Text()
    info_text.append("ℹ️  Info: ", style="bold blue")
    info_text.append(message, style="blue")
    
    if details:
        info_text.append(f"\n{details}", style="dim blue")
    
    console.print(Panel(info_text, border_style="blue", title="Information"))


def format_timestamp(timestamp: str) -> str:
    """Format ISO timestamp for display."""
    try:
        dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except:
        return timestamp


def truncate_text(text: str, max_length: int = 50) -> str:
    """Truncate text with ellipsis if too long."""
    if len(text) <= max_length:
        return text
    return text[:max_length - 3] + "..."


def create_status_table(systems_status: Dict[str, Dict[str, Any]]) -> Table:
    """Create a status table for all systems."""
    table = Table(title="System Status")
    
    table.add_column("System", style="cyan", no_wrap=True)
    table.add_column("Status", style="magenta")
    table.add_column("Port", style="green")
    table.add_column("Details", style="dim")
    
    for system_name, status in systems_status.items():
        status_icon = "✅" if status["healthy"] else "❌"
        status_text = f"{status_icon} {status['status']}"
        
        details = ""
        if status["healthy"] and "data" in status:
            data = status["data"]
            if "version" in data:
                details += f"v{data['version']} "
            if "service" in data:
                details += f"({data['service']})"
        elif not status["healthy"]:
            details = status.get("error", "Unknown error")
        
        table.add_row(
            system_name.title(),
            status_text,
            str(status["port"]),
            details
        )
    
    return table


def validate_uuid(uuid_string: str) -> bool:
    """Validate UUID format."""
    import uuid
    try:
        uuid.UUID(uuid_string)
        return True
    except ValueError:
        return False


def parse_key_value_pairs(pairs: List[str]) -> Dict[str, str]:
    """Parse key=value pairs from command line."""
    result = {}
    for pair in pairs:
        if "=" in pair:
            key, value = pair.split("=", 1)
            result[key.strip()] = value.strip()
        else:
            result[pair.strip()] = ""
    return result


async def wait_for_system(url: str, config: CLIConfig, max_wait: int = 30) -> bool:
    """Wait for a system to become available."""
    with create_progress_bar(f"Waiting for system at {url}...") as progress:
        task = progress.add_task("Checking...", total=max_wait)
        
        for i in range(max_wait):
            try:
                await make_request("GET", f"{url}/api/v1/health", config)
                progress.update(task, completed=max_wait)
                return True
            except:
                await asyncio.sleep(1)
                progress.update(task, advance=1)
        
        return False