"""
CLI Configuration Management
"""

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional, Dict, Any

import typer
from rich.console import Console

console = Console()


@dataclass
class CLIConfig:
    """CLI configuration settings."""
    
    # System ports
    memory_port: int = 8080
    agents_port: int = 8081
    mcp_port: int = 8082
    
    # System hosts
    memory_host: str = "127.0.0.1"
    agents_host: str = "127.0.0.1"
    mcp_host: str = "127.0.0.1"
    
    # Output settings
    verbose: bool = False
    quiet: bool = False
    output_format: str = "rich"  # rich, json, table
    
    # Configuration file
    config_file: Optional[str] = None
    
    # API settings
    timeout: int = 30
    max_retries: int = 3
    
    # Interactive mode settings
    auto_complete: bool = True
    history_size: int = 1000
    
    # Alternative hosts to try for health checks
    alternative_hosts: list = None
    
    def __post_init__(self):
        """Load configuration from file if specified."""
        if self.alternative_hosts is None:
            self.alternative_hosts = ["127.0.0.1", "0.0.0.0", "localhost"]
        if self.config_file:
            self.load_from_file(self.config_file)
    
    @property
    def memory_url(self) -> str:
        """Get memory system base URL."""
        return f"http://{self.memory_host}:{self.memory_port}"
    
    @property
    def agents_url(self) -> str:
        """Get agents system base URL."""
        return f"http://{self.agents_host}:{self.agents_port}"
    
    @property
    def mcp_url(self) -> str:
        """Get MCP system base URL."""
        return f"http://{self.mcp_host}:{self.mcp_port}"
    
    def load_from_file(self, config_path: str):
        """Load configuration from JSON file."""
        try:
            path = Path(config_path)
            if path.exists():
                with open(path, 'r') as f:
                    config_data = json.load(f)
                
                # Update configuration with file data
                for key, value in config_data.items():
                    if hasattr(self, key):
                        setattr(self, key, value)
                
                if not self.quiet:
                    console.print(f"[green]✓[/green] Loaded configuration from {config_path}")
            else:
                console.print(f"[yellow]⚠[/yellow] Configuration file not found: {config_path}")
        except Exception as e:
            console.print(f"[red]✗[/red] Error loading configuration: {e}")
    
    def save_to_file(self, config_path: str):
        """Save current configuration to JSON file."""
        try:
            path = Path(config_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            
            config_data = asdict(self)
            # Remove None values and internal fields
            config_data = {k: v for k, v in config_data.items() 
                          if v is not None and not k.startswith('_')}
            
            with open(path, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            console.print(f"[green]✓[/green] Configuration saved to {config_path}")
        except Exception as e:
            console.print(f"[red]✗[/red] Error saving configuration: {e}")
    
    def get_system_urls(self) -> Dict[str, str]:
        """Get all system URLs."""
        return {
            "memory": self.memory_url,
            "agents": self.agents_url,
            "mcp": self.mcp_url
        }
    
    def validate(self) -> bool:
        """Validate configuration settings."""
        errors = []
        
        # Check port ranges
        for port_name in ["memory_port", "agents_port", "mcp_port"]:
            port = getattr(self, port_name)
            if not (1 <= port <= 65535):
                errors.append(f"Invalid {port_name}: {port} (must be 1-65535)")
        
        # Check output format
        if self.output_format not in ["rich", "json", "table"]:
            errors.append(f"Invalid output_format: {self.output_format}")
        
        # Check timeout
        if self.timeout <= 0:
            errors.append(f"Invalid timeout: {self.timeout} (must be > 0)")
        
        if errors:
            for error in errors:
                console.print(f"[red]✗[/red] {error}")
            return False
        
        return True


def get_default_config_path() -> Path:
    """Get the default configuration file path."""
    home = Path.home()
    config_dir = home / ".config" / "ai-assistant"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir / "config.json"


def load_or_create_config(config_file: Optional[str] = None) -> CLIConfig:
    """Load configuration from file or create default."""
    if config_file is None:
        config_file = str(get_default_config_path())
    
    config = CLIConfig(config_file=config_file)
    
    # Create default config file if it doesn't exist
    if not Path(config_file).exists():
        config.save_to_file(config_file)
    
    return config