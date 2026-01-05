"""
Property-based tests for chunk metadata completeness.

Feature: knowledgeops-in-a-box, Property 11: Chunk Metadata Completeness
Validates: Requirements 4.4
"""

import pytest
import uuid
import asyncio
from hypothesis import given, strategies as st, assume
from pathlib import Path

from services.document_processor import DocumentProcessor, ParsedDocument, ParsedContent
from config.settings import settings


class TestChunkMetadataCompleteness:
    """Property-based tests for chunk metadata completeness."""
    
    @given(
        content_items=st.lists(
            st.text(min_size=10, max_size=5000),
            min_size=1,
            max_size=5
        ),
        file_type=st.sampled_from(['pdf', 'docx', 'html']),
        document_id=st.uuids(),
        workspace_id=st.uuids(),
        filename=st.just("test_document.pdf")  # Use fixed filename to avoid filtering issues
    )
    def test_chunk_metadata_completeness(self, content_items, file_type, document_id, workspace_id, filename):
        """
        Property 11: Chunk Metadata Completeness
        For any document chunks created, the metadata should include all required fields:
        filename, document_id, workspace_id, page_number or section_path, and chunk_index.
        **Validates: Requirements 4.4**
        """
        processor = DocumentProcessor()
        
        # Create parsed document with proper metadata structure
        parsed_content = []
        for i, content in enumerate(content_items):
            assume(len(content.strip()) > 0)  # Ensure non-empty content
            
            if file_type == 'pdf':
                metadata = {
                    'page_number': i + 1,
                    'content_type': 'page'
                }
            elif file_type == 'docx':
                metadata = {
                    'section_path': f'Section {i + 1}',
                    'section_index': i,
                    'content_type': 'section'
                }
            else:  # html
                metadata = {
                    'section_path': f'Section {i + 1}',
                    'section_index': i,
                    'content_type': 'section'
                }
            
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
        
        # Generate chunks
        document_id_str = str(document_id)
        workspace_id_str = str(workspace_id)
        
        chunks = asyncio.run(processor.chunk_document(parsed_doc, document_id_str, workspace_id_str, filename))
        
        # Verify all chunks have complete metadata
        for chunk in chunks:
            # Required fields for all chunks
            required_fields = ['document_id', 'workspace_id', 'filename', 'chunk_index', 'file_type']
            
            for field in required_fields:
                assert field in chunk.metadata, f"Chunk {chunk.chunk_index} missing required field: {field}"
            
            # Verify field values
            assert chunk.metadata['document_id'] == document_id_str, (
                f"Chunk {chunk.chunk_index} has incorrect document_id"
            )
            assert chunk.metadata['workspace_id'] == workspace_id_str, (
                f"Chunk {chunk.chunk_index} has incorrect workspace_id"
            )
            assert chunk.metadata['filename'] == filename, (
                f"Chunk {chunk.chunk_index} has incorrect filename"
            )
            assert chunk.metadata['file_type'] == file_type, (
                f"Chunk {chunk.chunk_index} has incorrect file_type"
            )
            assert chunk.metadata['chunk_index'] == chunk.chunk_index, (
                f"Chunk {chunk.chunk_index} has inconsistent chunk_index in metadata"
            )
            
            # File-type specific metadata requirements
            if file_type == 'pdf':
                assert 'page_number' in chunk.metadata, (
                    f"PDF chunk {chunk.chunk_index} missing page_number"
                )
                assert isinstance(chunk.metadata['page_number'], int), (
                    f"PDF chunk {chunk.chunk_index} page_number should be integer"
                )
                assert chunk.metadata['page_number'] > 0, (
                    f"PDF chunk {chunk.chunk_index} page_number should be positive"
                )
            
            elif file_type in ['docx', 'html']:
                assert 'section_path' in chunk.metadata, (
                    f"{file_type.upper()} chunk {chunk.chunk_index} missing section_path"
                )
                assert isinstance(chunk.metadata['section_path'], str), (
                    f"{file_type.upper()} chunk {chunk.chunk_index} section_path should be string"
                )
                assert len(chunk.metadata['section_path']) > 0, (
                    f"{file_type.upper()} chunk {chunk.chunk_index} section_path should not be empty"
                )
            
            # Verify chunk_index is sequential and non-negative
            assert chunk.chunk_index >= 0, (
                f"Chunk {chunk.chunk_index} has negative chunk_index"
            )
        
        # Verify chunk indices are sequential starting from 0
        expected_indices = list(range(len(chunks)))
        actual_indices = [chunk.chunk_index for chunk in chunks]
        assert actual_indices == expected_indices, (
            f"Chunk indices are not sequential: expected {expected_indices}, got {actual_indices}"
        )
    
    @given(
        content_text=st.text(min_size=100, max_size=2000),
        file_type=st.sampled_from(['pdf', 'docx', 'html']),
        page_or_section_info=st.integers(min_value=1, max_value=100)
    )
    def test_metadata_preservation_through_chunking(self, content_text, file_type, page_or_section_info):
        """
        Property: Metadata from original parsed content should be preserved in chunks.
        For any content that gets split into multiple chunks, each chunk should preserve
        the original structural metadata (page_number or section_path).
        **Validates: Requirements 4.4**
        """
        processor = DocumentProcessor()
        assume(len(content_text.strip()) > 0)
        
        # Create parsed content with specific metadata
        if file_type == 'pdf':
            original_metadata = {
                'page_number': page_or_section_info,
                'content_type': 'page'
            }
        else:
            original_metadata = {
                'section_path': f'Chapter {page_or_section_info}',
                'section_index': page_or_section_info - 1,
                'content_type': 'section'
            }
        
        parsed_content = [ParsedContent(
            text=content_text,
            metadata=original_metadata
        )]
        
        parsed_doc = ParsedDocument(
            content=parsed_content,
            file_type=file_type,
            total_pages=1 if file_type == 'pdf' else None,
            total_sections=1 if file_type != 'pdf' else None
        )
        
        # Generate chunks with small token limit to force splitting
        original_chunk_tokens = settings.chunk_tokens
        try:
            settings.chunk_tokens = 50  # Small limit to force multiple chunks
            
            document_id = str(uuid.uuid4())
            workspace_id = str(uuid.uuid4())
            filename = f"test_document.{file_type}"
            
            chunks = asyncio.run(processor.chunk_document(parsed_doc, document_id, workspace_id, filename))
            
            # All chunks should preserve the original structural metadata
            for chunk in chunks:
                if file_type == 'pdf':
                    assert chunk.metadata['page_number'] == page_or_section_info, (
                        f"Chunk {chunk.chunk_index} lost original page_number"
                    )
                else:
                    assert chunk.metadata['section_path'] == f'Chapter {page_or_section_info}', (
                        f"Chunk {chunk.chunk_index} lost original section_path"
                    )
                
                # All chunks should have the same document-level metadata
                assert chunk.metadata['document_id'] == document_id
                assert chunk.metadata['workspace_id'] == workspace_id
                assert chunk.metadata['filename'] == filename
                assert chunk.metadata['file_type'] == file_type
        
        finally:
            settings.chunk_tokens = original_chunk_tokens
    
    @given(
        empty_content_ratio=st.floats(min_value=0.0, max_value=0.5),
        content_items=st.lists(
            st.text(min_size=0, max_size=1000),
            min_size=1,
            max_size=10
        ),
        file_type=st.sampled_from(['pdf', 'docx', 'html'])
    )
    def test_metadata_handling_with_empty_content(self, empty_content_ratio, content_items, file_type):
        """
        Property: Metadata should be handled correctly even when some content items are empty.
        For any mix of empty and non-empty content, only non-empty chunks should be created,
        and they should have complete metadata.
        **Validates: Requirements 4.4**
        """
        processor = DocumentProcessor()
        
        # Create mix of empty and non-empty content
        parsed_content = []
        for i, content in enumerate(content_items):
            # Randomly make some content empty based on ratio
            if i < len(content_items) * empty_content_ratio:
                content = ""  # Force empty
            
            if file_type == 'pdf':
                metadata = {
                    'page_number': i + 1,
                    'content_type': 'page'
                }
            else:
                metadata = {
                    'section_path': f'Section {i + 1}',
                    'section_index': i,
                    'content_type': 'section'
                }
            
            parsed_content.append(ParsedContent(
                text=content,
                metadata=metadata
            ))
        
        # Filter to only non-empty content for expected results
        non_empty_content = [item for item in parsed_content if item.text.strip()]
        assume(len(non_empty_content) > 0)  # Need at least one non-empty item
        
        parsed_doc = ParsedDocument(
            content=parsed_content,
            file_type=file_type,
            total_pages=len(content_items) if file_type == 'pdf' else None,
            total_sections=len(content_items) if file_type != 'pdf' else None
        )
        
        document_id = str(uuid.uuid4())
        workspace_id = str(uuid.uuid4())
        filename = f"test_document.{file_type}"
        
        chunks = asyncio.run(processor.chunk_document(parsed_doc, document_id, workspace_id, filename))
        
        # Should only have chunks for non-empty content
        assert len(chunks) > 0, "Should have at least one chunk from non-empty content"
        
        # All chunks should have complete metadata
        for chunk in chunks:
            # Verify all required fields are present
            required_fields = ['document_id', 'workspace_id', 'filename', 'chunk_index', 'file_type']
            for field in required_fields:
                assert field in chunk.metadata, f"Chunk missing required field: {field}"
            
            # Verify content is not empty
            assert len(chunk.content.strip()) > 0, f"Chunk {chunk.chunk_index} should not have empty content"
            
            # Verify structural metadata is present
            if file_type == 'pdf':
                assert 'page_number' in chunk.metadata
            else:
                assert 'section_path' in chunk.metadata