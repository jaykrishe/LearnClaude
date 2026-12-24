"""Learning Time Tracker: a small local app. Run with `python3 app.py`."""

import csv
import io
import json
import os
import sqlite3
from contextlib import closing
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"
# Browsers send names ending in .localhost back to this computer.
NAME = "jaytimetracker.localhost"
PORT = int(os.environ.get("PORT", "8765"))
DB_PATH = Path(os.environ.get("TRACKER_DB", "~/.learning-time/entries.db")).expanduser()
PAGE = Path(__file__).with_name("index.html")
CATEGORIES = ("Reading", "Learning", "Practice")
FIELDS = ("id", "day", "minutes", "topic", "category", "notes")


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute(
        """CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY,
            day TEXT NOT NULL,
            minutes INTEGER NOT NULL,
            topic TEXT NOT NULL,
            category TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT ''
        )"""
    )
    return db


def list_entries():
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM entries ORDER BY day DESC, id DESC")
        return [dict(row) for row in rows]


def clean_entry(data):
    """Validate user input. Returns the values to store or raises ValueError."""
    if not isinstance(data, dict):
        raise ValueError("Expected an object")
    topic = str(data.get("topic", "")).strip()
    if not topic:
        raise ValueError("Topic is required")
    minutes = data.get("minutes")
    if type(minutes) is not int or not 1 <= minutes <= 1440:
        raise ValueError("Time must be between 1 minute and 24 hours")
    category = data.get("category")
    if category not in CATEGORIES:
        raise ValueError("Unknown type")
    try:
        day = date.fromisoformat(str(data.get("day", ""))).isoformat()
    except ValueError:
        raise ValueError("Date must look like YYYY-MM-DD")
    notes = str(data.get("notes", "")).strip()
    return (day, minutes, topic[:100], category, notes[:1000])


def add_entry(data):
    values = clean_entry(data)
    with closing(connect()) as db, db:
        cur = db.execute(
            "INSERT INTO entries (day, minutes, topic, category, notes) VALUES (?, ?, ?, ?, ?)",
            values,
        )
        return cur.lastrowid


def delete_entry(entry_id):
    with closing(connect()) as db, db:
        return db.execute("DELETE FROM entries WHERE id = ?", (entry_id,)).rowcount > 0


def to_csv(entries):
    def safe(value):
        # Stop spreadsheet apps from running text that looks like a formula.
        if isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(FIELDS)
    for entry in entries:
        writer.writerow([safe(entry[name]) for name in FIELDS])
    return out.getvalue()


class Handler(BaseHTTPRequestHandler):
    def send(self, status, body, content_type="application/json", extra=None):
        if content_type == "application/json":
            body = json.dumps(body)
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def allowed_host(self):
        # Rejects other websites that point their own domain at 127.0.0.1.
        port = self.server.server_address[1]
        allowed = [f"{name}:{port}" for name in (NAME, HOST, "localhost")]
        if self.headers.get("Host", "").lower() in allowed:
            return True
        self.send(403, {"error": "Forbidden"})
        return False

    def do_GET(self):
        if not self.allowed_host():
            return
        if self.path == "/":
            self.send(200, PAGE.read_text(encoding="utf-8"), "text/html")
        elif self.path == "/api/entries":
            self.send(200, list_entries())
        elif self.path == "/export.csv":
            self.send(
                200,
                to_csv(list_entries()),
                "text/csv",
                {"Content-Disposition": 'attachment; filename="learning-time.csv"'},
            )
        else:
            self.send(404, {"error": "Not found"})

    def do_POST(self):
        if not self.allowed_host():
            return
        if self.path != "/api/entries":
            return self.send(404, {"error": "Not found"})
        # Requiring JSON stops other websites from submitting a form to this app.
        if self.headers.get_content_type() != "application/json":
            return self.send(415, {"error": "Send JSON"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 10_000:
                raise ValueError("Request is empty or too large")
            entry_id = add_entry(json.loads(self.rfile.read(length)))
        except ValueError as error:
            return self.send(400, {"error": str(error)})
        self.send(201, {"id": entry_id})

    def do_DELETE(self):
        if not self.allowed_host():
            return
        prefix, _, entry_id = self.path.rpartition("/")
        if prefix == "/api/entries" and entry_id.isdecimal() and delete_entry(int(entry_id)):
            return self.send(200, {"ok": True})
        self.send(404, {"error": "Not found"})


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Learning Time Tracker: http://{NAME}:{PORT}")
    print(f"Data file: {DB_PATH}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
