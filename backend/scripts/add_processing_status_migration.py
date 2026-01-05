#!/usr/bin/env python3
"""
Migration script to add processing_status column to documents table.
"""

import sys
from pathlib import Path
from sqlalchemy import text

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from models.base import SessionLocal, engine
from config.logging import get_logger

logger = get_logger(__name__)


def run_migration():
    """Add processing_status column to documents table."""
    db = SessionLocal()
    
    try:
        # Check if column already exists
        result = db.execute(text("PRAGMA table_info(documents)"))
        columns = [row[1] for row in result.fetchall()]
        
        if 'processing_status' not in columns:
            logger.info("Adding processing_status column to documents table...")
            
            # Add the column with default value
            db.execute(text("""
                ALTER TABLE documents 
                ADD COLUMN processing_status VARCHAR DEFAULT 'PROCESSING' NOT NULL
            """))
            
            # Update existing documents to COMPLETED status (assume they were processed)
            db.execute(text("""
                UPDATE documents 
                SET processing_status = 'COMPLETED' 
                WHERE processing_status = 'PROCESSING'
            """))
            
            # Create index on processing_status
            db.execute(text("""
                CREATE INDEX IF NOT EXISTS ix_documents_processing_status 
                ON documents (processing_status)
            """))
            
            db.commit()
            logger.info("Successfully added processing_status column and updated existing documents")
        else:
            logger.info("processing_status column already exists, skipping migration")
            
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    run_migration()