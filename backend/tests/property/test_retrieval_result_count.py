"""
Property-based tests for retrieval result count.

Feature: knowledgeops-in-a-box, Property 19: Retrieval Result Count
Validates: Requirements 7.1
"""

import pytest
import uuid
import asyncio
from hypothesis import given, strategies as st, assume
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List

from services.chat_engine import ChatEngine, ChatEngineError, RetrievalResult
from services.chroma_service import QueryResult
from services.ollama_service import EmbeddingResult
from config.settings import settings


class TestRetrievalResultCount:
    """Property-based tests for retrieval result count."""
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=200),
        available_chunks=st.integers(min_value=0, max_value=50),
        top_k_request=st.integers(min_value=1, max_value=20)
    )
    def test_retrieval_respects_top_k_limit(self, workspace_id, query_text, available_chunks, top_k_request):
        """
        Property 19: Retrieval Result Count
        For any chat query, the system should retrieve exactly TOP_K (or fewer if insufficient 
        documents exist) most relevant document chunks from the user's workspace.
        **Validates: Requirements 7.1**
        """
        assume(query_text.strip())  # Ensure non-empty query
        
        chat_engine = ChatEngine()
        
        # Generate mock chunks available in the workspace
        mock_chunks = []
        for i in range(available_chunks):
            chunk = QueryResult(
                id=f"chunk_{i}",
                content=f"Document chunk {i} content with relevant information",
                metadata={
                    'document_id': f"doc_{i // 3}",  # Group chunks into documents
                    'workspace_id': str(workspace_id),
                    'filename': f"document_{i // 3}.pdf",
                    'chunk_index': i % 3,
                    'page_number': (i % 10) + 1,
                    'file_type': 'pdf'
                },
                distance=0.1 + (i * 0.01)  # Increasing distance (decreasing similarity)
            )
            mock_chunks.append(chunk)
        
        # Mock Ollama service for embedding generation
        mock_embedding_result = EmbeddingResult(
            embedding=[float(i) for i in range(384)],  # Mock 384-dimensional embedding
            model="nomic-embed-text",
            prompt_tokens=len(query_text.split())
        )
        
        # Mock ChromaDB service for similarity search
        expected_result_count = min(top_k_request, available_chunks)
        returned_chunks = mock_chunks[:expected_result_count]
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query:
            
            # Configure mocks
            mock_embed.return_value = mock_embedding_result
            mock_query.return_value = returned_chunks
            
            # Execute retrieval
            result = asyncio.run(chat_engine.retrieve_relevant_chunks(
                query=query_text,
                workspace_id=str(workspace_id),
                top_k=top_k_request
            ))
            
            # Verify result count respects TOP_K limit
            assert len(result.chunks) <= top_k_request, (
                f"Retrieved {len(result.chunks)} chunks, but TOP_K limit was {top_k_request}"
            )
            
            # Verify result count matches available chunks when fewer than TOP_K
            if available_chunks < top_k_request:
                assert len(result.chunks) == available_chunks, (
                    f"Retrieved {len(result.chunks)} chunks, but only {available_chunks} were available"
                )
            else:
                assert len(result.chunks) == top_k_request, (
                    f"Retrieved {len(result.chunks)} chunks, but requested {top_k_request}"
                )
            
            # Verify total_chunks field is accurate
            assert result.total_chunks == len(result.chunks), (
                f"total_chunks field ({result.total_chunks}) doesn't match actual chunk count ({len(result.chunks)})"
            )
            
            # Verify ChromaDB was called with correct parameters
            mock_query.assert_called_once_with(
                query_embedding=mock_embedding_result.embedding,
                workspace_id=str(workspace_id),
                top_k=top_k_request
            )
            
            # Verify all returned chunks belong to the correct workspace
            for chunk in result.chunks:
                assert chunk.metadata['workspace_id'] == str(workspace_id), (
                    f"Chunk belongs to wrong workspace: {chunk.metadata['workspace_id']}"
                )
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=100),
        chunk_counts=st.lists(st.integers(min_value=0, max_value=15), min_size=1, max_size=5)
    )
    def test_retrieval_count_consistency_across_queries(self, workspace_id, query_text, chunk_counts):
        """
        Property: For any workspace with a fixed number of chunks, multiple queries with the same
        TOP_K should return consistent result counts (up to the available chunk limit).
        **Validates: Requirements 7.1**
        """
        assume(query_text.strip())
        
        chat_engine = ChatEngine()
        
        # Test with different chunk counts to verify consistency
        for available_chunks in chunk_counts:
            # Generate mock chunks
            mock_chunks = []
            for i in range(available_chunks):
                chunk = QueryResult(
                    id=f"chunk_{i}",
                    content=f"Content for chunk {i}",
                    metadata={
                        'document_id': f"doc_{i // 2}",
                        'workspace_id': str(workspace_id),
                        'filename': f"doc_{i // 2}.pdf",
                        'chunk_index': i % 2,
                        'file_type': 'pdf'
                    },
                    distance=0.1 + (i * 0.05)
                )
                mock_chunks.append(chunk)
            
            # Mock services
            mock_embedding = EmbeddingResult(
                embedding=[1.0] * 384,
                model="nomic-embed-text", 
                prompt_tokens=10
            )
            
            # Test with default TOP_K from settings
            top_k = settings.top_k
            expected_count = min(top_k, available_chunks)
            returned_chunks = mock_chunks[:expected_count]
            
            with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
                 patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query:
                
                mock_embed.return_value = mock_embedding
                mock_query.return_value = returned_chunks
                
                # Execute retrieval
                result = asyncio.run(chat_engine.retrieve_relevant_chunks(
                    query=query_text,
                    workspace_id=str(workspace_id)
                ))
                
                # Verify consistent behavior
                assert len(result.chunks) == expected_count, (
                    f"With {available_chunks} available chunks and TOP_K={top_k}, "
                    f"expected {expected_count} results but got {len(result.chunks)}"
                )
                
                # Verify no duplicates
                chunk_ids = [chunk.id for chunk in result.chunks]
                assert len(chunk_ids) == len(set(chunk_ids)), (
                    f"Duplicate chunks returned: {chunk_ids}"
                )
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=100),
        top_k_values=st.lists(st.integers(min_value=1, max_value=25), min_size=2, max_size=5),
        available_chunks=st.integers(min_value=5, max_value=30)
    )
    def test_retrieval_count_scales_with_top_k(self, workspace_id, query_text, top_k_values, available_chunks):
        """
        Property: For any workspace with sufficient chunks, increasing TOP_K should return
        more results (up to the available limit).
        **Validates: Requirements 7.1**
        """
        assume(query_text.strip())
        assume(len(set(top_k_values)) == len(top_k_values))  # Ensure unique TOP_K values
        
        chat_engine = ChatEngine()
        
        # Generate sufficient mock chunks
        mock_chunks = []
        for i in range(available_chunks):
            chunk = QueryResult(
                id=f"chunk_{i}",
                content=f"Document content chunk {i}",
                metadata={
                    'document_id': f"doc_{i // 4}",
                    'workspace_id': str(workspace_id),
                    'filename': f"document_{i // 4}.pdf",
                    'chunk_index': i % 4,
                    'file_type': 'pdf'
                },
                distance=0.05 + (i * 0.02)
            )
            mock_chunks.append(chunk)
        
        # Mock embedding service
        mock_embedding = EmbeddingResult(
            embedding=[0.5] * 384,
            model="nomic-embed-text",
            prompt_tokens=15
        )
        
        # Sort TOP_K values to test scaling
        sorted_top_k = sorted(top_k_values)
        previous_count = 0
        
        for top_k in sorted_top_k:
            expected_count = min(top_k, available_chunks)
            returned_chunks = mock_chunks[:expected_count]
            
            with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
                 patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query:
                
                mock_embed.return_value = mock_embedding
                mock_query.return_value = returned_chunks
                
                # Execute retrieval
                result = asyncio.run(chat_engine.retrieve_relevant_chunks(
                    query=query_text,
                    workspace_id=str(workspace_id),
                    top_k=top_k
                ))
                
                # Verify result count
                assert len(result.chunks) == expected_count, (
                    f"With TOP_K={top_k} and {available_chunks} available chunks, "
                    f"expected {expected_count} results but got {len(result.chunks)}"
                )
                
                # Verify scaling property: higher TOP_K should return same or more results
                # (unless we hit the available chunk limit)
                if available_chunks >= top_k:
                    assert len(result.chunks) >= previous_count, (
                        f"TOP_K={top_k} returned {len(result.chunks)} chunks, "
                        f"but previous TOP_K returned {previous_count} chunks"
                    )
                
                previous_count = len(result.chunks)
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=50)
    )
    def test_empty_workspace_returns_zero_results(self, workspace_id, query_text):
        """
        Property: For any query against an empty workspace, the system should return
        exactly zero results.
        **Validates: Requirements 7.1**
        """
        assume(query_text.strip())
        
        chat_engine = ChatEngine()
        
        # Mock embedding service
        mock_embedding = EmbeddingResult(
            embedding=[0.1] * 384,
            model="nomic-embed-text",
            prompt_tokens=5
        )
        
        # Mock empty ChromaDB response
        empty_chunks = []
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query:
            
            mock_embed.return_value = mock_embedding
            mock_query.return_value = empty_chunks
            
            # Execute retrieval
            result = asyncio.run(chat_engine.retrieve_relevant_chunks(
                query=query_text,
                workspace_id=str(workspace_id),
                top_k=settings.top_k
            ))
            
            # Verify empty results
            assert len(result.chunks) == 0, (
                f"Empty workspace returned {len(result.chunks)} chunks, expected 0"
            )
            
            assert result.total_chunks == 0, (
                f"Empty workspace total_chunks is {result.total_chunks}, expected 0"
            )
            
            assert len(result.citations) == 0, (
                f"Empty workspace returned {len(result.citations)} citations, expected 0"
            )
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=100),
        top_k_override=st.one_of(st.none(), st.integers(min_value=1, max_value=15)),
        available_chunks=st.integers(min_value=1, max_value=20)
    )
    def test_top_k_parameter_override(self, workspace_id, query_text, top_k_override, available_chunks):
        """
        Property: When TOP_K parameter is explicitly provided, it should override the default
        settings value and return the correct number of results.
        **Validates: Requirements 7.1**
        """
        assume(query_text.strip())
        
        chat_engine = ChatEngine()
        
        # Generate mock chunks
        mock_chunks = []
        for i in range(available_chunks):
            chunk = QueryResult(
                id=f"chunk_{i}",
                content=f"Chunk {i} content",
                metadata={
                    'document_id': f"doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': "document.pdf",
                    'chunk_index': i,
                    'file_type': 'pdf'
                },
                distance=0.1 + (i * 0.03)
            )
            mock_chunks.append(chunk)
        
        # Determine expected TOP_K value
        effective_top_k = top_k_override if top_k_override is not None else settings.top_k
        expected_count = min(effective_top_k, available_chunks)
        returned_chunks = mock_chunks[:expected_count]
        
        # Mock services
        mock_embedding = EmbeddingResult(
            embedding=[0.3] * 384,
            model="nomic-embed-text",
            prompt_tokens=8
        )
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query:
            
            mock_embed.return_value = mock_embedding
            mock_query.return_value = returned_chunks
            
            # Execute retrieval with optional TOP_K override
            result = asyncio.run(chat_engine.retrieve_relevant_chunks(
                query=query_text,
                workspace_id=str(workspace_id),
                top_k=top_k_override
            ))
            
            # Verify correct result count
            assert len(result.chunks) == expected_count, (
                f"With TOP_K={effective_top_k} (override={top_k_override}) and {available_chunks} available chunks, "
                f"expected {expected_count} results but got {len(result.chunks)}"
            )
            
            # Verify ChromaDB was called with correct TOP_K
            mock_query.assert_called_once_with(
                query_embedding=mock_embedding.embedding,
                workspace_id=str(workspace_id),
                top_k=effective_top_k
            )