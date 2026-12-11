"""
Nairobi SmartPark System - Modern Web-Based Parking Management System
Multimedia University of Kenya - Data Structures and Algorithms Project

Data Structures Implemented:
1. Min-Heap (heapq): Allocates the nearest available parking slot in O(log N) time.
2. Hash Map (dict): Stores active vehicles by license plate for O(1) lookup at exit.
3. Queue (collections.deque): Logs barrier and payment operations in FIFO order.
4. Dynamic Database (SQLite): Persists slot states, vehicle sessions, and payments.
"""

import heapq
import sqlite3
from collections import deque
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "mmu_kenya_smartpark_secret"
DB_NAME = "parking.db"
TOTAL_SLOTS = 20  # Total parking capacity

# =====================================================================
# IN-MEMORY DATA STRUCTURES (Synchronized with Dynamic SQLite Database)
# =====================================================================
available_slots_heap = []      # Min-Heap storing vacant slot numbers
active_vehicles_map = {}       # Hash Map: {plate_number: session_dict}
barrier_event_queue = deque(maxlen=15)  # FIFO Queue for recent barrier logs


def get_db_connection():
    """Creates and returns a connection to the dynamic SQLite database."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initializes database tables and loads current state into data structures."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # Table 1: Dynamic Parking Slots (for visual display board)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS parking_slots (
            slot_id INTEGER PRIMARY KEY,
            zone_name TEXT NOT NULL,
            is_occupied INTEGER DEFAULT 0,
            current_plate TEXT
        )
    """)

    # Table 2: Parking Sessions (records entry and exit timestamps)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS parking_sessions (
            session_id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate_number TEXT NOT NULL,
            slot_id INTEGER NOT NULL,
            entry_time TEXT NOT NULL,
            exit_time TEXT,
            duration_minutes INTEGER,
            status TEXT DEFAULT 'ACTIVE',
            FOREIGN KEY (slot_id) REFERENCES parking_slots (slot_id)
        )
    """)

    # Table 3: Payments (records calculated fees and barrier clearance)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            amount_ksh INTEGER NOT NULL,
            payment_method TEXT NOT NULL,
            payment_status TEXT DEFAULT 'PAID',
            paid_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES parking_sessions (session_id)
        )
    """)

    # Populate initial parking slots if table is empty
    cursor.execute("SELECT COUNT(*) FROM parking_slots")
    if cursor.fetchone()[0] == 0:
        for slot_num in range(1, TOTAL_SLOTS + 1):
            zone = "Zone A (Ground)" if slot_num <= 10 else "Zone B (Upper)"
            cursor.execute(
                "INSERT INTO parking_slots (slot_id, zone_name, is_occupied, current_plate) VALUES (?, ?, 0, NULL)",
                (slot_num, zone)
            )

    conn.commit()

    # Load vacant slots into the Min-Heap
    available_slots_heap.clear()
    cursor.execute("SELECT slot_id FROM parking_slots WHERE is_occupied = 0")
    for row in cursor.fetchall():
        heapq.heappush(available_slots_heap, row["slot_id"])

    # Load active vehicles into the Hash Map for O(1) lookup
    active_vehicles_map.clear()
    cursor.execute("SELECT * FROM parking_sessions WHERE status = 'ACTIVE'")
    for row in cursor.fetchall():
        active_vehicles_map[row["plate_number"]] = dict(row)

    conn.close()


def calculate_parking_fee(duration_minutes):
    """
    Calculates parking fees in Kenyan Shillings (Kshs.) based on client rules:
    - Up to 30 minutes: Free (Kshs. 0)
    - Up to 2 hours (120 mins): Kshs. 50
    - Up to 4 hours (240 mins): Kshs. 100
    - Up to 6 hours (360 mins): Kshs. 300
    - Over 6 hours (> 360 mins): Kshs. 500
    """
    if duration_minutes <= 30:
        return 0
    elif duration_minutes <= 120:
        return 50
    elif duration_minutes <= 240:
        return 100
    elif duration_minutes <= 360:
        return 300
    else:
        return 500


@app.route("/")
def index():
    """Main Web Dashboard: Displays visual slot grid, entry/exit forms, and logs."""
    conn = get_db_connection()
    slots = conn.execute("SELECT * FROM parking_slots ORDER BY slot_id ASC").fetchall()
    recent_payments = conn.execute("""
        SELECT p.*, s.plate_number, s.slot_id, s.duration_minutes
        FROM payments p
        JOIN parking_sessions s ON p.session_id = s.session_id
        ORDER BY p.payment_id DESC LIMIT 8
    """).fetchall()
    conn.close()

    available_count = len(available_slots_heap)
    occupied_count = TOTAL_SLOTS - available_count

    return render_template(
        "index.html",
        slots=slots,
        available_count=available_count,
        occupied_count=occupied_count,
        total_slots=TOTAL_SLOTS,
        active_vehicles=active_vehicles_map.values(),
        barrier_logs=list(barrier_event_queue),
        recent_payments=recent_payments
    )


@app.route("/entry", methods=["POST"])
def vehicle_entry():
    """Handles vehicle arrival, Min-Heap slot assignment, and entry barrier."""
    plate = request.form.get("plate_number", "").strip().upper()

    if not plate:
        flash("Please enter a valid vehicle registration plate.", "danger")
        return redirect(url_for("index"))

    # O(1) Hash Map check to prevent duplicate active entries
    if plate in active_vehicles_map:
        flash(f"Vehicle {plate} is already parked inside!", "warning")
        return redirect(url_for("index"))

    # Check Min-Heap for available slots
    if not available_slots_heap:
        flash("PARKING FULL! Entry barrier remains CLOSED.", "danger")
        return redirect(url_for("index"))

    # O(log N) extraction of the nearest available slot
    assigned_slot = heapq.heappop(available_slots_heap)
    entry_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db_connection()
    cursor = conn.cursor()

    # Update dynamic database slot table
    cursor.execute(
        "UPDATE parking_slots SET is_occupied = 1, current_plate = ? WHERE slot_id = ?",
        (plate, assigned_slot)
    )

    # Insert active session record
    cursor.execute(
        "INSERT INTO parking_sessions (plate_number, slot_id, entry_time, status) VALUES (?, ?, ?, 'ACTIVE')",
        (plate, assigned_slot, entry_time_str)
    )
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()

    # Store in Hash Map for O(1) exit retrieval
    active_vehicles_map[plate] = {
        "session_id": session_id,
        "plate_number": plate,
        "slot_id": assigned_slot,
        "entry_time": entry_time_str,
        "status": "ACTIVE"
    }

    # Log barrier event in FIFO Queue
    barrier_event_queue.appendleft(
        f"[{entry_time_str}] ENTRY BARRIER OPENED -> {plate} assigned to Slot #{assigned_slot}"
    )
    flash(f"Entry Barrier Opened! {plate} assigned to Slot #{assigned_slot}.", "success")
    return redirect(url_for("index"))


@app.route("/exit", methods=["POST"])
def vehicle_exit():
    """Calculates duration & fee, processes payment, frees slot, and opens exit barrier."""
    plate = request.form.get("plate_number", "").strip().upper()
    payment_method = request.form.get("payment_method", "M-Pesa")
    # Optional simulated extra hours for easy demonstration/testing
    simulated_hours = float(request.form.get("simulated_hours", 0))

    # O(1) Hash Map lookup
    if plate not in active_vehicles_map:
        flash(f"No active parking record found for {plate}.", "danger")
        return redirect(url_for("index"))

    session = active_vehicles_map[plate]
    entry_dt = datetime.strptime(session["entry_time"], "%Y-%m-%d %H:%M:%S")
    exit_dt = datetime.now() + timedelta(hours=simulated_hours)

    # Calculate total minutes parked (minimum 1 minute)
    duration_minutes = max(1, int((exit_dt - entry_dt).total_seconds() // 60))
    fee_ksh = calculate_parking_fee(duration_minutes)

    if fee_ksh == 0:
        payment_method = "Free Tier (<= 30 mins)"

    exit_time_str = exit_dt.strftime("%Y-%m-%d %H:%M:%S")
    slot_id = session["slot_id"]

    conn = get_db_connection()
    cursor = conn.cursor()

    # Update parking session as COMPLETED
    cursor.execute("""
        UPDATE parking_sessions
        SET exit_time = ?, duration_minutes = ?, status = 'COMPLETED'
        WHERE session_id = ?
    """, (exit_time_str, duration_minutes, session["session_id"]))

    # Free the slot in the dynamic database
    cursor.execute(
        "UPDATE parking_slots SET is_occupied = 0, current_plate = NULL WHERE slot_id = ?",
        (slot_id,)
    )

    # Record payment transaction
    cursor.execute("""
        INSERT INTO payments (session_id, amount_ksh, payment_method, payment_status, paid_at)
        VALUES (?, ?, ?, 'PAID', ?)
    """, (session["session_id"], fee_ksh, payment_method, exit_time_str))

    conn.commit()
    conn.close()

    # Remove from Hash Map in O(1) and return slot to Min-Heap in O(log N)
    del active_vehicles_map[plate]
    heapq.heappush(available_slots_heap, slot_id)

    barrier_event_queue.appendleft(
        f"[{exit_time_str}] EXIT BARRIER OPENED -> {plate} | Duration: {duration_minutes} mins | Paid: Kshs. {fee_ksh}"
    )
    flash(
        f"Payment Confirmed (Kshs. {fee_ksh} via {payment_method}). Duration: {duration_minutes} mins. Exit Barrier Opened for {plate}!",
        "success"
    )
    

if __name__ == "__main__":
    init_database()
    app.run(debug=True)



