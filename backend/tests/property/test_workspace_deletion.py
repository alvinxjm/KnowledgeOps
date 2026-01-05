"""
Property-based tests for complete workspace deletion.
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


# Mock ChromaDB client for testing
class MockChromaClient:
    def __init__(self):
        self.collections = {}
        self.deleted_collections = set()
    
    def list_collections(self):
        class MockCollection:
            def __init__(self, name):
                self.name = name
        return [MockCollection(name) for name in self.collections.keys() if name not in self.deleted_collections]
    
    def delete_collection(self, name):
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
        'content': draw(st.text(min_size=10, max_size=1000)),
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


@settings(max_examples=20)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name(),
    documents=st.lists(document_data(), min_size=1, max_size=3),
    num_chunks_per_doc=st.integers(min_value=1, max_value=3),
    num_chat_sessions=st.integers(min_value=1, max_value=2),
    num_messages_per_session=st.integers(min_value=1, max_value=3)
)
@pytest.mark.asyncio
async def test_complete_workspace_deletion(
    user_id_val, workspace_name_val, documents, num_chunks_per_doc, 
    num_chat_sessions, num_messages_per_session
):
    """
    Feature: knowledgeops-in-a-box, Property 3: Complete Workspace Deletion
    
    For any workspace deletion operation, all associated data (metadata, documents, 
    chunks, files, embeddings, chat sessions, messages) should be completely removed 
    from all storage systems.
    
    Validates: Requirements 2.2, 2.3, 8.5
    """
    with test_database() as test_db, temp_file_system() as temp_dir:
        # Create test user
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        # Create mock ChromaDB client
        mock_chroma = MockChromaClient()
        
        # Create workspace service
        workspace_service = ComprehensiveWorkspaceService(test_db, mock_chroma)
        
        # Create workspace
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user.id,
            description="Test workspace for deletion"
        )
        
        # Create ChromaDB collection for workspace
        collection_name = f"workspace_{workspace.id}"
        mock_chroma.create_collection(collection_name)
        
        # Create test documents with files
        created_documents = []
        created_chunks = []
        created_jobs = []
        
        for i, doc_data in enumerate(documents):
            # Create physical file
            file_path = temp_dir / f"doc_{i}_{doc_data['filename']}"
            file_path.write_text(doc_data['content'])
            
            # Create document record
            document = create_test_document(test_db, workspace.id, doc_data, file_path)
            created_documents.append(document)
            
            # Create document chunks
            for chunk_idx in range(num_chunks_per_doc):
                chunk = create_test_document_chunk(test_db, document.id, workspace.id, chunk_idx)
                created_chunks.append(chunk)
            
            # Create processing job
            job = create_test_processing_job(test_db, document.id, workspace.id)
            created_jobs.append(job)
        
        # Create chat sessions and messages
        created_sessions = []
        created_messages = []
        
        for session_idx in range(num_chat_sessions):
            session = create_test_chat_session(test_db, workspace.id, user.id)
            created_sessions.append(session)
            
            for msg_idx in range(num_messages_per_session):
                role = "user" if msg_idx % 2 == 0 else "assistant"
                content = f"Message {msg_idx} in session {session_idx}"
                message = create_test_chat_message(test_db, session.id, role, content)
                created_messages.append(message)
        
        # Verify all data exists before deletion
        assert test_db.query(Workspace).filter(Workspace.id == workspace.id).first() is not None
        assert test_db.query(Document).filter(Document.workspace_id == workspace.id).count() == len(documents)
        assert test_db.query(DocumentChunk).filter(DocumentChunk.workspace_id == workspace.id).count() == len(documents) * num_chunks_per_doc
        assert test_db.query(ProcessingJob).filter(ProcessingJob.workspace_id == workspace.id).count() == len(documents)
        assert test_db.query(ChatSession).filter(ChatSession.workspace_id == workspace.id).count() == num_chat_sessions
        
        total_expected_messages = num_chat_sessions * num_messages_per_session
        actual_message_count = test_db.query(ChatMessage).join(ChatSession).filter(
            ChatSession.workspace_id == workspace.id
        ).count()
        assert actual_message_count == total_expected_messages
        
        # Verify files exist
        for doc in created_documents:
            assert Path(doc.upload_path).exists()
        
        # Verify ChromaDB collection exists
        collections = mock_chroma.list_collections()
        collection_names = [col.name for col in collections]
        assert collection_name in collection_names
        
        # Perform atomic deletion
        deletion_result = await workspace_service.delete_workspace_atomic(workspace.id, user.id)
        assert deletion_result is True
        
        # Verify complete deletion from database
        assert test_db.query(Workspace).filter(Workspace.id == workspace.id).first() is None
        assert test_db.query(Document).filter(Document.workspace_id == workspace.id).count() == 0
        assert test_db.query(DocumentChunk).filter(DocumentChunk.workspace_id == workspace.id).count() == 0
        assert test_db.query(ProcessingJob).filter(ProcessingJob.workspace_id == workspace.id).count() == 0
        assert test_db.query(ChatSession).filter(ChatSession.workspace_id == workspace.id).count() == 0
        
        # Verify no orphaned chat messages
        remaining_message_count = test_db.query(ChatMessage).join(ChatSession).filter(
            ChatSession.workspace_id == workspace.id
        ).count()
        assert remaining_message_count == 0
        
        # Verify files are deleted
        for doc in created_documents:
            assert not Path(doc.upload_path).exists()
        
        # Verify ChromaDB collection is deleted
        collections_after = mock_chroma.list_collections()
        collection_names_after = [col.name for col in collections_after]
        assert collection_name not in collection_names_after


@settings(max_examples=15)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name(),
    documents=st.lists(document_data(), min_size=1, max_size=2)
)
@pytest.mark.asyncio
async def test_workspace_deletion_ownership_validation(
    user_id_val, workspace_name_val, documents
):
    """
    Test that workspace deletion respects ownership validation.
    
    Users should not be able to delete workspaces they don't own.
    """
    with test_database() as test_db, temp_file_system() as temp_dir:
        # Create two users
        user1 = create_test_user(test_db, user_id_val, f"user1_{user_id_val[:8]}")
        user2_id = str(uuid4())
        user2 = create_test_user(test_db, user2_id, f"user2_{user2_id[:8]}")
        
        # Create workspace service
        workspace_service = ComprehensiveWorkspaceService(test_db, MockChromaClient())
        
        # Create workspace owned by user1
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user1.id,
            description="User1's workspace"
        )
        
        # Create some data in the workspace
        for i, doc_data in enumerate(documents):
            file_path = temp_dir / f"doc_{i}_{doc_data['filename']}"
            file_path.write_text(doc_data['content'])
            create_test_document(test_db, workspace.id, doc_data, file_path)
        
        # Verify workspace exists
        assert test_db.query(Workspace).filter(Workspace.id == workspace.id).first() is not None
        assert test_db.query(Document).filter(Document.workspace_id == workspace.id).count() == len(documents)
        
        # User2 should not be able to delete user1's workspace
        deletion_result = await workspace_service.delete_workspace_atomic(workspace.id, user2.id)
        assert deletion_result is False
        
        # Verify workspace and data still exist
        assert test_db.query(Workspace).filter(Workspace.id == workspace.id).first() is not None
        assert test_db.query(Document).filter(Document.workspace_id == workspace.id).count() == len(documents)
        
        # User1 should be able to delete their own workspace
        deletion_result = await workspace_service.delete_workspace_atomic(workspace.id, user1.id)
        assert deletion_result is True
        
        # Verify workspace is now deleted
        assert test_db.query(Workspace).filter(Workspace.id == workspace.id).first() is None
        assert test_db.query(Document).filter(Document.workspace_id == workspace.id).count() == 0


@settings(max_examples=10)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name()
)
@pytest.mark.asyncio
async def test_workspace_deletion_nonexistent_workspace(user_id_val, workspace_name_val):
    """
    Test that attempting to delete a non-existent workspace returns False.
    """
    with test_database() as test_db:
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        workspace_service = ComprehensiveWorkspaceService(test_db, MockChromaClient())
        
        # Try to delete non-existent workspace
        fake_workspace_id = str(uuid4())
        deletion_result = await workspace_service.delete_workspace_atomic(fake_workspace_id, user.id)
        assert deletion_result is False


@settings(max_examples=10)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name(),
    documents=st.lists(document_data(), min_size=1, max_size=2)
)
@pytest.mark.asyncio
async def test_workspace_storage_info(user_id_val, workspace_name_val, documents):
    """
    Test that workspace storage information is calculated correctly.
    """
    with test_database() as test_db, temp_file_system() as temp_dir:
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        workspace_service = ComprehensiveWorkspaceService(test_db, MockChromaClient())
        
        # Create workspace
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user.id,
            description="Test workspace"
        )
        
        # Create documents and associated data
        total_file_size = 0
        total_chunks = 0
        
        for i, doc_data in enumerate(documents):
            file_path = temp_dir / f"doc_{i}_{doc_data['filename']}"
            file_path.write_text(doc_data['content'])
            
            document = create_test_document(test_db, workspace.id, doc_data, file_path)
            total_file_size += document.file_size
            
            # Create chunks for this document
            num_chunks = 2
            for chunk_idx in range(num_chunks):
                create_test_document_chunk(test_db, document.id, workspace.id, chunk_idx)
            total_chunks += num_chunks
        
        # Create chat session and messages
        session = create_test_chat_session(test_db, workspace.id, user.id)
        create_test_chat_message(test_db, session.id, "user", "Hello")
        create_test_chat_message(test_db, session.id, "assistant", "Hi there")
        
        # Get storage info
        storage_info = await workspace_service.get_workspace_storage_info(workspace.id, user.id)
        
        assert storage_info is not None
        assert storage_info['workspace_id'] == workspace.id
        assert storage_info['document_count'] == len(documents)
        assert storage_info['chunk_count'] == total_chunks
        assert storage_info['chat_session_count'] == 1
        assert storage_info['chat_message_count'] == 2
        assert storage_info['total_file_size_bytes'] == total_file_size
        assert storage_info['total_file_size_mb'] == round(total_file_size / (1024 * 1024), 2)