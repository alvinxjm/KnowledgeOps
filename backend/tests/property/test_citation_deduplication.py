"""
Property-based tests for citation deduplication.

Feature: knowledgeops-in-a-box, Property 21: Citation Deduplication
Validates: Requirements 7.4
"""

import pytest
import uuid
from hypothesis import given, strategies as st, assume
from typing import List, Dict, Any

from services.chat_engine import ChatEngine, Citation
from services.chroma_service import QueryResult


class TestCitationDeduplication:
    """Property-based tests for citation deduplication."""
    
    @given(
        document_id=st.uuids(),
        filename=st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters="[]")),
        file_type=st.sampled_from(['pdf', 'docx', 'html']),
        num_chunks=st.integers(min_value=2, max_value=10),
        page_number=st.one_of(st.none(), st.integers(min_value=1, max_value=100)),
        section_path=st.one_of(st.none(), st.text(min_size=1, max_size=50, alphabet=st.characters(blacklist_characters="[]")))
    )
    def test_multiple_chunks_same_document_single_citation(self, document_id, filename, file_type, num_chunks, page_number, section_path):
        """
        Property 21: Citation Deduplication
        For any chat response that references multiple chunks from the same document, 
        those chunks should be collapsed into a single citation for that document.
        **Validates: Requirements 7.4**
        """
        assume(filename.strip())  # Ensure non-empty filename
        
        chat_engine = ChatEngine()
        
        # Create multiple chunks from the same document
        chunks = []
        for i in range(num_chunks):
            metadata = {
                'document_id': str(document_id),
                'filename': filename.strip(),
                'file_type': file_type,
                'chunk_index': i
            }
            
            # Add type-specific metadata
            if file_type == 'pdf' and page_number is not None:
                metadata['page_number'] = page_number
            elif file_type in ['docx', 'html'] and section_path:
                clean_section_path = section_path.strip()
                if clean_section_path:
                    metadata['section_path'] = clean_section_path
            
            chunk = QueryResult(
                id=f"chunk_{i}",
                content=f"Content from chunk {i} of document {document_id}",
                metadata=metadata,
                distance=0.1 + (i * 0.01)
            )
            chunks.append(chunk)
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks(chunks)
        
        # Verify deduplication: multiple chunks from same document = single citation
        assert len(citations) == 1, (
            f"Expected 1 citation for {num_chunks} chunks from same document, got {len(citations)}"
        )
        
        # Verify the citation represents the correct document
        citation = citations[0]
        assert citation.document_id == str(document_id), (
            f"Citation document_id mismatch: expected {document_id}, got {citation.document_id}"
        )
        assert citation.filename == filename.strip(), (
            f"Citation filename mismatch: expected {filename.strip()}, got {citation.filename}"
        )
        assert citation.file_type == file_type, (
            f"Citation file_type mismatch: expected {file_type}, got {citation.file_type}"
        )
    
    @given(
        documents=st.lists(
            st.fixed_dictionaries({
                'document_id': st.uuids(),
                'filename': st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="[]")),
                'file_type': st.sampled_from(['pdf', 'docx', 'html']),
                'chunks_per_doc': st.integers(min_value=1, max_value=5),
                'page_number': st.one_of(st.none(), st.integers(min_value=1, max_value=50)),
                'section_path': st.one_of(st.none(), st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="[]")))
            }),
            min_size=2,
            max_size=8
        )
    )
    def test_multiple_documents_multiple_citations(self, documents):
        """
        Property: For any collection of chunks from different documents, each document
        should produce exactly one citation, regardless of how many chunks come from each document.
        **Validates: Requirements 7.4**
        """
        # Ensure unique document IDs
        doc_ids = [str(doc['document_id']) for doc in documents]
        assume(len(set(doc_ids)) == len(doc_ids))
        
        # Ensure all filenames are valid
        for doc in documents:
            assume(doc['filename'].strip())
        
        chat_engine = ChatEngine()
        
        # Create chunks for each document
        all_chunks = []
        expected_citations = {}
        
        for doc_idx, doc_data in enumerate(documents):
            document_id = str(doc_data['document_id'])
            filename = doc_data['filename'].strip()
            file_type = doc_data['file_type']
            chunks_per_doc = doc_data['chunks_per_doc']
            
            # Track expected citation for this document
            expected_citations[document_id] = {
                'filename': filename,
                'file_type': file_type
            }
            
            # Create multiple chunks for this document
            for chunk_idx in range(chunks_per_doc):
                metadata = {
                    'document_id': document_id,
                    'filename': filename,
                    'file_type': file_type,
                    'chunk_index': chunk_idx
                }
                
                # Add type-specific metadata
                if file_type == 'pdf' and doc_data['page_number'] is not None:
                    metadata['page_number'] = doc_data['page_number']
                elif file_type in ['docx', 'html'] and doc_data['section_path']:
                    clean_section_path = doc_data['section_path'].strip()
                    if clean_section_path:
                        metadata['section_path'] = clean_section_path
                
                chunk = QueryResult(
                    id=f"doc_{doc_idx}_chunk_{chunk_idx}",
                    content=f"Content from document {doc_idx}, chunk {chunk_idx}",
                    metadata=metadata,
                    distance=0.1 + (doc_idx * 0.1) + (chunk_idx * 0.01)
                )
                all_chunks.append(chunk)
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks(all_chunks)
        
        # Verify correct number of citations (one per document)
        assert len(citations) == len(documents), (
            f"Expected {len(documents)} citations (one per document), got {len(citations)}"
        )
        
        # Verify each document has exactly one citation
        citation_doc_ids = {citation.document_id for citation in citations}
        expected_doc_ids = set(expected_citations.keys())
        
        assert citation_doc_ids == expected_doc_ids, (
            f"Citation document IDs don't match expected. Expected: {expected_doc_ids}, Got: {citation_doc_ids}"
        )
        
        # Verify citation details match expected documents
        for citation in citations:
            expected = expected_citations[citation.document_id]
            assert citation.filename == expected['filename'], (
                f"Citation filename mismatch for document {citation.document_id}"
            )
            assert citation.file_type == expected['file_type'], (
                f"Citation file_type mismatch for document {citation.document_id}"
            )
    
    @given(
        base_document_id=st.uuids(),
        filename=st.text(min_size=1, max_size=30, alphabet=st.characters(blacklist_characters="[]")),
        file_type=st.sampled_from(['pdf', 'docx', 'html']),
        chunk_variations=st.lists(
            st.fixed_dictionaries({
                'page_number': st.one_of(st.none(), st.integers(min_value=1, max_value=20)),
                'section_path': st.one_of(st.none(), st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters="[]"))),
                'chunk_content': st.text(min_size=10, max_size=100)
            }),
            min_size=3,
            max_size=8
        )
    )
    def test_same_document_different_metadata_single_citation(self, base_document_id, filename, file_type, chunk_variations):
        """
        Property: For any document with chunks that have different metadata (different pages,
        sections, content), all chunks should still collapse to a single citation.
        **Validates: Requirements 7.4**
        """
        assume(filename.strip())
        
        chat_engine = ChatEngine()
        
        # Create chunks with varying metadata but same document ID
        chunks = []
        for i, variation in enumerate(chunk_variations):
            metadata = {
                'document_id': str(base_document_id),
                'filename': filename.strip(),
                'file_type': file_type,
                'chunk_index': i
            }
            
            # Add varying type-specific metadata
            if file_type == 'pdf' and variation['page_number'] is not None:
                metadata['page_number'] = variation['page_number']
            elif file_type in ['docx', 'html'] and variation['section_path']:
                clean_section_path = variation['section_path'].strip()
                if clean_section_path:
                    metadata['section_path'] = clean_section_path
            
            chunk = QueryResult(
                id=f"chunk_{i}",
                content=variation['chunk_content'],
                metadata=metadata,
                distance=0.1 + (i * 0.02)
            )
            chunks.append(chunk)
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks(chunks)
        
        # Verify deduplication despite metadata variations
        assert len(citations) == 1, (
            f"Expected 1 citation despite {len(chunks)} chunks with varying metadata, got {len(citations)}"
        )
        
        # Verify citation represents the document correctly
        citation = citations[0]
        assert citation.document_id == str(base_document_id), (
            f"Citation document_id mismatch: expected {base_document_id}, got {citation.document_id}"
        )
        assert citation.filename == filename.strip(), (
            f"Citation filename mismatch: expected {filename.strip()}, got {citation.filename}"
        )
        assert citation.file_type == file_type, (
            f"Citation file_type mismatch: expected {file_type}, got {citation.file_type}"
        )
    
    @given(
        mixed_chunks=st.lists(
            st.fixed_dictionaries({
                'document_id': st.uuids(),
                'filename': st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters="[]")),
                'file_type': st.sampled_from(['pdf', 'docx', 'html']),
                'duplicate_count': st.integers(min_value=1, max_value=4)
            }),
            min_size=2,
            max_size=6
        )
    )
    def test_mixed_document_chunks_proper_deduplication(self, mixed_chunks):
        """
        Property: For any mix of chunks where some documents have multiple chunks and others
        have single chunks, each unique document should produce exactly one citation.
        **Validates: Requirements 7.4**
        """
        # Ensure unique document IDs and valid filenames
        doc_ids = [str(chunk['document_id']) for chunk in mixed_chunks]
        assume(len(set(doc_ids)) == len(doc_ids))
        
        for chunk_data in mixed_chunks:
            assume(chunk_data['filename'].strip())
        
        chat_engine = ChatEngine()
        
        # Create chunks with some documents having multiple chunks
        all_chunks = []
        unique_documents = {}
        
        for chunk_data in mixed_chunks:
            document_id = str(chunk_data['document_id'])
            filename = chunk_data['filename'].strip()
            file_type = chunk_data['file_type']
            duplicate_count = chunk_data['duplicate_count']
            
            # Track unique document
            unique_documents[document_id] = {
                'filename': filename,
                'file_type': file_type
            }
            
            # Create multiple chunks for this document
            for i in range(duplicate_count):
                metadata = {
                    'document_id': document_id,
                    'filename': filename,
                    'file_type': file_type,
                    'chunk_index': i
                }
                
                chunk = QueryResult(
                    id=f"{document_id}_chunk_{i}",
                    content=f"Content from {filename}, chunk {i}",
                    metadata=metadata,
                    distance=0.1 + (i * 0.01)
                )
                all_chunks.append(chunk)
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks(all_chunks)
        
        # Verify proper deduplication
        assert len(citations) == len(unique_documents), (
            f"Expected {len(unique_documents)} citations for {len(unique_documents)} unique documents, "
            f"got {len(citations)} citations from {len(all_chunks)} total chunks"
        )
        
        # Verify each unique document has exactly one citation
        citation_doc_ids = {citation.document_id for citation in citations}
        expected_doc_ids = set(unique_documents.keys())
        
        assert citation_doc_ids == expected_doc_ids, (
            f"Citation document IDs don't match unique documents. Expected: {expected_doc_ids}, Got: {citation_doc_ids}"
        )
        
        # Verify no duplicate citations
        assert len(citations) == len(set(citation.document_id for citation in citations)), (
            "Found duplicate citations for the same document"
        )
    
    @given(
        document_id=st.uuids(),
        filename=st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters="[]")),
        file_type=st.sampled_from(['pdf', 'docx', 'html']),
        chunk_count=st.integers(min_value=1, max_value=1)
    )
    def test_single_chunk_single_citation(self, document_id, filename, file_type, chunk_count):
        """
        Property: For any document with only one chunk, exactly one citation should be generated.
        This tests the baseline case for deduplication logic.
        **Validates: Requirements 7.4**
        """
        assume(filename.strip())
        
        chat_engine = ChatEngine()
        
        # Create single chunk
        metadata = {
            'document_id': str(document_id),
            'filename': filename.strip(),
            'file_type': file_type,
            'chunk_index': 0
        }
        
        chunk = QueryResult(
            id="single_chunk",
            content="Single chunk content",
            metadata=metadata,
            distance=0.1
        )
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks([chunk])
        
        # Verify single citation for single chunk
        assert len(citations) == 1, (
            f"Expected 1 citation for 1 chunk, got {len(citations)}"
        )
        
        # Verify citation correctness
        citation = citations[0]
        assert citation.document_id == str(document_id), (
            f"Citation document_id mismatch: expected {document_id}, got {citation.document_id}"
        )
        assert citation.filename == filename.strip(), (
            f"Citation filename mismatch: expected {filename.strip()}, got {citation.filename}"
        )
        assert citation.file_type == file_type, (
            f"Citation file_type mismatch: expected {file_type}, got {citation.file_type}"
        )
    
    @given(
        chunks_with_missing_doc_id=st.lists(
            st.fixed_dictionaries({
                'has_document_id': st.booleans(),
                'document_id': st.uuids(),
                'filename': st.text(min_size=1, max_size=20, alphabet=st.characters(blacklist_characters="[]")),
                'file_type': st.sampled_from(['pdf', 'docx', 'html'])
            }),
            min_size=2,
            max_size=6
        )
    )
    def test_chunks_missing_document_id_excluded_from_citations(self, chunks_with_missing_doc_id):
        """
        Property: For any collection of chunks where some are missing document_id,
        only chunks with valid document_id should contribute to citations.
        **Validates: Requirements 7.4**
        """
        # Ensure at least one chunk has a document_id
        valid_chunks = [chunk for chunk in chunks_with_missing_doc_id if chunk['has_document_id']]
        assume(len(valid_chunks) > 0)
        
        # Ensure valid filenames
        for chunk_data in chunks_with_missing_doc_id:
            assume(chunk_data['filename'].strip())
        
        chat_engine = ChatEngine()
        
        # Create chunks, some with missing document_id
        chunks = []
        expected_doc_ids = set()
        
        for i, chunk_data in enumerate(chunks_with_missing_doc_id):
            metadata = {
                'filename': chunk_data['filename'].strip(),
                'file_type': chunk_data['file_type'],
                'chunk_index': i
            }
            
            # Conditionally add document_id
            if chunk_data['has_document_id']:
                document_id = str(chunk_data['document_id'])
                metadata['document_id'] = document_id
                expected_doc_ids.add(document_id)
            # If has_document_id is False, don't add document_id to metadata
            
            chunk = QueryResult(
                id=f"chunk_{i}",
                content=f"Content for chunk {i}",
                metadata=metadata,
                distance=0.1 + (i * 0.01)
            )
            chunks.append(chunk)
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks(chunks)
        
        # Verify only chunks with document_id contribute to citations
        citation_doc_ids = {citation.document_id for citation in citations}
        
        assert citation_doc_ids == expected_doc_ids, (
            f"Citations should only include chunks with document_id. "
            f"Expected: {expected_doc_ids}, Got: {citation_doc_ids}"
        )
        
        # Verify citation count matches unique documents with valid IDs
        assert len(citations) == len(expected_doc_ids), (
            f"Expected {len(expected_doc_ids)} citations for documents with valid IDs, got {len(citations)}"
        )