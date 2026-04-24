import argparse
import getpass
import hashlib
import sqlite3
import sys

from pymodbus.client import ModbusTcpClient

DB_FILE = "modbus_data.db"

VENDOR_INFO = {
    "Vendor Name" : "SETU Modbus Laboratory",
    "Vendor URL"  : "https://pymodbus.readthedocs.io/",
    "Product Name": "Modbus Server",
    "Model Name"  : "Python Modbus",
    "Revision"    : "2.0",
}


BLOCK_COUNT = {"di": 4, "co": 4, "ir": 8, "hr": 8}


def _hash(password):
    return hashlib.sha256(password.encode()).hexdigest()


def init_db():
    conn = sqlite3.connect(DB_FILE)
    cur  = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS modbus_data (
            id   INTEGER PRIMARY KEY AUTOINCREMENT,
            ip   TEXT    NOT NULL,
            di   TEXT,
            co   TEXT,
            ir   TEXT,
            hr   TEXT,
            ts   DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS auth_tokens (
            username TEXT PRIMARY KEY,
            token    TEXT NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username      TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL
        )
    """)

    cur.execute("INSERT OR IGNORE INTO auth_tokens VALUES ('admin',  'secret1')")
    cur.execute("INSERT OR IGNORE INTO auth_tokens VALUES ('sindhu', 'secret2')")
    cur.execute("INSERT OR IGNORE INTO users VALUES ('admin',  ?)", (_hash("admin123"),))
    cur.execute("INSERT OR IGNORE INTO users VALUES ('sindhu', ?)", (_hash("pass1234"),))

    conn.commit()
    conn.close()

# Save to DB in modbust_data table
def save_to_db(ip, readings):
    conn = sqlite3.connect(DB_FILE)
    cur  = conn.cursor()
    cur.execute(
        "INSERT INTO modbus_data (ip, di, co, ir, hr) VALUES (?, ?, ?, ?, ?)",
        (
            ip,
            str(readings.get("di", "")),
            str(readings.get("co", "")),
            str(readings.get("ir", "")),
            str(readings.get("hr", "")),
        ),
    )
    conn.commit()
    conn.close()
    print("  [OK] Data saved to database.")


def authenticate():
    print("\n  === Login Required ===")
    for attempt in range(1, 4):
        username = input("  Username: ").strip()
        password = getpass.getpass("  Password: ")

        conn = sqlite3.connect(DB_FILE)
        cur  = conn.cursor()
        cur.execute("SELECT password_hash FROM users WHERE username = ?", (username,))
        row = cur.fetchone()
        conn.close()

        if row and row[0] == _hash(password):
            print(f"  Welcome, {username}!\n")
            return username

        remaining = 3 - attempt
        if remaining:
            print(f"  Invalid credentials. {remaining} attempt(s) remaining.")
        else:
            print("  Too many failed attempts. Exiting.")
            sys.exit(1)

def read_all(client):
    readings = {}
    di = read_di(client)
    co = read_co(client)
    ir = read_ir(client)
    hr = read_hr(client)
    print()
    print(f"  Discrete Input Contacts          : {[int(v) for v in di] if di is not None else 'ERROR'}")
    print(f"  Discrete Output Coils            : {[int(v) for v in co] if co is not None else 'ERROR'}")
    print(f"  Analogue Input Registers         : {ir if ir is not None else 'ERROR'}")
    print(f"  Analogue Output Holding Registers: {hr if hr is not None else 'ERROR'}")
    if di is not None: readings["di"] = di
    if co is not None: readings["co"] = co
    if ir is not None: readings["ir"] = ir
    if hr is not None: readings["hr"] = hr
    return readings


def manage_user(current_user):
    print("\n  === Create / Update User Account ===")
    print("  (Leave username blank to update your own account)")
    target = input("  Username to create/update [Enter = yours]: ").strip()
    if not target:
        target = current_user
    new_pass = getpass.getpass(f"  New password for '{target}': ")
    confirm  = getpass.getpass("  Confirm password           : ")
    if new_pass != confirm:
        print("  ERROR: Passwords do not match. Aborting.")
        return
    if len(new_pass) < 6:
        print("  ERROR: Password must be at least 6 characters. Aborting.")
        return
    conn = sqlite3.connect(DB_FILE)
    cur  = conn.cursor()
    cur.execute(
        "INSERT INTO users (username, password_hash) VALUES (?, ?) "
        "ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash",
        (target, _hash(new_pass)),
    )
    conn.commit()
    conn.close()
    print(f"  [OK] Account '{target}' saved.\n")


def read_di(client):
    rr = client.read_discrete_inputs(address=1, count=BLOCK_COUNT["di"])
    if rr.isError():
        print(f"  ERROR reading DI: {rr}")
        return None
    return rr.bits[: BLOCK_COUNT["di"]]


def read_co(client):
    rr = client.read_coils(address=1, count=BLOCK_COUNT["co"])
    if rr.isError():
        print(f"  ERROR reading CO: {rr}")
        return None
    return rr.bits[: BLOCK_COUNT["co"]]


def read_ir(client):
    rr = client.read_input_registers(address=1, count=BLOCK_COUNT["ir"])
    if rr.isError():
        print(f"  ERROR reading IR: {rr}")
        return None
    return list(rr.registers)


def read_hr(client):
    rr = client.read_holding_registers(address=1, count=BLOCK_COUNT["hr"])
    if rr.isError():
        print(f"  ERROR reading HR: {rr}")
        return None
    return list(rr.registers)



def write_co(client):
    raw = input(
        f"  Enter up to {BLOCK_COUNT['co']} coil values (0 or 1), space-separated: "
    ).strip()

    if not raw:
        print("  ERROR: No values entered.")
        return

    validated = []
    for token in raw.split():
        if token not in ("0", "1"):
            print(f"  ERROR: '{token}' is invalid. Coil values must be 0 or 1. Aborting.")
            return
        validated.append(bool(int(token)))

    while len(validated) < BLOCK_COUNT["co"]:
        validated.append(False)
    validated = validated[: BLOCK_COUNT["co"]]

    rr = client.write_coils(address=1, values=validated)
    if rr.isError():
        print(f"  ERROR writing CO: {rr}")
    else:
        print(f"  [OK] Coils written: {[int(v) for v in validated]}")


def write_hr(client):
    raw = input(
        f"  Enter up to {BLOCK_COUNT['hr']} register values (0–65535), space-separated: "
    ).strip()

    if not raw:
        print("  ERROR: No values entered.")
        return

    validated = []
    for token in raw.split():
        try:
            val = int(token)
            if not (0 <= val <= 65535):
                raise ValueError
            validated.append(val)
        except ValueError:
            print(
                f"  ERROR: '{token}' is invalid. Register values must be integers 0–65535. Aborting."
            )
            return

    while len(validated) < BLOCK_COUNT["hr"]:
        validated.append(0)
    validated = validated[: BLOCK_COUNT["hr"]]

    rr = client.write_registers(address=1, values=validated)
    if rr.isError():
        print(f"  ERROR writing HR: {rr}")
    else:
        print(f"  [OK] Registers written: {validated}")


# vendor information
def show_vendor():
    print("\n  === Vendor Information ===")
    for key, val in VENDOR_INFO.items():
        print(f"  {key:<14}: {val}")
    print()


def print_menu():
    print()
    print("  ╔══════════════════════════════════════════╗")
    print("  ║          Modbus Client – Main Menu       ║")
    print("  ╠══════════════════════════════════════════╣")
    print("  ║  1.  Read  Discrete Inputs  (DI)         ║")
    print("  ║  2.  Read  Output Coils     (CO)         ║")
    print("  ║  3.  Read  Input Registers  (IR)         ║")
    print("  ║  4.  Read  Holding Registers(HR)         ║")
    print("  ║  5.  Read  All Values                    ║")
    print("  ║  6.  Write Output Coils     (CO)         ║")
    print("  ║  7.  Write Holding Registers(HR)         ║")
    print("  ║  8.  Create/Update User Account          ║")
    print("  ║  9.  Show  Vendor Info                   ║")
    print("  ║  10. Save  All Readings to Database      ║")
    print("  ║  11. Exit                                ║")
    print("  ╚══════════════════════════════════════════╝")




def main():
    parser = argparse.ArgumentParser(description="Modbus TCP Client")
    parser.add_argument(
        "--ip",
        default="127.0.0.1",
        help="Modbus server IP address (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=502,
        help="Modbus server TCP port (default: 502)",
    )
    args = parser.parse_args()

    init_db()

    current_user = authenticate()

    client = ModbusTcpClient(args.ip, port=args.port)
    if not client.connect():
        print(f"  ERROR: Unable to connect to {args.ip}:{args.port}")
        sys.exit(1)

    print(f"  Connected to Modbus server at {args.ip}:{args.port}")

    readings = {}

    while True:
        print_menu()

        try:
            choice = input("  Enter choice (1-11): ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n  Interrupted. Disconnecting...")
            client.close()
            sys.exit(0)

        if choice == "1":
            data = read_di(client)
            if data is not None:
                readings["di"] = data
                print(f"  Discrete Input Contacts : {[int(v) for v in data]}")

        elif choice == "2":
            data = read_co(client)
            if data is not None:
                readings["co"] = data
                print(f"  Discrete Output Coils   : {[int(v) for v in data]}")

        elif choice == "3":
            data = read_ir(client)
            if data is not None:
                readings["ir"] = data
                print(f"  Analogue Input Registers: {data}")

        elif choice == "4":
            data = read_hr(client)
            if data is not None:
                readings["hr"] = data
                print(f"  Analogue Holding Regs   : {data}")

        elif choice == "5":
            fresh = read_all(client)
            readings.update(fresh)

        elif choice == "6":
            write_co(client)

        elif choice == "7":
            write_hr(client)

        elif choice == "8":
            manage_user(current_user)

        elif choice == "9":
            show_vendor()

        elif choice == "10":
            if not readings:
                print("  No readings cached. Please read some data first (options 1-5).")
            else:
                save_to_db(args.ip, readings)

        elif choice == "11":
            print("  Disconnecting... Goodbye!")
            client.close()
            sys.exit(0)

        else:
            print("  ERROR: Invalid choice. Please enter a number between 1 and 11.")


if __name__ == "__main__":
    main()
