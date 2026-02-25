"""
Active Directory Authentication Module.

This module provides real AD API authentication using the adservice.jar API.
The API endpoint is configurable via environment variable AD_API_URL.

AD API Response format:
{
    "telephoneNumber": null,
    "displayName": "HOUSSEM JRAD",
    "employeeId": "5780",
    "samAccountName": "JRAD.HOUSSEM",
    "mail": "JRAD.HOUSSEM@attijaribank.com.tn",
    "firstName": "JRAD",
    "lastName": "HOUSSEM"
}

Flow:
- Call the AD API with username/password
- If successful, return normalized user info
- Admin status is determined by specific users or group membership (configurable)
"""

import os
import requests
from typing import Optional, Dict, Any

# AD API Configuration
AD_API_URL = os.environ.get('AD_API_URL', 'http://localhost:8080/auth/login')
AD_API_TIMEOUT = int(os.environ.get('AD_API_TIMEOUT', '30'))

# List of admin usernames (samAccountName) - can be configured via env variable
# Format: comma-separated list of usernames
ADMIN_USERNAMES = [
    name.strip().upper()
    for name in os.environ.get('AD_ADMIN_USERS', 'JRAD.HOUSSEM').split(',')
    if name.strip()
]


def authenticate_with_ad(username: str, password: str) -> Optional[Dict[str, Any]]:
    """
    Authenticate user against the real Active Directory API.

    Args:
        username: The AD username (samAccountName)
        password: The user's password

    Returns:
        If credentials are valid: dict with user info (username, is_admin, email, display_name)
        If credentials are invalid or API error: None

    AD API Response format:
    {
        "telephoneNumber": null,
        "displayName": "HOUSSEM JRAD",
        "employeeId": "5780",
        "samAccountName": "JRAD.HOUSSEM",
        "mail": "JRAD.HOUSSEM@attijaribank.com.tn",
        "firstName": "JRAD",
        "lastName": "HOUSSEM"
    }
    """
    try:
        print(f"[AD Auth] Authenticating user '{username}' against AD API: {AD_API_URL}")

        # Prepare request payload
        payload = {
            "username": username,
            "password": password
        }

        headers = {
            "Content-Type": "application/json"
        }

        # Make the API call
        response = requests.post(
            AD_API_URL,
            json=payload,
            headers=headers,
            timeout=AD_API_TIMEOUT,
            verify=False  # Allow self-signed certs if needed
        )

        # Check response status
        if response.status_code == 200:
            ad_response = response.json()

            # Extract user info from AD response
            sam_account_name = ad_response.get('samAccountName', username)
            email = ad_response.get('mail')
            display_name = ad_response.get('displayName', username)
            employee_id = ad_response.get('employeeId')
            first_name = ad_response.get('firstName')
            last_name = ad_response.get('lastName')

            # Determine admin status based on username
            is_admin = sam_account_name.upper() in ADMIN_USERNAMES

            print(f"[AD Auth] Authentication successful for: {sam_account_name}")
            print(f"[AD Auth] User details - Display: {display_name}, Email: {email}, Admin: {is_admin}")

            return {
                "username": sam_account_name,
                "is_admin": is_admin,
                "email": email,
                "display_name": display_name,
                "employee_id": employee_id,
                "first_name": first_name,
                "last_name": last_name
            }

        elif response.status_code == 401:
            print(f"[AD Auth] Invalid credentials for user: {username}")
            return None

        else:
            print(f"[AD Auth] Unexpected response status {response.status_code} for user: {username}")
            print(f"[AD Auth] Response: {response.text}")
            return None

    except requests.exceptions.Timeout:
        print(f"[AD Auth] Timeout connecting to AD API for user: {username}")
        return None
    except requests.exceptions.ConnectionError as e:
        print(f"[AD Auth] Connection error to AD API: {e}")
        return None
    except requests.exceptions.RequestException as e:
        print(f"[AD Auth] Request error to AD API: {e}")
        return None
    except Exception as e:
        print(f"[AD Auth] Unexpected error during AD authentication: {e}")
        import traceback
        traceback.print_exc()
        return None


# Keep the old function name as an alias for backwards compatibility
simulate_ad_authentication = authenticate_with_ad


def get_ad_user_info(username: str) -> Optional[Dict[str, Any]]:
    """
    Get user information from AD.
    Note: The real AD API requires password for authentication,
    so this function cannot retrieve user info without credentials.

    This function is kept for backwards compatibility but returns None
    since the real AD API doesn't support lookup without authentication.

    Args:
        username: The username to look up

    Returns:
        None - Real AD API requires authentication
    """
    print(f"[AD Auth] get_ad_user_info not supported - AD requires authentication")
    return None


def list_ad_users() -> list:
    """
    List all users in AD.
    Note: Real AD API doesn't support user listing.

    Returns:
        Empty list - Real AD API doesn't support this operation
    """
    print(f"[AD Auth] list_ad_users not supported with real AD API")
    return []

