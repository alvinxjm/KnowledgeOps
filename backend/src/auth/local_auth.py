"""
Local SQLite-based authentication provider.
"""

import uuid
import sys
from pathlib import Path
from typing import Optional
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from auth.auth_provider import AuthProvider
from models.user import User
from models.base import get_db


class LocalAuthProvider(AuthProvider):
    """SQLite-based authentication provider with password hashing."""
    
    def __init__(self):
        """Initialize the local auth provider with password hashing context."""
        # Use bcrypt for password hashing
        self.pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    def _hash_password(self, password: str) -> str:
        """Hash a plain text password."""
        # Bcrypt has a 72-byte limit, truncate if necessary
        if len(password.encode('utf-8')) > 72:
            password = password.encode('utf-8')[:72].decode('utf-8', errors='ignore')
        return self.pwd_context.hash(password)
    
    def _verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """Verify a plain text password against a hash."""
        # Check if this is a legacy SHA-256 hash (64 characters)
        if len(hashed_password) == 64 and all(c in '0123456789abcdef' for c in hashed_password):
            # Legacy SHA-256 hash from init_db.py
            import hashlib
            return hashlib.sha256(plain_password.encode('utf-8')).hexdigest() == hashed_password
        
        # Modern bcrypt hash
        # Apply same truncation as during hashing
        if len(plain_password.encode('utf-8')) > 72:
            plain_password = plain_password.encode('utf-8')[:72].decode('utf-8', errors='ignore')
        return self.pwd_context.verify(plain_password, hashed_password)
    
    async def authenticate(self, username: str, password: str) -> Optional[User]:
        """
        Authenticate a user with username and password.
        
        Args:
            username: The username to authenticate
            password: The plain text password
            
        Returns:
            User object if authentication successful, None otherwise
        """
        db = next(get_db())
        try:
            # Find user by username
            user = db.query(User).filter(User.username == username).first()
            if not user:
                return None
            
            # Verify password
            if not self._verify_password(password, user.password_hash):
                return None
            
            return user
        finally:
            db.close()
    
    async def get_user(self, user_id: str) -> Optional[User]:
        """
        Get a user by their ID.
        
        Args:
            user_id: The user ID to look up
            
        Returns:
            User object if found, None otherwise
        """
        db = next(get_db())
        try:
            return db.query(User).filter(User.id == user_id).first()
        finally:
            db.close()
    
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
        if not username or not username.strip():
            raise ValueError("Username cannot be empty")
        
        if not password or len(password) < 6:
            raise ValueError("Password must be at least 6 characters long")
        
        db = next(get_db())
        try:
            # Check if username already exists
            existing_user = db.query(User).filter(User.username == username).first()
            if existing_user:
                raise ValueError(f"Username '{username}' already exists")
            
            # Create new user
            user = User(
                id=str(uuid.uuid4()),
                username=username.strip(),
                password_hash=self._hash_password(password),
                is_admin=is_admin
            )
            
            db.add(user)
            db.commit()
            db.refresh(user)
            
            return user
        except IntegrityError:
            db.rollback()
            raise ValueError(f"Username '{username}' already exists")
        finally:
            db.close()
    
    async def update_password(self, user_id: str, new_password: str) -> bool:
        """
        Update a user's password.
        
        Args:
            user_id: The user ID to update
            new_password: The new plain text password
            
        Returns:
            True if password was updated successfully, False otherwise
        """
        if not new_password or len(new_password) < 6:
            return False
        
        db = next(get_db())
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False
            
            user.password_hash = self._hash_password(new_password)
            db.commit()
            
            return True
        except Exception:
            db.rollback()
            return False
        finally:
            db.close()
    
    async def delete_user(self, user_id: str) -> bool:
        """
        Delete a user.
        
        Args:
            user_id: The user ID to delete
            
        Returns:
            True if user was deleted successfully, False otherwise
        """
        db = next(get_db())
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                return False
            
            db.delete(user)
            db.commit()
            
            return True
        except Exception:
            db.rollback()
            return False
        finally:
            db.close()