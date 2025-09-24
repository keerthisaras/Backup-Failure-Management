import random
from db.database import get_connection
from openai import OpenAI
import os
from datetime import datetime

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None

TICKET_STATUSES = ["Open", "In Progress", "Resolved", "Closed"]


def ai_decide_backup(reason: str) -> bool:
    """
    Decide if backup should restart automatically
    """
    if client:
        try:
            prompt = f"A ticket resolved. Reason: {reason}. Restart backup? Reply YES/NO."
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=5,
                temperature=0
            )
            answer = response.choices[0].message.content.strip().upper()
            return "YES" in answer
        except:
            pass
    # fallback
    restart_reasons = ["Timeout", "Network Error"]
    return any(r.lower() in reason.lower() for r in restart_reasons)


def generate_dashboard_summary():
    """
    Fallback local summary if AI fails.
    """
    conn = get_connection()
    cursor = conn.cursor()
    total_devices = cursor.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    active_tickets = \
    cursor.execute("SELECT COUNT(*) FROM device_tickets WHERE status NOT IN ('Resolved','Closed')").fetchone()[0]
    resolved_tickets = cursor.execute("SELECT COUNT(*) FROM device_tickets WHERE status='Resolved'").fetchone()[0]
    failed_devices = cursor.execute("SELECT COUNT(*) FROM devices WHERE status='Failed'").fetchone()[0]
    conn.close()

    phrases = [f"{total_devices} devices under monitoring"]
    if active_tickets: phrases.append(f"{active_tickets} tickets require attention")
    if resolved_tickets: phrases.append(f"{resolved_tickets} issues resolved")
    if failed_devices: phrases.append(f"{failed_devices} devices failed recently")

    intros = ["Currently,", "At a glance,", "Dashboard update:"]
    endings = ["Overall system status is stable.", "Operations proceeding smoothly.",
               "Immediate attention may be needed."]

    import random
    return f"{random.choice(intros)} {', '.join(phrases)}. {random.choice(endings)}"
