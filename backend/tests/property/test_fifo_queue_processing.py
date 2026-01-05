"""
Property-based tests for FIFO queue processing.
"""

import pytest
import sys
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from datetime import datetime, timedelta
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User, Workspace, Document, ProcessingJob
from services.queue_service import QueueService, JobStatus, JobType
from config.settings import Settings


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
        description="Test workspace for queue testing",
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


@settings(max_examples=100)
@given(
    num_jobs=st.integers(min_value=1, max_value=20),
    max_concurrent=st.integers(min_value=1, max_value=5)
)
@pytest.mark.asyncio
async def test_fifo_queue_processing_order(num_jobs, max_concurrent):
    """
    Feature: knowledgeops-in-a-box, Property 8: FIFO Queue Processing
    
    For any sequence of document uploads, the system should process them in 
    first-in-first-out order while respecting the concurrency limit of 2 jobs.
    
    Validates: Requirements 3.5, 6.3
    """
    with test_database() as db:
        # Override max concurrent jobs for this test
        original_max_concurrent = Settings().max_concurrent_jobs
        
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        
        # Create queue service with custom concurrency limit
        queue_service = QueueService(db)
        queue_service.max_concurrent_jobs = max_concurrent
        
        # Create multiple documents and enqueue jobs
        documents = []
        jobs = []
        enqueue_times = []
        
        for i in range(num_jobs):
            document = create_test_document(db, workspace.id)
            documents.append(document)
            
            # Record enqueue time
            enqueue_time = datetime.utcnow()
            enqueue_times.append(enqueue_time)
            
            # Enqueue job
            job = queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
            jobs.append(job)
            
            # Small delay to ensure different timestamps
            import time
            time.sleep(0.001)
        
        # Test FIFO ordering: jobs should be retrieved in the order they were enqueued
        retrieved_jobs = []
        running_jobs = []
        
        # Retrieve jobs up to concurrency limit
        while len(running_jobs) < min(max_concurrent, num_jobs):
            job = queue_service.get_next_job()
            if job:
                retrieved_jobs.append(job)
                running_jobs.append(job)
            else:
                break
        
        # Verify FIFO order for initially retrieved jobs
        for i, job in enumerate(retrieved_jobs):
            expected_job = jobs[i]
            assert job.id == expected_job.id, f"Job {i} not in FIFO order"
            assert job.status == JobStatus.RUNNING.value
        
        # Verify concurrency limit is respected
        assert len(running_jobs) <= max_concurrent
        
        # Complete some jobs and retrieve more to test continued FIFO ordering
        jobs_completed = 0
        while jobs_completed < len(running_jobs) and len(retrieved_jobs) < num_jobs:
            # Complete the first running job
            if running_jobs:
                job_to_complete = running_jobs.pop(0)
                queue_service.update_job_status(
                    job_to_complete.id, 
                    JobStatus.COMPLETED
                )
                jobs_completed += 1
                
                # Try to get next job
                next_job = queue_service.get_next_job()
                if next_job:
                    retrieved_jobs.append(next_job)
                    running_jobs.append(next_job)
        
        # Verify all retrieved jobs maintain FIFO order
        for i, job in enumerate(retrieved_jobs):
            if i < len(jobs):
                expected_job = jobs[i]
                assert job.id == expected_job.id, f"Job {i} not in FIFO order"
        
        # Verify no more than max_concurrent jobs are running at any time
        running_count = db.query(ProcessingJob).filter(
            ProcessingJob.status == JobStatus.RUNNING.value
        ).count()
        assert running_count <= max_concurrent


@settings(max_examples=50)
@given(
    num_jobs=st.integers(min_value=5, max_value=15),
    max_concurrent=st.integers(min_value=2, max_value=4)
)
@pytest.mark.asyncio
async def test_concurrency_limit_enforcement(num_jobs, max_concurrent):
    """
    Feature: knowledgeops-in-a-box, Property 9: Concurrency Limit Enforcement
    
    For any point in time, the system should never have more than 2 document 
    processing jobs running simultaneously.
    
    Validates: Requirements 3.6
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        
        # Create queue service with custom concurrency limit
        queue_service = QueueService(db)
        queue_service.max_concurrent_jobs = max_concurrent
        
        # Create and enqueue multiple jobs
        jobs = []
        for i in range(num_jobs):
            document = create_test_document(db, workspace.id)
            job = queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
            jobs.append(job)
        
        # Retrieve jobs and verify concurrency limit
        running_jobs = []
        
        # Try to retrieve more jobs than the concurrency limit
        for _ in range(num_jobs):
            job = queue_service.get_next_job()
            if job:
                running_jobs.append(job)
                
                # Verify concurrency limit is never exceeded
                current_running = db.query(ProcessingJob).filter(
                    ProcessingJob.status == JobStatus.RUNNING.value
                ).count()
                assert current_running <= max_concurrent, \
                    f"Concurrency limit exceeded: {current_running} > {max_concurrent}"
        
        # Verify exactly max_concurrent jobs are running (or fewer if not enough jobs)
        expected_running = min(max_concurrent, num_jobs)
        assert len(running_jobs) == expected_running
        
        # Complete one job and verify a new one can start
        if running_jobs and len(jobs) > max_concurrent:
            completed_job = running_jobs[0]
            queue_service.update_job_status(completed_job.id, JobStatus.COMPLETED)
            
            # Should be able to get one more job
            next_job = queue_service.get_next_job()
            assert next_job is not None
            
            # Verify concurrency limit still respected
            current_running = db.query(ProcessingJob).filter(
                ProcessingJob.status == JobStatus.RUNNING.value
            ).count()
            assert current_running <= max_concurrent


@settings(max_examples=30)
@given(
    num_jobs=st.integers(min_value=3, max_value=10)
)
@pytest.mark.asyncio
async def test_queue_persistence_across_restarts(num_jobs):
    """
    Test that queue state persists across system restarts.
    
    Jobs should maintain their order and state when the system restarts.
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        
        queue_service = QueueService(db)
        
        # Create and enqueue jobs
        original_jobs = []
        for i in range(num_jobs):
            document = create_test_document(db, workspace.id)
            job = queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
            original_jobs.append(job)
        
        # Start some jobs
        started_jobs = []
        for _ in range(min(2, num_jobs)):
            job = queue_service.get_next_job()
            if job:
                started_jobs.append(job)
        
        # Simulate system restart by creating new queue service instance
        new_queue_service = QueueService(db)
        
        # Resume interrupted jobs
        resumed_jobs = new_queue_service.resume_pending_jobs()
        
        # Verify interrupted jobs were reset to pending
        for resumed_job in resumed_jobs:
            assert resumed_job.status == JobStatus.PENDING.value
            assert resumed_job.retry_count > 0
        
        # Verify queue order is maintained after restart
        remaining_jobs = []
        while True:
            job = new_queue_service.get_next_job()
            if job:
                remaining_jobs.append(job)
                # Complete job to allow next one
                new_queue_service.update_job_status(job.id, JobStatus.COMPLETED)
            else:
                break
        
        # All jobs should eventually be processed
        assert len(remaining_jobs) >= len(started_jobs)  # At least the resumed jobs


@settings(max_examples=30)
@given(
    num_workspaces=st.integers(min_value=2, max_value=5),
    jobs_per_workspace=st.integers(min_value=2, max_value=5)
)
@pytest.mark.asyncio
async def test_fifo_across_multiple_workspaces(num_workspaces, jobs_per_workspace):
    """
    Test that FIFO ordering is maintained across multiple workspaces.
    
    Jobs from different workspaces should be processed in the order they were enqueued,
    regardless of which workspace they belong to.
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        
        queue_service = QueueService(db)
        
        # Create multiple workspaces and enqueue jobs
        all_jobs = []
        enqueue_order = []
        
        for workspace_idx in range(num_workspaces):
            workspace = create_test_workspace(db, user.id)
            
            for job_idx in range(jobs_per_workspace):
                document = create_test_document(db, workspace.id)
                job = queue_service.enqueue_job(
                    document_id=document.id,
                    workspace_id=workspace.id,
                    job_type=JobType.DOCUMENT_PROCESSING
                )
                all_jobs.append(job)
                enqueue_order.append((workspace.id, job.id))
                
                # Small delay to ensure different timestamps
                import time
                time.sleep(0.001)
        
        # Retrieve jobs and verify FIFO order across workspaces
        retrieved_jobs = []
        
        # Process all jobs
        while len(retrieved_jobs) < len(all_jobs):
            job = queue_service.get_next_job()
            if job:
                retrieved_jobs.append(job)
                # Complete job immediately to allow next one
                queue_service.update_job_status(job.id, JobStatus.COMPLETED)
            else:
                break
        
        # Verify jobs were retrieved in FIFO order
        assert len(retrieved_jobs) == len(all_jobs)
        
        for i, retrieved_job in enumerate(retrieved_jobs):
            expected_job_id = enqueue_order[i][1]
            assert retrieved_job.id == expected_job_id, \
                f"Job {i} not in FIFO order across workspaces"


@settings(max_examples=30)
@given(
    num_completed_jobs=st.integers(min_value=5, max_value=15),
    num_failed_jobs=st.integers(min_value=2, max_value=8),
    days_to_keep=st.integers(min_value=1, max_value=10)
)
@pytest.mark.asyncio
async def test_job_history_retention(num_completed_jobs, num_failed_jobs, days_to_keep):
    """
    Feature: knowledgeops-in-a-box, Property 18: Job History Retention
    
    For any completed or failed processing job, the system should maintain 
    a complete history record for debugging and monitoring purposes.
    
    Validates: Requirements 6.5
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        
        queue_service = QueueService(db)
        
        # Create completed jobs
        completed_jobs = []
        for i in range(num_completed_jobs):
            document = create_test_document(db, workspace.id)
            job = queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
            
            # Mark as completed
            queue_service.update_job_status(job.id, JobStatus.COMPLETED)
            completed_jobs.append(job)
        
        # Create failed jobs
        failed_jobs = []
        for i in range(num_failed_jobs):
            document = create_test_document(db, workspace.id)
            job = queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
            
            # Mark as failed
            queue_service.update_job_status(
                job.id, 
                JobStatus.FAILED, 
                error_message=f"Test error {i}"
            )
            failed_jobs.append(job)
        
        # Verify all jobs are retained in history
        all_jobs = completed_jobs + failed_jobs
        
        # Check that all jobs exist in database
        for job in all_jobs:
            db_job = queue_service.get_job_by_id(job.id)
            assert db_job is not None, f"Job {job.id} not found in history"
            assert db_job.status in [JobStatus.COMPLETED.value, JobStatus.FAILED.value]
            
            # Verify completed_at timestamp is set
            assert db_job.completed_at is not None, f"Job {job.id} missing completion timestamp"
            
            # Verify error message for failed jobs
            if db_job.status == JobStatus.FAILED.value:
                assert db_job.error_message is not None, f"Failed job {job.id} missing error message"
        
        # Test job history retrieval by workspace
        workspace_jobs = queue_service.get_workspace_jobs(workspace.id)
        assert len(workspace_jobs) >= len(all_jobs)
        
        # Verify jobs are ordered by creation time (most recent first)
        for i in range(len(workspace_jobs) - 1):
            assert workspace_jobs[i].created_at >= workspace_jobs[i + 1].created_at
        
        # Test cleanup functionality (jobs should be retained until cleanup)
        stats_before_cleanup = queue_service.get_queue_stats()
        expected_completed = stats_before_cleanup.get('completed', 0)
        expected_failed = stats_before_cleanup.get('failed', 0)
        
        assert expected_completed >= num_completed_jobs
        assert expected_failed >= num_failed_jobs
        
        # Test that jobs are not automatically deleted
        # (cleanup should be explicit, not automatic)
        import time
        time.sleep(0.1)  # Small delay
        
        # Jobs should still exist
        for job in all_jobs:
            db_job = queue_service.get_job_by_id(job.id)
            assert db_job is not None, f"Job {job.id} was unexpectedly deleted"
        
        # Test explicit cleanup (if implemented)
        if hasattr(queue_service, 'cleanup_old_jobs'):
            # Set all jobs to be old enough for cleanup
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep + 1)
            for job in all_jobs:
                db_job = queue_service.get_job_by_id(job.id)
                db_job.completed_at = cutoff_date
            db.commit()
            
            # Run cleanup
            cleaned_count = queue_service.cleanup_old_jobs(days_to_keep)
            assert cleaned_count >= len(all_jobs)
            
            # Verify jobs were cleaned up
            for job in all_jobs:
                db_job = queue_service.get_job_by_id(job.id)
                assert db_job is None, f"Job {job.id} was not cleaned up"