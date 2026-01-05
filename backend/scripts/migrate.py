#!/usr/bin/env python3
"""
Database migration system.
Handles database schema changes and data migrations.
"""

import sys
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
import importlib.util

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config.settings import settings
from config.logging import setup_logging, get_logger
from models.base import engine, SessionLocal
from sqlalchemy import text, MetaData, Table, Column, String, DateTime, Integer


class Migration:
    """Base migration class."""
    
    def __init__(self, name: str, version: str):
        self.name = name
        self.version = version
        self.timestamp = datetime.utcnow()
    
    def up(self, session):
        """Apply the migration."""
        raise NotImplementedError("Migration must implement up() method")
    
    def down(self, session):
        """Rollback the migration."""
        raise NotImplementedError("Migration must implement down() method")


class MigrationManager:
    """Manages database migrations."""
    
    def __init__(self):
        self.logger = get_logger(__name__)
        self.migrations_dir = Path(__file__).parent / "migrations"
        self.migrations_dir.mkdir(exist_ok=True)
        
    def ensure_migration_table(self):
        """Ensure the migration tracking table exists."""
        with engine.connect() as conn:
            # Create migration table if it doesn't exist
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version VARCHAR(255) NOT NULL UNIQUE,
                    name VARCHAR(255) NOT NULL,
                    applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            """))
            conn.commit()
    
    def get_applied_migrations(self) -> List[str]:
        """Get list of applied migration versions."""
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version FROM schema_migrations ORDER BY applied_at"))
            return [row[0] for row in result.fetchall()]
    
    def record_migration(self, migration: Migration):
        """Record a migration as applied."""
        session = SessionLocal()
        try:
            session.execute(text("""
                INSERT INTO schema_migrations (version, name, applied_at)
                VALUES (:version, :name, :applied_at)
            """), {
                "version": migration.version,
                "name": migration.name,
                "applied_at": migration.timestamp
            })
            session.commit()
        finally:
            session.close()
    
    def remove_migration_record(self, version: str):
        """Remove a migration record."""
        session = SessionLocal()
        try:
            session.execute(text("DELETE FROM schema_migrations WHERE version = :version"), {"version": version})
            session.commit()
        finally:
            session.close()
    
    def discover_migrations(self) -> List[Migration]:
        """Discover migration files in the migrations directory."""
        migrations = []
        
        for migration_file in sorted(self.migrations_dir.glob("*.py")):
            if migration_file.name.startswith("__"):
                continue
                
            # Load migration module
            spec = importlib.util.spec_from_file_location(migration_file.stem, migration_file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # Get migration class
            if hasattr(module, "Migration"):
                migration_class = getattr(module, "Migration")
                migration = migration_class()
                migrations.append(migration)
        
        return sorted(migrations, key=lambda m: m.version)
    
    def migrate_up(self, target_version: str = None):
        """Apply migrations up to target version."""
        self.ensure_migration_table()
        
        applied_migrations = set(self.get_applied_migrations())
        available_migrations = self.discover_migrations()
        
        for migration in available_migrations:
            if migration.version in applied_migrations:
                continue
                
            if target_version and migration.version > target_version:
                break
            
            self.logger.info(f"Applying migration {migration.version}: {migration.name}")
            
            session = SessionLocal()
            try:
                migration.up(session)
                session.commit()
                self.record_migration(migration)
                self.logger.info(f"Migration {migration.version} applied successfully")
            except Exception as e:
                session.rollback()
                self.logger.error(f"Failed to apply migration {migration.version}: {e}")
                raise
            finally:
                session.close()
    
    def migrate_down(self, target_version: str):
        """Rollback migrations down to target version."""
        self.ensure_migration_table()
        
        applied_migrations = self.get_applied_migrations()
        available_migrations = {m.version: m for m in self.discover_migrations()}
        
        # Rollback migrations in reverse order
        for version in reversed(applied_migrations):
            if version <= target_version:
                break
                
            if version not in available_migrations:
                self.logger.warning(f"Migration {version} not found, skipping rollback")
                continue
            
            migration = available_migrations[version]
            self.logger.info(f"Rolling back migration {migration.version}: {migration.name}")
            
            session = SessionLocal()
            try:
                migration.down(session)
                session.commit()
                self.remove_migration_record(version)
                self.logger.info(f"Migration {migration.version} rolled back successfully")
            except Exception as e:
                session.rollback()
                self.logger.error(f"Failed to rollback migration {migration.version}: {e}")
                raise
            finally:
                session.close()
    
    def status(self):
        """Show migration status."""
        self.ensure_migration_table()
        
        applied_migrations = set(self.get_applied_migrations())
        available_migrations = self.discover_migrations()
        
        print("Migration Status:")
        print("================")
        
        for migration in available_migrations:
            status = "APPLIED" if migration.version in applied_migrations else "PENDING"
            print(f"{migration.version}: {migration.name} [{status}]")
        
        if not available_migrations:
            print("No migrations found")


def main():
    """Main migration command."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Database migration tool")
    parser.add_argument("command", choices=["up", "down", "status"], help="Migration command")
    parser.add_argument("--target", "-t", help="Target migration version")
    
    args = parser.parse_args()
    
    setup_logging(level="INFO")
    
    manager = MigrationManager()
    
    if args.command == "up":
        manager.migrate_up(args.target)
    elif args.command == "down":
        if not args.target:
            print("Target version required for rollback")
            return 1
        manager.migrate_down(args.target)
    elif args.command == "status":
        manager.status()
    
    return 0


if __name__ == "__main__":
    sys.exit(main())