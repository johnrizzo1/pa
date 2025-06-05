# AI Assistant

An advanced AI assistant that serves as a central hub for coordinating various agents, working with MCP (Model Context Protocol) servers, and conducting research. The assistant operates as a standalone service accessible through multiple interfaces including a Command Line Interface (CLI) and a Graphical User Interface (GUI).

## Features

- **Agent Coordination**: Robust inter-agent communication supporting both synchronous and asynchronous patterns
- **Memory System**: Persistent storage and retrieval of key facts across sessions with semantic search
- **MCP Integration**: Dynamic tool loading and execution from MCP servers
- **Multiple Interfaces**: CLI for power users and GUI with globe visualization
- **Voice Recognition**: Local voice processing with wake word detection
- **Extensible Architecture**: Modular design with plugin support

## Technology Stack

- **Backend**: Python 3.12+, FastAPI, asyncio, Celery with Redis
- **Memory System**: ChromaDB/Qdrant, PostgreSQL, Redis, SQLAlchemy
- **Agent Communication**: gRPC, RabbitMQ, etcd, Protocol Buffers
- **MCP Integration**: Official MCP Python SDK, stdio and SSE transport
- **CLI Development**: Typer, Prompt Toolkit, Rich library
- **GUI Development**: Tauri 2.0, React 18+, Three.js, Zustand/Redux Toolkit
- **Voice Recognition**: Whisper.cpp, Porcupine, PyAudio

## Quick Start

### Prerequisites

- Python 3.12+
- Docker and Docker Compose
- Node.js 18+ (for GUI development)
- Rust (for Tauri GUI)

### Development Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd ai-assistant
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Install Python dependencies**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

4. **Run the backend service**
   ```bash
   python main.py
   ```

5. **Access the API**
   - API Documentation: http://localhost:8080/docs
   - Health Check: http://localhost:8080/api/v1/health

### External Services

The application connects to external services:

- **PostgreSQL**: Database for structured data at `postgres.warthog-trout.ts.net:5432`
- **Redis**: Caching and task queue at `redis.warthog-trout.ts.net:6379`
- **RabbitMQ**: Message queue for agent communication at `rabbitmq.warthog-trout.ts.net:5672`
- **ChromaDB**: Vector database for semantic search at `chromadb.warthog-trout.ts.net:8000`

## Project Structure

```
ai-assistant/
├── backend/                 # Python backend service
│   ├── core/               # Core configuration and database
│   ├── api/                # FastAPI routes and endpoints
│   ├── agents/             # Agent coordination system
│   ├── memory/             # Memory system implementation
│   └── main.py             # Application entry point
├── cli/                    # Command line interface
├── gui/                    # Tauri GUI application
├── docker/                 # Docker configuration
├── docs/                   # Documentation
├── tests/                  # Test suites
└── memory-bank/            # Project documentation and context
```

## API Endpoints

### Health
- `GET /api/v1/health` - Basic health check
- `GET /api/v1/health/detailed` - Detailed health with dependencies
- `GET /api/v1/ready` - Readiness check
- `GET /api/v1/live` - Liveness check

### Agents
- `GET /api/v1/agents` - List all agents
- `POST /api/v1/agents` - Register new agent
- `GET /api/v1/agents/{id}` - Get agent details
- `PUT /api/v1/agents/{id}` - Update agent
- `DELETE /api/v1/agents/{id}` - Unregister agent
- `POST /api/v1/agents/{id}/heartbeat` - Agent heartbeat

### Memory
- `POST /api/v1/memory/store` - Store memory entry
- `GET /api/v1/memory/search` - Search memories
- `GET /api/v1/memory` - List memories
- `GET /api/v1/memory/{id}` - Get memory by ID
- `PUT /api/v1/memory/{id}` - Update memory
- `DELETE /api/v1/memory/{id}` - Delete memory
- `GET /api/v1/memory/collections` - List collections
- `POST /api/v1/memory/collections` - Create collection

### Tools
- `GET /api/v1/tools` - List available MCP tools
- `GET /api/v1/tools/{id}` - Get tool details
- `POST /api/v1/tools/{id}/execute` - Execute tool
- `GET /api/v1/tools/servers` - List MCP servers
- `POST /api/v1/tools/servers/{id}/connect` - Connect to server
- `POST /api/v1/tools/servers/{id}/disconnect` - Disconnect from server

## Development

### Running Tests

```bash
# Backend tests
cd backend
pytest

# Frontend tests (when implemented)
cd gui
npm test
```

### Code Quality

```bash
# Format code
black backend/
flake8 backend/

# Type checking
mypy backend/
```

### Database Migrations

```bash
# Create migration
alembic revision --autogenerate -m "Description"

# Apply migrations
alembic upgrade head
```

## Performance Requirements

- **Startup Time**: < 3 seconds for service initialization
- **Memory Usage**: < 500MB baseline, < 1GB under load
- **Response Time**: < 100ms for local operations, < 500ms for MCP tool calls
- **Voice Recognition Latency**: < 300ms for wake word, < 1s for command recognition
- **GUI Frame Rate**: Consistent 60 FPS for animations

## Security

- **Authentication**: JWT tokens with refresh mechanism
- **Authorization**: Role-Based Access Control (RBAC)
- **Encryption**: TLS 1.3 for all network communication
- **Secrets Management**: HashiCorp Vault integration
- **API Rate Limiting**: Redis-based rate limiting

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## License

[License information to be added]

## Support

For questions and support, please refer to the documentation in the `docs/` directory or open an issue.