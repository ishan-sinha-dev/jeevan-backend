import firebase_admin
from firebase_admin import credentials, auth, storage
from app.core.config import settings
import os


def initialize_firebase():
    if not firebase_admin._apps:
        cred_path = os.path.abspath(settings.FIREBASE_CREDENTIALS_PATH)
        cred = credentials.Certificate(cred_path)
        firebase_admin.initialize_app(cred, {
            "storageBucket": settings.FIREBASE_STORAGE_BUCKET
        })
        print("✅ Firebase initialized successfully")


def verify_firebase_token(token: str):
    try:
        decoded_token = auth.verify_id_token(token)
        return decoded_token
    except Exception as e:
        return None