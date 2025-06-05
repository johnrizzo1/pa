"""
Database models for memory system.
"""
from datetime import datetime
from typing import Optional, Dict, Any
from uuid import uuid4

from sqlalchemy import Column, String, DateTime, Text, JSON, Float, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from core.database import Base


class MemoryCollection(Base):
    """Memory collection model."""
    __tablename__ = "memory_collections"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    name = Column(String(255), nullable=False, unique=True)
    description = Column(Text)
    metadata = Column(JSON, default=dict)
    
    # Agent relationship
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    memories = relationship("MemoryEntry", back_populates="collection", cascade="all, delete-orphan")


class MemoryEntry(Base):
    """Memory entry model."""
    __tablename__ = "memory_entries"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid4)
    content = Column(Text, nullable=False)
    summary = Column(Text)
    embedding_id = Column(String(255))  # Reference to vector database
    similarity_score = Column(Float)  # For search results
    
    # Metadata
    source = Column(String(100))  # user_input, agent_research, etc.
    memory_type = Column(String(100), default="general")  # Type of memory
    tags = Column(JSON, default=list)
    metadata = Column(JSON, default=dict)
    importance_score = Column(Float, default=0.5)  # Importance score for ranking
    
    # Relationships
    collection_id = Column(UUID(as_uuid=True), ForeignKey("memory_collections.id"))
    collection = relationship("MemoryCollection", back_populates="memories")
    
    # Agent relationship
    agent_id = Column(UUID(as_uuid=True), ForeignKey("agents.id"))
    session_id = Column(String(255))  # Session identifier
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    accessed_at = Column(DateTime(timezone=True))
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "id": str(self.id),
            "content": self.content,
            "summary": self.summary,
            "source": self.source,
            "tags": self.tags or [],
            "metadata": self.metadata or {},
            "collection_id": str(self.collection_id) if self.collection_id else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "accessed_at": self.accessed_at.isoformat() if self.accessed_at else None,
        }