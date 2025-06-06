"""
Database migration script to add load testing tables.

This script creates the necessary tables for the load testing dashboard:
- load_test_runs: Main test run records
- service_metrics: Aggregated metrics per service
- request_metrics: Individual request metrics
- load_test_templates: Reusable test configurations
"""

import asyncio
import sys
from pathlib import Path

# Add the project root to the Python path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import text
from backend.core.database import get_engine
from backend.load_testing.models import LoadTestRun, ServiceMetrics, RequestMetrics, LoadTestTemplate
import structlog

logger = structlog.get_logger(__name__)


async def create_load_testing_tables():
    """Create all load testing tables."""
    engine = get_engine()
    
    try:
        # Import the models to ensure they're registered with SQLAlchemy
        from backend.load_testing.models import Base
        
        # Create all tables
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            
        logger.info("Load testing tables created successfully")
        
        # Verify tables were created
        async with engine.begin() as conn:
            result = await conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('load_test_runs', 'service_metrics', 'request_metrics', 'load_test_templates')
                ORDER BY table_name;
            """))
            
            tables = [row[0] for row in result.fetchall()]
            logger.info("Created tables", tables=tables)
            
            if len(tables) == 4:
                logger.info("All load testing tables created successfully")
            else:
                logger.warning("Some tables may not have been created", expected=4, actual=len(tables))
                
    except Exception as e:
        logger.error("Failed to create load testing tables", error=str(e))
        raise
    finally:
        await engine.dispose()


async def drop_load_testing_tables():
    """Drop all load testing tables (for rollback)."""
    engine = get_engine()
    
    try:
        async with engine.begin() as conn:
            # Drop tables in reverse order to handle foreign key constraints
            await conn.execute(text("DROP TABLE IF EXISTS request_metrics CASCADE;"))
            await conn.execute(text("DROP TABLE IF EXISTS service_metrics CASCADE;"))
            await conn.execute(text("DROP TABLE IF EXISTS load_test_templates CASCADE;"))
            await conn.execute(text("DROP TABLE IF EXISTS load_test_runs CASCADE;"))
            
        logger.info("Load testing tables dropped successfully")
        
    except Exception as e:
        logger.error("Failed to drop load testing tables", error=str(e))
        raise
    finally:
        await engine.dispose()


async def verify_tables_exist():
    """Verify that all load testing tables exist."""
    engine = get_engine()
    
    try:
        async with engine.begin() as conn:
            result = await conn.execute(text("""
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_schema = 'public' 
                AND table_name IN ('load_test_runs', 'service_metrics', 'request_metrics', 'load_test_templates')
                ORDER BY table_name;
            """))
            
            tables = [row[0] for row in result.fetchall()]
            expected_tables = ['load_test_runs', 'load_test_templates', 'request_metrics', 'service_metrics']
            
            missing_tables = set(expected_tables) - set(tables)
            if missing_tables:
                logger.error("Missing tables", missing=list(missing_tables))
                return False
            else:
                logger.info("All load testing tables exist", tables=tables)
                return True
                
    except Exception as e:
        logger.error("Failed to verify tables", error=str(e))
        return False
    finally:
        await engine.dispose()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Load Testing Database Migration")
    parser.add_argument("action", choices=["create", "drop", "verify"], 
                       help="Action to perform")
    
    args = parser.parse_args()
    
    if args.action == "create":
        asyncio.run(create_load_testing_tables())
    elif args.action == "drop":
        asyncio.run(drop_load_testing_tables())
    elif args.action == "verify":
        result = asyncio.run(verify_tables_exist())
        sys.exit(0 if result else 1)