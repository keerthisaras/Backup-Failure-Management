import random
from openai import OpenAI
import os

FAILURE_REASONS = ["Disk Full", "Network Error", "Auth Failure", "Timeout"]

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None


def predict_failure(device_name, notes=""):
    if not client:
        return random.choice(FAILURE_REASONS), random.choice(["Low", "Medium", "High"])

    prompt = f"A device named '{device_name}' failed with notes: '{notes}'. Suggest reason from {FAILURE_REASONS} and severity."
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=50
        )
        text = response.choices[0].message.content.strip()
        reason = next((r for r in FAILURE_REASONS if r.lower() in text.lower()), "Backup Failed")
        severity = next((s for s in ["Low", "Medium", "High"] if s.lower() in text.lower()), "High")
        return reason, severity
    except Exception:
        return "Backup Failed", "High"
