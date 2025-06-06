"""
Load Testing Database Models

SQLAlchemy models for storing load testing metrics, results, and analysis data.
"""

from datetime import datetime
from typing import Dict, Any, Optional
from uuid import uuid4

from sqlalchemy import Column, String, Integer, Float, DateTime, JSON, ForeignKey, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from pydantic import BaseModel, Field

from backend.core.database import Base


class LoadTestRun(Base):
    """Model for storing load test run information and aggregated results."""
    
    __tablename__ = "load_test_runs"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text)
    
    # Test configuration
    concurrent_users = Column(Integer, nullable=False)
    duration_seconds = Column(Integer, nullable=False)
    ramp_up_seconds = Column(Integer, default=0)
    
    # Test execution timing
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime)
    
    # Aggregated metrics
    total_requests = Column(Float, default=0)
    successful_requests = Column(Float, default=0)
    failed_requests = Column(Float, default=0)
    error_rate = Column(Float, default=0)
    
    # Response time metrics (milliseconds)
    avg_response_time = Column(Float, default=0)
    min_response_time = Column(Float, default=0)
    max_response_time = Column(Float, default=0)
    p50_response_time = Column(Float, default=0)
    p95_response_time = Column(Float, default=0)
    p99_response_time = Column(Float, default=0)
    
    # Throughput metrics
    requests_per_second = Column(Float, default=0)
    
    # Configuration and analysis data
    config = Column(JSON)  # Full test configuration
    bottleneck_analysis = Column(JSON)  # Bottleneck analysis results
    optimization_suggestions = Column(JSON)  # Performance recommendations
    
    # Test status
    status = Column(String, default="running")  # running, completed, failed, cancelled
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    service_metrics = relationship("ServiceMetrics", back_populates="test_run", cascade="all, delete-orphan")
    request_metrics = relationship("RequestMetrics", back_populates="test_run", cascade="all, delete-orphan")


class ServiceMetrics(Base):
    """Model for storing service-specific performance metrics."""
    
    __tablename__ = "service_metrics"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    test_run_id = Column(String, ForeignKey("load_test_runs.id"), nullable=False)
    
    # Service identification
    service_name = Column(String, nullable=False)  # memory, agents, mcp
    service_url = Column(String)
    
    # Request metrics
    total_requests = Column(Integer, default=0)
    successful_requests = Column(Integer, default=0)
    failed_requests = Column(Integer, default=0)
    error_rate = Column(Float, default=0)
    success_rate = Column(Float, default=0)
    
    # Response time metrics (milliseconds)
    avg_response_time = Column(Float, default=0)
    min_response_time = Column(Float, default=0)
    max_response_time = Column(Float, default=0)
    p50_response_time = Column(Float, default=0)
    p95_response_time = Column(Float, default=0)
    p99_response_time = Column(Float, default=0)
    
    # Throughput metrics
    requests_per_second = Column(Float, default=0)
    
    # Endpoint breakdown
    endpoint_breakdown = Column(JSON)  # Per-endpoint statistics
    
    # Error analysis
    errors_by_status_code = Column(JSON)  # HTTP status code distribution
    error_details = Column(JSON)  # Detailed error information
    
    # Metadata
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    test_run = relationship("LoadTestRun", back_populates="service_metrics")


class RequestMetrics(Base):
    """Model for storing individual request metrics (for detailed analysis)."""
    
    __tablename__ = "request_metrics"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    test_run_id = Column(String, ForeignKey("load_test_runs.id"), nullable=False)
    
    # Request identification
    service = Column(String, nullable=False)
    endpoint = Column(String, nullable=False)
    method = Column(String, nullable=False)
    
    # Response metrics
    status_code = Column(Integer, nullable=False)
    response_time_ms = Column(Float, nullable=False)
    
    # Request/Response sizes
    payload_size = Column(Integer, default=0)
    response_size = Column(Integer, default=0)
    
    # Error information
    error = Column(Text)
    
    # Timing
    timestamp = Column(DateTime, nullable=False)
    
    # Additional metadata
    user_id = Column(String)  # Simulated user ID
    request_metadata = Column(JSON)  # Additional request metadata
    
    # Relationships
    test_run = relationship("LoadTestRun", back_populates="request_metrics")


class LoadTestTemplate(Base):
    """Model for storing reusable load test configurations."""
    
    __tablename__ = "load_test_templates"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    name = Column(String, nullable=False, unique=True)
    description = Column(Text)
    
    # Template configuration
    config = Column(JSON, nullable=False)
    
    # Template metadata
    is_default = Column(Boolean, default=False)
    created_by = Column(String)
    tags = Column(JSON)  # Array of tags for categorization
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Pydantic models for API serialization
class LoadTestRunCreate(BaseModel):
    """Schema for creating a new load test run."""
    name: str = Field(..., description="Name of the load test")
    description: Optional[str] = Field(None, description="Description of the test")
    concurrent_users: int = Field(..., ge=1, le=1000, description="Number of concurrent users")
    duration_seconds: int = Field(..., ge=10, le=3600, description="Test duration in seconds")
    ramp_up_seconds: int = Field(0, ge=0, le=300, description="Ramp-up time in seconds")
    config: Dict[str, Any] = Field(..., description="Full test configuration")


class LoadTestRunResponse(BaseModel):
    """Schema for load test run responses."""
    id: str
    name: str
    description: Optional[str]
    concurrent_users: int
    duration_seconds: int
    ramp_up_seconds: int
    start_time: datetime
    end_time: Optional[datetime]
    total_requests: float
    successful_requests: float
    failed_requests: float
    error_rate: float
    avg_response_time: float
    p95_response_time: float
    p99_response_time: float
    requests_per_second: float
    status: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class ServiceMetricsResponse(BaseModel):
    """Schema for service metrics responses."""
    id: str
    service_name: str
    total_requests: int
    successful_requests: int
    error_rate: float
    success_rate: float
    avg_response_time: float
    min_response_time: float
    max_response_time: float
    p95_response_time: float
    requests_per_second: float
    endpoint_breakdown: Optional[Dict[str, Any]]
    errors_by_status_code: Optional[Dict[str, Any]]
    
    class Config:
        from_attributes = True


class LoadTestSummary(BaseModel):
    """Schema for load test summary statistics."""
    total_tests: int
    successful_tests: int
    failed_tests: int
    avg_success_rate: float
    avg_response_time: float
    avg_throughput: float
    recent_tests: list[LoadTestRunResponse]


class LoadTestComparison(BaseModel):
    """Schema for comparing multiple load test runs."""
    test_runs: list[LoadTestRunResponse]
    comparison_metrics: Dict[str, Any]
    performance_trends: Dict[str, Any]
    recommendations: list[str]


class LoadTestTemplateCreate(BaseModel):
    """Schema for creating load test templates."""
    name: str = Field(..., description="Template name")
    description: Optional[str] = Field(None, description="Template description")
    config: Dict[str, Any] = Field(..., description="Template configuration")
    tags: Optional[list[str]] = Field(None, description="Template tags")


class LoadTestTemplateResponse(BaseModel):
    """Schema for load test template responses."""
    id: str
    name: str
    description: Optional[str]
    config: Dict[str, Any]
    is_default: bool
    tags: Optional[list[str]]
    created_at: datetime
    
    class Config:
        from_attributes = True