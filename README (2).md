# Modbus Capstone Project

A full-stack Modbus TCP application built with Python, developed as part of the **Programming II Capstone Project** at SETU.

The project consists of three components:
- **`modbus_server.py`** — Modbus TCP server (provided)
- **`modbus_client.py`** — Interactive CLI client with database integration
- **`app.py`** — REST API served with Waitress (Flask)

---

## Project Structure

```
sindhu_capstone/
├── modbus_server.py        # Modbus TCP server
├── modbus_client.py        # Interactive CLI Modbus client
├── app.py                  # Flask REST API
├── blockdata_init.yaml     # Initial register and coil values
├── modbus_data.db          # SQLite database (auto-created on first run)
├── requirements.txt        # Python dependencies
└── README.md
```

---

## Requirements

- Python 3.8 or higher
- [Npcap](https://npcap.com) (for Wireshark loopback capture on Windows)
- [Wireshark](https://www.wireshark.org/download.html) (for packet capture)

---

## Setup

### 1. Create and activate virtual environment

```powershell
# Windows
python -m venv .pymod
.pymod\Scripts\activate

# Linux / macOS
python3 -m venv .pymod
source .pymod/bin/activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

---

## Running the Application

### Step 1 — Start the Modbus Server

> Port 502 requires **Administrator** privileges on Windows. Right-click your terminal and choose *Run as Administrator*.

```powershell
python modbus_server.py
```

The server reads `blockdata_init.yaml`, prints the initial state, and listens on port 502.

**Initial data loaded from YAML:**

| Block | Values |
|-------|--------|
| Discrete Input Contacts (DI) | `[1, 1, 0, 0]` |
| Discrete Output Coils (CO) | `[0, 0, 1, 1]` |
| Analogue Input Registers (IR) | `[0, 0, 0, 0, 4, 4, 4, 4]` |
| Analogue Output Holding Registers (HR) | `[3, 3, 3, 3, 0, 0, 0, 0]` |

---

### Step 2 — Run the Modbus Client

```powershell
python modbus_client.py --ip 127.0.0.1 --port 502
```

**CLI arguments:**

| Argument | Default | Description |
|----------|---------|-------------|
| `--ip`   | `127.0.0.1` | Modbus server IP address |
| `--port` | `502`       | Modbus server TCP port |

**Default login credentials:**

| Username | Password  |
|----------|-----------|
| admin    | admin123  |
| sindhu   | pass1234  |

**Main Menu:**

```
╔══════════════════════════════════════════╗
║          Modbus Client – Main Menu       ║
╠══════════════════════════════════════════╣
║  1.  Read  Discrete Inputs  (DI)         ║
║  2.  Read  Output Coils     (CO)         ║
║  3.  Read  Input Registers  (IR)         ║
║  4.  Read  Holding Registers(HR)         ║
║  5.  Read  All Values                    ║
║  6.  Write Output Coils     (CO)         ║
║  7.  Write Holding Registers(HR)         ║
║  8.  Create/Update User Account          ║
║  9.  Show  Vendor Info                   ║
║  10. Save  All Readings to Database      ║
║  11. Exit                                ║
╚══════════════════════════════════════════╝
```

**Write coils (option 6):**
```
Enter up to 4 coil values (0 or 1), space-separated: 1 0 1 0
```

**Write holding registers (option 7):**
```
Enter up to 8 register values (0-65535), space-separated: 10 20 30 40 0 0 0 0
```

**Create/Update user (option 8):**
- Leave username blank to change your own password
- Passwords are stored as SHA-256 hashes in the database
- Minimum password length: 6 characters

**Save to database (option 10):**
- Reads DI, CO, IR, HR values first (options 1–5), then save with option 10
- Data is stored in `modbus_data.db` (SQLite)

---

### Step 3 — Start the REST API

```powershell
python app.py
```

The API starts on `http://0.0.0.0:5000`.

#### Endpoint

```
GET /<ip>
Authorization: Token <token>
```

#### Default API Tokens

| Username | Token   |
|----------|---------|
| admin    | secret1 |
| sindhu   | secret2 |

#### Example Request

```powershell
curl -H "Authorization: Token secret1" http://127.0.0.1:5000/127.0.0.1
```

#### Example Response

```json
{
  "ip":  "127.0.0.1",
  "di":  "[True, True, False, False]",
  "co":  "[False, False, True, True]",
  "ir":  "[0, 0, 0, 0, 4, 4, 4, 4]",
  "hr":  "[3, 3, 3, 3, 0, 0, 0, 0]"
}
```

**Error responses:**

| Status | Reason |
|--------|--------|
| 401    | Missing or invalid token |
| 404    | No data saved for that IP yet — run the client and save first (option 10) |

---

## SQLite Database

The database file `modbus_data.db` is created automatically on first run.

**Tables:**

| Table | Description |
|-------|-------------|
| `modbus_data` | Stores timestamped Modbus readings per IP |
| `auth_tokens` | API tokens for REST access |
| `users` | Client login credentials (SHA-256 hashed passwords) |

**Inspect the database:**

```powershell
python -c "
import sqlite3
conn = sqlite3.connect('modbus_data.db')
print('--- modbus_data ---')
for row in conn.execute('SELECT * FROM modbus_data ORDER BY ts DESC LIMIT 10'):
    print(row)
print('--- users ---')
for row in conn.execute('SELECT username FROM users'):
    print(row)
conn.close()
"
```

---

## Network Packet Capture (Wireshark)

### Prerequisites

Install [Npcap](https://npcap.com/#download) with **"Support loopback traffic capture"** checked.

### Capture with tshark (command line)

```powershell
# List available interfaces
& "C:\Program Files\Wireshark\tshark.exe" -D

# Capture Modbus traffic (replace interface name as needed)
& "C:\Program Files\Wireshark\tshark.exe" `
    -i "\Device\NPF_Loopback" `
    -f "tcp port 502" `
    -w "modbus_capture.pcap"
```

Press **Ctrl+C** to stop. Then open `modbus_capture.pcap` in Wireshark and apply display filter `modbus`.

### Key Modbus function codes to identify

| Function Code | Operation |
|---------------|-----------|
| `0x01` (1)  | Read Coils |
| `0x02` (2)  | Read Discrete Inputs |
| `0x03` (3)  | Read Holding Registers |
| `0x04` (4)  | Read Input Registers |
| `0x0F` (15) | Write Multiple Coils |
| `0x10` (16) | Write Multiple Registers |

---

## Nmap Scan

```powershell
nmap -sV 127.0.0.1
```

Expected open ports:

| Port | Service |
|------|---------|
| 502  | Modbus TCP (server) |
| 5000 | HTTP (REST API) |

---

## Dependencies

| Package   | Version | Purpose |
|-----------|---------|---------|
| pymodbus  | 3.13.0  | Modbus TCP client/server |
| Flask     | 3.1.3   | REST API framework |
| waitress  | 3.0.2   | Production WSGI server |
| PyYAML    | 6.0.3   | YAML config parsing |

---

## Authors

- **Server:** James Garland, Diarmuid O'Briain — SETU (2024)
- **Client & API:** Sindhu — SETU Programming II Capstone (2026)
