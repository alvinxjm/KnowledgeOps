"""
Document model for uploaded files and their metadata.
"""

from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, func, UniqueConstraint
from sqlalchemy.orm import relationship
from .base import Base


class Document(Base):
    """Document model for uploaded files and their metadata."""
    
    __tablename__ = "documents"
    
    # Primary key
    id = Column(String, primary_key=True)
    
    # File metadata
    filename = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    file_size = Column(Integer, nullable=False)
    content_hash = Column(String, nullable=False, index=True)
    upload_path = Column(String, nullable=False)
    
    # Processing status
    processing_status = Column(String, default="PROCESSING", nullable=False, index=True)
    
    # Foreign key to workspace
    workspace_id = Column(String, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    
    # Relationships
    workspace = relationship("Workspace", back_populates="documents")
    chunks = relationship("DocumentChunk", back_populates="document", cascade="all, delete-orphan")
    processing_jobs = relationship("ProcessingJob", back_populates="document", cascade="all, delete-orphan")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('workspace_id', 'content_hash', name='uq_workspace_content_hash'),
    )
    
    def __repr__(self):
        return f"<Document(id='{self.id}', filename='{self.filename}', workspace_id='{self.workspace_id}')>"


class DocumentChunk(Base):
    """Document chunk model for processed segments with embeddings and metadata."""
    
    __tablename__ = "document_chunks"
    
    # Primary key
    id = Column(String, primary_key=True)
    
    # Foreign keys
    document_id = Column(String, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    workspace_id = Column(String, ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Chunk metadata
    chunk_index = Column(Integer, nullable=False)
    content = Column(String, nullable=False)
    page_number = Column(Integer)  # For PDFs
    section_path = Column(String)  # For DOCX/HTML
    token_count = Column(Integer, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    
    # Relationships
    document = relationship("Document", back_populates="chunks")
    workspace = relationship("Workspace", back_populates="document_chunks")
    
    def __repr__(self):
        return f"<DocumentChunk(id='{self.id}', document_id='{self.document_id}', chunk_index={self.chunk_index})>"