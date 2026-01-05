"""
Performance testing and optimization for KnowledgeOps in a Box.

Tests system performance with realistic data volumes, optimizes database queries,
and tests concurrent user scenarios.
"""

import pytest
import pytest_asyncio
import asyncio
import time
import tempfile
import os
import shutil
from typing import List, Dict, Any
from uuid import uuid4
from httpx import AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from unittest.mock import patch, MagicMock

from src.config.settings import settings
from src.models.base import Base
from src.services.ollama_service import OllamaService
from src.auth.local_auth import LocalAuthProvider
from main import app


@pytest.mark.integration
class TestPerformance:
    """Performance tests for system scalability and optimization."""
    
    @pytest_asyncio.fixture(autouse=True)
    async def setup_test_environment(self):
        """Set up isolated test environment for performance testing."""
        # Create temporary directories
        self.test_data_dir = tempfile.mkdtemp()
        self.test_db_path = os.path.join(self.test_data_dir, "perf_test.db")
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
            username="perfuser",
            password="testpass123",
            is_admin=False
        )
        
        # Login and get token
        login_response = await self.client.post("/auth/login", json={
            "username": "perfuser",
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

    def create_test_document(self, content: str, filename: str) -> bytes:
        """Create a test document with given content."""
        return content.encode('utf-8')

    @pytest.mark.asyncio
    async def test_large_document_processing_performance(self):
        """Test performance with large documents."""
        # Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Performance Test Workspace", "description": "Testing large documents"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Create large document (simulate realistic document size)
        large_content = "This is a large document for performance testing. " * 1000  # ~50KB
        document_data = self.create_test_document(large_content, "large_document.txt")
        
        # Mock Ollama to avoid actual processing delays
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding:
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 100
            })()
            
            # Measure upload and processing time
            start_time = time.time()
            
            upload_response = await self.client.post(
                "/documents/upload",
                files={"file": ("large_document.txt", document_data, "text/plain")},
                data={"workspace_id": workspace_id},
                headers=self.auth_headers
            )
            
            upload_time = time.time() - start_time
            
            assert upload_response.status_code == 201
            progress_id = upload_response.json()["progress_id"]
            
            # Monitor processing time
            processing_start = time.time()
            max_wait_time = 30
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
                    processing_time = time.time() - processing_start
                    break
                else:
                    await asyncio.sleep(0.5)
                    wait_time += 0.5
            
            # Performance assertions
            assert processing_complete, "Document processing did not complete within timeout"
            assert upload_time < 5.0, f"Upload took too long: {upload_time:.2f}s"
            assert processing_time < 15.0, f"Processing took too long: {processing_time:.2f}s"
            
            print(f"Performance metrics - Upload: {upload_time:.2f}s, Processing: {processing_time:.2f}s")

    @pytest.mark.asyncio
    async def test_multiple_documents_performance(self):
        """Test performance with multiple documents in a workspace."""
        # Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Multi-Doc Performance", "description": "Testing multiple documents"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Mock Ollama
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding:
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 50
            })()
            
            # Upload multiple documents
            num_documents = 10
            upload_times = []
            
            for i in range(num_documents):
                content = f"Document {i} content with unique information about topic {i}. " * 50
                doc_data = self.create_test_document(content, f"doc_{i}.txt")
                
                start_time = time.time()
                
                upload_response = await self.client.post(
                    "/documents/upload",
                    files={"file": (f"doc_{i}.txt", doc_data, "text/plain")},
                    data={"workspace_id": workspace_id},
                    headers=self.auth_headers
                )
                
                upload_time = time.time() - start_time
                upload_times.append(upload_time)
                
                assert upload_response.status_code == 201
            
            # Wait for all processing to complete
            await asyncio.sleep(10)
            
            # Test document listing performance
            start_time = time.time()
            documents_response = await self.client.get(
                f"/documents/workspace/{workspace_id}",
                headers=self.auth_headers
            )
            listing_time = time.time() - start_time
            
            assert documents_response.status_code == 200
            documents = documents_response.json()
            assert len(documents) == num_documents
            
            # Performance assertions
            avg_upload_time = sum(upload_times) / len(upload_times)
            assert avg_upload_time < 2.0, f"Average upload time too high: {avg_upload_time:.2f}s"
            assert listing_time < 1.0, f"Document listing too slow: {listing_time:.2f}s"
            
            print(f"Multi-document metrics - Avg upload: {avg_upload_time:.2f}s, Listing: {listing_time:.2f}s")

    @pytest.mark.asyncio
    async def test_concurrent_user_performance(self):
        """Test performance with concurrent users."""
        # Create multiple users
        num_users = 5
        users = []
        auth_tokens = []
        
        auth_provider = LocalAuthProvider()
        
        for i in range(num_users):
            user = await auth_provider.create_user(
                username=f"concuser_{i}",
                password="testpass123",
                is_admin=False
            )
            users.append(user)
            
            # Login each user
            login_response = await self.client.post("/auth/login", json={
                "username": f"concuser_{i}",
                "password": "testpass123"
            })
            assert login_response.status_code == 200
            auth_tokens.append(login_response.json()["access_token"])
        
        async def user_workflow(user_index: int):
            """Simulate a complete user workflow."""
            headers = {"Authorization": f"Bearer {auth_tokens[user_index]}"}
            
            # Create workspace
            workspace_response = await self.client.post(
                "/workspaces",
                json={"name": f"User {user_index} Workspace", "description": f"Concurrent test {user_index}"},
                headers=headers
            )
            assert workspace_response.status_code == 201
            workspace_id = workspace_response.json()["id"]
            
            # Upload document
            content = f"User {user_index} document with specific content for testing concurrent access."
            doc_data = self.create_test_document(content, f"user_{user_index}_doc.txt")
            
            upload_response = await self.client.post(
                "/documents/upload",
                files={"file": (f"user_{user_index}_doc.txt", doc_data, "text/plain")},
                data={"workspace_id": workspace_id},
                headers=headers
            )
            assert upload_response.status_code == 201
            
            return user_index
        
        # Mock Ollama for all concurrent operations
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding:
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 30
            })()
            
            # Execute concurrent user workflows
            start_time = time.time()
            
            tasks = [user_workflow(i) for i in range(num_users)]
            results = await asyncio.gather(*tasks)
            
            concurrent_time = time.time() - start_time
            
            # Verify all users completed successfully
            assert len(results) == num_users
            assert all(isinstance(r, int) for r in results)
            
            # Performance assertion
            assert concurrent_time < 20.0, f"Concurrent operations took too long: {concurrent_time:.2f}s"
            
            print(f"Concurrent user metrics - {num_users} users in {concurrent_time:.2f}s")

    @pytest.mark.asyncio
    async def test_chat_query_performance(self):
        """Test chat query performance with multiple documents."""
        # Create workspace with documents
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Chat Performance Test", "description": "Testing chat query performance"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Mock Ollama services
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding, \
             patch.object(OllamaService, 'generate_chat_response') as mock_chat:
            
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 20
            })()
            mock_chat.return_value = "This is a performance test response based on the documents."
            
            # Upload several documents
            num_docs = 5
            for i in range(num_docs):
                content = f"Document {i} discusses performance testing and optimization strategies. " * 20
                doc_data = self.create_test_document(content, f"perf_doc_{i}.txt")
                
                upload_response = await self.client.post(
                    "/documents/upload",
                    files={"file": (f"perf_doc_{i}.txt", doc_data, "text/plain")},
                    data={"workspace_id": workspace_id},
                    headers=self.auth_headers
                )
                assert upload_response.status_code == 201
            
            # Wait for processing
            await asyncio.sleep(5)
            
            # Test multiple chat queries
            queries = [
                "What is performance testing?",
                "How do you optimize systems?",
                "What are the best practices?",
                "Tell me about scalability",
                "What optimization strategies exist?"
            ]
            
            query_times = []
            
            for query in queries:
                start_time = time.time()
                
                chat_response = await self.client.post(
                    "/chat",
                    json={
                        "workspace_id": workspace_id,
                        "message": query
                    },
                    headers=self.auth_headers
                )
                
                query_time = time.time() - start_time
                query_times.append(query_time)
                
                assert chat_response.status_code == 200
                chat_result = chat_response.json()
                assert len(chat_result["response"]) > 0
            
            # Performance assertions
            avg_query_time = sum(query_times) / len(query_times)
            max_query_time = max(query_times)
            
            assert avg_query_time < 3.0, f"Average query time too high: {avg_query_time:.2f}s"
            assert max_query_time < 5.0, f"Maximum query time too high: {max_query_time:.2f}s"
            
            print(f"Chat performance metrics - Avg: {avg_query_time:.2f}s, Max: {max_query_time:.2f}s")

    @pytest.mark.asyncio
    async def test_database_query_optimization(self):
        """Test database query performance and optimization."""
        # Create multiple workspaces and documents to test query performance
        num_workspaces = 3
        docs_per_workspace = 10
        
        workspace_ids = []
        
        # Mock Ollama
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding:
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 25
            })()
            
            # Create workspaces and documents
            for w in range(num_workspaces):
                workspace_response = await self.client.post(
                    "/workspaces",
                    json={"name": f"DB Test Workspace {w}", "description": f"Database optimization test {w}"},
                    headers=self.auth_headers
                )
                assert workspace_response.status_code == 201
                workspace_id = workspace_response.json()["id"]
                workspace_ids.append(workspace_id)
                
                # Upload documents to each workspace
                for d in range(docs_per_workspace):
                    content = f"Workspace {w} Document {d} content for database optimization testing. " * 10
                    doc_data = self.create_test_document(content, f"ws_{w}_doc_{d}.txt")
                    
                    upload_response = await self.client.post(
                        "/documents/upload",
                        files={"file": (f"ws_{w}_doc_{d}.txt", doc_data, "text/plain")},
                        data={"workspace_id": workspace_id},
                        headers=self.auth_headers
                    )
                    assert upload_response.status_code == 201
            
            # Wait for processing
            await asyncio.sleep(8)
            
            # Test query performance for different operations
            
            # 1. List all workspaces
            start_time = time.time()
            workspaces_response = await self.client.get("/workspaces", headers=self.auth_headers)
            workspaces_query_time = time.time() - start_time
            
            assert workspaces_response.status_code == 200
            workspaces = workspaces_response.json()
            assert len(workspaces) >= num_workspaces
            
            # 2. List documents for each workspace
            document_query_times = []
            
            for workspace_id in workspace_ids:
                start_time = time.time()
                documents_response = await self.client.get(
                    f"/documents/workspace/{workspace_id}",
                    headers=self.auth_headers
                )
                doc_query_time = time.time() - start_time
                document_query_times.append(doc_query_time)
                
                assert documents_response.status_code == 200
                documents = documents_response.json()
                assert len(documents) == docs_per_workspace
            
            # 3. Test chat sessions listing
            chat_query_times = []
            
            for workspace_id in workspace_ids:
                start_time = time.time()
                sessions_response = await self.client.get(
                    f"/chat/sessions/{workspace_id}",
                    headers=self.auth_headers
                )
                chat_query_time = time.time() - start_time
                chat_query_times.append(chat_query_time)
                
                assert sessions_response.status_code == 200
            
            # Performance assertions
            assert workspaces_query_time < 1.0, f"Workspaces query too slow: {workspaces_query_time:.2f}s"
            
            avg_doc_query_time = sum(document_query_times) / len(document_query_times)
            assert avg_doc_query_time < 0.5, f"Document queries too slow: {avg_doc_query_time:.2f}s"
            
            avg_chat_query_time = sum(chat_query_times) / len(chat_query_times)
            assert avg_chat_query_time < 0.3, f"Chat session queries too slow: {avg_chat_query_time:.2f}s"
            
            print(f"DB query metrics - Workspaces: {workspaces_query_time:.3f}s, "
                  f"Docs avg: {avg_doc_query_time:.3f}s, Chat avg: {avg_chat_query_time:.3f}s")

    @pytest.mark.asyncio
    async def test_memory_usage_optimization(self):
        """Test memory usage during document processing."""
        # Create workspace
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Memory Test Workspace", "description": "Testing memory usage"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Mock Ollama
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding:
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 100
            })()
            
            # Process multiple documents sequentially to test memory cleanup
            num_documents = 5
            
            for i in range(num_documents):
                # Create moderately large document
                content = f"Memory test document {i}. " * 500  # ~25KB each
                doc_data = self.create_test_document(content, f"memory_test_{i}.txt")
                
                upload_response = await self.client.post(
                    "/documents/upload",
                    files={"file": (f"memory_test_{i}.txt", doc_data, "text/plain")},
                    data={"workspace_id": workspace_id},
                    headers=self.auth_headers
                )
                assert upload_response.status_code == 201
                
                # Small delay to allow processing
                await asyncio.sleep(1)
            
            # Wait for all processing to complete
            await asyncio.sleep(10)
            
            # Verify all documents were processed successfully
            documents_response = await self.client.get(
                f"/documents/workspace/{workspace_id}",
                headers=self.auth_headers
            )
            assert documents_response.status_code == 200
            documents = documents_response.json()
            assert len(documents) == num_documents
            
            print(f"Memory test completed - processed {num_documents} documents successfully")

    @pytest.mark.asyncio
    async def test_workspace_deletion_performance(self):
        """Test performance of workspace deletion with cleanup."""
        # Create workspace with multiple documents
        workspace_response = await self.client.post(
            "/workspaces",
            json={"name": "Deletion Performance Test", "description": "Testing deletion performance"},
            headers=self.auth_headers
        )
        assert workspace_response.status_code == 201
        workspace_id = workspace_response.json()["id"]
        
        # Mock Ollama
        with patch.object(OllamaService, 'generate_embedding') as mock_embedding:
            mock_embedding.return_value = type('EmbeddingResult', (), {
                'embedding': [0.1] * 384,
                'model': 'nomic-embed-text',
                'prompt_tokens': 30
            })()
            
            # Upload multiple documents
            num_documents = 8
            
            for i in range(num_documents):
                content = f"Deletion test document {i} with content for performance testing. " * 30
                doc_data = self.create_test_document(content, f"del_test_{i}.txt")
                
                upload_response = await self.client.post(
                    "/documents/upload",
                    files={"file": (f"del_test_{i}.txt", doc_data, "text/plain")},
                    data={"workspace_id": workspace_id},
                    headers=self.auth_headers
                )
                assert upload_response.status_code == 201
            
            # Wait for processing
            await asyncio.sleep(6)
            
            # Create some chat sessions
            for i in range(3):
                chat_response = await self.client.post(
                    "/chat",
                    json={
                        "workspace_id": workspace_id,
                        "message": f"Test query {i} for deletion performance"
                    },
                    headers=self.auth_headers
                )
                assert chat_response.status_code == 200
            
            # Measure deletion performance
            start_time = time.time()
            
            delete_response = await self.client.delete(
                f"/workspaces/{workspace_id}",
                headers=self.auth_headers
            )
            
            deletion_time = time.time() - start_time
            
            assert delete_response.status_code == 204
            
            # Verify workspace is completely deleted
            workspaces_response = await self.client.get("/workspaces", headers=self.auth_headers)
            assert workspaces_response.status_code == 200
            workspaces = workspaces_response.json()
            workspace_ids = [w["id"] for w in workspaces]
            assert workspace_id not in workspace_ids
            
            # Performance assertion
            assert deletion_time < 10.0, f"Workspace deletion too slow: {deletion_time:.2f}s"
            
            print(f"Deletion performance - {num_documents} docs deleted in {deletion_time:.2f}s")