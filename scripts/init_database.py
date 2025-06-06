#!/usr/bin/env python3
"""
Database initialization script for AI Assistant.
"""
import asyncio
import sys
from pathlib import Path

# Add backend to path
backend_path = Path(__file__).parent / "backend"
sys.path.insert(0, str(backend_path))

from backend.core.database import init_db
import structlog

logger = structlog.get_logger(__name__)


async def main():
    """Initialize the database."""
    try:
        logger.info("Starting database initialization...")
        await init_db()
        logger.info("Database initialization completed successfully!")
        
    except Exception as e:
        logger.error("Database initialization failed", error=str(e))
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())