import threading, time, random, json
from datetime import datetime
from db.database import get_connection, create_ticket
from model.prediction import predict_failure
from utils.helpers import ai_decide_backup

AUTO_FAIL_INTERVAL = 300  # 5 min

AUTO_UPDATE_INTERVAL = 30  # seconds
TICKET_UPDATE_OPEN_SECONDS = 60
TICKET_UPDATE_PROGRESS_SECONDS = 180

def auto_fail_devices():
        """
        Periodically fail random devices that are not already failed/aborted.
        Creates tickets automatically.
        Thread-safe for SQLite.
        """
        while True:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                devices = cursor.execute(
                    "SELECT id, device_name, status, notes FROM devices WHERE status NOT IN ('Failed','Aborted')"
                ).fetchall()

                if devices:
                    device_id, device_name, status, notes = random.choice(devices)
                    reason, severity = predict_failure(device_name, notes)

                    # Update device status
                    cursor.execute("UPDATE devices SET status='Failed', notes=? WHERE id=?", (reason, device_id))
                    conn.commit()

                    # Check if a ticket already exists
                    existing_ticket = cursor.execute(
                        "SELECT ticket_id, device_ids FROM device_tickets WHERE reason=? AND status!='Resolved'",
                        (reason,)
                    ).fetchone()

                    if existing_ticket:
                        ticket_id, device_ids_json = existing_ticket
                        try:
                            device_ids = json.loads(device_ids_json)
                        except:
                            device_ids = []
                        if device_id not in device_ids:
                            device_ids.append(device_id)
                            cursor.execute(
                                "UPDATE device_tickets SET device_ids=?, updated_at=? WHERE ticket_id=?",
                                (json.dumps(device_ids), datetime.now().strftime("%Y-%m-%d %H:%M:%S"), ticket_id)
                            )
                            conn.commit()
                    else:
                        create_ticket(device_id, device_name, reason, severity, "Open")
            except Exception as e:
                print(f"[Auto Fail Error] {e}")
            finally:
                conn.close()

            time.sleep(AUTO_FAIL_INTERVAL)

def start_auto_fail_thread():
    thread = threading.Thread(target=auto_fail_devices, daemon=True)
    thread.start()

def auto_update_ticket_status():
        """
        Automatically updates ticket status in a thread-safe manner:
        Open -> In Progress -> Resolved
        Resolving tickets may trigger backup decisions via AI.
        """
        while True:
            conn = get_connection()
            cursor = conn.cursor()
            try:
                now = datetime.now()

                # Step 1: Open → In Progress
                cursor.execute("SELECT ticket_id, created_at FROM device_tickets WHERE status='Open'")
                open_tickets = cursor.fetchall()
                for ticket_id, created_at in open_tickets:
                    created_time = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S")
                    if (now - created_time).total_seconds() > TICKET_UPDATE_OPEN_SECONDS:
                        cursor.execute(
                            "UPDATE device_tickets SET status='In Progress', updated_at=? WHERE ticket_id=?",
                            (now.strftime("%Y-%m-%d %H:%M:%S"), ticket_id)
                        )
                        conn.commit()

                # Step 2: In Progress → Resolved
                cursor.execute(
                    "SELECT ticket_id, created_at, device_ids, reason FROM device_tickets WHERE status='In Progress'")
                progress_tickets = cursor.fetchall()
                for ticket_id, created_at, device_ids_json, reason in progress_tickets:
                    created_time = datetime.strptime(created_at, "%Y-%m-%d %H:%M:%S")
                    if (now - created_time).total_seconds() > TICKET_UPDATE_PROGRESS_SECONDS:
                        # Update ticket status to Resolved
                        cursor.execute(
                            "UPDATE device_tickets SET status='Resolved', updated_at=? WHERE ticket_id=?",
                            (now.strftime("%Y-%m-%d %H:%M:%S"), ticket_id)
                        )
                        conn.commit()

                        # AI decides if backup should restart
                        if device_ids_json:
                            try:
                                device_ids = json.loads(device_ids_json)
                            except:
                                device_ids = []

                            restart = ai_decide_backup(reason)
                            for device_id in device_ids:
                                new_status = "Backup Restarted" if restart else "Awaiting Backup"
                                cursor.execute(
                                    "UPDATE devices SET status=? WHERE id=?", (new_status, device_id)
                                )
                            conn.commit()
            except Exception as e:
                print(f"[Auto Update Error] {e}")
            finally:
                conn.close()

            time.sleep(AUTO_UPDATE_INTERVAL)
