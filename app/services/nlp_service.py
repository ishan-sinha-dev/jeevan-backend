import spacy
import re
from datetime import datetime

nlp = spacy.load("en_core_web_sm")

CORRECTIONS = {
    "Sme": "5ml",
    "Sml": "5ml",
    "stoly": "3 times daily",
    "TDS": "3 times daily",
    "tds": "3 times daily",
    "BD":  "2 times daily",
    "bd":  "2 times daily",
    "OD":  "once daily",
    "od":  "once daily",
    "HS":  "at bedtime",
    "hs":  "at bedtime",
    "QID": "4 times daily",
    "qid": "4 times daily",
    "SOS": "when required",
    "sos": "when required",
    "Syp.": "Syrup",
    "Tab.": "Tablet",
    "Cap.": "Capsule",
    "Inj.": "Injection",
    "x 1d": "for 1 day",
    "x 2d": "for 2 days",
    "x 3d": "for 3 days",
    "x 4d": "for 4 days",
    "x 5d": "for 5 days",
    "x 6d": "for 6 days",
    "x 7d": "for 7 days",
    "x5d.": "for 5 days",
    "x 10d": "for 10 days",
    "x 14d": "for 14 days",
    "x 30d": "for 30 days",
}

DOSAGE_PATTERN = re.compile(
    r'\b(\d+\s*ml|\d+\s*mg|\d+\s*mcg|\d+\s*g|\d+\s*drops?)\b', re.IGNORECASE
)

FREQUENCY_PATTERN = re.compile(
    r'\b(once daily|2 times daily|3 times daily|4 times daily|at bedtime|when required|every \d+ hours?)\b',
    re.IGNORECASE
)

DURATION_PATTERN = re.compile(
    r'\b(for \d+ days?|for \d+ weeks?|for \d+ months?)\b', re.IGNORECASE
)

MEDICINE_START = re.compile(
    r'^(Syrup|Tablet|Capsule|Injection|Syp\.|Tab\.|Cap\.|Inj\.)\s+([A-Za-z]+)', re.IGNORECASE
)

SKIP_WORDS = [
    "date", "signature", "hospital", "college", "university",
    "lavale", "pune", "maharashtra", "india", "tel", "patient",
    "centre", "research", "symbiosis", "base", "gram"
]

MONTH_MAP = {m.lower(): i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun",
     "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}

# DD/MM/YYYY, DD-MM-YY, DD.MM.YYYY — the numeric date format Indian
# prescriptions use on their "Date:" line.
NUMERIC_DATE_PATTERN = re.compile(r'\b(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})\b')

# "25 September 2026" / "25 Sep 2026"
TEXT_DATE_PATTERN = re.compile(r'\b(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b')


def extract_prescription_date(ocr_text: str):
    """Find the date written on the prescription itself. Prefers lines that
    mention "date" (that's where it actually appears), falls back to
    scanning the whole document. Returns a datetime, or None if nothing on
    the document parses as a date — callers should fall back to the upload
    time in that case."""
    date_lines = [line for line in ocr_text.split("\n") if "date" in line.lower()]

    for chunk in date_lines + [ocr_text]:
        match = NUMERIC_DATE_PATTERN.search(chunk)
        if match:
            day, month, year = int(match.group(1)), int(match.group(2)), int(match.group(3))
            if year < 100:
                year += 2000
            try:
                return datetime(year, month, day)
            except ValueError:
                pass

        match = TEXT_DATE_PATTERN.search(chunk)
        if match:
            month = MONTH_MAP.get(match.group(2)[:3].lower())
            if month:
                try:
                    return datetime(int(match.group(3)), month, int(match.group(1)))
                except ValueError:
                    pass

    return None


def clean_text(text: str) -> str:
    for shorthand, full in CORRECTIONS.items():
        text = text.replace(shorthand, full)
    return text


def extract_medicines(ocr_text: str) -> list:
    cleaned = clean_text(ocr_text)
    lines = [line.strip() for line in cleaned.split("\n") if line.strip()]
    medicines = []
    i = 0

    while i < len(lines):
        line = lines[i]

        # Check if this line starts with a medicine form
        match = MEDICINE_START.match(line)
        if match:
            medicine = {}
            medicine["form"] = match.group(1).replace(".", "").capitalize()
            medicine["name"] = match.group(2)

            # Skip if it's a known non-medicine word
            if any(word in medicine["name"].lower() for word in SKIP_WORDS):
                i += 1
                continue

            # Look ahead at next 2 lines for dosage, frequency, duration
            lookahead = " ".join(lines[i+1:i+3]) if i + 1 < len(lines) else ""

            dosage_match = DOSAGE_PATTERN.search(lookahead)
            if dosage_match:
                medicine["dosage"] = dosage_match.group(0)

            freq_match = FREQUENCY_PATTERN.search(lookahead)
            if freq_match:
                medicine["frequency"] = freq_match.group(0)

            dur_match = DURATION_PATTERN.search(lookahead)
            if dur_match:
                medicine["duration"] = dur_match.group(0)

            medicines.append(medicine)

        i += 1

    return medicines


def process_prescription(ocr_text: str) -> dict:
    cleaned_text = clean_text(ocr_text)
    medicines = extract_medicines(ocr_text)

    return {
        "cleaned_text": cleaned_text,
        "medicines": medicines,
        "medicine_count": len(medicines),
        "prescription_date": extract_prescription_date(ocr_text),
    }


if __name__ == "__main__":
    assert extract_prescription_date("Date: 25/09/2026\nSyrup Paracetamol") == datetime(2026, 9, 25)
    assert extract_prescription_date("Date: 5-9-26\n") == datetime(2026, 9, 5)
    assert extract_prescription_date("Prescription dated 25 September 2026") == datetime(2026, 9, 25)
    assert extract_prescription_date("Prescription dated 3 Sep 2026") == datetime(2026, 9, 3)
    assert extract_prescription_date("no date anywhere in this text") is None
    print("✅ extract_prescription_date self-check passed")