"""
Security logging module for the AI Assistant.
Provides comprehensive security event logging and monitoring.
"""

import json
import time
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union
import uuid

import structlog

# Setup logging
logger = structlog.get_logger(__name__)


class SecurityEventType(str, Enum):
    """Security event types for categorization."""
    AUTH_SUCCESS = "auth_success"
    AUTH_FAILURE = "auth_failure"
    ACCESS_DENIED = "access_denied"
    TOKEN_ISSUED = "token_issued"
    TOKEN_REVOKED = "token_revoked"
    TOKEN_REFRESH = "token_refresh"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    ADMIN_ACTION = "admin_action"
    CONFIG_CHANGE = "config_change"
    DATA_ACCESS = "data_access"
    DATA_MODIFICATION = "data_modification"
    SYSTEM_ERROR = "system_error"
    VALIDATION_FAILURE = "validation_failure"


class SecurityEventSeverity(str, Enum):
    """Security event severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class SecurityEvent:
    """Security event data structure."""
    
    def __init__(
        self,
        event_type: SecurityEventType,
        message: str,
        severity: SecurityEventSeverity = SecurityEventSeverity.INFO,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        resource: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize a security event.
        
        Args:
            event_type: Type of security event
            message: Event description
            severity: Event severity level
            user_id: ID of the user involved (if applicable)
            ip_address: Source IP address (if applicable)
            resource: Resource being accessed (if applicable)
            details: Additional event details
        """
        self.id = str(uuid.uuid4())
        self.timestamp = datetime.utcnow().isoformat()
        self.event_type = event_type
        self.message = message
        self.severity = severity
        self.user_id = user_id
        self.ip_address = ip_address
        self.resource = resource
        self.details = details or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary."""
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "event_type": self.event_type,
            "message": self.message,
            "severity": self.severity,
            "user_id": self.user_id,
            "ip_address": self.ip_address,
            "resource": self.resource,
            "details": self.details,
        }
    
    def to_json(self) -> str:
        """Convert event to JSON string."""
        return json.dumps(self.to_dict())


class SecurityLogger:
    """
    Security event logger.
    Provides methods for logging various security events.
    """
    
    def __init__(self):
        """Initialize the security logger."""
        self.logger = logger
    
    def log_event(self, event: SecurityEvent):
        """
        Log a security event.
        
        Args:
            event: Security event to log
        """
        # Log to structlog with appropriate level
        log_method = self._get_log_method(event.severity)
        log_method(
            event.message,
            event_id=event.id,
            event_type=event.event_type,
            user_id=event.user_id,
            ip_address=event.ip_address,
            resource=event.resource,
            **event.details
        )
    
    def _get_log_method(self, severity: SecurityEventSeverity):
        """Get the appropriate logging method based on severity."""
        if severity == SecurityEventSeverity.CRITICAL:
            return self.logger.critical
        elif severity == SecurityEventSeverity.HIGH:
            return self.logger.error
        elif severity == SecurityEventSeverity.MEDIUM:
            return self.logger.warning
        elif severity == SecurityEventSeverity.LOW:
            return self.logger.info
        else:
            return self.logger.debug
    
    def log_auth_success(self, user_id: str, ip_address: str, details: Optional[Dict[str, Any]] = None):
        """Log successful authentication."""
        event = SecurityEvent(
            event_type=SecurityEventType.AUTH_SUCCESS,
            message=f"Authentication successful for user {user_id}",
            severity=SecurityEventSeverity.INFO,
            user_id=user_id,
            ip_address=ip_address,
            details=details,
        )
        self.log_event(event)
    
    def log_auth_failure(self, user_id: str, ip_address: str, reason: str, details: Optional[Dict[str, Any]] = None):
        """Log failed authentication."""
        event = SecurityEvent(
            event_type=SecurityEventType.AUTH_FAILURE,
            message=f"Authentication failed for user {user_id}: {reason}",
            severity=SecurityEventSeverity.MEDIUM,
            user_id=user_id,
            ip_address=ip_address,
            details=details or {"reason": reason},
        )
        self.log_event(event)
    
    def log_access_denied(
        self,
        user_id: str,
        ip_address: str,
        resource: str,
        required_permission: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        """Log access denied event."""
        event = SecurityEvent(
            event_type=SecurityEventType.ACCESS_DENIED,
            message=f"Access denied for user {user_id} to resource {resource}",
            severity=SecurityEventSeverity.MEDIUM,
            user_id=user_id,
            ip_address=ip_address,
            resource=resource,
            details=details or {"required_permission": required_permission},
        )
        self.log_event(event)
    
    def log_token_issued(self, user_id: str, ip_address: str, token_id: str, details: Optional[Dict[str, Any]] = None):
        """Log token issuance."""
        event = SecurityEvent(
            event_type=SecurityEventType.TOKEN_ISSUED,
            message=f"Token issued for user {user_id}",
            severity=SecurityEventSeverity.INFO,
            user_id=user_id,
            ip_address=ip_address,
            details=details or {"token_id": token_id},
        )
        self.log_event(event)
    
    def log_token_revoked(self, user_id: str, token_id: str, details: Optional[Dict[str, Any]] = None):
        """Log token revocation."""
        event = SecurityEvent(
            event_type=SecurityEventType.TOKEN_REVOKED,
            message=f"Token revoked for user {user_id}",
            severity=SecurityEventSeverity.INFO,
            user_id=user_id,
            details=details or {"token_id": token_id},
        )
        self.log_event(event)
    
    def log_rate_limit_exceeded(self, ip_address: str, endpoint: str, details: Optional[Dict[str, Any]] = None):
        """Log rate limit exceeded event."""
        event = SecurityEvent(
            event_type=SecurityEventType.RATE_LIMIT_EXCEEDED,
            message=f"Rate limit exceeded for IP {ip_address} on endpoint {endpoint}",
            severity=SecurityEventSeverity.MEDIUM,
            ip_address=ip_address,
            resource=endpoint,
            details=details,
        )
        self.log_event(event)
    
    def log_suspicious_activity(
        self,
        ip_address: str,
        activity: str,
        severity: SecurityEventSeverity = SecurityEventSeverity.HIGH,
        user_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        """Log suspicious activity."""
        event = SecurityEvent(
            event_type=SecurityEventType.SUSPICIOUS_ACTIVITY,
            message=f"Suspicious activity detected: {activity}",
            severity=severity,
            user_id=user_id,
            ip_address=ip_address,
            details=details or {"activity": activity},
        )
        self.log_event(event)
    
    def log_admin_action(
        self,
        user_id: str,
        action: str,
        target: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        """Log administrative action."""
        event = SecurityEvent(
            event_type=SecurityEventType.ADMIN_ACTION,
            message=f"Admin action: {action} on {target} by user {user_id}",
            severity=SecurityEventSeverity.INFO,
            user_id=user_id,
            resource=target,
            details=details or {"action": action},
        )
        self.log_event(event)
    
    def log_data_access(
        self,
        user_id: str,
        resource: str,
        operation: str,
        details: Optional[Dict[str, Any]] = None,
    ):
        """Log data access event."""
        event = SecurityEvent(
            event_type=SecurityEventType.DATA_ACCESS,
            message=f"Data access: {operation} on {resource} by user {user_id}",
            severity=SecurityEventSeverity.INFO,
            user_id=user_id,
            resource=resource,
            details=details or {"operation": operation},
        )
        self.log_event(event)


# Create global instance
security_logger = SecurityLogger()


def get_security_logger() -> SecurityLogger:
    """Get the security logger instance."""
    return security_logger