import requests
import json
import time

# Use a session to maintain cookies
session = requests.Session()
BASE_URL = "http://localhost"

# Use a timestamp to ensure unique email
timestamp = int(time.time())
email = f"testuser{timestamp}@example.com"

# Step 1: Sign up with new user through backend
signup_data = {
    "email": email,
    "password": "TestPassword123!",
    "phone_number": "+1234567890",
    "full_name": "Test User"
}

print(f"1. Signing up with email: {email} (via auth service)...")
try:
    signup_response = session.post(f"{BASE_URL}:8010/auth/signup", json=signup_data, timeout=10)
    print(f"Status: {signup_response.status_code}")
    response_data = signup_response.json()
    print(f"Response: {response_data}")
    
    if signup_response.status_code == 201:
        token_data = response_data
        print(f"\n2. Signup successful at auth service!")
        
        if "access_token" in token_data:
            print(f"\n3. Now signing up through frontend proxy to get cookie...")
            
            # Step 3: Sign up through frontend proxy (this will set the cookie)
            frontend_signup_response = session.post(f"{BASE_URL}:3000/api/auth/signup", json=signup_data, timeout=10)
            print(f"Frontend signup status: {frontend_signup_response.status_code}")
            print(f"Frontend response: {frontend_signup_response.json()}")
            
            # Check if cookie was set
            print(f"\nCookies in session: {session.cookies}")
            
            print(f"\n4. Starting KYC session...")
            kyc_start_data = {"doc_type": "id_card"}
            
            # This request should now have the cookie
            kyc_response = session.post(f"{BASE_URL}:3000/api/kyc/start", json=kyc_start_data, timeout=10)
            print(f"Status: {kyc_response.status_code}")
            print(f"Response: {kyc_response.text}")
            
            if kyc_response.status_code != 200:
                print(f"\n❌ ERROR OCCURRED!")
                print(f"This is the error the user is experiencing!")
                if kyc_response.status_code == 401:
                    print("Issue: Not authenticated - cookie was not properly set or sent")
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
