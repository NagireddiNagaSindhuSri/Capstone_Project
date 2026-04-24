import sqlite3

from flask   import Flask, jsonify, request, abort
from waitress import serve

app = Flask(__name__)
DB_FILE = "modbus_data.db"


def init_db():
    with _get_connection() as conn:
        cur = conn.cursor()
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
        cur.execute("INSERT OR IGNORE INTO auth_tokens VALUES ('admin',  'secret1')")
        cur.execute("INSERT OR IGNORE INTO auth_tokens VALUES ('sindhu', 'secret2')")
        conn.commit()


def _get_connection():
    return sqlite3.connect(DB_FILE)


def lookup_token(token: str):
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT username FROM auth_tokens WHERE token = ?", (token,)
        )
        row = cur.fetchone()
    return row[0] if row else None


def get_latest_reading(ip: str):
    with _get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """
            SELECT ip, di, co, ir, hr
              FROM modbus_data
             WHERE ip = ?
             ORDER BY ts DESC
             LIMIT 1
            """,
            (ip,),
        )
        row = cur.fetchone()
    return row


def require_token():
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Token "):
        abort(401)
    token = auth.split(" ", 1)[1].strip()
    if not lookup_token(token):
        abort(401)


@app.route("/<path:ip>", methods=["GET"])
def get_modbus_data(ip):
    require_token()
    row = get_latest_reading(ip)
    if row is None:
        return jsonify({"error": f"No data found for IP '{ip}'. Run the client and save data first (option 8)."}), 404

    return jsonify(
        {
            "ip": row[0],
            "di": row[1],
            "co": row[2],
            "ir": row[3],
            "hr": row[4],
        }
    )



if __name__ == "__main__":
    init_db()
    host = "0.0.0.0"
    port = 5000
    print(f"Starting Modbus REST API with Waitress on http://{host}:{port}")
    serve(app, host=host, port=port)
