#!/usr/bin/env python3
"""
Test runner script to properly run property-based tests with correct import paths.
This script sets up the Python path to allow relative imports to work correctly.
"""

import sys
import os
from pathlib import Path

# Add the backend directory to Python path
backend_dir = Path(__file__).parent
sys.path.insert(0, str(backend_dir))

# Set up the src directory as a package
src_dir = backend_dir / "src"
sys.path.insert(0, str(src_dir))

# Import and run pytest
import pytest

if __name__ == "__main__":
    # Run specific property tests
    test_args = [
        "tests/property/test_job_failure_state_recording.py::test_job_failure_state_recording",
        "tests/property/test_configuration_parameter_respect.py::test_configuration_parameter_respect",
        "-v",
        "--tb=short"
    ]
    
    # Add any additional arguments passed to this script
    test_args.extend(sys.argv[1:])
    
    # Run the tests
    exit_code = pytest.main(test_args)
    sys.exit(exit_code)