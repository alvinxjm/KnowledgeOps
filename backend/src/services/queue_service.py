"""
Queue service for managing document processing jobs with SQLite persistence.
Implements FIFO ordering with concurrency limits and job state management.
"""

import uuid
import json
from datetime import datetime, timedelta
from typing import Optional, List
from enum import Enum
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func

from models.job import ProcessingJob, ProgressTracking
from config.settings import settings
from config.logging import get_logger

logger = get_logger(__name__)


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
    """Processing state enumeration for progress tracking."""
    UPLOADING = "UPLOADING"
    PARSING = "PARSING"
    EMBEDDING = "EMBEDDING"
    STORING = "STORING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class QueueService:
    """Service for managing document processing job queue with SQLite persistence."""
    
    def __init__(self, db: Session):
        self.db = db
        self.max_concurrent_jobs = settings.max_concurrent_jobs
    
    def enqueue_job(
        self,
        document_id: str,
        workspace_id: str,
        job_type: JobType = JobType.DOCUMENT_PROCESSING
    ) -> ProcessingJob:
        """
        Create and enqueue a new processing job.
        
        Args:
            document_id: Document ID to process
            workspace_id: Workspace ID
            job_type: Type of job to create
            
        Returns:
            Created processing job
        """
        job = ProcessingJob(
            id=str(uuid.uuid4()),
            document_id=document_id,
            workspace_id=workspace_id,
            job_type=job_type.value,
            status=JobStatus.PENDING.value,
            retry_count=0
        )
        
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        
        # Create initial progress tracking
        progress = ProgressTracking(
            id=str(uuid.uuid4()),
            job_id=job.id,
            current_state=ProcessingState.UPLOADING.value,
            progress_percentage=0.0
        )
        
        self.db.add(progress)
        self.db.commit()
        
        logger.info(f"Enqueued job {job.id} for document {document_id}")
        return job
    
    def get_next_job(self) -> Optional[ProcessingJob]:
        """
        Get the next job to process in FIFO order, respecting concurrency limits.
        
        Returns:
            Next job to process, or None if no jobs available or concurrency limit reached
        """
        # Check current running jobs count
        running_count = self.db.query(func.count(ProcessingJob.id)).filter(
            ProcessingJob.status == JobStatus.RUNNING.value
        ).scalar()
        
        if running_count >= self.max_concurrent_jobs:
            logger.debug(f"Concurrency limit reached: {running_count}/{self.max_concurrent_jobs}")
            return None
        
        # Get oldest pending job (FIFO)
        job = self.db.query(ProcessingJob).filter(
            ProcessingJob.status == JobStatus.PENDING.value
        ).order_by(ProcessingJob.created_at.asc()).first()
        
        if job:
            # Mark job as running
            job.status = JobStatus.RUNNING.value
            job.started_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(job)
            
            logger.info(f"Retrieved job {job.id} for processing")
        
        return job
    
    def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        error_message: Optional[str] = None
    ) -> None:
        """
        Update job status and completion time.
        
        Args:
            job_id: Job ID to update
            status: New job status
            error_message: Error message if job failed
        """
        job = self.db.query(ProcessingJob).filter(
            ProcessingJob.id == job_id
        ).first()
        
        if not job:
            logger.warning(f"Job {job_id} not found for status update")
            return
        
        job.status = status.value
        job.error_message = error_message
        
        if status in [JobStatus.COMPLETED, JobStatus.FAILED]:
            job.completed_at = datetime.utcnow()
        
        self.db.commit()
        
        logger.info(f"Updated job {job_id} status to {status.value}")
    
    def get_job_by_id(self, job_id: str) -> Optional[ProcessingJob]:
        """
        Get job by ID.
        
        Args:
            job_id: Job ID
            
        Returns:
            Processing job or None if not found
        """
        return self.db.query(ProcessingJob).filter(
            ProcessingJob.id == job_id
        ).first()
    
    def get_jobs_by_status(self, statuses: List[JobStatus]) -> List[ProcessingJob]:
        """
        Get jobs by status list.
        
        Args:
            statuses: List of job statuses to filter by
            
        Returns:
            List of processing jobs
        """
        status_values = [status.value for status in statuses]
        return self.db.query(ProcessingJob).filter(
            ProcessingJob.status.in_(status_values)
        ).order_by(ProcessingJob.created_at.asc()).all()
    
    def get_workspace_jobs(self, workspace_id: str) -> List[ProcessingJob]:
        """
        Get all jobs for a workspace.
        
        Args:
            workspace_id: Workspace ID
            
        Returns:
            List of processing jobs for the workspace
        """
        return self.db.query(ProcessingJob).filter(
            ProcessingJob.workspace_id == workspace_id
        ).order_by(ProcessingJob.created_at.desc()).all()
    
    def resume_pending_jobs(self) -> List[ProcessingJob]:
        """
        Resume jobs that were interrupted by system restart.
        Jobs in RUNNING state are reset to PENDING for retry.
        
        Returns:
            List of jobs that were reset to pending
        """
        # Find jobs that were running when system stopped
        interrupted_jobs = self.db.query(ProcessingJob).filter(
            ProcessingJob.status == JobStatus.RUNNING.value
        ).all()
        
        resumed_jobs = []
        for job in interrupted_jobs:
            # Reset to pending for retry
            job.status = JobStatus.PENDING.value
            job.started_at = None
            job.retry_count += 1
            resumed_jobs.append(job)
            
            # Reset progress tracking to initial state
            progress = self.db.query(ProgressTracking).filter(
                ProgressTracking.job_id == job.id
            ).first()
            
            if progress:
                progress.current_state = ProcessingState.UPLOADING.value
                progress.progress_percentage = 0.0
                progress.updated_at = datetime.utcnow()
                progress.details = None  # Clear any error details
            
            logger.info(f"Reset interrupted job {job.id} to pending (retry {job.retry_count})")
        
        if resumed_jobs:
            self.db.commit()
            logger.info(f"Resumed {len(resumed_jobs)} interrupted jobs")
        
        return resumed_jobs
    
    def reset_job_to_pending(self, job_id: str) -> bool:
        """
        Reset a job to pending state for retry.
        
        Args:
            job_id: Job ID to reset
            
        Returns:
            True if job was reset successfully
        """
        job = self.db.query(ProcessingJob).filter(
            ProcessingJob.id == job_id
        ).first()
        
        if not job:
            logger.warning(f"Job {job_id} not found for reset")
            return False
        
        # Reset job to pending
        job.status = JobStatus.PENDING.value
        job.started_at = None
        job.completed_at = None
        job.error_message = None
        
        # Reset progress tracking to initial state
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.job_id == job.id
        ).first()
        
        if progress:
            progress.current_state = ProcessingState.UPLOADING.value
            progress.progress_percentage = 0.0
            progress.updated_at = datetime.utcnow()
            progress.details = None
        
        self.db.commit()
        logger.info(f"Reset job {job_id} to pending state")
        return True
    
    def handle_job_failure(
        self,
        job_id: str,
        error_message: str,
        should_retry: bool = False,
        max_retries: int = 3
    ) -> bool:
        """
        Handle job failure with optional retry logic.
        
        Args:
            job_id: Job ID that failed
            error_message: Error message describing the failure
            should_retry: Whether to retry the job
            max_retries: Maximum number of retries allowed
            
        Returns:
            True if job will be retried, False if marked as failed
        """
        job = self.db.query(ProcessingJob).filter(
            ProcessingJob.id == job_id
        ).first()
        
        if not job:
            logger.warning(f"Job {job_id} not found for failure handling")
            return False
        
        # Check if we should retry
        if should_retry and job.retry_count < max_retries:
            # Reset to pending for retry
            job.status = JobStatus.PENDING.value
            job.started_at = None
            job.retry_count += 1
            job.error_message = f"Retry {job.retry_count}: {error_message}"
            
            # Reset progress tracking
            progress = self.db.query(ProgressTracking).filter(
                ProgressTracking.job_id == job.id
            ).first()
            
            if progress:
                progress.current_state = ProcessingState.UPLOADING.value
                progress.progress_percentage = 0.0
                progress.updated_at = datetime.utcnow()
                progress.details = json.dumps({"retry_reason": error_message})
            
            self.db.commit()
            logger.info(f"Job {job_id} queued for retry {job.retry_count}/{max_retries}")
            return True
        else:
            # Mark as permanently failed
            job.status = JobStatus.FAILED.value
            job.completed_at = datetime.utcnow()
            job.error_message = error_message
            
            # Update progress tracking
            progress = self.db.query(ProgressTracking).filter(
                ProgressTracking.job_id == job.id
            ).first()
            
            if progress:
                progress.current_state = ProcessingState.FAILED.value
                progress.updated_at = datetime.utcnow()
                progress.details = json.dumps({"error": error_message, "final_failure": True})
            
            self.db.commit()
            logger.error(f"Job {job_id} marked as failed after {job.retry_count} retries: {error_message}")
            return False
    
    def get_queue_stats(self) -> dict:
        """
        Get queue statistics.
        
        Returns:
            Dictionary with queue statistics
        """
        stats = {}
        
        # Count jobs by status
        for status in JobStatus:
            count = self.db.query(func.count(ProcessingJob.id)).filter(
                ProcessingJob.status == status.value
            ).scalar()
            stats[status.value.lower()] = count
        
        # Add concurrency info
        stats['max_concurrent_jobs'] = self.max_concurrent_jobs
        stats['available_slots'] = max(0, self.max_concurrent_jobs - stats.get('running', 0))
        
        return stats
    
    def cleanup_old_jobs(self, days_to_keep: int = 30) -> int:
        """
        Clean up old completed and failed jobs.
        
        Args:
            days_to_keep: Number of days to keep job history
            
        Returns:
            Number of jobs cleaned up
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
        
        old_jobs = self.db.query(ProcessingJob).filter(
            and_(
                ProcessingJob.status.in_([JobStatus.COMPLETED.value, JobStatus.FAILED.value]),
                ProcessingJob.completed_at < cutoff_date
            )
        ).all()
        
        count = len(old_jobs)
        for job in old_jobs:
            self.db.delete(job)
        
        if count > 0:
            self.db.commit()
            logger.info(f"Cleaned up {count} old jobs")
        
        return count