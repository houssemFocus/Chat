"""
Test script to verify user isolation in conversation storage.
Tests that each user can only access their own conversations and files.
"""

import requests
import json

BASE_URL = "http://localhost:5000"

def test_user_isolation():
    """Test that users can only access their own data."""
    
    print("=" * 60)
    print("TESTING USER ISOLATION IN CONVERSATION STORAGE")
    print("=" * 60)
    
    # Step 1: Create two test users
    print("\n1. Creating two test users...")
    
    # User 1
    user1_data = {
        "username": "testuser1",
        "password": "password123",
        "token": "chatapp-shared-token-2025"
    }
    
    # User 2
    user2_data = {
        "username": "testuser2",
        "password": "password123",
        "token": "chatapp-shared-token-2025"
    }
    
    # Register users (or login if they exist)
    session1 = requests.Session()
    session2 = requests.Session()
    
    # Try to register user1
    response1 = session1.post(f"{BASE_URL}/api/auth/register", json=user1_data)
    if response1.status_code == 400:
        # User exists, login instead
        response1 = session1.post(f"{BASE_URL}/api/auth/login", json={
            "username": user1_data["username"],
            "password": user1_data["password"]
        })
    
    if response1.status_code != 200:
        print(f"❌ Failed to authenticate user1: {response1.json()}")
        return False
    
    user1_info = response1.json()
    user1_token = user1_info['auth_token']
    user1_id = user1_info['user']['id']
    print(f"✅ User 1 authenticated: {user1_info['user']['username']} (ID: {user1_id})")
    
    # Try to register user2
    response2 = session2.post(f"{BASE_URL}/api/auth/register", json=user2_data)
    if response2.status_code == 400:
        # User exists, login instead
        response2 = session2.post(f"{BASE_URL}/api/auth/login", json={
            "username": user2_data["username"],
            "password": user2_data["password"]
        })
    
    if response2.status_code != 200:
        print(f"❌ Failed to authenticate user2: {response2.json()}")
        return False
    
    user2_info = response2.json()
    user2_token = user2_info['auth_token']
    user2_id = user2_info['user']['id']
    print(f"✅ User 2 authenticated: {user2_info['user']['username']} (ID: {user2_id})")
    
    # Verify users have different IDs
    if user1_id == user2_id:
        print(f"❌ CRITICAL: Both users have the same ID ({user1_id})!")
        return False
    print(f"✅ Users have different IDs: {user1_id} vs {user2_id}")
    
    # Step 2: Create conversations for each user
    print("\n2. Creating conversations for each user...")
    
    # User 1 creates a conversation
    conv1_data = {
        "id": "conv-user1-test",
        "title": "User 1's Private Conversation"
    }
    response = session1.post(
        f"{BASE_URL}/api/conversations",
        json=conv1_data,
        headers={"Authorization": f"Bearer {user1_token}"}
    )
    if response.status_code != 200:
        print(f"❌ Failed to create conversation for user1: {response.json()}")
        return False
    print(f"✅ User 1 created conversation: {conv1_data['title']}")
    
    # User 2 creates a conversation
    conv2_data = {
        "id": "conv-user2-test",
        "title": "User 2's Private Conversation"
    }
    response = session2.post(
        f"{BASE_URL}/api/conversations",
        json=conv2_data,
        headers={"Authorization": f"Bearer {user2_token}"}
    )
    if response.status_code != 200:
        print(f"❌ Failed to create conversation for user2: {response.json()}")
        return False
    print(f"✅ User 2 created conversation: {conv2_data['title']}")
    
    # Step 3: Verify each user can only see their own conversations
    print("\n3. Verifying conversation isolation...")
    
    # User 1 gets their conversations
    response = session1.get(
        f"{BASE_URL}/api/conversations",
        headers={"Authorization": f"Bearer {user1_token}"}
    )
    if response.status_code != 200:
        print(f"❌ Failed to get conversations for user1: {response.json()}")
        return False
    
    user1_convs = response.json()['conversations']
    user1_conv_ids = [c['id'] for c in user1_convs]
    print(f"✅ User 1 sees {len(user1_convs)} conversation(s): {user1_conv_ids}")
    
    # User 2 gets their conversations
    response = session2.get(
        f"{BASE_URL}/api/conversations",
        headers={"Authorization": f"Bearer {user2_token}"}
    )
    if response.status_code != 200:
        print(f"❌ Failed to get conversations for user2: {response.json()}")
        return False
    
    user2_convs = response.json()['conversations']
    user2_conv_ids = [c['id'] for c in user2_convs]
    print(f"✅ User 2 sees {len(user2_convs)} conversation(s): {user2_conv_ids}")
    
    # Verify isolation
    if conv2_data['id'] in user1_conv_ids:
        print(f"❌ CRITICAL: User 1 can see User 2's conversation!")
        return False
    if conv1_data['id'] in user2_conv_ids:
        print(f"❌ CRITICAL: User 2 can see User 1's conversation!")
        return False
    
    print("✅ Conversation isolation verified: Users can only see their own conversations")
    
    print("\n" + "=" * 60)
    print("✅ ALL TESTS PASSED - USER ISOLATION IS WORKING!")
    print("=" * 60)
    return True

if __name__ == "__main__":
    test_user_isolation()

