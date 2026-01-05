"""
Initial database schema migration.
Creates all the base tables for the KnowledgeOps system.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models.base import Base, engine


class Migration:
    """Initial schema migration."""
    
    def __init__(self):
        self.name = "Initial schema"
        self.version = "001"
    
    def up(self, session):
        """Create all tables."""
        # This will create all tables defined in the models
        Base.metadata.create_all(bind=engine)
    
    def down(self, session):
        """Drop all tables."""
        # This will drop all tables (use with caution!)
        Base.metadata.drop_all(bind=engine)