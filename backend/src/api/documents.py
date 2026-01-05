"""
Document management API endpoints.
"""

from typing import List
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from pydantic import BaseModel, field_serializer
from datetime import datetime

from auth.dependencies import get_current_active_user, get_db
from models.user import User
from models.document import Document
from services.document_service import DocumentService, DocumentValidationError
from services.queue_service import QueueService, JobType
from config.logging import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])


class DocumentResponse(BaseModel):
    """Response model for document information."""
    id: str
    filename: str
    original_filename: str
    file_type: str
    file_size: int
    content_hash: str
    workspace_id: str
    processing_status: str
    created_at: datetime
    
    @field_serializer('created_at')
    def serialize_created_at(self, value: datetime) -> str:
        return value.isoformat()
    
    class Config:
        from_attributes = True


class DocumentUploadResponse(BaseModel):
    """Response model for document upload."""
    document: DocumentResponse
    progress_id: str
    message: str


@router.post("/upload", response_model=DocumentUploadResponse)
async def upload_document(
    workspace_id: str = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Upload a document to a workspace.
    
    Args:
        workspace_id: Target workspace ID
        file: Uploaded file
        current_user: Authenticated user
        db: Database session
        
    Returns:
        Document upload response
        
    Raises:
        HTTPException: If validation fails or upload error occurs
    """
    try:
        # Read file content
        file_content = await file.read()
        
        # Create document service
        doc_service = DocumentService(db)
        
        # Upload document with validation
        document = doc_service.upload_document(
            file_content=file_content,
            filename=file.filename,
            workspace_id=workspace_id,
            user_id=current_user.id
        )
        
        # Create processing job
        queue_service = QueueService(db)
        job = queue_service.enqueue_job(
            document_id=document.id,
            workspace_id=workspace_id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        logger.info(f"Document uploaded successfully: {document.id}, job: {job.id}")
        
        return DocumentUploadResponse(
            document=DocumentResponse.model_validate(document),
            progress_id=job.id,  # Use job ID as progress ID
            message="Document uploaded successfully and queued for processing"
        )
        
    except DocumentValidationError as e:
        logger.warning(f"Document validation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Document upload failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document upload failed"
        )


@router.get("/workspace/{workspace_id}", response_model=List[DocumentResponse])
async def get_workspace_documents(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get all documents in a workspace.
    
    Args:
        workspace_id: Workspace ID
        current_user: Authenticated user
        db: Database session
        
    Returns:
        List of documents
        
    Raises:
        HTTPException: If workspace access denied
    """
    try:
        doc_service = DocumentService(db)
        documents = doc_service.get_workspace_documents(workspace_id, current_user.id)
        
        return [DocumentResponse.model_validate(doc) for doc in documents]
        
    except DocumentValidationError as e:
        logger.warning(f"Workspace access denied: {e}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Failed to get workspace documents: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve documents"
        )


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Delete a document.
    
    Args:
        document_id: Document ID
        current_user: Authenticated user
        db: Database session
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If document not found or access denied
    """
    try:
        doc_service = DocumentService(db)
        doc_service.delete_document(document_id, current_user.id)
        
        logger.info(f"Document deleted successfully: {document_id}")
        
        return {"message": "Document deleted successfully"}
        
    except DocumentValidationError as e:
        logger.warning(f"Document deletion failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Document deletion failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Document deletion failed"
        )