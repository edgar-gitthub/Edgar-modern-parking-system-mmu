# Nairobi SmartPark System
**Multimedia University of Kenya — Data Structures and Algorithms Project**

A modern web-based automated parking management system built with **Python (Flask)** and **SQLite**, featuring real-time slot display updates, automated barrier control logs, and tiered Kenyan Shilling (Kshs.) fee calculations.

---

## Task One: System Design & Architecture

### 1. Proposed System Modules
1. **Slot Availability & Display Module:** Tracks total parking capacity and updates the visual entry display board in real time whenever vehicles enter or exit.
2. **Vehicle Entry Module:** Captures vehicle license plates, assigns the nearest open slot, records the entry timestamp, and triggers the entry barrier.
3. **Exit & Duration Calculation Module:** Retrieves active vehicle sessions on departure and calculates total parked duration (`Exit Time - Entry Time`).
4. **Fee & Payment Processing Module:** Applies Kenyan Shilling (Kshs.) tariff rules, records payment transactions, and clears active sessions.
5. **Barrier Control Module:** Logs entry barrier openings after slot assignment and authorizes exit barrier openings only after payment confirmation or free-tier validation.

---

### 2. Algorithms for Each Module

#### Algorithm 1: Slot Display & Allocation
```text
Algorithm AllocateSlot(availableSlotsMinHeap):
1. IF availableSlotsMinHeap is empty THEN
2.    Display "PARKING FULL" on entry screen
3.    RETURN null
4. END IF
5. assignedSlot = availableSlotsMinHeap.extractMin()
6. Decrement availableCount by 1
7. Update visual display board with new availableCount
8. RETURN assignedSlot
```

#### Algorithm 2: Vehicle Entry
```text
Algorithm RecordVehicleEntry(plateNumber, activeVehiclesMap, availableSlotsMinHeap):
1. IF activeVehiclesMap.containsKey(plateNumber) THEN
2.    RETURN Error("Vehicle already inside parking lot")
3. END IF
4. slot = AllocateSlot(availableSlotsMinHeap)
5. IF slot is null THEN
6.    RETURN Error("No slots available")
7. END IF
8. entryTime = GetCurrentTimestamp()
9. Create SessionRecord(plateNumber, slot, entryTime)
10. activeVehiclesMap.put(plateNumber, SessionRecord)
11. Save SessionRecord to SQLite Database
12. TriggerEntryBarrier(OPEN)
13. RETURN SessionRecord
```

#### Algorithm 3: Parking Fee Calculation (Kenya Tariff Rules)
```text
Algorithm CalculateParkingFee(durationMinutes):
1. IF durationMinutes <= 30 THEN
2.    RETURN 0        // Up to 30 minutes: Free
3. ELSE IF durationMinutes <= 120 THEN
4.    RETURN 50       // Up to 2 hours: Kshs. 50
5. ELSE IF durationMinutes <= 240 THEN
6.    RETURN 100      // Up to 4 hours: Kshs. 100
7. ELSE IF durationMinutes <= 360 THEN
8.    RETURN 300      // Up to 6 hours: Kshs. 300
9. ELSE
10.   RETURN 500      // Over 6 hours: Kshs. 500
11. END IF
```

#### Algorithm 4: Payment & Barrier Exit
```text
Algorithm ProcessVehicleExit(plateNumber, activeVehiclesMap, availableSlotsMinHeap):
1. IF NOT activeVehiclesMap.containsKey(plateNumber) THEN
2.    RETURN Error("Vehicle record not found")
3. END IF
4. record = activeVehiclesMap.get(plateNumber)
5. exitTime = GetCurrentTimestamp()
6. durationMinutes = (exitTime - record.entryTime) in minutes
7. fee = CalculateParkingFee(durationMinutes)
8. Record payment in SQLite Database
9. activeVehiclesMap.remove(plateNumber)
10. availableSlotsMinHeap.insert(record.slot)
11. Increment availableCount by 1
12. Update visual display board and trigger EXIT BARRIER OPEN
13. RETURN Receipt(plateNumber, durationMinutes, fee, exitTime)
```

---

### 3. Data Structures Used & Justifications
* **Min-Heap (`heapq`):** Used to manage vacant parking slot numbers (`1` to `N`). Extracts the lowest-numbered (nearest) available slot in **$O(\log N)$** time on vehicle arrival and re-inserts freed slots in **$O(\log N)$** time on exit.
* **Hash Map / Dictionary (`dict`):** Maps active license plates to their session records (`plate_number -> session_dict`). Provides **$O(1)$ average-time lookup, insertion, and deletion** when verifying duplicate entries or processing exits.
* **Queue (`collections.deque`):** Stores recent entry and exit barrier operations in strict First-In, First-Out (FIFO) order with **$O(1)$** append performance.
* **Array / List:** Renders the physical parking slot grid sequentially on the web interface in **$O(N)$** time.

---

### 4. Dynamic Database Design (SQLite)
The system uses a relational database (`parking.db`) with three tables to dynamically persist live slot states and financial records:
1. **`parking_slots`**: `slot_id` (PK), `zone_name`, `is_occupied`, `current_plate`
2. **`parking_sessions`**: `session_id` (PK), `plate_number`, `slot_id` (FK), `entry_time`, `exit_time`, `duration_minutes`, `status`
3. **`payments`**: `payment_id` (PK), `session_id` (FK), `amount_ksh`, `payment_method`, `payment_status`, `paid_at`

---

## How to Run Locally
1. Install Python 3 and Flask:
   ```bash
   pip install flask
   ```
2. Run the application:
   ```bash
   python app.py
   ```
3. Open your browser to `http://127.0.0.1:5000`.
