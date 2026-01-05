"""
Property-based tests for authentication enforcement.
"""

import pytest
import sys
from pathlib import Path
from uuid import uuid4
from hypothesis import given, strategies as st, settings

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from auth.jwt_handler import JWTHandler


# Simple strategies for faster testing
@st.composite
def simple_user_data(draw):
    """Generate simple user data for testing."""
    return {
        "user_id": str(uuid4()),
        "username": draw(st.text(min_size=3, max_size=20, alphabet="abcdefghijklmnopqrstuvwxyz")),
        "is_admin": draw(st.booleans())
    }


@st.composite
def invalid_token(draw):
    """Generate invalid JWT tokens."""
    return draw(st.one_of(
        st.just(""),  # Empty string
        st.just("invalid.token.here"),  # Malformed JWT
        st.just("eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.invalid.signature")  # Invalid signature
    ))


@settings(max_examples=3)
@given(user_data=simple_user_data())
def test_jwt_token_validation(user_data):
    """
    Feature: knowledgeops-in-a-box, Property 29: Input Validation and Authentication
    
    For any API request with invalid parameters or missing authentication, 
    the system should return appropriate 400 or 401 status codes.
    
    Validates: Requirements 12.1, 12.2
    """
    jwt_handler = JWTHandler()
    
    # Test 1: Valid token should be verifiable (Requirement 12.2)
    valid_token = jwt_handler.create_access_token(user_data["user_id"], user_data["username"])
    payload = jwt_handler.verify_token(valid_token)
    
    assert payload is not None
    assert payload["sub"] == user_data["user_id"]
    assert payload["username"] == user_data["username"]
    assert payload["type"] == "access"
    
    # Test 2: Invalid token should be rejected (Requirement 12.1)
    invalid_payload = jwt_handler.verify_token("invalid.token.here")
    assert invalid_payload is None
    
    # Test 3: Empty token should be rejected
    empty_payload = jwt_handler.verify_token("")
    assert empty_payload is None


@settings(max_examples=3)
@given(invalid_token_str=invalid_token())
def test_malformed_token_rejection(invalid_token_str):
    """
    Test that malformed or invalid tokens are properly rejected.
    
    All invalid tokens should result in None from verify_token.
    """
    jwt_handler = JWTHandler()
    
    # All invalid tokens should be rejected
    payload = jwt_handler.verify_token(invalid_token_str)
    assert payload is None


@settings(max_examples=3)
@given(user_data=simple_user_data())
def test_token_expiry_handling(user_data):
    """
    Test that expired tokens are properly rejected.
    """
    jwt_handler = JWTHandler()
    
    # Create a token that's already expired (negative expiry)
    from jose import jwt
    from datetime import datetime, timedelta
    
    expired_payload = {
        "sub": user_data["user_id"],
        "username": user_data["username"],
        "exp": datetime.utcnow() - timedelta(minutes=1),  # Expired 1 minute ago
        "iat": datetime.utcnow() - timedelta(minutes=2),
        "type": "access"
    }
    
    expired_token = jwt.encode(
        expired_payload, 
        jwt_handler.secret_key, 
        algorithm=jwt_handler.algorithm
    )
    
    # Expired token should be rejected
    payload = jwt_handler.verify_token(expired_token)
    assert payload is None


@settings(max_examples=3)
@given(user_data=simple_user_data())
def test_token_type_validation(user_data):
    """
    Test that only access tokens are accepted for authentication.
    
    Tokens with wrong type should be rejected.
    """
    jwt_handler = JWTHandler()
    
    # Create a token with wrong type
    from jose import jwt
    from datetime import datetime, timedelta
    
    wrong_type_payload = {
        "sub": user_data["user_id"],
        "username": user_data["username"],
        "exp": datetime.utcnow() + timedelta(minutes=30),
        "iat": datetime.utcnow(),
        "type": "refresh"  # Wrong type
    }
    
    wrong_type_token = jwt.encode(
        wrong_type_payload, 
        jwt_handler.secret_key, 
        algorithm=jwt_handler.algorithm
    )
    
    # Wrong type token should be rejected
    payload = jwt_handler.verify_token(wrong_type_token)
    assert payload is None


@settings(max_examples=2)
@given(user_data=simple_user_data())
def test_user_id_extraction(user_data):
    """
    Test that user ID can be correctly extracted from valid tokens.
    """
    jwt_handler = JWTHandler()
    
    # Create valid token
    valid_token = jwt_handler.create_access_token(user_data["user_id"], user_data["username"])
    
    # Extract user ID
    extracted_user_id = jwt_handler.get_user_id_from_token(valid_token)
    assert extracted_user_id == user_data["user_id"]
    
    # Extract username
    extracted_username = jwt_handler.get_username_from_token(valid_token)
    assert extracted_username == user_data["username"]
    
    # Invalid token should return None
    invalid_user_id = jwt_handler.get_user_id_from_token("invalid.token")
    assert invalid_user_id is None
    
    invalid_username = jwt_handler.get_username_from_token("invalid.token")
    assert invalid_username is None