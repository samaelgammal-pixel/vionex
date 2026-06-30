import requests
import os
import sys

# اكتب هنا الـ IP الخاص باللاب توب الآخر الذي يعمل عليه السيرفر (أو 'vionex.local')
# إذا كان السيرفر يعمل على نفس الجهاز، اتركيها '127.0.0.1' كما هي
server_ip = '127.0.0.1' 
url = f'http://{server_ip}:5000/recognize'

image_name = 'test_student.jpg'
base_dir = os.path.dirname(os.path.abspath(__file__))
image_path = os.path.join(base_dir, image_name)

if not os.path.exists(image_path):
    print(f"❌ Error: Please place a test image named '{image_name}' in the directory: {base_dir}")
    print("Then run this script again.")
    sys.exit(1)

print(f"📤 Sending '{image_name}' to AI Server at {url}...")
try:
    with open(image_path, 'rb') as img:
        files = {'image': img}
        response = requests.post(url, files=files)
        
    if response.status_code == 200:
        data = response.json()
        print("\n🎉 Success!")
        print("Response from AI Server:")
        print("-" * 30)
        for key, val in data.items():
            print(f"  {key}: {val}")
        print("-" * 30)
        if data.get("status") == "present":
            print(f"✅ Student '{data.get('name')}' recognized successfully! Check your Flutter app for updates.")
        else:
            print("❌ Face detected but could not be matched with any trained student.")
    else:
        print(f"❌ Server returned error code {response.status_code}: {response.text}")
except Exception as e:
    print(f"❌ Connection failed: {e}")
    print("Make sure Flask server (app.py) is running on port 5000.")