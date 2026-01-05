"""
Integration tests for service layer interactions.

Tests the integration between different services and their
dependencies on external systems like Ollama and ChromaDB.
"""

import pytest
import pytest_asyncio
import asyncio
import tempfile
import os
import shutil
from unittest.mock import AsyncMock, patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.config.settings import settings
from src.models.base import Base
from src.services.document_processor import DocumentProcessor
from src.services.chat_engine import ChatEngine
from src.services.workspace_service import WorkspaceService
from src.services.queue_service import QueueService
from src.services.progress_service import ProgressService
from src.services.chroma_service import ChromaService
from src.services.ollama_service import OllamaService
from src.auth.local_auth import LocalAuthProvider
from src.models.user import User
from src.models.workspace import Workspace
from src.models.document import Document


@pytest.mark.integration
class TestServiceIntegration:
    """Test integration between different services."""
    
    @pytest_asyncio.fixture(autouse=True)
    async def setup_test_environment(self):
        """Set up isolated test environment."""
        # Create temporary directories
        self.test_data_dir = tempfile.mkdtemp()
        self.test_db_path = os.path.join(self.test_data_dir, "test.db")
        self.test_uploads_dir = os.path.join(self.test_data_dir, "uploads")
        self.test_chroma_dir = os.path.join(self.test_data_dir, "chroma")
        
        os.makedirs(self.test_uploads_dir, exist_ok=True)
        os.makedirs(self.test_chroma_dir, exist_ok=True)
        
        # Override settings
        original_db_url = settings.database_url
        original_uploads_dir = settings.uploads_dir
        original_chroma_dir = settings.chroma_dir
        
        settings.database_url = f"sqlite:///{self.test_db_path}"
        settings.uploads_dir = self.test_uploads_dir
        settings.chroma_dir = self.test_chroma_dir
        
        # Create test database
        engine = create_engine(settings.database_url)
        Base.metadata.create_all(engine)
        
        # Initialize services
        self.auth_provider = LocalAuthProvider()
        self.workspace_service = WorkspaceService()
        self.queue_service = QueueService()
        self.progress_service = ProgressService()
        self.document_processor = DocumentProcessor()
        self.chat_engine = ChatEngine()
        
        # Create test user
        self.test_user = await self.auth_provider.create_user(
            username="testuser",
            password="testpass123",
            is_admin=False
        )
        
        yield
        
        # Cleanup
        shutil.rmtree(self.test_data_dir, ignore_errors=True)
        
        # Restore settings
        settings.database_url = original_db_url
        settings.uploads_dir = original_uploads_dir
        settings.chroma_dir = original_chroma_dir

    @pytest.mark.asyncio
    async def test_document_processing_pipeline_integration(self):
        """Test complete document processing pipeline integration."""
        # Create workspace
        workspace = await self.workspace_service.create_workspace(
            user_id=self.test_user.id,
            name="Test Workspace",
            description="Integration test workspace"
        )
        
        # Create test document file
        test_content = "This is a test document for integration testing."
        test_file_path = os.path.join(self.test_uploads_dir, "test.txt")
        with open(test_file_path, 'w') as f:
            f.write(test_content)
        
        # Mock Ollama service for embeddings
        with patch.object(OllamaService, 'generate_embeddings') as mock_embeddings:
            mock_embeddings.return_value = [[0.1, 0.2, 0.3] * 128]  # Mock 384-dim embedding
            
            # Process document through pipeline
            result = await self.document_processor.process_document(
                file_path=test_file_path,
                filename="test.txt",
                workspace_id=workspace.id,
                file_type="txt"
            )
            
            assert result is not None
            assert result.status == "COMPLETED"
            
            # Verify embeddings were generated
            mock_embeddings.assert_called_once()

    @pytest.mark.asyncio
    async def test_chat_engine_retrieval_integration(self):
        """Test chat engine integration with document retrieval."""
        # Create workspace
        workspace = await self.workspace_service.create_workspace(
            user_id=self.test_user.id,
            name="Chat Test Workspace",
            description="Testing chat integration"
        )
        
        # Mock ChromaDB service for retrieval
        with patch.object(ChromaService, 'query_similar_chunks') as mock_query:
            mock_chunks = [
                {
                    'id': 'chunk1',
                    'content': 'This document discusses machine learning algorithms.',
                    'metadata': {
                        'filename': 'ml_guide.txt',
                        'page_number': 1,
                        'document_id': 'doc1'
                    },
                    'distance': 0.1
                }
            ]
            mock_query.return_value = mock_chunks
            
            # Mock Ollama service for chat response
            with patch.object(OllamaService, 'generate_chat_response') as mock_chat:
                mock_chat.return_value = "Machine learning is a subset of artificial intelligence."
                
                # Test chat query
                response = await self.chat_engine.process_query(
                    query="What is machine learning?",
                    workspace_id=workspace.id,
                    user_id=self.test_user.id
                )
                
                assert response is not None
                assert "machine learning" in response.response.lower()
                assert len(response.citations) > 0
                assert response.citations[0].filename == "ml_guide.txt"
                
                # Verify services were called
                mock_query.assert_called_once()
                mock_chat.assert_called_once()

    @pytest.mark.asyncio
    async def test_queue_and_progress_integration(self):
        """Test integration between queue service and progress tracking."""
        # Create workspace
        workspace = await self.workspace_service.create_workspace(
            user_id=self.test_user.id,
            name="Queue Test Workspace",
            description="Testing queue integration"
        )
        
        # Create test job
        job_id = await self.queue_service.enqueue_job(
            job_type="DOCUMENT_PROCESSING",
            workspace_id=workspace.id,
            document_id="test_doc_id",
            metadata={"filename": "test.txt"}
        )
        
        # Create progress tracker
        progress_id = await self.progress_service.create_progress_tracker(job_id)
        
        # Update progress through various states
        states = ["UPLOADING", "PARSING", "EMBEDDING", "STORING", "COMPLETED"]
        for i, state in enumerate(states):
            await self.progress_service.update_progress(
                progress_id=progress_id,
                state=state,
                progress_percentage=(i + 1) * 20,
                details={"current_step": state}
            )
            
            # Verify progress is tracked
            progress_info = await self.progress_service.get_progress(progress_id)
            assert progress_info.current_state == state
            assert progress_info.progress_percentage == (i + 1) * 20
        
        # Verify job completion
        job_info = await self.queue_service.get_job_status(job_id)
        assert job_info.status == "COMPLETED"

    @pytest.mark.asyncio
    async def test_workspace_service_isolation(self):
        """Test workspace service properly isolates data."""
        # Create two users
        user1 = await self.auth_provider.create_user(
            username="user1",
            password="pass123",
            is_admin=False
        )
        
        user2 = await self.auth_provider.create_user(
            username="user2", 
            password="pass123",
            is_admin=False
        )
        
        # Create workspaces for each user
        workspace1 = await self.workspace_service.create_workspace(
            user_id=user1.id,
            name="User 1 Workspace",
            description="First user's workspace"
        )
        
        workspace2 = await self.workspace_service.create_workspace(
            user_id=user2.id,
            name="User 2 Workspace", 
            description="Second user's workspace"
        )
        
        # Verify user 1 can only see their workspace
        user1_workspaces = await self.workspace_service.get_user_workspaces(user1.id)
        assert len(user1_workspaces) == 1
        assert user1_workspaces[0].id == workspace1.id
        
        # Verify user 2 can only see their workspace
        user2_workspaces = await self.workspace_service.get_user_workspaces(user2.id)
        assert len(user2_workspaces) == 1
        assert user2_workspaces[0].id == workspace2.id
        
        # Verify user 1 cannot access user 2's workspace
        with pytest.raises(Exception):  # Should raise permission error
            await self.workspace_service.get_workspace(workspace2.id, user1.id)

    @pytest.mark.asyncio
    async def test_error_propagation_between_services(self):
        """Test that errors are properly propagated between services."""
        # Create workspace
        workspace = await self.workspace_service.create_workspace(
            user_id=self.test_user.id,
            name="Error Test Workspace",
            description="Testing error propagation"
        )
        
        # Test Ollama service unavailable
        with patch.object(OllamaService, 'generate_embeddings') as mock_embeddings:
            mock_embeddings.side_effect = Exception("Ollama service unavailable")
            
            # Create test document
            test_file_path = os.path.join(self.test_uploads_dir, "error_test.txt")
            with open(test_file_path, 'w') as f:
                f.write("Test content for error handling")
            
            # Process document - should handle error gracefully
            with pytest.raises(Exception) as exc_info:
                await self.document_processor.process_document(
                    file_path=test_file_path,
                    filename="error_test.txt",
                    workspace_id=workspace.id,
                    file_type="txt"
                )
            
            assert "Ollama service unavailable" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_concurrent_service_operations(self):
        """Test services handle concurrent operations correctly."""
        # Create workspace
        workspace = await self.workspace_service.create_workspace(
            user_id=self.test_user.id,
            name="Concurrent Test Workspace",
            description="Testing concurrent operations"
        )
        
        # Create multiple jobs concurrently
        async def create_job(job_num: int):
            return await self.queue_service.enqueue_job(
                job_type="DOCUMENT_PROCESSING",
                workspace_id=workspace.id,
                document_id=f"doc_{job_num}",
                metadata={"filename": f"doc_{job_num}.txt"}
            )
        
        # Create 10 jobs concurrently
        job_tasks = [create_job(i) for i in range(10)]
        job_ids = await asyncio.gather(*job_tasks)
        
        # Verify all jobs were created
        assert len(job_ids) == 10
        assert len(set(job_ids)) == 10  # All unique
        
        # Verify jobs are in queue
        for job_id in job_ids:
            job_info = await self.queue_service.get_job_status(job_id)
            assert job_info.status in ["PENDING", "PROCESSING"]

    @pytest.mark.asyncio
    async def test_service_cleanup_on_workspace_deletion(self):
        """Test that all services properly clean up when workspace is deleted."""
        # Create workspace
        workspace = await self.workspace_service.create_workspace(
            user_id=self.test_user.id,
            name="Cleanup Test Workspace",
            description="Testing cleanup on deletion"
        )
        
        # Create jobs and progress trackers
        job_id = await self.queue_service.enqueue_job(
            job_type="DOCUMENT_PROCESSING",
            workspace_id=workspace.id,
            document_id="cleanup_test_doc",
            metadata={"filename": "cleanup_test.txt"}
        )
        
        progress_id = await self.progress_service.create_progress_tracker(job_id)
        
        # Mock ChromaDB cleanup
        with patch.object(ChromaService, 'delete_workspace_collection') as mock_delete:
            mock_delete.return_value = True
            
            # Delete workspace
            await self.workspace_service.delete_workspace(workspace.id, self.test_user.id)
            
            # Verify ChromaDB cleanup was called
            mock_delete.assert_called_once_with(workspace.id)
        
        # Verify workspace is gone
        with pytest.raises(Exception):
            await self.workspace_service.get_workspace(workspace.id, self.test_user.id)
        
        # Verify associated jobs are cleaned up
        with pytest.raises(Exception):
            await self.queue_service.get_job_status(job_id)
        
        # Verify progress tracking is cleaned up
        with pytest.raises(Exception):
            await self.progress_service.get_progress(progress_id)