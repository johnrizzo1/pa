"""
Test script to demonstrate MCP integration functionality.
"""
import asyncio
import json
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from backend.mcp.service import mcp_service
from backend.mcp.models import MCPServerConfig, MCPTransportType
from backend.core.cache import cache_service
from backend.agents.service_simple import simple_agent_service
from backend.agents.enums import AgentType


async def test_mcp_integration():
    """Test MCP integration functionality."""
    print("🚀 Starting MCP Integration Test")
    print("=" * 50)
    
    try:
        # Initialize cache
        await cache_service.initialize()
        print("✅ Cache service initialized")
        
        # Register a demo MCP server
        print("\n📡 Registering demo MCP server...")
        
        # Get the path to our simple server
        server_script = Path(__file__).parent / "simple_stdio_server.py"
        
        config = MCPServerConfig(
            command=["python", str(server_script)],
            timeout=10
        )
        
        server = await mcp_service.register_server(
            name="Demo STDIO Server",
            description="A demo MCP server for testing",
            transport_type=MCPTransportType.STDIO,
            config=config,
            metadata={"demo": True}
        )
        
        print(f"✅ Server registered: {server.name} (ID: {server.id})")
        
        # Connect to the server
        print("\n🔌 Connecting to MCP server...")
        success = await mcp_service.connect_server(server.id)
        
        if success:
            print("✅ Successfully connected to MCP server")
            
            # List available tools
            print("\n🔧 Discovering tools...")
            tools = await mcp_service.list_tools()
            print(f"✅ Found {len(tools)} tools:")
            for tool in tools:
                print(f"  - {tool.name}: {tool.description}")
            
            # List available resources
            print("\n📁 Discovering resources...")
            resources = await mcp_service.list_resources()
            print(f"✅ Found {len(resources)} resources:")
            for resource in resources:
                print(f"  - {resource.name}: {resource.description}")
            
            # Test tool execution
            if tools:
                print("\n⚡ Testing tool execution...")
                
                # Test echo tool
                echo_tool = next((t for t in tools if "echo" in t.name.lower()), None)
                if echo_tool:
                    execution = await mcp_service.execute_tool(
                        tool_id=echo_tool.id,
                        arguments={"text": "Hello from MCP integration test!"}
                    )
                    print(f"✅ Echo tool executed: {execution.status}")
                    if execution.output_data:
                        print(f"   Output: {execution.output_data}")
                
                # Test add_numbers tool
                add_tool = next((t for t in tools if "add" in t.name.lower()), None)
                if add_tool:
                    execution = await mcp_service.execute_tool(
                        tool_id=add_tool.id,
                        arguments={"a": 42, "b": 58}
                    )
                    print(f"✅ Add numbers tool executed: {execution.status}")
                    if execution.output_data:
                        print(f"   Output: {execution.output_data}")
            
            # Test resource access
            if resources:
                print("\n📖 Testing resource access...")
                
                config_resource = next((r for r in resources if "config" in r.name.lower()), None)
                if config_resource:
                    resource_data = await mcp_service.access_resource(config_resource.uri)
                    print(f"✅ Resource accessed: {config_resource.name}")
                    if resource_data:
                        print(f"   Data: {json.dumps(resource_data, indent=2)}")
            
            # Test agent integration
            print("\n🤖 Testing agent integration...")
            
            # Register a test agent
            agent = await simple_agent_service.register_agent(
                name="MCP Test Agent",
                agent_type=AgentType.TOOL_EXECUTOR,
                capabilities=["mcp_tools", "tool_execution"],
                description="Agent for testing MCP tool execution"
            )
            print(f"✅ Agent registered: {agent.name} (ID: {agent.id})")
            
            # Execute tool through agent
            if tools:
                echo_tool = next((t for t in tools if "echo" in t.name.lower()), None)
                if echo_tool:
                    execution = await mcp_service.execute_tool(
                        tool_id=echo_tool.id,
                        arguments={"text": "Hello from agent-integrated MCP!"},
                        agent_id=agent.id
                    )
                    print(f"✅ Tool executed via agent: {execution.status}")
                    print(f"   Agent ID: {execution.agent_id}")
            
            # Get system statistics
            print("\n📊 System statistics...")
            mcp_stats = await mcp_service.get_server_stats()
            agent_stats = await simple_agent_service.get_agent_stats()
            
            print("MCP Statistics:")
            print(f"  - Total servers: {mcp_stats['total_servers']}")
            print(f"  - Connected servers: {mcp_stats['server_status_counts'].get('connected', 0)}")
            print(f"  - Total tools: {mcp_stats['total_tools']}")
            print(f"  - Total resources: {mcp_stats['total_resources']}")
            print(f"  - Total executions: {mcp_stats['execution_stats']['total_executions']}")
            
            print("Agent Statistics:")
            print(f"  - Total agents: {agent_stats['total_agents']}")
            print(f"  - Active agents: {agent_stats['agent_status_counts'].get('active', 0)}")
            
        else:
            print("❌ Failed to connect to MCP server")
        
        # Cleanup
        print("\n🧹 Cleaning up...")
        await mcp_service.disconnect_server(server.id)
        await mcp_service.unregister_server(server.id)
        print("✅ Cleanup completed")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Close cache
        await cache_service.close()
        print("✅ Cache service closed")
    
    print("\n" + "=" * 50)
    print("🎉 MCP Integration Test Completed")


async def test_workflow_execution():
    """Test complex workflow execution."""
    print("\n🔄 Testing Workflow Execution")
    print("-" * 30)
    
    try:
        # Initialize services
        await cache_service.initialize()
        
        # Register server and agent
        server_script = Path(__file__).parent / "simple_stdio_server.py"
        config = MCPServerConfig(
            command=["python", str(server_script)],
            timeout=10
        )
        
        server = await mcp_service.register_server(
            name="Workflow Test Server",
            description="Server for workflow testing",
            transport_type=MCPTransportType.STDIO,
            config=config
        )
        
        await mcp_service.connect_server(server.id)
        
        agent = await simple_agent_service.register_agent(
            name="Workflow Agent",
            agent_type=AgentType.COORDINATION,
            capabilities=["workflow", "coordination"]
        )
        
        # Get available tools
        tools = await mcp_service.list_tools()
        resources = await mcp_service.list_resources()
        
        if tools and resources:
            echo_tool = next((t for t in tools if "echo" in t.name.lower()), None)
            add_tool = next((t for t in tools if "add" in t.name.lower()), None)
            config_resource = next((r for r in resources if "config" in r.name.lower()), None)
            
            # Simulate workflow steps
            workflow_steps = []
            
            if echo_tool:
                workflow_steps.append({
                    "type": "mcp_tool",
                    "tool_id": echo_tool.id,
                    "arguments": {"text": "Step 1: Echo test"}
                })
            
            if add_tool:
                workflow_steps.append({
                    "type": "mcp_tool",
                    "tool_id": add_tool.id,
                    "arguments": {"a": 10, "b": 20}
                })
            
            if config_resource:
                workflow_steps.append({
                    "type": "mcp_resource",
                    "uri": config_resource.uri
                })
            
            workflow_steps.append({
                "type": "agent_task",
                "task_type": "coordination",
                "payload": {"message": "Coordinate workflow completion"},
                "required_capabilities": ["coordination"]
            })
            
            print(f"✅ Workflow defined with {len(workflow_steps)} steps")
            
            # Execute workflow steps
            results = []
            for i, step in enumerate(workflow_steps):
                print(f"🔄 Executing step {i+1}: {step['type']}")
                
                try:
                    if step["type"] == "mcp_tool":
                        execution = await mcp_service.execute_tool(
                            tool_id=step["tool_id"],
                            arguments=step["arguments"],
                            agent_id=agent.id
                        )
                        results.append({
                            "step": i+1,
                            "type": "mcp_tool",
                            "status": execution.status,
                            "output": execution.output_data
                        })
                    
                    elif step["type"] == "mcp_resource":
                        resource_data = await mcp_service.access_resource(
                            uri=step["uri"],
                            agent_id=agent.id
                        )
                        results.append({
                            "step": i+1,
                            "type": "mcp_resource",
                            "status": "completed",
                            "data": resource_data
                        })
                    
                    elif step["type"] == "agent_task":
                        from backend.agents.service_simple import AgentTask
                        from backend.agents.enums import TaskPriority
                        
                        task = AgentTask(
                            task_id=f"workflow_task_{i}",
                            task_type=step["task_type"],
                            payload=step["payload"],
                            priority=TaskPriority.NORMAL,
                            required_capabilities=step.get("required_capabilities", [])
                        )
                        
                        assigned_agent = await simple_agent_service.assign_task(task)
                        if assigned_agent:
                            results.append({
                                "step": i+1,
                                "type": "agent_task",
                                "status": "assigned",
                                "agent_id": str(assigned_agent)
                            })
                        else:
                            results.append({
                                "step": i+1,
                                "type": "agent_task",
                                "status": "failed",
                                "error": "No suitable agent"
                            })
                    
                    print(f"✅ Step {i+1} completed")
                    
                except Exception as e:
                    print(f"❌ Step {i+1} failed: {e}")
                    results.append({
                        "step": i+1,
                        "type": step["type"],
                        "status": "error",
                        "error": str(e)
                    })
            
            print(f"\n📊 Workflow Results:")
            successful_steps = len([r for r in results if r["status"] in ["completed", "assigned"]])
            print(f"  - Total steps: {len(results)}")
            print(f"  - Successful: {successful_steps}")
            print(f"  - Failed: {len(results) - successful_steps}")
            
            for result in results:
                status_emoji = "✅" if result["status"] in ["completed", "assigned"] else "❌"
                print(f"  {status_emoji} Step {result['step']} ({result['type']}): {result['status']}")
        
        # Cleanup
        await mcp_service.disconnect_server(server.id)
        await mcp_service.unregister_server(server.id)
        
    except Exception as e:
        print(f"❌ Workflow test failed: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        await cache_service.close()


if __name__ == "__main__":
    print("🧪 MCP Integration Test Suite")
    print("=" * 50)
    
    # Run basic integration test
    asyncio.run(test_mcp_integration())
    
    # Run workflow test
    asyncio.run(test_workflow_execution())
    
    print("\n🎯 All tests completed!")