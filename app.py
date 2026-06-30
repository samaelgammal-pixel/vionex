from flask import Flask, request, jsonify
import face_recognition
import numpy as np
import pickle
from PIL import Image
from io import BytesIO
import firebase_admin
from firebase_admin import credentials, firestore
from datetime import datetime
import threading
import requests as req
from zeroconf import Zeroconf, ServiceInfo
import socket

app = Flask(__name__)

# الاتصال بقاعدة بيانات Firebase
cred = credentials.Certificate("vionex-absence-sytem-firebase-adminsdk-fbsvc-eae44dcd7a.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

# تحميل بصمات الوجوه المحفوظة
with open("encodings.pkl", "rb") as f:
    known_encodings, known_names = pickle.load(f)

# المادة الحالية اللي الدكتور اختارها
current_subject = ""
student_codes = {}

print("✅ AI Server is Ready!")

# ===== تحديث البصمات تلقائياً كل ساعة =====
def update_encodings():
    while True:
        try:
            print("🔄 Updating face encodings...")
            students = db.collection("students").get()
            new_encodings = []
            new_names = []
            new_codes = {}

            for student in students:
                data = student.to_dict()
                name = data.get("name", {}).get("name_en", student.id)
                image_url = data.get("image", None)
                code = data.get("student_code", "")

                if not image_url or image_url == "url ":
                    continue
                try:
                    response = req.get(image_url)
                    image = Image.open(BytesIO(response.content)).convert("RGB")
                    image_array = np.array(image)
                    encodings = face_recognition.face_encodings(image_array)
                    if encodings:
                        new_encodings.append(encodings[0])
                        new_names.append(name)
                        new_codes[name] = code
                        print(f"✅ Updated: {name}")
                except:
                    continue

            if new_encodings:
                global known_encodings, known_names, student_codes
                known_encodings = new_encodings
                known_names = new_names
                student_codes = new_codes
                with open("encodings.pkl", "wb") as f:
                    pickle.dump((known_encodings, known_names), f)
                print(f"✅ Total updated: {len(new_names)} students")

        except Exception as e:
            print(f"❌ Update error: {e}")

        threading.Event().wait(3600)

threading.Thread(target=update_encodings, daemon=True).start()

# ===== تسجيل السيرفر على الشبكة باسم ثابت =====
def register_mdns():
    try:
        zeroconf = Zeroconf()
        ip = socket.gethostbyname(socket.gethostname())
        info = ServiceInfo(
            "_http._tcp.local.",
            "vionex._http._tcp.local.",
            addresses=[socket.inet_aton(ip)],
            port=5000,
        )
        zeroconf.register_service(info)
        print("✅ Server registered: vionex.local:5000")
    except Exception as e:
        print(f"⚠️ mDNS error: {e} - Server running normally")

register_mdns()

# ===== API: Flutter بتبعت المادة لما الدكتور يضغط START =====
@app.route('/set_subject', methods=['POST'])
def set_subject():
    global current_subject
    data = request.get_json()
    current_subject = data.get("subject", "")
    print(f"📚 Subject set to: {current_subject}")
    return jsonify({"status": "ok", "subject": current_subject}), 200

# ===== API الرئيسي: استقبال الصورة والتعرف على الوجه =====
@app.route('/recognize', methods=['POST'])
def recognize():
    print("🔥 Image Received")
    image = None

    # استقبل الصورة كـ raw bytes من ESP32
    if request.data:
        try:
            image = Image.open(BytesIO(request.data)).convert("RGB")
        except:
            return jsonify({"error": "Invalid image format"}), 400

    # أو استقبلها كـ form-data
    elif 'image' in request.files:
        file = request.files['image']
        image = Image.open(BytesIO(file.read())).convert("RGB")

    else:
        return jsonify({"error": "No image received"}), 400

    # حول الصورة لـ array
    image_array = np.array(image)

    # ابحث عن وجوه في الصورة
    face_locations = face_recognition.face_locations(image_array)
    face_encodings = face_recognition.face_encodings(image_array, face_locations)

    # لو مفيش وجه
    if len(face_encodings) == 0:
        return jsonify({"name": "unknown", "message": "No face detected"}), 200

    # قارن الوجه بالبصمات المحفوظة
    for face_encoding in face_encodings:
        matches = face_recognition.compare_faces(known_encodings, face_encoding)
        distances = face_recognition.face_distance(known_encodings, face_encoding)
        best_match_index = np.argmin(distances)

        if matches[best_match_index]:
            name = known_names[best_match_index]
            code = student_codes.get(name, "")

            # اكتب في live_scans عشان Flutter تشوفه
            db.collection("live_scans").add({
                "name": name,
                "student_code": code,
                "subject": current_subject,
                "timestamp": datetime.now(),
            })

            print(f"✅ Recognized: {name} - Subject: {current_subject}")

            return jsonify({
                "name": name,
                "status": "present"
            }), 200

    # لو الوجه مش معروف
    return jsonify({
        "name": "unknown",
        "status": "unknown"
    }), 200

# ===== تشغيل السيرفر =====
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)