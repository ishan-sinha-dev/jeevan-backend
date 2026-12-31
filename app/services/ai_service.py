from google import genai
from groq import Groq
from app.core.config import settings

# Summaries try Groq first, then Gemini, then the plain description below.
# A provider with no key in .env is skipped rather than failing at startup.
groq_client = Groq(api_key=settings.GROQ_API_KEY, timeout=20.0) if settings.GROQ_API_KEY else None
gemini_client = genai.Client(api_key=settings.GEMINI_API_KEY) if settings.GEMINI_API_KEY else None

# Google retires Gemini models without much warning (gemini-2.0-flash now returns 404).
GEMINI_MODEL = "gemini-3.8-flash"

print(f"✅ AI summary providers: Groq {'ready' if groq_client else 'not configured'}, "
      f"Gemini {'ready' if gemini_client else 'not configured'}")


def _ask_groq(prompt: str) -> str:
    response = groq_client.chat.completions.create(
        model=settings.GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


def _ask_gemini(prompt: str) -> str:
    response = gemini_client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
    return response.text


def generate_ai_description(medicines: list, cleaned_text: str, diagnosis: str = "", prescription_date=None) -> str:
    if not medicines and not cleaned_text:
        return "Unable to generate description — no content found."

    date_str = prescription_date.strftime("%d %B %Y") if prescription_date else None
    date_prefix = f"Prescription dated {date_str}: " if date_str else ""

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

    date_line = f"Prescription date: {date_str}\n" if date_str else ""
    prompt = f"""You are a helpful medical assistant.
A doctor has written a prescription for a patient in India.
Explain this prescription in simple, friendly English that any patient can understand.
Keep it to 3-4 sentences maximum. Be warm and reassuring.
{date_line}
Medicines prescribed:
{medicine_text}

Diagnosis: {diagnosis if diagnosis else 'not explicitly mentioned'}

Write a simple explanation for the patient:"""

    providers = []
    if groq_client:
        providers.append(("Groq", _ask_groq))
    if gemini_client:
        providers.append(("Gemini", _ask_gemini))

    for name, ask in providers:
        try:
            text = (ask(prompt) or "").strip()
            if text:
                # Prefix deterministically rather than trusting the model to mention
                # the date on its own — the app needs it to always be there.
                return date_prefix + text
            print(f"⚠️ {name} returned an empty summary, trying the next option")
        except Exception as e:
            # Say why in the server log, otherwise an expired key, exhausted
            # credits or a retired model all look like "the summary just got plainer".
            print(f"⚠️ {name} summary failed, trying the next option: {type(e).__name__}: {str(e)[:200]}")

    # Fallback — generate basic description without AI
    return generate_basic_description(medicines, prescription_date)


def generate_basic_description(medicines: list, prescription_date=None) -> str:
    date_str = prescription_date.strftime("%d %B %Y") if prescription_date else None
    date_prefix = f"Prescription dated {date_str}: " if date_str else ""

    if not medicines:
        return "Please follow your doctor's instructions carefully."

    med_count = len(medicines)
    lines = []
    lines.append(f"{date_prefix}Your doctor has prescribed {med_count} medicine{'s' if med_count > 1 else ''} for you.")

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