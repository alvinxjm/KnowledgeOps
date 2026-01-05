"""
Basic setup tests to verify project structure and configuration.
"""

import pytest
from fastapi.testclient import TestClient
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config.settings import settings
from models.base import create_tables, engine


def test_settings_configuration():
    """Test that settings are properly configured."""
    assert settings.app_name == "KnowledgeOps in a Box"
    assert settings.chunk_tokens == 700
    assert settings.chunk_overlap == 120
    assert settings.top_k == 8
    assert settings.max_upload_mb == 200
    assert settings.max_docs_per_workspace == 500
    assert "pdf" in settings.allowed_file_types
    assert "docx" in settings.allowed_file_types
    assert "html" in settings.allowed_file_types


def test_database_connection():
    """Test that database connection works."""
    from sqlalchemy import text
    
    # This should not raise an exception
    create_tables()
    
    # Test that we can connect to the database
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1"))
        assert result.fetchone()[0] == 1


def test_fastapi_app_import():
    """Test that FastAPI app can be imported."""
    # Add main module to path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from main import app
    
    assert app is not None
    assert app.title == settings.app_name


def test_health_endpoint():
    """Test the health check endpoint."""
    # Add main module to path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from main import app
    
    client = TestClient(app)
    response = client.get("/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data


def test_root_endpoint():
    """Test the root endpoint."""
    # Add main module to path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from main import app
    
    client = TestClient(app)
    response = client.get("/")
    
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "KnowledgeOps in a Box API"
    assert data["version"] == "1.0.0"
    assert data["status"] == "running"


def test_directory_structure():
    """Test that required directories are created."""
    settings.ensure_directories()
    
    assert settings.data_dir.exists()
    assert settings.uploads_dir.exists()
    assert settings.chroma_dir.exists()


def test_configuration_parameters():
    """Test that all required configuration parameters are accessible."""
    # Test Requirements 9.1-9.6
    assert isinstance(settings.chunk_tokens, int)
    assert isinstance(settings.chunk_overlap, int)
    assert isinstance(settings.top_k, int)
    assert isinstance(settings.max_upload_mb, int)
    assert isinstance(settings.max_docs_per_workspace, int)
    assert isinstance(settings.allowed_types, str)
    
    # Test derived properties
    assert isinstance(settings.allowed_file_types, list)
    assert isinstance(settings.max_upload_bytes, int)
    assert settings.max_upload_bytes == settings.max_upload_mb * 1024 * 1024