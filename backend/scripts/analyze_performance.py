#!/usr/bin/env python3
"""
Performance analysis and optimization script for KnowledgeOps in a Box.

Analyzes database queries, identifies bottlenecks, and provides optimization recommendations.
"""

import asyncio
import time
import sqlite3
from pathlib import Path
from typing import Dict, List, Any
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from src.config.settings import settings
from src.models.base import Base


class PerformanceAnalyzer:
    """Analyze and optimize system performance."""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or settings.database_url.replace("sqlite:///", "")
        self.engine = create_engine(f"sqlite:///{self.db_path}")
        self.Session = sessionmaker(bind=self.engine)
    
    def analyze_database_schema(self) -> Dict[str, Any]:
        """Analyze database schema for optimization opportunities."""
        analysis = {
            "tables": {},
            "indexes": {},
            "recommendations": []
        }
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Get all tables
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            for table in tables:
                # Get table info
                cursor.execute(f"PRAGMA table_info({table})")
                columns = cursor.fetchall()
                
                # Get row count
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                row_count = cursor.fetchone()[0]
                
                analysis["tables"][table] = {
                    "columns": len(columns),
                    "row_count": row_count,
                    "column_details": columns
                }
                
                # Check for indexes
                cursor.execute(f"PRAGMA index_list({table})")
                indexes = cursor.fetchall()
                analysis["indexes"][table] = indexes
        
        # Generate recommendations
        self._generate_schema_recommendations(analysis)
        
        return analysis
    
    def _generate_schema_recommendations(self, analysis: Dict[str, Any]):
        """Generate optimization recommendations based on schema analysis."""
        recommendations = []
        
        # Check for missing indexes on foreign keys
        for table, info in analysis["tables"].items():
            if info["row_count"] > 1000:  # Only for tables with significant data
                for column in info["column_details"]:
                    col_name = column[1]
                    if col_name.endswith("_id") and col_name != "id":
                        # Check if index exists
                        has_index = any(
                            col_name in str(idx) for idx in analysis["indexes"].get(table, [])
                        )
                        if not has_index:
                            recommendations.append(
                                f"Consider adding index on {table}.{col_name} for better join performance"
                            )
        
        # Check for large tables without proper indexing
        for table, info in analysis["tables"].items():
            if info["row_count"] > 10000 and len(analysis["indexes"].get(table, [])) < 2:
                recommendations.append(
                    f"Table {table} has {info['row_count']} rows but few indexes - consider adding more"
                )
        
        analysis["recommendations"] = recommendations
    
    def analyze_query_performance(self) -> Dict[str, Any]:
        """Analyze common query patterns for performance issues."""
        performance_data = {
            "slow_queries": [],
            "query_patterns": {},
            "recommendations": []
        }
        
        with self.Session() as session:
            # Test common query patterns
            queries_to_test = [
                ("workspace_list", "SELECT * FROM workspaces WHERE user_id = ?"),
                ("document_list", "SELECT * FROM documents WHERE workspace_id = ?"),
                ("chunk_search", "SELECT * FROM document_chunks WHERE workspace_id = ? LIMIT 10"),
                ("chat_sessions", "SELECT * FROM chat_sessions WHERE workspace_id = ?"),
                ("chat_messages", "SELECT * FROM chat_messages WHERE session_id = ?"),
                ("job_status", "SELECT * FROM processing_jobs WHERE status = ?"),
                ("progress_tracking", "SELECT * FROM progress_tracking WHERE job_id = ?")
            ]
            
            for query_name, query_sql in queries_to_test:
                # Measure query execution time
                start_time = time.time()
                
                try:
                    # Use EXPLAIN QUERY PLAN to analyze query
                    explain_sql = f"EXPLAIN QUERY PLAN {query_sql}"
                    result = session.execute(text(explain_sql), {"param": "test_value"})
                    query_plan = result.fetchall()
                    
                    execution_time = time.time() - start_time
                    
                    performance_data["query_patterns"][query_name] = {
                        "execution_time": execution_time,
                        "query_plan": [str(row) for row in query_plan],
                        "uses_index": any("USING INDEX" in str(row) for row in query_plan)
                    }
                    
                    # Flag slow queries
                    if execution_time > 0.1:  # 100ms threshold
                        performance_data["slow_queries"].append({
                            "query": query_name,
                            "time": execution_time,
                            "sql": query_sql
                        })
                
                except Exception as e:
                    performance_data["query_patterns"][query_name] = {
                        "error": str(e)
                    }
        
        # Generate query optimization recommendations
        self._generate_query_recommendations(performance_data)
        
        return performance_data
    
    def _generate_query_recommendations(self, performance_data: Dict[str, Any]):
        """Generate query optimization recommendations."""
        recommendations = []
        
        # Check for queries not using indexes
        for query_name, data in performance_data["query_patterns"].items():
            if isinstance(data, dict) and not data.get("uses_index", True):
                recommendations.append(
                    f"Query '{query_name}' is not using indexes - consider adding appropriate indexes"
                )
        
        # Check for slow queries
        if performance_data["slow_queries"]:
            recommendations.append(
                f"Found {len(performance_data['slow_queries'])} slow queries - review and optimize"
            )
        
        performance_data["recommendations"] = recommendations
    
    def analyze_storage_usage(self) -> Dict[str, Any]:
        """Analyze storage usage and efficiency."""
        storage_analysis = {
            "database_size": 0,
            "table_sizes": {},
            "file_storage": {},
            "recommendations": []
        }
        
        # Database size
        if Path(self.db_path).exists():
            storage_analysis["database_size"] = Path(self.db_path).stat().st_size
        
        # Table sizes (approximate)
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table}")
                row_count = cursor.fetchone()[0]
                
                # Estimate size (rough calculation)
                cursor.execute(f"PRAGMA table_info({table})")
                columns = cursor.fetchall()
                estimated_row_size = len(columns) * 50  # Rough estimate
                estimated_table_size = row_count * estimated_row_size
                
                storage_analysis["table_sizes"][table] = {
                    "row_count": row_count,
                    "estimated_size": estimated_table_size
                }
        
        # File storage analysis
        uploads_dir = Path(settings.uploads_dir)
        if uploads_dir.exists():
            total_file_size = sum(f.stat().st_size for f in uploads_dir.rglob("*") if f.is_file())
            file_count = len(list(uploads_dir.rglob("*")))
            
            storage_analysis["file_storage"] = {
                "total_size": total_file_size,
                "file_count": file_count,
                "average_file_size": total_file_size / file_count if file_count > 0 else 0
            }
        
        # ChromaDB storage
        chroma_dir = Path(settings.chroma_dir)
        if chroma_dir.exists():
            chroma_size = sum(f.stat().st_size for f in chroma_dir.rglob("*") if f.is_file())
            storage_analysis["chroma_size"] = chroma_size
        
        # Generate storage recommendations
        self._generate_storage_recommendations(storage_analysis)
        
        return storage_analysis
    
    def _generate_storage_recommendations(self, storage_analysis: Dict[str, Any]):
        """Generate storage optimization recommendations."""
        recommendations = []
        
        # Check database size
        db_size_mb = storage_analysis["database_size"] / (1024 * 1024)
        if db_size_mb > 100:  # 100MB threshold
            recommendations.append(
                f"Database size is {db_size_mb:.1f}MB - consider archiving old data"
            )
        
        # Check for large tables
        for table, info in storage_analysis["table_sizes"].items():
            if info["row_count"] > 100000:
                recommendations.append(
                    f"Table {table} has {info['row_count']} rows - consider partitioning or cleanup"
                )
        
        # Check file storage
        file_storage = storage_analysis.get("file_storage", {})
        if file_storage.get("total_size", 0) > 1024 * 1024 * 1024:  # 1GB
            recommendations.append(
                "File storage exceeds 1GB - consider implementing file cleanup policies"
            )
        
        storage_analysis["recommendations"] = recommendations
    
    def generate_optimization_report(self) -> str:
        """Generate comprehensive optimization report."""
        print("Analyzing database schema...")
        schema_analysis = self.analyze_database_schema()
        
        print("Analyzing query performance...")
        query_analysis = self.analyze_query_performance()
        
        print("Analyzing storage usage...")
        storage_analysis = self.analyze_storage_usage()
        
        # Generate report
        report = []
        report.append("=" * 60)
        report.append("KNOWLEDGEOPS IN A BOX - PERFORMANCE ANALYSIS REPORT")
        report.append("=" * 60)
        report.append("")
        
        # Database Schema Section
        report.append("DATABASE SCHEMA ANALYSIS")
        report.append("-" * 30)
        report.append(f"Total tables: {len(schema_analysis['tables'])}")
        
        for table, info in schema_analysis["tables"].items():
            report.append(f"  {table}: {info['row_count']} rows, {info['columns']} columns")
        
        report.append("")
        report.append("Schema Recommendations:")
        for rec in schema_analysis["recommendations"]:
            report.append(f"  • {rec}")
        
        report.append("")
        
        # Query Performance Section
        report.append("QUERY PERFORMANCE ANALYSIS")
        report.append("-" * 30)
        
        if query_analysis["slow_queries"]:
            report.append("Slow Queries Found:")
            for query in query_analysis["slow_queries"]:
                report.append(f"  • {query['query']}: {query['time']:.3f}s")
        else:
            report.append("No slow queries detected")
        
        report.append("")
        report.append("Query Performance Recommendations:")
        for rec in query_analysis["recommendations"]:
            report.append(f"  • {rec}")
        
        report.append("")
        
        # Storage Analysis Section
        report.append("STORAGE USAGE ANALYSIS")
        report.append("-" * 30)
        
        db_size_mb = storage_analysis["database_size"] / (1024 * 1024)
        report.append(f"Database size: {db_size_mb:.1f} MB")
        
        file_storage = storage_analysis.get("file_storage", {})
        if file_storage:
            file_size_mb = file_storage["total_size"] / (1024 * 1024)
            report.append(f"File storage: {file_size_mb:.1f} MB ({file_storage['file_count']} files)")
        
        if "chroma_size" in storage_analysis:
            chroma_size_mb = storage_analysis["chroma_size"] / (1024 * 1024)
            report.append(f"ChromaDB storage: {chroma_size_mb:.1f} MB")
        
        report.append("")
        report.append("Storage Recommendations:")
        for rec in storage_analysis["recommendations"]:
            report.append(f"  • {rec}")
        
        report.append("")
        
        # Overall Recommendations
        report.append("OVERALL OPTIMIZATION RECOMMENDATIONS")
        report.append("-" * 40)
        
        all_recommendations = (
            schema_analysis["recommendations"] +
            query_analysis["recommendations"] +
            storage_analysis["recommendations"]
        )
        
        if all_recommendations:
            for i, rec in enumerate(all_recommendations, 1):
                report.append(f"{i}. {rec}")
        else:
            report.append("System appears to be well optimized!")
        
        report.append("")
        report.append("=" * 60)
        
        return "\n".join(report)


def main():
    """Run performance analysis."""
    analyzer = PerformanceAnalyzer()
    
    try:
        report = analyzer.generate_optimization_report()
        print(report)
        
        # Save report to file
        report_path = Path("performance_analysis_report.txt")
        with open(report_path, "w") as f:
            f.write(report)
        
        print(f"\nReport saved to: {report_path}")
        
    except Exception as e:
        print(f"Error during analysis: {e}")
        return 1
    
    return 0


if __name__ == "__main__":
    exit(main())