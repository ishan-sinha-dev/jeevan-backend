from datetime import datetime, timezone

from app.utils.clock import utcnow


def test_utcnow_is_current_utc_without_timezone_info():
    now = utcnow()

    assert now.tzinfo is None
    assert abs((datetime.now(timezone.utc).replace(tzinfo=None) - now).total_seconds()) < 5
