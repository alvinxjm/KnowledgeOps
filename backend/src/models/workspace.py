"""
Workspace model for organizing documents and chat sessions.
"""

from sqlalchemy import Column, String, DateTime, ForeignKey, func
from sqlalchemy.orm import relationship
from .base import Base


class Workspace(Base):
    """Workspace model for organizing documents and chat sessions."""
    
    __tablename__ = "workspaces"
    
    # Primary key
    id = Column(String, primary_key=True)
    
    # Workspace metadata
    name = Column(String, nullable=False)
    description = Column(String)
    
    # Foreign key to user
    user_id = Column(String, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relationships
    user = relationship("User", back_populates="workspaces")
    documents = relationship("Document", back_populates="workspace", cascade="all, delete-orphan")
    document_chunks = relationship("DocumentChunk", back_populates="workspace", cascade="all, delete-orphan")
    processing_jobs = relationship("ProcessingJob", back_populates="workspace", cascade="all, delete-orphan")
    chat_sessions = relationship("ChatSession", back_populates="workspace", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Workspace(id='{self.id}', name='{self.name}', user_id='{self.user_id}')>"