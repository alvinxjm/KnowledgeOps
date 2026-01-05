"""
Main FastAPI application entry point.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
from sqlalchemy.exc import IntegrityError, OperationalError

from src.config.settings import settings, validate_configuration
from src.config.logging import setup_logging, get_logger
from src.models.base import create_tables
from src.api.documents import router as documents_router
from src.api.auth import router as auth_router
from src.api.workspaces import router as workspaces_router
from src.api.progress import router as progress_router
from src.api.chat import router as chat_router
from src.api.error_handlers import (
    validation_exception_handler,
    http_exception_handler,
    document_validation_exception_handler,
    chat_service_exception_handler,
    database_exception_handler,
    general_exception_handler
)
from src.services.document_service import DocumentValidationError
from src.services.chat_service import ChatServiceError
from src.api.middleware import (
    SmartRateLimitMiddleware,
    SecurityHeadersMiddleware,
    RequestLoggingMiddleware,
    InputValidationMiddleware
)
from src.services.document_worker import start_document_worker, stop_document_worker, get_worker_status


# Set up logging
setup_logging(
    level="DEBUG" if settings.debug else "INFO",
    log_file="./data/app.log" if not settings.debug else None
)

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    logger.info("Starting KnowledgeOps in a Box...")
    
    # Validate configuration
    try:
        validate_configuration()
        logger.info("Configuration validation passed")
    except Exception as e:
        logger.error(f"Configuration validation failed: {e}")
        raise
    
    # Ensure directories exist
    settings.ensure_directories()
    
    # Create database tables
    create_tables()
    
    # Start document processing worker
    await start_document_worker()
    
    logger.info("Application startup complete")
    
    yield
    
    # Shutdown
    logger.info("Shutting down KnowledgeOps in a Box...")
    
    # Stop document processing worker
    await stop_document_worker()
    
    logger.info("Application shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="A fully local document management and chat system with RAG capabilities",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add custom middleware
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(InputValidationMiddleware)
app.add_middleware(SmartRateLimitMiddleware)

# Add exception handlers
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(DocumentValidationError, document_validation_exception_handler)
app.add_exception_handler(ChatServiceError, chat_service_exception_handler)
app.add_exception_handler(IntegrityError, database_exception_handler)
app.add_exception_handler(OperationalError, database_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

# Include routers
app.include_router(auth_router)
app.include_router(workspaces_router)
app.include_router(progress_router)
app.include_router(chat_router)
app.include_router(documents_router)


@app.get("/")
async def root():
    """Root endpoint for health check."""
    return {
        "message": "KnowledgeOps in a Box API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": "2024-01-04T00:00:00Z"
    }


@app.get("/worker/status")
async def worker_status():
    """Get document processing worker status."""
    return get_worker_status()


@app.get("/config")
async def get_configuration():
    """Get current configuration summary."""
    return settings.get_configuration_summary()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug
    )