"""
Chat service for managing chat sessions and messages with persistence.
Handles session creation, message storage, and conversation history management.
"""

import uuid
import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import desc

from models.chat import ChatSession, ChatMessage
from models.base import get_db, SessionLocal
from config.logging import get_logger
from services.chat_engine import chat_engine, ChatResponse, Citation

logger = get_logger(__name__)


class ChatServiceError(Exception):
    """Exception raised for chat service errors."""
    pass


class ChatService:
    """Service for managing chat sessions and messages."""
    
    def __init__(self):
        self.chat_engine = chat_engine
    
    async def create_chat_session(
        self, 
        workspace_id: str, 
        user_id: str, 
        title: Optional[str] = None
    ) -> ChatSession:
        """
        Create a new chat session.
        
        Args:
            workspace_id: Workspace ID for the session
            user_id: User ID who owns the session
            title: Optional title for the session
            
        Returns:
            Created ChatSession
            
        Raises:
            ChatServiceError: If session creation fails
        """
        try:
            session_id = str(uuid.uuid4())
            
            db = SessionLocal()
            try:
                # Create new chat session
                chat_session = ChatSession(
                    id=session_id,
                    workspace_id=workspace_id,
                    user_id=user_id,
                    title=title or f"New Chat"
                )
                
                db.add(chat_session)
                db.commit()
                db.refresh(chat_session)
                
                logger.info(f"Created chat session {session_id} for user {user_id} in workspace {workspace_id}")
                return chat_session
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to create chat session: {e}")
            raise ChatServiceError(f"Cannot create chat session: {str(e)}")
    
    async def get_chat_session(self, session_id: str, user_id: str) -> Optional[ChatSession]:
        """
        Get a chat session by ID, ensuring user ownership.
        
        Args:
            session_id: Session ID to retrieve
            user_id: User ID for ownership verification
            
        Returns:
            ChatSession if found and owned by user, None otherwise
            
        Raises:
            ChatServiceError: If retrieval fails
        """
        try:
            db = SessionLocal()
            try:
                session = db.query(ChatSession).filter(
                    ChatSession.id == session_id,
                    ChatSession.user_id == user_id
                ).first()
                
                return session
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to get chat session {session_id}: {e}")
            raise ChatServiceError(f"Cannot retrieve chat session: {str(e)}")
    
    async def list_user_sessions(
        self, 
        user_id: str, 
        workspace_id: Optional[str] = None,
        limit: int = 50
    ) -> List[ChatSession]:
        """
        List chat sessions for a user, optionally filtered by workspace.
        
        Args:
            user_id: User ID to list sessions for
            workspace_id: Optional workspace filter
            limit: Maximum number of sessions to return
            
        Returns:
            List of ChatSession objects
            
        Raises:
            ChatServiceError: If listing fails
        """
        try:
            db = SessionLocal()
            try:
                query = db.query(ChatSession).filter(ChatSession.user_id == user_id)
                
                if workspace_id:
                    query = query.filter(ChatSession.workspace_id == workspace_id)
                
                sessions = query.order_by(desc(ChatSession.updated_at)).limit(limit).all()
                
                logger.debug(f"Listed {len(sessions)} sessions for user {user_id}")
                return sessions
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to list sessions for user {user_id}: {e}")
            raise ChatServiceError(f"Cannot list chat sessions: {str(e)}")
    
    async def add_message(
        self, 
        session_id: str, 
        role: str, 
        content: str,
        citations: Optional[List[Citation]] = None
    ) -> ChatMessage:
        """
        Add a message to a chat session.
        
        Args:
            session_id: Session ID to add message to
            role: Message role ('user' or 'assistant')
            content: Message content
            citations: Optional list of citations for assistant messages
            
        Returns:
            Created ChatMessage
            
        Raises:
            ChatServiceError: If message creation fails
        """
        if role not in ['user', 'assistant']:
            raise ChatServiceError(f"Invalid message role: {role}")
        
        try:
            message_id = str(uuid.uuid4())
            
            # Serialize citations if provided
            citations_json = None
            if citations:
                citations_data = []
                for citation in citations:
                    citation_dict = {
                        'document_id': citation.document_id,
                        'filename': citation.filename,
                        'file_type': citation.file_type,
                        'formatted': citation.format()
                    }
                    if citation.page_number is not None:
                        citation_dict['page_number'] = citation.page_number
                    if citation.section_path:
                        citation_dict['section_path'] = citation.section_path
                    
                    citations_data.append(citation_dict)
                
                citations_json = json.dumps(citations_data)
            
            db = SessionLocal()
            try:
                # Verify session exists
                session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
                if not session:
                    raise ChatServiceError(f"Chat session {session_id} not found")
                
                # Create message
                message = ChatMessage(
                    id=message_id,
                    session_id=session_id,
                    role=role,
                    content=content,
                    citations=citations_json
                )
                
                db.add(message)
                
                # Update session timestamp
                session.updated_at = datetime.now()
                
                db.commit()
                db.refresh(message)
                
                logger.debug(f"Added {role} message to session {session_id}")
                return message
            finally:
                db.close()
                
        except ChatServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to add message to session {session_id}: {e}")
            raise ChatServiceError(f"Cannot add message: {str(e)}")
    
    async def get_session_messages(
        self, 
        session_id: str, 
        user_id: str,
        limit: int = 100
    ) -> List[ChatMessage]:
        """
        Get messages for a chat session, ensuring user ownership.
        
        Args:
            session_id: Session ID to get messages for
            user_id: User ID for ownership verification
            limit: Maximum number of messages to return
            
        Returns:
            List of ChatMessage objects ordered by creation time
            
        Raises:
            ChatServiceError: If retrieval fails
        """
        try:
            db = SessionLocal()
            try:
                # Verify session ownership
                session = db.query(ChatSession).filter(
                    ChatSession.id == session_id,
                    ChatSession.user_id == user_id
                ).first()
                
                if not session:
                    raise ChatServiceError(f"Chat session {session_id} not found or access denied")
                
                # Get messages
                messages = db.query(ChatMessage).filter(
                    ChatMessage.session_id == session_id
                ).order_by(ChatMessage.created_at).limit(limit).all()
                
                logger.debug(f"Retrieved {len(messages)} messages for session {session_id}")
                return messages
            finally:
                db.close()
                
        except ChatServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to get messages for session {session_id}: {e}")
            raise ChatServiceError(f"Cannot retrieve messages: {str(e)}")
    
    def parse_message_citations(self, message: ChatMessage) -> List[Dict[str, Any]]:
        """
        Parse citations from a message.
        
        Args:
            message: ChatMessage with citations
            
        Returns:
            List of citation dictionaries
        """
        if not message.citations:
            return []
        
        try:
            return json.loads(message.citations)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse citations for message {message.id}: {e}")
            return []
    
    def format_conversation_history(self, messages: List[ChatMessage]) -> List[Dict[str, str]]:
        """
        Format messages for use as conversation history in chat engine.
        
        Args:
            messages: List of ChatMessage objects
            
        Returns:
            List of formatted messages for chat engine
        """
        formatted_messages = []
        
        for message in messages:
            formatted_messages.append({
                'role': message.role,
                'content': message.content
            })
        
        return formatted_messages
    
    def generate_session_title(self, content: str, max_length: int = 50) -> str:
        """
        Generate a session title from message content.
        
        Args:
            content: Message content to generate title from
            max_length: Maximum length of the generated title
            
        Returns:
            Generated title
        """
        if not content or content.strip() == "":
            return "New Chat"
        
        # Clean the content - remove extra whitespace and newlines
        cleaned = content.strip().replace('\n', ' ').replace('\r', ' ')
        cleaned = ' '.join(cleaned.split())  # Normalize whitespace
        
        # If content is short enough, return as is
        if len(cleaned) <= max_length:
            return cleaned
        
        # Truncate at word boundary
        truncated = cleaned[:max_length]
        last_space_index = truncated.rfind(' ')
        
        if last_space_index > max_length * 0.7:
            return truncated[:last_space_index] + '...'
        
        return truncated + '...'
    
    def generate_message_preview(self, messages: List[ChatMessage], max_length: int = 60) -> str:
        """
        Generate a preview from the latest message in a session.
        
        Args:
            messages: List of messages in the session
            max_length: Maximum length of the preview
            
        Returns:
            Message preview string
        """
        if not messages:
            return "No messages yet"
        
        # Get the latest message
        latest_message = messages[-1]
        content = latest_message.content.strip()
        
        if len(content) <= max_length:
            return content
        
        # Truncate at word boundary
        truncated = content[:max_length]
        last_space_index = truncated.rfind(' ')
        
        if last_space_index > max_length * 0.7:
            return truncated[:last_space_index] + '...'
        
        return truncated + '...'
    
    async def get_session_with_preview(self, session_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a chat session with message preview and metadata.
        
        Args:
            session_id: Session ID to retrieve
            user_id: User ID for ownership verification
            
        Returns:
            Session data with preview and metadata, None if not found
            
        Raises:
            ChatServiceError: If retrieval fails
        """
        try:
            session = await self.get_chat_session(session_id, user_id)
            if not session:
                return None
            
            # Get messages for preview
            messages = await self.get_session_messages(session_id, user_id, limit=10)
            
            # Generate preview
            message_preview = self.generate_message_preview(messages)
            message_count = len(messages)
            
            return {
                'id': session.id,
                'workspace_id': session.workspace_id,
                'user_id': session.user_id,
                'title': session.title,
                'created_at': session.created_at.isoformat(),
                'updated_at': session.updated_at.isoformat(),
                'message_preview': message_preview,
                'message_count': message_count,
                'last_activity': session.updated_at.isoformat()
            }
            
        except Exception as e:
            logger.error(f"Failed to get session with preview {session_id}: {e}")
            raise ChatServiceError(f"Cannot retrieve session with preview: {str(e)}")
    
    async def list_user_sessions_with_previews(
        self, 
        user_id: str, 
        workspace_id: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        List chat sessions for a user with message previews and metadata.
        
        Args:
            user_id: User ID to list sessions for
            workspace_id: Optional workspace filter
            limit: Maximum number of sessions to return
            
        Returns:
            List of session dictionaries with previews
            
        Raises:
            ChatServiceError: If listing fails
        """
        try:
            sessions = await self.list_user_sessions(user_id, workspace_id, limit)
            sessions_with_previews = []
            
            for session in sessions:
                # Get messages for preview (limit to recent messages for performance)
                messages = await self.get_session_messages(session.id, user_id, limit=10)
                
                # Generate preview
                message_preview = self.generate_message_preview(messages)
                message_count = len(messages)
                
                session_data = {
                    'id': session.id,
                    'workspace_id': session.workspace_id,
                    'user_id': session.user_id,
                    'title': session.title,
                    'created_at': session.created_at.isoformat(),
                    'updated_at': session.updated_at.isoformat(),
                    'message_preview': message_preview,
                    'message_count': message_count,
                    'last_activity': session.updated_at.isoformat()
                }
                
                sessions_with_previews.append(session_data)
            
            logger.debug(f"Listed {len(sessions_with_previews)} sessions with previews for user {user_id}")
            return sessions_with_previews
            
        except Exception as e:
            logger.error(f"Failed to list sessions with previews for user {user_id}: {e}")
            raise ChatServiceError(f"Cannot list chat sessions with previews: {str(e)}")
    
    async def process_user_message(
        self, 
        session_id: str, 
        user_id: str,
        user_message: str
    ) -> Tuple[ChatMessage, ChatMessage]:
        """
        Process a user message and generate assistant response.
        
        Args:
            session_id: Session ID for the conversation
            user_id: User ID for ownership verification
            user_message: User's message content
            
        Returns:
            Tuple of (user_message, assistant_message)
            
        Raises:
            ChatServiceError: If processing fails
        """
        try:
            # Verify session ownership and get workspace
            session = await self.get_chat_session(session_id, user_id)
            if not session:
                raise ChatServiceError(f"Chat session {session_id} not found or access denied")
            
            # Get conversation history
            existing_messages = await self.get_session_messages(session_id, user_id)
            conversation_history = self.format_conversation_history(existing_messages)
            
            # Check if this is the first message and auto-generate title
            if len(existing_messages) == 0 and (not session.title or session.title == "New Chat"):
                new_title = self.generate_session_title(user_message)
                await self.update_session_title(session_id, user_id, new_title)
            
            # Add user message to session
            user_msg = await self.add_message(session_id, 'user', user_message)
            
            # Process query with chat engine
            chat_response = await self.chat_engine.process_query(
                query=user_message,
                workspace_id=session.workspace_id,
                conversation_history=conversation_history
            )
            
            # Add assistant response to session
            assistant_msg = await self.add_message(
                session_id, 
                'assistant', 
                chat_response.content,
                citations=chat_response.citations
            )
            
            logger.info(f"Processed user message in session {session_id}, retrieved {chat_response.retrieved_chunks} chunks")
            
            return user_msg, assistant_msg
            
        except ChatServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to process user message in session {session_id}: {e}")
            raise ChatServiceError(f"Cannot process message: {str(e)}")
    
    async def delete_chat_session(self, session_id: str, user_id: str) -> bool:
        """
        Delete a chat session and all its messages.
        
        Args:
            session_id: Session ID to delete
            user_id: User ID for ownership verification
            
        Returns:
            True if deleted, False if not found
            
        Raises:
            ChatServiceError: If deletion fails
        """
        try:
            db = SessionLocal()
            try:
                # Verify session ownership
                session = db.query(ChatSession).filter(
                    ChatSession.id == session_id,
                    ChatSession.user_id == user_id
                ).first()
                
                if not session:
                    return False
                
                # Delete session (messages will be deleted via cascade)
                db.delete(session)
                db.commit()
                
                logger.info(f"Deleted chat session {session_id}")
                return True
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to delete chat session {session_id}: {e}")
            raise ChatServiceError(f"Cannot delete chat session: {str(e)}")
    
    async def update_session_title(
        self, 
        session_id: str, 
        user_id: str, 
        new_title: str
    ) -> Optional[ChatSession]:
        """
        Update the title of a chat session.
        
        Args:
            session_id: Session ID to update
            user_id: User ID for ownership verification
            new_title: New title for the session
            
        Returns:
            Updated ChatSession if successful, None if not found
            
        Raises:
            ChatServiceError: If update fails
        """
        try:
            db = SessionLocal()
            try:
                # Verify session ownership
                session = db.query(ChatSession).filter(
                    ChatSession.id == session_id,
                    ChatSession.user_id == user_id
                ).first()
                
                if not session:
                    return None
                
                # Update title
                session.title = new_title
                session.updated_at = datetime.now()
                
                db.commit()
                db.refresh(session)
                
                logger.info(f"Updated title for chat session {session_id}")
                return session
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Failed to update chat session {session_id}: {e}")
            raise ChatServiceError(f"Cannot update chat session: {str(e)}")


# Global service instance
chat_service = ChatService()