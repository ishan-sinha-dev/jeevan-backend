def generate_reminder_schedule(medicines: list, user_schedule: dict = None) -> list:
    reminders = []

    # Default times — will be replaced by user's personal schedule from Flutter
    default_schedule = {
        "wake_up":  "08:00 AM",
        "lunch":    "01:00 PM",
        "dinner":   "08:00 PM",
        "bedtime":  "10:00 PM",
    }

    # Use user's personal schedule if provided, otherwise use defaults
    schedule = user_schedule if user_schedule else default_schedule

    frequency_map = {
        "once daily":    [schedule["wake_up"]],
        "2 times daily": [schedule["wake_up"], schedule["dinner"]],
        "3 times daily": [schedule["wake_up"], schedule["lunch"], schedule["dinner"]],
        "4 times daily": [schedule["wake_up"], schedule["lunch"], schedule["dinner"], schedule["bedtime"]],
        "at bedtime":    [schedule["bedtime"]],
        "when required": [],
    }

    for med in medicines:
        name = med.get("name", "Unknown")
        form = med.get("form", "")
        dosage = med.get("dosage", "")
        frequency = med.get("frequency", "").lower()
        duration = med.get("duration", "")

        times = frequency_map.get(frequency, [schedule["wake_up"]])

        for time in times:
            reminders.append({
                "medicine_name": f"{form} {name}".strip(),
                "dosage": dosage,
                "time": time,
                "duration": duration,
                "title": f"Take {form} {name}".strip(),
                "message": f"Time to take {dosage} of {form} {name} — {frequency}".strip()
            })

    return reminders