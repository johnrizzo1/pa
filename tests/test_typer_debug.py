"""
Debug test to identify the specific Typer parameter issue.
"""
import pytest
import sys
import os
from unittest.mock import patch

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


def test_typer_parameter_issue_reproduction():
    """Try to reproduce the exact Typer parameter issue."""
    try:
        # Import the main CLI module
        from cli.main import cli_main, app, setup_command_groups
        
        # Try to setup command groups (this is where the error might occur)
        setup_command_groups()
        
        # Try to get help text (this triggers parameter processing)
        with patch('sys.argv', ['pa', '--help']):
            try:
                app()
            except SystemExit:
                # Expected for --help
                pass
        
        print("✅ Typer parameter processing successful")
        
    except Exception as e:
        print(f"❌ Typer parameter issue reproduced: {e}")
        pytest.fail(f"Typer parameter issue: {e}")


def test_individual_command_modules():
    """Test each command module individually to isolate the issue."""
    modules = [
        ('memory', 'cli.commands.memory'),
        ('agents', 'cli.commands.agents'),
        ('mcp', 'cli.commands.mcp'),
        ('interactive', 'cli.commands.interactive')
    ]
    
    for name, module_path in modules:
        try:
            module = __import__(module_path, fromlist=['app'])
            app = getattr(module, 'app')
            
            # Try to trigger parameter processing
            with patch('sys.argv', [name, '--help']):
                try:
                    app()
                except SystemExit:
                    # Expected for --help
                    pass
            
            print(f"✅ {name} module parameters OK")
            
        except Exception as e:
            print(f"❌ {name} module parameter issue: {e}")
            pytest.fail(f"{name} module parameter issue: {e}")


def test_typer_option_definitions():
    """Test specific Typer option definitions that might cause issues."""
    try:
        import typer
        from typing import Optional, List
        
        # Test problematic parameter patterns
        def test_func(
            ctx: typer.Context,
            tags: Optional[List[str]] = typer.Option(None, "--tag", help="Tags (can be used multiple times)"),
            capabilities: Optional[List[str]] = typer.Option(None, "--capability", "-c", help="Agent capabilities"),
            command: Optional[List[str]] = typer.Option(None, "--command", "-c", help="Command for STDIO transport")
        ):
            pass
        
        # Create a test app and add the function
        test_app = typer.Typer()
        test_app.command()(test_func)
        
        print("✅ Typer option definitions are valid")
        
    except Exception as e:
        print(f"❌ Typer option definition issue: {e}")
        pytest.fail(f"Typer option definition issue: {e}")


def test_cli_main_direct_call():
    """Test calling cli_main directly to see the exact error."""
    try:
        from cli.main import cli_main
        
        # Mock sys.argv to simulate command line call
        with patch('sys.argv', ['pa', '--help']):
            try:
                cli_main()
            except SystemExit as e:
                # SystemExit is expected for --help
                if e.code == 0:
                    print("✅ CLI main call successful (help displayed)")
                else:
                    print(f"❌ CLI main call failed with exit code: {e.code}")
                    pytest.fail(f"CLI main call failed with exit code: {e.code}")
            except Exception as e:
                print(f"❌ CLI main call error: {e}")
                pytest.fail(f"CLI main call error: {e}")
                
    except Exception as e:
        print(f"❌ CLI main import/call error: {e}")
        pytest.fail(f"CLI main import/call error: {e}")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])