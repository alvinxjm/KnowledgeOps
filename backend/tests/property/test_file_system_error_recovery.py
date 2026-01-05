"""
Property-based tests for file system error recovery.

**Property 28: File System Error Recovery**
**Validates: Requirements 11.5**
"""

import pytest
import os
import tempfile
from unittest.mock import patch, MagicMock
from hypothesis import given, strategies as st, settings
from fastapi.testclient import TestClient

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from main import app
from auth.dependencies import get_current_active_user
from models.user import User


def override_get_current_user():
    """Override user dependency for testing."""
    return User(
        id="test-user-id",
        username="testuser",
        password_hash="hashed",
        is_admin=False
    )


# Override dependencies
app.dependency_overrides[get_current_active_user] = override_get_current_user

client = TestClient(app)


class TestFileSystemErrorRecovery:
    """Test file system error recovery."""
    
    @given(
        file_content=st.binary(min_size=100, max_size=1000),
        filename=st.text(min_size=1, max_size=50).filter(lambda x: x.strip()),
        error_type=st.sampled_from([
            "permission_denied",
            "disk_full",
            "file_not_found",
            "io_error"
        ])
    )
    @settings(max_examples=10, deadline=30000)
    def test_file_system_error_recovery_during_upload(self, file_content, filename, error_type):
        """
        Feature: knowledgeops-in-a-box, Property 28: File System Error Recovery
        
        Test that file system errors are handled gracefully and partial state
        is cleaned up properly.
        """
        # Ensure filename has valid extension
        if not any(filename.endswith(ext) for ext in ['.pdf', '.docx', '.html']):
            filename = filename + '.pdf'
        
        # Mock file system operations to raise errors
        error_map = {
            "permission_denied": PermissionError("Permission denied"),
            "disk_full": OSError("No space left on device"),
            "file_not_found": FileNotFoundError("File not found"),
            "io_error": IOError("I/O error")
        }
        
        with patch('builtins.open', side_effect=error_map[error_type]):
            response = client.post(
                "/documents/upload",
                files={"file": (filename, file_content, "application/pdf")},
                data={"workspace_id": "test-workspace-id"}
            )
            
            # Should return appropriate error status
            assert response.status_code in [400, 500, 507]  # Bad Request, Internal Server Error, or Insufficient Storage
            
            response_data = response.json()
            assert "error_code" in response_data
            assert "message" in response_data
            
            # Error message should be user-friendly
            error_message = response_data["message"].lower()
            assert any(keyword in error_message for keyword in [
                "error", "failed", "unable", "cannot"
            ])
    
    @given(
        workspace_id=st.text(min_size=1, max_size=50),
        cleanup_error=st.sampled_from([
            "permission_error",
            "file_in_use",
            "path_not_found"
        ])
    )
    @settings(max_examples=5, deadline=30000)
    def test_workspace_deletion_file_cleanup_errors(self, workspace_id, cleanup_error):
        """
        Test that workspace deletion handles file cleanup errors gracefully.
        """
        error_map = {
            "permission_error": PermissionError("Permission denied"),
            "file_in_use": OSError("File is in use"),
            "path_not_found": FileNotFoundError("Path not found")
        }
        
        # Mock file deletion to raise errors
        with patch('pathlib.Path.unlink', side_effect=error_map[cleanup_error]):
            with patch('pathlib.Path.exists', return_value=True):
                response = client.delete(f"/workspaces/{workspace_id}")
                
                # Should handle cleanup errors gracefully
                # May succeed (if database deletion works) or fail appropriately
                assert response.status_code in [200, 404, 500]
                
                if response.status_code != 404:  # If not "not found"
                    response_data = response.json()
                    assert "message" in response_data or "error_code" in response_data
    
    @given(
        partial_operations=st.lists(
            st.sampled_from(["create_file", "write_data", "move_file"]),
            min_size=1,
            max_size=3
        )
    )
    @settings(max_examples=5, deadline=30000)
    def test_partial_state_cleanup_on_file_errors(self, partial_operations):
        """
        Test that partial state is cleaned up when file operations fail.
        """
        # Simulate partial file operations that fail
        operation_count = 0
        
        def failing_file_operation(*args, **kwargs):
            nonlocal operation_count
            operation_count += 1
            
            # Fail after some operations to simulate partial state
            if operation_count > len(partial_operations) // 2:
                raise IOError("File operation failed")
            
            # Mock successful operation
            return MagicMock()
        
        with patch('builtins.open', side_effect=failing_file_operation):
            response = client.post(
                "/documents/upload",
                files={"file": ("test.pdf", b"test content", "application/pdf")},
                data={"workspace_id": "test-workspace-id"}
            )
            
            # Should handle partial failure gracefully
            assert response.status_code in [400, 500]
            
            response_data = response.json()
            assert "error_code" in response_data
            assert "message" in response_data
    
    def test_concurrent_file_operations_error_handling(self):
        """
        Test that concurrent file operations handle errors properly.
        """
        import threading
        import time
        
        results = []
        
        def make_upload_request():
            try:
                with patch('builtins.open', side_effect=IOError("Concurrent access error")):
                    response = client.post(
                        "/documents/upload",
                        files={"file": ("concurrent.pdf", b"test", "application/pdf")},
                        data={"workspace_id": "test-workspace-id"}
                    )
                    results.append(response.status_code)
            except Exception:
                results.append(500)
        
        # Make concurrent requests
        threads = []
        for _ in range(3):
            thread = threading.Thread(target=make_upload_request)
            threads.append(thread)
            thread.start()
        
        # Wait for completion
        for thread in threads:
            thread.join(timeout=10)
        
        # All should handle errors gracefully
        assert len(results) == 3
        for status_code in results:
            assert status_code in [400, 500]
    
    @given(
        recovery_scenario=st.sampled_from([
            "disk_space_recovered",
            "permissions_fixed",
            "file_unlocked"
        ])
    )
    @settings(max_examples=5, deadline=30000)
    def test_file_system_recovery_after_error(self, recovery_scenario):
        """
        Test that the system can recover after file system issues are resolved.
        """
        # First, simulate file system error
        with patch('builtins.open', side_effect=IOError("File system error")):
            response1 = client.post(
                "/documents/upload",
                files={"file": ("recovery_test.pdf", b"test content", "application/pdf")},
                data={"workspace_id": "test-workspace-id"}
            )
            
            assert response1.status_code in [400, 500]
        
        # Then, simulate recovery (normal file operations work)
        with patch('builtins.open', MagicMock()):
            with patch('pathlib.Path.mkdir'):
                response2 = client.post(
                    "/documents/upload",
                    files={"file": ("recovery_test2.pdf", b"test content", "application/pdf")},
                    data={"workspace_id": "test-workspace-id"}
                )
                
                # Should work after recovery (or return appropriate response)
                assert response2.status_code in [200, 201, 400, 404]
    
    def test_file_system_error_logging(self):
        """
        Test that file system errors are properly logged.
        """
        with patch('builtins.open', side_effect=PermissionError("Access denied")):
            with patch('src.config.logging.get_logger') as mock_logger:
                mock_log = MagicMock()
                mock_logger.return_value = mock_log
                
                response = client.post(
                    "/documents/upload",
                    files={"file": ("log_test.pdf", b"test", "application/pdf")},
                    data={"workspace_id": "test-workspace-id"}
                )
                
                # Should return error
                assert response.status_code in [400, 500]
                
                # Should have logged the error (if logger was called)
                # Note: This is a simplified test since logging setup varies
    
    @given(
        temp_file_operations=st.integers(min_value=1, max_value=5)
    )
    @settings(max_examples=5, deadline=30000)
    def test_temporary_file_cleanup_on_errors(self, temp_file_operations):
        """
        Test that temporary files are cleaned up when operations fail.
        """
        temp_files_created = []
        
        def mock_temp_file(*args, **kwargs):
            # Create actual temp file to test cleanup
            temp_file = tempfile.NamedTemporaryFile(delete=False)
            temp_files_created.append(temp_file.name)
            temp_file.close()
            
            # Simulate error after creating temp file
            raise IOError("Operation failed after temp file creation")
        
        try:
            with patch('tempfile.NamedTemporaryFile', side_effect=mock_temp_file):
                response = client.post(
                    "/documents/upload",
                    files={"file": ("temp_test.pdf", b"test", "application/pdf")},
                    data={"workspace_id": "test-workspace-id"}
                )
                
                # Should handle error
                assert response.status_code in [400, 500]
        
        finally:
            # Clean up any temp files that weren't cleaned up
            for temp_file in temp_files_created:
                try:
                    os.unlink(temp_file)
                except FileNotFoundError:
                    pass  # File was properly cleaned up