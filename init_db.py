import sqlite3

DB_FILE = "devices.db"

def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Create devices table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS devices (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        device_name TEXT NOT NULL,
        computer_name TEXT,
        customer TEXT,
        device_type TEXT,
        active_data_sources INTEGER DEFAULT 0,
        selected_size TEXT,
        used_storage TEXT,
        status TEXT DEFAULT 'Healthy',
        errors INTEGER DEFAULT 0,
        notes TEXT
    )
    """)

    # Create tickets table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS device_tickets (
        ticket_id TEXT PRIMARY KEY,
        summary TEXT NOT NULL,
        device_ids TEXT,
        reason TEXT,
        severity TEXT,
        status TEXT DEFAULT 'Open',
        created_at TEXT,
        updated_at TEXT
    )
    """)

    conn.commit()
    conn.close()
    print("✅ Database initialized successfully!")

if __name__ == "__main__":
    init_db()
