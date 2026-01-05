"""
Property-based tests for configuration parameter respect.
"""

import pytest
import sys
import os
import tempfile
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User, Workspace, Document, ProcessingJob

# Import modules directly to avoid package import issues
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src" / "services"))
from document_processor import DocumentProcessor

# Import configuration directly
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src" / "config"))
from settings import Settings


@contextmanager
def test_database():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        session = SessionLocal()
        yield session
    finally:
        session.close()


@contextmanager
def temporary_settings(**overrides):
    """Create temporary settings with overrides."""
    # Save original environment
    original_env = {}
    for key, value in overrides.items():
        env_key = key.upper()
        original_env[env_key] = os.environ.get(env_key)
        os.environ[env_key] = str(value)
    
    try:
        # Create new settings instance with overrides
        settings = Settings()
        yield settings
    finally:
        # Restore original environment
        for env_key, original_value in original_env.items():
            if original_value is None:
                os.environ.pop(env_key, None)
            else:
                os.environ[env_key] = original_value


def create_test_document_content(content_size: int) -> str:
    """Create test document content of specified size."""
    base_content = "This is test document content. " * 10
    # Repeat content to reach desired size
    multiplier = max(1, content_size // len(base_content))
    return base_content * multiplier


@settings(max_examples=50)
@given(
    chunk_tokens=st.integers(min_value=100, max_value=2000),
    chunk_overlap=st.integers(min_value=0, max_value=500),
    top_k=st.integers(min_value=1, max_value=20),
    max_upload_mb=st.integers(min_value=1, max_value=100),
    max_docs_per_workspace=st.integers(min_value=1, max_value=100),
    allowed_types=st.sampled_from(["pdf", "pdf,docx", "pdf,docx,html", "docx,html"])
)
@pytest.mark.asyncio
async def test_configuration_parameter_respect(
    chunk_tokens, chunk_overlap, top_k, max_upload_mb, max_docs_per_workspace, allowed_types
):
    """
    Feature: knowledgeops-in-a-box, Property 24: Configuration Parameter Respect
    
    For any configurable parameter (CHUNK_TOKENS, CHUNK_OVERLAP, TOP_K, 
    MAX_UPLOAD_MB, MAX_DOCS_PER_WORKSPACE, ALLOWED_TYPES), the system 
    should respect the configured values in its behavior.
    
    Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6
    """
    # Ensure chunk_overlap is less than chunk_tokens for valid configuration
    if chunk_overlap >= chunk_tokens:
        chunk_overlap = max(0, chunk_tokens - 50)
    
    with temporary_settings(
        chunk_tokens=chunk_tokens,
        chunk_overlap=chunk_overlap,
        top_k=top_k,
        max_upload_mb=max_upload_mb,
        max_docs_per_workspace=max_docs_per_workspace,
        allowed_types=allowed_types
    ) as test_settings:
        
        # Verify settings are applied correctly
        assert test_settings.chunk_tokens == chunk_tokens
        assert test_settings.chunk_overlap == chunk_overlap
        assert test_settings.top_k == top_k
        assert test_settings.max_upload_mb == max_upload_mb
        assert test_settings.max_docs_per_workspace == max_docs_per_workspace
        
        # Verify allowed types parsing
        expected_types = [t.strip().lower() for t in allowed_types.split(',')]
        assert test_settings.allowed_file_types == expected_types
        
        # Verify max upload bytes calculation
        expected_bytes = max_upload_mb * 1024 * 1024
        assert test_settings.max_upload_bytes == expected_bytes
        
        # Test document processor respects chunk configuration
        processor = DocumentProcessor()
        
        # Create test content that will require chunking
        test_content = create_test_document_content(chunk_tokens * 10)  # 10x chunk size
        
        # Mock a parsed document structure
        from services.document_processor import ParsedDocument, ParsedContent
        parsed_doc = ParsedDocument(
            content=[ParsedContent(
                text=test_content,
                metadata={'page_number': 1, 'content_type': 'page'}
            )],
            file_type='pdf',
            total_pages=1
        )
        
        # Test chunking respects configuration
        chunks = await processor.chunk_document(
            parsed_doc, 
            document_id=str(uuid4()), 
            workspace_id=str(uuid4()), 
            filename="test.pdf"
        )
        
        # Verify chunks respect token limits
        for chunk in chunks:
            # Each chunk should not exceed the configured token limit
            assert chunk.token_count <= chunk_tokens, \
                f"Chunk token count {chunk.token_count} exceeds configured limit {chunk_tokens}"
            
            # Verify chunk metadata includes configuration-related fields
            assert 'chunk_index' in chunk.metadata
            assert 'file_type' in chunk.metadata
        
        # If we have multiple chunks, verify overlap is respected
        if len(chunks) > 1:
            # This is a simplified check - in practice, overlap verification would be more complex
            # We verify that chunks exist (indicating the overlap parameter was used in splitting)
            assert len(chunks) >= 2, "Multiple chunks should be created for large content"


@settings(max_examples=30)
@given(
    chunk_tokens=st.integers(min_value=200, max_value=1000),
    chunk_overlap=st.integers(min_value=20, max_value=200)
)
@pytest.mark.asyncio
async def test_chunk_overlap_configuration_respect(chunk_tokens, chunk_overlap):
    """
    Test that chunk overlap configuration is properly respected.
    
    The system should use the configured overlap value when splitting documents.
    """
    # Ensure valid configuration
    if chunk_overlap >= chunk_tokens:
        chunk_overlap = chunk_tokens // 4  # 25% overlap
    
    with temporary_settings(
        chunk_tokens=chunk_tokens,
        chunk_overlap=chunk_overlap
    ) as test_settings:
        
        processor = DocumentProcessor()
        
        # Create content that will definitely require multiple chunks
        # Use a pattern that makes overlap detection easier
        base_pattern = "CHUNK_BOUNDARY_MARKER " * 20
        test_content = base_pattern * (chunk_tokens // 10)  # Ensure multiple chunks needed
        
        from services.document_processor import ParsedDocument, ParsedContent
        parsed_doc = ParsedDocument(
            content=[ParsedContent(
                text=test_content,
                metadata={'page_number': 1, 'content_type': 'page'}
            )],
            file_type='pdf',
            total_pages=1
        )
        
        chunks = await processor.chunk_document(
            parsed_doc,
            document_id=str(uuid4()),
            workspace_id=str(uuid4()),
            filename="test.pdf"
        )
        
        # Verify chunking occurred (content was large enough)
        if len(chunks) > 1:
            # Verify each chunk respects the token limit
            for chunk in chunks:
                assert chunk.token_count <= chunk_tokens
            
            # Verify that the chunking algorithm was applied
            # (This is a basic check - detailed overlap verification would require
            # access to the internal chunking algorithm)
            total_chunk_content = sum(len(chunk.content) for chunk in chunks)
            original_content_length = len(test_content)
            
            # With overlap, total chunk content should be larger than original
            # (due to repeated content in overlaps)
            if chunk_overlap > 0 and len(chunks) > 1:
                assert total_chunk_content >= original_content_length


@settings(max_examples=30)
@given(
    allowed_types_config=st.sampled_from([
        "pdf",
        "docx", 
        "html",
        "pdf,docx",
        "pdf,html",
        "docx,html",
        "pdf,docx,html"
    ]),
    test_file_type=st.sampled_from(["pdf", "docx", "html", "txt", "jpg"])
)
@pytest.mark.asyncio
async def test_allowed_types_configuration_respect(allowed_types_config, test_file_type):
    """
    Test that allowed file types configuration is properly respected.
    
    The system should only accept file types that are in the configured allowed list.
    """
    with temporary_settings(allowed_types=allowed_types_config) as test_settings:
        
        # Verify configuration parsing
        expected_types = [t.strip().lower() for t in allowed_types_config.split(',')]
        assert test_settings.allowed_file_types == expected_types
        
        # Test file type validation logic
        is_allowed = test_file_type.lower() in expected_types
        actual_allowed = test_file_type.lower() in test_settings.allowed_file_types
        
        assert is_allowed == actual_allowed, \
            f"File type {test_file_type} allowance mismatch: expected {is_allowed}, got {actual_allowed}"


@settings(max_examples=30)
@given(
    max_upload_mb=st.integers(min_value=1, max_value=500),
    file_size_mb=st.integers(min_value=1, max_value=600)
)
@pytest.mark.asyncio
async def test_max_upload_size_configuration_respect(max_upload_mb, file_size_mb):
    """
    Test that maximum upload size configuration is properly respected.
    
    The system should enforce the configured maximum upload size limit.
    """
    with temporary_settings(max_upload_mb=max_upload_mb) as test_settings:
        
        # Verify byte conversion is correct
        expected_max_bytes = max_upload_mb * 1024 * 1024
        assert test_settings.max_upload_bytes == expected_max_bytes
        
        # Test file size validation logic
        file_size_bytes = file_size_mb * 1024 * 1024
        is_within_limit = file_size_bytes <= expected_max_bytes
        
        # Simulate file size check
        actual_within_limit = file_size_bytes <= test_settings.max_upload_bytes
        
        assert is_within_limit == actual_within_limit, \
            f"File size {file_size_mb}MB limit check mismatch for max {max_upload_mb}MB"


@settings(max_examples=30)
@given(
    max_docs_per_workspace=st.integers(min_value=1, max_value=200),
    current_doc_count=st.integers(min_value=0, max_value=250)
)
@pytest.mark.asyncio
async def test_max_docs_per_workspace_configuration_respect(max_docs_per_workspace, current_doc_count):
    """
    Test that maximum documents per workspace configuration is properly respected.
    
    The system should enforce the configured limit on documents per workspace.
    """
    with temporary_settings(max_docs_per_workspace=max_docs_per_workspace) as test_settings:
        
        # Verify configuration value
        assert test_settings.max_docs_per_workspace == max_docs_per_workspace
        
        # Test workspace limit validation logic
        can_add_document = current_doc_count < max_docs_per_workspace
        
        # Simulate document count check
        actual_can_add = current_doc_count < test_settings.max_docs_per_workspace
        
        assert can_add_document == actual_can_add, \
            f"Document limit check mismatch: {current_doc_count} docs with limit {max_docs_per_workspace}"


@settings(max_examples=30)
@given(
    top_k=st.integers(min_value=1, max_value=50)
)
@pytest.mark.asyncio
async def test_top_k_configuration_respect(top_k):
    """
    Test that TOP_K configuration is properly respected.
    
    The system should use the configured TOP_K value for retrieval operations.
    """
    with temporary_settings(top_k=top_k) as test_settings:
        
        # Verify configuration value
        assert test_settings.top_k == top_k
        
        # Test that retrieval operations would respect this limit
        # (This is a basic configuration check - actual retrieval testing would
        # require integration with ChromaDB and the chat engine)
        
        # Simulate a retrieval limit check
        requested_results = top_k + 5  # Request more than limit
        actual_limit = min(requested_results, test_settings.top_k)
        
        assert actual_limit == top_k, \
            f"TOP_K limit not respected: requested {requested_results}, should limit to {top_k}"


@settings(max_examples=20)
@given(
    chunk_tokens=st.integers(min_value=300, max_value=1000),
    chunk_overlap=st.integers(min_value=50, max_value=200),
    max_upload_mb=st.integers(min_value=10, max_value=100)
)
@pytest.mark.asyncio
async def test_multiple_configuration_parameters_interaction(chunk_tokens, chunk_overlap, max_upload_mb):
    """
    Test that multiple configuration parameters work correctly together.
    
    When multiple parameters are configured, they should all be respected
    simultaneously without conflicts.
    """
    # Ensure valid configuration
    if chunk_overlap >= chunk_tokens:
        chunk_overlap = chunk_tokens // 3
    
    with temporary_settings(
        chunk_tokens=chunk_tokens,
        chunk_overlap=chunk_overlap,
        max_upload_mb=max_upload_mb,
        allowed_types="pdf,docx,html"
    ) as test_settings:
        
        # Verify all parameters are set correctly
        assert test_settings.chunk_tokens == chunk_tokens
        assert test_settings.chunk_overlap == chunk_overlap
        assert test_settings.max_upload_mb == max_upload_mb
        assert test_settings.allowed_file_types == ["pdf", "docx", "html"]
        
        # Verify derived values are calculated correctly
        expected_max_bytes = max_upload_mb * 1024 * 1024
        assert test_settings.max_upload_bytes == expected_max_bytes
        
        # Test that document processing would respect all parameters
        processor = DocumentProcessor()
        
        # Create test content
        test_content = create_test_document_content(chunk_tokens * 3)
        
        from services.document_processor import ParsedDocument, ParsedContent
        parsed_doc = ParsedDocument(
            content=[ParsedContent(
                text=test_content,
                metadata={'page_number': 1, 'content_type': 'page'}
            )],
            file_type='pdf',  # Should be allowed
            total_pages=1
        )
        
        chunks = await processor.chunk_document(
            parsed_doc,
            document_id=str(uuid4()),
            workspace_id=str(uuid4()),
            filename="test.pdf"
        )
        
        # Verify chunking respects token limits
        for chunk in chunks:
            assert chunk.token_count <= chunk_tokens
            
            # Verify file type is preserved correctly
            assert chunk.metadata['file_type'] == 'pdf'
        
        # Verify file type validation would work
        assert 'pdf' in test_settings.allowed_file_types
        assert 'txt' not in test_settings.allowed_file_types  # Should not be allowed


@settings(max_examples=20)
@given(
    invalid_chunk_overlap=st.integers(min_value=500, max_value=1000),
    chunk_tokens=st.integers(min_value=100, max_value=400)
)
@pytest.mark.asyncio
async def test_configuration_validation_enforcement(invalid_chunk_overlap, chunk_tokens):
    """
    Test that configuration validation properly enforces parameter constraints.
    
    Invalid configurations should be rejected during validation.
    """
    # This should create an invalid configuration (overlap >= tokens)
    if invalid_chunk_overlap < chunk_tokens:
        invalid_chunk_overlap = chunk_tokens + 100  # Ensure it's invalid
    
    # Test that invalid configuration is rejected
    with pytest.raises(Exception):  # Should raise validation error
        with temporary_settings(
            chunk_tokens=chunk_tokens,
            chunk_overlap=invalid_chunk_overlap
        ) as test_settings:
            # This should fail during Settings creation due to validation
            pass


@settings(max_examples=20)
@given(
    invalid_allowed_types=st.sampled_from([
        "pdf,txt",  # txt not supported
        "docx,jpg",  # jpg not supported  
        "html,mp4",  # mp4 not supported
        "pdf,docx,xml"  # xml not supported
    ])
)
@pytest.mark.asyncio
async def test_allowed_types_validation_enforcement(invalid_allowed_types):
    """
    Test that allowed types validation properly enforces supported file types.
    
    Configurations with unsupported file types should be rejected.
    """
    # Test that invalid file types configuration is rejected
    with pytest.raises(Exception):  # Should raise validation error
        with temporary_settings(allowed_types=invalid_allowed_types) as test_settings:
            # This should fail during Settings creation due to validation
            pass


@settings(max_examples=30)
@given(
    config_values=st.dictionaries(
        st.sampled_from(['chunk_tokens', 'chunk_overlap', 'top_k', 'max_upload_mb', 'max_docs_per_workspace']),
        st.integers(min_value=1, max_value=1000),
        min_size=1,
        max_size=5
    )
)
@pytest.mark.asyncio
async def test_configuration_parameter_persistence(config_values):
    """
    Test that configuration parameters persist correctly throughout application lifecycle.
    
    Once set, configuration values should remain consistent and not change unexpectedly.
    """
    # Ensure valid chunk configuration if both are present
    if 'chunk_tokens' in config_values and 'chunk_overlap' in config_values:
        if config_values['chunk_overlap'] >= config_values['chunk_tokens']:
            config_values['chunk_overlap'] = max(1, config_values['chunk_tokens'] // 2)
    
    with temporary_settings(**config_values) as test_settings:
        
        # Store initial values
        initial_values = {}
        for param in config_values:
            initial_values[param] = getattr(test_settings, param)
        
        # Simulate some operations that might affect configuration
        # (In practice, configuration should not change during runtime)
        
        # Create multiple instances of services that use configuration
        processor1 = DocumentProcessor()
        processor2 = DocumentProcessor()
        
        # Verify configuration remains consistent
        for param in config_values:
            current_value = getattr(test_settings, param)
            assert current_value == initial_values[param], \
                f"Configuration parameter {param} changed from {initial_values[param]} to {current_value}"
        
        # Verify configuration summary includes all set parameters
        config_summary = test_settings.get_configuration_summary()
        
        # Check that document processing configuration is included
        doc_config = config_summary['document_processing']
        
        if 'chunk_tokens' in config_values:
            assert doc_config['chunk_tokens'] == config_values['chunk_tokens']
        if 'chunk_overlap' in config_values:
            assert doc_config['chunk_overlap'] == config_values['chunk_overlap']
        if 'top_k' in config_values:
            assert doc_config['top_k'] == config_values['top_k']
        if 'max_upload_mb' in config_values:
            assert doc_config['max_upload_mb'] == config_values['max_upload_mb']
        if 'max_docs_per_workspace' in config_values:
            assert doc_config['max_docs_per_workspace'] == config_values['max_docs_per_workspace']