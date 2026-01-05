"""
End-to-end integration tests for complete user workflows.

These tests verify data consistency across all components and test
error recovery scenarios in realistic usage patterns.
"""

import pytest
import pytest_asyncio
import asyncio
import tempfile
import os
import shutil
from pathlib import Path
from typing import Dict, Any, List
from uuid import uuid4
from httpx import AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.config.settings import settings
from src.models.base import Base, get_db
from src.services.chroma_service import ChromaService
from src.services.ollama_service import OllamaService
from src.auth.local_auth import LocalAuthProvider
from main import app


@pytest.mark.integration
class TestCompleteWorkflows:
    """Test complete user workflows end-to-end."""
    
    @pytest_asyncio.fixture(autouse=True)
    async def setup_test_environment(self):
        """Set up isolated test environment for each test."""
        # Create temporary directories for test data
        self.test_data_dir = tempfile.mkdtemp()
        self.test_db_path = os.path.join(self.test_data_dir, "test.db")
        self.test_uploads_dir = os.path.join(self.test_data_dir, "uploads")
        self.test_chroma_dir = os.path.join(self.test_data_dir, "chroma")
        
        os.makedirs(self.test_uploads_dir, exist_ok=True)
        os.makedirs(self.test_chroma_dir, exist_ok=True)
        
        # Override settings for testing
        original_db_url = settings.database_url
        original_uploads_dir = settings.uploads_dir
        original_chroma_dir = settings.chroma_dir
        
        settings.database_url = f"sqlite:///{self.test_db_path}"
        settings.uploads_dir = self.test_uploads_dir
        settings.chroma_dir = self.test_chroma_dir
        
        # Create test database
        engine = create_engine(settings.database_url)
        Base.metadata.create_all(engine)
        
        # Create test client
        self.client = AsyncClient(app=app, base_url="http://test")
        
        # Create test user
        auth_provider = LocalAuthProvider()
        self.test_user = await auth_provider.create_user(
            username="testuser",
            password="testpass123",
            is_admin=False
        )
        
        # Login and get token
        login_response = await self.client.post("/auth/login", json={
            "username": "testuser",
            "password": "testpass123"
        })
        assert login_response.status_code == 200
        self.auth_token = login_response.json()["access_token"]
        self.auth_headers = {"Authorization": f"Bearer {self.auth_token}"}
        
        yield
        
        # Cleanup
        await self.client.aclose()
        shutil.rmtree(self.test_data_dir, ignore_errors=True)
        
        # Restore original settings
        settings.database_url = original_db_url
        settings.uploads_dir = original_uploads_dir
        settings.chroma_dir = original_chroma_dir

    def create_test_document(self, content: str, filename: str = "test.txt") -> bytes:
        """Create a test document with given content."""
        return content.encode('utf-8')

    @pytest.mark.asyncio
    async def test_complete_document_workflow(self):
        """Test complete document upload, processing, and querying workflow."""
        # Step 1: Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Test Workspace", "description": "Integration test workspace"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Step 2: Upload document
        test_content = "This is a test document with important information about machine learning."
        document_data = self.create_test_document(test_content, "ml_guide.txt")
        
        upload_response = await self.client.post(
            "/documents/upload",
            files={"file": ("ml_guide.txt", document_data, "text/plain")},
            data={"workspace_id": workspace_id},
            headers=self.auth_headers
        )
        assert upload_response.status_code == 201
        upload_result = upload_response.json()
        document_id = upload_result["document_id"]
        progress_id = upload_result["progress_id"]
        
        # Step 3: Monitor processing progress
        max_wait_time = 30  # seconds
        wait_time = 0
        processing_complete = False
        
        while wait_time < max_wait_time and not processing_complete:
            progress_response = await self.client.get(
                f"/progress/{progress_id}",
                headers=self.auth_headers
            )
            assert progress_response.status_code == 200
            progress_data = progress_response.json()
            
            if progress_data["current_state"] in ["COMPLETED", "FAILED"]:
                processing_complete = True
                assert progress_data["current_state"] == "COMPLETED", f"Processing failed: {progress_data}"
            else:
                await asyncio.sleep(1)
                wait_time += 1
        
        assert processing_complete, "Document processing did not complete within timeout"
        
        # Step 4: Verify document is listed
        documents_response = await self.client.get(
            f"/documents/workspace/{workspace_id}",
            headers=self.auth_headers
        )
        assert documents_response.status_code == 200
        documents = documents_response.json()
        assert len(documents) == 1
        assert documents[0]["id"] == document_id
        
        # Step 5: Create chat session and query document
        chat_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace_id,
                "message": "What does this document say about machine learning?"
            },
            headers=self.auth_headers
        )
        assert chat_response.status_code == 200
        chat_result = chat_response.json()
        
        # Verify response contains relevant information
        assert "machine learning" in chat_result["response"].lower()
        assert len(chat_result["citations"]) > 0
        assert chat_result["citations"][0]["filename"] == "ml_guide.txt"
        
        # Step 6: Verify chat history is stored
        session_id = chat_result["session_id"]
        history_response = await self.client.get(
            f"/chat/sessions/{workspace_id}",
            headers=self.auth_headers
        )
        assert history_response.status_code == 200
        sessions = history_response.json()
        assert len(sessions) == 1
        assert sessions[0]["id"] == session_id

    @pytest.mark.asyncio
    async def test_workspace_isolation_workflow(self):
        """Test that workspaces properly isolate data between users."""
        # Create two workspaces
        workspace1_response = await self.client.post(
            "/workspaces",
            json={"name": "Workspace 1", "description": "First workspace"},
            headers=self.auth_headers
        )
        assert workspace1_response.status_code == 201
        workspace1_id = workspace1_response.json()["id"]
        
        workspace2_response = await self.client.post(
            "/workspaces",
            json={"name": "Workspace 2", "description": "Second workspace"},
            headers=self.auth_headers
        )
        assert workspace2_response.status_code == 201
        workspace2_id = workspace2_response.json()["id"]
        
        # Upload different documents to each workspace
        doc1_content = "Document 1 contains information about cats."
        doc1_data = self.create_test_document(doc1_content, "cats.txt")
        
        upload1_response = await self.client.post(
            "/documents/upload",
            files={"file": ("cats.txt", doc1_data, "text/plain")},
            data={"workspace_id": workspace1_id},
            headers=self.auth_headers
        )
        assert upload1_response.status_code == 201
        
        doc2_content = "Document 2 contains information about dogs."
        doc2_data = self.create_test_document(doc2_content, "dogs.txt")
        
        upload2_response = await self.client.post(
            "/documents/upload",
            files={"file": ("dogs.txt", doc2_data, "text/plain")},
            data={"workspace_id": workspace2_id},
            headers=self.auth_headers
        )
        assert upload2_response.status_code == 201
        
        # Wait for processing to complete
        await asyncio.sleep(5)
        
        # Query workspace 1 about cats - should find relevant info
        chat1_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace1_id,
                "message": "Tell me about cats"
            },
            headers=self.auth_headers
        )
        assert chat1_response.status_code == 200
        chat1_result = chat1_response.json()
        assert "cats" in chat1_result["response"].lower()
        
        # Query workspace 1 about dogs - should not find relevant info
        chat2_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace1_id,
                "message": "Tell me about dogs"
            },
            headers=self.auth_headers
        )
        assert chat2_response.status_code == 200
        chat2_result = chat2_response.json()
        # Should not contain information about dogs since that's in workspace 2
        assert len(chat2_result["citations"]) == 0 or "dogs.txt" not in str(chat2_result["citations"])

    @pytest.mark.asyncio
    async def test_error_recovery_scenarios(self):
        """Test system behavior during various error conditions."""
        # Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Error Test Workspace", "description": "Testing error scenarios"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Test 1: Upload invalid file type
        invalid_file = b"invalid content"
        invalid_response = await self.client.post(
            "/documents/upload",
            files={"file": ("test.xyz", invalid_file, "application/unknown")},
            data={"workspace_id": workspace_id},
            headers=self.auth_headers
        )
        assert invalid_response.status_code == 400
        error_data = invalid_response.json()
        assert "INVALID_FILE_TYPE" in error_data["error_code"]
        
        # Test 2: Upload file that's too large
        large_content = "x" * (settings.max_upload_mb * 1024 * 1024 + 1)
        large_file = large_content.encode('utf-8')
        large_response = await self.client.post(
            "/documents/upload",
            files={"file": ("large.txt", large_file, "text/plain")},
            data={"workspace_id": workspace_id},
            headers=self.auth_headers
        )
        assert large_response.status_code == 413
        
        # Test 3: Try to access non-existent workspace
        fake_workspace_id = str(uuid4())
        fake_response = await self.client.get(
            f"/documents/workspace/{fake_workspace_id}",
            headers=self.auth_headers
        )
        assert fake_response.status_code == 404
        
        # Test 4: Try to chat without documents
        empty_chat_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace_id,
                "message": "What documents do you have?"
            },
            headers=self.auth_headers
        )
        assert empty_chat_response.status_code == 200
        empty_result = empty_chat_response.json()
        assert len(empty_result["citations"]) == 0

    @pytest.mark.asyncio
    async def test_concurrent_operations(self):
        """Test system behavior under concurrent operations."""
        # Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Concurrent Test", "description": "Testing concurrent operations"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Upload multiple documents concurrently
        async def upload_document(doc_num: int):
            content = f"Document {doc_num} contains unique information about topic {doc_num}."
            doc_data = self.create_test_document(content, f"doc_{doc_num}.txt")
            
            response = await self.client.post(
                "/documents/upload",
                files={"file": (f"doc_{doc_num}.txt", doc_data, "text/plain")},
                data={"workspace_id": workspace_id},
                headers=self.auth_headers
            )
            return response
        
        # Upload 5 documents concurrently
        upload_tasks = [upload_document(i) for i in range(5)]
        upload_results = await asyncio.gather(*upload_tasks)
        
        # Verify all uploads succeeded
        for result in upload_results:
            assert result.status_code == 201
        
        # Wait for processing to complete
        await asyncio.sleep(10)
        
        # Verify all documents are listed
        documents_response = await self.client.get(
            f"/documents/workspace/{workspace_id}",
            headers=self.auth_headers
        )
        assert documents_response.status_code == 200
        documents = documents_response.json()
        assert len(documents) == 5

    @pytest.mark.asyncio
    async def test_workspace_deletion_cleanup(self):
        """Test that workspace deletion properly cleans up all associated data."""
        # Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Deletion Test", "description": "Testing workspace deletion"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Upload document
        content = "This document will be deleted with the workspace."
        doc_data = self.create_test_document(content, "to_delete.txt")
        
        upload_response = await self.client.post(
            "/documents/upload",
            files={"file": ("to_delete.txt", doc_data, "text/plain")},
            data={"workspace_id": workspace_id},
            headers=self.auth_headers
        )
        assert upload_response.status_code == 201
        
        # Wait for processing
        await asyncio.sleep(5)
        
        # Create chat session
        chat_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace_id,
                "message": "What is in this document?"
            },
            headers=self.auth_headers
        )
        assert chat_response.status_code == 200
        
        # Delete workspace
        delete_response = await self.client.delete(
            f"/workspaces/{workspace_id}",
            headers=self.auth_headers
        )
        assert delete_response.status_code == 204
        
        # Verify workspace is gone
        workspaces_response = await self.client.get(
            "/workspaces",
            headers=self.auth_headers
        )
        assert workspaces_response.status_code == 200
        workspaces = workspaces_response.json()
        workspace_ids = [w["id"] for w in workspaces]
        assert workspace_id not in workspace_ids
        
        # Verify documents are gone
        documents_response = await self.client.get(
            f"/documents/workspace/{workspace_id}",
            headers=self.auth_headers
        )
        assert documents_response.status_code == 404

    @pytest.mark.asyncio
    async def test_data_consistency_across_restarts(self):
        """Test that data remains consistent across application restarts."""
        # Create workspace and upload document
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Persistence Test", "description": "Testing data persistence"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        content = "This document should persist across restarts."
        doc_data = self.create_test_document(content, "persistent.txt")
        
        upload_response = await self.client.post(
            "/documents/upload",
            files={"file": ("persistent.txt", doc_data, "text/plain")},
            data={"workspace_id": workspace_id},
            headers=self.auth_headers
        )
        assert upload_response.status_code == 201
        
        # Wait for processing
        await asyncio.sleep(5)
        
        # Create chat session
        chat_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace_id,
                "message": "What does the document say?"
            },
            headers=self.auth_headers
        )
        assert chat_response.status_code == 200
        original_session_id = chat_response.json()["session_id"]
        
        # Simulate restart by creating new client
        await self.client.aclose()
        self.client = AsyncClient(app=app, base_url="http://test")
        
        # Re-authenticate
        login_response = await self.client.post("/auth/login", json={
            "username": "testuser",
            "password": "testpass123"
        })
        assert login_response.status_code == 200
        self.auth_token = login_response.json()["access_token"]
        self.auth_headers = {"Authorization": f"Bearer {self.auth_token}"}
        
        # Verify workspace still exists
        workspaces_response = await self.client.get(
            "/workspaces",
            headers=self.auth_headers
        )
        assert workspaces_response.status_code == 200
        workspaces = workspaces_response.json()
        workspace_ids = [w["id"] for w in workspaces]
        assert workspace_id in workspace_ids
        
        # Verify documents still exist
        documents_response = await self.client.get(
            f"/documents/workspace/{workspace_id}",
            headers=self.auth_headers
        )
        assert documents_response.status_code == 200
        documents = documents_response.json()
        assert len(documents) == 1
        assert documents[0]["filename"] == "persistent.txt"
        
        # Verify chat sessions still exist
        sessions_response = await self.client.get(
            f"/chat/sessions/{workspace_id}",
            headers=self.auth_headers
        )
        assert sessions_response.status_code == 200
        sessions = sessions_response.json()
        session_ids = [s["id"] for s in sessions]
        assert original_session_id in session_ids
        
        # Verify can still query documents
        new_chat_response = await self.client.post(
            "/chat",
            json={
                "workspace_id": workspace_id,
                "message": "What information is available?"
            },
            headers=self.auth_headers
        )
        assert new_chat_response.status_code == 200
        new_result = new_chat_response.json()
        assert len(new_result["citations"]) > 0
        assert new_result["citations"][0]["filename"] == "persistent.txt"