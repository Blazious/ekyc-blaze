import requests
import json
import time

# Use a session to maintain cookies
session = requests.Session()
BASE_URL = "http://localhost"

# Use a timestamp to ensure unique email
timestamp = int(time.time())
email = f"testuser{timestamp}@example.com"

# Step 1: Create a test user directly on the backend
signup_data = {
    "email": email,
    "password": "TestPassword123!",
    "phone_number": "+1234567890",
    "full_name": "Test User"
}

print(f"1. Creating user via auth service...")
try:
    # First, create the user directly with the auth service
    signup_response = session.post(f"{BASE_URL}:8010/auth/signup", json=signup_data, timeout=10)
    print(f"Status: {signup_response.status_code}")
    response_data = signup_response.json()
    print(f"Response: {response_data}")
    
    if signup_response.status_code == 201:
        token = response_data["access_token"]
        print(f"\n2. Got token: {token[:50]}...")
        
        print(f"\n3. Testing /kyc/start endpoint directly on orchestrator...")
        
        # Now call the orchestrator directly
        headers = {"Authorization": f"Bearer {token}"}
        kyc_start_data = {"doc_type": "id_card"}
        
        kyc_response = session.post(f"{BASE_URL}:8000/kyc/start", json=kyc_start_data, headers=headers, timeout=10)
        print(f"Orchestrator /kyc/start Status: {kyc_response.status_code}")
        print(f"Response: {kyc_response.text}")
        
        if kyc_response.status_code == 200:
            print(f"\n✅ SUCCESS! Orchestrator /kyc/start is working!")
            print(f"Response: {kyc_response.json()}")
        else:
            print(f"\n❌ ERROR from orchestrator!")
            
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
