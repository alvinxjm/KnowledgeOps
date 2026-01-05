#!/usr/bin/env python3
"""
Admin user creation script.
Allows manual creation of admin users.
"""

import sys
import argparse
from pathlib import Path
from uuid import uuid4
from datetime import datetime
from getpass import getpass

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config.settings import settings
from config.logging import setup_logging, get_logger
from models.base import SessionLocal
from models import User
from passlib.context import CryptContext


# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    # Ensure password is not too long for bcrypt (max 72 bytes)
    if len(password.encode('utf-8')) > 72:
        password = password[:72]
    return pwd_context.hash(password)


def create_admin_user(username: str, password: str) -> bool:
    """
    Create an admin user.
    
    Args:
        username: Admin username
        password: Admin password
        
    Returns:
        bool: True if admin user was created, False if already exists
    """
    logger = get_logger(__name__)
    
    session = SessionLocal()
    try:
        # Check if user already exists
        existing_user = session.query(User).filter(User.username == username).first()
        
        if existing_user:
            if existing_user.is_admin:
                logger.error(f"Admin user '{username}' already exists")
                return False
            else:
                # Promote existing user to admin
                existing_user.is_admin = True
                session.commit()
                logger.info(f"User '{username}' promoted to admin")
                return True
        
        # Create new admin user
        admin_user = User(
            id=str(uuid4()),
            username=username,
            password_hash=hash_password(password),
            is_admin=True,
            created_at=datetime.utcnow()
        )
        
        session.add(admin_user)
        session.commit()
        
        logger.info(f"Admin user '{username}' created successfully")
        return True
        
    except Exception as e:
        logger.error(f"Failed to create admin user: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def main():
    """Create admin user via command line."""
    parser = argparse.ArgumentParser(description="Create admin user")
    parser.add_argument("--username", "-u", help="Admin username")
    parser.add_argument("--password", "-p", help="Admin password (will prompt if not provided)")
    parser.add_argument("--interactive", "-i", action="store_true", help="Interactive mode")
    
    args = parser.parse_args()
    
    setup_logging(level="INFO")
    logger = get_logger(__name__)
    
    # Interactive mode or missing arguments
    if args.interactive or not args.username:
        print("Creating admin user...")
        username = input("Enter admin username: ").strip()
        if not username:
            logger.error("Username cannot be empty")
            return 1
    else:
        username = args.username
    
    # Get password
    if args.password:
        password = args.password
    else:
        password = getpass("Enter admin password: ")
        confirm_password = getpass("Confirm admin password: ")
        
        if password != confirm_password:
            logger.error("Passwords do not match")
            return 1
    
    if not password:
        logger.error("Password cannot be empty")
        return 1
    
    # Validate password strength
    if len(password) < 8:
        logger.error("Password must be at least 8 characters long")
        return 1
    
    try:
        success = create_admin_user(username, password)
        if success:
            print(f"Admin user '{username}' created successfully!")
            return 0
        else:
            print(f"Failed to create admin user '{username}'")
            return 1
    except Exception as e:
        logger.error(f"Error creating admin user: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())