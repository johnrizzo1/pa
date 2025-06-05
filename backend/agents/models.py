"""
Database models for agent system.
"""
from datetime import datetime
from typing import Optional, Dict, Any, List
from uuid import uuid4
from enum import Enum

from sqlalchemy import Column, String, DateTime, Text, JSON, Boolean, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class AgentStatus(str, Enum):
    """Agent status enumeration."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    BUSY = "busy"
    ERROR = "error"
    OFFLINE = "offline"


class AgentType(str, Enum):
    """Agent type enumeration."""
    RESEARCH = "research"
    ANALYSIS = "analysis"
    COORDINATION = "coordination"
    TOOL_EXECUTOR = "tool_executor"
    MEMORY_MANAGER = "memory_manager"


class Agent(Base):
    """Agent model."""
    __tablename__ = "agents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(255), nullable=False)
    agent_type = Column(SQLEnum(AgentType), nullable=False)
    status = Column(SQLEnum(AgentStatus), default=AgentStatus.INACTIVE)
    
    # Configuration
    capabilities = Column(JSON, default=list)  # List of capabilities
    configuration = Column(JSON, default=dict)  # Agent-specific config
    
    # Connection info
    host = Column(String(255))
    port = Column(String(10))
    grpc_endpoint = Column(String(500))
    
    # Metadata
    description = Column(Text)
    version = Column(String(50))
    metadata = Column(JSON, default=dict)
    
    # Status tracking
    last_heartbeat = Column(DateTime(timezone=True))
    last_task_completed = Column(DateTime(timezone=True))
    error_count = Column(String(10), default="0")
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    sessions = relationship("AgentSession", back_populates="agent", cascade="all, delete-orphan")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "name": self.name,
            "type": self.agent_type.value if self.agent_type else None,
            "status": self.status.value if self.status else None,
            "capabilities": self.capabilities or [],
            "configuration": self.configuration or {},
            "host": self.host,
            "port": self.port,
            "grpc_endpoint": self.grpc_endpoint,
            "description": self.description,
            "version": self.version,
            "metadata": self.metadata or {},
            "last_heartbeat": self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            "last_task_completed": self.last_task_completed.isoformat() if self.last_task_completed else None,
            "error_count": self.error_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class AgentSession(Base):
    """Agent session model for tracking active sessions."""
    __tablename__ = "agent_sessions"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    session_token = Column(String(255), unique=True, nullable=False)
    
    # Session info
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    ended_at = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True)
    
    # Task tracking
    tasks_completed = Column(String(10), default="0")
    tasks_failed = Column(String(10), default="0")
    
    # Relationships
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"), nullable=False)
    agent = relationship("Agent", back_populates="sessions")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "session_token": self.session_token,
            "agent_id": str(self.agent_id),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "is_active": self.is_active,
            "tasks_completed": self.tasks_completed,
            "tasks_failed": self.tasks_failed,
        }