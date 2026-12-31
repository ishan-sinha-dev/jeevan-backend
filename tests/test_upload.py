import inspect

import pytest

import app.api.upload as upload_api
from app.models.models import Prescription

JPEG = ("scan.jpg", b"\xff\xd8fake-jpeg-bytes", "image/jpeg")


@pytest.fixture()
def pipeline(monkeypatch):
    """Stands in for storage, OCR and the AI summary. Records what was stored
    and what was deleted so tests can check nothing is left behind."""
    state = {"stored": [], "deleted": [], "ocr_error": None}

    def fake_store(file_bytes, file_type, user_id):
        path = f"prescriptions/{user_id}/file{len(state['stored'])}.jpg"
        state["stored"].append(path)
        return path

    def fake_ocr(image_bytes):
        if state["ocr_error"]:
            raise state["ocr_error"]
        return "Tab Paracetamol 500mg 1-0-1 x 3 days"

    monkeypatch.setattr(upload_api, "upload_prescription_image", fake_store)
    monkeypatch.setattr(upload_api, "get_prescription_url", lambda path: f"https://signed/{path}")
    monkeypatch.setattr(upload_api, "delete_prescription_image",
                        lambda path: state["deleted"].append(path) or True, raising=False)
    monkeypatch.setattr(upload_api, "extract_text_from_bytes", fake_ocr)
    monkeypatch.setattr(upload_api, "generate_full_summary",
                        lambda *a, **k: {"structured_summary": "s", "ai_description": "d"})
    return state


def test_a_photo_uploads_and_is_saved(client, db, pipeline):
    res = client.post("/upload/prescription", files={"file": JPEG})

    assert res.status_code == 200
    assert db.query(Prescription).count() == 1
    assert len(pipeline["stored"]) == 1


def test_pdfs_are_refused_with_a_clear_message(client, db, pipeline):
    res = client.post("/upload/prescription",
                      files={"file": ("scan.pdf", b"%PDF-1.4", "application/pdf")})

    assert res.status_code == 400
    assert "photo" in res.json()["detail"].lower()
    assert pipeline["stored"] == []
    assert db.query(Prescription).count() == 0


def test_an_oversized_file_is_refused_before_anything_is_stored(client, db, pipeline):
    too_big = b"\xff\xd8" + b"0" * upload_api.MAX_UPLOAD_BYTES

    res = client.post("/upload/prescription", files={"file": ("big.jpg", too_big, "image/jpeg")})

    assert res.status_code == 413
    assert pipeline["stored"] == []
    assert db.query(Prescription).count() == 0


def test_a_file_exactly_at_the_limit_is_accepted(client, pipeline):
    at_limit = b"0" * upload_api.MAX_UPLOAD_BYTES

    res = client.post("/upload/prescription", files={"file": ("ok.jpg", at_limit, "image/jpeg")})

    assert res.status_code == 200


def test_an_empty_file_is_refused(client, pipeline):
    res = client.post("/upload/prescription", files={"file": ("empty.jpg", b"", "image/jpeg")})

    assert res.status_code == 400
    assert pipeline["stored"] == []


def test_nothing_is_stored_when_the_photo_cannot_be_read(client, db, pipeline):
    pipeline["ocr_error"] = RuntimeError("vision is down")

    res = client.post("/upload/prescription", files={"file": JPEG})

    assert res.status_code == 500
    assert pipeline["stored"] == []
    assert db.query(Prescription).count() == 0


def test_the_stored_photo_is_removed_when_saving_fails(client, db, pipeline, monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("database is down")

    monkeypatch.setattr(upload_api, "get_or_create_doctor", broken)

    res = client.post("/upload/prescription", files={"file": JPEG}, data={"doctor_name": "Dr Rao"})

    assert res.status_code == 500
    assert len(pipeline["stored"]) == 1
    assert pipeline["deleted"] == pipeline["stored"]
    assert db.query(Prescription).count() == 0


def test_slow_reading_work_does_not_block_other_requests(client, pipeline, monkeypatch):
    """OCR and the AI summary take seconds. They must run on a worker thread,
    not on the server's event loop, or every other request waits behind them."""
    import asyncio
    seen = {}

    def ocr_checking_thread(image_bytes):
        try:
            asyncio.get_running_loop()
            seen["on_event_loop"] = True
        except RuntimeError:
            seen["on_event_loop"] = False
        return "Tab Paracetamol 500mg 1-0-1 x 3 days"

    monkeypatch.setattr(upload_api, "extract_text_from_bytes", ocr_checking_thread)

    res = client.post("/upload/prescription", files={"file": JPEG})

    assert res.status_code == 200
    assert seen == {"on_event_loop": False}
