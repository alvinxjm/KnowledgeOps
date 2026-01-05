"""
Unit tests for file storage and metadata persistence functionality.
"""

import pytest
import tempfile
import uuid
from pathlib import Path
from unittest.mock import Mock, patch
from sqlalchemy.orm import Session

from src.services.document_service import DocumentService
from src.models.document import Document
from src.models.workspace import Workspace
from src.config.settings import settings


class TestFileStorage:
    """Unit tests for file storage functionality."""
    
    def test_save_uploaded_file(self):
        """Test that files are saved correctly to workspace directories."""
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        # Test data
        workspace_id = str(uuid.uuid4())
        filename = "test_document.pdf"
        file_content = b"Test PDF content"
        
        # Use temporary directory for testing
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(settings, 'uploads_dir', Path(temp_dir)):
                # Save file
                file_path = doc_service.save_uploaded_file(file_content, filename, workspace_id)
                
                # Verify file was saved
                assert Path(file_path).exists()
                
                # Verify content is correct
                with open(file_path, 'rb') as f:
                    saved_content = f.read()
                assert saved_content == file_content
                
                # Verify workspace directory structure
                workspace_dir = Path(temp_dir) / workspace_id
                assert workspace_dir.exists()
                assert workspace_dir.is_dir()
                
                # Verify filename has UUID (should be different from original)
                saved_filename = Path(file_path).name
                assert saved_filename != filename
                assert saved_filename.endswith('.pdf')
    
    def test_create_document_record(self):
        """Test that document metadata is stored correctly in database."""
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        # Test data
        document_data = {
            'filename': 'unique_file.pdf',
            'original_filename': 'test_document.pdf',
            'file_type': 'pdf',
            'file_size': 1024,
            'content_hash': 'abc123def456',
            'upload_path': '/path/to/file.pdf',
            'workspace_id': str(uuid.uuid4())
        }
        
        # Create document record
        document = doc_service.create_document_record(**document_data)
        
        # Verify document object
        assert document.filename == document_data['filename']
        assert document.original_filename == document_data['original_filename']
        assert document.file_type == document_data['file_type']
        assert document.file_size == document_data['file_size']
        assert document.content_hash == document_data['content_hash']
        assert document.upload_path == document_data['upload_path']
        assert document.workspace_id == document_data['workspace_id']
        assert document.id is not None
        
        # Verify database operations
        mock_db.add.assert_called_once_with(document)
        mock_db.commit.assert_called_once()
        mock_db.refresh.assert_called_once_with(document)
    
    def test_workspace_directory_creation(self):
        """Test that workspace directories are created as needed."""
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id = str(uuid.uuid4())
        filename = "test.pdf"
        file_content = b"test content"
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(settings, 'uploads_dir', Path(temp_dir)):
                # Save file (should create workspace directory)
                file_path = doc_service.save_uploaded_file(file_content, filename, workspace_id)
                
                # Verify workspace directory was created
                workspace_dir = Path(temp_dir) / workspace_id
                assert workspace_dir.exists()
                assert workspace_dir.is_dir()
                
                # Verify file is in workspace directory
                assert str(workspace_dir) in file_path
    
    def test_unique_filename_generation(self):
        """Test that unique filenames are generated to avoid conflicts."""
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id = str(uuid.uuid4())
        filename = "document.pdf"
        file_content = b"content"
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(settings, 'uploads_dir', Path(temp_dir)):
                # Save same filename multiple times
                paths = []
                for _ in range(3):
                    path = doc_service.save_uploaded_file(file_content, filename, workspace_id)
                    paths.append(path)
                
                # All paths should be different
                assert len(set(paths)) == 3
                
                # All files should exist
                for path in paths:
                    assert Path(path).exists()
                
                # All should have .pdf extension
                for path in paths:
                    assert path.endswith('.pdf')
    
    def test_file_extension_preservation(self):
        """Test that file extensions are preserved in saved files."""
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id = str(uuid.uuid4())
        test_cases = [
            ("document.pdf", ".pdf"),
            ("spreadsheet.docx", ".docx"),
            ("webpage.html", ".html"),
            ("file.htm", ".htm")
        ]
        
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch.object(settings, 'uploads_dir', Path(temp_dir)):
                for filename, expected_ext in test_cases:
                    file_content = f"Content for {filename}".encode()
                    
                    path = doc_service.save_uploaded_file(file_content, filename, workspace_id)
                    
                    # Verify extension is preserved
                    assert path.endswith(expected_ext)
                    
                    # Verify file exists and has correct content
                    assert Path(path).exists()
                    with open(path, 'rb') as f:
                        assert f.read() == file_content