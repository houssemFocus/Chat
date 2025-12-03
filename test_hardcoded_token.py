#!/usr/bin/env python3
"""
Test script to verify the hardcoded authentication token works correctly.
This script tests that the backend is using the hardcoded token.
"""

import sys
import os

# Add backend directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from database import generate_auth_token, HARDCODED_AUTH_TOKEN

def test_hardcoded_token():
    """Test that generate_auth_token returns the hardcoded token."""
    print("=" * 70)
    print("🧪 Testing Hardcoded Authentication Token")
    print("=" * 70)
    print()
    
    # Expected token
    expected_token = "HARDCODED_DEV_TOKEN_12345_DO_NOT_USE_IN_PRODUCTION"
    print(f"Expected Token: {expected_token}")
    print()
    
    # Get token from constant
    constant_token = HARDCODED_AUTH_TOKEN
    print(f"Constant Token: {constant_token}")
    print(f"✅ Constant matches expected: {constant_token == expected_token}")
    print()
    
    # Generate token using function
    generated_token = generate_auth_token()
    print(f"Generated Token: {generated_token}")
    print(f"✅ Generated matches expected: {generated_token == expected_token}")
    print()
    
    # Test multiple generations return same token
    token1 = generate_auth_token()
    token2 = generate_auth_token()
    token3 = generate_auth_token()
    
    print("Testing consistency (multiple generations):")
    print(f"  Token 1: {token1}")
    print(f"  Token 2: {token2}")
    print(f"  Token 3: {token3}")
    print(f"✅ All tokens identical: {token1 == token2 == token3 == expected_token}")
    print()
    
    # Final result
    all_match = (
        constant_token == expected_token and
        generated_token == expected_token and
        token1 == token2 == token3 == expected_token
    )
    
    print("=" * 70)
    if all_match:
        print("✅ SUCCESS: All tokens match the hardcoded value!")
        print("=" * 70)
        print()
        print("The backend is correctly using the hardcoded token:")
        print(f"  {expected_token}")
        print()
        print("You can now use this token in the frontend and API requests.")
        return True
    else:
        print("❌ FAILURE: Tokens do not match!")
        print("=" * 70)
        return False

if __name__ == '__main__':
    success = test_hardcoded_token()
    sys.exit(0 if success else 1)

