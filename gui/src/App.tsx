import { useState, useEffect } from "react";
import { invoke } from "@tauri-apps/api/core";
import "./App.css";
import LoadTestingDashboard from "./components/LoadTestingDashboard";

// Types for our API responses
interface SystemStatus {
  status: string;
  service: string;
  version: string;
  timestamp: string;
}

interface MemoryEntry {
  id: string;
  content: string;
  metadata?: Record<string, any>;
  created_at: string;
}

interface Agent {
  id: string;
  name: string;
  type: string;
  status: string;
  capabilities: string[];
}

function App() {
  const [activeTab, setActiveTab] = useState<'dashboard' | 'memory' | 'agents' | 'mcp' | 'load-testing'>('dashboard');
  const [systemStatus, setSystemStatus] = useState<Record<string, SystemStatus>>({});
  const [memories, setMemories] = useState<MemoryEntry[]>([]);
  const [agents, setAgents] = useState<Agent[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Backend API URLs
  const API_URLS = {
    memory: 'http://127.0.0.1:8080',
    agents: 'http://127.0.0.1:8081', 
    mcp: 'http://127.0.0.1:8082'
  };

  // Check system health
  const checkSystemHealth = async () => {
    setLoading(true);
    const status: Record<string, SystemStatus> = {};
    
    for (const [service, url] of Object.entries(API_URLS)) {
      try {
        const response = await fetch(`${url}/api/v1/health`);
        if (response.ok) {
          status[service] = await response.json();
        } else {
          status[service] = { 
            status: 'error', 
            service, 
            version: 'unknown',
            timestamp: new Date().toISOString()
          };
        }
      } catch (err) {
        status[service] = { 
          status: 'offline', 
          service, 
          version: 'unknown',
          timestamp: new Date().toISOString()
        };
      }
    }
    
    setSystemStatus(status);
    setLoading(false);
  };

  // Load memories
  const loadMemories = async () => {
    try {
      const response = await fetch(`${API_URLS.memory}/api/v1/memory/entries?limit=10`);
      if (response.ok) {
        const data = await response.json();
        setMemories(data.entries || []);
      }
    } catch (err) {
      console.error('Failed to load memories:', err);
    }
  };

  // Load agents
  const loadAgents = async () => {
    try {
      const response = await fetch(`${API_URLS.agents}/api/v1/agents`);
      if (response.ok) {
        const data = await response.json();
        setAgents(data.agents || []);
      }
    } catch (err) {
      console.error('Failed to load agents:', err);
    }
  };

  // Create new memory
  const createMemory = async (content: string) => {
    try {
      const response = await fetch(`${API_URLS.memory}/api/v1/memory/entries`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ content, metadata: {} })
      });
      if (response.ok) {
        loadMemories(); // Refresh the list
      }
    } catch (err) {
      setError('Failed to create memory');
    }
  };

  useEffect(() => {
    checkSystemHealth();
    loadMemories();
    loadAgents();
  }, []);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy': return '#10b981';
      case 'error': return '#ef4444';
      case 'offline': return '#6b7280';
      default: return '#f59e0b';
    }
  };

  return (
    <div className="app">
      <header className="app-header">
        <h1>🤖 AI Assistant</h1>
        <nav className="nav-tabs">
          {(['dashboard', 'memory', 'agents', 'mcp', 'load-testing'] as const).map(tab => (
            <button
              key={tab}
              className={`nav-tab ${activeTab === tab ? 'active' : ''}`}
              onClick={() => setActiveTab(tab)}
            >
              {tab === 'load-testing' ? 'Load Testing' : tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </nav>
      </header>

      <main className="app-main">
        {activeTab === 'dashboard' && (
          <div className="dashboard">
            <h2>System Status</h2>
            <div className="status-grid">
              {Object.entries(systemStatus).map(([service, status]) => (
                <div key={service} className="status-card">
                  <div className="status-header">
                    <h3>{service.charAt(0).toUpperCase() + service.slice(1)}</h3>
                    <div 
                      className="status-indicator"
                      style={{ backgroundColor: getStatusColor(status.status) }}
                    />
                  </div>
                  <p>Status: {status.status}</p>
                  <p>Version: {status.version}</p>
                  <small>{new Date(status.timestamp).toLocaleString()}</small>
                </div>
              ))}
            </div>
            
            <div className="quick-stats">
              <div className="stat-card">
                <h3>Memories</h3>
                <div className="stat-number">{memories.length}</div>
              </div>
              <div className="stat-card">
                <h3>Active Agents</h3>
                <div className="stat-number">{agents.filter(a => a.status === 'active').length}</div>
              </div>
              <div className="stat-card">
                <h3>Total Agents</h3>
                <div className="stat-number">{agents.length}</div>
              </div>
            </div>
          </div>
        )}

        {activeTab === 'memory' && (
          <div className="memory-section">
            <h2>Memory System</h2>
            <div className="memory-controls">
              <input
                type="text"
                placeholder="Add new memory..."
                onKeyPress={(e) => {
                  if (e.key === 'Enter') {
                    createMemory(e.currentTarget.value);
                    e.currentTarget.value = '';
                  }
                }}
                className="memory-input"
              />
            </div>
            <div className="memory-list">
              {memories.map(memory => (
                <div key={memory.id} className="memory-card">
                  <p>{memory.content}</p>
                  <small>{new Date(memory.created_at).toLocaleString()}</small>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'agents' && (
          <div className="agents-section">
            <h2>Agent System</h2>
            <div className="agents-grid">
              {agents.map(agent => (
                <div key={agent.id} className="agent-card">
                  <h3>{agent.name}</h3>
                  <p>Type: {agent.type}</p>
                  <p>Status: <span className={`status ${agent.status}`}>{agent.status}</span></p>
                  <div className="capabilities">
                    {agent.capabilities.map(cap => (
                      <span key={cap} className="capability-tag">{cap}</span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'mcp' && (
          <div className="mcp-section">
            <h2>MCP Integration</h2>
            <p>Model Context Protocol tools and resources will be displayed here.</p>
          </div>
        )}

        {activeTab === 'load-testing' && (
          <LoadTestingDashboard />
        )}
      </main>

      {error && (
        <div className="error-toast">
          {error}
          <button onClick={() => setError(null)}>×</button>
        </div>
      )}

      {loading && <div className="loading-spinner">Loading...</div>}
    </div>
  );
}

export default App;
