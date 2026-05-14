"""
Authentication middleware for Flask routes.
Uses a simple hardcoded token shared by all authenticated users.

User identity is managed through Flask sessions:
- All authenticated users use the same hardcoded token
- User identity is stored in Flask session after login
- The session associates the token with a specific user
- Routes can access the actual user via get_current_user()
"""

from functools import wraps
from flask import request, jsonify, g, session

# Hardcoded authentication token shared by all users - REMOVED for session-only auth
# User identity is managed strictly through Flask sessions


def get_current_user():
    """
    Get the current authenticated user from Flask's g object.
    This is set by the require_auth decorator based on the session.

    Returns the actual logged-in user's information.
    """
    if hasattr(g, 'current_user'):
        return g.current_user
    return None


def set_user_session(user_id, username, is_admin=False, display_name=None):
    """
    Set the user session after successful login.

    Args:
        user_id: The user's database ID
        username: The user's username
        is_admin: Whether the user is an admin
        display_name: The user's display name
    """
    session['user_id'] = user_id
    session['username'] = username
    session['is_admin'] = is_admin
    session['display_name'] = display_name
    session.permanent = True  # Make session persistent


def clear_user_session():
    """Clear the user session on logout."""
    session.clear()


def require_auth(f):
    """
    Decorator to require authentication for a route.
    Validates the Authorization header contains the hardcoded token
    AND that the user has a valid session.

    Sets g.current_user with the actual user from the session.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Validate token - REMOVED for session-only auth

        # Check if user has a valid session
        user_id = session.get('user_id')
        username = session.get('username')
        is_admin = session.get('is_admin', False)
        display_name = session.get('display_name')

        if not user_id or not username:
            return jsonify({"error": "No valid session. Please login again."}), 401

        # Set the actual user from session
        g.current_user = {
            'id': user_id,
            'username': username,
            'is_admin': is_admin,
            'display_name': display_name
        }

        return f(*args, **kwargs)

    return decorated_function


def require_admin(f):
    """
    Decorator to require admin authentication for a route.
    Validates the token AND checks that the user in session is an admin.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Validate token - REMOVED for session-only auth

        # Check if user has a valid session
        user_id = session.get('user_id')
        username = session.get('username')
        is_admin = session.get('is_admin', False)
        display_name = session.get('display_name')

        if not user_id or not username:
            return jsonify({"error": "No valid session. Please login again."}), 401

        # Verify admin status
        if not is_admin:
            return jsonify({"error": "Admin access required"}), 403

        # Set the actual admin user from session
        g.current_user = {
            'id': user_id,
            'username': username,
            'is_admin': True,
            'display_name': display_name
        }

        return f(*args, **kwargs)

    return decorated_function

