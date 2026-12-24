"""Tests: run with `python3 -m unittest` from this folder. Uses a temporary database."""

import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

import app

ENTRY = {"day": "2026-01-15", "minutes": 45, "topic": "Rust", "category": "Reading", "notes": ""}


class AppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, app, "DB_PATH", app.DB_PATH)
        app.DB_PATH = Path(folder.name) / "test.db"
        app.Handler.log_message = lambda *args: None
        self.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_address[1])
        self.addCleanup(conn.close)
        headers = {"Content-Type": "application/json", **(headers or {})}
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        return response.status, response.read().decode()

    def test_add_list_delete(self):
        status, body = self.request("POST", "/api/entries", json.dumps(ENTRY))
        self.assertEqual(status, 201)
        entry_id = json.loads(body)["id"]
        self.assertEqual(json.loads(self.request("GET", "/api/entries")[1]), [{"id": entry_id, **ENTRY}])
        self.assertEqual(self.request("DELETE", f"/api/entries/{entry_id}")[0], 200)
        self.assertEqual(self.request("DELETE", f"/api/entries/{entry_id}")[0], 404)
        self.assertEqual(app.list_entries(), [])

    def test_rejects_bad_input(self):
        for change in ({"topic": " "}, {"minutes": 0}, {"minutes": 1441}, {"minutes": 1.5},
                       {"category": "Other"}, {"day": "yesterday"}):
            with self.subTest(change):
                self.assertEqual(self.request("POST", "/api/entries", json.dumps({**ENTRY, **change}))[0], 400)
        self.assertEqual(self.request("POST", "/api/entries", "not json")[0], 400)
        self.assertEqual(app.list_entries(), [])

    def test_blocks_other_websites(self):
        self.assertEqual(self.request("GET", "/api/entries", headers={"Host": "evil.example"})[0], 403)
        form = {"Content-Type": "text/plain"}
        self.assertEqual(self.request("POST", "/api/entries", json.dumps(ENTRY), form)[0], 415)

    def test_custom_name(self):
        host = f"JayTimeTracker.localhost:{self.server.server_address[1]}"
        self.assertEqual(self.request("GET", "/", headers={"Host": host})[0], 200)

    def test_page_and_csv(self):
        app.add_entry({**ENTRY, "topic": "=1+1"})
        self.assertIn("Learning Time Tracker", self.request("GET", "/")[1])
        status, body = self.request("GET", "/export.csv")
        self.assertEqual(status, 200)
        self.assertIn("2026-01-15,45,'=1+1,Reading", body)


if __name__ == "__main__":
    unittest.main()
