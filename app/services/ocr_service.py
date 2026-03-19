import os
from google.cloud import vision
from app.core.config import settings

os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.GOOGLE_CLOUD_CREDENTIALS_PATH

def extract_text_from_image(image_path: str) -> str:
    client = vision.ImageAnnotatorClient()

    with open(image_path, "rb") as image_file:
        content = image_file.read()

    image = vision.Image(content=content)

    response = client.document_text_detection(image=image)

    if response.error.message:
        raise Exception(f"Vision API error: {response.error.message}")

    full_text = response.full_text_annotation.text
    return full_text if full_text else ""


def extract_text_from_bytes(image_bytes: bytes) -> str:
    client = vision.ImageAnnotatorClient()

    image = vision.Image(content=image_bytes)

    response = client.document_text_detection(image=image)

    if response.error.message:
        raise Exception(f"Vision API error: {response.error.message}")

    full_text = response.full_text_annotation.text
    return full_text if full_text else ""