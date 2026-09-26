import re

# Keywords to detect diagnosis
DIAGNOSIS_KEYWORDS = [
    "fever", "cold", "cough", "infection", "viral", "bacterial",
    "pain", "fracture", "sprain", "allergy", "diabetes", "hypertension",
    "asthma", "anxiety", "depression", "injury", "wound", "rash",
    "vomiting", "diarrhea", "constipation", "migraine", "fatigue"
]

# Keywords to detect instructions
INSTRUCTION_KEYWORDS = [
    "rest", "drink", "avoid", "follow", "review", "return",
    "consult", "apply", "eat", "sleep", "exercise", "walk",
    "increase", "decrease", "stop", "continue", "monitor"
]

# Keywords to detect follow up
FOLLOWUP_KEYWORDS = [
    "review", "follow up", "follow-up", "revisit", "return",
    "check", "after", "days", "weeks", "months"
]

# Keywords to detect lab tests
LAB_KEYWORDS = [
    "cbc", "blood test", "urine test", "x-ray", "xray", "mri",
    "ct scan", "ultrasound", "ecg", "eeg", "biopsy", "culture",
    "report", "test", "investigation", "lab", "pathology"
]


def _has_word(text: str, word: str) -> bool:
    """Whole-word match, not substring — plain `word in text` would let
    "rash" match inside "Maharashtra", "od" match inside "food", etc."""
    return re.search(rf'\b{re.escape(word)}\b', text, re.IGNORECASE) is not None


def detect_diagnosis(text: str) -> str:
    found = []
    for keyword in DIAGNOSIS_KEYWORDS:
        if _has_word(text, keyword):
            # Find the sentence containing the keyword
            for line in text.split("\n"):
                if _has_word(line, keyword) and line.strip():
                    found.append(line.strip())
                    break
    return found[0] if found else ""


def detect_instructions(text: str) -> list:
    instructions = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if any(_has_word(line, keyword) for keyword in INSTRUCTION_KEYWORDS):
            instructions.append(line)
    return instructions[:5]


def detect_followup(text: str) -> str:
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if any(_has_word(line, keyword) for keyword in FOLLOWUP_KEYWORDS):
            return line
    return ""


def detect_lab_tests(text: str) -> list:
    tests = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        if any(_has_word(line, keyword) for keyword in LAB_KEYWORDS):
            tests.append(line)
    return tests


def generate_summary(medicines: list, cleaned_text: str, prescription_date=None) -> str:
    summary_lines = []
    summary_lines.append("📋 Document Summary\n")
    summary_lines.append("─" * 40)

    if prescription_date:
        summary_lines.append(f"\n📅 Prescription Date: {prescription_date.strftime('%d %B %Y')}")

    # Detect diagnosis
    diagnosis = detect_diagnosis(cleaned_text)
    if diagnosis:
        summary_lines.append(f"\n🔍 Diagnosis / Condition:")
        summary_lines.append(f"   {diagnosis}")

    # Medicines section
    if medicines:
        summary_lines.append(f"\n💊 Medicines Prescribed: {len(medicines)}\n")
        for i, med in enumerate(medicines, 1):
            name = med.get("name", "Unknown")
            form = med.get("form", "")
            dosage = med.get("dosage", "")
            frequency = med.get("frequency", "")
            duration = med.get("duration", "")

            line = f"{i}. {form} {name}".strip()
            summary_lines.append(line)

            if dosage:
                summary_lines.append(f"   • Dose: {dosage}")
            if frequency:
                summary_lines.append(f"   • When: {frequency}")
            if duration:
                summary_lines.append(f"   • For: {duration}")
    else:
        summary_lines.append("\n💊 No medicines prescribed")

    # Lab tests
    lab_tests = detect_lab_tests(cleaned_text)
    if lab_tests:
        summary_lines.append(f"\n🧪 Lab Tests / Investigations:")
        for test in lab_tests:
            summary_lines.append(f"   • {test}")

    # Instructions
    instructions = detect_instructions(cleaned_text)
    if instructions:
        summary_lines.append(f"\n📝 Doctor's Instructions:")
        for instruction in instructions:
            summary_lines.append(f"   • {instruction}")

    # Follow up
    followup = detect_followup(cleaned_text)
    if followup:
        summary_lines.append(f"\n📅 Follow Up:")
        summary_lines.append(f"   {followup}")

    # If nothing was detected at all
    if not medicines and not diagnosis and not instructions and not lab_tests:
        summary_lines.append("\n📄 This appears to be a general document.")
        summary_lines.append("   No medicines, diagnosis or instructions detected.")
        summary_lines.append("   Please review the original document.")

    summary_lines.append("\n" + "─" * 40)
    summary_lines.append("⚠️  Always follow your doctor's advice.")

    return "\n".join(summary_lines)
def generate_full_summary(medicines: list, cleaned_text: str, prescription_date=None) -> dict:
    from app.services.ai_service import generate_ai_description

    # Structured summary
    structured = generate_summary(medicines, cleaned_text, prescription_date)

    # Detect diagnosis for AI
    diagnosis = detect_diagnosis(cleaned_text)

    # AI plain language description
    ai_description = generate_ai_description(medicines, cleaned_text, diagnosis, prescription_date)

    return {
        "structured_summary": structured,
        "ai_description": ai_description
    }