import requests
import time
import json

BASE_URL = "http://localhost"

# Use a timestamp to ensure unique email
timestamp = int(time.time())
email = f"testuser{timestamp}@example.com"

# Step 1: Sign up
signup_data = {
    "email": email,
    "password": "TestPassword123!",
    "phone_number": "+254792177472",  # Real phone number format
    "full_name": "Test User"
}

print("1. Creating user via auth service...")
auth_response = requests.post(f"{BASE_URL}:8010/auth/signup", json=signup_data, timeout=10)
print(f"Status: {auth_response.status_code}")
if auth_response.status_code != 201:
    print(f"Failed to create user: {auth_response.json()}")
    exit(1)

token = auth_response.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}
print(f"✅ User created")

# Step 2: Start KYC session
print("\n2. Starting KYC session...")
kyc_start_response = requests.post(
    f"{BASE_URL}:8000/kyc/start",
    json={"doc_type": "id_card"},
    headers=headers,
    timeout=10
)
print(f"Status: {kyc_start_response.status_code}")
if kyc_start_response.status_code != 200:
    print(f"Failed to start KYC: {kyc_start_response.json()}")
    exit(1)

kyc_job_id = kyc_start_response.json()["kyc_job_id"]
print(f"✅ KYC session started: {kyc_job_id}")

# Step 3: Test subsequent endpoints without actual files
print("\n3. Testing KYC status endpoint...")
status_response = requests.get(
    f"{BASE_URL}:8000/kyc/status/{kyc_job_id}",
    headers=headers,
    timeout=10
)
print(f"Status: {status_response.status_code}")
print(f"Response: {status_response.text[:500]}")

if status_response.status_code != 200:
    print(f"❌ KYC status failed: {status_response.json()}")
else:
    print(f"✅ KYC status works")

# Step 4: Test submit OTP endpoint (doesn't require files)
print("\n4. Testing send OTP endpoint...")
otp_response = requests.post(
    f"{BASE_URL}:8000/kyc/send-otp",
    json={
        "kyc_job_id": kyc_job_id,
        "phone_number": "+254792177472"  # Real phone number format
    },
    headers=headers,
    timeout=10
)
print(f"Status: {otp_response.status_code}")
print(f"Response: {otp_response.text}")

if otp_response.status_code != 200:
    print(f"❌ Send OTP failed")
    try:
        print(f"Error details: {otp_response.json()}")
    except:
        pass
else:
    print(f"✅ Send OTP works")

print("\n" + "="*50)
print("Testing complete!")
