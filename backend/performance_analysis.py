#!/usr/bin/env python3
"""
Simple performance analysis for KnowledgeOps in a Box.
"""

import sqlite3
import os
from pathlib import Path


def analyze_database_performance():
    """Analyze database performance and provide recommendations."""
    
    # Check if database exists
    db_path = "./data/app.db"
    if not os.path.exists(db_path):
        print("Database not found at ./data/app.db")
        print("Run the application first to create the database.")
        return
    
    print("KnowledgeOps in a Box - Performance Analysis")
    print("=" * 50)
    
    # Connect to database
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Get database size
    db_size = os.path.getsize(db_path)
    print(f"Database size: {db_size / 1024 / 1024:.2f} MB")
    print()
    
    # Analyze tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = [row[0] for row in cursor.fetchall()]
    
    print("Table Analysis:")
    print("-" * 20)
    
    total_rows = 0
    for table in tables:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        row_count = cursor.fetchone()[0]
        total_rows += row_count
        print(f"{table:20} {row_count:>8} rows")
    
    print(f"{'Total':20} {total_rows:>8} rows")
    print()
    
    # Check indexes
    print("Index Analysis:")
    print("-" * 20)
    
    index_recommendations = []
    
    for table in tables:
        cursor.execute(f"PRAGMA index_list({table})")
        indexes = cursor.fetchall()
        
        if len(indexes) == 0:
            cursor.execute(f"SELECT COUNT(*) FROM {table}")
            row_count = cursor.fetchone()[0]
            if row_count > 1000:
                index_recommendations.append(f"Consider adding indexes to {table} (has {row_count} rows)")
        
        print(f"{table:20} {len(indexes):>3} indexes")
    
    print()
    
    # Performance recommendations
    print("Performance Recommendations:")
    print("-" * 30)
    
    if total_rows < 1000:
        print("✓ Database size is small - performance should be good")
    elif total_rows < 10000:
        print("• Database is moderate size - monitor query performance")
    else:
        print("• Database is large - consider optimization strategies")
    
    if index_recommendations:
        for rec in index_recommendations:
            print(f"• {rec}")
    else:
        print("✓ Index coverage appears adequate")
    
    # Check file storage
    uploads_dir = Path("./data/uploads")
    if uploads_dir.exists():
        file_count = len(list(uploads_dir.rglob("*")))
        total_file_size = sum(f.stat().st_size for f in uploads_dir.rglob("*") if f.is_file())
        
        print(f"• File storage: {file_count} files, {total_file_size / 1024 / 1024:.2f} MB")
        
        if total_file_size > 1024 * 1024 * 1024:  # 1GB
            print("• Consider implementing file cleanup policies")
    
    # Check ChromaDB storage
    chroma_dir = Path("./data/chroma")
    if chroma_dir.exists():
        chroma_files = list(chroma_dir.rglob("*"))
        if chroma_files:
            chroma_size = sum(f.stat().st_size for f in chroma_files if f.is_file())
            print(f"• ChromaDB storage: {chroma_size / 1024 / 1024:.2f} MB")
    
    print()
    print("Optimization Tips:")
    print("-" * 20)
    print("1. Monitor database growth and add indexes for frequently queried columns")
    print("2. Implement data archiving for old documents and chat sessions")
    print("3. Use VACUUM command periodically to reclaim space")
    print("4. Monitor file storage growth and implement cleanup policies")
    print("5. Consider partitioning large tables if they exceed 100k rows")
    
    conn.close()


def check_system_resources():
    """Check system resource usage."""
    print("\nSystem Resource Check:")
    print("-" * 25)
    
    # Check disk space
    try:
        import shutil
        total, used, free = shutil.disk_usage("./data")
        print(f"Disk space - Total: {total // (1024**3)} GB, "
              f"Used: {used // (1024**3)} GB, "
              f"Free: {free // (1024**3)} GB")
        
        if free < 1024**3:  # Less than 1GB free
            print("⚠️  Warning: Low disk space available")
    except:
        print("Could not check disk space")
    
    # Memory recommendations
    print("\nMemory Recommendations:")
    print("• Ensure at least 2GB RAM available for optimal performance")
    print("• Monitor memory usage during large document processing")
    print("• Consider increasing swap space if processing very large files")


if __name__ == "__main__":
    try:
        analyze_database_performance()
        check_system_resources()
    except Exception as e:
        print(f"Error during analysis: {e}")