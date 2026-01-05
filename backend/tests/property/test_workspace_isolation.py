"""
Property-based tests for workspace isolation.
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

from models import Base, User, Workspace
from services.workspace_service import WorkspaceService


@contextmanager
def test_database():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", echo=False)
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    
    try:
        yield SessionLocal()
    finally:
        pass


# Hypothesis strategies for generating test data
@st.composite
def user_id(draw):
    """Generate valid user IDs."""
    return draw(st.uuids()).hex


@st.composite
def workspace_name(draw):
    """Generate valid workspace names."""
    return draw(st.text(
        min_size=1, 
        max_size=100, 
        alphabet=st.characters(
            whitelist_categories=("Lu", "Ll", "Nd", "Zs"), 
            whitelist_characters="_-."
        )
    ).filter(lambda x: x.strip() and not x.isspace()))


@st.composite
def workspace_description(draw):
    """Generate workspace descriptions."""
    return draw(st.one_of(
        st.none(),
        st.text(
            min_size=0, 
            max_size=500,
            alphabet=st.characters(
                whitelist_categories=("Lu", "Ll", "Nd", "Zs", "Po"), 
                whitelist_characters="_-.,!?()[]{}:;"
            )
        )
    ))


def create_test_user(db, user_id: str, username: str) -> User:
    """Create a test user directly in the database."""
    user = User(
        id=user_id,
        username=username,
        password_hash="dummy_hash",  # Not using real auth
        is_admin=False
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@settings(max_examples=30)
@given(
    user1_id=user_id(),
    user2_id=user_id(),
    workspace_names=st.lists(workspace_name(), min_size=1, max_size=3),
    workspace_descriptions=st.lists(workspace_description(), min_size=1, max_size=3)
)
@pytest.mark.asyncio
async def test_workspace_data_isolation(
    user1_id, user2_id, workspace_names, workspace_descriptions
):
    """
    Feature: knowledgeops-in-a-box, Property 2: Workspace Data Isolation
    
    For any user and workspace combination, users should only be able to access 
    workspaces they own and never access other users' workspaces.
    
    Validates: Requirements 2.5, 12.5
    """
    # Skip if user IDs are the same
    if user1_id == user2_id:
        return
    
    with test_database() as test_db:
        # Create two different users directly
        user1 = create_test_user(test_db, user1_id, f"user1_{user1_id[:8]}")
        user2 = create_test_user(test_db, user2_id, f"user2_{user2_id[:8]}")
        
        workspace_service = WorkspaceService(test_db)
        
        # Create workspaces for user1
        user1_workspaces = []
        for i, name in enumerate(workspace_names):
            description = workspace_descriptions[i % len(workspace_descriptions)]
            workspace = await workspace_service.create_workspace(
                name=f"user1_{name}_{i}",  # Make names unique
                user_id=user1.id,
                description=description
            )
            user1_workspaces.append(workspace)
        
        # Create workspaces for user2
        user2_workspaces = []
        for i, name in enumerate(workspace_names):
            description = workspace_descriptions[i % len(workspace_descriptions)]
            workspace = await workspace_service.create_workspace(
                name=f"user2_{name}_{i}",  # Make names unique
                user_id=user2.id,
                description=description
            )
            user2_workspaces.append(workspace)
        
        # Test 1: User1 can access all their own workspaces
        user1_accessible_workspaces = await workspace_service.get_user_workspaces(user1.id)
        assert len(user1_accessible_workspaces) == len(user1_workspaces)
        
        user1_workspace_ids = {w.id for w in user1_workspaces}
        user1_accessible_ids = {w.id for w in user1_accessible_workspaces}
        assert user1_workspace_ids == user1_accessible_ids
        
        # Test 2: User2 can access all their own workspaces
        user2_accessible_workspaces = await workspace_service.get_user_workspaces(user2.id)
        assert len(user2_accessible_workspaces) == len(user2_workspaces)
        
        user2_workspace_ids = {w.id for w in user2_workspaces}
        user2_accessible_ids = {w.id for w in user2_accessible_workspaces}
        assert user2_workspace_ids == user2_accessible_ids
        
        # Test 3: User1 cannot access any of user2's workspaces
        for workspace in user2_workspaces:
            inaccessible_workspace = await workspace_service.get_workspace(
                workspace.id, user1.id
            )
            assert inaccessible_workspace is None
        
        # Test 4: User2 cannot access any of user1's workspaces
        for workspace in user1_workspaces:
            inaccessible_workspace = await workspace_service.get_workspace(
                workspace.id, user2.id
            )
            assert inaccessible_workspace is None
        
        # Test 5: Workspace ownership validation works correctly
        for workspace in user1_workspaces:
            assert await workspace_service.validate_workspace_ownership(workspace.id, user1.id) is True
            assert await workspace_service.validate_workspace_ownership(workspace.id, user2.id) is False
        
        for workspace in user2_workspaces:
            assert await workspace_service.validate_workspace_ownership(workspace.id, user2.id) is True
            assert await workspace_service.validate_workspace_ownership(workspace.id, user1.id) is False
        
        # Test 6: User1 cannot update user2's workspaces
        for workspace in user2_workspaces:
            updated_workspace = await workspace_service.update_workspace(
                workspace.id, user1.id, name="hacked_name"
            )
            assert updated_workspace is None
            
            # Verify workspace was not modified
            original_workspace = await workspace_service.get_workspace(workspace.id, user2.id)
            assert original_workspace.name == workspace.name
        
        # Test 7: User2 cannot update user1's workspaces
        for workspace in user1_workspaces:
            updated_workspace = await workspace_service.update_workspace(
                workspace.id, user2.id, name="hacked_name"
            )
            assert updated_workspace is None
            
            # Verify workspace was not modified
            original_workspace = await workspace_service.get_workspace(workspace.id, user1.id)
            assert original_workspace.name == workspace.name
        
        # Test 8: User1 cannot delete user2's workspaces
        for workspace in user2_workspaces:
            deletion_result = await workspace_service.delete_workspace(workspace.id, user1.id)
            assert deletion_result is False
            
            # Verify workspace still exists
            existing_workspace = await workspace_service.get_workspace(workspace.id, user2.id)
            assert existing_workspace is not None
        
        # Test 9: User2 cannot delete user1's workspaces
        for workspace in user1_workspaces:
            deletion_result = await workspace_service.delete_workspace(workspace.id, user2.id)
            assert deletion_result is False
            
            # Verify workspace still exists
            existing_workspace = await workspace_service.get_workspace(workspace.id, user1.id)
            assert existing_workspace is not None


@settings(max_examples=20)
@given(
    user_id_val=user_id(),
    workspace_names=st.lists(workspace_name(), min_size=1, max_size=3, unique=True)
)
@pytest.mark.asyncio
async def test_workspace_crud_operations_isolation(user_id_val, workspace_names):
    """
    Test that CRUD operations maintain proper isolation within a single user's workspaces.
    
    This ensures that operations on one workspace don't affect other workspaces
    owned by the same user.
    """
    with test_database() as test_db:
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        workspace_service = WorkspaceService(test_db)
        
        # Create multiple workspaces for the user
        workspaces = []
        for name in workspace_names:
            workspace = await workspace_service.create_workspace(
                name=name,
                user_id=user.id,
                description=f"Description for {name}"
            )
            workspaces.append(workspace)
        
        # Test that updating one workspace doesn't affect others
        if len(workspaces) > 1:
            target_workspace = workspaces[0]
            other_workspaces = workspaces[1:]
            
            # Update the target workspace
            updated_workspace = await workspace_service.update_workspace(
                target_workspace.id,
                user.id,
                name="Updated Name",
                description="Updated Description"
            )
            
            assert updated_workspace is not None
            assert updated_workspace.name == "Updated Name"
            assert updated_workspace.description == "Updated Description"
            
            # Verify other workspaces are unchanged
            for other_workspace in other_workspaces:
                unchanged_workspace = await workspace_service.get_workspace(
                    other_workspace.id, user.id
                )
                assert unchanged_workspace is not None
                assert unchanged_workspace.name == other_workspace.name
                assert unchanged_workspace.description == other_workspace.description
        
        # Test that deleting one workspace doesn't affect others
        if len(workspaces) > 1:
            target_workspace = workspaces[0]
            other_workspaces = workspaces[1:]
            
            # Delete the target workspace
            deletion_result = await workspace_service.delete_workspace(
                target_workspace.id, user.id
            )
            assert deletion_result is True
            
            # Verify target workspace is deleted
            deleted_workspace = await workspace_service.get_workspace(
                target_workspace.id, user.id
            )
            assert deleted_workspace is None
            
            # Verify other workspaces still exist
            for other_workspace in other_workspaces:
                existing_workspace = await workspace_service.get_workspace(
                    other_workspace.id, user.id
                )
                assert existing_workspace is not None
                assert existing_workspace.id == other_workspace.id


@settings(max_examples=20)
@given(
    user_id_val=user_id(),
    workspace_name_val=workspace_name(),
    workspace_description_val=workspace_description()
)
@pytest.mark.asyncio
async def test_workspace_ownership_validation_edge_cases(
    user_id_val, workspace_name_val, workspace_description_val
):
    """
    Test edge cases for workspace ownership validation.
    
    This includes testing with invalid user IDs, non-existent workspace IDs,
    and other boundary conditions.
    """
    with test_database() as test_db:
        user = create_test_user(test_db, user_id_val, f"user_{user_id_val[:8]}")
        
        workspace_service = WorkspaceService(test_db)
        
        # Create a workspace
        workspace = await workspace_service.create_workspace(
            name=workspace_name_val,
            user_id=user.id,
            description=workspace_description_val
        )
        
        # Test with non-existent user ID
        fake_user_id = str(uuid4())
        assert await workspace_service.validate_workspace_ownership(
            workspace.id, fake_user_id
        ) is False
        
        # Test with non-existent workspace ID
        fake_workspace_id = str(uuid4())
        assert await workspace_service.validate_workspace_ownership(
            fake_workspace_id, user.id
        ) is False
        
        # Test with both non-existent IDs
        assert await workspace_service.validate_workspace_ownership(
            fake_workspace_id, fake_user_id
        ) is False
        
        # Test that valid ownership still works
        assert await workspace_service.validate_workspace_ownership(
            workspace.id, user.id
        ) is True
        
        # Test get_workspace with invalid user ID
        inaccessible_workspace = await workspace_service.get_workspace(
            workspace.id, fake_user_id
        )
        assert inaccessible_workspace is None
        
        # Test get_workspace with invalid workspace ID
        nonexistent_workspace = await workspace_service.get_workspace(
            fake_workspace_id, user.id
        )
        assert nonexistent_workspace is None