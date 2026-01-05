"""
Property-based tests for job failure state recording.
"""

import pytest
import sys
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User, Workspace, Document, ProcessingJob

# Import modules directly to avoid package import issues
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src" / "services"))
from progress_service import ProgressService
from queue_service import QueueService, JobType, ProcessingState, JobStatus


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


@settings(max_examples=100)
@given(
    error_message=st.text(min_size=1, max_size=500),
    failure_state=st.sampled_from([
        ProcessingState.UPLOADING,
        ProcessingState.PARSING,
        ProcessingState.EMBEDDING,
        ProcessingState.STORING
    ])
)
@pytest.mark.asyncio
async def test_job_failure_state_recording(error_message, failure_state):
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
        
        # Create services
        queue_service = QueueService(db)
        progress_service = ProgressService(db)
        
        # Create a job and progress tracker
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        # Get the progress tracker created by the queue service
        progress_info = progress_service.get_progress_by_job_id(job.id)
        assert progress_info is not None
        progress_id = progress_info["id"]
        
        # Advance job to the failure state (if not already there)
        if failure_state != ProcessingState.UPLOADING:
            # Need to follow valid state transitions
            state_sequence = [
                ProcessingState.UPLOADING,
                ProcessingState.PARSING,
                ProcessingState.EMBEDDING,
                ProcessingState.STORING
            ]
            
            current_state_index = state_sequence.index(ProcessingState.UPLOADING)
            target_state_index = state_sequence.index(failure_state)
            
            # Advance through intermediate states
            for i in range(current_state_index + 1, target_state_index + 1):
                success = progress_service.update_progress(
                    progress_id=progress_id,
                    state=state_sequence[i],
                    progress_percentage=(i * 25.0)
                )
                assert success
        
        # Verify job is initially in PENDING or RUNNING state
        initial_job = queue_service.get_job_by_id(job.id)
        assert initial_job.status in [JobStatus.PENDING.value, JobStatus.RUNNING.value]
        
        # Simulate job failure by updating both job status and progress
        queue_service.update_job_status(job.id, JobStatus.FAILED, error_message)
        
        # Update progress to FAILED state with error details
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.FAILED,
            details={"error": error_message, "failed_from_state": failure_state.value}
        )
        assert success
        
        # Verify job status was updated to FAILED
        failed_job = queue_service.get_job_by_id(job.id)
        assert failed_job is not None
        assert failed_job.status == JobStatus.FAILED.value
        assert failed_job.error_message == error_message
        assert failed_job.completed_at is not None  # Should have completion timestamp
        
        # Verify progress was updated to FAILED state
        failed_progress = progress_service.get_progress(progress_id)
        assert failed_progress is not None
        assert ProcessingState(failed_progress["current_state"]) == ProcessingState.FAILED
        
        # Verify error details were recorded in progress
        assert failed_progress["details"] is not None
        assert "error" in failed_progress["details"]
        assert failed_progress["details"]["error"] == error_message
        assert failed_progress["details"]["failed_from_state"] == failure_state.value
        
        # Verify progress is in terminal state
        assert progress_service.is_terminal_state(ProcessingState.FAILED)
        
        # Verify no further state transitions are allowed
        invalid_transition_success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.PARSING
        )
        assert not invalid_transition_success
        
        # Verify job can be retrieved by workspace
        workspace_jobs = queue_service.get_workspace_jobs(workspace.id)
        failed_job_in_workspace = None
        for workspace_job in workspace_jobs:
            if workspace_job.id == job.id:
                failed_job_in_workspace = workspace_job
                break
        
        assert failed_job_in_workspace is not None
        assert failed_job_in_workspace.status == JobStatus.FAILED.value
        assert failed_job_in_workspace.error_message == error_message


@settings(max_examples=50)
@given(
    num_jobs=st.integers(min_value=2, max_value=5),
    error_messages=st.lists(
        st.text(min_size=1, max_size=200),
        min_size=2,
        max_size=5
    )
)
@pytest.mark.asyncio
async def test_multiple_job_failures_recorded_independently(num_jobs, error_messages):
    """
    Test that multiple job failures are recorded independently without interference.
    
    Each job failure should be recorded with its own error details without
    affecting other jobs' states or error information.
    """
    # Ensure we have enough error messages for all jobs
    while len(error_messages) < num_jobs:
        error_messages.append(f"Default error for job {len(error_messages)}")
    
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        
        # Create services
        queue_service = QueueService(db)
        progress_service = ProgressService(db)
        
        # Create multiple jobs
        jobs_and_progress = []
        for i in range(num_jobs):
            document = create_test_document(db, workspace.id)
            job = queue_service.enqueue_job(
                document_id=document.id,
                workspace_id=workspace.id,
                job_type=JobType.DOCUMENT_PROCESSING
            )
            
            progress_info = progress_service.get_progress_by_job_id(job.id)
            jobs_and_progress.append((job, progress_info["id"], error_messages[i]))
        
        # Fail each job with different error messages
        for i, (job, progress_id, error_message) in enumerate(jobs_and_progress):
            # Advance to different states before failing
            if i % 3 == 0:
                # Fail from UPLOADING
                target_state = ProcessingState.UPLOADING
            elif i % 3 == 1:
                # Fail from PARSING
                success = progress_service.update_progress(
                    progress_id=progress_id,
                    state=ProcessingState.PARSING
                )
                assert success
                target_state = ProcessingState.PARSING
            else:
                # Fail from EMBEDDING
                success = progress_service.update_progress(
                    progress_id=progress_id,
                    state=ProcessingState.PARSING
                )
                assert success
                success = progress_service.update_progress(
                    progress_id=progress_id,
                    state=ProcessingState.EMBEDDING
                )
                assert success
                target_state = ProcessingState.EMBEDDING
            
            # Record job failure
            queue_service.update_job_status(job.id, JobStatus.FAILED, error_message)
            
            success = progress_service.update_progress(
                progress_id=progress_id,
                state=ProcessingState.FAILED,
                details={
                    "error": error_message,
                    "job_index": i,
                    "failed_from_state": target_state.value
                }
            )
            assert success
        
        # Verify each job has its own failure state recorded correctly
        for i, (job, progress_id, expected_error) in enumerate(jobs_and_progress):
            # Check job status
            failed_job = queue_service.get_job_by_id(job.id)
            assert failed_job.status == JobStatus.FAILED.value
            assert failed_job.error_message == expected_error
            
            # Check progress status
            failed_progress = progress_service.get_progress(progress_id)
            assert ProcessingState(failed_progress["current_state"]) == ProcessingState.FAILED
            assert failed_progress["details"]["error"] == expected_error
            assert failed_progress["details"]["job_index"] == i
        
        # Verify workspace jobs query returns all failed jobs
        workspace_jobs = queue_service.get_workspace_jobs(workspace.id)
        failed_jobs = [job for job in workspace_jobs if job.status == JobStatus.FAILED.value]
        assert len(failed_jobs) == num_jobs
        
        # Verify each failed job has unique error message
        recorded_errors = [job.error_message for job in failed_jobs]
        assert len(set(recorded_errors)) == num_jobs  # All errors should be unique


@settings(max_examples=50)
@given(
    error_message=st.text(min_size=1, max_size=300),
    additional_details=st.dictionaries(
        st.text(min_size=1, max_size=20),
        st.one_of(
            st.text(min_size=1, max_size=100),
            st.integers(),
            st.floats(allow_nan=False, allow_infinity=False)
        ),
        min_size=0,
        max_size=5
    )
)
@pytest.mark.asyncio
async def test_job_failure_with_detailed_error_information(error_message, additional_details):
    """
    Test that job failures can record detailed error information beyond just error messages.
    
    The system should be able to store comprehensive error details including
    context information, error codes, stack traces, etc.
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        document = create_test_document(db, workspace.id)
        
        # Create services
        queue_service = QueueService(db)
        progress_service = ProgressService(db)
        
        # Create a job
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        progress_info = progress_service.get_progress_by_job_id(job.id)
        progress_id = progress_info["id"]
        
        # Advance to PARSING state
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.PARSING
        )
        assert success
        
        # Create comprehensive error details
        comprehensive_details = {
            "error": error_message,
            "error_type": "ProcessingError",
            "timestamp": "2024-01-04T10:30:00Z",
            "component": "document_processor",
            "retry_count": 0,
            **additional_details
        }
        
        # Record job failure with detailed information
        queue_service.update_job_status(job.id, JobStatus.FAILED, error_message)
        
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.FAILED,
            details=comprehensive_details
        )
        assert success
        
        # Verify job failure was recorded
        failed_job = queue_service.get_job_by_id(job.id)
        assert failed_job.status == JobStatus.FAILED.value
        assert failed_job.error_message == error_message
        
        # Verify detailed error information was stored
        failed_progress = progress_service.get_progress(progress_id)
        assert ProcessingState(failed_progress["current_state"]) == ProcessingState.FAILED
        assert failed_progress["details"] is not None
        
        # Verify all error details were preserved
        stored_details = failed_progress["details"]
        assert stored_details["error"] == error_message
        assert stored_details["error_type"] == "ProcessingError"
        assert stored_details["component"] == "document_processor"
        
        # Verify additional details were preserved
        for key, value in additional_details.items():
            assert key in stored_details
            assert stored_details[key] == value


@settings(max_examples=30)
@given(
    initial_error=st.text(min_size=1, max_size=200),
    retry_error=st.text(min_size=1, max_size=200)
)
@pytest.mark.asyncio
async def test_job_failure_state_recording_with_retries(initial_error, retry_error):
    """
    Test that job failure state recording works correctly with retry mechanisms.
    
    When jobs are retried and fail again, the failure state should be properly
    recorded with updated error information.
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        document = create_test_document(db, workspace.id)
        
        # Create services
        queue_service = QueueService(db)
        progress_service = ProgressService(db)
        
        # Create a job
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        progress_info = progress_service.get_progress_by_job_id(job.id)
        progress_id = progress_info["id"]
        
        # Simulate first failure
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.PARSING
        )
        assert success
        
        # Handle first failure with retry
        retry_requested = queue_service.handle_job_failure(
            job_id=job.id,
            error_message=initial_error,
            should_retry=True,
            max_retries=2
        )
        assert retry_requested  # Should be retried
        
        # Verify job was reset for retry
        retried_job = queue_service.get_job_by_id(job.id)
        assert retried_job.status == JobStatus.PENDING.value
        assert retried_job.retry_count == 1
        assert initial_error in retried_job.error_message
        
        # Verify progress was reset
        reset_progress = progress_service.get_progress(progress_id)
        assert ProcessingState(reset_progress["current_state"]) == ProcessingState.UPLOADING
        assert reset_progress["progress_percentage"] == 0.0
        
        # Simulate second failure (final failure)
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.EMBEDDING
        )
        assert success
        
        # Handle second failure without retry (exceeds max retries)
        retry_requested = queue_service.handle_job_failure(
            job_id=job.id,
            error_message=retry_error,
            should_retry=True,
            max_retries=1  # Lower max retries to force final failure
        )
        assert not retry_requested  # Should not be retried
        
        # Verify final failure state was recorded
        final_job = queue_service.get_job_by_id(job.id)
        assert final_job.status == JobStatus.FAILED.value
        assert final_job.error_message == retry_error
        assert final_job.completed_at is not None
        assert final_job.retry_count >= 1
        
        # Verify progress shows final failure
        final_progress = progress_service.get_progress(progress_id)
        assert ProcessingState(final_progress["current_state"]) == ProcessingState.FAILED
        assert final_progress["details"] is not None
        assert "error" in final_progress["details"]
        assert final_progress["details"]["error"] == retry_error


@settings(max_examples=30)
@given(
    error_message=st.text(min_size=1, max_size=200)
)
@pytest.mark.asyncio
async def test_job_failure_state_persistence_across_restarts(error_message):
    """
    Test that job failure states persist correctly across system restarts.
    
    Failed jobs should maintain their failure state and error information
    even after the system is restarted.
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        document = create_test_document(db, workspace.id)
        
        # Create services
        queue_service = QueueService(db)
        progress_service = ProgressService(db)
        
        # Create and fail a job
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        progress_info = progress_service.get_progress_by_job_id(job.id)
        progress_id = progress_info["id"]
        
        # Advance to STORING state before failing
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.PARSING
        )
        assert success
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.EMBEDDING
        )
        assert success
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.STORING
        )
        assert success
        
        # Record failure
        queue_service.update_job_status(job.id, JobStatus.FAILED, error_message)
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.FAILED,
            details={
                "error": error_message,
                "failed_from_state": "STORING",
                "persistence_test": True
            }
        )
        assert success
        
        # Simulate system restart by creating new service instances
        new_queue_service = QueueService(db)
        new_progress_service = ProgressService(db)
        
        # Attempt to resume jobs (failed jobs should not be resumed)
        resumed_jobs = new_queue_service.resume_pending_jobs()
        
        # Verify failed job was not resumed
        resumed_job_ids = [job.id for job in resumed_jobs]
        assert job.id not in resumed_job_ids
        
        # Verify failure state persisted
        persisted_job = new_queue_service.get_job_by_id(job.id)
        assert persisted_job is not None
        assert persisted_job.status == JobStatus.FAILED.value
        assert persisted_job.error_message == error_message
        assert persisted_job.completed_at is not None
        
        # Verify progress failure state persisted
        persisted_progress = new_progress_service.get_progress(progress_id)
        assert persisted_progress is not None
        assert ProcessingState(persisted_progress["current_state"]) == ProcessingState.FAILED
        assert persisted_progress["details"]["error"] == error_message
        assert persisted_progress["details"]["failed_from_state"] == "STORING"
        assert persisted_progress["details"]["persistence_test"] is True
        
        # Verify job can still be retrieved by workspace
        workspace_jobs = new_queue_service.get_workspace_jobs(workspace.id)
        failed_job_found = False
        for workspace_job in workspace_jobs:
            if workspace_job.id == job.id:
                assert workspace_job.status == JobStatus.FAILED.value
                failed_job_found = True
                break
        assert failed_job_found


@settings(max_examples=50)
@given(
    error_message=st.text(min_size=1, max_size=200),
    failure_from_state=st.sampled_from([
        ProcessingState.UPLOADING,
        ProcessingState.PARSING,
        ProcessingState.EMBEDDING,
        ProcessingState.STORING
    ])
)
@pytest.mark.asyncio
async def test_job_failure_state_recording_completeness(error_message, failure_from_state):
    """
    Test that job failure state recording captures all required information.
    
    Every job failure should record complete information including:
    - Job status update to FAILED
    - Error message in job record
    - Completion timestamp
    - Progress state update to FAILED
    - Error details in progress record
    - Preservation of failure context
    """
    with test_database() as db:
        # Create test data
        user = create_test_user(db)
        workspace = create_test_workspace(db, user.id)
        document = create_test_document(db, workspace.id)
        
        # Create services
        queue_service = QueueService(db)
        progress_service = ProgressService(db)
        
        # Create a job
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace.id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        progress_info = progress_service.get_progress_by_job_id(job.id)
        progress_id = progress_info["id"]
        
        # Advance to the failure state
        state_sequence = [
            ProcessingState.UPLOADING,
            ProcessingState.PARSING,
            ProcessingState.EMBEDDING,
            ProcessingState.STORING
        ]
        
        target_index = state_sequence.index(failure_from_state)
        for i in range(1, target_index + 1):
            success = progress_service.update_progress(
                progress_id=progress_id,
                state=state_sequence[i],
                progress_percentage=i * 25.0
            )
            assert success
        
        # Record comprehensive failure information
        failure_details = {
            "error": error_message,
            "error_code": "PROC_001",
            "component": "document_processor",
            "failed_from_state": failure_from_state.value,
            "document_id": document.id,
            "workspace_id": workspace.id,
            "timestamp": "2024-01-04T10:30:00Z"
        }
        
        # Update job status
        queue_service.update_job_status(job.id, JobStatus.FAILED, error_message)
        
        # Update progress status
        success = progress_service.update_progress(
            progress_id=progress_id,
            state=ProcessingState.FAILED,
            details=failure_details
        )
        assert success
        
        # Verify complete job failure recording
        failed_job = queue_service.get_job_by_id(job.id)
        
        # Job-level failure information
        assert failed_job.status == JobStatus.FAILED.value
        assert failed_job.error_message == error_message
        assert failed_job.completed_at is not None
        assert failed_job.document_id == document.id
        assert failed_job.workspace_id == workspace.id
        
        # Progress-level failure information
        failed_progress = progress_service.get_progress(progress_id)
        assert ProcessingState(failed_progress["current_state"]) == ProcessingState.FAILED
        assert failed_progress["details"] is not None
        
        # Verify all failure details were recorded
        stored_details = failed_progress["details"]
        for key, value in failure_details.items():
            assert key in stored_details
            assert stored_details[key] == value
        
        # Verify failure context is preserved
        assert stored_details["failed_from_state"] == failure_from_state.value
        assert stored_details["document_id"] == document.id
        assert stored_details["workspace_id"] == workspace.id
        
        # Verify job is in terminal state
        assert progress_service.is_terminal_state(ProcessingState.FAILED)
        
        # Verify job appears in failed jobs queries
        failed_jobs = queue_service.get_jobs_by_status([JobStatus.FAILED])
        assert any(j.id == job.id for j in failed_jobs)
        
        # Verify workspace-specific queries include the failed job
        workspace_jobs = queue_service.get_workspace_jobs(workspace.id)
        assert any(j.id == job.id and j.status == JobStatus.FAILED.value for j in workspace_jobs)