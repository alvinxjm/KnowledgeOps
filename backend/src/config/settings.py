"""
Configuration management for KnowledgeOps in a Box.
Handles environment variables and application settings.
"""

import os
from typing import List
from pydantic import Field, ConfigDict, validator, ValidationError
from pydantic_settings import BaseSettings
from pathlib import Path


class ConfigurationError(Exception):
    """Raised when configuration validation fails."""
    pass


class Settings(BaseSettings):
    """Application settings with environment variable support."""
    
    model_config = ConfigDict(
        env_file=".env",
        env_file_encoding="utf-8"
    )
    
    # Application settings
    app_name: str = "KnowledgeOps in a Box"
    debug: bool = Field(default=False)
    
    # Server settings
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000, ge=1, le=65535)
    
    # Database settings
    database_url: str = Field(default="sqlite:///./data/app.db")
    
    # Data directories
    data_dir: Path = Field(default=Path("./data"))
    uploads_dir: Path = Field(default=Path("./data/uploads"))
    chroma_dir: Path = Field(default=Path("./data/chroma"))
    
    # Document processing configuration (Requirements 9.1-9.6)
    chunk_tokens: int = Field(default=500, ge=100, le=4000, description="Number of tokens per document chunk")
    chunk_overlap: int = Field(default=100, ge=0, le=1000, description="Number of overlapping tokens between chunks")
    top_k: int = Field(default=8, ge=1, le=100, description="Number of top results to retrieve")
    max_upload_mb: int = Field(default=200, ge=1, le=2000, description="Maximum file upload size in MB")
    max_docs_per_workspace: int = Field(default=500, ge=1, le=10000, description="Maximum documents per workspace")
    allowed_types: str = Field(default="pdf,docx,html", description="Comma-separated list of allowed file types")
    
    # Processing settings
    max_concurrent_jobs: int = Field(default=2, ge=1, le=10, description="Maximum concurrent processing jobs")
    
    # Ollama settings
    ollama_base_url: str = Field(default="http://localhost:11434")
    chat_model: str = Field(default="llama3.1:8b")
    embedding_model: str = Field(default="nomic-embed-text:latest")
    
    # Authentication settings
    secret_key: str = Field(default="your-secret-key-change-in-production", min_length=16)
    jwt_secret_key: str = Field(default="your-jwt-secret-key-change-in-production", min_length=16)
    jwt_algorithm: str = Field(default="HS256")
    jwt_access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    
    # Admin bootstrap
    admin_username: str = Field(default="admin", min_length=3, max_length=50)
    admin_password: str = Field(default="admin", min_length=4, max_length=100)
    
    # Rate limiting
    rate_limit_requests: int = Field(default=100, ge=1, le=10000)
    rate_limit_window: int = Field(default=60, ge=1, le=3600)  # seconds
    
    @validator('chunk_overlap')
    def validate_chunk_overlap(cls, v, values):
        """Validate that chunk overlap is less than chunk tokens."""
        if 'chunk_tokens' in values and v >= values['chunk_tokens']:
            raise ValueError('chunk_overlap must be less than chunk_tokens')
        return v
    
    @validator('allowed_types')
    def validate_allowed_types(cls, v):
        """Validate that allowed types contains only supported file types."""
        supported_types = {'pdf', 'docx', 'html'}
        types = [t.strip().lower() for t in v.split(',')]
        
        if not types:
            raise ValueError('allowed_types cannot be empty')
        
        invalid_types = set(types) - supported_types
        if invalid_types:
            raise ValueError(f'Unsupported file types: {invalid_types}. Supported types: {supported_types}')
        
        return v
    
    @validator('ollama_base_url')
    def validate_ollama_url(cls, v):
        """Validate Ollama base URL format."""
        if not v.startswith(('http://', 'https://')):
            raise ValueError('ollama_base_url must start with http:// or https://')
        return v
    
    @validator('database_url')
    def validate_database_url(cls, v):
        """Validate database URL format."""
        if not v.startswith('sqlite:///'):
            raise ValueError('Only SQLite databases are supported. URL must start with sqlite:///')
        return v
    
    @property
    def allowed_file_types(self) -> List[str]:
        """Get list of allowed file types."""
        return [t.strip().lower() for t in self.allowed_types.split(",")]
    
    @property
    def max_upload_bytes(self) -> int:
        """Get maximum upload size in bytes."""
        return self.max_upload_mb * 1024 * 1024
    
    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        self.data_dir.mkdir(exist_ok=True)
        self.uploads_dir.mkdir(parents=True, exist_ok=True)
        self.chroma_dir.mkdir(parents=True, exist_ok=True)
    
    def validate_runtime_configuration(self) -> None:
        """
        Perform runtime validation of configuration parameters.
        
        Raises:
            ConfigurationError: If configuration is invalid
        """
        errors = []
        
        # Validate chunk configuration
        if self.chunk_overlap >= self.chunk_tokens:
            errors.append(f"chunk_overlap ({self.chunk_overlap}) must be less than chunk_tokens ({self.chunk_tokens})")
        
        # Validate file types
        try:
            file_types = self.allowed_file_types
            if not file_types:
                errors.append("allowed_types cannot result in empty file type list")
        except Exception as e:
            errors.append(f"Invalid allowed_types configuration: {e}")
        
        # Validate directories can be created
        try:
            self.ensure_directories()
        except Exception as e:
            errors.append(f"Cannot create required directories: {e}")
        
        # Validate numeric ranges
        if self.top_k > 50:  # Reasonable upper limit for retrieval
            errors.append(f"top_k ({self.top_k}) is too high, maximum recommended is 50")
        
        if self.max_concurrent_jobs > 5:  # Reasonable upper limit for local processing
            errors.append(f"max_concurrent_jobs ({self.max_concurrent_jobs}) is too high for local processing, maximum recommended is 5")
        
        # Validate security settings in production
        if not self.debug:
            if self.secret_key == "your-secret-key-change-in-production":
                errors.append("secret_key must be changed from default value in production")
            
            if self.jwt_secret_key == "your-jwt-secret-key-change-in-production":
                errors.append("jwt_secret_key must be changed from default value in production")
            
            if self.admin_password == "admin":
                errors.append("admin_password must be changed from default value in production")
        
        if errors:
            raise ConfigurationError(f"Configuration validation failed: {'; '.join(errors)}")
    
    def get_configuration_summary(self) -> dict:
        """
        Get a summary of current configuration parameters.
        
        Returns:
            Dictionary with configuration summary
        """
        return {
            "document_processing": {
                "chunk_tokens": self.chunk_tokens,
                "chunk_overlap": self.chunk_overlap,
                "top_k": self.top_k,
                "max_upload_mb": self.max_upload_mb,
                "max_docs_per_workspace": self.max_docs_per_workspace,
                "allowed_types": self.allowed_file_types,
                "max_concurrent_jobs": self.max_concurrent_jobs
            },
            "server": {
                "host": self.host,
                "port": self.port,
                "debug": self.debug
            },
            "ollama": {
                "base_url": self.ollama_base_url,
                "chat_model": self.chat_model,
                "embedding_model": self.embedding_model
            },
            "security": {
                "jwt_algorithm": self.jwt_algorithm,
                "jwt_expire_minutes": self.jwt_access_token_expire_minutes,
                "rate_limit_requests": self.rate_limit_requests,
                "rate_limit_window": self.rate_limit_window
            }
        }


def validate_configuration() -> None:
    """
    Validate the global configuration.
    
    Raises:
        ConfigurationError: If configuration is invalid
    """
    try:
        settings.validate_runtime_configuration()
    except ConfigurationError:
        raise
    except Exception as e:
        raise ConfigurationError(f"Unexpected configuration error: {e}")


# Global settings instance
settings = Settings()