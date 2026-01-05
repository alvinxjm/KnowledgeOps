"""
Abstract AuthProvider interface for pluggable authentication.
"""

from abc import ABC, abstractmethod
from typing import Optional

# Use absolute import when running as module
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from models.user import User


class AuthProvider(ABC):
    """Abstract base class for authentication providers."""
    
    @abstractmethod
    async def authenticate(self, username: str, password: str) -> Optional[User]:
        """
        Authenticate a user with username and password.
        
        Args:
            username: The username to authenticate
            password: The plain text password
            
        Returns:
            User object if authentication successful, None otherwise
        """
        pass
    
    @abstractmethod
    async def get_user(self, user_id: str) -> Optional[User]:
        """
        Get a user by their ID.
        
        Args:
            user_id: The user ID to look up
            
        Returns:
            User object if found, None otherwise
        """
        pass
    
    @abstractmethod
    async def create_user(self, username: str, password: str, is_admin: bool = False) -> User:
        """
        Create a new user.
        
        Args:
            username: The username for the new user
            password: The plain text password
            is_admin: Whether the user should have admin privileges
            
        Returns:
            The created User object
            
        Raises:
            ValueError: If username already exists or validation fails
        """
        pass
    
    @abstractmethod
    async def update_password(self, user_id: str, new_password: str) -> bool:
        """
        Update a user's password.
        
        Args:
            user_id: The user ID to update
            new_password: The new plain text password
            
        Returns:
            True if password was updated successfully, False otherwise
        """
        pass
    
    @abstractmethod
    async def delete_user(self, user_id: str) -> bool:
        """
        Delete a user.
        
        Args:
            user_id: The user ID to delete
            
        Returns:
            True if user was deleted successfully, False otherwise
        """
        pass