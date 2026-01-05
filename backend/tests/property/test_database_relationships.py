"""
Property-based tests for database model relationships.
"""

import pytest
import sys
from pathlib import Path
from uuid import uuid4
from datetime import datetime
from contextlib import contextmanager
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User, Workspace, ChatSession, ChatMessage


@contextmanager
def test_database():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# Hypothesis strategies for generating test data
@st.composite
def user_data(draw):
    """Generate user data."""
    return {
        "id": str(uuid4()),
        "username": draw(st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd")))),
        "password_hash": draw(st.text(min_size=10, max_size=100)),
        "is_admin": draw(st.booleans()),
    }


@st.composite
def workspace_data(draw, user_id):
    """Generate workspace data."""
    return {
        "id": str(uuid4()),
        "name": draw(st.text(min_size=1, max_size=100)),
        "description": draw(st.one_of(st.none(), st.text(max_size=500))),
        "user_id": user_id,
    }


@st.composite
def chat_session_data(draw, workspace_id, user_id):
    """Generate chat session data."""
    return {
        "id": str(uuid4()),
        "workspace_id": workspace_id,
        "user_id": user_id,
        "title": draw(st.one_of(st.none(), st.text(min_size=1, max_size=200))),
    }


@st.composite
def chat_message_data(draw, session_id):
    """Generate chat message data."""
    return {
        "id": str(uuid4()),
        "session_id": session_id,
        "role": draw(st.sampled_from(["user", "assistant"])),
        "content": draw(st.text(min_size=1, max_size=5000)),
        "citations": draw(st.one_of(st.none(), st.text(max_size=1000))),
    }


@settings(max_examples=100)
@given(
    user_data=user_data(),
    workspace_count=st.integers(min_value=1, max_value=5),
    sessions_per_workspace=st.integers(min_value=1, max_value=3),
    messages_per_session=st.integers(min_value=1, max_value=10)
)
def test_chat_data_persistence_and_association(user_data, workspace_count, sessions_per_workspace, messages_per_session):
    """
    Feature: knowledgeops-in-a-box, Property 22: Chat Data Persistence and Association
    
    Test that chat sessions and messages are stored in SQLite and correctly 
    associated with the appropriate workspace.
    
    Validates: Requirements 7.5, 7.6
    """
    with test_database() as test_db:
        # Create user
        user = User(**user_data)
        test_db.add(user)
        test_db.commit()
        
        # Verify user was stored
        stored_user = test_db.query(User).filter(User.id == user.id).first()
        assert stored_user is not None
        assert stored_user.username == user_data["username"]
        
        # Create workspaces
        workspaces = []
        for _ in range(workspace_count):
            workspace_info = workspace_data(user_id=user.id).example()
            workspace = Workspace(**workspace_info)
            test_db.add(workspace)
            workspaces.append(workspace)
        
        test_db.commit()
        
        # Verify workspaces were stored and associated with user
        stored_workspaces = test_db.query(Workspace).filter(Workspace.user_id == user.id).all()
        assert len(stored_workspaces) == workspace_count
        
        # Create chat sessions for each workspace
        all_sessions = []
        for workspace in workspaces:
            workspace_sessions = []
            for _ in range(sessions_per_workspace):
                session_info = chat_session_data(workspace_id=workspace.id, user_id=user.id).example()
                session = ChatSession(**session_info)
                test_db.add(session)
                workspace_sessions.append(session)
                all_sessions.append(session)
            
            test_db.commit()
            
            # Verify sessions are correctly associated with workspace (Requirement 7.6)
            stored_sessions = test_db.query(ChatSession).filter(ChatSession.workspace_id == workspace.id).all()
            assert len(stored_sessions) == sessions_per_workspace
            
            for stored_session in stored_sessions:
                assert stored_session.workspace_id == workspace.id
                assert stored_session.user_id == user.id
        
        # Create messages for each session
        all_messages = []
        for session in all_sessions:
            session_messages = []
            for _ in range(messages_per_session):
                message_info = chat_message_data(session_id=session.id).example()
                message = ChatMessage(**message_info)
                test_db.add(message)
                session_messages.append(message)
                all_messages.append(message)
            
            test_db.commit()
            
            # Verify messages are correctly associated with session (Requirement 7.5)
            stored_messages = test_db.query(ChatMessage).filter(ChatMessage.session_id == session.id).all()
            assert len(stored_messages) == messages_per_session
            
            for stored_message in stored_messages:
                assert stored_message.session_id == session.id
                assert stored_message.role in ["user", "assistant"]
                assert len(stored_message.content) > 0
        
        # Verify total counts match expectations
        total_expected_sessions = workspace_count * sessions_per_workspace
        total_expected_messages = total_expected_sessions * messages_per_session
        
        total_stored_sessions = test_db.query(ChatSession).count()
        total_stored_messages = test_db.query(ChatMessage).count()
        
        assert total_stored_sessions == total_expected_sessions
        assert total_stored_messages == total_expected_messages
        
        # Verify data integrity: all sessions belong to workspaces owned by the user
        for session in test_db.query(ChatSession).all():
            workspace = test_db.query(Workspace).filter(Workspace.id == session.workspace_id).first()
            assert workspace is not None
            assert workspace.user_id == user.id
        
        # Verify data integrity: all messages belong to sessions in the correct workspaces
        for message in test_db.query(ChatMessage).all():
            session = test_db.query(ChatSession).filter(ChatSession.id == message.session_id).first()
            assert session is not None
            workspace = test_db.query(Workspace).filter(Workspace.id == session.workspace_id).first()
            assert workspace is not None
            assert workspace.user_id == user.id


@settings(max_examples=50)
@given(
    user_data=user_data(),
    workspace_data_list=st.lists(
        st.builds(lambda: workspace_data(user_id="placeholder").example()),
        min_size=1,
        max_size=3
    )
)
def test_workspace_isolation_in_chat_data(user_data, workspace_data_list):
    """
    Test that chat sessions are properly isolated by workspace.
    
    This ensures that sessions from one workspace cannot be accessed 
    through another workspace's context.
    """
    with test_database() as test_db:
        # Create user
        user = User(**user_data)
        test_db.add(user)
        test_db.commit()
        
        # Create workspaces and update user_id
        workspaces = []
        for workspace_info in workspace_data_list:
            workspace_info["user_id"] = user.id
            workspace = Workspace(**workspace_info)
            test_db.add(workspace)
            workspaces.append(workspace)
        
        test_db.commit()
        
        # Create one chat session per workspace
        sessions_by_workspace = {}
        for workspace in workspaces:
            session_info = chat_session_data(workspace_id=workspace.id, user_id=user.id).example()
            session = ChatSession(**session_info)
            test_db.add(session)
            sessions_by_workspace[workspace.id] = session
        
        test_db.commit()
        
        # Verify isolation: each workspace should only see its own sessions
        for workspace in workspaces:
            workspace_sessions = test_db.query(ChatSession).filter(
                ChatSession.workspace_id == workspace.id
            ).all()
            
            # Should have exactly one session
            assert len(workspace_sessions) == 1
            
            # Should be the correct session
            assert workspace_sessions[0].id == sessions_by_workspace[workspace.id].id
            
            # Should not contain sessions from other workspaces
            other_workspace_ids = [w.id for w in workspaces if w.id != workspace.id]
            for other_workspace_id in other_workspace_ids:
                other_sessions = test_db.query(ChatSession).filter(
                    ChatSession.workspace_id == other_workspace_id
                ).all()
                
                # Verify no cross-contamination
                for other_session in other_sessions:
                    assert other_session.workspace_id != workspace.id