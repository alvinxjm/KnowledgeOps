"""
Comprehensive error handling and validation for FastAPI.
"""

import sys
import traceback
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError, OperationalError

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.logging import get_logger
from services.document_service import DocumentValidationError
from services.chat_service import ChatServiceError

logger = get_logger(__name__)


class ErrorResponse(BaseModel):
    """Standardized error response model."""
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: str
    request_id: Optional[str] = None


class ErrorHandler:
    """Centralized error handling for the application."""
    
    @staticmethod
    def generate_request_id() -> str:
        """Generate a unique request ID for error tracking."""
        import uuid
        return str(uuid.uuid4())[:8]
    
    @staticmethod
    def create_error_response(
        error_code: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None
    ) -> ErrorResponse:
        """Create a standardized error response."""
        return ErrorResponse(
            error_code=error_code,
            message=message,
            details=details,
            timestamp=datetime.utcnow().isoformat(),
            request_id=request_id
        )
    
    @staticmethod
    def log_error(
        error_code: str,
        message: str,
        exception: Optional[Exception] = None,
        request_id: Optional[str] = None,
        extra_context: Optional[Dict[str, Any]] = None
    ):
        """Log error with context information."""
        log_data = {
            "error_code": error_code,
            "error_message": message,  # Changed from "message" to "error_message"
            "request_id": request_id,
            **(extra_context or {})
        }
        
        if exception:
            logger.error(f"Error {error_code}: {message}", exc_info=exception, extra=log_data)
        else:
            logger.error(f"Error {error_code}: {message}", extra=log_data)


# Error handler functions for FastAPI
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle Pydantic validation errors."""
    request_id = ErrorHandler.generate_request_id()
    
    # Extract validation error details
    error_details = []
    for error in exc.errors():
        error_details.append({
            "field": " -> ".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    ErrorHandler.log_error(
        error_code="VALIDATION_ERROR",
        message="Request validation failed",
        exception=exc,
        request_id=request_id,
        extra_context={"validation_errors": error_details}
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code="VALIDATION_ERROR",
        message="Invalid request parameters",
        details={"validation_errors": error_details},
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response.dict()
    )


async def http_exception_handler(request: Request, exc: HTTPException):
    """Handle HTTP exceptions with standardized format."""
    request_id = ErrorHandler.generate_request_id()
    
    # Map HTTP status codes to error codes
    status_code_map = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        413: "PAYLOAD_TOO_LARGE",
        429: "TOO_MANY_REQUESTS",
        500: "INTERNAL_SERVER_ERROR",
        502: "BAD_GATEWAY",
        503: "SERVICE_UNAVAILABLE"
    }
    
    error_code = status_code_map.get(exc.status_code, "HTTP_ERROR")
    
    ErrorHandler.log_error(
        error_code=error_code,
        message=exc.detail,
        request_id=request_id,
        extra_context={"status_code": exc.status_code}
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code=error_code,
        message=exc.detail,
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=error_response.dict()
    )


async def document_validation_exception_handler(request: Request, exc: DocumentValidationError):
    """Handle document validation errors."""
    request_id = ErrorHandler.generate_request_id()
    
    # Determine specific error code based on message content
    error_message = str(exc)
    if "file type" in error_message.lower():
        error_code = "INVALID_FILE_TYPE"
    elif "file size" in error_message.lower():
        error_code = "FILE_SIZE_EXCEEDED"
    elif "duplicate" in error_message.lower():
        error_code = "DUPLICATE_DOCUMENT"
    elif "limit" in error_message.lower():
        error_code = "WORKSPACE_LIMIT_EXCEEDED"
    elif "workspace not found" in error_message.lower():
        error_code = "WORKSPACE_ACCESS_DENIED"
    else:
        error_code = "DOCUMENT_VALIDATION_ERROR"
    
    ErrorHandler.log_error(
        error_code=error_code,
        message=error_message,
        exception=exc,
        request_id=request_id
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code=error_code,
        message=error_message,
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content=error_response.dict()
    )


async def chat_service_exception_handler(request: Request, exc: ChatServiceError):
    """Handle chat service errors."""
    request_id = ErrorHandler.generate_request_id()
    
    error_message = str(exc)
    if "not found" in error_message.lower():
        error_code = "CHAT_SESSION_NOT_FOUND"
        status_code = status.HTTP_404_NOT_FOUND
    elif "access denied" in error_message.lower():
        error_code = "CHAT_ACCESS_DENIED"
        status_code = status.HTTP_403_FORBIDDEN
    else:
        error_code = "CHAT_SERVICE_ERROR"
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    ErrorHandler.log_error(
        error_code=error_code,
        message=error_message,
        exception=exc,
        request_id=request_id
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code=error_code,
        message=error_message,
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.dict()
    )


async def database_exception_handler(request: Request, exc: Exception):
    """Handle database-related exceptions."""
    request_id = ErrorHandler.generate_request_id()
    
    if isinstance(exc, IntegrityError):
        error_code = "DATABASE_INTEGRITY_ERROR"
        message = "Database constraint violation"
        status_code = status.HTTP_409_CONFLICT
    elif isinstance(exc, OperationalError):
        error_code = "DATABASE_OPERATIONAL_ERROR"
        message = "Database operation failed"
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        error_code = "DATABASE_ERROR"
        message = "Database error occurred"
        status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    
    ErrorHandler.log_error(
        error_code=error_code,
        message=message,
        exception=exc,
        request_id=request_id
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code=error_code,
        message=message,
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status_code,
        content=error_response.dict()
    )


async def general_exception_handler(request: Request, exc: Exception):
    """Handle all other unhandled exceptions."""
    request_id = ErrorHandler.generate_request_id()
    
    # Log the full traceback for debugging
    ErrorHandler.log_error(
        error_code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred",
        exception=exc,
        request_id=request_id,
        extra_context={
            "traceback": traceback.format_exc(),
            "request_url": str(request.url),
            "request_method": request.method
        }
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code="INTERNAL_SERVER_ERROR",
        message="An unexpected error occurred. Please try again later.",
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response.dict()
    )


# Service availability error handlers
async def ollama_service_exception_handler(request: Request, exc: Exception):
    """Handle Ollama service unavailability."""
    request_id = ErrorHandler.generate_request_id()
    
    ErrorHandler.log_error(
        error_code="OLLAMA_SERVICE_UNAVAILABLE",
        message="Ollama service is unavailable",
        exception=exc,
        request_id=request_id
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code="OLLAMA_SERVICE_UNAVAILABLE",
        message="AI service is currently unavailable. Please try again later.",
        details={"service": "ollama"},
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content=error_response.dict()
    )


async def chroma_service_exception_handler(request: Request, exc: Exception):
    """Handle ChromaDB service unavailability."""
    request_id = ErrorHandler.generate_request_id()
    
    ErrorHandler.log_error(
        error_code="CHROMA_SERVICE_UNAVAILABLE",
        message="ChromaDB service is unavailable",
        exception=exc,
        request_id=request_id
    )
    
    error_response = ErrorHandler.create_error_response(
        error_code="CHROMA_SERVICE_UNAVAILABLE",
        message="Vector database service is currently unavailable. Please try again later.",
        details={"service": "chromadb"},
        request_id=request_id
    )
    
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content=error_response.dict()
    )


# Input sanitization utilities
class InputSanitizer:
    """Utilities for sanitizing user inputs."""
    
    @staticmethod
    def sanitize_filename(filename: str) -> str:
        """
        Sanitize filename to prevent path traversal attacks.
        
        Args:
            filename: Original filename
            
        Returns:
            Sanitized filename
        """
        import os
        import re
        
        # Remove path separators and null bytes
        filename = filename.replace('/', '').replace('\\', '').replace('\0', '')
        
        # Remove or replace dangerous characters
        filename = re.sub(r'[<>:"|?*]', '_', filename)
        
        # Limit length
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:255-len(ext)] + ext
        
        # Ensure it's not empty or just dots
        if not filename or filename.strip('.') == '':
            filename = 'unnamed_file'
        
        return filename
    
    @staticmethod
    def sanitize_text_input(text: str, max_length: int = 10000) -> str:
        """
        Sanitize text input to prevent injection attacks.
        
        Args:
            text: Input text
            max_length: Maximum allowed length
            
        Returns:
            Sanitized text
        """
        if not text:
            return ""
        
        # Remove null bytes and control characters (except newlines and tabs)
        text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        
        # Limit length
        if len(text) > max_length:
            text = text[:max_length]
        
        return text.strip()
    
    @staticmethod
    def validate_uuid(uuid_string: str) -> bool:
        """
        Validate UUID format.
        
        Args:
            uuid_string: UUID string to validate
            
        Returns:
            True if valid UUID, False otherwise
        """
        import uuid
        try:
            uuid.UUID(uuid_string)
            return True
        except ValueError:
            return False


# Rate limiting utilities
class RateLimiter:
    """Simple in-memory rate limiter."""
    
    def __init__(self):
        self.requests = {}
        self.cleanup_interval = 60  # seconds
        self.last_cleanup = datetime.utcnow()
    
    def is_rate_limited(
        self, 
        client_id: str, 
        max_requests: int = 100, 
        window_seconds: int = 60
    ) -> bool:
        """
        Check if client is rate limited.
        
        Args:
            client_id: Client identifier (IP address, user ID, etc.)
            max_requests: Maximum requests allowed in window
            window_seconds: Time window in seconds
            
        Returns:
            True if rate limited, False otherwise
        """
        now = datetime.utcnow()
        
        # Cleanup old entries periodically
        if (now - self.last_cleanup).seconds > self.cleanup_interval:
            self._cleanup_old_entries(now, window_seconds)
            self.last_cleanup = now
        
        # Get or create client entry
        if client_id not in self.requests:
            self.requests[client_id] = []
        
        client_requests = self.requests[client_id]
        
        # Remove old requests outside the window
        cutoff_time = now.timestamp() - window_seconds
        client_requests[:] = [req_time for req_time in client_requests if req_time > cutoff_time]
        
        # Check if rate limited
        if len(client_requests) >= max_requests:
            return True
        
        # Add current request
        client_requests.append(now.timestamp())
        return False
    
    def _cleanup_old_entries(self, now: datetime, window_seconds: int):
        """Clean up old rate limiting entries."""
        cutoff_time = now.timestamp() - window_seconds
        
        for client_id in list(self.requests.keys()):
            client_requests = self.requests[client_id]
            client_requests[:] = [req_time for req_time in client_requests if req_time > cutoff_time]
            
            # Remove empty entries
            if not client_requests:
                del self.requests[client_id]


# Global rate limiter instance
rate_limiter = RateLimiter()