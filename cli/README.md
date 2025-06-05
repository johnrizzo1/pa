# AI Assistant CLI

A comprehensive command-line interface for the AI Assistant system, providing unified access to Memory System, Agent System, and MCP Integration.

## Features

- **Memory System Operations**: Create, search, update, and manage memory entries
- **Agent System Management**: Register agents, assign tasks, monitor status
- **MCP Integration**: Execute tools, access resources, manage servers
- **Interactive Mode**: Real-time command execution with auto-completion
- **Rich Output**: Beautiful tables, progress indicators, and formatted output
- **Configuration Management**: Flexible configuration with file support
- **System Health Monitoring**: Check status of all backend systems

## Installation

```bash
# Install dependencies
uv sync

# Make CLI executable
chmod +x cli_main.py
```

## Quick Start

### Check System Status
```bash
python cli_main.py status
```

### Memory Operations
```bash
# Create a memory entry
python cli_main.py memory create "Important information to remember"

# Search memories
python cli_main.py memory search --query "important"

# List recent memories
python cli_main.py memory search --limit 10
```

### Agent Operations
```bash
# List registered agents
python cli_main.py agents list

# Register a new agent
python cli_main.py agents register MyAgent --type worker --capability data_processing

# Assign a task
python cli_main.py agents assign-task process_data '{"input": "sample data"}' --priority high
```

### MCP Operations
```bash
# List MCP servers
python cli_main.py mcp servers

# List available tools
python cli_main.py mcp tools

# Execute a tool
python cli_main.py mcp execute-tool tool_id '{"argument": "value"}'

# Run a workflow
python cli_main.py mcp workflow examples/sample_workflow.json
```

### Interactive Mode
```bash
# Start interactive session
python cli_main.py interactive start
```

In interactive mode, you can use simplified commands:
```
ai-assistant> status
ai-assistant> memory list --limit 5
ai-assistant> agents list
ai-assistant> mcp servers
ai-assistant> help
ai-assistant> exit
```

## Configuration

### Command Line Options
```bash
python cli_main.py --help
```

Global options:
- `--config, -c`: Configuration file path
- `--memory-port`: Memory system port (default: 8080)
- `--agents-port`: Agent system port (default: 8081)
- `--mcp-port`: MCP system port (default: 8082)
- `--verbose, -v`: Enable verbose output
- `--quiet, -q`: Suppress non-essential output
- `--format, -f`: Output format (rich, json, table)

### Configuration File

Create a configuration file at `~/.config/ai-assistant/config.json`:

```json
{
  "memory_port": 8080,
  "agents_port": 8081,
  "mcp_port": 8082,
  "memory_host": "127.0.0.1",
  "agents_host": "127.0.0.1",
  "mcp_host": "127.0.0.1",
  "output_format": "rich",
  "timeout": 30,
  "max_retries": 3,
  "verbose": false,
  "quiet": false
}
```

## Command Reference

### Memory Commands

| Command | Description | Example |
|---------|-------------|---------|
| `memory create` | Create memory entry | `memory create "Hello world" --type general` |
| `memory get` | Get memory by ID | `memory get 12345678-1234-1234-1234-123456789012` |
| `memory update` | Update memory entry | `memory update ID --content "New content"` |
| `memory delete` | Delete memory entry | `memory delete ID --yes` |
| `memory search` | Search memories | `memory search --query "hello" --limit 10` |
| `memory similar` | Find similar memories | `memory similar "content to match"` |
| `memory stats` | Get memory statistics | `memory stats` |
| `memory collections` | List collections | `memory collections` |
| `memory create-collection` | Create collection | `memory create-collection "My Collection"` |

### Agent Commands

| Command | Description | Example |
|---------|-------------|---------|
| `agents list` | List agents | `agents list --status active` |
| `agents register` | Register agent | `agents register MyAgent --type worker` |
| `agents get` | Get agent details | `agents get AGENT_ID` |
| `agents unregister` | Unregister agent | `agents unregister AGENT_ID --yes` |
| `agents heartbeat` | Send heartbeat | `agents heartbeat AGENT_ID --status active` |
| `agents assign-task` | Assign task | `agents assign-task process '{"data": "test"}'` |
| `agents complete-task` | Complete task | `agents complete-task TASK_ID AGENT_ID '{"result": "done"}'` |
| `agents task-status` | Get task status | `agents task-status TASK_ID` |
| `agents stats` | Get agent statistics | `agents stats` |
| `agents cleanup` | Cleanup stale agents | `agents cleanup --yes` |

### MCP Commands

| Command | Description | Example |
|---------|-------------|---------|
| `mcp servers` | List MCP servers | `mcp servers --status connected` |
| `mcp register-server` | Register server | `mcp register-server MyServer --transport stdio` |
| `mcp connect` | Connect to server | `mcp connect SERVER_ID` |
| `mcp disconnect` | Disconnect server | `mcp disconnect SERVER_ID` |
| `mcp tools` | List available tools | `mcp tools --server-id SERVER_ID` |
| `mcp execute-tool` | Execute tool | `mcp execute-tool TOOL_ID '{"arg": "value"}'` |
| `mcp resources` | List resources | `mcp resources` |
| `mcp access-resource` | Access resource | `mcp access-resource "config://path"` |
| `mcp executions` | List executions | `mcp executions --status completed` |
| `mcp workflow` | Execute workflow | `mcp workflow workflow.json` |
| `mcp stats` | Get MCP statistics | `mcp stats` |
| `mcp capabilities` | Get capabilities | `mcp capabilities` |

### System Commands

| Command | Description | Example |
|---------|-------------|---------|
| `status` | Check system health | `status --detailed` |
| `info` | Show system info | `info` |
| `version` | Show version | `version` |
| `interactive start` | Start interactive mode | `interactive start` |

## Output Formats

### Rich Format (Default)
Beautiful, colored output with tables, panels, and progress indicators.

### JSON Format
Machine-readable JSON output for scripting:
```bash
python cli_main.py memory search --query "test" --format json
```

### Table Format
Tabular output for easy reading:
```bash
python cli_main.py agents list --format table
```

## Error Handling

The CLI provides comprehensive error handling with helpful messages:

- **Connection Errors**: Clear indication when systems are unavailable
- **Validation Errors**: Helpful hints for correct command usage
- **API Errors**: Detailed error messages from backend systems
- **File Errors**: Clear messages for missing or invalid files

## Examples

### Complete Workflow Example

1. Check system health:
```bash
python cli_main.py status
```

2. Create a memory entry:
```bash
python cli_main.py memory create "Project requirements: Build CLI interface"
```

3. Register an agent:
```bash
python cli_main.py agents register TaskAgent --type worker --capability task_processing
```

4. Assign a task:
```bash
python cli_main.py agents assign-task analyze_requirements '{"project": "CLI", "priority": "high"}'
```

5. Check MCP tools:
```bash
python cli_main.py mcp tools
```

6. Execute a workflow:
```bash
python cli_main.py mcp workflow examples/sample_workflow.json
```

### Interactive Session Example

```bash
python cli_main.py interactive start

ai-assistant> status
✅ Memory System (healthy) - Port 8080
✅ Agent System (healthy) - Port 8081  
✅ MCP Integration (healthy) - Port 8082

ai-assistant> memory create "Interactive session test"
✅ Success: Memory entry created successfully

ai-assistant> agents list
┏━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━┓
┃ ID          ┃ Name      ┃ Type      ┃ Status    ┃
┡━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━┩
│ 12345678... │ TaskAgent │ worker    │ active    │
└─────────────┴───────────┴───────────┴───────────┘

ai-assistant> help
[Shows complete command reference]

ai-assistant> exit
Goodbye!
```

## Troubleshooting

### Common Issues

1. **Connection Refused**: Ensure backend systems are running on correct ports
2. **Invalid UUID**: Check that agent/memory IDs are valid UUIDs
3. **JSON Parse Error**: Ensure JSON arguments are properly formatted
4. **Permission Denied**: Check file permissions for configuration and workflow files

### Debug Mode

Enable verbose output for debugging:
```bash
python cli_main.py --verbose memory search --query "test"
```

### System Requirements

- Python 3.12+
- All backend systems running (Memory: 8080, Agents: 8081, MCP: 8082)
- Network connectivity to backend systems
- Required Python packages (installed via uv sync)

## Development

### Adding New Commands

1. Create command function in appropriate module (`cli/commands/`)
2. Add to command group using `@app.command()`
3. Update help documentation
4. Add tests

### Extending Interactive Mode

1. Add command handler in `InteractiveSession.process_command()`
2. Update help system
3. Add auto-completion support

The CLI is designed to be extensible and maintainable, following Typer best practices and Rich formatting guidelines.