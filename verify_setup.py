#!/usr/bin/env python3
"""
Setup verification script for KnowledgeOps in a Box.
Verifies that all components are properly configured and working.
"""

import sys
import os
import subprocess
import requests
import time
from pathlib import Path

def check_python_dependencies():
    """Check that all Python dependencies are installed."""
    print("✓ Checking Python dependencies...")
    try:
        import fastapi
        import uvicorn
        import sqlalchemy
        import pydantic
        import chromadb
        import ollama
        print("  ✓ All Python dependencies are installed")
        return True
    except ImportError as e:
        print(f"  ✗ Missing Python dependency: {e}")
        return False

def check_project_structure():
    """Check that all required directories and files exist."""
    print("✓ Checking project structure...")
    
    required_paths = [
        "backend/src/config/settings.py",
        "backend/src/models/base.py",
        "backend/main.py",
        "backend/requirements.txt",
        "frontend/package.json",
        "frontend/src/pages/index.tsx",
        "frontend/src/types/index.ts",
        "data/app.db",
        "README.md",
        "docker-compose.yml"
    ]
    
    missing_paths = []
    for path in required_paths:
        if not Path(path).exists():
            missing_paths.append(path)
    
    if missing_paths:
        print(f"  ✗ Missing files/directories: {missing_paths}")
        return False
    else:
        print("  ✓ All required files and directories exist")
        return True

def check_database():
    """Check that database is initialized and accessible."""
    print("✓ Checking database...")
    try:
        # Add backend src to path
        sys.path.insert(0, str(Path("backend/src")))
        
        from config.settings import settings
        from models.base import engine
        from sqlalchemy import text
        
        # Test database connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.fetchone()[0] == 1
        
        print("  ✓ Database is accessible")
        return True
    except Exception as e:
        print(f"  ✗ Database error: {e}")
        return False

def check_configuration():
    """Check that configuration is properly loaded."""
    print("✓ Checking configuration...")
    try:
        # Add backend src to path
        sys.path.insert(0, str(Path("backend/src")))
        
        from config.settings import settings
        
        # Check key configuration values
        assert settings.app_name == "KnowledgeOps in a Box"
        assert settings.chunk_tokens == 700
        assert settings.chunk_overlap == 120
        assert settings.top_k == 8
        assert settings.max_upload_mb == 200
        assert settings.max_docs_per_workspace == 500
        assert "pdf" in settings.allowed_file_types
        
        print("  ✓ Configuration is properly loaded")
        return True
    except Exception as e:
        print(f"  ✗ Configuration error: {e}")
        return False

def check_backend_startup():
    """Check that backend can start up."""
    print("✓ Checking backend startup...")
    try:
        # Start backend process
        process = subprocess.Popen(
            [sys.executable, "backend/main.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Wait a moment for startup
        time.sleep(3)
        
        # Check if process is still running
        if process.poll() is None:
            # Try to connect to health endpoint
            try:
                response = requests.get("http://localhost:8000/health", timeout=5)
                if response.status_code == 200:
                    print("  ✓ Backend starts successfully and responds to requests")
                    process.terminate()
                    process.wait()
                    return True
                else:
                    print(f"  ✗ Backend health check failed: {response.status_code}")
                    process.terminate()
                    process.wait()
                    return False
            except requests.exceptions.RequestException as e:
                print(f"  ✗ Cannot connect to backend: {e}")
                process.terminate()
                process.wait()
                return False
        else:
            stdout, stderr = process.communicate()
            print(f"  ✗ Backend failed to start: {stderr.decode()}")
            return False
            
    except Exception as e:
        print(f"  ✗ Backend startup error: {e}")
        return False

def check_frontend_build():
    """Check that frontend can build."""
    print("✓ Checking frontend build...")
    try:
        result = subprocess.run(
            ["npm", "run", "build"],
            cwd="frontend",
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            print("  ✓ Frontend builds successfully")
            return True
        else:
            print(f"  ✗ Frontend build failed: {result.stderr}")
            return False
            
    except subprocess.TimeoutExpired:
        print("  ✗ Frontend build timed out")
        return False
    except Exception as e:
        print(f"  ✗ Frontend build error: {e}")
        return False

def main():
    """Run all verification checks."""
    print("🚀 KnowledgeOps in a Box Setup Verification")
    print("=" * 50)
    
    checks = [
        check_python_dependencies,
        check_project_structure,
        check_database,
        check_configuration,
        check_backend_startup,
        check_frontend_build
    ]
    
    passed = 0
    total = len(checks)
    
    for check in checks:
        if check():
            passed += 1
        print()
    
    print("=" * 50)
    print(f"Results: {passed}/{total} checks passed")
    
    if passed == total:
        print("🎉 All checks passed! Your KnowledgeOps in a Box setup is ready.")
        print("\nNext steps:")
        print("1. Start Ollama: ollama serve")
        print("2. Pull models: ollama pull llama3.1:8b && ollama pull nomic-embed-text")
        print("3. Start backend: cd backend && uvicorn main:app --reload")
        print("4. Start frontend: cd frontend && npm run dev")
        print("5. Visit: http://localhost:3000")
        return True
    else:
        print("❌ Some checks failed. Please review the errors above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)