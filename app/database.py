"""
Database Configuration and Session Management

Handles SQLAlchemy engine creation, session management, and async database operations.
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import NullPool, QueuePool
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from app.config import settings
import logging

# ============================================================================
# Logging Configuration
# ============================================================================

logger = logging.getLogger(__name__)

# ============================================================================
# Declarative Base for ORM Models
# ============================================================================

# Base class for all ORM models - models should inherit from this
Base = declarative_base()


# ============================================================================
# Database Engine Setup
# ============================================================================

try:
    # Create sync engine for migrations and sync operations
    engine = create_engine(
        settings.database_url,
        echo=settings.db_echo,
        pool_pre_ping=True,  # Verify connections before using
        pool_size=10,
        max_overflow=20,
    )
    print("✅ Database engine created successfully")
except Exception as e:
    print(f"❌ Failed to create database engine: {str(e)}")
    raise


# ============================================================================
# Session Factory
# ============================================================================

# Create session factory with autocommit and autoflush disabled
# This gives us more control over transactions
SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


# ============================================================================
# Dependency for FastAPI
# ============================================================================

def get_db() -> Session:
    """
    Database session dependency for FastAPI routes.
    
    Yields a database session and ensures it's closed after use.
    
    Yields:
        Session: SQLAlchemy database session
    
    Examples:
        >>> @app.get("/items")
        >>> async def get_items(db: Session = Depends(get_db)):
        >>>     return db.query(Item).all()
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        logger.error(f"❌ Database session error: {str(e)}")
        db.rollback()
        raise
    finally:
        db.close()


# ============================================================================
# Async Database Engine (Future)
# ============================================================================

try:
    from sqlalchemy.ext.asyncio import create_async_engine
    
    # Create async engine for future async operations
    async_engine = create_async_engine(
        settings.database_url.replace("postgresql://", "postgresql+asyncpg://"),
        echo=settings.db_echo,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=20,
    )
    print("✅ Async database engine created successfully")
except Exception as e:
    print(f"⚠️  Async engine creation warning: {str(e)}")
    async_engine = None


# ============================================================================
# Async Session Factory
# ============================================================================

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


# ============================================================================
# Dependency Injection - Async Session
# ============================================================================

async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Async dependency function for FastAPI to inject async database sessions.
    
    Usage in routes:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_async_db)):
            result = await db.execute(select(Item))
            return result.scalars().all()
    
    Yields:
        AsyncSession: SQLAlchemy async database session
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            print(f"❌ Async database session error: {str(e)}")
            await session.rollback()
            raise
        finally:
            await session.close()


# ============================================================================
# Database Connection Verification
# ============================================================================

async def verify_async_database_connection() -> bool:
    """
    Verify that async database connection is working.
    
    Returns:
        bool: True if connection successful, False otherwise
    """
    try:
        async with AsyncSessionLocal() as session:
            await session.execute("SELECT 1")
        print("✅ Async database connection verified")
        return True
    except Exception as e:
        print(f"❌ Failed to verify async database connection: {str(e)}")
        return False


def verify_sync_database_connection() -> bool:
    """
    Verify that sync database connection is working.
    
    Returns:
        bool: True if connection successful, False otherwise
    """
    try:
        with SessionLocal() as session:
            session.execute("SELECT 1")
        print("✅ Sync database connection verified")
        return True
    except Exception as e:
        print(f"❌ Failed to verify sync database connection: {str(e)}")
        return False
