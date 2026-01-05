"""
Unit tests for queue service functionality.
"""

import pytest
import sys
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User, Workspace, Document
from services.queue_service import QueueService, JobStatus, JobType


@contextmanager
def test_database():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        session = SessionLocal()
        yield session
    finally:
        session.close()


def test_basic_job_enqueue_and_retrieve():
    """Test basic job enqueue and retrieve functionality."""
    with test_database() as db:
        # Create test data
        user = User(
            id=str(uuid4()),
            username="testuser",
            password_hash="dummy_hash",
            is_admin=False
        )
        db.add(user)
        
        workspace = Workspace(
            id=str(uuid4()),
            name="Test Workspace",
            description="Test workspace",
            user_id=user.id
        )
        db.add(workspace)
        
        document = Document(
            id=str(uuid4()),
            filename="test.pdf",
            original_filename="test.pdf",
            file_type="pdf",
            file_size=1024,
            content_hash="dummy_hash",
            upload_path="/tmp/test.pdf",
            workspace_id=workspace.id
        )
        db.add(document)
        db.commit()
        
        # Test queue service
        queue_service = QueueService(db)
        
        # Enqueue a job
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        assert job is not None
        assert job.status == JobStatus.PENDING.value
        assert job.document_id == document.id
        assert job.workspace_id == workspace.id
        
        # Retrieve the job
        retrieved_job = queue_service.get_next_job()
        assert retrieved_job is not None
        assert retrieved_job.id == job.id
        assert retrieved_job.status == JobStatus.RUNNING.value
        
        # No more jobs should be available
        next_job = queue_service.get_next_job()
        assert next_job is None


def test_queue_stats():
    """Test queue statistics functionality."""
    with test_database() as db:
        # Create test data
        user = User(
            id=str(uuid4()),
            username="testuser",
            password_hash="dummy_hash",
            is_admin=False
        )
        db.add(user)
        
        workspace = Workspace(
            id=str(uuid4()),
            name="Test Workspace",
            description="Test workspace",
            user_id=user.id
        )
        db.add(workspace)
        db.commit()
        
        queue_service = QueueService(db)
        
        # Initial stats
        stats = queue_service.get_queue_stats()
        assert stats['pending'] == 0
        assert stats['running'] == 0
        assert stats['completed'] == 0
        assert stats['failed'] == 0
        
        # Add some jobs
        for i in range(3):
            document = Document(
                id=str(uuid4()),
                filename=f"test{i}.pdf",
                original_filename=f"test{i}.pdf",
                file_type="pdf",
                file_size=1024,
                content_hash=f"dummy_hash_{i}",
                upload_path=f"/tmp/test{i}.pdf",
                workspace_id=workspace.id
            )
            db.add(document)
            db.commit()
            
            queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
        
        # Check stats
        stats = queue_service.get_queue_stats()
        assert stats['pending'] == 3
        assert stats['running'] == 0
        assert stats['available_slots'] == queue_service.max_concurrent_jobs


if __name__ == "__main__":
    test_basic_job_enqueue_and_retrieve()
    test_queue_stats()
    print("All unit tests passed!")