from google import genai
from app.core.config import settings

client = genai.Client(api_key=settings.GEMINI_API_KEY)


print("✅ Gemini AI ready")


def generate_ai_description(medicines: list, cleaned_text: str, diagnosis: str = "") -> str:
    if not medicines and not cleaned_text:
        return "Unable to generate description — no content found."

    medicine_lines = []
    for med in medicines:
        name = med.get("name", "")
        form = med.get("form", "")
        dosage = med.get("dosage", "")
        frequency = med.get("frequency", "")
        duration = med.get("duration", "")
        medicine_lines.append(
            f"{form} {name} {dosage} {frequency} {duration}".strip()
        )

    medicine_text = "\n".join(
        f"- {line}" for line in medicine_lines
    ) if medicine_lines else "no medicines prescribed"

    prompt = f"""You are a helpful medical assistant.
A doctor has written a prescription for a patient in India.
Explain this prescription in simple, friendly English that any patient can understand.
Keep it to 3-4 sentences maximum. Be warm and reassuring.

Medicines prescribed:
{medicine_text}

Diagnosis: {diagnosis if diagnosis else 'not explicitly mentioned'}

Write a simple explanation for the patient:"""

    try:
        response = client.models.generate_content(
            model="gemini-2.0-flash",
            contents=prompt
        )
        return response.text.strip()
    except Exception as e:
        # Fallback — generate basic description without AI
        return generate_basic_description(medicines)


def generate_basic_description(medicines: list) -> str:
    if not medicines:
        return "Please follow your doctor's instructions carefully."

    med_count = len(medicines)
    lines = []
    lines.append(f"Your doctor has prescribed {med_count} medicine{'s' if med_count > 1 else ''} for you.")

    for med in medicines:
        name = med.get("name", "")
        form = med.get("form", "")
        dosage = med.get("dosage", "")
        frequency = med.get("frequency", "")
        duration = med.get("duration", "")

        line = f"Take {form} {name}".strip()
        if dosage:
            line += f" {dosage}"
        if frequency:
            line += f", {frequency}"
        if duration:
            line += f", {duration}"
        line += "."
        lines.append(line)

    lines.append("Please follow your doctor's advice and complete the full course of medicines.")
    return " ".join(lines)