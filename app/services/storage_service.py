from app.core.supabase_client import supabase
from app.core.config import settings
import uuid
from datetime import datetime


def upload_prescription_image(file_bytes: bytes, file_type: str, user_id: str) -> str:
    ext = file_type.split("/")[-1]
    filename = f"prescriptions/{user_id}/{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.{ext}"

    supabase.storage.from_(settings.SUPABASE_STORAGE_BUCKET).upload(
        path=filename,
        file=file_bytes,
        file_options={"content-type": file_type},
    )

    # Store the path — not a public URL
    return filename


def get_prescription_url(filename: str, expiry_minutes: int = 60) -> str:
    # Generate signed URL valid for 60 minutes
    result = supabase.storage.from_(settings.SUPABASE_STORAGE_BUCKET).create_signed_url(
        filename, expiry_minutes * 60
    )
    return result["signedURL"]


def delete_prescription_image(filename: str) -> bool:
    try:
        supabase.storage.from_(settings.SUPABASE_STORAGE_BUCKET).remove([filename])
        return True
    except Exception as e:
        print(f"Error deleting file: {str(e)}")
        return False
