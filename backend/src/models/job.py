"""
Processing job and progress tracking models.
"""

from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Float, func
from sqlalchemy.orm import relationship
from .base import Base


class ProcessingJob(Base):
    """Processing job model for document processing queue management."""
    
    __tablename__ = "processing_jobs"
    
    # Primary key
    id = Column(String, primary_key=True)
    
    # Foreign keys
    document_id = Column(String, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Job metadata
    job_type = Column(String, nullable=False)
    status = Column(String, nullable=False, index=True)
    error_message = Column(String)
    retry_count = Column(Integer, default=0, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    started_at = Column(DateTime)
    completed_at = Column(DateTime)
    
    # Relationships
    document = relationship("Document", back_populates="processing_jobs")
    workspace = relationship("Workspace", back_populates="processing_jobs")
    progress_tracking = relationship("ProgressTracking", back_populates="job", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ProcessingJob(id='{self.id}', status='{self.status}', document_id='{self.document_id}')>"


class ProgressTracking(Base):
    """Progress tracking model for real-time processing updates."""
    
    __tablename__ = "progress_tracking"
    
    # Primary key
    id = Column(String, primary_key=True)
    
    # Foreign key to job
    job_id = Column(String, ForeignKey("processing_jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Progress information
    current_state = Column(String, nullable=False)
    progress_percentage = Column(Float, default=0.0, nullable=False)
    details = Column(String)  # JSON string for additional details
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    job = relationship("ProcessingJob", back_populates="progress_tracking")
    
    def __repr__(self):
        return f"<ProgressTracking(id='{self.id}', job_id='{self.job_id}', state='{self.current_state}')>"