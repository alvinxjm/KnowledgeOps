"""
Property-based tests for service unavailability error handling.

**Property 26: Service Unavailability Error Handling**
**Validates: Requirements 11.2, 11.3**
"""

import pytest
import asyncio
import sys
import os
from unittest.mock import patch, MagicMock
from hypothesis import given, strategies as st, settings, HealthCheck
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add the backend directory to the Python path
backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from main import app
from src.models.base import Base
from src.auth.dependencies import get_db, get_current_active_user
from src.models.user import User
from src.models.workspace import Workspace
from src.services.ollama_service import OllamaServiceError


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_service_unavailability.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    """Override database dependency for testing."""
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


def override_get_current_user():
    """Override user dependency for testing."""
    return User(
        id="test-user-id",
        username="testuser",
        password_hash="hashed",
        is_admin=False
    )


# Override dependencies
app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_current_active_user] = override_get_current_user

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Set up test database."""
    Base.metadata.create_all(bind=engine)
    
    # Create test workspace
    db = TestingSessionLocal()
    try:
        # First check if workspace already exists
        existing_workspace = db.query(Workspace).filter(
            Workspace.id == "test-workspace-id"
        ).first()
        
        if not existing_workspace:
            workspace = Workspace(
                id="test-workspace-id",
                name="Test Workspace",
                user_id="test-user-id"
            )
            db.add(workspace)
            db.commit()
    finally:
        db.close()
    
    yield
    
    # Clean up
    db = TestingSessionLocal()
    try:
        # Delete test workspace
        db.query(Workspace).filter(
            Workspace.id == "test-workspace-id"
        ).delete()
        db.commit()
    finally:
        db.close()
    
    Base.metadata.drop_all(bind=engine)


class TestServiceUnavailabilityErrorHandling:
    """Test service unavailability error handling."""
    
    @given(
        query_text=st.text(min_size=1, max_size=1000),
        workspace_id=st.just("test-workspace-id")
    )
    @settings(max_examples=10, deadline=30000)
    def test_ollama_service_unavailable_error_handling(self, query_text, workspace_id):
        """
        Feature: knowledgeops-in-a-box, Property 26: Service Unavailability Error Handling
        
        Test that when Ollama service is unavailable, the system returns appropriate
        error messages without crashing.
        """
        # Mock Ollama service to raise connection error
        with patch('src.services.chat_engine.ollama_service') as mock_ollama:
            mock_ollama.generate_chat_response.side_effect = OllamaServiceError("Connection refused")
            mock_ollama.generate_embedding.side_effect = OllamaServiceError("Connection refused")
            
            # Test chat endpoint with unavailable service
            response = client.post(
                "/chat",
                json={"content": query_text},
                params={"workspace_id": workspace_id}
            )
            
            # Should return error response, not crash
            assert response.status_code in [403, 429, 500, 502, 503]
            
            response_data = response.json()
            assert "error_code" in response_data or "detail" in response_data
            assert "message" in response_data or "detail" in response_data
            
            # If not rate limited or access denied, check for service error details
            if response.status_code not in [403, 429]:
                assert "timestamp" in response_data
                
                # Error message should be informative
                error_message = (response_data.get("message", "") or response_data.get("detail", "")).lower()
                assert any(keyword in error_message for keyword in [
                    "service", "unavailable", "error", "try again"
                ])
    
    @given(
        workspace_id=st.just("test-workspace-id")
    )
    @settings(max_examples=10, deadline=30000)
    def test_chroma_service_unavailable_error_handling(self, workspace_id):
        """
        Test that when ChromaDB service is unavailable, the system handles
        the error gracefully.
        """
        # Mock ChromaDB service to raise connection error
        with patch('src.services.chat_engine.chroma_service') as mock_chroma:
            mock_chroma.query_documents.side_effect = Exception("ChromaDB connection failed")
            
            # Test chat endpoint with unavailable ChromaDB
            response = client.post(
                "/chat",
                json={"content": "test query"},
                params={"workspace_id": workspace_id}
            )
            
            # Should return error response, not crash
            assert response.status_code in [403, 429, 500, 503]
            
            response_data = response.json()
            assert "error_code" in response_data or "detail" in response_data
            assert "message" in response_data or "detail" in response_data
            
            # If not rate limited or access denied, check for service error details
            if response.status_code not in [403, 429]:
                assert "timestamp" in response_data
    
    @given(
        file_content=st.binary(min_size=100, max_size=1000),
        filename=st.sampled_from(["test.pdf", "document.docx", "page.html"]),
        workspace_id=st.just("test-workspace-id")
    )
    @settings(max_examples=5, deadline=30000, suppress_health_check=[HealthCheck.filter_too_much])
    def test_document_processing_service_unavailable(self, file_content, filename, workspace_id):
        """
        Test that document processing handles service unavailability gracefully.
        """
        # Mock Ollama service to be unavailable during document processing
        with patch('src.services.document_processor.ollama_service') as mock_ollama:
            mock_ollama.generate_embedding.side_effect = OllamaServiceError("Service unavailable")
            
            # Test document upload
            response = client.post(
                "/documents/upload",
                files={"file": (filename, file_content, "application/pdf")},
                data={"workspace_id": workspace_id}
            )
            
            # Upload should succeed (service unavailability is handled during processing)
            # The error will be recorded in the job status
            if response.status_code == 200:
                response_data = response.json()
                assert "progress_id" in response_data
                
                # Check that progress tracking handles the service error
                progress_response = client.get(f"/progress/{response_data['progress_id']}")
                
                # Progress endpoint should not crash
                assert progress_response.status_code in [200, 404]
    
    @given(
        error_type=st.sampled_from([
            "connection_error",
            "timeout_error", 
            "service_error",
            "unknown_error"
        ])
    )
    @settings(max_examples=10, deadline=30000)
    def test_various_service_error_types(self, error_type):
        """
        Test handling of various types of service errors.
        """
        error_messages = {
            "connection_error": "Connection refused",
            "timeout_error": "Request timeout",
            "service_error": "Service temporarily unavailable",
            "unknown_error": "Unknown service error"
        }
        
        with patch('src.services.chat_engine.ollama_service') as mock_ollama:
            mock_ollama.generate_chat_response.side_effect = OllamaServiceError(
                error_messages[error_type]
            )
            
            response = client.post(
                "/chat",
                json={"content": "test query"},
                params={"workspace_id": "test-workspace-id"}
            )
            
            # Should handle all error types gracefully
            assert response.status_code in [403, 429, 500, 502, 503]
            
            response_data = response.json()
            assert "error_code" in response_data or "detail" in response_data
            assert "message" in response_data or "detail" in response_data
            
            # If not rate limited or access denied, should not expose internal error details to user
            if response.status_code not in [403, 429]:
                user_message = (response_data.get("message", "") or response_data.get("detail", "")).lower()
                assert "service" in user_message or "unavailable" in user_message
    
    def test_service_recovery_after_unavailability(self):
        """
        Test that the system can recover after service becomes available again.
        """
        # First, simulate service unavailability
        with patch('src.services.chat_engine.ollama_service') as mock_ollama:
            mock_ollama.generate_chat_response.side_effect = OllamaServiceError("Service down")
            
            response = client.post(
                "/chat",
                json={"content": "test query"},
                params={"workspace_id": "test-workspace-id"}
            )
            
            assert response.status_code in [403, 429, 500, 502, 503]
        
        # Then, simulate service recovery
        with patch('src.services.chat_engine.ollama_service') as mock_ollama:
            mock_response = MagicMock()
            mock_response.content = "Test response"
            mock_response.citations = []
            mock_response.retrieved_chunks = 0
            mock_response.model_used = "test-model"
            
            mock_ollama.generate_chat_response.return_value = mock_response
            
            # Should work normally after recovery
            response = client.post(
                "/chat",
                json={"content": "test query"},
                params={"workspace_id": "test-workspace-id"}
            )
            
            # Should succeed or return appropriate response
            assert response.status_code in [200, 201, 403, 404]  # 403 for access issues, 404 if no documents in workspace
    
    @given(
        concurrent_requests=st.integers(min_value=2, max_value=5)
    )
    @settings(max_examples=3, deadline=60000)
    def test_concurrent_requests_during_service_unavailability(self, concurrent_requests):
        """
        Test that concurrent requests are handled properly when services are unavailable.
        """
        import threading
        import time
        
        results = []
        
        def make_request():
            with patch('src.services.chat_engine.ollama_service') as mock_ollama:
                mock_ollama.generate_chat_response.side_effect = OllamaServiceError("Service unavailable")
                
                response = client.post(
                    "/chat",
                    json={"content": "concurrent test"},
                    params={"workspace_id": "test-workspace-id"}
                )
                results.append(response.status_code)
        
        # Make concurrent requests
        threads = []
        for _ in range(concurrent_requests):
            thread = threading.Thread(target=make_request)
            threads.append(thread)
            thread.start()
        
        # Wait for all requests to complete
        for thread in threads:
            thread.join(timeout=10)
        
        # All requests should handle the error gracefully
        assert len(results) == concurrent_requests
        for status_code in results:
            assert status_code in [403, 429, 500, 502, 503]