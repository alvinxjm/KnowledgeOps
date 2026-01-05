"""
Chat API router for handling chat sessions and messages.
"""

import sys
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from auth.dependencies import get_current_active_user, get_db
from models.user import User
from models.workspace import Workspace
from services.chat_service import chat_service, ChatServiceError


# Request/Response models
class CreateChatSessionRequest(BaseModel):
    """Create chat session request model."""
    workspace_id: str
    title: Optional[str] = None


class SendMessageRequest(BaseModel):
    """Send message request model."""
    content: str


class UpdateSessionTitleRequest(BaseModel):
    """Update session title request model."""
    title: str


class CitationResponse(BaseModel):
    """Citation response model."""
    document_id: str
    filename: str
    page_number: Optional[int] = None
    section_path: Optional[str] = None
    file_type: str
    formatted: str


class ChatMessageResponse(BaseModel):
    """Chat message response model."""
    id: str
    session_id: str
    role: str
    content: str
    citations: List[CitationResponse] = []
    created_at: str


class ChatSessionResponse(BaseModel):
    """Chat session response model."""
    id: str
    workspace_id: str
    user_id: str
    title: str
    created_at: str
    updated_at: str
    # Enhanced fields for UI improvements
    message_preview: Optional[str] = None
    message_count: Optional[int] = None
    last_activity: Optional[str] = None


class SendMessageResponse(BaseModel):
    """Send message response model."""
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class MessageResponse(BaseModel):
    """Generic message response model."""
    message: str


# Create router
router = APIRouter(prefix="/chat", tags=["chat"])


def validate_workspace_access(workspace_id: str, user_id: str, db: Session) -> Workspace:
    """
    Validate that user has access to workspace.
    
    Args:
        workspace_id: Workspace ID
        user_id: User ID
        db: Database session
        
    Returns:
        Workspace if user has access
        
    Raises:
        HTTPException: If workspace not found or access denied
    """
    workspace = db.query(Workspace).filter(
        Workspace.id == workspace_id,
        Workspace.user_id == user_id
    ).first()
    
    if not workspace:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Workspace not found or access denied"
        )
    
    return workspace


def format_citations(citations_data: List[dict]) -> List[CitationResponse]:
    """Format citations data into response models."""
    return [
        CitationResponse(
            document_id=citation.get("document_id", ""),
            filename=citation.get("filename", ""),
            page_number=citation.get("page_number"),
            section_path=citation.get("section_path"),
            file_type=citation.get("file_type", "unknown"),
            formatted=citation.get("formatted", "")
        )
        for citation in citations_data
    ]


def format_message_response(message, citations_data: List[dict] = None) -> ChatMessageResponse:
    """Format a chat message into response model."""
    if citations_data is None:
        citations_data = chat_service.parse_message_citations(message)
    
    return ChatMessageResponse(
        id=message.id,
        session_id=message.session_id,
        role=message.role,
        content=message.content,
        citations=format_citations(citations_data),
        created_at=message.created_at.isoformat()
    )


@router.post("/sessions", response_model=ChatSessionResponse, status_code=status.HTTP_201_CREATED)
async def create_chat_session(
    request: CreateChatSessionRequest,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Create a new chat session in a workspace.
    
    Args:
        request: Chat session creation request
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Created chat session
        
    Raises:
        HTTPException: If workspace access denied or creation fails
    """
    try:
        # Validate workspace access
        validate_workspace_access(request.workspace_id, current_user.id, db)
        
        # Create chat session
        session = await chat_service.create_chat_session(
            workspace_id=request.workspace_id,
            user_id=current_user.id,
            title=request.title
        )
        
        return ChatSessionResponse(
            id=session.id,
            workspace_id=session.workspace_id,
            user_id=session.user_id,
            title=session.title,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat()
        )
        
    except ChatServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/sessions/{workspace_id}", response_model=List[ChatSessionResponse])
async def get_workspace_chat_sessions(
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
    limit: int = 50,
    include_previews: bool = True
):
    """
    Get all chat sessions for a workspace.
    
    Args:
        workspace_id: Workspace ID
        current_user: Current authenticated user
        db: Database session
        limit: Maximum number of sessions to return
        include_previews: Whether to include message previews and metadata
        
    Returns:
        List of chat sessions
        
    Raises:
        HTTPException: If workspace access denied or retrieval fails
    """
    try:
        # Validate workspace access
        validate_workspace_access(workspace_id, current_user.id, db)
        
        if include_previews:
            # Get sessions with previews
            sessions_data = await chat_service.list_user_sessions_with_previews(
                user_id=current_user.id,
                workspace_id=workspace_id,
                limit=limit
            )
            
            return [
                ChatSessionResponse(
                    id=session['id'],
                    workspace_id=session['workspace_id'],
                    user_id=session['user_id'],
                    title=session['title'],
                    created_at=session['created_at'],
                    updated_at=session['updated_at'],
                    message_preview=session['message_preview'],
                    message_count=session['message_count'],
                    last_activity=session['last_activity']
                )
                for session in sessions_data
            ]
        else:
            # Get basic sessions
            sessions = await chat_service.list_user_sessions(
                user_id=current_user.id,
                workspace_id=workspace_id,
                limit=limit
            )
            
            return [
                ChatSessionResponse(
                    id=session.id,
                    workspace_id=session.workspace_id,
                    user_id=session.user_id,
                    title=session.title,
                    created_at=session.created_at.isoformat(),
                    updated_at=session.updated_at.isoformat()
                )
                for session in sessions
            ]
        
    except ChatServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/sessions/{workspace_id}/{session_id}", response_model=ChatSessionResponse)
async def get_chat_session_with_preview(
    workspace_id: str,
    session_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific chat session with preview and metadata.
    
    Args:
        workspace_id: Workspace ID
        session_id: Session ID
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Chat session with preview
        
    Raises:
        HTTPException: If session not found, access denied, or retrieval fails
    """
    try:
        # Validate workspace access
        validate_workspace_access(workspace_id, current_user.id, db)
        
        # Get session with preview
        session_data = await chat_service.get_session_with_preview(
            session_id=session_id,
            user_id=current_user.id
        )
        
        if not session_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found or access denied"
            )
        
        return ChatSessionResponse(
            id=session_data['id'],
            workspace_id=session_data['workspace_id'],
            user_id=session_data['user_id'],
            title=session_data['title'],
            created_at=session_data['created_at'],
            updated_at=session_data['updated_at'],
            message_preview=session_data['message_preview'],
            message_count=session_data['message_count'],
            last_activity=session_data['last_activity']
        )
        
    except ChatServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/sessions/{session_id}/messages", response_model=List[ChatMessageResponse])
async def get_session_messages(
    session_id: str,
    current_user: User = Depends(get_current_active_user),
    limit: int = 100
):
    """
    Get all messages for a chat session.
    
    Args:
        session_id: Chat session ID
        current_user: Current authenticated user
        limit: Maximum number of messages to return
        
    Returns:
        List of chat messages
        
    Raises:
        HTTPException: If session not found, access denied, or retrieval fails
    """
    try:
        # Get messages (includes ownership validation)
        messages = await chat_service.get_session_messages(
            session_id=session_id,
            user_id=current_user.id,
            limit=limit
        )
        
        return [
            format_message_response(message)
            for message in messages
        ]
        
    except ChatServiceError as e:
        if "not found or access denied" in str(e):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found or access denied"
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/sessions/{session_id}/messages", response_model=SendMessageResponse)
async def send_message(
    session_id: str,
    request: SendMessageRequest,
    current_user: User = Depends(get_current_active_user)
):
    """
    Send a message to a chat session and get AI response.
    
    Args:
        session_id: Chat session ID
        request: Message content
        current_user: Current authenticated user
        
    Returns:
        Both user message and assistant response
        
    Raises:
        HTTPException: If session not found, access denied, or processing fails
    """
    try:
        # Process user message and get response
        user_message, assistant_message = await chat_service.process_user_message(
            session_id=session_id,
            user_id=current_user.id,
            user_message=request.content
        )
        
        # Parse citations for assistant message
        assistant_citations = chat_service.parse_message_citations(assistant_message)
        
        return SendMessageResponse(
            user_message=format_message_response(user_message),
            assistant_message=format_message_response(assistant_message, assistant_citations)
        )
        
    except ChatServiceError as e:
        if "not found or access denied" in str(e):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found or access denied"
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.put("/sessions/{session_id}/title", response_model=ChatSessionResponse)
async def update_session_title(
    session_id: str,
    request: UpdateSessionTitleRequest,
    current_user: User = Depends(get_current_active_user)
):
    """
    Update the title of a chat session.
    
    Args:
        session_id: Chat session ID
        request: New title
        current_user: Current authenticated user
        
    Returns:
        Updated chat session
        
    Raises:
        HTTPException: If session not found, access denied, or update fails
    """
    try:
        # Update session title
        session = await chat_service.update_session_title(
            session_id=session_id,
            user_id=current_user.id,
            new_title=request.title
        )
        
        if not session:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found or access denied"
            )
        
        return ChatSessionResponse(
            id=session.id,
            workspace_id=session.workspace_id,
            user_id=session.user_id,
            title=session.title,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat()
        )
        
    except ChatServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
async def delete_chat_session(
    session_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """
    Delete a chat session and all its messages.
    
    Args:
        session_id: Chat session ID
        current_user: Current authenticated user
        
    Returns:
        Success message
        
    Raises:
        HTTPException: If session not found, access denied, or deletion fails
    """
    try:
        # Delete session
        success = await chat_service.delete_chat_session(
            session_id=session_id,
            user_id=current_user.id
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Chat session not found or access denied"
            )
        
        return MessageResponse(message=f"Chat session {session_id} deleted successfully")
        
    except ChatServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


# Legacy endpoint for backward compatibility
@router.post("", response_model=SendMessageResponse)
async def send_chat_message(
    request: SendMessageRequest,
    workspace_id: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Send a chat message (legacy endpoint - creates session if needed).
    
    This endpoint provides backward compatibility by creating a session
    automatically if none exists for the workspace.
    
    Args:
        request: Message content
        workspace_id: Workspace ID (query parameter)
        current_user: Current authenticated user
        db: Database session
        
    Returns:
        Both user message and assistant response
        
    Raises:
        HTTPException: If workspace access denied or processing fails
    """
    try:
        # Validate workspace access
        validate_workspace_access(workspace_id, current_user.id, db)
        
        # Get or create a session for this workspace
        sessions = await chat_service.list_user_sessions(
            user_id=current_user.id,
            workspace_id=workspace_id,
            limit=1
        )
        
        if sessions:
            session_id = sessions[0].id
        else:
            # Create new session
            session = await chat_service.create_chat_session(
                workspace_id=workspace_id,
                user_id=current_user.id,
                title="Chat Session"
            )
            session_id = session.id
        
        # Process message
        user_message, assistant_message = await chat_service.process_user_message(
            session_id=session_id,
            user_id=current_user.id,
            user_message=request.content
        )
        
        # Parse citations for assistant message
        assistant_citations = chat_service.parse_message_citations(assistant_message)
        
        return SendMessageResponse(
            user_message=format_message_response(user_message),
            assistant_message=format_message_response(assistant_message, assistant_citations)
        )
        
    except ChatServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )