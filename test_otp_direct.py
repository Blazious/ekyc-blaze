import requests
import json

# Create a user first
signup = requests.post('http://localhost:8010/auth/signup', json={
    'email': 'otptest123@example.com',
    'password': 'TestPass123!',
    'full_name': 'OTP Tester',
    'phone_number': '+254792177472'
})

if signup.status_code == 201:
    user_id = signup.json()['user_id']
    print(f'✅ User created: {user_id}')
    
    # Send OTP
    otp_response = requests.post('http://localhost:8004/otp/send', json={
        'user_id': user_id,
        'phone_number': '+254792177472'
    })
    
    print(f'\nOTP Response Status: {otp_response.status_code}')
    result = otp_response.json()
    print(json.dumps(result, indent=2))
    
    if result.get('success'):
        print(f'\n✅ OTP Service Working!')
else:
    print(f'User creation failed: {signup.json()}')
