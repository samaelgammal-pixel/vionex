import firebase_admin
from firebase_admin import credentials, firestore
import face_recognition
import requests
import numpy as np
import pickle
from io import BytesIO
from PIL import Image

# الاتصال بقاعدة بيانات Firebase باستخدام ملف المفتاح
cred = credentials.Certificate("vionex-absence-sytem-firebase-adminsdk-fbsvc-eae44dcd7a.json")
firebase_admin.initialize_app(cred)
db = firestore.client()

# قوائم فارغة هتتملى ببصمات الوجوه وأسماء الطلاب
known_encodings = []
known_names = []

print("Loading students from Firebase...")

# جيب كل الطلاب من collection اسمها students
students = db.collection("students").get()

for student in students:
    data = student.to_dict()

    # جيب اسم الطالب بالانجليزي، لو مش موجود استخدم الـ ID
    name = data.get("name", {}).get("name_en", student.id)

    # جيب رابط صورة الطالب المخزن في Cloudinary
    image_url = data.get("image", None)

    # لو مفيش صورة تجاوز الطالب ده
    if not image_url or image_url == "url ":
        print(f"❌ No image for: {name}")
        continue

    try:
        # نزّل الصورة من Cloudinary
        response = requests.get(image_url)
        image = Image.open(BytesIO(response.content)).convert("RGB")
        image_array = np.array(image)

        # استخرج البصمة الرقمية للوجه من الصورة
        encodings = face_recognition.face_encodings(image_array)

        if encodings:
            # احفظ البصمة والاسم في القوائم
            known_encodings.append(encodings[0])
            known_names.append(name)
            print(f"✅ Encoded: {name}")
        else:
            # الصورة موجودة بس مفيش وجه فيها
            print(f"❌ No face found in image: {name}")

    except Exception as e:
        print(f"❌ Error in {name}: {e}")

# احفظ كل البصمات في ملف واحد عشان app.py يحملها
with open("encodings.pkl", "wb") as f:
    pickle.dump((known_encodings, known_names), f)

print(f"✅ Done! Encoded {len(known_names)} students.")