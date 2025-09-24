import plotly.express as px
import streamlit as st
import math
import json
import time
import threading

from utils.helpers import ai_decide_backup, TICKET_STATUSES
from datetime import datetime
import pandas as pd
from model.prediction import predict_failure

from db.database import fetch_devices, fetch_dashboard_data, fetch_tickets,create_ticket, fetch_severity_distribution, fetch_failure_distribution, get_connection
from services.auto_tasks import start_auto_fail_thread, auto_fail_devices, auto_update_ticket_status
from utils.helpers import generate_dashboard_summary

st.set_page_config(page_title="Backup Failure Management", layout="wide")

# Start background thread
if "auto_fail_thread" not in st.session_state:
    start_auto_fail_thread()
    st.session_state["auto_fail_thread"] = True

# ---- Session Key for Refresh ----
if "refresh_key" not in st.session_state:
    st.session_state["refresh_key"] = 0

# ---- UI ----
if "auto_fail_thread" not in st.session_state:
    thread = threading.Thread(target=auto_fail_devices, daemon=True)
    thread.start()
    st.session_state["auto_fail_thread"] = True

if "auto_ticket_update_thread" not in st.session_state:
    update_thread = threading.Thread(target=auto_update_ticket_status, daemon=True)
    update_thread.start()
    st.session_state["auto_ticket_update_thread"] = True

# ----- DASHBOARD -----
tab1, tab2, tab3 = st.tabs(["Dashboard", "All Devices", "Ticketing"])

with tab1:
    col_title, col_refresh = st.columns([9.5, 0.5])
    with col_title:
        st.title("AgentAssist Dashboard")
    with col_refresh:
        if st.button("🔄", help="Refresh Dashboard Data", key="refresh_dashboard"):
            st.session_state["refresh_key"] += 1
            st.rerun()

    st.subheader("🤖 Dashboard Insights")
    st.info(generate_dashboard_summary())

    total_devices, active_tickets, resolved_tickets, failures_logged = fetch_dashboard_data()
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("🖥️ Total Devices", total_devices)
    col2.metric("🎫 Active Tickets", active_tickets)
    col3.metric("✅ Resolved Tickets", resolved_tickets)
    col4.metric("⚠️ Failures Logged", failures_logged)

    # Charts
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Ticket Severity Distribution")
        df_severity = fetch_severity_distribution()
        fig1 = px.bar(df_severity, x="Severity", y="Count", color="Severity", text="Count")
        st.plotly_chart(fig1, use_container_width=True)
    with c2:
        st.subheader("Failure Distribution")
        df_failures = fetch_failure_distribution()
        fig2 = px.bar(df_failures, x="Failure Type", y="Count", color="Failure Type", text="Count")
        st.plotly_chart(fig2, use_container_width=True)

with tab2:
    col_title, col_refresh = st.columns([9.5, 0.5])
    with col_title:
        st.header("All Devices")
    with col_refresh:
        if st.button("🔄", help="Refresh Devices List", key="refresh_devices"):
            st.session_state["refresh_key"] += 1
            st.rerun()

    # --- Filters ---
    c1, c2 = st.columns([3, 1])
    with c1:
        search = st.text_input("🔍 Search by Device, Computer or Customer")
    with c2:
        status_filter = st.selectbox("Filter by Status", ["All", "Failed", "Aborted", "Awaiting Backup", "Backup Restarted", "Backup Completed"])

    # --- Display Devices ---
    devices_df = fetch_devices(search, status_filter)
    st.dataframe(devices_df, use_container_width=True)

    # --- Add Device Form ---
    st.subheader("➕ Add Device")
    with st.expander("➕ Add Device", expanded=False):
        with st.form("add_device_form", clear_on_submit=True):
            device_name = st.text_input("Device Name *")
            computer_name = st.text_input("Computer Name *")
            customer = st.text_input("Customer *")
            device_type = st.selectbox("Device Type *", ["Workstation", "Server", "Laptop", "Other"])
            active_sources = st.number_input("Active Data Sources", min_value=0, max_value=20, step=1)
            selected_size = st.text_input("Selected Size *")
            used_storage = st.text_input("Used Storage")
            status = "Not_started"
            errors = st.number_input("Errors", min_value=0, max_value=1000, step=1)
            notes = st.text_area("Notes")

            if st.form_submit_button("Add Device"):
                missing_fields = []
                if not device_name.strip(): missing_fields.append("Device Name")
                if not computer_name.strip(): missing_fields.append("Computer Name")
                if not customer.strip(): missing_fields.append("Customer")
                if not device_type: missing_fields.append("Device Type")
                if not selected_size.strip(): missing_fields.append("Selected Size")

                if missing_fields:
                    st.error(f"⚠️ Please fill all mandatory fields: {', '.join(missing_fields)}")
                else:
                    conn = get_connection()
                    cursor = conn.cursor()
                    cursor.execute("""
                        INSERT INTO devices (device_name, computer_name, customer, device_type, active_data_sources, 
                                             selected_size, used_storage, status, errors, notes)
                        VALUES (?,?,?,?,?,?,?,?,?,?)""",
                                   (device_name, computer_name, customer, device_type, active_sources,
                                    selected_size, used_storage, status, errors, notes))
                    conn.commit()
                    conn.close()
                    st.success(f"✅ Device '{device_name}' added successfully!")
                    st.rerun()

    # --- Reset multiselect if needed ---
    if st.session_state.get("reset_fail_devices", False):
        st.session_state["fail_devices_multiselect"] = []
        st.session_state["reset_fail_devices"] = False

    # --- Trigger Device Failures ---
    st.subheader("⚠️ Trigger Device Failures")
    conn = get_connection()
    device_options = pd.read_sql_query("SELECT id, device_name FROM devices", conn)
    conn.close()

    selected_devices = st.multiselect(
        "Select devices to trigger manual fail",
        device_options["device_name"].tolist(),
        placeholder="Select devices"  # <- updated placeholder
    )

    # Disable button if no device is selected
    trigger_disabled = len(selected_devices) == 0

    if st.button("Trigger Failures", disabled=trigger_disabled):
        conn = get_connection()
        cursor = conn.cursor()
        for device_name in selected_devices:
            device = cursor.execute("SELECT id, notes FROM devices WHERE device_name=?", (device_name,)).fetchone()
            if device:
                device_id, notes = device
                reason, severity = predict_failure(device_name, notes)
                cursor.execute("UPDATE devices SET status='Failed', notes=? WHERE id=?", (reason, device_id))
                create_ticket(device_id, device_name, reason, severity, "Open")
        conn.commit()
        conn.close()
        # ✅ Use a placeholder to show the success message
        msg_placeholder = st.empty()
        msg_placeholder.success("💥 Failures triggered!")

        # Wait for 1 second so message is visible
        time.sleep(1)

        # Clear message and rerun
        msg_placeholder.empty()

        # ✅ Trigger multiselect reset
        st.session_state["reset_fail_devices"] = True

        st.rerun()

with tab3:
    col_title, col_refresh = st.columns([9.5, 0.5])
    with col_title:
        st.header("Ticketing")
    with col_refresh:
        if st.button("🔄", help="Refresh Tickets List", key="refresh_tickets"):
            st.session_state["refresh_key"] += 1
            st.rerun()

    tickets_placeholder = st.empty()

    def render_ticket_table():
        tickets = fetch_tickets()

        # --- Filters ---
        c1, c2 = st.columns(2)
        with c1:
            severity_filter = st.selectbox(
                "Filter by Severity",
                ["All"] + tickets['severity'].unique().tolist(),
                key="sev_filter"
            )
        with c2:
            status_filter = st.selectbox(
                "Filter by Status",
                ["All"] + tickets['status'].unique().tolist(),
                key="status_filter"
            )

        filtered_tickets = tickets.copy()
        if severity_filter != "All":
            filtered_tickets = filtered_tickets[filtered_tickets['severity'] == severity_filter]
        if status_filter != "All":
            filtered_tickets = filtered_tickets[filtered_tickets['status'] == status_filter]

        # --- Pagination ---
        PAGE_SIZE = 5
        total_tickets = len(filtered_tickets)
        total_pages = max(1, math.ceil(total_tickets / PAGE_SIZE))

        if "ticket_page" not in st.session_state:
            st.session_state.ticket_page = 1

        # --- Pagination controls ---
        col_left, col_right = st.columns([8, 2])
        with col_right:
            col_prev, col_info, col_next = st.columns([1.25, 0.75, 1.25])

            if st.session_state.ticket_page > 1:
                if col_prev.button("⬅️ Prev", key="prev_page"):
                    st.session_state.ticket_page -= 1

            if st.session_state.ticket_page < total_pages:
                if col_next.button("Next ➡️", key="next_page"):
                    st.session_state.ticket_page += 1

            col_info.markdown(
                f"<div style='text-align:center; line-height:40px;'>{st.session_state.ticket_page} / {total_pages}</div>",
                unsafe_allow_html=True
            )

        # --- Slice tickets ---
        start_idx = (st.session_state.ticket_page - 1) * PAGE_SIZE
        end_idx = start_idx + PAGE_SIZE
        page_tickets = filtered_tickets.iloc[start_idx:end_idx]

        # --- Render table ---
        with tickets_placeholder.container():
            headers = ["Ticket ID", "Summary", "Reason", "Severity", "Status", "Linked Devices", "Created At", "Updated At", "Update Status"]
            cols = st.columns(len(headers))
            for col, header in zip(cols, headers):
                col.markdown(f"**{header}**")

            updated = False
            conn = get_connection()
            cursor = conn.cursor()

            for _, row in page_tickets.iterrows():
                cols = st.columns(len(headers))
                cols[0].markdown(row['ticket_id'])
                cols[1].markdown(row['summary'])
                cols[2].markdown(row['reason'])
                cols[3].markdown(row['severity'])
                cols[4].markdown(row['status'])
                cols[5].markdown(row['Linked Devices'])
                cols[6].markdown(row['created_at'])
                cols[7].markdown(row['updated_at'])

                # Status update dropdown
                is_resolved = row["status"] == "Resolved"
                new_status = cols[8].selectbox(
                    "", TICKET_STATUSES,
                    index=TICKET_STATUSES.index(row["status"]),
                    key=f"status_{row['ticket_id']}",
                    disabled=is_resolved
                )

                if new_status != row['status']:
                    cursor.execute(
                        "UPDATE device_tickets SET status=?, updated_at=? WHERE ticket_id=?",
                        (new_status, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), row["ticket_id"])
                    )
                    conn.commit()
                    updated = True

                    # Update linked devices if resolved
                    if row["Linked Devices"]:
                        try:
                            device_ids = json.loads(row["device_ids"])
                        except:
                            device_ids = []
                        if new_status == "Resolved":
                            for device_id in device_ids:
                                restart = ai_decide_backup(row["reason"])
                                new_dev_status = "Backup Restarted" if restart else "Awaiting Backup"
                                cursor.execute("UPDATE devices SET status=? WHERE id=?", (new_dev_status, device_id))
                            conn.commit()

            conn.close()

            if updated:
                st.rerun()

        # Footer info
        st.markdown(
            f"<div style='text-align:right; font-size:small;'>Page {st.session_state.ticket_page} of {total_pages} ({total_tickets} tickets)</div>",
            unsafe_allow_html=True
        )

    render_ticket_table()
