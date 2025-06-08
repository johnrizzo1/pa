"""
Database configuration and session management.
"""
import asyncio
from typing import AsyncGenerator

import structlog
from sqlalchemy import MetaData
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.pool import NullPool

from backend.core.config import settings

logger = structlog.get_logger(__name__)

# Create async engine with optimized connection pool
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=settings.DEBUG,
    poolclass=NullPool if settings.DEBUG else None,
    pool_pre_ping=True,
    pool_size=10,  # Adjust based on expected concurrent connections
    max_overflow=20,  # Allow additional connections when pool is full
    pool_timeout=30,  # Timeout for getting a connection from pool
    pool_recycle=1800,  # Recycle connections after 30 minutes
    connect_args={"timeout": 5},  # Connection timeout
)

# Create optimized session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,  # Disable autoflush for better performance
    autocommit=False,  # Explicit transaction control
)

# Create base class for models
metadata = MetaData()
Base = declarative_base(metadata=metadata)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Get database session with performance optimizations."""
    async with AsyncSessionLocal() as session:
        try:
            # Set execution options for better query performance
            session = session.execution_options(
                isolation_level="READ COMMITTED",  # Less strict isolation for better concurrency
                postgresql_readonly=False,  # Set to True for read-only operations
                postgresql_deferrable=False,  # Non-deferrable transactions
            )
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Initialize database tables."""
    try:
        async with engine.begin() as conn:
            # Import all models to ensure they are registered
            from backend.memory.models import MemoryEntry, MemoryCollection
            from backend.agents.models import Agent, AgentSession
            
            # Create all tables
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Database tables created successfully")
            
    except Exception as e:
        logger.error("Failed to initialize database", error=str(e))
        raise


async def close_db() -> None:
    """Close database connections."""
    await engine.dispose()
    logger.info("Database connections closed")


# Health check function with performance metrics
async def check_db_health() -> dict:
    """Check database connectivity and performance."""
    try:
        from sqlalchemy import text
        import time
        
        start_time = time.time()
        async with AsyncSessionLocal() as session:
            # Basic connectivity check
            await session.execute(text("SELECT 1"))
            
            # Get database statistics
            stats_query = text("""
                SELECT
                    pg_database_size(current_database()) as db_size,
                    (SELECT count(*) FROM pg_stat_activity) as connections,
                    (SELECT extract(epoch from now() - pg_postmaster_start_time())) as uptime
            """)
            
            result = await session.execute(stats_query)
            stats = result.mappings().first()
            
            # Calculate query latency
            latency = time.time() - start_time
            
            return {
                "status": "healthy",
                "latency_ms": round(latency * 1000, 2),
                "db_size_mb": round(stats["db_size"] / (1024 * 1024), 2) if stats and "db_size" in stats else None,
                "active_connections": stats["connections"] if stats and "connections" in stats else None,
                "uptime_seconds": stats["uptime"] if stats and "uptime" in stats else None
            }
    except Exception as e:
        logger.error("Database health check failed", error=str(e))
        return {
            "status": "unhealthy",
            "error": str(e)
        }