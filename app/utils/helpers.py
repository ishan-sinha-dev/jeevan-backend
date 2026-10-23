def ordinal(n: int) -> str:
    """1 -> '1st', 2 -> '2nd', 3 -> '3rd', 4 -> '4th', 11-13 -> '11th'/'12th'/'13th'."""
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def visit_label(visit_number):
    """'2nd Visit', or None for a report that isn't tied to a doctor."""
    return f"{ordinal(visit_number)} Visit" if visit_number else None


def attach_visit_info(prescriptions: list) -> list:
    """Number a patient's doctor visits and hand the prescriptions back newest
    first — the order every prescription list in the app displays in.

    Visits are counted per doctor: a doctor's first prescription day is their
    "1st Visit", the next distinct day the "2nd Visit", and so on. Counting
    distinct days (not documents) keeps a multi-page prescription — uploaded as
    one record per page — a single visit. Prescriptions with no doctor get no
    visit number (None) and are just reports.

    Returns a list of (prescription, visit_number_or_None, visit_date) tuples.
    """
    def visit_date(p):
        return p.prescription_date or p.created_at

    by_doctor = {}
    for p in prescriptions:
        if getattr(p, "doctor_id", None):
            by_doctor.setdefault(p.doctor_id, []).append(p)

    numbers = {}
    for group in by_doctor.values():
        days = sorted({visit_date(p).date() for p in group})
        day_rank = {day: i for i, day in enumerate(days, start=1)}
        for p in group:
            numbers[p.id] = day_rank[visit_date(p).date()]

    ordered = sorted(prescriptions, key=visit_date, reverse=True)
    return [(p, numbers.get(p.id), visit_date(p)) for p in ordered]


if __name__ == "__main__":
    from collections import namedtuple
    from datetime import datetime

    P = namedtuple("P", ["id", "doctor_id", "prescription_date", "created_at"])
    prescriptions = [
        P(1, "rao", datetime(2026, 9, 20), None),
        P(2, "rao", datetime(2026, 8, 1), None),
        P(3, None, None, datetime(2026, 9, 25)),            # no doctor -> no visit number
        P(4, "sharma", datetime(2026, 9, 1), None),          # a different doctor starts at 1st
        P(5, "rao", datetime(2026, 9, 20, 15, 0), None),     # same day as #1 -> same visit (extra page)
    ]

    assert ordinal(1) == "1st" and ordinal(2) == "2nd" and ordinal(11) == "11th" and ordinal(21) == "21st"
    assert visit_label(None) is None and visit_label(2) == "2nd Visit"

    tagged = attach_visit_info(prescriptions)
    numbers = {p.id: n for p, n, _ in tagged}
    assert [p.id for p, _, _ in tagged] == [3, 5, 1, 4, 2]   # newest first
    assert numbers == {1: 2, 2: 1, 3: None, 4: 1, 5: 2}
    print("✅ helpers self-check passed")
