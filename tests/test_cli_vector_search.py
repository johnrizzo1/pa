"""
Tests for CLI vector search commands.
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, patch, Mock
from typer.testing import CliRunner
from uuid import uuid4

from cli.commands.memory import app as memory_app
from cli.config import CLIConfig


class TestCLIVectorSearch:
    """Test CLI vector search functionality."""
    
    @pytest.fixture
    def runner(self):
        """Create CLI test runner."""
        return CliRunner()
    
    @pytest.fixture
    def mock_config(self):
        """Mock CLI configuration."""
        config = Mock(spec=CLIConfig)
        config.memory_url = "http://localhost:8080"
        config.output_format = "table"
        return config
    
    @pytest.fixture
    def mock_context(self, mock_config):
        """Mock CLI context."""
        context = Mock()
        context.obj = {"config": mock_config}
        return context
    
    def test_semantic_search_command(self, runner, mock_config):
        """Test semantic search CLI command."""
        mock_response = {
            "query": "test query",
            "results": [
                {
                    "id": str(uuid4()),
                    "content": "Test memory content",
                    "memory_type": "general",
                    "similarity_score": 0.85,
                    "importance_score": 0.7,
                    "created_at": "2024-01-01T00:00:00"
                }
            ],
            "total": 1,
            "threshold": 0.7,
            "search_type": "semantic",
            "filters": {
                "agent_id": None,
                "memory_type": "general",
                "session_id": None
            }
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                # Mock asyncio.run to execute the coroutine immediately
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                # Mock the context
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    result = runner.invoke(memory_app, [
                        "semantic-search", 
                        "test query",
                        "--limit", "10",
                        "--threshold", "0.7",
                        "--type", "general"
                    ])
        
        assert result.exit_code == 0
        # The command should have been called
        assert mock_run.called
    
    def test_enhanced_similar_command(self, runner, mock_config):
        """Test enhanced similar memories command with filters."""
        mock_response = {
            "content": "test content",
            "similar_memories": [
                {
                    "id": str(uuid4()),
                    "content": "Similar content",
                    "memory_type": "conversation",
                    "similarity_score": 0.92,
                    "importance_score": 0.8
                }
            ],
            "total": 1,
            "threshold": 0.8,
            "filters": {
                "agent_id": str(uuid4()),
                "memory_type": "conversation"
            }
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    result = runner.invoke(memory_app, [
                        "similar",
                        "test content",
                        "--threshold", "0.8",
                        "--agent-id", str(uuid4()),
                        "--type", "conversation"
                    ])
        
        assert result.exit_code == 0
        assert mock_run.called
    
    def test_rebuild_index_command_with_confirmation(self, runner, mock_config):
        """Test rebuild index command with confirmation."""
        mock_response = {
            "status": "success",
            "total_memories": 100,
            "processed": 95,
            "message": "Successfully indexed 95 out of 100 memories"
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    # Test with --yes flag to skip confirmation
                    result = runner.invoke(memory_app, [
                        "rebuild-index",
                        "--yes"
                    ])
        
        assert result.exit_code == 0
        assert mock_run.called
    
    def test_rebuild_index_command_without_confirmation(self, runner, mock_config):
        """Test rebuild index command without confirmation (should be cancelled)."""
        with patch('typer.confirm', return_value=False):
            with patch('typer.Context') as mock_ctx:
                mock_ctx.return_value.obj = {"config": mock_config}
                
                result = runner.invoke(memory_app, ["rebuild-index"])
        
        assert result.exit_code == 0
        # Should show cancellation message
    
    def test_semantic_search_with_all_filters(self, runner, mock_config):
        """Test semantic search with all available filters."""
        mock_response = {
            "query": "complex query",
            "results": [],
            "total": 0,
            "threshold": 0.9,
            "search_type": "semantic",
            "filters": {
                "agent_id": str(uuid4()),
                "memory_type": "research",
                "session_id": "session123"
            }
        }
        
        agent_id = str(uuid4())
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    result = runner.invoke(memory_app, [
                        "semantic-search",
                        "complex query",
                        "--limit", "5",
                        "--threshold", "0.9",
                        "--agent-id", agent_id,
                        "--type", "research",
                        "--session-id", "session123"
                    ])
        
        assert result.exit_code == 0
        assert mock_run.called
    
    def test_semantic_search_error_handling(self, runner, mock_config):
        """Test semantic search error handling."""
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.side_effect = Exception("API Error")
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    with patch('cli.commands.memory.display_error') as mock_error:
                        result = runner.invoke(memory_app, [
                            "semantic-search",
                            "test query"
                        ])
                        
                        # Should call display_error
                        assert mock_error.called
    
    def test_similar_command_table_output(self, runner, mock_config):
        """Test similar command with table output format."""
        mock_response = {
            "content": "test content",
            "similar_memories": [
                {
                    "id": str(uuid4()),
                    "content": "Very long content that should be truncated in table view for better display",
                    "memory_type": "general",
                    "similarity_score": 0.95,
                    "importance_score": 0.8
                },
                {
                    "id": str(uuid4()),
                    "content": "Another similar memory",
                    "memory_type": "conversation",
                    "similarity_score": 0.87,
                    "importance_score": 0.6
                }
            ],
            "total": 2,
            "threshold": 0.7
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    with patch('cli.commands.memory.console.print') as mock_print:
                        result = runner.invoke(memory_app, [
                            "similar",
                            "test content"
                        ])
                        
                        # Should print table
                        assert mock_print.called
    
    def test_semantic_search_json_output(self, runner):
        """Test semantic search with JSON output format."""
        mock_config = Mock(spec=CLIConfig)
        mock_config.memory_url = "http://localhost:8080"
        mock_config.output_format = "json"
        
        mock_response = {
            "query": "test query",
            "results": [
                {
                    "id": str(uuid4()),
                    "content": "Test content",
                    "memory_type": "general",
                    "similarity_score": 0.85,
                    "importance_score": 0.7,
                    "created_at": "2024-01-01T00:00:00"
                }
            ],
            "total": 1
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    with patch('cli.commands.memory.format_output') as mock_format:
                        result = runner.invoke(memory_app, [
                            "semantic-search",
                            "test query"
                        ])
                        
                        # Should call format_output for JSON
                        assert mock_format.called
    
    def test_rebuild_index_success_message(self, runner, mock_config):
        """Test rebuild index success message display."""
        mock_response = {
            "status": "success",
            "total_memories": 50,
            "processed": 50,
            "message": "All memories indexed successfully"
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    with patch('cli.commands.memory.display_success') as mock_success:
                        result = runner.invoke(memory_app, [
                            "rebuild-index",
                            "--yes"
                        ])
                        
                        # Should display success message
                        assert mock_success.called
    
    def test_rebuild_index_error_message(self, runner, mock_config):
        """Test rebuild index error message display."""
        mock_response = {
            "status": "error",
            "error": "Database connection failed",
            "message": "Failed to rebuild vector index"
        }
        
        with patch('cli.commands.memory.make_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = mock_response
            
            with patch('cli.commands.memory.asyncio.run') as mock_run:
                def run_coro(coro):
                    loop = asyncio.new_event_loop()
                    try:
                        return loop.run_until_complete(coro)
                    finally:
                        loop.close()
                mock_run.side_effect = run_coro
                
                with patch('typer.Context') as mock_ctx:
                    mock_ctx.return_value.obj = {"config": mock_config}
                    
                    with patch('cli.commands.memory.display_error') as mock_error:
                        result = runner.invoke(memory_app, [
                            "rebuild-index",
                            "--yes"
                        ])
                        
                        # Should display error message
                        assert mock_error.called


if __name__ == "__main__":
    pytest.main([__file__])