"""
Agent enumerations (standalone, no database dependencies).
"""
from enum import Enum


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


class TaskStatus(str, Enum):
    """Task status enumeration."""
    PENDING = "pending"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskPriority(str, Enum):
    """Task priority enumeration."""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"