"""
Document service for handling file uploads, validation, and metadata management.
"""

import hashlib
import uuid
from pathlib import Path
from typing import Optional, List, BinaryIO
from sqlalchemy.orm import Session
from sqlalchemy import func

from models.document import Document
from models.workspace import Workspace
from config.settings import settings
from config.logging import get_logger

logger = get_logger(__name__)


class DocumentValidationError(Exception):
    """Exception raised for document validation errors."""
    pass


class DocumentService:
    """Service for document upload, validation, and management."""
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_file_type(self, filename: str) -> str:
        """
        Validate file type based on extension.
        
        Args:
            filename: Original filename
            
        Returns:
            File type (pdf, docx, html)
            
        Raises:
            DocumentValidationError: If file type is not allowed
        """
        file_extension = Path(filename).suffix.lower().lstrip('.')
        
        # Map extensions to file types
        extension_map = {
            'pdf': 'pdf',
            'docx': 'docx',
            'doc': 'docx',  # Treat .doc as docx for processing
            'html': 'html',
            'htm': 'html'   # Treat .htm as html
        }
        
        if file_extension not in extension_map:
            allowed_extensions = list(extension_map.keys())
            raise DocumentValidationError(
                f"File type '{file_extension}' not allowed. "
                f"Allowed types: {', '.join(allowed_extensions)}"
            )
        
        file_type = extension_map[file_extension]
        if file_type not in settings.allowed_file_types:
            raise DocumentValidationError(
                f"File type '{file_type}' not allowed. "
                f"Allowed types: {', '.join(settings.allowed_file_types)}"
            )
        
        return file_type
    
    def validate_file_size(self, file_size: int) -> None:
        """
        Validate file size against configured limit.
        
        Args:
            file_size: File size in bytes
            
        Raises:
            DocumentValidationError: If file size exceeds limit
        """
        if file_size > settings.max_upload_bytes:
            size_mb = file_size / (1024 * 1024)
            raise DocumentValidationError(
                f"File size {size_mb:.1f}MB exceeds maximum allowed size "
                f"of {settings.max_upload_mb}MB"
            )
    
    def generate_content_hash(self, file_content: bytes) -> str:
        """
        Generate SHA-256 hash of file content.
        
        Args:
            file_content: File content as bytes
            
        Returns:
            SHA-256 hash as hex string
        """
        return hashlib.sha256(file_content).hexdigest()
    
    def check_duplicate_in_workspace(self, workspace_id: str, content_hash: str) -> Optional[Document]:
        """
        Check if document with same content hash exists in workspace.
        
        Args:
            workspace_id: Workspace ID
            content_hash: SHA-256 hash of file content
            
        Returns:
            Existing document if duplicate found, None otherwise
        """
        return self.db.query(Document).filter(
            Document.workspace_id == workspace_id,
            Document.content_hash == content_hash
        ).first()
    
    def check_workspace_document_limit(self, workspace_id: str) -> None:
        """
        Check if workspace has reached document limit.
        
        Args:
            workspace_id: Workspace ID
            
        Raises:
            DocumentValidationError: If workspace has reached document limit
        """
        document_count = self.db.query(func.count(Document.id)).filter(
            Document.workspace_id == workspace_id
        ).scalar()
        
        if document_count >= settings.max_docs_per_workspace:
            raise DocumentValidationError(
                f"Workspace has reached maximum document limit of "
                f"{settings.max_docs_per_workspace} documents"
            )
    
    def validate_workspace_access(self, workspace_id: str, user_id: str) -> Workspace:
        """
        Validate that user has access to workspace.
        
        Args:
            workspace_id: Workspace ID
            user_id: User ID
            
        Returns:
            Workspace object
            
        Raises:
            DocumentValidationError: If workspace not found or access denied
        """
        workspace = self.db.query(Workspace).filter(
            Workspace.id == workspace_id,
            Workspace.user_id == user_id
        ).first()
        
        if not workspace:
            raise DocumentValidationError(
                "Workspace not found or access denied"
            )
        
        return workspace
    
    def save_uploaded_file(self, file_content: bytes, filename: str, workspace_id: str) -> str:
        """
        Save uploaded file to disk.
        
        Args:
            file_content: File content as bytes
            filename: Original filename
            workspace_id: Workspace ID
            
        Returns:
            Path to saved file
        """
        # Create workspace-specific directory
        workspace_dir = settings.uploads_dir / workspace_id
        workspace_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate unique filename to avoid conflicts
        file_extension = Path(filename).suffix
        unique_filename = f"{uuid.uuid4()}{file_extension}"
        file_path = workspace_dir / unique_filename
        
        # Write file to disk
        with open(file_path, 'wb') as f:
            f.write(file_content)
        
        logger.info(f"Saved file {filename} to {file_path}")
        return str(file_path)
    
    def create_document_record(
        self,
        filename: str,
        original_filename: str,
        file_type: str,
        file_size: int,
        content_hash: str,
        upload_path: str,
        workspace_id: str
    ) -> Document:
        """
        Create document record in database.
        
        Args:
            filename: Stored filename
            original_filename: Original filename
            file_type: File type (pdf, docx, html)
            file_size: File size in bytes
            content_hash: SHA-256 hash
            upload_path: Path to uploaded file
            workspace_id: Workspace ID
            
        Returns:
            Created document record
        """
        document = Document(
            id=str(uuid.uuid4()),
            filename=filename,
            original_filename=original_filename,
            file_type=file_type,
            file_size=file_size,
            content_hash=content_hash,
            upload_path=upload_path,
            workspace_id=workspace_id
        )
        
        self.db.add(document)
        self.db.commit()
        self.db.refresh(document)
        
        logger.info(f"Created document record {document.id} for {original_filename}")
        return document
    
    def upload_document(
        self,
        file_content: bytes,
        filename: str,
        workspace_id: str,
        user_id: str
    ) -> Document:
        """
        Complete document upload process with validation.
        
        Args:
            file_content: File content as bytes
            filename: Original filename
            workspace_id: Workspace ID
            user_id: User ID
            
        Returns:
            Created document record
            
        Raises:
            DocumentValidationError: If validation fails
        """
        # Validate workspace access
        workspace = self.validate_workspace_access(workspace_id, user_id)
        
        # Validate file type
        file_type = self.validate_file_type(filename)
        
        # Validate file size
        file_size = len(file_content)
        self.validate_file_size(file_size)
        
        # Generate content hash
        content_hash = self.generate_content_hash(file_content)
        
        # Check for duplicates
        existing_doc = self.check_duplicate_in_workspace(workspace_id, content_hash)
        if existing_doc:
            raise DocumentValidationError(
                f"Document with same content already exists: {existing_doc.original_filename}"
            )
        
        # Check workspace document limit
        self.check_workspace_document_limit(workspace_id)
        
        # Save file to disk
        upload_path = self.save_uploaded_file(file_content, filename, workspace_id)
        
        # Create database record
        document = self.create_document_record(
            filename=Path(upload_path).name,
            original_filename=filename,
            file_type=file_type,
            file_size=file_size,
            content_hash=content_hash,
            upload_path=upload_path,
            workspace_id=workspace_id
        )
        
        return document
    
    def get_workspace_documents(self, workspace_id: str, user_id: str) -> List[Document]:
        """
        Get all completed documents in a workspace.
        
        Args:
            workspace_id: Workspace ID
            user_id: User ID
            
        Returns:
            List of completed documents only
            
        Raises:
            DocumentValidationError: If workspace access denied
        """
        # Validate workspace access
        self.validate_workspace_access(workspace_id, user_id)
        
        return self.db.query(Document).filter(
            Document.workspace_id == workspace_id,
            Document.processing_status == "COMPLETED"
        ).order_by(Document.created_at.desc()).all()
    
    def delete_document(self, document_id: str, user_id: str) -> None:
        """
        Delete a document and its file.
        
        Args:
            document_id: Document ID
            user_id: User ID
            
        Raises:
            DocumentValidationError: If document not found or access denied
        """
        # Get document with workspace access check
        document = self.db.query(Document).join(Workspace).filter(
            Document.id == document_id,
            Workspace.user_id == user_id
        ).first()
        
        if not document:
            raise DocumentValidationError(
                "Document not found or access denied"
            )
        
        # Delete file from disk
        try:
            file_path = Path(document.upload_path)
            if file_path.exists():
                file_path.unlink()
                logger.info(f"Deleted file {document.upload_path}")
        except Exception as e:
            logger.warning(f"Failed to delete file {document.upload_path}: {e}")
        
        # Delete database record
        self.db.delete(document)
        self.db.commit()
        
        logger.info(f"Deleted document {document_id}")