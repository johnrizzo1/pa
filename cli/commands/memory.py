"""
Memory System CLI Commands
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
    display_info, format_timestamp, truncate_text, console
)

# Create memory command group
app = typer.Typer(help="💾 Memory system operations")

@app.callback(invoke_without_command=True)
def memory_callback(ctx: typer.Context):
    """Memory system operations callback."""
    if ctx.invoked_subcommand is None:
        # Show help and exit with success code
        print(ctx.get_help())
        raise typer.Exit(0)


@app.command()
def create(
    ctx: typer.Context,
    content: str = typer.Argument(..., help="Memory content"),
    memory_type: str = typer.Option("general", "--type", "-t", help="Memory type"),
    importance: float = typer.Option(0.5, "--importance", "-i", help="Importance score (0.0-1.0)"),
    tags: Optional[List[str]] = typer.Option(None, "--tag", help="Tags (can be used multiple times)"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID"),
    session_id: Optional[str] = typer.Option(None, "--session-id", help="Session ID"),
    collection_id: Optional[str] = typer.Option(None, "--collection-id", help="Collection ID"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    📝 Create a new memory entry
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def create_memory():
        try:
            # Prepare request data
            data = {
                "content": content,
                "memory_type": memory_type,
                "importance_score": importance,
                "tags": tags or []
            }
            
            if agent_id:
                data["agent_id"] = agent_id
            if session_id:
                data["session_id"] = session_id
            if collection_id:
                data["collection_id"] = collection_id
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            # Make request
            url = f"{config.memory_url}/api/v1/memory/entries"
            result = await make_request("POST", url, config, json=data)
            
            display_success("Memory entry created successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to create memory entry", str(e))
    
    asyncio.run(create_memory())


@app.command()
def get(
    ctx: typer.Context,
    entry_id: str = typer.Argument(..., help="Memory entry ID")
):
    """
    📖 Get a memory entry by ID
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def get_memory():
        try:
            url = f"{config.memory_url}/api/v1/memory/entries/{entry_id}"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get memory entry", str(e))
    
    asyncio.run(get_memory())


@app.command()
def update(
    ctx: typer.Context,
    entry_id: str = typer.Argument(..., help="Memory entry ID"),
    content: Optional[str] = typer.Option(None, "--content", "-c", help="New content"),
    importance: Optional[float] = typer.Option(None, "--importance", "-i", help="New importance score"),
    tags: Optional[List[str]] = typer.Option(None, "--tag", help="New tags"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="New metadata as JSON string")
):
    """
    ✏️  Update a memory entry
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def update_memory():
        try:
            # Prepare update data
            data = {}
            if content:
                data["content"] = content
            if importance is not None:
                data["importance_score"] = importance
            if tags:
                data["tags"] = tags
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            if not data:
                display_error("No update data provided", "Specify at least one field to update")
                return
            
            url = f"{config.memory_url}/api/v1/memory/entries/{entry_id}"
            result = await make_request("PUT", url, config, json=data)
            
            display_success("Memory entry updated successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to update memory entry", str(e))
    
    asyncio.run(update_memory())


@app.command()
def delete(
    ctx: typer.Context,
    entry_id: str = typer.Argument(..., help="Memory entry ID"),
    confirm: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation")
):
    """
    🗑️  Delete a memory entry
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not confirm:
        confirm = typer.confirm(f"Are you sure you want to delete memory entry {entry_id}?")
        if not confirm:
            display_info("Operation cancelled")
            return
    
    async def delete_memory():
        try:
            url = f"{config.memory_url}/api/v1/memory/entries/{entry_id}"
            result = await make_request("DELETE", url, config)
            
            display_success("Memory entry deleted successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to delete memory entry", str(e))
    
    asyncio.run(delete_memory())


@app.command()
def search(
    ctx: typer.Context,
    query: Optional[str] = typer.Option(None, "--query", "-q", help="Search query"),
    memory_type: Optional[str] = typer.Option(None, "--type", "-t", help="Memory type filter"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID filter"),
    session_id: Optional[str] = typer.Option(None, "--session-id", help="Session ID filter"),
    collection_id: Optional[str] = typer.Option(None, "--collection-id", help="Collection ID filter"),
    tags: Optional[List[str]] = typer.Option(None, "--tag", help="Tag filters"),
    limit: int = typer.Option(10, "--limit", "-l", help="Maximum results"),
    offset: int = typer.Option(0, "--offset", help="Result offset"),
    min_importance: Optional[float] = typer.Option(None, "--min-importance", help="Minimum importance score")
):
    """
    🔍 Search memory entries
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def search_memories():
        try:
            # Prepare search data
            data = {
                "limit": limit,
                "offset": offset
            }
            
            if query:
                data["query"] = query
            if memory_type:
                data["memory_type"] = memory_type
            if agent_id:
                data["agent_id"] = agent_id
            if session_id:
                data["session_id"] = session_id
            if collection_id:
                data["collection_id"] = collection_id
            if tags:
                data["tags"] = tags
            if min_importance is not None:
                data["min_importance"] = min_importance
            
            url = f"{config.memory_url}/api/v1/memory/search"
            result = await make_request("POST", url, config, json=data)
            
            # Display results in a nice format
            if config.output_format == "table" and result.get("results"):
                table = Table(title=f"Memory Search Results ({result['total']} found)")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Content", style="white")
                table.add_column("Type", style="green")
                table.add_column("Importance", style="yellow")
                table.add_column("Created", style="dim")
                
                for memory in result["results"]:
                    table.add_row(
                        memory["id"][:8] + "...",
                        truncate_text(memory["content"], 40),
                        memory["memory_type"],
                        f"{memory['importance_score']:.2f}",
                        format_timestamp(memory["created_at"])
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to search memories", str(e))
    
    asyncio.run(search_memories())


@app.command()
def similar(
    ctx: typer.Context,
    content: str = typer.Argument(..., help="Content to find similar memories for"),
    limit: int = typer.Option(10, "--limit", "-l", help="Maximum results"),
    threshold: float = typer.Option(0.7, "--threshold", "-t", help="Similarity threshold"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID filter"),
    memory_type: Optional[str] = typer.Option(None, "--type", help="Memory type filter")
):
    """
    🔗 Find similar memories using vector similarity
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def find_similar():
        try:
            url = f"{config.memory_url}/api/v1/memory/similar"
            params = {
                "content": content,
                "limit": limit,
                "threshold": threshold
            }
            
            if agent_id:
                params["agent_id"] = agent_id
            if memory_type:
                params["memory_type"] = memory_type
            
            result = await make_request("GET", url, config, params=params)
            
            # Display results
            if config.output_format == "table" and result.get("similar_memories"):
                table = Table(title=f"Similar Memories (threshold: {threshold})")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Content", style="white")
                table.add_column("Type", style="green")
                table.add_column("Similarity", style="magenta")
                table.add_column("Importance", style="yellow")
                
                for memory in result["similar_memories"]:
                    similarity_score = memory.get("similarity_score", "N/A")
                    similarity_str = f"{similarity_score:.3f}" if isinstance(similarity_score, float) else str(similarity_score)
                    
                    table.add_row(
                        memory["id"][:8] + "...",
                        truncate_text(memory["content"], 50),
                        memory["memory_type"],
                        similarity_str,
                        f"{memory['importance_score']:.2f}"
                    )
                
                console.print(table)
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to find similar memories", str(e))
    
    asyncio.run(find_similar())


@app.command()
def semantic_search(
    ctx: typer.Context,
    query: str = typer.Argument(..., help="Semantic search query"),
    limit: int = typer.Option(10, "--limit", "-l", help="Maximum results"),
    threshold: float = typer.Option(0.7, "--threshold", "-t", help="Similarity threshold"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID filter"),
    memory_type: Optional[str] = typer.Option(None, "--type", help="Memory type filter"),
    session_id: Optional[str] = typer.Option(None, "--session-id", help="Session ID filter")
):
    """
    🧠 Perform semantic search using vector similarity
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def semantic_search_func():
        try:
            data = {
                "query": query,
                "limit": limit,
                "threshold": threshold
            }
            
            if agent_id:
                data["agent_id"] = agent_id
            if memory_type:
                data["memory_type"] = memory_type
            if session_id:
                data["session_id"] = session_id
            
            url = f"{config.memory_url}/api/v1/memory/semantic-search"
            result = await make_request("POST", url, config, json=data)
            
            # Display results
            if config.output_format == "table" and result.get("results"):
                table = Table(title=f"Semantic Search Results ({result['total']} found)")
                table.add_column("ID", style="cyan", no_wrap=True)
                table.add_column("Content", style="white")
                table.add_column("Type", style="green")
                table.add_column("Similarity", style="magenta")
                table.add_column("Importance", style="yellow")
                table.add_column("Created", style="dim")
                
                for memory in result["results"]:
                    similarity_score = memory.get("similarity_score", "N/A")
                    similarity_str = f"{similarity_score:.3f}" if isinstance(similarity_score, float) else str(similarity_score)
                    
                    table.add_row(
                        memory["id"][:8] + "...",
                        truncate_text(memory["content"], 40),
                        memory["memory_type"],
                        similarity_str,
                        f"{memory['importance_score']:.2f}",
                        format_timestamp(memory["created_at"])
                    )
                
                console.print(table)
                
                # Show search info
                filters = result.get("filters", {})
                filter_info = []
                if filters.get("agent_id"):
                    filter_info.append(f"Agent: {filters['agent_id'][:8]}...")
                if filters.get("memory_type"):
                    filter_info.append(f"Type: {filters['memory_type']}")
                if filters.get("session_id"):
                    filter_info.append(f"Session: {filters['session_id']}")
                
                if filter_info:
                    console.print(f"\n[dim]Filters: {', '.join(filter_info)}[/dim]")
                    
            else:
                format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to perform semantic search", str(e))
    
    asyncio.run(semantic_search_func())


@app.command()
def rebuild_index(
    ctx: typer.Context,
    confirm: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation")
):
    """
    🔄 Rebuild the vector search index
    """
    config: CLIConfig = ctx.obj["config"]
    
    if not confirm:
        confirm = typer.confirm("Are you sure you want to rebuild the vector index? This may take some time.")
        if not confirm:
            display_info("Operation cancelled")
            return
    
    async def rebuild_index_func():
        try:
            display_info("Rebuilding vector index... This may take a while.")
            
            url = f"{config.memory_url}/api/v1/memory/rebuild-index"
            result = await make_request("POST", url, config)
            
            if result.get("status") == "success":
                display_success(f"Vector index rebuilt successfully: {result.get('message', '')}")
            else:
                display_error("Failed to rebuild index", result.get("error", "Unknown error"))
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to rebuild vector index", str(e))
    
    asyncio.run(rebuild_index_func())


@app.command()
def stats(ctx: typer.Context):
    """
    📊 Get memory system statistics
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def get_stats():
        try:
            url = f"{config.memory_url}/api/v1/memory/stats"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to get memory statistics", str(e))
    
    asyncio.run(get_stats())


@app.command()
def collections(ctx: typer.Context):
    """
    📚 List memory collections
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def list_collections():
        try:
            # Note: This endpoint might need to be implemented in the backend
            url = f"{config.memory_url}/api/v1/memory/collections"
            result = await make_request("GET", url, config)
            
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to list collections", str(e))
    
    asyncio.run(list_collections())


@app.command()
def create_collection(
    ctx: typer.Context,
    name: str = typer.Argument(..., help="Collection name"),
    description: Optional[str] = typer.Option(None, "--description", "-d", help="Collection description"),
    agent_id: Optional[str] = typer.Option(None, "--agent-id", help="Agent ID"),
    metadata: Optional[str] = typer.Option(None, "--metadata", help="Metadata as JSON string")
):
    """
    📁 Create a new memory collection
    """
    config: CLIConfig = ctx.obj["config"]
    
    async def create_collection_func():
        try:
            data = {"name": name}
            
            if description:
                data["description"] = description
            if agent_id:
                data["agent_id"] = agent_id
            if metadata:
                data["metadata"] = json.loads(metadata)
            
            url = f"{config.memory_url}/api/v1/memory/collections"
            result = await make_request("POST", url, config, json=data)
            
            display_success("Memory collection created successfully")
            format_output(result, config.output_format)
            
        except Exception as e:
            display_error("Failed to create collection", str(e))
    
    asyncio.run(create_collection_func())