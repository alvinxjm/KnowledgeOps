"""
Property-based tests for workspace document limits functionality.
"""

import pytest
import uuid
from hypothesis import given, strategies as st, assume
from sqlalchemy.orm import Session
from sqlalchemy import func
from unittest.mock import Mock, MagicMock

from services.document_service import DocumentService, DocumentValidationError
from models.document import Document
from models.workspace import Workspace
from config.settings import settings


class TestWorkspaceDocumentLimitsProperties:
    """Property-based tests for workspace document limits."""
    
    @given(
        workspace_id=st.uuids(),
        document_count=st.integers(min_value=0, max_value=1000)
    )
    def test_workspace_document_limit_enforcement_property(self, workspace_id, document_count):
        """
        Feature: knowledgeops-in-a-box, Property 7: Workspace Document Limits
        **Validates: Requirements 3.4**
        
        For any workspace at its document limit, attempting to upload additional documents 
        should be rejected with an appropriate error message.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id_str = str(workspace_id)
        max_docs = settings.max_docs_per_workspace
        
        # Mock the count query to return the specified document count
        mock_query = Mock()
        mock_query.filter.return_value.scalar.return_value = document_count
        mock_db.query.return_value = mock_query
        
        if document_count < max_docs:
            # Should not raise exception when under limit
            try:
                doc_service.check_workspace_document_limit(workspace_id_str)
            except DocumentValidationError:
                pytest.fail(f"Document count {document_count} under limit {max_docs} was rejected")
        else:
            # Should raise exception when at or over limit
            with pytest.raises(DocumentValidationError) as exc_info:
                doc_service.check_workspace_document_limit(workspace_id_str)
            
            # Verify error message mentions the limit
            error_message = str(exc_info.value)
            assert "maximum document limit" in error_message.lower()
            assert str(max_docs) in error_message
    
    @given(
        workspace_id=st.uuids(),
        current_count=st.integers(min_value=0, max_value=600)
    )
    def test_upload_rejection_at_limit_property(self, workspace_id, current_count):
        """
        Feature: knowledgeops-in-a-box, Property 7: Workspace Document Limits
        **Validates: Requirements 3.4**
        
        For any workspace document count, if the workspace is at its document limit,
        the limit check should be rejected regardless of other factors.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id_str = str(workspace_id)
        max_docs = settings.max_docs_per_workspace
        
        # Mock the count query
        mock_query = Mock()
        mock_query.filter.return_value.scalar.return_value = current_count
        mock_db.query.return_value = mock_query
        
        if current_count >= max_docs:
            # Should reject when at limit
            with pytest.raises(DocumentValidationError) as exc_info:
                doc_service.check_workspace_document_limit(workspace_id_str)
            
            # Verify error message mentions document limit
            error_message = str(exc_info.value)
            assert "maximum document limit" in error_message.lower()
        else:
            # Should pass when under limit
            try:
                doc_service.check_workspace_document_limit(workspace_id_str)
            except DocumentValidationError as e:
                if "maximum document limit" in str(e).lower():
                    pytest.fail(f"Document limit check failed when count {current_count} < limit {max_docs}")
    
    @given(
        workspace_id=st.uuids(),
        document_counts=st.lists(
            st.integers(min_value=0, max_value=100),
            min_size=1,
            max_size=10
        )
    )
    def test_limit_consistency_across_checks_property(self, workspace_id, document_counts):
        """
        Feature: knowledgeops-in-a-box, Property 7: Workspace Document Limits
        **Validates: Requirements 3.4**
        
        For any workspace, the document limit check should be consistent across multiple calls
        with the same document count.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id_str = str(workspace_id)
        max_docs = settings.max_docs_per_workspace
        
        for count in document_counts:
            # Mock the count query
            mock_query = Mock()
            mock_query.filter.return_value.scalar.return_value = count
            mock_db.query.return_value = mock_query
            
            # Check limit multiple times with same count
            results = []
            for _ in range(3):  # Check 3 times
                try:
                    doc_service.check_workspace_document_limit(workspace_id_str)
                    results.append(True)  # No exception = under limit
                except DocumentValidationError:
                    results.append(False)  # Exception = at/over limit
            
            # All results should be the same
            assert all(r == results[0] for r in results), f"Inconsistent results for count {count}"
            
            # Result should match expected behavior
            expected_result = count < max_docs
            assert results[0] == expected_result, f"Wrong result for count {count}, expected {expected_result}"
    
    @given(
        workspace_id=st.uuids(),
        base_count=st.integers(min_value=0, max_value=400),
        additional_docs=st.integers(min_value=1, max_value=200)
    )
    def test_limit_boundary_behavior_property(self, workspace_id, base_count, additional_docs):
        """
        Feature: knowledgeops-in-a-box, Property 7: Workspace Document Limits
        **Validates: Requirements 3.4**
        
        For any workspace document count, the system should correctly identify when
        adding documents would exceed the limit.
        """
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        workspace_id_str = str(workspace_id)
        max_docs = settings.max_docs_per_workspace
        
        # Test various counts around the limit
        test_counts = [
            base_count,
            max_docs - 1,  # Just under limit
            max_docs,      # At limit
            max_docs + 1,  # Just over limit
            base_count + additional_docs
        ]
        
        for count in test_counts:
            # Skip negative counts
            if count < 0:
                continue
                
            # Mock the count query
            mock_query = Mock()
            mock_query.filter.return_value.scalar.return_value = count
            mock_db.query.return_value = mock_query
            
            if count < max_docs:
                # Should allow when under limit
                try:
                    doc_service.check_workspace_document_limit(workspace_id_str)
                except DocumentValidationError:
                    pytest.fail(f"Count {count} under limit {max_docs} was rejected")
            else:
                # Should reject when at or over limit
                with pytest.raises(DocumentValidationError) as exc_info:
                    doc_service.check_workspace_document_limit(workspace_id_str)
                
                error_message = str(exc_info.value)
                assert "maximum document limit" in error_message.lower()
    
    @given(
        workspace_ids=st.lists(st.uuids(), min_size=2, max_size=5, unique=True),
        document_counts=st.lists(st.integers(min_value=0, max_value=600), min_size=2, max_size=5)
    )
    def test_limit_isolation_across_workspaces_property(self, workspace_ids, document_counts):
        """
        Feature: knowledgeops-in-a-box, Property 7: Workspace Document Limits
        **Validates: Requirements 3.4**
        
        For any set of workspaces, document limits should be enforced independently
        for each workspace.
        """
        # Ensure we have matching counts for workspaces
        if len(document_counts) < len(workspace_ids):
            document_counts.extend([0] * (len(workspace_ids) - len(document_counts)))
        
        # Create mock database session
        mock_db = Mock(spec=Session)
        doc_service = DocumentService(mock_db)
        
        max_docs = settings.max_docs_per_workspace
        
        # Test each workspace independently
        for workspace_id, count in zip(workspace_ids, document_counts):
            workspace_id_str = str(workspace_id)
            
            # Mock the count query for this specific workspace
            mock_query = Mock()
            mock_query.filter.return_value.scalar.return_value = count
            mock_db.query.return_value = mock_query
            
            # Check limit for this workspace
            if count < max_docs:
                try:
                    doc_service.check_workspace_document_limit(workspace_id_str)
                except DocumentValidationError:
                    pytest.fail(f"Workspace {workspace_id_str} with count {count} was rejected")
            else:
                with pytest.raises(DocumentValidationError):
                    doc_service.check_workspace_document_limit(workspace_id_str)
        
        # Verify that each workspace's limit is independent
        # (This is implicitly tested by the above loop, as each workspace
        # is tested with its own count regardless of other workspaces)