"""
FastAPI middleware for rate limiting and request processing.
"""

import sys
from pathlib import Path
from typing import Callable, Dict, Optional
from fastapi import Request, Response, HTTPException, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
import time
from collections import defaultdict, deque

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings
from config.logging import get_logger

logger = get_logger(__name__)


class RateLimiter:
    """Thread-safe rate limiter with sliding window."""
    
    def __init__(self):
        self.clients: Dict[str, deque] = defaultdict(deque)
        self.last_cleanup = time.time()
    
    def is_rate_limited(
        self, 
        client_id: str, 
        max_requests: int, 
        window_seconds: int
    ) -> bool:
        """
        Check if client is rate limited using sliding window.
        
        Args:
            client_id: Client identifier
            max_requests: Maximum requests allowed
            window_seconds: Time window in seconds
            
        Returns:
            True if rate limited, False otherwise
        """
        now = time.time()
        window_start = now - window_seconds
        
        # Clean up old entries for this client
        client_requests = self.clients[client_id]
        while client_requests and client_requests[0] < window_start:
            client_requests.popleft()
        
        # Check if limit exceeded
        if len(client_requests) >= max_requests:
            return True
        
        # Add current request
        client_requests.append(now)
        
        # Periodic cleanup of all clients (every 5 minutes)
        if now - self.last_cleanup > 300:
            self._cleanup_old_entries(window_start)
            self.last_cleanup = now
        
        return False
    
    def _cleanup_old_entries(self, cutoff_time: float):
        """Clean up old entries from all clients."""
        clients_to_remove = []
        
        for client_id, requests in self.clients.items():
            # Remove old requests
            while requests and requests[0] < cutoff_time:
                requests.popleft()
            
            # Mark empty clients for removal
            if not requests:
                clients_to_remove.append(client_id)
        
        # Remove empty clients
        for client_id in clients_to_remove:
            del self.clients[client_id]


# Global rate limiter instance
rate_limiter = RateLimiter()


class SmartRateLimitMiddleware(BaseHTTPMiddleware):
    """
    Smart rate limiting middleware with endpoint-specific limits.
    
    Different endpoints have different rate limits:
    - Progress endpoints: Higher limits (300/60s) for polling
    - Upload endpoints: Medium limits (50/60s) 
    - General API: Standard limits (100/60s)
    - Auth endpoints: Lower limits (20/60s) for security
    """
    
    def __init__(self, app):
        super().__init__(app)
        
        # Define endpoint-specific rate limits
        self.endpoint_limits = {
            # Progress endpoints - high limit for polling
            "/progress/": {"max_requests": 300, "window_seconds": 60},
            
            # Upload endpoints - medium limit
            "/documents/upload": {"max_requests": 50, "window_seconds": 60},
            
            # Auth endpoints - low limit for security
            "/auth/login": {"max_requests": 20, "window_seconds": 60},
            "/auth/": {"max_requests": 50, "window_seconds": 60},
            
            # Chat endpoints - medium limit
            "/chat/": {"max_requests": 100, "window_seconds": 60},
            
            # Default for all other endpoints
            "default": {"max_requests": 150, "window_seconds": 60}
        }
    
    def _get_rate_limit_for_path(self, path: str) -> Dict[str, int]:
        """Get rate limit configuration for a specific path."""
        # Check for exact matches first
        if path in self.endpoint_limits:
            return self.endpoint_limits[path]
        
        # Check for prefix matches
        for endpoint_prefix, limits in self.endpoint_limits.items():
            if endpoint_prefix != "default" and path.startswith(endpoint_prefix):
                return limits
        
        # Return default limits
        return self.endpoint_limits["default"]
    
    def _create_error_response(self, limits: Dict[str, int]) -> JSONResponse:
        """Create rate limit error response."""
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={
                "error_code": "RATE_LIMIT_EXCEEDED",
                "message": f"Rate limit exceeded. Maximum {limits['max_requests']} requests per {limits['window_seconds']} seconds.",
                "details": {
                    "max_requests": limits["max_requests"],
                    "window_seconds": limits["window_seconds"],
                    "retry_after": limits["window_seconds"]
                }
            },
            headers={
                "Retry-After": str(limits["window_seconds"]),
                "X-RateLimit-Limit": str(limits["max_requests"]),
                "X-RateLimit-Window": str(limits["window_seconds"])
            }
        )
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request with smart rate limiting."""
        # Get client identifier (IP address)
        client_ip = request.client.host if request.client else "unknown"
        
        # Get rate limits for this endpoint
        limits = self._get_rate_limit_for_path(request.url.path)
        
        # Create unique client key for this endpoint type
        client_key = f"{client_ip}:{request.url.path.split('/')[1] if '/' in request.url.path else 'root'}"
        
        # Check if rate limited
        if rate_limiter.is_rate_limited(
            client_id=client_key,
            max_requests=limits["max_requests"],
            window_seconds=limits["window_seconds"]
        ):
            logger.warning(
                f"Rate limit exceeded for client {client_ip} on {request.url.path}",
                extra={
                    "client_ip": client_ip,
                    "endpoint": request.url.path,
                    "limits": limits
                }
            )
            
            return self._create_error_response(limits)
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers to response
        response.headers["X-RateLimit-Limit"] = str(limits["max_requests"])
        response.headers["X-RateLimit-Window"] = str(limits["window_seconds"])
        
        return response


# Legacy middleware for backward compatibility
class RateLimitMiddleware(SmartRateLimitMiddleware):
    """Legacy rate limit middleware - redirects to SmartRateLimitMiddleware."""
    
    def __init__(self, app, max_requests: int = 100, window_seconds: int = 60):
        # Override default limits with provided values
        super().__init__(app)
        self.endpoint_limits["default"] = {
            "max_requests": max_requests,
            "window_seconds": window_seconds
        }


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to responses."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)
        
        # Add security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        return response


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    """Log incoming requests for monitoring."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.time()
        
        # Process request
        response = await call_next(request)
        
        # Calculate processing time
        process_time = time.time() - start_time
        
        # Log request details (only log non-progress requests to reduce noise)
        if not request.url.path.startswith("/progress/"):
            logger.info(
                f"{request.method} {request.url.path} - {response.status_code}",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "process_time": round(process_time, 3),
                    "client_ip": request.client.host if request.client else "unknown"
                }
            )
        
        # Add processing time header
        response.headers["X-Process-Time"] = str(round(process_time, 3))
        
        return response


class InputValidationMiddleware(BaseHTTPMiddleware):
    """Basic input validation and sanitization."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Check for suspicious patterns in URL
        suspicious_patterns = ["../", "..\\", "<script", "javascript:", "data:"]
        path = request.url.path.lower()
        
        for pattern in suspicious_patterns:
            if pattern in path:
                logger.warning(
                    f"Suspicious request pattern detected: {pattern}",
                    extra={
                        "client_ip": request.client.host if request.client else "unknown",
                        "path": request.url.path,
                        "pattern": pattern
                    }
                )
                
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={
                        "error_code": "INVALID_REQUEST",
                        "message": "Invalid request format"
                    }
                )
        
        return await call_next(request)