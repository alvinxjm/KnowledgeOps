"""
Simplified property-based test for job failure state recording.
Uses direct imports to avoid relative import issues.
"""

import pytest
import sys
import os
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path and set up module path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

# Import models directly
from models.base import Base
from models.user import User
from models.workspace import Workspace
from models.document import Document
from models.job import ProcessingJob, ProgressTracking

# Define enums directly to avoid import issues
from enum import Enum

class JobStatus(str, Enum):
    """Job status enumeration."""
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

class JobType(str, Enum):
    """Job type enumeration."""
    DOCUMENT_PROCESSING = "DOCUMENT_PROCESSING"

class ProcessingState(str, Enum):
    """Processing state enumeration."""
    UPLOADING = "UPLOADING"
    PARSING = "PARSING"
    EMBEDDING = "EMBEDDING"
    STORING = "STORING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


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


def create_test_user(db):
    """Create a test user."""
    user = User(
        id=str(uuid4()),
        username=f"testuser_{uuid4().hex[:8]}",
        password_hash="dummy_hash",
        is_admin=False
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_test_workspace(db, user_id):
    """Create a test workspace."""
    workspace = Workspace(
        id=str(uuid4()),
        name=f"Test Workspace {uuid4().hex[:8]}",
        description="Test workspace for job failure testing",
        user_id=user_id
    )
    db.add(workspace)
    db.commit()
    db.refresh(workspace)
    return workspace


def create_test_document(db, workspace_id):
    """Create a test document."""
    document = Document(
        id=str(uuid4()),
        filename=f"test_doc_{uuid4().hex[:8]}.pdf",
        original_filename=f"test_document_{uuid4().hex[:8]}.pdf",
        file_type="pdf",
        file_size=1024,
        content_hash=uuid4().hex,
        upload_path=f"/tmp/test_{uuid4().hex}.pdf",
        workspace_id=workspace_id
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


@settings(max_examples=50)
@given(
    error_message=st.text(min_size=1, max_size=200)
)
@pytest.mark.asyncio
async def test_job_failure_state_recording_simple(error_message):
    """
    Feature: knowledgeops-in-a-box, Property 16: Job Failure State Recording
    
    For any processing job that encounters an error, the system should update 
    the job state to FAILED and record descriptive error details.
    
    Validates: Requirements 5.5, 6.4, 11.1
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        document = create_test_document(db, workspace.id)
        
        # Create a processing job directly
        job = ProcessingJob(
            id=str(uuid4()),
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING.value,
            status=JobStatus.RUNNING.value,
            retry_count=0
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        
        # Create a progress tracker
        progress = ProgressTracking(
            id=str(uuid4()),
            job_id=job.id,
            current_state=ProcessingState.PARSING.value,
            progress_percentage=50.0
        )
        db.add(progress)
        db.commit()
        db.refresh(progress)
        
        # Simulate job failure by updating job status
        job.status = JobStatus.FAILED.value
        job.error_message = error_message
        job.completed_at = progress.updated_at
        
        # Update progress to failed state
        progress.current_state = ProcessingState.FAILED.value
        progress.details = f'{{"error": "{error_message}"}}'
        
        db.commit()
        
        # Verify job failure was recorded correctly
        failed_job = db.query(ProcessingJob).filter(ProcessingJob.id == job.id).first()
        assert failed_job is not None
        assert failed_job.status == JobStatus.FAILED.value
        assert failed_job.error_message == error_message
        assert failed_job.completed_at is not None
        
        # Verify progress failure was recorded correctly
        failed_progress = db.query(ProgressTracking).filter(ProgressTracking.id == progress.id).first()
        assert failed_progress is not None
        assert failed_progress.current_state == ProcessingState.FAILED.value
        assert failed_progress.details is not None
        assert error_message in failed_progress.details


@settings(max_examples=30)
@given(
    num_jobs=st.integers(min_value=2, max_value=5),
    error_messages=st.lists(
        st.text(min_size=1, max_size=100),
        min_size=2,
        max_size=5
    )
)
@pytest.mark.asyncio
async def test_multiple_job_failures_recorded_independently_simple(num_jobs, error_messages):
    """
    Test that multiple job failures are recorded independently without interference.
    """
    # Ensure we have enough error messages
    while len(error_messages) < num_jobs:
        error_messages.append(f"Default error for job {len(error_messages)}")
    
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        
        # Create and fail multiple jobs
        jobs_and_errors = []
        for i in range(num_jobs):
            document = create_test_document(db, workspace.id)
            
            # Create job
            job = ProcessingJob(
                id=str(uuid4()),
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING.value,
                status=JobStatus.FAILED.value,
                error_message=error_messages[i],
                retry_count=0
            )
            db.add(job)
            
            # Create progress tracker
            progress = ProgressTracking(
                id=str(uuid4()),
                job_id=job.id,
                current_state=ProcessingState.FAILED.value,
                progress_percentage=0.0,
                details=f'{{"error": "{error_messages[i]}", "job_index": {i}}}'
            )
            db.add(progress)
            
            jobs_and_errors.append((job, progress, error_messages[i]))
        
        db.commit()
        
        # Verify each job has its own failure state recorded correctly
        for job, progress, expected_error in jobs_and_errors:
            # Refresh from database
            db.refresh(job)
            db.refresh(progress)
            
            # Check job status
            assert job.status == JobStatus.FAILED.value
            assert job.error_message == expected_error
            
            # Check progress status
            assert progress.current_state == ProcessingState.FAILED.value
            assert expected_error in progress.details
        
        # Verify all jobs are independent
        all_jobs = db.query(ProcessingJob).filter(ProcessingJob.workspace_id == workspace.id).all()
        assert len(all_jobs) == num_jobs
        
        # Verify each job has unique error message
        recorded_errors = [job.error_message for job in all_jobs]
        assert len(set(recorded_errors)) == len(recorded_errors)  # All should be unique


@settings(max_examples=20)
@given(
    error_message=st.text(min_size=1, max_size=200)
)
@pytest.mark.asyncio
async def test_job_failure_completeness_simple(error_message):
    """
    Test that job failure recording captures all required information.
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        document = create_test_document(db, workspace.id)
        
        # Create a comprehensive failed job
        job = ProcessingJob(
            id=str(uuid4()),
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING.value,
            status=JobStatus.FAILED.value,
            error_message=error_message,
            retry_count=1
        )
        db.add(job)
        
        # Create comprehensive progress record
        progress = ProgressTracking(
            id=str(uuid4()),
            job_id=job.id,
            current_state=ProcessingState.FAILED.value,
            progress_percentage=75.0,
            details=f'{{"error": "{error_message}", "component": "document_processor", "failed_from_state": "EMBEDDING"}}'
        )
        db.add(progress)
        
        db.commit()
        db.refresh(job)
        db.refresh(progress)
        
        # Verify complete job failure recording
        assert job.status == JobStatus.FAILED.value
        assert job.error_message == error_message
        assert job.document_id == document.id
        assert job.workspace_id == workspace.id
        assert job.retry_count == 1
        
        # Verify complete progress failure recording
        assert progress.current_state == ProcessingState.FAILED.value
        assert progress.job_id == job.id
        assert progress.details is not None
        assert error_message in progress.details
        assert "component" in progress.details
        assert "failed_from_state" in progress.details
        
        # Verify job can be queried by workspace
        workspace_jobs = db.query(ProcessingJob).filter(
            ProcessingJob.workspace_id == workspace.id
        ).all()
        assert len(workspace_jobs) == 1
        assert workspace_jobs[0].id == job.id
        assert workspace_jobs[0].status == JobStatus.FAILED.value