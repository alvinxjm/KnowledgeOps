"""
Progress tracking API router with Server-Sent Events support.
"""

import sys
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from auth.dependencies import get_current_active_user, get_db, get_current_user_from_token
from models.user import User
from models.job import ProcessingJob
from services.progress_service import ProgressService
from services.queue_service import ProcessingState


# Response models
class ProgressResponse(BaseModel):
    """Progress information response model."""
    id: str
    job_id: str
    current_state: str
    progress_percentage: float
    details: Optional[dict] = None
    created_at: str
    updated_at: str


class MessageResponse(BaseModel):
    """Generic message response model."""
    message: str


# Create router
router = APIRouter(prefix="/progress", tags=["progress"])


def get_progress_service(db: Session = Depends(get_db)) -> ProgressService:
    """Dependency to get progress service."""
    return ProgressService(db)


def validate_job_ownership(job_id: str, user_id: str, db: Session) -> ProcessingJob:
    """
    Validate that the user owns the job.
    
    Args:
        job_id: Processing job ID
        user_id: User ID
        db: Database session
        
    Returns:
        Processing job if owned by user
        
    Raises:
        HTTPException: If job not found or access denied
    """
    # Get job and validate workspace ownership
    job = db.query(ProcessingJob).join(
        ProcessingJob.workspace
    ).filter(
        ProcessingJob.id == job_id,
        ProcessingJob.workspace.has(user_id=user_id)
    ).first()
    
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Progress tracker not found or access denied"
        )
    
    return job


@router.get("/{progress_id}", response_model=ProgressResponse)
async def get_progress(
    progress_id: str,
    current_user: User = Depends(get_current_active_user),
    progress_service: ProgressService = Depends(get_progress_service),
    db: Session = Depends(get_db)
):
    """
    Get current progress information for a processing job.
    
    Args:
        progress_id: Progress tracker ID (same as job ID)
        current_user: Current authenticated user
        progress_service: Progress service instance
        db: Database session
        
    Returns:
        Current progress information
        
    Raises:
        HTTPException: If progress tracker not found or user lacks access
    """
    # Validate job ownership (progress_id is the same as job_id)
    validate_job_ownership(progress_id, current_user.id, db)
    
    # Get progress information
    progress_info = progress_service.get_progress_by_job_id(progress_id)
    if not progress_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Progress information not found"
        )
    
    return ProgressResponse(**progress_info)


@router.get("/stream/{progress_id}")
async def stream_progress(
    progress_id: str,
    token: Optional[str] = None,
    progress_service: ProgressService = Depends(get_progress_service),
    db: Session = Depends(get_db),
    poll_interval: float = 1.0,
    timeout: Optional[float] = None
):
    """
    Stream real-time progress updates via Server-Sent Events.
    
    Args:
        progress_id: Progress tracker ID (same as job ID)
        token: JWT token for authentication (query parameter for EventSource)
        progress_service: Progress service instance
        db: Database session
        poll_interval: Polling interval in seconds (default: 1.0)
        timeout: Maximum streaming time in seconds (None for no timeout)
        
    Returns:
        Server-Sent Events stream
        
    Raises:
        HTTPException: If progress tracker not found or user lacks access
    """
    # Authenticate user from token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required"
        )
    
    try:
        current_user = await get_current_user_from_token(token)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )
    # Validate job ownership (progress_id is the same as job_id)
    validate_job_ownership(progress_id, current_user.id, db)
    
    # Get progress information to find the actual progress tracker ID
    progress_info = progress_service.get_progress_by_job_id(progress_id)
    if not progress_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Progress information not found"
        )
    
    actual_progress_id = progress_info["id"]
    
    # Create SSE stream
    async def generate_sse_stream():
        async for sse_data in progress_service.create_sse_stream(
            actual_progress_id,
            poll_interval=poll_interval,
            timeout=timeout
        ):
            yield sse_data
    
    return StreamingResponse(
        generate_sse_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control"
        }
    )


@router.get("/job/{job_id}", response_model=ProgressResponse)
async def get_progress_by_job_id(
    job_id: str,
    current_user: User = Depends(get_current_active_user),
    progress_service: ProgressService = Depends(get_progress_service),
    db: Session = Depends(get_db)
):
    """
    Get progress information by job ID.
    
    Args:
        job_id: Processing job ID
        current_user: Current authenticated user
        progress_service: Progress service instance
        db: Database session
        
    Returns:
        Progress information
        
    Raises:
        HTTPException: If job not found or user lacks access
    """
    # Validate job ownership
    validate_job_ownership(job_id, current_user.id, db)
    
    # Get progress information
    progress_info = progress_service.get_progress_by_job_id(job_id)
    if not progress_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Progress information not found"
        )
    
    return ProgressResponse(**progress_info)


@router.get("/job/{job_id}/stream")
async def stream_progress_by_job_id(
    job_id: str,
    token: Optional[str] = None,
    progress_service: ProgressService = Depends(get_progress_service),
    db: Session = Depends(get_db),
    poll_interval: float = 1.0,
    timeout: Optional[float] = None
):
    """
    Stream real-time progress updates by job ID via Server-Sent Events.
    
    Args:
        job_id: Processing job ID
        token: JWT token for authentication (query parameter for EventSource)
        progress_service: Progress service instance
        db: Database session
        poll_interval: Polling interval in seconds (default: 1.0)
        timeout: Maximum streaming time in seconds (None for no timeout)
        
    Returns:
        Server-Sent Events stream
        
    Raises:
        HTTPException: If job not found or user lacks access
    """
    # Authenticate user from token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token required"
        )
    
    try:
        current_user = await get_current_user_from_token(token)
    except HTTPException:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token"
        )
    
    # Validate job ownership
    validate_job_ownership(job_id, current_user.id, db)
    
    # Create SSE stream by job ID
    async def generate_sse_stream():
        async for update in progress_service.stream_progress_by_job_id(
            job_id,
            poll_interval=poll_interval,
            timeout=timeout
        ):
            # Format as SSE event
            event_type = update.get("type", "progress")
            yield f"event: {event_type}\n"
            yield progress_service.format_sse_data(update)
    
    return StreamingResponse(
        generate_sse_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Cache-Control"
        }
    )