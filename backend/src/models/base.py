"""
Base database model and configuration.
"""

from sqlalchemy import create_engine, MetaData
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings

# Create database engine
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {},
    poolclass=StaticPool if "sqlite" in settings.database_url else None,
    echo=settings.debug
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create base model class
Base = declarative_base()

# Metadata for migrations
metadata = MetaData()


def get_db():
    """Dependency to get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables():
    """Create all database tables."""
    Base.metadata.create_all(bind=engine)
    
    # Create additional indexes for performance
    # Note: Most indexes are created via model definitions, but we can add custom ones here if needed
    with engine.connect() as conn:
        # These indexes are already created via model definitions:
        # - idx_users_username (via unique=True)
        # - idx_workspaces_user_id (via index=True)
        # - idx_documents_workspace_id (via index=True)
        # - idx_documents_content_hash (via index=True)
        # - idx_document_chunks_document_id (via index=True)
        # - idx_document_chunks_workspace_id (via index=True)
        # - idx_processing_jobs_status (via index=True)
        # - idx_processing_jobs_workspace_id (via index=True)
        # - idx_progress_tracking_job_id (via index=True)
        # - idx_chat_sessions_workspace_id (via index=True)
        # - idx_chat_sessions_user_id (via index=True)
        # - idx_chat_messages_session_id (via index=True)
        pass


def drop_tables():
    """Drop all database tables."""
    Base.metadata.drop_all(bind=engine)