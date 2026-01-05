"""
Property-based tests for authentication system.
"""

import pytest
import sys
from pathlib import Path
from uuid import uuid4
from contextlib import contextmanager
from hypothesis import given, strategies as st, settings
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from models import Base, User
from auth import LocalAuthProvider


@contextmanager
def test_database():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    # Temporarily override get_db to use our test database
    from models.base import get_db
    original_get_db = get_db
    
    def test_get_db():
        session = SessionLocal()
        try:
            yield session
        finally:
            session.close()
    
    # Monkey patch get_db
    import models.base
    models.base.get_db = test_get_db
    
    try:
        yield SessionLocal()
    finally:
        # Restore original get_db
        models.base.get_db = original_get_db


# Hypothesis strategies for generating test data
@st.composite
def valid_username(draw):
    """Generate valid usernames."""
    return draw(st.text(
        min_size=3, 
        max_size=50, 
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), 
            whitelist_characters="_-"
        )
    ).filter(lambda x: x.strip() and not x.isspace()))


@st.composite
def valid_password(draw):
    """Generate valid passwords (at least 6 characters, max 72 bytes for bcrypt)."""
    # Generate ASCII-only passwords to avoid multi-byte character issues
    return draw(st.text(
        min_size=6, 
        max_size=72, 
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd"), 
            whitelist_characters="!@#$%^&*()_+-=[]{}|;:,.<>?"
        )
    ))


@st.composite
def invalid_password(draw):
    """Generate invalid passwords (less than 6 characters or empty)."""
    return draw(st.one_of(
        st.text(max_size=5),  # Too short
        st.just(""),          # Empty
        st.just("   ")        # Whitespace only
    ))


@settings(max_examples=10)
@given(
    username=valid_username(),
    password=valid_password(),
    is_admin=st.booleans()
)
@pytest.mark.asyncio
async def test_user_authentication_consistency(username, password, is_admin):
    """
    Feature: knowledgeops-in-a-box, Property 1: User Authentication Consistency
    
    For any valid user credentials stored in the system, authentication should succeed,
    and for any invalid credentials, authentication should fail.
    
    Validates: Requirements 1.1, 1.2
    """
    with test_database() as test_db:
        auth_provider = LocalAuthProvider()
        
        # Create a user with valid credentials
        user = await auth_provider.create_user(username, password, is_admin)
        
        # Verify user was created successfully
        assert user is not None
        assert user.username == username
        assert user.is_admin == is_admin
        assert user.id is not None
        
        # Test 1: Valid credentials should authenticate successfully (Requirement 1.1)
        authenticated_user = await auth_provider.authenticate(username, password)
        assert authenticated_user is not None
        assert authenticated_user.id == user.id
        assert authenticated_user.username == username
        assert authenticated_user.is_admin == is_admin
        
        # Test 2: Invalid password should fail authentication (Requirement 1.2)
        wrong_password = password + "wrong"
        failed_auth = await auth_provider.authenticate(username, wrong_password)
        assert failed_auth is None
        
        # Test 3: Invalid username should fail authentication (Requirement 1.2)
        wrong_username = username + "wrong"
        failed_auth = await auth_provider.authenticate(wrong_username, password)
        assert failed_auth is None
        
        # Test 4: Case sensitivity - usernames should be case sensitive
        if username != username.upper():
            failed_auth = await auth_provider.authenticate(username.upper(), password)
            assert failed_auth is None
        
        # Test 5: Empty credentials should fail
        failed_auth = await auth_provider.authenticate("", password)
        assert failed_auth is None
        
        failed_auth = await auth_provider.authenticate(username, "")
        assert failed_auth is None


@settings(max_examples=50)
@given(
    usernames=st.lists(valid_username(), min_size=2, max_size=5, unique=True),
    passwords=st.lists(valid_password(), min_size=2, max_size=5)
)
@pytest.mark.asyncio
async def test_multiple_user_authentication_isolation(usernames, passwords):
    """
    Test that authentication is properly isolated between different users.
    
    Each user should only be able to authenticate with their own credentials,
    not with other users' credentials.
    """
    with test_database() as test_db:
        auth_provider = LocalAuthProvider()
        
        # Create multiple users with different credentials
        users = []
        for i, username in enumerate(usernames):
            password = passwords[i % len(passwords)]
            user = await auth_provider.create_user(username, password, False)
            users.append((user, password))
        
        # Test that each user can authenticate with their own credentials
        for user, password in users:
            authenticated_user = await auth_provider.authenticate(user.username, password)
            assert authenticated_user is not None
            assert authenticated_user.id == user.id
            assert authenticated_user.username == user.username
        
        # Test that users cannot authenticate with other users' passwords
        for i, (user, _) in enumerate(users):
            for j, (_, other_password) in enumerate(users):
                if i != j:  # Different user's password
                    failed_auth = await auth_provider.authenticate(user.username, other_password)
                    assert failed_auth is None


@settings(max_examples=50)
@given(
    username=valid_username(),
    password=valid_password(),
    new_password=valid_password()
)
@pytest.mark.asyncio
async def test_password_update_authentication_consistency(username, password, new_password):
    """
    Test that password updates maintain authentication consistency.
    
    After a password update, the old password should fail and the new password should succeed.
    """
    # Skip test if passwords are the same
    if password == new_password:
        return
    
    with test_database() as test_db:
        auth_provider = LocalAuthProvider()
        
        # Create user with initial password
        user = await auth_provider.create_user(username, password, False)
        
        # Verify initial authentication works
        authenticated_user = await auth_provider.authenticate(username, password)
        assert authenticated_user is not None
        assert authenticated_user.id == user.id
        
        # Update password
        update_success = await auth_provider.update_password(user.id, new_password)
        assert update_success is True
        
        # Old password should no longer work
        failed_auth = await auth_provider.authenticate(username, password)
        assert failed_auth is None
        
        # New password should work
        authenticated_user = await auth_provider.authenticate(username, new_password)
        assert authenticated_user is not None
        assert authenticated_user.id == user.id
        assert authenticated_user.username == username


@settings(max_examples=30)
@given(
    username=valid_username(),
    invalid_password=invalid_password()
)
@pytest.mark.asyncio
async def test_invalid_user_creation_fails(username, invalid_password):
    """
    Test that creating users with invalid credentials fails appropriately.
    
    This ensures the system maintains data integrity by rejecting invalid user data.
    """
    with test_database() as test_db:
        auth_provider = LocalAuthProvider()
        
        # Attempt to create user with invalid password should fail
        with pytest.raises(ValueError):
            await auth_provider.create_user(username, invalid_password, False)
        
        # Verify no user was created
        retrieved_user = await auth_provider.get_user(username)
        assert retrieved_user is None


@settings(max_examples=30)
@given(
    username=valid_username(),
    password=valid_password()
)
@pytest.mark.asyncio
async def test_duplicate_username_prevention(username, password):
    """
    Test that duplicate usernames are prevented.
    
    The system should reject attempts to create users with existing usernames.
    """
    with test_database() as test_db:
        auth_provider = LocalAuthProvider()
        
        # Create first user
        user1 = await auth_provider.create_user(username, password, False)
        assert user1 is not None
        
        # Attempt to create second user with same username should fail
        with pytest.raises(ValueError, match="already exists"):
            await auth_provider.create_user(username, password + "different", True)
        
        # Verify only one user exists with this username
        authenticated_user = await auth_provider.authenticate(username, password)
        assert authenticated_user is not None
        assert authenticated_user.id == user1.id


@settings(max_examples=30)
@given(
    username=valid_username(),
    password=valid_password()
)
@pytest.mark.asyncio
async def test_user_deletion_prevents_authentication(username, password):
    """
    Test that deleted users cannot authenticate.
    
    After a user is deleted, authentication attempts should fail.
    """
    with test_database() as test_db:
        auth_provider = LocalAuthProvider()
        
        # Create user
        user = await auth_provider.create_user(username, password, False)
        assert user is not None
        
        # Verify authentication works initially
        authenticated_user = await auth_provider.authenticate(username, password)
        assert authenticated_user is not None
        
        # Delete user
        deletion_success = await auth_provider.delete_user(user.id)
        assert deletion_success is True
        
        # Authentication should now fail
        failed_auth = await auth_provider.authenticate(username, password)
        assert failed_auth is None
        
        # User lookup should also fail
        retrieved_user = await auth_provider.get_user(user.id)
        assert retrieved_user is None