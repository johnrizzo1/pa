#!/usr/bin/env python3
"""
Enhanced Test Runner for AI Assistant Project
Provides comprehensive testing and health checking with detailed reporting.
"""
import sys
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path


class TestRunner:
    """Enhanced test runner with comprehensive reporting."""
    
    def __init__(self):
        self.start_time = datetime.now()
        self.results = {
            'passed': 0,
            'failed': 0,
            'skipped': 0,
            'errors': []
        }
    
    def print_header(self):
        """Print test runner header."""
        print("=" * 80)
        print("🧪 AI ASSISTANT ENHANCED TEST RUNNER")
        print("=" * 80)
        print(f"Started at: {self.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Python version: {sys.version}")
        print(f"Working directory: {os.getcwd()}")
        print("=" * 80)
    
    def run_test_suite(self, test_file, description):
        """Run a specific test suite and capture results."""
        print(f"\n🔍 Running {description}...")
        print("-" * 60)
        
        try:
            result = subprocess.run(
                ['python', '-m', 'pytest', test_file, '-v', '--tb=short'],
                capture_output=True,
                text=True,
                timeout=120
            )
            
            if result.returncode == 0:
                print(f"✅ {description} - PASSED")
                self.results['passed'] += 1
            else:
                print(f"❌ {description} - FAILED")
                self.results['failed'] += 1
                self.results['errors'].append({
                    'suite': description,
                    'stdout': result.stdout,
                    'stderr': result.stderr
                })
            
            # Print summary from pytest output
            lines = result.stdout.split('\n')
            for line in lines:
                if 'passed' in line and ('failed' in line or 'error' in line or 'warning' in line):
                    print(f"   {line}")
                    break
            
        except subprocess.TimeoutExpired:
            print(f"⏰ {description} - TIMEOUT")
            self.results['failed'] += 1
            self.results['errors'].append({
                'suite': description,
                'error': 'Test suite timed out after 120 seconds'
            })
        except Exception as e:
            print(f"💥 {description} - ERROR: {e}")
            self.results['failed'] += 1
            self.results['errors'].append({
                'suite': description,
                'error': str(e)
            })
    
    def test_cli_functionality(self):
        """Test CLI functionality directly."""
        print(f"\n🖥️  Testing CLI Functionality...")
        print("-" * 60)
        
        cli_tests = [
            (['uv', 'run', 'pa', '--help'], "CLI Help Command"),
            (['uv', 'run', 'pa', 'version'], "CLI Version Command"),
            (['uv', 'run', 'pa', 'info'], "CLI Info Command"),
            (['uv', 'run', 'pa', 'status'], "CLI Status Command")
        ]
        
        for cmd, description in cli_tests:
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                
                if result.returncode == 0:
                    print(f"   ✅ {description}")
                    self.results['passed'] += 1
                else:
                    print(f"   ❌ {description} - Exit code: {result.returncode}")
                    self.results['failed'] += 1
                    self.results['errors'].append({
                        'suite': f"CLI - {description}",
                        'stderr': result.stderr,
                        'stdout': result.stdout
                    })
                    
            except subprocess.TimeoutExpired:
                print(f"   ⏰ {description} - TIMEOUT")
                self.results['failed'] += 1
            except Exception as e:
                print(f"   💥 {description} - ERROR: {e}")
                self.results['failed'] += 1
    
    def check_project_health(self):
        """Perform comprehensive project health checks."""
        print(f"\n🏥 Project Health Checks...")
        print("-" * 60)
        
        health_checks = [
            (self.check_file_structure, "File Structure"),
            (self.check_dependencies, "Dependencies"),
            (self.check_configuration, "Configuration"),
            (self.check_imports, "Module Imports")
        ]
        
        for check_func, description in health_checks:
            try:
                if check_func():
                    print(f"   ✅ {description}")
                    self.results['passed'] += 1
                else:
                    print(f"   ❌ {description}")
                    self.results['failed'] += 1
            except Exception as e:
                print(f"   💥 {description} - ERROR: {e}")
                self.results['failed'] += 1
                self.results['errors'].append({
                    'suite': f"Health Check - {description}",
                    'error': str(e)
                })
    
    def check_file_structure(self):
        """Check that all required files and directories exist."""
        required_paths = [
            'pyproject.toml',
            '.env',
            'backend/',
            'cli/',
            'gui/',
            'tests/',
            'backend/api/',
            'backend/core/',
            'backend/agents/',
            'backend/memory/',
            'backend/mcp/',
            'cli/commands/'
        ]
        
        for path in required_paths:
            if not Path(path).exists():
                print(f"      Missing: {path}")
                return False
        return True
    
    def check_dependencies(self):
        """Check that key dependencies are available."""
        try:
            import typer
            import rich
            import fastapi
            import pydantic
            
            # Check Typer version (should be >= 0.12.0)
            typer_version = getattr(typer, '__version__', '0.0.0')
            major, minor = map(int, typer_version.split('.')[:2])
            if not (major > 0 or (major == 0 and minor >= 12)):
                print(f"      Typer version {typer_version} is too old")
                return False
            
            return True
        except ImportError as e:
            print(f"      Import error: {e}")
            return False
    
    def check_configuration(self):
        """Check configuration files."""
        try:
            # Check .env file
            if not Path('.env').exists():
                return False
            
            with open('.env', 'r') as f:
                env_content = f.read()
                if 'SECRET_KEY' not in env_content or 'DATABASE_URL' not in env_content:
                    return False
            
            # Check CLI config
            sys.path.insert(0, '.')
            from cli.config import CLIConfig
            config = CLIConfig()
            return config.validate()
            
        except Exception:
            return False
    
    def check_imports(self):
        """Check that key modules can be imported."""
        key_modules = [
            'cli.main',
            'cli.config',
            'backend.core.config',
            'backend.agents.models',
            'backend.memory.models',
            'backend.mcp.models'
        ]
        
        sys.path.insert(0, '.')
        sys.path.insert(0, 'backend')
        
        for module in key_modules:
            try:
                __import__(module)
            except ImportError:
                print(f"      Failed to import: {module}")
                return False
        return True
    
    def print_summary(self):
        """Print comprehensive test summary."""
        end_time = datetime.now()
        duration = end_time - self.start_time
        
        print("\n" + "=" * 80)
        print("📊 TEST SUMMARY")
        print("=" * 80)
        print(f"Duration: {duration.total_seconds():.2f} seconds")
        print(f"✅ Passed: {self.results['passed']}")
        print(f"❌ Failed: {self.results['failed']}")
        print(f"⏭️  Skipped: {self.results['skipped']}")
        
        if self.results['failed'] > 0:
            print(f"\n🚨 FAILURES ({self.results['failed']}):")
            print("-" * 40)
            for error in self.results['errors']:
                print(f"• {error['suite']}")
                if 'error' in error:
                    print(f"  Error: {error['error']}")
                if 'stderr' in error and error['stderr']:
                    print(f"  Stderr: {error['stderr'][:200]}...")
        
        total_tests = self.results['passed'] + self.results['failed']
        success_rate = (self.results['passed'] / total_tests * 100) if total_tests > 0 else 0
        
        print(f"\n📈 Success Rate: {success_rate:.1f}%")
        
        if self.results['failed'] == 0:
            print("🎉 ALL TESTS PASSED!")
            return True
        else:
            print("⚠️  SOME TESTS FAILED")
            return False
    
    def run_all_tests(self):
        """Run all test suites."""
        self.print_header()
        
        # Test suites to run
        test_suites = [
            ('tests/test_basic_imports.py', 'Basic Imports'),
            ('tests/test_cli_basic.py', 'CLI Basic Tests'),
            ('tests/test_backend_basic.py', 'Backend Basic Tests'),
            ('tests/test_cli_comprehensive.py', 'CLI Comprehensive Tests'),
            ('tests/test_integration_comprehensive.py', 'Integration Tests'),
            ('tests/test_application_health.py', 'Application Health Tests')
        ]
        
        # Run pytest test suites
        for test_file, description in test_suites:
            if Path(test_file).exists():
                self.run_test_suite(test_file, description)
            else:
                print(f"⚠️  Skipping {description} - file not found: {test_file}")
                self.results['skipped'] += 1
        
        # Run CLI functionality tests
        self.test_cli_functionality()
        
        # Run health checks
        self.check_project_health()
        
        # Print summary
        success = self.print_summary()
        
        return success


def main():
    """Main entry point."""
    runner = TestRunner()
    success = runner.run_all_tests()
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()