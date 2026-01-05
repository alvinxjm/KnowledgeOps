"""
Workspace management API router.
"""

import sys
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from auth.dependencies import get_current_active_user, get_db
from models.user import User
from models.workspace import Workspace
from services.comprehensive_workspace_service import ComprehensiveWorkspaceService


# Request/Response models
class CreateWorkspaceRequest(BaseModel):
    """Create workspace request model."""
    name: str
    description: Optional[str] = None


class UpdateWorkspaceRequest(BaseModel):
    """Update workspace request model."""
    name: Optional[str] = None
    description: Optional[str] = None


class WorkspaceResponse(BaseModel):
    """Workspace response model."""
    id: str
    name: str
    description: Optional[str]
    user_id: str
    created_at: str
    updated_at: str


class WorkspaceStorageInfo(BaseModel):
    """Workspace storage information model."""
    workspace_id: str
    document_count: int
    chunk_count: int
    chat_session_count: int
    chat_message_count: int
    total_file_size_bytes: int
    total_file_size_mb: float


class MessageResponse(BaseModel):
    """Generic message response model."""
    message: str


# Create router
router = APIRouter(prefix="/workspaces", tags=["workspaces"])


def get_workspace_service(db: Session = Depends(get_db)) -> ComprehensiveWorkspaceService:
    """Dependency to get workspace service."""
    return ComprehensiveWorkspaceService(db)


@router.get("", response_model=List[WorkspaceResponse])
async def get_user_workspaces(
    current_user: User = Depends(get_current_active_user),
    workspace_service: ComprehensiveWorkspaceService = Depends(get_workspace_service)
):
    """
    Get all workspaces owned by the current user.
    
    Args:
        current_user: Current authenticated user
        workspace_service: Workspace service instance
        
    Returns:
        List of user's workspaces
    """
    workspaces = await workspace_service.get_user_workspaces(current_user.id)
    
    return [
        WorkspaceResponse(
            id=workspace.id,
            name=workspace.name,
            description=workspace.description,
            user_id=workspace.user_id,
            created_at=workspace.created_at.isoformat(),
            updated_at=workspace.updated_at.isoformat()
        )
        for workspace in workspaces
    ]


@router.post("", response_model=WorkspaceResponse, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    request: CreateWorkspaceRequest,
    current_user: User = Depends(get_current_active_user),
    workspace_service: ComprehensiveWorkspaceService = Depends(get_workspace_service)
):
    """
    Create a new workspace for the current user.
    
    Args:
        request: Workspace creation request
        current_user: Current authenticated user
        workspace_service: Workspace service instance
        
    Returns:
        Created workspace
        
    Raises:
        HTTPException: If workspace creation fails
    """
    try:
        workspace = await workspace_service.create_workspace(
            name=request.name,
            user_id=current_user.id,
            description=request.description
        )
        
        return WorkspaceResponse(
            id=workspace.id,
            name=workspace.name,
            description=workspace.description,
            user_id=workspace.user_id,
            created_at=workspace.created_at.isoformat(),
            updated_at=workspace.updated_at.isoformat()
        )
        
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create workspace"
        )


@router.get("/{workspace_id}", response_model=WorkspaceResponse)
async def get_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    workspace_service: ComprehensiveWorkspaceService = Depends(get_workspace_service)
):
    """
    Get a specific workspace by ID.
    
    Args:
        workspace_id: ID of the workspace to retrieve
        current_user: Current authenticated user
        workspace_service: Workspace service instance
        
    Returns:
        Workspace information
        
    Raises:
        HTTPException: If workspace not found or user lacks access
    """
    workspace = await workspace_service.get_workspace(workspace_id, current_user.id)
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    return WorkspaceResponse(
        id=workspace.id,
        name=workspace.name,
        description=workspace.description,
        user_id=workspace.user_id,
        created_at=workspace.created_at.isoformat(),
        updated_at=workspace.updated_at.isoformat()
    )


@router.put("/{workspace_id}", response_model=WorkspaceResponse)
async def update_workspace(
    workspace_id: str,
    request: UpdateWorkspaceRequest,
    current_user: User = Depends(get_current_active_user),
    workspace_service: ComprehensiveWorkspaceService = Depends(get_workspace_service)
):
    """
    Update a workspace.
    
    Args:
        workspace_id: ID of the workspace to update
        request: Workspace update request
        current_user: Current authenticated user
        workspace_service: Workspace service instance
        
    Returns:
        Updated workspace
        
    Raises:
        HTTPException: If workspace not found, user lacks access, or update fails
    """
    try:
        workspace = await workspace_service.update_workspace(
            workspace_id=workspace_id,
            user_id=current_user.id,
            name=request.name,
            description=request.description
        )
        
        if not workspace:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Workspace not found"
            )
        
        return WorkspaceResponse(
            id=workspace.id,
            name=workspace.name,
            description=workspace.description,
            user_id=workspace.user_id,
            created_at=workspace.created_at.isoformat(),
            updated_at=workspace.updated_at.isoformat()
        )
        
    except IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update workspace"
        )


@router.delete("/{workspace_id}", response_model=MessageResponse)
async def delete_workspace(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    workspace_service: ComprehensiveWorkspaceService = Depends(get_workspace_service)
):
    """
    Delete a workspace and all associated data.
    
    This performs an atomic deletion of:
    - Workspace metadata
    - All documents and document chunks
    - All chat sessions and messages
    - All processing jobs
    - ChromaDB embeddings
    - Uploaded files
    
    Args:
        workspace_id: ID of the workspace to delete
        current_user: Current authenticated user
        workspace_service: Workspace service instance
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If workspace not found, user lacks access, or deletion fails
    """
    try:
        success = await workspace_service.delete_workspace_atomic(
            workspace_id=workspace_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Workspace not found"
            )
        
        return MessageResponse(message=f"Workspace {workspace_id} deleted successfully")
        
    except IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete workspace"
        )


@router.get("/{workspace_id}/storage", response_model=WorkspaceStorageInfo)
async def get_workspace_storage_info(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    workspace_service: ComprehensiveWorkspaceService = Depends(get_workspace_service)
):
    """
    Get storage information for a workspace.
    
    Args:
        workspace_id: ID of the workspace
        current_user: Current authenticated user
        workspace_service: Workspace service instance
        
    Returns:
        Workspace storage information
        
    Raises:
        HTTPException: If workspace not found or user lacks access
    """
    storage_info = await workspace_service.get_workspace_storage_info(
        workspace_id=workspace_id,
        user_id=current_user.id
    )
    
    if not storage_info:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found"
        )
    
    return WorkspaceStorageInfo(**storage_info)