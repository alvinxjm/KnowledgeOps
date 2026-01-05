"""
Property-based tests for atomic workspace operations.
"""

import pytest
import sys
import tempfile
import shutil
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import Mock, patch

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User, Workspace, Document, DocumentChunk, ChatSession, ChatMessage, ProcessingJob
from services.comprehensive_workspace_service import ComprehensiveWorkspaceService


@contextmanager
def test_database():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        yield SessionLocal()
    finally:
        pass


@contextmanager
def temp_file_system():
    """Create a temporary file system for testing file cleanup."""
    temp_dir = tempfile.mkdtemp()
    try:
        yield Path(temp_dir)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


# Mock ChromaDB client that can be configured to fail
class FailableChromaClient:
    def __init__(self, fail_on_delete=False):
        self.collections = {}
        self.deleted_collections = set()
        self.fail_on_delete = fail_on_delete
    
    def list_collections(self):
        class MockCollection:
            def __init__(self, name):
                self.name = name
        return [MockCollection(name) for name in self.collections.keys() if name not in self.deleted_collections]
    
    def delete_collection(self, name):
        if self.fail_on_delete:
            raise Exception("ChromaDB deletion failed")
        if name in self.collections:
            self.deleted_collections.add(name)
        else:
            raise ValueError(f"Collection {name} does not exist")
    
    def create_collection(self, name):
        self.collections[name] = True


# Hypothesis strategies for generating test data
@st.composite
def user_id(draw):
    """Generate valid user IDs."""
    return draw(st.uuids()).hex


@st.composite
def workspace_name(draw):
    """Generate valid workspace names."""
    return draw(st.text(
        min_size=1, 
        max_size=50, 
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), 
            whitelist_characters="_-"
        )
    ).filter(lambda x: x.strip() and not x.isspace()))


@st.composite
def document_data(draw):
    """Generate document data for testing."""
    return {
        'filename': draw(st.text(min_size=1, max_size=50, alphabet=st.characters(whitelist_categories=("Lu", "Ll", "Nd"), whitelist_characters="_-."))),
        'content': draw(st.text(min_size=10, max_size=500)),
        'file_type': draw(st.sampled_from(['pdf', 'docx', 'html']))
    }


def create_test_user(db, user_id: str, username: str) -> User:
    """Create a test user directly in the database."""
    user = User(
        id=user_id,
        username=username,
        password_hash="dummy_hash",
        is_admin=False
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def create_test_document(db, workspace_id: str, document_data: dict, file_path: str) -> Document:
    """Create a test document in the database."""
    document = Document(
        id=str(uuid4()),
        filename=document_data['filename'],
        original_filename=document_data['filename'],
        file_type=document_data['file_type'],
        file_size=len(document_data['content']),
        content_hash=f"hash_{document_data['filename']}",
        workspace_id=workspace_id,
        upload_path=str(file_path)
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    return document


def create_test_document_chunk(db, document_id: str, workspace_id: str, chunk_index: int) -> DocumentChunk:
    """Create a test document chunk in the database."""
    chunk = DocumentChunk(
        id=str(uuid4()),
        document_id=document_id,
        workspace_id=workspace_id,
        chunk_index=chunk_index,
        content=f"Chunk {chunk_index} content",
        token_count=50
    )
    db.add(chunk)
    db.commit()
    db.refresh(chunk)
    return chunk


def create_test_chat_session(db, workspace_id: str, user_id: str) -> ChatSession:
    """Create a test chat session in the database."""
    session = ChatSession(
        id=str(uuid4()),
        workspace_id=workspace_id,
        user_id=user_id,
        title="Test Chat Session"
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def create_test_chat_message(db, session_id: str, role: str, content: str) -> ChatMessage:
    """Create a test chat message in the database."""
    message = ChatMessage(
        id=str(uuid4()),
        session_id=session_id,
        role=role,
        content=content
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return message


def create_test_processing_job(db, document_id: str, workspace_id: str) -> ProcessingJob:
    """Create a test processing job in the database."""
    job = ProcessingJob(
        id=str(uuid4()),
        document_id=document_id,
        workspace_id=workspace_id,
        job_type="process_document",
        status="completed"
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def capture_workspace_state(db, workspace_id: str, temp_dir: Path):
    """Capture the complete state of a workspace for comparison."""
    state = {
        'workspace_exists': db.query(Workspace).filter(Workspace.id == workspace_id).first() is not None,
        'document_count': db.query(Document).filter(Document.workspace_id == workspace_id).count(),
        'chunk_count': db.query(DocumentChunk).filter(DocumentChunk.workspace_id == workspace_id).count(),
        'job_count': db.query(ProcessingJob).filter(ProcessingJob.workspace_id == workspace_id).count(),
        'session_count': db.query(ChatSession).filter(ChatSession.workspace_id == workspace_id).count(),
        'message_count': db.query(ChatMessage).join(ChatSession).filter(
            ChatSession.workspace_id == workspace_id
        ).count(),
        'documents': [],
        'files_exist': []
    }
    
    # Capture document details
    documents = db.query(Document).filter(Document.workspace_id == workspace_id).all()
    for doc in documents:
        state['documents'].append({
            'id': doc.id,
            'filename': doc.filename,
            'upload_path': doc.upload_path
        })
        # Check if file exists
        if doc.upload_path:
            state['files_exist'].append(Path(doc.upload_path).exists())
    
    return state


@settings(max_examples=15)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name(),
    documents=st.lists(document_data(), min_size=1, max_size=2),
    failure_point=st.sampled_from(['chroma', 'files', 'none'])
)
@pytest.mark.asyncio
async def test_atomic_workspace_operations(
    user_id_val, workspace_name_val, documents, failure_point
):
    """
    Feature: knowledgeops-in-a-box, Property 4: Atomic Workspace Operations
    
    For any workspace deletion that encounters an error, the system should either 
    complete successfully or leave the workspace in its original state without 
    partial deletions.
    
    Validates: Requirements 2.4
    """
    with test_database() as test_db, temp_file_system() as temp_dir:
        # Create test user
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        # Create ChromaDB client that may fail
        mock_chroma = FailableChromaClient(fail_on_delete=(failure_point == 'chroma'))
        
        # Create workspace service
        workspace_service = ComprehensiveWorkspaceService(test_db, mock_chroma)
        
        # Create workspace
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user.id,
            description="Test workspace for atomic operations"
        )
        
        # Create ChromaDB collection for workspace
        collection_name = f"workspace_{workspace.id}"
        mock_chroma.create_collection(collection_name)
        
        # Create test documents with files and associated data
        created_documents = []
        
        for i, doc_data in enumerate(documents):
            # Create physical file
            file_path = temp_dir / f"doc_{i}_{doc_data['filename']}"
            file_path.write_text(doc_data['content'])
            
            # Create document record
            document = create_test_document(test_db, workspace.id, doc_data, file_path)
            created_documents.append(document)
            
            # Create document chunks
            create_test_document_chunk(test_db, document.id, workspace.id, 0)
            create_test_document_chunk(test_db, document.id, workspace.id, 1)
            
            # Create processing job
            create_test_processing_job(test_db, document.id, workspace.id)
        
        # Create chat session and messages
        session = create_test_chat_session(test_db, workspace.id, user.id)
        create_test_chat_message(test_db, session.id, "user", "Hello")
        create_test_chat_message(test_db, session.id, "assistant", "Hi there")
        
        # Capture initial state
        initial_state = capture_workspace_state(test_db, workspace.id, temp_dir)
        
        # Verify initial state is complete
        assert initial_state['workspace_exists'] is True
        assert initial_state['document_count'] == len(documents)
        assert initial_state['chunk_count'] == len(documents) * 2  # 2 chunks per doc
        assert initial_state['job_count'] == len(documents)
        assert initial_state['session_count'] == 1
        assert initial_state['message_count'] == 2
        assert all(initial_state['files_exist'])
        
        # Attempt deletion with potential failure
        if failure_point == 'files':
            # Mock file deletion to fail
            with patch('pathlib.Path.unlink', side_effect=OSError("File deletion failed")):
                try:
                    deletion_result = await workspace_service.delete_workspace_atomic(workspace.id, user.id)
                    # If no exception, deletion should have succeeded despite file cleanup failure
                    # (file cleanup is not critical and should not prevent database cleanup)
                    assert deletion_result is True
                    
                    # Verify complete database cleanup occurred
                    final_state = capture_workspace_state(test_db, workspace.id, temp_dir)
                    assert final_state['workspace_exists'] is False
                    assert final_state['document_count'] == 0
                    assert final_state['chunk_count'] == 0
                    assert final_state['job_count'] == 0
                    assert final_state['session_count'] == 0
                    assert final_state['message_count'] == 0
                    
                except Exception:
                    # If exception occurred, verify workspace state is unchanged
                    final_state = capture_workspace_state(test_db, workspace.id, temp_dir)
                    
                    # Database state should be unchanged
                    assert final_state['workspace_exists'] == initial_state['workspace_exists']
                    assert final_state['document_count'] == initial_state['document_count']
                    assert final_state['chunk_count'] == initial_state['chunk_count']
                    assert final_state['job_count'] == initial_state['job_count']
                    assert final_state['session_count'] == initial_state['session_count']
                    assert final_state['message_count'] == initial_state['message_count']
        
        elif failure_point == 'chroma':
            # ChromaDB deletion will fail
            try:
                deletion_result = await workspace_service.delete_workspace_atomic(workspace.id, user.id)
                # If no exception, deletion should have succeeded despite ChromaDB failure
                # (ChromaDB cleanup is not critical and should not prevent database cleanup)
                assert deletion_result is True
                
                # Verify complete database cleanup occurred
                final_state = capture_workspace_state(test_db, workspace.id, temp_dir)
                assert final_state['workspace_exists'] is False
                assert final_state['document_count'] == 0
                assert final_state['chunk_count'] == 0
                assert final_state['job_count'] == 0
                assert final_state['session_count'] == 0
                assert final_state['message_count'] == 0
                
            except Exception:
                # If exception occurred, verify workspace state is unchanged
                final_state = capture_workspace_state(test_db, workspace.id, temp_dir)
                
                # Database state should be unchanged
                assert final_state['workspace_exists'] == initial_state['workspace_exists']
                assert final_state['document_count'] == initial_state['document_count']
                assert final_state['chunk_count'] == initial_state['chunk_count']
                assert final_state['job_count'] == initial_state['job_count']
                assert final_state['session_count'] == initial_state['session_count']
                assert final_state['message_count'] == initial_state['message_count']
        
        else:  # failure_point == 'none'
            # Normal successful deletion
            deletion_result = await workspace_service.delete_workspace_atomic(workspace.id, user.id)
            assert deletion_result is True
            
            # Verify complete cleanup
            final_state = capture_workspace_state(test_db, workspace.id, temp_dir)
            assert final_state['workspace_exists'] is False
            assert final_state['document_count'] == 0
            assert final_state['chunk_count'] == 0
            assert final_state['job_count'] == 0
            assert final_state['session_count'] == 0
            assert final_state['message_count'] == 0
            
            # Verify files are deleted
            for doc in created_documents:
                assert not Path(doc.upload_path).exists()
            
            # Verify ChromaDB collection is deleted
            collections_after = mock_chroma.list_collections()
            collection_names_after = [col.name for col in collections_after]
            assert collection_name not in collection_names_after


@settings(max_examples=10)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name(),
    documents=st.lists(document_data(), min_size=1, max_size=2)
)
@pytest.mark.asyncio
async def test_database_transaction_rollback(user_id_val, workspace_name_val, documents):
    """
    Test that database transaction rollback works correctly when database operations fail.
    
    This simulates a database constraint violation or similar database-level failure
    to ensure the transaction is properly rolled back.
    """
    with test_database() as test_db, temp_file_system() as temp_dir:
        # Create test user
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        # Create workspace service
        workspace_service = ComprehensiveWorkspaceService(test_db, FailableChromaClient())
        
        # Create workspace
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user.id,
            description="Test workspace for transaction rollback"
        )
        
        # Create test documents
        for i, doc_data in enumerate(documents):
            file_path = temp_dir / f"doc_{i}_{doc_data['filename']}"
            file_path.write_text(doc_data['content'])
            document = create_test_document(test_db, workspace.id, doc_data, file_path)
            create_test_document_chunk(test_db, document.id, workspace.id, 0)
        
        # Capture initial state
        initial_state = capture_workspace_state(test_db, workspace.id, temp_dir)
        
        # Mock database delete to fail partway through
        original_delete = test_db.delete
        delete_call_count = 0
        
        def failing_delete(obj):
            nonlocal delete_call_count
            delete_call_count += 1
            if delete_call_count > 2:  # Fail after a few successful deletes
                raise Exception("Database operation failed")
            return original_delete(obj)
        
        # Patch the delete method
        test_db.delete = failing_delete
        
        try:
            # Attempt deletion - should fail and rollback
            with pytest.raises(Exception):
                await workspace_service.delete_workspace_atomic(workspace.id, user.id)
            
            # Verify state is unchanged due to rollback
            final_state = capture_workspace_state(test_db, workspace.id, temp_dir)
            
            assert final_state['workspace_exists'] == initial_state['workspace_exists']
            assert final_state['document_count'] == initial_state['document_count']
            assert final_state['chunk_count'] == initial_state['chunk_count']
            
        finally:
            # Restore original delete method
            test_db.delete = original_delete


@settings(max_examples=10)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name()
)
@pytest.mark.asyncio
async def test_concurrent_workspace_operations(user_id_val, workspace_name_val):
    """
    Test that concurrent workspace operations maintain consistency.
    
    This tests the scenario where multiple operations might be attempted
    on the same workspace simultaneously.
    """
    with test_database() as test_db:
        # Create test user
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        # Create workspace service
        workspace_service = ComprehensiveWorkspaceService(test_db, FailableChromaClient())
        
        # Create workspace
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user.id,
            description="Test workspace for concurrent operations"
        )
        
        # Verify workspace exists
        assert await workspace_service.get_workspace(workspace.id, user.id) is not None
        
        # Simulate concurrent deletion attempts
        # First deletion should succeed
        deletion_result1 = await workspace_service.delete_workspace_atomic(workspace.id, user.id)
        assert deletion_result1 is True
        
        # Second deletion should fail gracefully (workspace no longer exists)
        deletion_result2 = await workspace_service.delete_workspace_atomic(workspace.id, user.id)
        assert deletion_result2 is False
        
        # Verify workspace is gone
        assert await workspace_service.get_workspace(workspace.id, user.id) is None