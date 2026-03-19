import firebase_admin
from firebase_admin import storage
from app.core.config import settings
import uuid
from datetime import datetime, timedelta


def upload_prescription_image(file_bytes: bytes, file_type: str, user_id: str) -> str:
    ext = file_type.split("/")[-1]
    filename = f"prescriptions/{user_id}/{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext}"

    bucket = storage.bucket(settings.FIREBASE_STORAGE_BUCKET)
    blob = bucket.blob(filename)
    blob.upload_from_string(file_bytes, content_type=file_type)

    # Store the path — not a public URL
    return filename


def get_prescription_url(filename: str, expiry_minutes: int = 60) -> str:
    bucket = storage.bucket(settings.FIREBASE_STORAGE_BUCKET)
    blob = bucket.blob(filename)

    # Generate signed URL valid for 60 minutes
    url = blob.generate_signed_url(
        expiration=timedelta(minutes=expiry_minutes),
        method="GET"
    )
    return url


def delete_prescription_image(filename: str) -> bool:
    try:
        bucket = storage.bucket(settings.FIREBASE_STORAGE_BUCKET)
        blob = bucket.blob(filename)
        blob.delete()
        return True
    except Exception as e:
        print(f"Error deleting file: {str(e)}")
        return False