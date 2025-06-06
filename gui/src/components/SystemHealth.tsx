import { useState, useEffect } from 'react';

interface SystemStatus {
  status: string;
  service: string;
  version: string;
  timestamp: string;
}

interface SystemHealthProps {
  onStatusUpdate: (status: Record<string, SystemStatus>) => void;
}

export const SystemHealth: React.FC<SystemHealthProps> = ({ onStatusUpdate }) => {
  const [isChecking, setIsChecking] = useState(false);

  const API_URLS = {
    memory: 'http://127.0.0.1:8080',
    agents: 'http://127.0.0.1:8081', 
    mcp: 'http://127.0.0.1:8082'
  };

  const checkSystemHealth = async () => {
    setIsChecking(true);
    const status: Record<string, SystemStatus> = {};
    
    for (const [service, url] of Object.entries(API_URLS)) {
      try {
        const response = await fetch(`${url}/api/v1/health`, {
          method: 'GET',
          headers: {
            'Accept': 'application/json',
          },
          signal: AbortSignal.timeout(5000) // 5 second timeout
        });
        
        if (response.ok) {
          const data = await response.json();
          status[service] = {
            status: 'healthy',
            service: data.service || service,
            version: data.version || '0.1.0',
            timestamp: data.timestamp || new Date().toISOString()
          };
        } else {
          status[service] = { 
            status: 'error', 
            service, 
            version: 'unknown',
            timestamp: new Date().toISOString()
          };
        }
      } catch (err) {
        console.warn(`Failed to connect to ${service}:`, err);
        status[service] = { 
          status: 'offline', 
          service, 
          version: 'unknown',
          timestamp: new Date().toISOString()
        };
      }
    }
    
    onStatusUpdate(status);
    setIsChecking(false);
  };

  useEffect(() => {
    checkSystemHealth();
    const interval = setInterval(checkSystemHealth, 30000); // Check every 30 seconds
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="system-health">
      <button 
        onClick={checkSystemHealth} 
        disabled={isChecking}
        className="refresh-button"
      >
        {isChecking ? '🔄 Checking...' : '🔄 Refresh Status'}
      </button>
    </div>
  );
};