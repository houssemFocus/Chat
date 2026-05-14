"""
Active Directory Authentication Module for ChatApp.

This module handles authentication via the real Active Directory API (adservice.jar).
The AD API endpoint is configurable via AD_API_URL environment variable.

Local test users (for development only):
  - Demo (admin user)
  - user1 (normal user)

All other users authenticate against the AD API.
"""

from flask import Blueprint, request, jsonify, session
import os
from database_pg import UserDatabase, AuditLog
from auth_middleware import set_user_session, clear_user_session
from ldap_service import LDAPService

# Create blueprint for AD authentication routes
# URL prefix kept as /api/auth/oidc for backwards compatibility with frontend
ad_auth_bp = Blueprint('ad_auth', __name__, url_prefix='/api/auth/oidc')

# Alias for backwards compatibility
oidc_bp = ad_auth_bp

# Local users - these users authenticate locally against PostgreSQL, bypassing AD
# ChatFocusAdmin is the primary local admin (independent from AD)
LOCAL_TEST_USERS = ['demo', 'user1', 'chatfocusadmin']

# List of admin usernames from AD - can be configured via env variable
# Format: comma-separated list of usernames
ADMIN_USERNAMES = [
    name.strip().upper()
    for name in os.environ.get('AD_ADMIN_USERS', 'JRAD.HOUSSEM').split(',')
    if name.strip()
]


@ad_auth_bp.route('/login', methods=['POST'])
def ad_login():
    """
    Login endpoint that uses Active Directory authentication.

    Flow:
    1. If username is a local test user (Demo, user1), try local authentication
    2. For all other users, authenticate against AD API
    3. If AD returns OK:
       - Check if user exists in local database (by username)
       - If exists: update last_login and return auth token
       - If doesn't exist: create new user and return auth token

    User matching is based on username only (not password),
    since passwords can change in AD.
    """
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400

        username = data.get('username', '').strip()
        password = data.get('password', '')

        if not username or not password:
            return jsonify({'error': 'Username and password are required'}), 400

        print(f"[AUTH] Attempting login for user: {username}")

        # Check if this is a local test user
        username_lower = username.lower()
        if username_lower in LOCAL_TEST_USERS:
            # Try local authentication for test users only
            print(f"[AUTH] User '{username}' is a local test user, trying local auth")
            local_user = UserDatabase.login_user(username, password)

            if local_user:
                print(f"[AUTH] Local authentication successful for: {username}")

                # Log the login
                AuditLog.log(
                    user_id=local_user['id'],
                    action='LOGIN',
                    entity_type='user',
                    entity_id=str(local_user['id']),
                    details={'username': username, 'method': 'Local'},
                    ip_address=request.remote_addr,
                    user_agent=request.headers.get('User-Agent')
                )

                # Set session
                set_user_session(
                    local_user['id'], 
                    local_user['username'], 
                    local_user['is_admin'],
                    local_user.get('display_name') or local_user['username']
                )

                return jsonify({
                    'success': True,
                    'user': {
                        'id': local_user['id'],
                        'username': local_user['username'],
                        'display_name': local_user.get('display_name') or local_user['username'],
                        'is_admin': local_user['is_admin']
                    },
                    'auth_token': None
                })
            else:
                print(f"[AUTH] Local authentication failed for test user: {username}")
                return jsonify({'error': 'Invalid username or password'}), 401

        # For non-test users, check if custom AD configuration exists
        config = LDAPService._get_config()
        if not config:
            print(f"[AUTH] AD authentication failed for: {username} - No AD configuration found")
            return jsonify({'error': 'AD configuration missing. Ask an administrator to configure Active Directory.'}), 401
            
        print(f"[AUTH] Authenticating user '{username}' against LDAP configuration")
        success, message, user_info = LDAPService.authenticate(username, password)
        
        if not success:
            print(f"[AUTH] LDAP authentication failed for {username}: {message}")
            return jsonify({'error': 'Invalid username or password'}), 401
            
        ad_username = user_info['username']
        ad_email = user_info['email']
        
        # Get admin usernames from DB config if available
        db_admins = []
        if config and config.get('admin_usernames'):
            db_admins = [name.strip().upper() for name in config['admin_usernames'].split(',') if name.strip()]
        
        # Combine with environment variable admins
        all_admins = list(set(ADMIN_USERNAMES + db_admins))
        
        # Use combined admin list for assignment
        is_admin_from_ad = ad_username.upper() in all_admins
        
        # Extract display name from email (part before @)
        ad_display_name = None
        if ad_email and '@' in ad_email:
            ad_display_name = ad_email.split('@')[0]
        
        print(f"[AUTH] User authenticated via LDAP: {ad_username}, display_name: {ad_display_name}, is_admin: {is_admin_from_ad}")

        # Find or create user in database based on username (AD is source of truth)
        user = UserDatabase.get_or_create_ad_user(ad_username, ad_email, is_admin_from_ad, ad_display_name)

        if not user:
            return jsonify({'error': 'Failed to create user account'}), 500

        # Log the login
        AuditLog.log(
            user_id=user['id'],
            action='LOGIN',
            entity_type='user',
            entity_id=str(user['id']),
            details={'username': ad_username, 'email': ad_email, 'method': 'AD'},
            ip_address=request.remote_addr,
            user_agent=request.headers.get('User-Agent')
        )

        # Set session
        set_user_session(user['id'], user['username'], user['is_admin'], user.get('display_name'))

        return jsonify({
            'success': True,
            'user': {
                'id': user['id'],
                'username': user['username'],
                'display_name': user.get('display_name') or user['username'],
                'is_admin': user['is_admin']
            },
            'auth_token': None
        })

    except Exception as e:
        print(f"[AUTH] Login error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': 'Login failed'}), 500


@ad_auth_bp.route('/logout', methods=['POST'])
def ad_logout():
    """
    Handle logout - clears local session.
    """
    try:
        # Clear local session
        clear_user_session()

        return jsonify({
            'success': True,
            'logout_url': None
        })
    except Exception as e:
        print(f"[AUTH] Logout error: {e}")
        return jsonify({'error': 'Logout failed'}), 500
