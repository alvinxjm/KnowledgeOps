"""
Workspace management service.
Handles CRUD operations for workspaces with ownership validation.
"""

import uuid
from datetime import datetime
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.workspace import Workspace
from models.user import User


class WorkspaceService:
    """Service for managing workspace CRUD operations."""
    
    def __init__(self, db: Session):
        self.db = db
    
    async def create_workspace(
        self, 
        name: str, 
        user_id: str, 
        description: Optional[str] = None
    ) -> Workspace:
        """
        Create a new workspace for a user.
        
        Args:
            name: Workspace name
            user_id: ID of the user who owns the workspace
            description: Optional workspace description
            
        Returns:
            Created workspace
            
        Raises:
            ValueError: If user doesn't exist
            IntegrityError: If workspace creation fails
        """
        # Verify user exists
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            raise ValueError(f"User with ID {user_id} not found")
        
        # Create workspace
        workspace = Workspace(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            user_id=user_id
        )
        
        try:
            self.db.add(workspace)
            self.db.commit()
            self.db.refresh(workspace)
            return workspace
        except IntegrityError as e:
            self.db.rollback()
            raise IntegrityError(f"Failed to create workspace: {str(e)}", None, None)
    
    async def get_workspace(self, workspace_id: str, user_id: str) -> Optional[Workspace]:
        """
        Get a workspace by ID with ownership validation.
        
        Args:
            workspace_id: ID of the workspace to retrieve
            user_id: ID of the user requesting the workspace
            
        Returns:
            Workspace if found and user has access, None otherwise
        """
        return self.db.query(Workspace).filter(
            Workspace.id == workspace_id,
            Workspace.user_id == user_id
        ).first()
    
    async def get_user_workspaces(self, user_id: str) -> List[Workspace]:
        """
        Get all workspaces owned by a user.
        
        Args:
            user_id: ID of the user
            
        Returns:
            List of workspaces owned by the user
        """
        return self.db.query(Workspace).filter(
            Workspace.user_id == user_id
        ).order_by(Workspace.created_at.desc()).all()
    
    async def update_workspace(
        self, 
        workspace_id: str, 
        user_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None
    ) -> Optional[Workspace]:
        """
        Update a workspace with ownership validation.
        
        Args:
            workspace_id: ID of the workspace to update
            user_id: ID of the user requesting the update
            name: New workspace name (optional)
            description: New workspace description (optional)
            
        Returns:
            Updated workspace if found and user has access, None otherwise
        """
        workspace = await self.get_workspace(workspace_id, user_id)
        if not workspace:
            return None
        
        # Update fields if provided
        if name is not None:
            workspace.name = name
        if description is not None:
            workspace.description = description
        
        workspace.updated_at = datetime.utcnow()
        
        try:
            self.db.commit()
            self.db.refresh(workspace)
            return workspace
        except IntegrityError as e:
            self.db.rollback()
            raise IntegrityError(f"Failed to update workspace: {str(e)}", None, None)
    
    async def delete_workspace(self, workspace_id: str, user_id: str) -> bool:
        """
        Delete a workspace with ownership validation.
        Note: This is a basic delete - atomic deletion with cleanup is handled
        by a separate method in the comprehensive workspace service.
        
        Args:
            workspace_id: ID of the workspace to delete
            user_id: ID of the user requesting the deletion
            
        Returns:
            True if workspace was deleted, False if not found or no access
        """
        workspace = await self.get_workspace(workspace_id, user_id)
        if not workspace:
            return False
        
        try:
            self.db.delete(workspace)
            self.db.commit()
            return True
        except IntegrityError as e:
            self.db.rollback()
            raise IntegrityError(f"Failed to delete workspace: {str(e)}", None, None)
    
    async def validate_workspace_ownership(self, workspace_id: str, user_id: str) -> bool:
        """
        Validate that a user owns a specific workspace.
        
        Args:
            workspace_id: ID of the workspace
            user_id: ID of the user
            
        Returns:
            True if user owns the workspace, False otherwise
        """
        workspace = self.db.query(Workspace).filter(
            Workspace.id == workspace_id,
            Workspace.user_id == user_id
        ).first()
        return workspace is not None