"""
JWT token handling for authentication.
"""

import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings


class JWTHandler:
    """Handles JWT token creation and validation."""
    
    def __init__(self):
        """Initialize JWT handler with settings."""
        self.secret_key = settings.jwt_secret_key
        self.algorithm = settings.jwt_algorithm
        self.access_token_expire_minutes = settings.jwt_access_token_expire_minutes
    
    def create_access_token(self, user_id: str, username: str) -> str:
        """
        Create a JWT access token for a user.
        
        Args:
            user_id: The user's ID
            username: The user's username
            
        Returns:
            JWT token string
        """
        expire = datetime.utcnow() + timedelta(minutes=self.access_token_expire_minutes)
        
        payload = {
            "sub": user_id,  # Subject (user ID)
            "username": username,
            "exp": expire,   # Expiration time
            "iat": datetime.utcnow(),  # Issued at
            "type": "access"
        }
        
        return jwt.encode(payload, self.secret_key, algorithm=self.algorithm)
    
    def verify_token(self, token: str) -> Optional[dict]:
        """
        Verify and decode a JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Token payload if valid, None otherwise
        """
        try:
            payload = jwt.decode(token, self.secret_key, algorithms=[self.algorithm])
            
            # Check if token is expired
            exp = payload.get("exp")
            if exp and datetime.utcnow() > datetime.fromtimestamp(exp):
                return None
            
            # Check token type
            if payload.get("type") != "access":
                return None
            
            return payload
        except JWTError:
            return None
    
    def get_user_id_from_token(self, token: str) -> Optional[str]:
        """
        Extract user ID from a JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            User ID if token is valid, None otherwise
        """
        payload = self.verify_token(token)
        if payload:
            return payload.get("sub")
        return None
    
    def get_username_from_token(self, token: str) -> Optional[str]:
        """
        Extract username from a JWT token.
        
        Args:
            token: JWT token string
            
        Returns:
            Username if token is valid, None otherwise
        """
        payload = self.verify_token(token)
        if payload:
            return payload.get("username")
        return None