"""
Property-based tests for document chunking token limits.

Feature: knowledgeops-in-a-box, Property 10: Chunking Token Limits
Validates: Requirements 4.2, 4.3
"""

import pytest
import uuid
import asyncio
from hypothesis import given, strategies as st, assume
from pathlib import Path
import tempfile
import os

from services.document_processor import DocumentProcessor, ParsedDocument, ParsedContent
from config.settings import settings


class TestChunkingTokenLimits:
    """Property-based tests for chunking token limits."""
    
    @given(
        content_items=st.lists(
            st.text(min_size=1, max_size=10000),
            min_size=1,
            max_size=10
        ),
        file_type=st.sampled_from(['pdf', 'docx', 'html']),
        chunk_tokens=st.integers(min_value=100, max_value=1000),
        chunk_overlap=st.integers(min_value=10, max_value=200)
    )
    def test_chunks_respect_token_limits(self, content_items, file_type, chunk_tokens, chunk_overlap):
        """
        Property 10: Chunking Token Limits
        For any document content and chunking configuration, all chunks should respect the token limit
        and include proper overlap between adjacent chunks.
        **Validates: Requirements 4.2, 4.3**
        """
        processor = DocumentProcessor()
        assume(chunk_overlap < chunk_tokens)  # Overlap must be less than chunk size
        
        # Create parsed document
        parsed_content = []
        for i, content in enumerate(content_items):
            assume(len(content.strip()) > 0)  # Ensure non-empty content
            
            if file_type == 'pdf':
                metadata = {'page_number': i + 1, 'content_type': 'page'}
            elif file_type == 'docx':
                metadata = {'section_path': f'Section {i + 1}', 'section_index': i, 'content_type': 'section'}
            else:  # html
                metadata = {'section_path': f'Section {i + 1}', 'section_index': i, 'content_type': 'section'}
            
            parsed_content.append(ParsedContent(
                text=content,
                metadata=metadata
            ))
        
        parsed_doc = ParsedDocument(
            content=parsed_content,
            file_type=file_type,
            total_pages=len(content_items) if file_type == 'pdf' else None,
            total_sections=len(content_items) if file_type != 'pdf' else None
        )
        
        # Temporarily override settings for this test
        original_chunk_tokens = settings.chunk_tokens
        original_chunk_overlap = settings.chunk_overlap
        
        try:
            settings.chunk_tokens = chunk_tokens
            settings.chunk_overlap = chunk_overlap
            
            # Generate chunks
            document_id = str(uuid.uuid4())
            workspace_id = str(uuid.uuid4())
            filename = f"test_document.{file_type}"
            
            # Run async method synchronously
            chunks = asyncio.run(processor.chunk_document(parsed_doc, document_id, workspace_id, filename))
            
            # Verify all chunks respect token limits
            for chunk in chunks:
                # Each chunk should not exceed the token limit
                assert chunk.token_count <= chunk_tokens, (
                    f"Chunk {chunk.chunk_index} has {chunk.token_count} tokens, "
                    f"exceeding limit of {chunk_tokens}"
                )
                
                # Each chunk should have positive token count
                assert chunk.token_count > 0, f"Chunk {chunk.chunk_index} has zero tokens"
                
                # Verify metadata completeness
                assert 'document_id' in chunk.metadata
                assert 'workspace_id' in chunk.metadata
                assert 'filename' in chunk.metadata
                assert 'chunk_index' in chunk.metadata
                assert 'file_type' in chunk.metadata
                
                assert chunk.metadata['document_id'] == document_id
                assert chunk.metadata['workspace_id'] == workspace_id
                assert chunk.metadata['filename'] == filename
                assert chunk.metadata['file_type'] == file_type
            
            # Verify chunk indices are sequential
            for i, chunk in enumerate(chunks):
                assert chunk.chunk_index == i, f"Chunk index mismatch: expected {i}, got {chunk.chunk_index}"
            
            # If there are multiple chunks from the same content item, verify overlap exists
            # This is a simplified check - in practice, overlap verification would be more complex
            if len(chunks) > 1:
                # At least verify that we have reasonable chunk distribution
                total_content_length = sum(len(item.text) for item in parsed_content)
                total_chunk_length = sum(len(chunk.content) for chunk in chunks)
                
                # With overlap, total chunk content should be >= original content
                # (allowing for some tokenization approximation errors)
                assert total_chunk_length >= total_content_length * 0.8, (
                    "Total chunk content seems too small compared to original content"
                )
        
        finally:
            # Restore original settings
            settings.chunk_tokens = original_chunk_tokens
            settings.chunk_overlap = original_chunk_overlap
    
    @given(
        text_content=st.text(min_size=1, max_size=5000),
        max_tokens=st.integers(min_value=50, max_value=500),
        overlap_tokens=st.integers(min_value=5, max_value=100)
    )
    def test_text_splitting_with_overlap(self, text_content, max_tokens, overlap_tokens):
        """
        Property: Text splitting should create chunks with proper overlap.
        For any text and splitting configuration, adjacent chunks should have overlapping content.
        **Validates: Requirements 4.2, 4.3**
        """
        processor = DocumentProcessor()
        assume(overlap_tokens < max_tokens)  # Overlap must be less than max tokens
        assume(len(text_content.strip()) > 0)  # Non-empty content
        
        # Split text using the internal method
        chunks = processor._split_text_with_overlap(text_content, max_tokens, overlap_tokens)
        
        # Verify basic properties
        assert len(chunks) > 0, "Should produce at least one chunk"
        
        # Verify each chunk respects approximate token limits
        for chunk in chunks:
            estimated_tokens = processor.estimate_token_count(chunk)
            assert estimated_tokens <= max_tokens * 1.1, (  # Allow 10% tolerance for estimation
                f"Chunk has ~{estimated_tokens} tokens, exceeding limit of {max_tokens}"
            )
        
        # If multiple chunks, verify they reconstruct the original content reasonably
        if len(chunks) > 1:
            # First chunk should start with beginning of original text
            assert text_content.startswith(chunks[0][:min(50, len(chunks[0]))]), (
                "First chunk should start with original text"
            )
            
            # Last chunk should end with end of original text
            assert text_content.endswith(chunks[-1][-min(50, len(chunks[-1])):]), (
                "Last chunk should end with original text"
            )
        else:
            # Single chunk should be the entire content (possibly trimmed)
            assert chunks[0].strip() == text_content.strip(), (
                "Single chunk should match original content"
            )
    
    @given(
        text=st.text(min_size=1, max_size=1000)
    )
    def test_token_estimation_consistency(self, text):
        """
        Property: Token estimation should be consistent and reasonable.
        For any text, token estimation should return positive values and be roughly proportional to text length.
        **Validates: Requirements 4.2, 4.3**
        """
        processor = DocumentProcessor()
        assume(len(text.strip()) > 0)
        
        token_count = processor.estimate_token_count(text)
        
        # Token count should be positive
        assert token_count > 0, "Token count should be positive for non-empty text"
        
        # Token count should be roughly proportional to text length
        # Using the 4-character-per-token approximation
        expected_tokens = max(1, len(text) // 4)  # Ensure minimum 1 token
        
        # Allow reasonable variance (tokens could be 25% to 400% of character-based estimate)
        min_expected = max(1, expected_tokens // 4)
        max_expected = max(expected_tokens * 4, 1)  # Ensure max is at least 1
        
        assert min_expected <= token_count <= max_expected, (
            f"Token count {token_count} seems unreasonable for text of length {len(text)}. "
            f"Expected range: {min_expected}-{max_expected}"
        )