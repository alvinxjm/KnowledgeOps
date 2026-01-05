"""
Progress service for tracking document processing progress with real-time updates.
"""

import uuid
import json
import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, AsyncGenerator, List
from sqlalchemy.orm import Session

from models.job import ProgressTracking, ProcessingJob
from config.logging import get_logger
from services.queue_service import ProcessingState

logger = get_logger(__name__)


class ProgressService:
    """Service for managing processing progress tracking."""
    
    # Valid state transitions for the processing state machine
    VALID_TRANSITIONS = {
        ProcessingState.UPLOADING: [ProcessingState.PARSING, ProcessingState.FAILED],
        ProcessingState.PARSING: [ProcessingState.EMBEDDING, ProcessingState.FAILED],
        ProcessingState.EMBEDDING: [ProcessingState.STORING, ProcessingState.FAILED],
        ProcessingState.STORING: [ProcessingState.COMPLETED, ProcessingState.FAILED],
        ProcessingState.COMPLETED: [],  # Terminal state
        ProcessingState.FAILED: []  # Terminal state
    }
    
    def __init__(self, db: Session):
        self.db = db
    
    def _validate_state_transition(self, current_state: ProcessingState, new_state: ProcessingState) -> bool:
        """
        Validate if a state transition is allowed.
        
        Args:
            current_state: Current processing state
            new_state: New processing state to transition to
            
        Returns:
            True if transition is valid, False otherwise
        """
        if current_state not in self.VALID_TRANSITIONS:
            logger.warning(f"Unknown current state: {current_state}")
            return False
        
        valid_next_states = self.VALID_TRANSITIONS[current_state]
        is_valid = new_state in valid_next_states
        
        if not is_valid:
            logger.warning(f"Invalid state transition: {current_state} -> {new_state}")
        
        return is_valid
    
    def get_valid_next_states(self, current_state: ProcessingState) -> List[ProcessingState]:
        """
        Get list of valid next states from current state.
        
        Args:
            current_state: Current processing state
            
        Returns:
            List of valid next states
        """
        return self.VALID_TRANSITIONS.get(current_state, [])
    
    def create_progress_tracker(self, job_id: str) -> str:
        """
        Create a progress tracker for a job.
        
        Args:
            job_id: Processing job ID
            
        Returns:
            Progress tracker ID
        """
        progress = ProgressTracking(
            id=str(uuid.uuid4()),
            job_id=job_id,
            current_state=ProcessingState.UPLOADING.value,
            progress_percentage=0.0
        )
        
        self.db.add(progress)
        self.db.commit()
        self.db.refresh(progress)
        
        logger.info(f"Created progress tracker {progress.id} for job {job_id}")
        return progress.id
    
    def update_progress(
        self,
        progress_id: str,
        state: ProcessingState,
        progress_percentage: float = None,
        details: Optional[Dict[str, Any]] = None,
        force_transition: bool = False
    ) -> bool:
        """
        Update progress information with state transition validation.
        
        Args:
            progress_id: Progress tracker ID
            state: New processing state
            progress_percentage: Progress percentage (0-100)
            details: Additional details as dictionary
            force_transition: Skip state transition validation if True
            
        Returns:
            True if update was successful, False if invalid transition
        """
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.id == progress_id
        ).first()
        
        if not progress:
            logger.warning(f"Progress tracker {progress_id} not found")
            return False
        
        # Validate state transition unless forced
        if not force_transition:
            current_state = ProcessingState(progress.current_state)
            if not self._validate_state_transition(current_state, state):
                logger.error(f"Invalid state transition for progress {progress_id}: {current_state} -> {state}")
                return False
        
        progress.current_state = state.value
        progress.updated_at = datetime.utcnow()
        
        if progress_percentage is not None:
            progress.progress_percentage = max(0.0, min(100.0, progress_percentage))
        
        if details is not None:
            progress.details = json.dumps(details)
        
        self.db.commit()
        
        logger.debug(f"Updated progress {progress_id}: {state.value} ({progress_percentage}%)")
        return True
    
    def get_progress(self, progress_id: str) -> Optional[Dict[str, Any]]:
        """
        Get current progress information.
        
        Args:
            progress_id: Progress tracker ID
            
        Returns:
            Progress information dictionary or None if not found
        """
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.id == progress_id
        ).first()
        
        if not progress:
            return None
        
        details = None
        if progress.details:
            try:
                details = json.loads(progress.details)
            except json.JSONDecodeError:
                logger.warning(f"Failed to parse progress details for {progress_id}")
        
        return {
            "id": progress.id,
            "job_id": progress.job_id,
            "current_state": progress.current_state,
            "progress_percentage": progress.progress_percentage,
            "details": details,
            "created_at": progress.created_at.isoformat(),
            "updated_at": progress.updated_at.isoformat()
        }
    
    def get_progress_by_job_id(self, job_id: str) -> Optional[Dict[str, Any]]:
        """
        Get progress information by job ID.
        
        Args:
            job_id: Processing job ID
            
        Returns:
            Progress information dictionary or None if not found
        """
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.job_id == job_id
        ).first()
        
        if not progress:
            return None
        
        return self.get_progress(progress.id)
    
    def get_current_state(self, progress_id: str) -> Optional[ProcessingState]:
        """
        Get current processing state for a progress tracker.
        
        Args:
            progress_id: Progress tracker ID
            
        Returns:
            Current processing state or None if not found
        """
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.id == progress_id
        ).first()
        
        if not progress:
            return None
        
        try:
            return ProcessingState(progress.current_state)
        except ValueError:
            logger.warning(f"Invalid state '{progress.current_state}' for progress {progress_id}")
            return None
    
    def is_terminal_state(self, state: ProcessingState) -> bool:
        """
        Check if a state is terminal (no further transitions possible).
        
        Args:
            state: Processing state to check
            
        Returns:
            True if state is terminal, False otherwise
        """
        return state in [ProcessingState.COMPLETED, ProcessingState.FAILED]
    
    def get_progress_percentage_for_state(self, state: ProcessingState) -> float:
        """
        Get typical progress percentage for a given state.
        
        Args:
            state: Processing state
            
        Returns:
            Typical progress percentage for the state
        """
        state_percentages = {
            ProcessingState.UPLOADING: 10.0,
            ProcessingState.PARSING: 30.0,
            ProcessingState.EMBEDDING: 70.0,
            ProcessingState.STORING: 90.0,
            ProcessingState.COMPLETED: 100.0,
            ProcessingState.FAILED: 0.0  # Keep last known percentage
        }
        return state_percentages.get(state, 0.0)
    
    def mark_job_completed(self, job_id: str) -> bool:
        """
        Mark job as completed with 100% progress.
        
        Args:
            job_id: Processing job ID
            
        Returns:
            True if successful, False if invalid transition
        """
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.job_id == job_id
        ).first()
        
        if not progress:
            logger.warning(f"Progress tracker for job {job_id} not found")
            return False
        
        current_state = ProcessingState(progress.current_state)
        if not self._validate_state_transition(current_state, ProcessingState.COMPLETED):
            logger.error(f"Cannot mark job {job_id} as completed from state {current_state}")
            return False
        
        progress.current_state = ProcessingState.COMPLETED.value
        progress.progress_percentage = 100.0
        progress.updated_at = datetime.utcnow()
        self.db.commit()
        
        logger.info(f"Marked job {job_id} as completed")
        return True
    
    def mark_job_failed(self, job_id: str, error_message: str) -> bool:
        """
        Mark job as failed with error details.
        
        Args:
            job_id: Processing job ID
            error_message: Error message
            
        Returns:
            True if successful, False if already in terminal state
        """
        progress = self.db.query(ProgressTracking).filter(
            ProgressTracking.job_id == job_id
        ).first()
        
        if not progress:
            logger.warning(f"Progress tracker for job {job_id} not found")
            return False
        
        current_state = ProcessingState(progress.current_state)
        
        # FAILED can be reached from any non-terminal state
        if current_state in [ProcessingState.COMPLETED, ProcessingState.FAILED]:
            logger.warning(f"Job {job_id} is already in terminal state {current_state}")
            return False
        
        progress.current_state = ProcessingState.FAILED.value
        progress.updated_at = datetime.utcnow()
        progress.details = json.dumps({"error": error_message})
        self.db.commit()
        
        logger.info(f"Marked job {job_id} as failed: {error_message}")
        return True
    
    def get_job_progress_history(self, job_id: str) -> List[Dict[str, Any]]:
        """
        Get progress history for a job.
        
        Args:
            job_id: Processing job ID
            
        Returns:
            List of progress updates
        """
        # For now, we only store current progress
        # In a more advanced implementation, we could store progress history
        progress = self.get_progress_by_job_id(job_id)
        return [progress] if progress else []
    
    async def stream_progress(
        self, 
        progress_id: str, 
        poll_interval: float = 1.0,
        timeout: Optional[float] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stream progress updates via Server-Sent Events.
        
        Args:
            progress_id: Progress tracker ID
            poll_interval: Polling interval in seconds (default: 1.0)
            timeout: Maximum streaming time in seconds (None for no timeout)
            
        Yields:
            Progress update dictionaries
        """
        start_time = datetime.utcnow()
        last_updated = None
        first_update = True
        
        while True:
            try:
                # Get current progress
                progress = self.get_progress(progress_id)
                
                if progress is None:
                    # Progress tracker not found, yield error and stop
                    yield {
                        "type": "error",
                        "message": f"Progress tracker {progress_id} not found",
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    break
                
                # Check if progress was updated since last check OR if this is the first update
                current_updated = progress["updated_at"]
                if first_update or last_updated is None or current_updated != last_updated:
                    # Progress was updated or this is the initial state, yield the update
                    yield {
                        "type": "progress",
                        "data": progress,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    last_updated = current_updated
                    first_update = False
                
                # Check if we've reached a terminal state
                current_state = ProcessingState(progress["current_state"])
                if self.is_terminal_state(current_state):
                    # Send final update and stop streaming
                    yield {
                        "type": "complete",
                        "data": progress,
                        "final_state": current_state.value,
                        "timestamp": datetime.utcnow().isoformat()
                    }
                    break
                
                # Check timeout
                if timeout is not None:
                    elapsed = (datetime.utcnow() - start_time).total_seconds()
                    if elapsed >= timeout:
                        yield {
                            "type": "timeout",
                            "message": f"Streaming timeout after {timeout} seconds",
                            "timestamp": datetime.utcnow().isoformat()
                        }
                        break
                
                # Wait before next poll
                await asyncio.sleep(poll_interval)
                
            except Exception as e:
                logger.error(f"Error streaming progress {progress_id}: {str(e)}")
                yield {
                    "type": "error",
                    "message": f"Streaming error: {str(e)}",
                    "timestamp": datetime.utcnow().isoformat()
                }
                break
    
    async def stream_progress_by_job_id(
        self, 
        job_id: str, 
        poll_interval: float = 1.0,
        timeout: Optional[float] = None
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        Stream progress updates by job ID via Server-Sent Events.
        
        Args:
            job_id: Processing job ID
            poll_interval: Polling interval in seconds (default: 1.0)
            timeout: Maximum streaming time in seconds (None for no timeout)
            
        Yields:
            Progress update dictionaries
        """
        # Find progress tracker for the job
        progress_info = self.get_progress_by_job_id(job_id)
        if progress_info is None:
            yield {
                "type": "error",
                "message": f"No progress tracker found for job {job_id}",
                "timestamp": datetime.utcnow().isoformat()
            }
            return
        
        # Stream using the progress ID
        async for update in self.stream_progress(
            progress_info["id"], 
            poll_interval=poll_interval, 
            timeout=timeout
        ):
            yield update
    
    def format_sse_data(self, data: Dict[str, Any]) -> str:
        """
        Format data for Server-Sent Events.
        
        Args:
            data: Data dictionary to format
            
        Returns:
            SSE-formatted string
        """
        json_data = json.dumps(data)
        return f"data: {json_data}\n\n"
    
    async def create_sse_stream(
        self, 
        progress_id: str, 
        poll_interval: float = 1.0,
        timeout: Optional[float] = None
    ) -> AsyncGenerator[str, None]:
        """
        Create a Server-Sent Events stream for progress updates.
        
        Args:
            progress_id: Progress tracker ID
            poll_interval: Polling interval in seconds (default: 1.0)
            timeout: Maximum streaming time in seconds (None for no timeout)
            
        Yields:
            SSE-formatted strings
        """
        # Send initial SSE headers
        yield "event: connected\n"
        yield f"data: {{\"message\": \"Connected to progress stream for {progress_id}\"}}\n\n"
        
        try:
            async for update in self.stream_progress(
                progress_id, 
                poll_interval=poll_interval, 
                timeout=timeout
            ):
                # Format as SSE event
                event_type = update.get("type", "progress")
                yield f"event: {event_type}\n"
                yield self.format_sse_data(update)
                
        except Exception as e:
            logger.error(f"Error in SSE stream for progress {progress_id}: {str(e)}")
            yield "event: error\n"
            yield self.format_sse_data({
                "type": "error",
                "message": f"Stream error: {str(e)}",
                "timestamp": datetime.utcnow().isoformat()
            })