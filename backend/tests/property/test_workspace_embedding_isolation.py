"""
Property-based tests for workspace-based embedding isolation.

Feature: knowledgeops-in-a-box, Property 12: Workspace-Based Embedding Isolation
Validates: Requirements 4.6, 8.4
"""

import pytest
import uuid
import asyncio
from hypothesis import given, strategies as st, assume
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List

from services.chroma_service import ChromaService, StoredChunk, QueryResult, ChromaServiceError
from services.document_processor import DocumentProcessor, DocumentChunk


class TestWorkspaceEmbeddingIsolation:
    """Property-based tests for workspace-based embedding isolation."""
    
    @given(
        workspace1_id=st.uuids(),
        workspace2_id=st.uuids(),
        chunks_per_workspace=st.integers(min_value=1, max_value=10),
        embedding_dimension=st.integers(min_value=128, max_value=1024)
    )
    def test_workspace_collection_isolation(self, workspace1_id, workspace2_id, chunks_per_workspace, embedding_dimension):
        """
        Property 12: Workspace-Based Embedding Isolation
        For any two different workspaces, chunks stored in one workspace should never be
        retrievable when querying the other workspace.
        **Validates: Requirements 4.6, 8.4**
        """
        assume(workspace1_id != workspace2_id)  # Ensure different workspaces
        
        chroma_service = ChromaService()
        
        # Generate mock chunks for each workspace
        workspace1_chunks = []
        workspace2_chunks = []
        
        for i in range(chunks_per_workspace):
            # Workspace 1 chunks
            chunk1 = StoredChunk(
                id=f"ws1_doc1_chunk_{i}",
                content=f"Workspace 1 content chunk {i}",
                metadata={
                    'document_id': f"ws1_doc1",
                    'workspace_id': str(workspace1_id),
                    'filename': f"ws1_document.pdf",
                    'chunk_index': i,
                    'file_type': 'pdf'
                },
                embedding=[float(j) for j in range(embedding_dimension)]  # Mock embedding
            )
            workspace1_chunks.append(chunk1)
            
            # Workspace 2 chunks
            chunk2 = StoredChunk(
                id=f"ws2_doc1_chunk_{i}",
                content=f"Workspace 2 content chunk {i}",
                metadata={
                    'document_id': f"ws2_doc1",
                    'workspace_id': str(workspace2_id),
                    'filename': f"ws2_document.pdf",
                    'chunk_index': i,
                    'file_type': 'pdf'
                },
                embedding=[float(j + 100) for j in range(embedding_dimension)]  # Different mock embedding
            )
            workspace2_chunks.append(chunk2)
        
        # Mock ChromaDB client and collections
        mock_client = MagicMock()
        mock_collection1 = MagicMock()
        mock_collection2 = MagicMock()
        
        # Configure collection names
        collection1_name = f"workspace_{workspace1_id}"
        collection2_name = f"workspace_{workspace2_id}"
        
        def mock_get_collection(name):
            if name == collection1_name:
                return mock_collection1
            elif name == collection2_name:
                return mock_collection2
            else:
                raise Exception(f"Collection {name} not found")
        
        mock_client.get_collection.side_effect = mock_get_collection
        mock_client.create_collection.side_effect = mock_get_collection
        
        # Configure query responses to return only workspace-specific chunks
        def mock_query1(**kwargs):
            return {
                'ids': [[chunk.id for chunk in workspace1_chunks]],
                'documents': [[chunk.content for chunk in workspace1_chunks]],
                'metadatas': [[chunk.metadata for chunk in workspace1_chunks]],
                'distances': [[0.1] * len(workspace1_chunks)]
            }
        
        def mock_query2(**kwargs):
            return {
                'ids': [[chunk.id for chunk in workspace2_chunks]],
                'documents': [[chunk.content for chunk in workspace2_chunks]],
                'metadatas': [[chunk.metadata for chunk in workspace2_chunks]],
                'distances': [[0.1] * len(workspace2_chunks)]
            }
        
        mock_collection1.query = mock_query1
        mock_collection2.query = mock_query2
        
        # Patch the ChromaDB client
        with patch.object(chroma_service, 'client', mock_client):
            # Test isolation: query workspace 1 should only return workspace 1 chunks
            query_embedding = [1.0] * embedding_dimension
            
            results1 = asyncio.run(chroma_service.query_similar_chunks(
                query_embedding, str(workspace1_id), top_k=chunks_per_workspace
            ))
            
            results2 = asyncio.run(chroma_service.query_similar_chunks(
                query_embedding, str(workspace2_id), top_k=chunks_per_workspace
            ))
            
            # Verify isolation: results should only contain chunks from respective workspaces
            for result in results1:
                assert result.metadata['workspace_id'] == str(workspace1_id), (
                    f"Workspace 1 query returned chunk from workspace {result.metadata['workspace_id']}"
                )
                assert "ws1" in result.id, (
                    f"Workspace 1 query returned chunk with wrong ID pattern: {result.id}"
                )
            
            for result in results2:
                assert result.metadata['workspace_id'] == str(workspace2_id), (
                    f"Workspace 2 query returned chunk from workspace {result.metadata['workspace_id']}"
                )
                assert "ws2" in result.id, (
                    f"Workspace 2 query returned chunk with wrong ID pattern: {result.id}"
                )
            
            # Verify no cross-contamination
            workspace1_chunk_ids = {result.id for result in results1}
            workspace2_chunk_ids = {result.id for result in results2}
            
            assert workspace1_chunk_ids.isdisjoint(workspace2_chunk_ids), (
                "Workspace isolation violated: chunks found in both workspaces"
            )
            
            # Verify correct collection names were used
            get_collection_calls = mock_client.get_collection.call_args_list
            collection_names_called = []
            
            for call in get_collection_calls:
                if len(call[0]) > 0:  # positional args
                    collection_names_called.append(call[0][0])
                elif len(call) > 1 and 'name' in call[1]:  # keyword args
                    collection_names_called.append(call[1]['name'])
            
            assert collection1_name in collection_names_called, f"Workspace 1 collection {collection1_name} was not accessed"
            assert collection2_name in collection_names_called, f"Workspace 2 collection {collection2_name} was not accessed"
    
    @given(
        workspace_id=st.uuids(),
        document_ids=st.lists(st.uuids(), min_size=2, max_size=5),
        chunks_per_document=st.integers(min_value=1, max_value=5)
    )
    def test_document_chunk_isolation_within_workspace(self, workspace_id, document_ids, chunks_per_document):
        """
        Property: Within a workspace, chunks should be properly isolated by document
        while still being queryable together.
        **Validates: Requirements 4.6, 8.4**
        """
        assume(len(set(document_ids)) == len(document_ids))  # Ensure unique document IDs
        
        chroma_service = ChromaService()
        
        # Generate chunks for multiple documents in the same workspace
        all_chunks = []
        document_chunk_map = {}
        
        for doc_idx, document_id in enumerate(document_ids):
            doc_chunks = []
            for chunk_idx in range(chunks_per_document):
                chunk = StoredChunk(
                    id=f"{document_id}_chunk_{chunk_idx}",
                    content=f"Document {doc_idx} chunk {chunk_idx} content",
                    metadata={
                        'document_id': str(document_id),
                        'workspace_id': str(workspace_id),
                        'filename': f"document_{doc_idx}.pdf",
                        'chunk_index': chunk_idx,
                        'file_type': 'pdf'
                    },
                    embedding=[float(doc_idx * 100 + chunk_idx)] * 128  # Mock embedding
                )
                doc_chunks.append(chunk)
                all_chunks.append(chunk)
            
            document_chunk_map[str(document_id)] = doc_chunks
        
        # Mock ChromaDB client
        mock_client = MagicMock()
        mock_collection = MagicMock()
        
        collection_name = f"workspace_{workspace_id}"
        mock_client.get_collection.return_value = mock_collection
        
        # Configure query to return all chunks (simulating workspace-level query)
        def mock_query(**kwargs):
            return {
                'ids': [[chunk.id for chunk in all_chunks]],
                'documents': [[chunk.content for chunk in all_chunks]],
                'metadatas': [[chunk.metadata for chunk in all_chunks]],
                'distances': [[0.1] * len(all_chunks)]
            }
        
        mock_collection.query = mock_query
        
        with patch.object(chroma_service, 'client', mock_client):
            # Query the workspace
            query_embedding = [1.0] * 128
            results = asyncio.run(chroma_service.query_similar_chunks(
                query_embedding, str(workspace_id), top_k=len(all_chunks)
            ))
            
            # Verify all chunks belong to the correct workspace
            for result in results:
                assert result.metadata['workspace_id'] == str(workspace_id), (
                    f"Result contains chunk from wrong workspace: {result.metadata['workspace_id']}"
                )
            
            # Verify all documents are represented
            result_document_ids = {result.metadata['document_id'] for result in results}
            expected_document_ids = {str(doc_id) for doc_id in document_ids}
            
            assert result_document_ids == expected_document_ids, (
                f"Missing documents in results. Expected: {expected_document_ids}, Got: {result_document_ids}"
            )
            
            # Verify chunk metadata integrity
            for result in results:
                doc_id = result.metadata['document_id']
                chunk_idx = result.metadata['chunk_index']
                
                # Find corresponding original chunk
                original_chunk = None
                for chunk in document_chunk_map[doc_id]:
                    if chunk.metadata['chunk_index'] == chunk_idx:
                        original_chunk = chunk
                        break
                
                assert original_chunk is not None, f"Could not find original chunk for {result.id}"
                assert result.content == original_chunk.content, "Chunk content mismatch"
                assert result.metadata == original_chunk.metadata, "Chunk metadata mismatch"
    
    @given(
        workspace_id=st.uuids(),
        num_chunks=st.integers(min_value=1, max_value=20),
        top_k_values=st.lists(st.integers(min_value=1, max_value=50), min_size=1, max_size=5)
    )
    def test_query_result_limits_respect_workspace_isolation(self, workspace_id, num_chunks, top_k_values):
        """
        Property: Query result limits should be respected while maintaining workspace isolation.
        For any workspace and query limit, results should never exceed the limit and should
        only contain chunks from the specified workspace.
        **Validates: Requirements 4.6, 8.4**
        """
        chroma_service = ChromaService()
        
        # Generate chunks for the workspace
        chunks = []
        for i in range(num_chunks):
            chunk = StoredChunk(
                id=f"chunk_{i}",
                content=f"Chunk {i} content",
                metadata={
                    'document_id': f"doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': f"document.pdf",
                    'chunk_index': i,
                    'file_type': 'pdf'
                },
                embedding=[float(i)] * 128
            )
            chunks.append(chunk)
        
        # Mock ChromaDB client
        mock_client = MagicMock()
        mock_collection = MagicMock()
        
        mock_client.get_collection.return_value = mock_collection
        
        def mock_query(n_results=10, **kwargs):
            # Return up to n_results chunks
            limited_chunks = chunks[:n_results]
            return {
                'ids': [[chunk.id for chunk in limited_chunks]],
                'documents': [[chunk.content for chunk in limited_chunks]],
                'metadatas': [[chunk.metadata for chunk in limited_chunks]],
                'distances': [[0.1] * len(limited_chunks)]
            }
        
        mock_collection.query = mock_query
        
        with patch.object(chroma_service, 'client', mock_client):
            for top_k in top_k_values:
                query_embedding = [1.0] * 128
                results = asyncio.run(chroma_service.query_similar_chunks(
                    query_embedding, str(workspace_id), top_k=top_k
                ))
                
                # Verify result count respects limit
                expected_count = min(top_k, num_chunks)
                assert len(results) <= expected_count, (
                    f"Query returned {len(results)} results, expected at most {expected_count}"
                )
                
                # Verify all results are from correct workspace
                for result in results:
                    assert result.metadata['workspace_id'] == str(workspace_id), (
                        f"Result from wrong workspace: {result.metadata['workspace_id']}"
                    )
                
                # Verify no duplicate results
                result_ids = [result.id for result in results]
                assert len(result_ids) == len(set(result_ids)), (
                    f"Duplicate results found: {result_ids}"
                )
    
    @given(
        workspace_id=st.uuids(),
        chunk_count=st.integers(min_value=0, max_value=10)
    )
    def test_empty_workspace_query_isolation(self, workspace_id, chunk_count):
        """
        Property: Querying an empty workspace should return empty results without
        accessing other workspaces.
        **Validates: Requirements 4.6, 8.4**
        """
        chroma_service = ChromaService()
        
        # Mock ChromaDB client for empty workspace
        mock_client = MagicMock()
        
        if chunk_count == 0:
            # Simulate non-existent collection
            mock_client.get_collection.side_effect = Exception("Collection not found")
        else:
            # Simulate empty collection
            mock_collection = MagicMock()
            mock_collection.query.return_value = {
                'ids': [[]],
                'documents': [[]],
                'metadatas': [[]],
                'distances': [[]]
            }
            mock_client.get_collection.return_value = mock_collection
        
        with patch.object(chroma_service, 'client', mock_client):
            query_embedding = [1.0] * 128
            results = asyncio.run(chroma_service.query_similar_chunks(
                query_embedding, str(workspace_id), top_k=10
            ))
            
            # Empty workspace should return empty results
            assert len(results) == 0, f"Empty workspace returned {len(results)} results"
            
            # Verify correct collection name was attempted
            expected_collection_name = f"workspace_{workspace_id}"
            if chunk_count == 0:
                # Should have tried to get the collection
                mock_client.get_collection.assert_called_with(name=expected_collection_name)
            else:
                # Should have queried the empty collection
                mock_client.get_collection.assert_called_with(name=expected_collection_name)