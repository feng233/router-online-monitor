"""End-to-end API tests. Run with: python -m unittest discover -s tests -v"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
TEST_DATA_DIR = ROOT / f".test-data-{os.getpid()}-{int(time.time())}"
TEST_DATA_DIR.mkdir(exist_ok=True)
os.environ["DATA_DIR"] = str(TEST_DATA_DIR)
os.environ["POLL_DISABLED"] = "1"
os.environ["TZ"] = "Asia/Shanghai"

from app import db, server, timeutil  # noqa: E402


class StubJsonHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        payload = {
            "clients": [
                {"mac": "AA:BB:CC:DD:EE:01", "ip": "10.0.0.2", "hostname": "JSON 设备 A", "online": True,
                 "connection": "wifi", "band": "5G", "ssid": "Test-5G", "channel": "36",
                 "signal": -55, "rx_rate": 866, "tx_rate": 700},
                {"mac": "AA:BB:CC:DD:EE:02", "ip": "10.0.0.3", "hostname": "JSON 设备 B", "online": False},
                {"mac": "AA:BB:CC:DD:EE:03", "ip": "10.0.0.4", "hostname": "JSON 设备 C", "online": True},
            ]
        }
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        db.init_db()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

        cls.stub = ThreadingHTTPServer(("127.0.0.1", 0), StubJsonHandler)
        cls.stub_port = cls.stub.server_address[1]
        cls.stub_thread = threading.Thread(target=cls.stub.serve_forever, daemon=True)
        cls.stub_thread.start()

        cls.demo_router_id = None
        cls.json_router_id = None

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.stub.shutdown()
        cls.httpd.server_close()
        cls.stub.server_close()
        shutil.rmtree(TEST_DATA_DIR, ignore_errors=True)

    def request(self, method, path, body=None):
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"} if data is not None else {},
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as response:
                raw = response.read()
                content_type = response.headers.get("Content-Type", "")
                if "json" in content_type:
                    return response.status, json.loads(raw.decode("utf-8"))
                return response.status, raw.decode("utf-8")
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            try:
                payload = json.loads(raw.decode("utf-8"))
            except Exception:
                payload = raw.decode("utf-8", errors="replace")
            return exc.code, payload

    def test_00_empty_day(self):
        status, payload = self.request("GET", "/api/day")
        self.assertEqual(status, 200)
        self.assertEqual(payload["routers"], [])
        self.assertEqual(payload["clients"], [])
        self.assertEqual(payload["availableDates"], [payload["today"]])

    def test_01_health(self):
        status, payload = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["timezone"], "Asia/Shanghai")

    def test_02_create_demo_router(self):
        status, payload = self.request(
            "POST", "/api/routers", {"kind": "demo", "name": "演示路由器", "intervalSec": 30}
        )
        self.assertEqual(status, 201, payload)
        router = payload["router"]
        self.assertEqual(router["name"], "演示路由器")
        self.assertEqual(router["kind"], "demo")
        self.assertTrue(router["lastOkAt"])
        ApiTest.demo_router_id = router["id"]

    def test_03_day_data_and_durations(self):
        status, payload = self.request("GET", "/api/day")
        self.assertEqual(status, 200)
        self.assertEqual(payload["date"], payload["today"])
        self.assertEqual(len(payload["routers"]), 1)
        self.assertEqual(len(payload["ticks"]), 13)
        self.assertEqual(payload["summary"]["clients"], 7)
        self.assertGreaterEqual(payload["summary"]["online"], 2)
        self.assertEqual(len(payload["clients"]), 7)
        names = {client["displayName"] for client in payload["clients"]}
        self.assertIn("门口摄像头", names)
        camera = next(client for client in payload["clients"] if client["displayName"] == "门口摄像头")
        self.assertGreater(camera["totalSec"], 30000)
        self.assertEqual(len(camera["segments"]), 1)
        for client in payload["clients"]:
            self.assertGreaterEqual(client["totalSec"], 0)
            self.assertEqual(client["segments"], sorted(client["segments"]))
            self.assertLessEqual(client["totalSec"], 86400)
        self.assertGreaterEqual(payload["routers"][0]["onlineCount"], 2)
        self.assertIn(payload["today"], payload["availableDates"])
        self.assertGreaterEqual(len(payload["availableDates"]), 7)
        self.assertEqual(camera["connectionType"], "wired")
        self.assertGreater(camera["rxRate"], 0)
        flags = [client["online"] for client in payload["clients"]]
        self.assertEqual(flags, sorted(flags, reverse=True))

    def test_03b_reorder_clients(self):
        _, day = self.request("GET", "/api/day")
        router_id = day["routers"][0]["id"]
        ids = [client["id"] for client in day["clients"]]
        reversed_ids = list(reversed(ids))
        status, result = self.request(
            "PATCH", f"/api/routers/{router_id}/order", {"ids": reversed_ids}
        )
        self.assertEqual(status, 200, result)
        self.assertEqual(result["count"], len(ids))
        _, reordered = self.request("GET", "/api/day")
        self.assertEqual(
            sorted(client["sortOrder"] for client in reordered["clients"]),
            list(range(1, len(ids) + 1)),
        )

        status, _ = self.request(
            "PATCH", f"/api/routers/{router_id}/order", {"ids": ids[:-1]}
        )
        self.assertEqual(status, 400)
        self.request("PATCH", f"/api/routers/{router_id}/order", {"ids": ids})

    def test_03c_delete_client_only_when_offline(self):
        _, day = self.request("GET", "/api/day")
        online = next(client for client in day["clients"] if client["online"])
        status, payload = self.request("DELETE", f"/api/clients/{online['id']}")
        self.assertEqual(status, 409, payload)

        conn = db.connect()
        try:
            cur = conn.execute(
                "INSERT INTO clients (router_id, mac, ip, hostname, sort_order, first_seen, last_seen) "
                "VALUES (?, ?, ?, ?, ?, 0, 0)",
                (ApiTest.demo_router_id, "AA:BB:CC:DD:EE:99", "10.9.9.9", "离线测试", 999),
            )
            client_id = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()

        status, payload = self.request("DELETE", f"/api/clients/{client_id}")
        self.assertEqual(status, 200, payload)
        status, _ = self.request("GET", f"/api/clients/{client_id}")
        self.assertEqual(status, 404)
        status, _ = self.request("DELETE", f"/api/clients/{client_id}")
        self.assertEqual(status, 404)

    def test_05_client_detail(self):
        _, day = self.request("GET", "/api/day")
        target = next(client for client in day["clients"] if client["displayName"] == "门口摄像头")
        status, detail = self.request(
            "GET", f"/api/clients/{target['id']}?date={day['date']}&days=7"
        )
        self.assertEqual(status, 200, detail)
        self.assertEqual(detail["client"]["id"], target["id"])
        self.assertEqual(detail["client"]["displayName"], "门口摄像头")
        self.assertEqual(len(detail["days"]), 7)
        self.assertEqual(detail["days"][-1]["date"], day["date"])
        self.assertGreater(detail["totalSec"], 30000)
        self.assertEqual(detail["totalSec"], detail["days"][-1]["totalSec"])
        self.assertTrue(detail["client"]["online"])
        self.assertGreaterEqual(len(detail["segments"]), 1)

        yesterday = (timeutil.parse_date(timeutil.today_str()) - timedelta(days=1)).isoformat()
        status, history = self.request(
            "GET", f"/api/clients/{target['id']}?date={yesterday}&days=7"
        )
        self.assertEqual(status, 200, history)
        self.assertFalse(history["client"]["online"])
        self.assertEqual(history["days"][-1]["date"], yesterday)

        status, error = self.request("GET", "/api/clients/999999")
        self.assertEqual(status, 404)
        self.assertIn("不存在", error["error"])
        self.assertEqual(detail["client"]["connectionType"], "wired")
        self.assertGreater(detail["client"]["rxRate"], 0)

    def test_04_rename_and_hide(self):
        _, day = self.request("GET", "/api/day")
        target = day["clients"][0]
        status, payload = self.request(
            "PATCH", f"/api/clients/{target['id']}", {"customName": "我的手机"}
        )
        self.assertEqual(status, 200, payload)
        self.assertEqual(payload["client"]["customName"], "我的手机")
        self.assertEqual(payload["client"]["displayName"], "我的手机")

        _, day = self.request("GET", "/api/day")
        renamed = next(client for client in day["clients"] if client["id"] == target["id"])
        self.assertEqual(renamed["displayName"], "我的手机")

        status, _ = self.request("PATCH", f"/api/clients/{target['id']}", {"hidden": True})
        self.assertEqual(status, 200)
        _, day = self.request("GET", "/api/day")
        hidden = next(client for client in day["clients"] if client["id"] == target["id"])
        self.assertTrue(hidden["hidden"])
        self.assertEqual(day["summary"]["hidden"], 1)
        self.assertEqual(day["summary"]["clients"], 6)

        self.request("PATCH", f"/api/clients/{target['id']}", {"hidden": False, "customName": ""})

    def test_05_history_date(self):
        yesterday = (timeutil.parse_date(timeutil.today_str()) - timedelta(days=1)).isoformat()
        status, payload = self.request("GET", f"/api/day?date={yesterday}")
        self.assertEqual(status, 200)
        self.assertEqual(payload["date"], yesterday)
        self.assertGreater(len(payload["clients"]), 0)
        camera = next((c for c in payload["clients"] if c["displayName"] == "门口摄像头"), None)
        self.assertIsNotNone(camera)
        self.assertGreater(camera["totalSec"], 86000)
        self.assertTrue(all(not client["online"] for client in payload["clients"]))

    def test_06_future_date_rejected(self):
        tomorrow = (timeutil.parse_date(timeutil.today_str()) + timedelta(days=1)).isoformat()
        status, payload = self.request("GET", f"/api/day?date={tomorrow}")
        self.assertEqual(status, 400)
        self.assertIn("未来", payload["error"])

    def test_07_csv_export(self):
        status, payload = self.request("GET", "/api/export.csv")
        self.assertEqual(status, 200)
        self.assertTrue(payload.startswith("\ufeff"))
        self.assertIn("路由器", payload)
        self.assertIn("门口摄像头", payload)
        self.assertIn("在线时长", payload)

    def test_08_json_router(self):
        url = f"http://127.0.0.1:{self.stub_port}/clients"
        status, payload = self.request(
            "POST", "/api/routers", {"kind": "json", "name": "JSON 路由", "url": url, "intervalSec": 10}
        )
        self.assertEqual(status, 201, payload)
        router_id = payload["router"]["id"]
        ApiTest.json_router_id = router_id
        time.sleep(0.6)

        last = None
        for _ in range(5):
            status, last = self.request("POST", f"/api/routers/{router_id}/poll")
            if status == 200 and last.get("ok"):
                break
            time.sleep(0.5)
        self.assertEqual(status, 200, last)
        self.assertTrue(last["ok"], last)
        self.assertEqual(last["count"], 2)

        time.sleep(2.2)
        status, last = self.request("POST", f"/api/routers/{router_id}/poll")
        self.assertTrue(last.get("ok"), last)

        _, day = self.request("GET", "/api/day")
        self.assertEqual(len(day["routers"]), 2)
        macs = {client["mac"] for client in day["clients"]}
        self.assertIn("AA:BB:CC:DD:EE:01", macs)
        self.assertIn("AA:BB:CC:DD:EE:03", macs)
        self.assertNotIn("AA:BB:CC:DD:EE:02", macs)
        device = next(client for client in day["clients"] if client["mac"] == "AA:BB:CC:DD:EE:01")
        self.assertEqual(device["displayName"], "JSON 设备 A")
        self.assertEqual(device["connectionType"], "wifi")
        self.assertEqual(device["band"], "5G")
        self.assertEqual(device["channel"], "36")
        self.assertEqual(device["rxRate"], 866)
        self.assertGreater(device["totalSec"], 0)

        status, tested = self.request(
            "POST", "/api/routers/test", {"kind": "json", "name": "测试", "url": url}
        )
        self.assertEqual(status, 200)
        self.assertTrue(tested["ok"], tested)
        self.assertEqual(tested["count"], 2)

    def test_09_delete_json_router(self):
        status, _ = self.request("DELETE", f"/api/routers/{ApiTest.json_router_id}")
        self.assertEqual(status, 200)
        _, day = self.request("GET", "/api/day")
        self.assertEqual(len(day["routers"]), 1)
        self.assertTrue(all(client["routerId"] != ApiTest.json_router_id for client in day["clients"]))
        status, _ = self.request("DELETE", f"/api/routers/{ApiTest.json_router_id}")
        self.assertEqual(status, 404)

    def test_10_validation(self):
        status, payload = self.request("POST", "/api/routers", {"kind": "openwrt", "name": "坏配置"})
        self.assertEqual(status, 400)
        self.assertIn("地址", payload["error"])
        for kind in ("tplink", "h3c", "xiaomi", "asus"):
            status, payload = self.request(
                "POST", "/api/routers", {"kind": kind, "name": "缺密码", "url": "192.168.1.1"}
            )
            self.assertEqual(status, 400, payload)
            self.assertIn("密码", payload["error"])
        status, payload = self.request("POST", "/api/routers", {"kind": "unknown", "name": "x"})
        self.assertEqual(status, 400)
        status, payload = self.request("GET", "/api/day?date=not-a-date")
        self.assertEqual(status, 400)

    def test_11_persistence_reopen(self):
        # The day endpoint must still hold the demo records after re-opening the DB.
        conn = db.connect()
        try:
            total = conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
        finally:
            conn.close()
        self.assertGreater(total, 7)
        _, payload = self.request("GET", "/api/day")
        self.assertEqual(len(payload["clients"]), 7)

    def test_12_database_backup_and_restore(self):
        _, day = self.request("GET", "/api/day")
        target = day["clients"][0]
        original = target["displayName"]

        url = f"http://127.0.0.1:{self.port}/api/backup"
        with urllib.request.urlopen(url, timeout=20) as response:
            backup = response.read()
        self.assertTrue(backup.startswith(b"SQLite format 3\x00"))
        self.assertGreater(len(backup), 4096)

        self.request("PATCH", f"/api/clients/{target['id']}", {"customName": "待恢复名称"})
        _, changed = self.request("GET", "/api/day")
        self.assertEqual(
            next(c for c in changed["clients"] if c["id"] == target["id"])["displayName"],
            "待恢复名称",
        )

        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/restore",
            data=backup,
            method="POST",
            headers={"Content-Type": "application/octet-stream"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
        self.assertTrue(result["ok"])
        _, restored = self.request("GET", "/api/day")
        self.assertEqual(
            next(c for c in restored["clients"] if c["id"] == target["id"])["displayName"],
            original,
        )

        status, payload = self.request("POST", "/api/restore")
        self.assertEqual(status, 400)
        self.assertIn("空", payload["error"])

        # A scoped export contains only the selected router and its clients.
        _, current = self.request("GET", "/api/day")
        scoped_router = current["routers"][0]
        scoped_url = f"http://127.0.0.1:{self.port}/api/backup?router_id={scoped_router['id']}"
        with urllib.request.urlopen(scoped_url, timeout=20) as response:
            scoped = response.read()
        scoped_path = TEST_DATA_DIR / "scoped.db"
        scoped_path.write_bytes(scoped)
        scoped_conn = sqlite3.connect(scoped_path)
        try:
            self.assertEqual(scoped_conn.execute("SELECT COUNT(*) FROM routers").fetchone()[0], 1)
            router_id = scoped_conn.execute("SELECT id FROM routers").fetchone()[0]
            self.assertEqual(router_id, scoped_router["id"])
            client_count = scoped_conn.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
            self.assertGreater(client_count, 1)
            self.assertEqual(
                scoped_conn.execute(
                    "SELECT COUNT(*) FROM clients WHERE router_id <> ?", (router_id,)
                ).fetchone()[0],
                0,
            )
        finally:
            scoped_conn.close()
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(
                f"http://127.0.0.1:{self.port}/api/backup?router_id=999999", timeout=10
            )
        self.assertEqual(caught.exception.code, 404)

        # Deleting the database must auto-backup first, then expose that backup.
        status, result = self.request("POST", "/api/database/reset")
        self.assertEqual(status, 200, result)
        self.assertTrue(result["backup"].startswith("auto-"))
        backup_name = result["backup"]
        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}/api/database/backups/{backup_name}", timeout=20
        ) as response:
            auto_backup = response.read()
        self.assertTrue(auto_backup.startswith(b"SQLite format 3\x00"))
        _, empty = self.request("GET", "/api/day")
        self.assertEqual(empty["routers"], [])
        self.assertEqual(empty["clients"], [])

        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/restore",
            data=backup,
            method="POST",
            headers={"Content-Type": "application/octet-stream"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
