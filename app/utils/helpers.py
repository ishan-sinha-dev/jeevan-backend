def ordinal(n: int) -> str:
    """1 -> '1st', 2 -> '2nd', 3 -> '3rd', 4 -> '4th', 11-13 -> '11th'/'12th'/'13th'."""
    if 10 <= n % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def attach_visit_info(prescriptions: list) -> list:
    """Number a patient's prescriptions as visits, in the order the medicines
    were actually prescribed (not upload order), and hand them back newest
    visit first — the order every prescription list in the app displays in.

    Each prescription is one visit by definition: it's one uploaded document.
    Returns a list of (prescription, visit_number, visit_date) tuples.
    """
    def visit_date(p):
        return p.prescription_date or p.created_at

    ordered = sorted(prescriptions, key=visit_date)
    tagged = [(p, i, visit_date(p)) for i, p in enumerate(ordered, start=1)]
    tagged.reverse()
    return tagged


if __name__ == "__main__":
    from collections import namedtuple
    from datetime import datetime

    P = namedtuple("P", ["id", "prescription_date", "created_at"])
    prescriptions = [
        P(1, datetime(2026, 9, 20), None),
        P(2, datetime(2026, 8, 1), None),
        P(3, None, datetime(2026, 9, 25)),  # no OCR date -> falls back to created_at
    ]

    assert ordinal(1) == "1st" and ordinal(2) == "2nd" and ordinal(11) == "11th" and ordinal(21) == "21st"

    tagged = attach_visit_info(prescriptions)
    assert [p.id for p, _, _ in tagged] == [3, 1, 2]  # newest visit first
    assert [n for _, n, _ in tagged] == [3, 2, 1]      # 1st visit = earliest
    print("✅ helpers self-check passed")
