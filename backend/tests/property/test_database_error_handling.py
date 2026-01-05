"""
Property-based tests for database error handling.

**Property 27: Database Error Handling**
**Validates: Requirements 11.4**
"""

import pytest
from unittest.mock import patch, MagicMock
from hypothesis import given, strategies as st, settings
from sqlalchemy.exc import IntegrityError, OperationalError, DatabaseError
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys
import os
from pathlib import Path

# Add the backend directory to the path so we can import main
backend_dir = Path(__file__).parent.parent.parent
sys.path.insert(0, str(backend_dir))

from main import app
from src.models.base import Base
from src.auth.dependencies import get_db, get_current_active_user, get_current_user
from src.models.user import User


# Test database setup
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_database_error_handling.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_current_user():
    """Override user dependency for testing."""
    return User(
        id="test-user-id",
        username="testuser",
        password_hash="hashed",
        is_admin=False
    )


def override_get_current_active_user():
    """Override active user dependency for testing."""
    return User(
        id="test-user-id",
        username="testuser",
        password_hash="hashed",
        is_admin=False
    )


def override_get_db():
    """Override database dependency for testing."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Create a test app without rate limiting middleware
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from src.api.workspaces import router as workspaces_router
from src.api.auth import router as auth_router
from src.api.error_handlers import database_exception_handler
from sqlalchemy.exc import IntegrityError, OperationalError
from fastapi.security import HTTPBearer

test_app = FastAPI(title="Test App")

# Add CORS but skip rate limiting middleware
test_app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add database exception handlers
test_app.add_exception_handler(IntegrityError, database_exception_handler)
test_app.add_exception_handler(OperationalError, database_exception_handler)

# Override dependencies - need to override the security scheme too
from fastapi.security import HTTPAuthorizationCredentials

def mock_security():
    """Mock security dependency that always returns fake credentials."""
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials="fake-token")

# Override all auth-related dependencies
test_app.dependency_overrides[get_current_user] = override_get_current_user
test_app.dependency_overrides[get_current_active_user] = override_get_current_active_user
test_app.dependency_overrides[get_db] = override_get_db

# Also need to override the HTTPBearer security scheme
from src.auth.dependencies import security
test_app.dependency_overrides[security] = mock_security

# Include routers
test_app.include_router(auth_router)
test_app.include_router(workspaces_router)

client = TestClient(test_app)


@pytest.fixture(scope="module", autouse=True)
def setup_database():
    """Set up test database."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    # Clean up test database file
    try:
        os.remove("test_database_error_handling.db")
    except FileNotFoundError:
        pass


class TestDatabaseErrorHandling:
    """Test database error handling."""
    
    @given(
        workspace_name=st.text(min_size=1, max_size=100),
        error_type=st.sampled_from([
            "integrity_error",
            "operational_error", 
            "database_error",
            "connection_error"
        ])
    )
    @settings(max_examples=5, deadline=30000)  # Reduced examples to avoid rate limiting
    def test_database_error_handling_in_workspace_operations(self, workspace_name, error_type):
        """
        Feature: knowledgeops-in-a-box, Property 27: Database Error Handling
        
        Test that database errors are handled gracefully and return appropriate
        HTTP status codes without crashing the application.
        """
        # Create mock database session that raises errors
        def create_error_session():
            mock_session = MagicMock()
            
            if error_type == "integrity_error":
                mock_session.add.side_effect = IntegrityError("Constraint violation", None, None)
            elif error_type == "operational_error":
                mock_session.add.side_effect = OperationalError("Database locked", None, None)
            elif error_type == "database_error":
                mock_session.add.side_effect = DatabaseError("Database error", None, None)
            elif error_type == "connection_error":
                mock_session.add.side_effect = Exception("Connection lost")
            
            return mock_session
        
        # Mock the database dependency to return error session
        def override_get_db_with_error():
            yield create_error_session()
        
        # Override all dependencies for this test
        original_db_override = test_app.dependency_overrides[get_db]
        test_app.dependency_overrides[get_db] = override_get_db_with_error
        
        try:
            # Test workspace creation with database error
            response = client.post(
                "/workspaces",
                json={
                    "name": workspace_name,
                    "description": "Test workspace"
                },
                headers={"Authorization": "Bearer fake-token"}  # Add fake token for HTTPBearer
            )
            
            # Should return appropriate error status code
            if error_type == "integrity_error":
                assert response.status_code in [409, 500]  # Conflict or Internal Server Error
            elif error_type == "operational_error":
                assert response.status_code in [503, 500]  # Service Unavailable or Internal Server Error
            else:
                assert response.status_code == 500  # Internal Server Error
            
            # Response should be properly formatted error
            response_data = response.json()
            assert "error_code" in response_data
            assert "message" in response_data
            assert "timestamp" in response_data
            
            # Error message should be user-friendly, not expose internal details
            error_message = response_data["message"].lower()
            assert not any(sensitive in error_message for sensitive in [
                "constraint violation", "database locked", "sql", "table"
            ])
            
        finally:
            # Restore normal database dependency
            test_app.dependency_overrides[get_db] = original_db_override
    
    def test_database_connection_pool_exhaustion(self):
        """
        Test handling of database connection pool exhaustion.
        """
        def create_connection_exhausted_session():
            mock_session = MagicMock()
            mock_session.query.side_effect = OperationalError(
                "Connection pool exhausted", None, None
            )
            return mock_session
        
        def override_get_db_with_pool_exhaustion():
            yield create_connection_exhausted_session()
        
        original_db_override = test_app.dependency_overrides[get_db]
        test_app.dependency_overrides[get_db] = override_get_db_with_pool_exhaustion
        
        try:
            response = client.get("/workspaces", headers={"Authorization": "Bearer fake-token"})
            
            # Should return service unavailable
            assert response.status_code in [503, 500]
            
            response_data = response.json()
            assert "error_code" in response_data
            assert "message" in response_data
            
            # Should not expose connection pool details
            error_message = response_data["message"].lower()
            assert "pool" not in error_message
            
        finally:
            # Restore normal database dependency
            test_app.dependency_overrides[get_db] = original_db_override