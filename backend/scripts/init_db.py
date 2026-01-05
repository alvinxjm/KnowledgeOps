#!/usr/bin/env python3
"""
Database initialization script.
Creates all tables and sets up initial data.
"""

import sys
import os
from pathlib import Path
from uuid import uuid4
from datetime import datetime
import hashlib

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config.settings import settings
from config.logging import setup_logging, get_logger
from models.base import create_tables, engine, SessionLocal
from models import User


def hash_password(password: str) -> str:
    """Hash a password using SHA-256 (simple approach for development)."""
    # For production, this should use bcrypt or similar
    # But for now, let's use a simple hash to avoid bcrypt issues
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def create_admin_user(session, username: str, password: str) -> bool:
    """
    Create an admin user if it doesn't exist.
    
    Args:
        session: Database session
        username: Admin username
        password: Admin password
        
    Returns:
        bool: True if admin user was created, False if already exists
    """
    logger = get_logger(__name__)
    
    # Check if admin user already exists
    existing_admin = session.query(User).filter(
        User.username == username,
        User.is_admin == True
    ).first()
    
    if existing_admin:
        logger.info(f"Admin user '{username}' already exists")
        return False
    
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


def bootstrap_admin_user():
    """
    Bootstrap admin user from environment variables.
    
    This implements Requirement 1.5: admin bootstrap mechanism via environment variable.
    """
    logger = get_logger(__name__)
    
    # Get admin credentials from environment/settings
    admin_username = settings.admin_username
    admin_password = settings.admin_password
    
    logger.info(f"Admin username: {admin_username}")
    logger.info(f"Admin password length: {len(admin_password) if admin_password else 0}")
    
    if not admin_username or not admin_password:
        logger.warning("Admin username or password not configured. Skipping admin bootstrap.")
        logger.warning("Set ADMIN_USERNAME and ADMIN_PASSWORD environment variables to create admin user.")
        return
    
    # Create database session
    session = SessionLocal()
    try:
        created = create_admin_user(session, admin_username, admin_password)
        if created:
            logger.info("Admin bootstrap completed successfully")
        else:
            logger.info("Admin bootstrap skipped - admin user already exists")
    except Exception as e:
        logger.error(f"Failed to bootstrap admin user: {e}")
        session.rollback()
        raise
    finally:
        session.close()


def check_database_exists() -> bool:
    """Check if database file exists (for SQLite)."""
    if "sqlite" in settings.database_url:
        # Extract database path from URL
        db_path = settings.database_url.replace("sqlite:///", "")
        return Path(db_path).exists()
    return True  # For other databases, assume they exist


def main():
    """Initialize the database."""
    setup_logging(level="INFO")
    logger = get_logger(__name__)
    
    logger.info("Starting database initialization...")
    
    # Ensure directories exist
    settings.ensure_directories()
    
    # Check if this is first-time setup
    is_first_time = not check_database_exists()
    
    # Create all tables
    logger.info("Creating database tables...")
    create_tables()
    logger.info("Database tables created successfully")
    
    # Bootstrap admin user on first-time setup
    if is_first_time:
        logger.info("First-time setup detected. Bootstrapping admin user...")
        bootstrap_admin_user()
    else:
        logger.info("Database already exists. Skipping admin bootstrap.")
        logger.info("To create admin user manually, use the create_admin.py script.")
    
    logger.info(f"Database initialized at: {settings.database_url}")
    logger.info("Database initialization complete!")


if __name__ == "__main__":
    main()