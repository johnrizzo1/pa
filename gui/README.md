# AI Assistant GUI

A modern desktop application built with Tauri and React that provides a beautiful interface for the AI Assistant system.

## Features

### 🎨 Modern Design
- **Glassmorphism UI**: Beautiful translucent design with backdrop filters
- **Responsive Layout**: Works perfectly on desktop and mobile devices
- **Smooth Animations**: Elegant transitions and hover effects
- **Dark/Light Adaptive**: Gradient backgrounds with high contrast text

### 🔧 System Integration
- **Real-time Monitoring**: Live system health checks every 30 seconds
- **Multi-service Support**: Connects to Memory, Agents, and MCP systems
- **Error Handling**: Comprehensive error handling with user feedback
- **API Integration**: Full REST API integration with all backend services

### 📱 User Interface
- **Dashboard**: System overview with health indicators and quick stats
- **Memory System**: Create, view, and manage memory entries
- **Agent System**: Monitor agents, their status, and capabilities
- **MCP Integration**: Interface for Model Context Protocol tools and resources

## Technology Stack

- **Frontend**: React 18 + TypeScript
- **Desktop Framework**: Tauri 2.0
- **Build Tool**: Vite
- **Styling**: Modern CSS with glassmorphism effects
- **Package Manager**: npm
- **Backend Communication**: Native fetch API

## Prerequisites

- Node.js 22+
- Rust (installed via devenv)
- System dependencies (installed via devenv):
  - webkit2gtk_4_1
  - gtk3
  - cairo
  - gdk-pixbuf
  - glib
  - dbus
  - openssl_3
  - librsvg
  - libsoup_3

## Installation

1. **Install dependencies**:
   ```bash
   npm install
   ```

2. **Start development server**:
   ```bash
   npm run dev
   ```
   The web interface will be available at http://localhost:1420

3. **Run desktop app in development**:
   ```bash
   npm run tauri dev
   ```

## Building for Production

### Web Build
```bash
npm run build
```

### Desktop App Build
```bash
npm run tauri build
```

## Project Structure

```
gui/
├── src/
│   ├── components/          # React components
│   │   └── SystemHealth.tsx # System health monitoring
│   ├── App.tsx             # Main application component
│   ├── App.css             # Application styles
│   ├── main.tsx            # React entry point
│   └── vite-env.d.ts       # TypeScript definitions
├── src-tauri/              # Tauri backend
│   ├── src/
│   │   ├── main.rs         # Rust main entry
│   │   └── lib.rs          # Rust library code
│   ├── Cargo.toml          # Rust dependencies
│   ├── tauri.conf.json     # Tauri configuration
│   └── build.rs            # Build script
├── public/                 # Static assets
├── package.json            # Node.js dependencies
└── README.md              # This file
```

## API Integration

The GUI connects to three backend services:

### Memory System (Port 8080)
- **Health Check**: `GET /api/v1/health`
- **List Memories**: `GET /api/v1/memory/entries`
- **Create Memory**: `POST /api/v1/memory/entries`
- **Get Memory**: `GET /api/v1/memory/entries/{id}`

### Agent System (Port 8081)
- **Health Check**: `GET /api/v1/health`
- **List Agents**: `GET /api/v1/agents`
- **Register Agent**: `POST /api/v1/agents`
- **Agent Status**: `GET /api/v1/agents/{id}`

### MCP Integration (Port 8082)
- **Health Check**: `GET /api/v1/health`
- **List Tools**: `GET /api/v1/mcp/tools`
- **Execute Tool**: `POST /api/v1/mcp/tools/execute`
- **List Resources**: `GET /api/v1/mcp/resources`

## Configuration

### Backend URLs
The GUI is configured to connect to backend services on:
- Memory System: `http://127.0.0.2:8080`
- Agent System: `http://127.0.0.2:8081`
- MCP Integration: `http://127.0.0.2:8082`

### Tauri Configuration
Key settings in `src-tauri/tauri.conf.json`:
- **Window Size**: 800x600 (default)
- **Dev URL**: http://localhost:1420
- **Build Command**: `npm run build`
- **Dev Command**: `npm run dev`

## Development

### Adding New Components
1. Create component in `src/components/`
2. Export from component file
3. Import and use in `App.tsx`

### Adding New API Endpoints
1. Add endpoint URL to API_URLS object
2. Create fetch function with error handling
3. Update TypeScript interfaces as needed

### Styling Guidelines
- Use CSS custom properties for theming
- Follow glassmorphism design patterns
- Ensure responsive design with CSS Grid/Flexbox
- Add smooth transitions for interactive elements

## Troubleshooting

### Common Issues

1. **Build Fails**: Ensure all system dependencies are installed via devenv
2. **API Connection Fails**: Verify backend services are running on correct ports
3. **Desktop App Won't Start**: Check Rust compilation and system libraries

### Debug Mode
Run with debug logging:
```bash
RUST_LOG=debug npm run tauri dev
```

### System Dependencies
If you encounter missing system libraries, ensure devenv is properly configured:
```bash
direnv reload
```

## Contributing

1. Follow TypeScript best practices
2. Maintain responsive design principles
3. Add proper error handling for all API calls
4. Update documentation for new features
5. Test on multiple screen sizes

## License

This project is part of the AI Assistant system and follows the same licensing terms.
