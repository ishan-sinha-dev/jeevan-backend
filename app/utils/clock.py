from datetime import datetime, timezone


def utcnow() -> datetime:
    """Current UTC time without timezone info, as the database columns store it.

    Replaces datetime.utcnow(), which Python has deprecated, while returning
    exactly the same kind of value so stored and compared times are unchanged.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
