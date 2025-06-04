# AI Assistant Development Prompt

## Advanced Multi-Interface AI Assistant with Agent Coordination

### Prompt for Developing a Full-Featured AI Assistant

#### Overview

You are tasked with developing an advanced AI assistant that will serve as a central hub for coordinating various agents, working seamlessly with MCP (Model Context Protocol) servers, and conducting research. The assistant will operate as a standalone service, accessible through multiple interfaces including a Command Line Interface (CLI) and a Graphical User Interface (GUI). The GUI component will have a unique visual representation and the capability to listen for voice commands even when minimized.

#### Key Features

1. **Agent Coordination**
   - The assistant should be able to communicate and coordinate with multiple other agents.
   - Implement a robust protocol for inter-agent communication to ensure smooth operation and data exchange.
   - Support both synchronous and asynchronous communication patterns.
   - Implement agent discovery and registration mechanisms.

2. **Memory System**
   - Develop a memory system that allows the assistant to store and retrieve key facts.
   - Ensure persistent storage of information across sessions.
   - Implement semantic search capabilities for intelligent retrieval.
   - Support both short-term (conversation) and long-term (persistent) memory.

3. **Standalone Service**
   - The assistant should operate as a background service that can run independently.
   - Ensure it has minimal resource usage and high stability.
   - Support auto-start on system boot.
   - Implement graceful shutdown and recovery mechanisms.

4. **Multiple Interfaces**
   - **Command Line Interface (CLI)**
     - Provide basic commands for interacting with the assistant.
     - Include functionalities like querying information, managing agents, and controlling MCP tools.
     - Support both interactive and non-interactive modes.
   - **Graphical User Interface (GUI)**
     - Design a visually appealing interface that resembles a globe with electrically charged smoke swirling around.
     - Implement voice recognition capabilities to allow interaction when the GUI is minimized.
     - Support system tray integration for background operation.

5. **GUI Features**
   - The globe visualization should dynamically change color and pulse based on the content of interactions.
   - Ensure that when minimized, the assistant continues to listen and respond to commands.
   - Implement smooth animations and particle effects for the electric smoke.
   - Support dark/light theme switching.

6. **Voice Recognition**
   - Implement voice recognition to allow interaction even when the GUI is minimized.
   - Ensure that voice commands are accurately recognized and executed.
   - The voice recognition should be in real-time and not just when the GUI is active.
   - The voice recognition should be able to handle multiple commands in a single voice input.
   - Support wake word detection for hands-free activation.

7. **Research Capabilities**
   - The assistant should be able to conduct research using MCP tools.
   - Implement a system for querying and retrieving information from the MCP.
   - A specialized research agent should be developed to handle research tasks.
   - The research agent should be able to handle complex queries and retrieve relevant information from the MCP.
   - The research agent should be able to operate independently until it has completed its research.
   - Support parallel research tasks and result aggregation.

8. **Extensibility**
   - Design the system to be easily extensible, allowing for future updates and new features.
   - Modularize the codebase to make it easier to maintain and expand.
   - Support plugin architecture for third-party extensions.

9. **Core Tools**
   - The system should have a core set of MCP tools that can be used by the assistant.
   - These tools should be accessible to the assistant and should be able to be used by the assistant to perform tasks.
   - Internet Search (via Brave Search API or DuckDuckGo)
   - Wikipedia Search
   - Weather Search (via OpenWeatherMap API)
   - File System Operations
   - Database Query Tool

#### Detailed Technology Stack

##### Backend (Core Service)

- **Language**: Python 3.12+
- **Framework**: FastAPI (for REST API and WebSocket support)
- **Async Runtime**: asyncio with uvicorn
- **Task Queue**: Celery with Redis as broker
- **Process Management**: systemd (Linux) or Windows Service (Windows) or Launchd (macOS)

##### Memory System

- **Vector Database**: ChromaDB or Qdrant for semantic search
- **Relational Database**: PostgreSQL for structured data
- **Cache Layer**: Redis for fast access to frequent queries
- **ORM**: SQLAlchemy 2.0+ with async support

##### Agent Communication

- **Message Protocol**: gRPC for high-performance inter-agent communication
- **Message Queue**: RabbitMQ for asynchronous messaging
- **Service Discovery**: etcd
- **Serialization**: Protocol Buffers

##### MCP Integration

- **MCP SDK**: Official MCP Python SDK
- **Transport**: stdio and SSE (Server-Sent Events)
- **Tool Management**: Dynamic tool loading and registration

##### CLI Development

- **Framework**: Typer (modern Python CLI framework)
- **Interactive Mode**: Python Prompt Toolkit
- **Output Formatting**: Rich library for beautiful terminal output
- **Shell Integration**: Click-shell for persistent CLI session

##### GUI Development

- **Framework**: Tauri 2.0 (Rust backend + Web frontend)
- **Frontend Framework**: React 18+ with TypeScript
- **3D Graphics**: Three.js for globe visualization
- **Particle System**: Custom WebGL shaders for electric smoke effect
- **State Management**: Zustand or Redux Toolkit
- **UI Components**: Radix UI or Ant Design
- **Animation**: Framer Motion

##### Voice Recognition

- **Local Processing**: Whisper.cpp (OpenAI Whisper) for offline capability
- **Wake Word Detection**: Porcupine by Picovoice
- **Audio Processing**: PyAudio with noise cancellation
- **Natural Language Understanding**: spaCy or Rasa NLU

##### Development Tools

- **Version Control**: Git with GitFlow workflow
- **CI/CD**: GitHub Actions or GitLab CI
- **Testing**: pytest for backend, Jest for frontend, Playwright for E2E
- **Documentation**: Sphinx for API docs, Docusaurus for user docs
- **Monitoring**: Prometheus + Grafana
- **Logging**: structlog with ELK stack integration
- **Tracing**: OpenTelemetry with Jaeger for distributed tracing

##### Security

- **Authentication**: JWT tokens with refresh mechanism
- **Authorization**: Role-Based Access Control (RBAC)
- **Encryption**: TLS 1.3 for all network communication
- **Secrets Management**: HashiCorp Vault
- **API Rate Limiting**: Redis-based rate limiting

#### Development Plan

1. **Initial Setup** (Week 1-2)
   - Set up development environment with Docker Compose
   - Configure all base services (PostgreSQL, Redis, RabbitMQ)
   - Initialize project structure with proper separation of concerns
   - Set up CI/CD pipeline

2. **Memory System Implementation** (Week 3-4)
   - Design database schemas for both vector and relational storage
   - Implement CRUD operations with async support
   - Create semantic search functionality
   - Build caching layer for performance optimization

3. **Agent Coordination Protocol** (Week 5-6)
   - Define gRPC service definitions
   - Implement service discovery mechanism
   - Create agent registration and heartbeat system
   - Build message routing and load balancing

4. **MCP Integration** (Week 7-8)
   - Integrate MCP SDK
   - Implement core tool adapters
   - Create tool discovery and dynamic loading
   - Build error handling and retry mechanisms

5. **CLI Development** (Week 9-10)
   - Design command structure and help system
   - Implement core commands (query, agent management, tool control)
   - Add interactive mode with auto-completion
   - Create output formatting and progress indicators

6. **GUI Development** (Week 11-14)
   - Set up Tauri project with React frontend
   - Implement globe visualization with Three.js
   - Create particle system for electric smoke effect
   - Build system tray integration
   - Implement theme switching and preferences

7. **Voice Recognition Integration** (Week 15-16)
   - Set up Whisper.cpp for local processing
   - Implement wake word detection
   - Create voice activity detection (VAD)
   - Build command parsing and execution pipeline

8. **Integration and Testing** (Week 17-18)
   - Integrate all components
   - Write comprehensive test suites
   - Perform load testing and optimization
   - Conduct security audit

9. **Deployment** (Week 19-20)
   - Create installers for Windows, macOS, and Linux
   - Write deployment documentation
   - Set up update mechanism
   - Create user onboarding flow

10. **User Feedback and Iteration** (Ongoing)
    - Set up telemetry and crash reporting
    - Create feedback collection mechanism
    - Plan sprint cycles for continuous improvement
    - Maintain changelog and release notes

#### Minimum Viable Product (MVP)

- Basic CLI functionality for querying and managing agents
- Ability to load and execute MCP tools
- Local voice recognition for command execution
- Basic GUI with globe visualization and particle system

#### Performance Requirements

- **Startup Time**: < 3 seconds for service initialization
- **Memory Usage**: < 500MB baseline, < 1GB under load
- **Response Time**: < 100ms for local operations, < 500ms for MCP tool calls
- **Voice Recognition Latency**: < 300ms for wake word, < 1s for command recognition
- **GUI Frame Rate**: Consistent 60 FPS for animations

#### Scalability Considerations

- Support for horizontal scaling of research agents
- Database sharding for large memory stores
- CDN integration for GUI assets
- Multi-region deployment capability

---