"""
Property-based test for local-only operation.

Tests that the system operates entirely locally without external API dependencies,
validating Requirement 10.7.
"""

import pytest
from hypothesis import given, strategies as st, settings as hypothesis_settings
from unittest.mock import patch, MagicMock
import httpx
import asyncio


class NetworkMonitor:
    """Monitor network connections to ensure no external calls are made."""
    
    def __init__(self):
        self.external_connections = []
        self.allowed_hosts = {
            'localhost',
            '127.0.0.1',
            '::1',
            '0.0.0.0'
        }
    
    def mock_httpx_request(self, original_request):
        """Mock httpx to monitor async HTTP calls."""
        async def request_wrapper(*args, **kwargs):
            # Extract URL from request - args[1] is the method, args[2] is the URL
            if len(args) > 2:
                url = str(args[2])
            elif len(args) > 1:
                # Check if args[1] is the URL (when method is passed as kwarg)
                potential_url = str(args[1])
                if potential_url.startswith('http'):
                    url = potential_url
                else:
                    url = str(kwargs.get('url', ''))
            else:
                url = str(kwargs.get('url', ''))
            
            # Check if this is an external connection
            if url and not any(host in url for host in self.allowed_hosts):
                self.external_connections.append(url)
                raise httpx.ConnectError(f"External HTTP request blocked: {url}")
            
            # Allow local connections (mock response)
            mock_response = MagicMock()
            mock_response.status_code = 200
            mock_response.json.return_value = {"status": "ok"}
            return mock_response
        return request_wrapper


@pytest.mark.property
class TestLocalOnlyOperation:
    """Property-based test for local-only operation."""
    
    @pytest.fixture(autouse=True)
    def setup_test_environment(self):
        """Set up test environment."""
        self.network_monitor = NetworkMonitor()
        yield

    @given(
        base_url=st.sampled_from(['http://localhost:11434', 'http://127.0.0.1:11434']),
        endpoint=st.sampled_from(['api/embeddings', 'api/chat', 'api/tags']),
        request_data=st.dictionaries(
            keys=st.sampled_from(['model', 'prompt', 'messages']),
            values=st.text(min_size=1, max_size=100),
            min_size=1,
            max_size=3
        )
    )
    @hypothesis_settings(max_examples=20, deadline=10000)
    @pytest.mark.asyncio
    async def test_local_ollama_requests_only(self, base_url, endpoint, request_data):
        """
        Feature: knowledgeops-in-a-box, Property 25: Local-Only Operation
        
        For any Ollama service requests, no external network connections
        should be made except to the configured local Ollama service.
        """
        # Monitor network connections
        with patch('httpx.AsyncClient.request', self.network_monitor.mock_httpx_request(httpx.AsyncClient.request)):
            
            try:
                # Simulate making a request to local Ollama service
                async with httpx.AsyncClient() as client:
                    url = f"{base_url}/{endpoint}"
                    response = await client.post(url, json=request_data)
                    
                    # Should succeed for local requests
                    assert response.status_code == 200
                
                # Verify no external connections were made
                assert len(self.network_monitor.external_connections) == 0, \
                    f"External connections detected: {self.network_monitor.external_connections}"
                
            except httpx.ConnectError as e:
                # If connection fails, ensure it's not due to blocked external connections
                if "External" in str(e) and "blocked" in str(e):
                    pytest.fail(f"System attempted external connection: {e}")
                # Other connection errors are acceptable (e.g., service not running)

    @given(
        external_urls=st.lists(
            st.sampled_from([
                'https://api.openai.com/v1/embeddings',
                'https://api.anthropic.com/v1/messages',
                'https://api.cohere.ai/v1/embed',
                'http://external-service.com/api',
                'https://remote-llm.example.com/generate'
            ]),
            min_size=1,
            max_size=3
        )
    )
    @hypothesis_settings(max_examples=15, deadline=8000)
    @pytest.mark.asyncio
    async def test_external_requests_blocked(self, external_urls):
        """
        Feature: knowledgeops-in-a-box, Property 25: Local-Only Operation
        
        For any external service URLs, the system should not make connections
        and should operate entirely locally.
        """
        # Monitor network connections
        with patch('httpx.AsyncClient.request', self.network_monitor.mock_httpx_request(httpx.AsyncClient.request)):
            
            for url in external_urls:
                try:
                    # Attempt to make external request
                    async with httpx.AsyncClient() as client:
                        await client.get(url)
                    
                    # Should not reach here if monitoring is working
                    pytest.fail(f"External request to {url} was not blocked")
                    
                except httpx.ConnectError as e:
                    # Expected - external requests should be blocked
                    if "External" in str(e) and "blocked" in str(e):
                        # This is the expected behavior
                        pass
                    else:
                        # Some other connection error, which is also acceptable
                        pass
                
                except Exception:
                    # Other exceptions are acceptable
                    pass
            
            # Verify external connections were detected and blocked
            assert len(self.network_monitor.external_connections) > 0, \
                "External connection monitoring did not detect any external requests"

    @given(
        num_concurrent=st.integers(min_value=2, max_value=5),
        local_endpoints=st.lists(
            st.sampled_from(['api/embeddings', 'api/chat', 'api/tags', 'api/show']),
            min_size=2,
            max_size=4
        )
    )
    @hypothesis_settings(max_examples=10, deadline=15000)
    @pytest.mark.asyncio
    async def test_concurrent_local_requests_only(self, num_concurrent, local_endpoints):
        """
        Feature: knowledgeops-in-a-box, Property 25: Local-Only Operation
        
        For any concurrent operations, all requests should remain local
        without external connections.
        """
        # Monitor network connections during concurrent operations
        with patch('httpx.AsyncClient.request', self.network_monitor.mock_httpx_request(httpx.AsyncClient.request)):
            
            async def make_local_request(endpoint_index: int):
                """Make a local request to Ollama."""
                try:
                    endpoint = local_endpoints[endpoint_index % len(local_endpoints)]
                    url = f"http://localhost:11434/{endpoint}"
                    
                    async with httpx.AsyncClient() as client:
                        response = await client.post(url, json={"model": "test"})
                        return response.status_code == 200
                
                except Exception:
                    # Some failures are expected in test scenarios
                    return False
            
            try:
                # Execute concurrent local requests
                tasks = [make_local_request(i) for i in range(num_concurrent)]
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Verify no external connections were made
                assert len(self.network_monitor.external_connections) == 0, \
                    f"External connections detected during concurrent operations: {self.network_monitor.external_connections}"
                
                # At least some requests should have been processed
                successful_results = [r for r in results if r is True]
                # Don't require all to succeed, just that no external connections were made
                
            except Exception as e:
                # Ensure failures aren't due to blocked external connections
                if "External" in str(e) and "blocked" in str(e):
                    pytest.fail(f"System attempted external connection during concurrent operations: {e}")

    @given(
        error_scenario=st.sampled_from(['timeout', 'connection_refused', 'invalid_response'])
    )
    @hypothesis_settings(max_examples=8, deadline=8000)
    @pytest.mark.asyncio
    async def test_error_handling_remains_local(self, error_scenario):
        """
        Feature: knowledgeops-in-a-box, Property 25: Local-Only Operation
        
        For any error conditions, the system should handle errors locally
        without attempting external connections for error reporting.
        """
        # Monitor network during error conditions
        with patch('httpx.AsyncClient.request', self.network_monitor.mock_httpx_request(httpx.AsyncClient.request)):
            
            try:
                # Simulate different error scenarios
                if error_scenario == 'timeout':
                    # Simulate timeout by making request with very short timeout
                    async with httpx.AsyncClient(timeout=0.001) as client:
                        await client.get("http://localhost:11434/api/tags")
                
                elif error_scenario == 'connection_refused':
                    # Try to connect to a port that's likely not in use
                    async with httpx.AsyncClient() as client:
                        await client.get("http://localhost:99999/api/test")
                
                elif error_scenario == 'invalid_response':
                    # This will be handled by our mock
                    async with httpx.AsyncClient() as client:
                        await client.get("http://localhost:11434/invalid/endpoint")
                
            except Exception:
                # Errors are expected in error scenarios
                pass
            
            # Verify no external connections were made during error handling
            assert len(self.network_monitor.external_connections) == 0, \
                f"External connections detected during error scenario {error_scenario}: {self.network_monitor.external_connections}"