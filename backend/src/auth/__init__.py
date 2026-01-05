"""
Authentication module with pluggable providers.
"""

from .auth_provider import AuthProvider
from .local_auth import LocalAuthProvider
from .jwt_handler import JWTHandler
from .dependencies import (
    get_current_user,
    get_current_active_user,
    get_current_admin_user,
    get_optional_current_user
)

__all__ = [
    "AuthProvider",
    "LocalAuthProvider", 
    "JWTHandler",
    "get_current_user",
    "get_current_active_user",
    "get_current_admin_user",
    "get_optional_current_user"
]