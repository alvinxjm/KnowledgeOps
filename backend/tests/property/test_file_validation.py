"""
Property-based tests for file validation functionality.
"""

import pytest
from hypothesis import given, strategies as st, assume
from sqlalchemy.orm import Session
from unittest.mock import Mock

from services.document_service import DocumentService, DocumentValidationError
from config.settings import settings


class TestFileValidationProperties:
    """Property-based tests for file validation."""
    
    @given(
        filename=st.text(min_size=1, max_size=100),
        file_extension=st.sampled_from(['pdf', 'docx', 'doc', 'html', 'htm', 'txt', 'jpg', 'png', 'exe'])
    )
    def test_file_type_validation_property(self, filename, file_extension):
        """
        Feature: knowledgeops-in-a-box, Property 5: File Type and Size Validation
        **Validates: Requirements 3.1, 3.2, 3.7**
        
        For any filename with a given extension, the system should accept only 
        PDF, DOCX, and HTML files and reject all other file types with appropriate error messages.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        # Create filename with extension
        full_filename = f"{filename}.{file_extension}"
        
        # Define allowed extensions based on settings
        allowed_extensions = ['pdf', 'docx', 'doc', 'html', 'htm']
        
        if file_extension.lower() in allowed_extensions:
            # Should not raise exception for allowed types
            try:
                file_type = doc_service.validate_file_type(full_filename)
                # Verify correct file type mapping
                expected_types = {
                    'pdf': 'pdf',
                    'docx': 'docx', 
                    'doc': 'docx',
                    'html': 'html',
                    'htm': 'html'
                }
                assert file_type == expected_types[file_extension.lower()]
            except DocumentValidationError:
                # This should not happen for allowed types
                pytest.fail(f"Allowed file type {file_extension} was rejected")
        else:
            # Should raise exception for disallowed types
            with pytest.raises(DocumentValidationError) as exc_info:
                doc_service.validate_file_type(full_filename)
            
            # Verify error message mentions the invalid type
            error_message = str(exc_info.value)
            assert "not allowed" in error_message.lower()
    
    @given(
        file_size=st.integers(min_value=0, max_value=1024 * 1024 * 1024)  # Up to 1GB
    )
    def test_file_size_validation_property(self, file_size):
        """
        Feature: knowledgeops-in-a-box, Property 5: File Type and Size Validation
        **Validates: Requirements 3.1, 3.2, 3.7**
        
        For any file size, the system should accept files under the configured size limit
        and reject files exceeding the limit with appropriate error messages.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        max_size_bytes = settings.max_upload_bytes
        
        if file_size <= max_size_bytes:
            # Should not raise exception for files within limit
            try:
                doc_service.validate_file_size(file_size)
            except DocumentValidationError:
                pytest.fail(f"File size {file_size} within limit was rejected")
        else:
            # Should raise exception for files exceeding limit
            with pytest.raises(DocumentValidationError) as exc_info:
                doc_service.validate_file_size(file_size)
            
            # Verify error message mentions size limit
            error_message = str(exc_info.value)
            assert "exceeds maximum" in error_message.lower()
            assert str(settings.max_upload_mb) in error_message
    
    @given(
        file_content=st.binary(min_size=1, max_size=1024)
    )
    def test_content_hash_generation_property(self, file_content):
        """
        Feature: knowledgeops-in-a-box, Property 5: File Type and Size Validation
        **Validates: Requirements 3.1, 3.2, 3.7**
        
        For any file content, the system should generate a consistent SHA-256 hash
        that is the same for identical content and different for different content.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        # Generate hash
        hash1 = doc_service.generate_content_hash(file_content)
        hash2 = doc_service.generate_content_hash(file_content)
        
        # Hash should be consistent for same content
        assert hash1 == hash2
        
        # Hash should be 64 characters (SHA-256 hex)
        assert len(hash1) == 64
        assert all(c in '0123456789abcdef' for c in hash1)
        
        # Different content should produce different hashes
        if len(file_content) > 1:
            modified_content = file_content[:-1] + bytes([file_content[-1] ^ 1])
            hash3 = doc_service.generate_content_hash(modified_content)
            assert hash1 != hash3
    
    @given(
        filename=st.text(min_size=1, max_size=50),
        file_extension=st.sampled_from(['pdf', 'docx', 'html']),
        file_size_mb=st.floats(min_value=0.1, max_value=500.0)
    )
    def test_combined_validation_property(self, filename, file_extension, file_size_mb):
        """
        Feature: knowledgeops-in-a-box, Property 5: File Type and Size Validation
        **Validates: Requirements 3.1, 3.2, 3.7**
        
        For any combination of filename, extension, and size, the validation should
        consistently apply all rules and provide appropriate feedback.
        """
        # Skip invalid filenames that might cause issues
        assume('.' not in filename)
        assume(len(filename.strip()) > 0)
        
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        full_filename = f"{filename}.{file_extension}"
        file_size_bytes = int(file_size_mb * 1024 * 1024)
        
        # Test file type validation
        try:
            file_type = doc_service.validate_file_type(full_filename)
            type_valid = True
        except DocumentValidationError:
            type_valid = False
        
        # Test file size validation
        try:
            doc_service.validate_file_size(file_size_bytes)
            size_valid = True
        except DocumentValidationError:
            size_valid = False
        
        # Both validations should be consistent with settings
        expected_type_valid = file_extension.lower() in ['pdf', 'docx', 'html']
        expected_size_valid = file_size_bytes <= settings.max_upload_bytes
        
        assert type_valid == expected_type_valid
        assert size_valid == expected_size_valid
        
        # If both are valid, file type should be correctly mapped
        if type_valid:
            expected_file_types = {
                'pdf': 'pdf',
                'docx': 'docx',
                'html': 'html'
            }
            assert file_type == expected_file_types[file_extension.lower()]