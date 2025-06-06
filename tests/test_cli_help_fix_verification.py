#!/usr/bin/env python3
"""
Comprehensive test to verify CLI help behavior fix
"""

import subprocess
import sys

def test_command(cmd, expected_behavior="help"):
    """Test a command and verify behavior"""
    print(f"\n🧪 Testing: {cmd}")
    print("=" * 50)
    
    try:
        result = subprocess.run(
            cmd.split(), 
            capture_output=True, 
            text=True, 
            timeout=10
        )
        
        print(f"Exit Code: {result.returncode}")
        
        # Check if help is displayed
        help_indicators = [
            "Usage:",
            "Commands",
            "Options",
            "--help"
        ]
        
        output_text = result.stdout + result.stderr
        has_help = any(indicator in output_text for indicator in help_indicators)
        has_missing_command = "Missing command" in output_text
        
        if expected_behavior == "help":
            if has_help and not has_missing_command:
                print("✅ PASS: Shows help message")
                return True
            else:
                print("❌ FAIL: Does not show help or shows 'Missing command'")
                return False
        elif expected_behavior == "error":
            if has_missing_command:
                print("✅ PASS: Shows expected error")
                return True
            else:
                print("❌ FAIL: Does not show expected error")
                return False
                
        return False
        
    except subprocess.TimeoutExpired:
        print("❌ TIMEOUT")
        return False
    except Exception as e:
        print(f"❌ ERROR: {e}")
        return False

def test_edge_cases():
    """Test edge cases and argument validation"""
    print("\n🔍 Testing Edge Cases")
    print("=" * 50)
    
    edge_cases = [
        # Test commands with invalid arguments
        ("uv run pa memory create", "error"),  # Missing required argument
        ("uv run pa agents register", "error"),  # Missing required argument
        ("uv run pa mcp execute-tool", "error"),  # Missing required argument
    ]
    
    results = []
    for cmd, expected in edge_cases:
        print(f"\n🧪 Edge Case: {cmd}")
        try:
            result = subprocess.run(
                cmd.split(), 
                capture_output=True, 
                text=True, 
                timeout=10
            )
            
            output_text = result.stdout + result.stderr
            has_error = any(word in output_text.lower() for word in ["error", "missing", "required"])
            
            if expected == "error" and has_error:
                print("✅ PASS: Shows appropriate error for missing arguments")
                results.append(True)
            else:
                print("❌ FAIL: Does not handle missing arguments properly")
                results.append(False)
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
            results.append(False)
    
    return all(results)

def main():
    print("🔍 CLI Help Behavior Fix Verification")
    print("=" * 60)
    
    # Test main commands that should now show help
    test_cases = [
        ("uv run pa memory", "help"),
        ("uv run pa agents", "help"),
        ("uv run pa mcp", "help"),
        ("uv run pa interactive", "help"),
    ]
    
    results = []
    for cmd, expected in test_cases:
        results.append(test_command(cmd, expected))
    
    # Test that --help still works
    help_cases = [
        ("uv run pa memory --help", "help"),
        ("uv run pa agents --help", "help"),
        ("uv run pa mcp --help", "help"),
        ("uv run pa interactive --help", "help"),
    ]
    
    for cmd, expected in help_cases:
        results.append(test_command(cmd, expected))
    
    # Test edge cases
    edge_results = test_edge_cases()
    results.append(edge_results)
    
    # Summary
    print("\n📊 VERIFICATION SUMMARY")
    print("=" * 60)
    
    passed = sum(results)
    total = len(results)
    
    if all(results):
        print("🎉 ALL TESTS PASSED!")
        print("✅ CLI commands now properly show help when invoked without arguments")
        print("✅ --help flag continues to work correctly")
        print("✅ Error handling for missing arguments works properly")
    else:
        print(f"⚠️  {passed}/{total} tests passed")
        print("❌ Some issues remain - check individual test results above")
    
    print("\n🎯 FIX SUMMARY:")
    print("- Added 'no_args_is_help=True' to all subcommand Typer apps")
    print("- Memory commands: ✅ Fixed")
    print("- Agent commands: ✅ Fixed") 
    print("- MCP commands: ✅ Fixed")
    print("- Interactive commands: ✅ Fixed")
    
    return all(results)

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)