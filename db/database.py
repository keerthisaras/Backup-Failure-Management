import sqlite3
import pandas as pd
import json
from datetime import datetime

DB_FILE = "devices.db"


def get_connection():
    # check_same_thread=False allows multi-thread access
    # isolation_level=None enables autocommit mode
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, isolation_level=None)
    conn.execute("PRAGMA journal_mode=WAL;")  # Write-Ahead Logging allows concurrent reads/writes
    return conn

def generate_ticket_id():
    """
    Generate a unique ticket ID based on current timestamp.
    Format: TF_ddmmHHMMSSffffff
    Example: TF_2309153045123456
    """
    now = datetime.now()
    return f"TF_{now.strftime('%d%m%H%M%S%f')}"

# ----- Tickets -----
def create_ticket(device_id, device_name, reason, severity="High", status="Open"):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        ticket_id = generate_ticket_id()
        while cursor.execute("SELECT 1 FROM device_tickets WHERE ticket_id=?", (ticket_id,)).fetchone():
            ticket_id = generate_ticket_id()

        summary = f"Backup Failed on {device_name} due to {reason}"
        created_at = updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute("""
            INSERT INTO device_tickets (ticket_id, summary, device_id, device_ids, reason, severity, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticket_id, summary, device_id, json.dumps([device_id]), reason, severity, status, created_at, updated_at))
        conn.commit()
    finally:
        conn.close()

    return ticket_id

def fetch_tickets():
    conn = get_connection()
    query = """
    SELECT ticket_id, summary, device_id, device_ids, reason, severity, status, created_at, updated_at
    FROM device_tickets
    ORDER BY created_at DESC
    """
    df = pd.read_sql_query(query, conn)

    # Convert JSON list to string
    def format_device_ids(ids_json):
        try:
            return ", ".join([str(d) for d in json.loads(ids_json)])
        except:
            return ids_json

    df['Linked Devices'] = df['device_ids'].apply(format_device_ids)
    conn.close()
    return df


def fetch_recent_tickets(limit=5):
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT ticket_id, summary, reason, severity, status, created_at FROM device_tickets ORDER BY created_at DESC LIMIT ?",
        conn, params=(limit,)
    )
    conn.close()
    return df


def fetch_severity_distribution():
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT severity AS Severity, COUNT(*) AS Count FROM device_tickets GROUP BY severity", conn
    )
    conn.close()
    return df


# ----- Devices -----
def fetch_devices(search=None, status_filter=None):
    conn = get_connection()
    base = "SELECT * FROM devices"
    conditions, params = [], []
    if search:
        conditions.append("(device_name LIKE ? OR customer LIKE ? OR computer_name LIKE ?)")
        params += [f"%{search}%"] * 3
    if status_filter and status_filter != "All":
        conditions.append("status = ?")
        params.append(status_filter)
    if conditions:
        base += " WHERE " + " AND ".join(conditions)
    base += " ORDER BY id ASC"
    df = pd.read_sql_query(base, conn, params=params)
    conn.close()
    return df


def fetch_dashboard_data():
    conn = get_connection()
    cursor = conn.cursor()
    total_devices = cursor.execute("SELECT COUNT(*) FROM devices").fetchone()[0]
    active_tickets = \
    cursor.execute("SELECT COUNT(*) FROM device_tickets WHERE status NOT IN ('Resolved', 'Closed')").fetchone()[0]
    resolved_tickets = cursor.execute("SELECT COUNT(*) FROM device_tickets WHERE status='Resolved'").fetchone()[0]
    failures_logged = cursor.execute("SELECT COUNT(*) FROM device_tickets").fetchone()[0]
    conn.close()
    return total_devices, active_tickets, resolved_tickets, failures_logged


def fetch_failure_distribution():
    FAILURE_REASONS = ["Disk Full", "Network Error", "Auth Failure", "Timeout"]
    data = []
    conn = get_connection()
    cursor = conn.cursor()
    for reason in FAILURE_REASONS:
        count = cursor.execute("SELECT COUNT(*) FROM devices WHERE notes LIKE ?", (f"%{reason}%",)).fetchone()[0]
        data.append({"Failure Type": reason, "Count": count})
    conn.close()
    import pandas as pd
    return pd.DataFrame(data)
