"""HTTP API and static file server for the router monitor."""

from __future__ import annotations

import csv
import io
import json
import logging
import os
import re
import signal
import sys
import threading
import time
import traceback
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__, adapters, db, demo, poller, timeutil

log = logging.getLogger("router-monitor")

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
MAX_BODY = 2 * 1024 * 1024
MAX_RESTORE = 100 * 1024 * 1024
KINDS = {"demo", "openwrt", "tplink", "h3c", "xiaomi", "asus", "json"}
NAME_LIMIT = 80


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def _available_dates(conn) -> list[str]:
    row = conn.execute(
        "SELECT MIN(start_ts) AS first_ts, MAX(COALESCE(end_ts, last_ts)) AS last_ts FROM sessions"
    ).fetchone()
    if not row or row["first_ts"] is None:
        return [timeutil.today_str()]
    first_day = datetime.fromtimestamp(int(row["first_ts"]), tz=timeutil.TZ).date()
    last_day = datetime.fromtimestamp(int(row["last_ts"]), tz=timeutil.TZ).date()
    dates: list[str] = []
    current = first_day
    while current <= last_day:
        start, end = timeutil.day_bounds(current)
        exists = conn.execute(
            "SELECT 1 FROM sessions WHERE start_ts < ? AND COALESCE(end_ts, last_ts) > ? LIMIT 1",
            (end, start),
        ).fetchone()
        if exists:
            dates.append(current.isoformat())
        current += timedelta(days=1)
    today = timeutil.today_str()
    if today not in dates:
        dates.append(today)
    return dates


def build_day(date_str: str | None) -> dict:
    today = timeutil.today_str()
    requested = (date_str or "").strip() or today
    try:
        day = timeutil.parse_date(requested)
    except ValueError:
        raise ApiError(400, "日期格式应为 YYYY-MM-DD")
    if day > timeutil.parse_date(today):
        raise ApiError(400, "不能查看未来日期")
    day_start, day_end = timeutil.day_bounds(day)
    now = int(datetime.now(tz=timeutil.TZ).timestamp())

    conn = db.connect()
    try:
        router_rows = conn.execute("SELECT * FROM routers ORDER BY id").fetchall()
        routers = []
        for row in router_rows:
            info = db.public_router(row)
            info["onlineCount"] = 0
            info["clientCount"] = 0
            routers.append(info)

        online_rows = conn.execute(
            "SELECT c.router_id, COUNT(*) AS n FROM clients c "
            "JOIN routers r ON r.id = c.router_id "
            "WHERE c.last_seen >= ? - MAX(90, r.interval_sec * 2.5) "
            "GROUP BY c.router_id",
            (now,),
        ).fetchall()
        online_map = (
            {int(r["router_id"]): int(r["n"]) for r in online_rows}
            if requested == today
            else {}
        )

        client_rows = conn.execute(
            "SELECT c.id AS client_id, c.router_id, c.mac, c.ip, c.hostname, c.custom_name, "
            "c.hidden, c.sort_order, c.connection_type, c.band, c.ssid, c.channel, "
            "c.signal, c.rx_rate, c.tx_rate, c.first_seen, c.last_seen, "
            "r.name AS router_name, r.kind AS router_kind, "
            "r.interval_sec, s.start_ts, s.end_ts, s.last_ts, s.open "
            "FROM sessions s "
            "JOIN clients c ON c.id = s.client_id "
            "JOIN routers r ON r.id = c.router_id "
            "WHERE s.start_ts < ? AND COALESCE(s.end_ts, s.last_ts) > ? "
            "ORDER BY c.id, s.start_ts",
            (day_end, day_start),
        ).fetchall()
        counts = conn.execute(
            "SELECT router_id, COUNT(*) AS n FROM clients GROUP BY router_id"
        ).fetchall()
        count_map = {int(r["router_id"]): int(r["n"]) for r in counts}
        known_rows = []
        if requested == today:
            known_rows = conn.execute(
                "SELECT c.id AS client_id, c.router_id, c.mac, c.ip, c.hostname, c.custom_name, "
                "c.hidden, c.sort_order, c.connection_type, c.band, c.ssid, c.channel, "
                "c.signal, c.rx_rate, c.tx_rate, c.first_seen, c.last_seen, "
                "r.name AS router_name, r.kind AS router_kind, r.interval_sec "
                "FROM clients c JOIN routers r ON r.id = c.router_id ORDER BY c.id"
            ).fetchall()
        available_dates = _available_dates(conn)
    finally:
        conn.close()

    for info in routers:
        info["onlineCount"] = online_map.get(info["id"], 0)
        info["clientCount"] = count_map.get(info["id"], 0)

    clients: dict[int, dict] = {}

    def make_client(row) -> dict:
        custom_name = (row["custom_name"] or "").strip()
        hostname = (row["hostname"] or "").strip()
        mac = row["mac"] or ""
        display = custom_name or hostname or f"未知设备 · {mac[-5:].replace(':', '')}"
        return {
            "id": int(row["client_id"]),
            "routerId": int(row["router_id"]),
            "routerName": row["router_name"],
            "routerKind": row["router_kind"],
            "mac": mac,
            "ip": row["ip"] or "",
            "hostname": hostname,
            "customName": custom_name,
            "displayName": display,
            "hidden": bool(row["hidden"]),
            "sortOrder": int(row["sort_order"] or 0),
            "connectionType": row["connection_type"] or "",
            "band": row["band"] or "",
            "ssid": row["ssid"] or "",
            "channel": row["channel"] or "",
            "signal": row["signal"],
            "rxRate": row["rx_rate"],
            "txRate": row["tx_rate"],
            "online": False,
            "lastSeen": int(row["last_seen"]),
            "firstSeen": int(row["first_seen"]),
            "totalSec": 0,
            "_segments": [],
            "_threshold": max(90, float(row["interval_sec"] or 30) * 2.5),
        }

    for row in client_rows:
        client_id = int(row["client_id"])
        start = max(int(row["start_ts"]), day_start)
        end_value = row["last_ts"] if row["open"] else row["end_ts"]
        if end_value is None:
            end_value = row["last_ts"]
        end = min(int(end_value), day_end)
        if end - start < 1:
            continue
        if client_id not in clients:
            clients[client_id] = make_client(row)
        clients[client_id]["_segments"].append([start, end])

    if requested == today:
        for row in known_rows:
            client_id = int(row["client_id"])
            if client_id not in clients:
                clients[client_id] = make_client(row)

    result_clients = []
    for client in clients.values():
        merged: list[list[int]] = []
        for start, end in sorted(client.pop("_segments")):
            if merged and start <= merged[-1][1] + 45:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        client["segments"] = merged
        client["totalSec"] = sum(end - start for start, end in merged)
        threshold = client.pop("_threshold")
        client["online"] = requested == today and now - client["lastSeen"] <= threshold
        result_clients.append(client)

    visible = [c for c in result_clients if not c["hidden"]]
    summary = {
        "online": sum(1 for c in visible if c["online"]),
        "offline": sum(1 for c in visible if not c["online"]),
        "totalSec": sum(c["totalSec"] for c in visible),
        "clients": len(visible),
        "hidden": len(result_clients) - len(visible),
        "routers": len(routers),
        "routersError": sum(1 for r in routers if r.get("lastError") and r.get("enabled")),
    }

    is_today = requested == today
    result_clients.sort(
        key=lambda c: (
            c["routerId"],
            c["hidden"],
            (is_today and not c["online"]),
            c["sortOrder"] or c["id"],
            c["id"],
        )
    )

    return {
        "date": requested,
        "today": today,
        "timezone": timeutil.TZ_NAME,
        "dayStart": day_start,
        "dayEnd": day_end,
        "now": now,
        "ticks": timeutil.day_ticks(day),
        "routers": routers,
        "clients": result_clients,
        "availableDates": available_dates,
        "summary": summary,
        "version": __version__,
    }


def _merge_segments(pairs: list[tuple[int, int]]) -> list[list[int]]:
    merged: list[list[int]] = []
    for start, end in sorted(pairs):
        if merged and start <= merged[-1][1] + 45:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def _clip_sessions(rows, start: int, end: int) -> list[list[int]]:
    pairs = []
    for row in rows:
        session_start = max(int(row["start_ts"]), start)
        session_end = int(row["last_ts"] if row["open"] else (row["end_ts"] or row["last_ts"]))
        session_end = min(session_end, end)
        if session_end - session_start >= 1:
            pairs.append((session_start, session_end))
    return _merge_segments(pairs)


def build_client_detail(client_id: int, date_str: str | None, days: int = 7) -> dict:
    today = timeutil.today_str()
    requested = (date_str or "").strip() or today
    try:
        day = timeutil.parse_date(requested)
    except ValueError:
        raise ApiError(400, "日期格式应为 YYYY-MM-DD")
    if day > timeutil.parse_date(today):
        raise ApiError(400, "不能查看未来日期")
    days = max(1, min(30, int(days or 7)))
    now = int(datetime.now(tz=timeutil.TZ).timestamp())
    day_start, day_end = timeutil.day_bounds(day)
    first_day = day - timedelta(days=days - 1)
    range_start, _ = timeutil.day_bounds(first_day)

    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT c.*, r.name AS router_name, r.kind AS router_kind, r.interval_sec "
            "FROM clients c JOIN routers r ON r.id = c.router_id WHERE c.id = ?",
            (client_id,),
        ).fetchone()
        if not row:
            raise ApiError(404, "客户端不存在")
        sessions = conn.execute(
            "SELECT start_ts, end_ts, last_ts, open FROM sessions "
            "WHERE client_id = ? AND start_ts < ? AND COALESCE(end_ts, last_ts) > ? "
            "ORDER BY start_ts",
            (client_id, day_end, range_start),
        ).fetchall()
    finally:
        conn.close()

    custom_name = (row["custom_name"] or "").strip()
    hostname = (row["hostname"] or "").strip()
    mac = row["mac"] or ""
    display = custom_name or hostname or f"未知设备 · {mac[-5:].replace(':', '')}"
    threshold = max(90, float(row["interval_sec"] or 30) * 2.5)
    online = requested == today and now - int(row["last_seen"]) <= threshold
    segments = _clip_sessions(sessions, day_start, day_end)
    total_sec = sum(end - start for start, end in segments)

    day_list = []
    for offset in range(days - 1, -1, -1):
        current = day - timedelta(days=offset)
        current_start, current_end = timeutil.day_bounds(current)
        clipped = _clip_sessions(sessions, current_start, current_end)
        day_list.append(
            {
                "date": current.isoformat(),
                "totalSec": sum(end - start for start, end in clipped),
            }
        )

    return {
        "client": {
            "id": int(row["id"]),
            "routerId": int(row["router_id"]),
            "routerName": row["router_name"],
            "routerKind": row["router_kind"],
            "intervalSec": int(row["interval_sec"] or 30),
            "mac": mac,
            "ip": row["ip"] or "",
            "hostname": hostname,
            "customName": custom_name,
            "displayName": display,
            "hidden": bool(row["hidden"]),
            "sortOrder": int(row["sort_order"] or 0),
            "connectionType": row["connection_type"] or "",
            "band": row["band"] or "",
            "ssid": row["ssid"] or "",
            "channel": row["channel"] or "",
            "signal": row["signal"],
            "rxRate": row["rx_rate"],
            "txRate": row["tx_rate"],
            "firstSeen": int(row["first_seen"]),
            "lastSeen": int(row["last_seen"]),
            "online": online,
        },
        "date": requested,
        "today": today,
        "timezone": timeutil.TZ_NAME,
        "dayStart": day_start,
        "dayEnd": day_end,
        "now": now,
        "segments": segments,
        "totalSec": total_sec,
        "days": day_list,
    }


def _clean_text(value, limit: int = 200) -> str:
    if value is None:
        return ""
    if not isinstance(value, (str, int, float)):
        raise ApiError(400, "字段类型不正确")
    return str(value).strip()[:limit]


def _parse_interval(value) -> int:
    try:
        interval = int(value if value is not None else 30)
    except (TypeError, ValueError):
        raise ApiError(400, "采集间隔必须是整数秒")
    if interval < 10 or interval > 3600:
        raise ApiError(400, "采集间隔需在 10 - 3600 秒之间")
    return interval


def _validate_router_config(config: dict, existing: dict | None = None) -> dict:
    kind = _clean_text(config.get("kind") or (existing or {}).get("kind") or "demo", 20)
    if kind not in KINDS:
        raise ApiError(400, "不支持的路由器类型")
    url = _clean_text(config.get("url") if "url" in config else (existing or {}).get("url", ""), 500)
    if kind != "demo":
        if not url:
            raise ApiError(400, "请填写路由器地址")
        if "://" not in url:
            url = "http://" + url
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ApiError(400, "路由器地址需要是 http(s) URL")
    name = _clean_text(
        config.get("name") if "name" in config else (existing or {}).get("name", ""), NAME_LIMIT
    )
    if not name:
        name = {
            "demo": "演示路由器",
            "openwrt": "OpenWrt 路由器",
            "tplink": "TP-Link 路由器",
            "h3c": "H3C 路由器",
            "xiaomi": "小米路由器",
            "asus": "华硕路由器",
        }.get(kind, "我的路由器")

    password = (existing or {}).get("password", "")
    if "password" in config:
        incoming = config.get("password")
        if incoming:
            password = _clean_text(incoming, 300)
        elif config.get("clearPassword"):
            password = ""

    token = (existing or {}).get("token", "")
    if "token" in config:
        incoming = config.get("token")
        if incoming:
            token = _clean_text(incoming, 1000)
        elif config.get("clearToken"):
            token = ""

    username = _clean_text(
        config.get("username") if "username" in config else (existing or {}).get("username", ""),
        120,
    )
    if kind == "openwrt" and not username:
        raise ApiError(400, "OpenWrt 需要填写用户名（通常为 root）")
    if kind in ("tplink", "h3c", "xiaomi", "asus") and not password:
        raise ApiError(400, "请填写路由器管理密码")

    enabled = config.get("enabled", (existing or {}).get("enabled", 1))
    return {
        "name": name,
        "kind": kind,
        "url": "" if kind == "demo" else url,
        "username": username,
        "password": password,
        "token": token,
        "interval_sec": _parse_interval(
            config.get("intervalSec", (existing or {}).get("interval_sec", 30))
        ),
        "enabled": 1 if enabled else 0,
    }


def _start_poll(router_id: int) -> None:
    threading.Thread(
        target=lambda: poller.scheduler.poll_router(router_id),
        name=f"initial-poll-{router_id}",
        daemon=True,
    ).start()


def create_router(body: dict) -> dict:
    config = _validate_router_config(body)
    now = int(time.time())
    conn = db.connect()
    try:
        cur = conn.execute(
            "INSERT INTO routers (name, kind, url, username, password, token, interval_sec, enabled, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                config["name"],
                config["kind"],
                config["url"],
                config["username"],
                config["password"],
                config["token"],
                config["interval_sec"],
                config["enabled"],
                now,
            ),
        )
        router_id = int(cur.lastrowid)
        conn.commit()
    finally:
        conn.close()
    if config["kind"] == "demo":
        demo.create_demo_clients(router_id)
        poller.scheduler.poll_router(router_id)
    elif config["enabled"]:
        _start_poll(router_id)
    row = db.get_router_raw(router_id)
    return db.public_router(row)


def update_router(router_id: int, body: dict) -> dict:
    existing = db.get_router_raw(router_id)
    if not existing:
        raise ApiError(404, "路由器不存在")
    config = _validate_router_config(body, existing)
    conn = db.connect()
    try:
        conn.execute(
            "UPDATE routers SET name = ?, kind = ?, url = ?, username = ?, password = ?, "
            "token = ?, interval_sec = ?, enabled = ?, last_error = NULL WHERE id = ?",
            (
                config["name"],
                config["kind"],
                config["url"],
                config["username"],
                config["password"],
                config["token"],
                config["interval_sec"],
                config["enabled"],
                router_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    if config["kind"] == "demo":
        demo.create_demo_clients(router_id)
    if config["enabled"]:
        _start_poll(router_id)
    return db.public_router(db.get_router_raw(router_id))


def delete_router(router_id: int) -> None:
    conn = db.connect()
    try:
        cur = conn.execute("DELETE FROM routers WHERE id = ?", (router_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise ApiError(404, "路由器不存在")
    finally:
        conn.close()


def test_router(body: dict) -> dict:
    existing = None
    if body.get("id"):
        try:
            existing = db.get_router_raw(int(body["id"]))
        except (TypeError, ValueError):
            existing = None
    config = _validate_router_config(body, existing)
    started = time.time()
    try:
        adapter = adapters.build_adapter(config)
        found = adapter.fetch()
    except adapters.AdapterError as exc:
        return {"ok": False, "error": str(exc)}
    elapsed = int((time.time() - started) * 1000)
    return {
        "ok": True,
        "count": len(found),
        "elapsedMs": elapsed,
        "clients": [
            {"mac": c.mac, "ip": c.ip, "hostname": c.hostname} for c in found[:100]
        ],
    }


def reorder_router_clients(router_id: int, ids: list) -> int:
    if not isinstance(ids, list) or not all(isinstance(value, int) for value in ids):
        raise ApiError(400, "排序列表格式不正确")
    conn = db.connect()
    try:
        if not conn.execute("SELECT 1 FROM routers WHERE id = ?", (router_id,)).fetchone():
            raise ApiError(404, "路由器不存在")
        existing = {
            int(row["id"])
            for row in conn.execute("SELECT id FROM clients WHERE router_id = ?", (router_id,))
        }
        if len(ids) != len(existing) or set(ids) != existing:
            raise ApiError(400, "排序列表必须包含该路由器的全部客户端")
        conn.execute("BEGIN IMMEDIATE")
        for index, client_id in enumerate(ids):
            conn.execute(
                "UPDATE clients SET sort_order = ? WHERE id = ? AND router_id = ?",
                (index + 1, client_id, router_id),
            )
        conn.commit()
        return len(ids)
    finally:
        conn.close()


def delete_client_record(client_id: int) -> None:
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT c.last_seen, r.interval_sec FROM clients c "
            "JOIN routers r ON r.id = c.router_id WHERE c.id = ?",
            (client_id,),
        ).fetchone()
        if not row:
            raise ApiError(404, "客户端不存在")
        threshold = max(90, float(row["interval_sec"] or 30) * 2.5)
        if int(time.time()) - int(row["last_seen"] or 0) <= threshold:
            raise ApiError(409, "设备当前在线，离线后才能删除")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM sessions WHERE client_id = ?", (client_id,))
        conn.execute("DELETE FROM clients WHERE id = ?", (client_id,))
        conn.commit()
    finally:
        conn.close()


def update_client(client_id: int, body: dict) -> dict:
    conn = db.connect()
    try:
        row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        if not row:
            raise ApiError(404, "客户端不存在")
        updates = []
        params = []
        if "customName" in body:
            name = _clean_text(body.get("customName"), 60)
            updates.append("custom_name = ?")
            params.append(name)
        if "hidden" in body:
            updates.append("hidden = ?")
            params.append(1 if body.get("hidden") else 0)
        if not updates:
            raise ApiError(400, "没有需要更新的字段")
        params.append(client_id)
        conn.execute(f"UPDATE clients SET {', '.join(updates)} WHERE id = ?", params)
        conn.commit()
        row = conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
    finally:
        conn.close()
    custom_name = (row["custom_name"] or "").strip()
    hostname = (row["hostname"] or "").strip()
    mac = row["mac"] or ""
    return {
        "id": int(row["id"]),
        "customName": custom_name,
        "hidden": bool(row["hidden"]),
        "displayName": custom_name or hostname or f"未知设备 · {mac[-5:].replace(':', '')}",
    }


def export_csv(date_str: str | None) -> tuple[bytes, str]:
    data = build_day(date_str)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        ["日期", "路由器", "客户端", "自定义名称", "IP", "MAC", "在线时长(秒)", "在线时长", "在线时段", "已隐藏"]
    )
    for client in data["clients"]:
        ranges = " | ".join(
            f"{timeutil.hhmm(s)}-{timeutil.hhmm(e)}" for s, e in client["segments"]
        )
        writer.writerow(
            [
                data["date"],
                client["routerName"],
                client["hostname"] or "未知设备",
                client["customName"],
                client["ip"],
                client["mac"],
                client["totalSec"],
                timeutil.human_duration(client["totalSec"]),
                ranges,
                "是" if client["hidden"] else "否",
            ]
        )
    payload = "\ufeff" + buffer.getvalue()
    return payload.encode("utf-8"), f"router-monitor-{data['date']}.csv"


class MonitorHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        error = sys.exc_info()[1]
        if isinstance(error, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server_version = f"RouterMonitor/{__version__}"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quieter access log
        if self.path.startswith("/api/health"):
            return
        log.info("%s %s", self.command, self.path)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method: str) -> None:
        parsed = urllib.parse.urlsplit(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)
        try:
            if path.startswith("/api/"):
                self._api(method, path, query)
            elif method == "GET":
                self._static(path)
            else:
                raise ApiError(405, "不支持的请求方法")
        except ApiError as exc:
            if path.startswith("/api/"):
                self._send_json(exc.status, {"error": exc.message})
            else:
                self._send_text(exc.status, exc.message)
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            log.error("unhandled error for %s %s\n%s", method, path, traceback.format_exc())
            try:
                self._send_json(500, {"error": "服务器内部错误"})
            except Exception:
                pass

    def _api(self, method: str, path: str, query: dict) -> None:
        if method == "GET" and path == "/api/health":
            conn = db.connect()
            try:
                conn.execute("SELECT 1").fetchone()
            finally:
                conn.close()
            self._send_json(
                200,
                {
                    "status": "ok",
                    "version": __version__,
                    "timezone": timeutil.TZ_NAME,
                    "routers": len(db.list_routers()),
                },
            )
            return
        if method == "GET" and path == "/api/day":
            date_value = (query.get("date") or [None])[0]
            self._send_json(200, build_day(date_value))
            return
        if method == "GET" and path == "/api/routers":
            self._send_json(200, {"routers": db.list_routers()})
            return
        if method == "GET" and path == "/api/export.csv":
            payload, filename = export_csv((query.get("date") or [None])[0])
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
            return
        if method == "GET" and path == "/api/backup":
            raw_router = (query.get("router_id") or [None])[0]
            router_id = None
            if raw_router:
                try:
                    router_id = int(raw_router)
                except (TypeError, ValueError):
                    raise ApiError(400, "路由器参数不正确")
            try:
                payload = db.backup_bytes(router_id)
            except ValueError as exc:
                raise ApiError(404, str(exc))
            suffix = f"-router-{router_id}" if router_id is not None else ""
            filename = f"router-monitor{suffix}-{timeutil.today_str().replace('-', '')}.db"
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
            return
        if method == "POST" and path == "/api/database/reset":
            try:
                name, size = db.reset_database()
            except Exception:
                log.exception("database reset failed")
                raise ApiError(500, "删除数据库失败，原数据未变更")
            self._send_json(200, {"ok": True, "backup": name, "size": size})
            return
        backup_match = re.fullmatch(r"/api/database/backups/([^/]+)", path)
        if backup_match and method == "GET":
            name = urllib.parse.unquote(backup_match.group(1))
            try:
                payload = db.backup_file(name)
            except ValueError as exc:
                raise ApiError(404, str(exc))
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
            return
        if method == "POST" and path == "/api/restore":
            payload = self._read_raw(MAX_RESTORE)
            try:
                counts = db.restore_from_bytes(payload)
            except ValueError as exc:
                raise ApiError(400, str(exc))
            except Exception:
                log.exception("database restore failed")
                raise ApiError(500, "数据库恢复失败，原数据未变更")
            self._send_json(200, {"ok": True, "counts": counts})
            return
        if method == "POST" and path == "/api/routers":
            body = self._read_json()
            self._send_json(201, {"router": create_router(body)})
            return
        if method == "POST" and path == "/api/routers/test":
            body = self._read_json()
            self._send_json(200, test_router(body))
            return
        match = re.fullmatch(r"/api/routers/(\d+)", path)
        if match and method == "PUT":
            body = self._read_json()
            self._send_json(200, {"router": update_router(int(match.group(1)), body)})
            return
        if match and method == "DELETE":
            delete_router(int(match.group(1)))
            self._send_json(200, {"ok": True})
            return
        poll_match = re.fullmatch(r"/api/routers/(\d+)/poll", path)
        if poll_match and method == "POST":
            try:
                result = poller.scheduler.poll_router(int(poll_match.group(1)))
            except KeyError:
                raise ApiError(404, "路由器不存在")
            if result.get("busy"):
                raise ApiError(409, result.get("error", "正在采集中"))
            self._send_json(200, result)
            return
        order_match = re.fullmatch(r"/api/routers/(\d+)/order", path)
        if order_match and method == "PATCH":
            body = self._read_json()
            count = reorder_router_clients(int(order_match.group(1)), body.get("ids"))
            self._send_json(200, {"ok": True, "count": count})
            return
        client_match = re.fullmatch(r"/api/clients/(\d+)", path)
        if client_match and method == "GET":
            date_value = (query.get("date") or [None])[0]
            try:
                days = int((query.get("days") or ["7"])[0])
            except (TypeError, ValueError):
                days = 7
            self._send_json(
                200, build_client_detail(int(client_match.group(1)), date_value, days)
            )
            return
        if client_match and method == "PATCH":
            body = self._read_json()
            self._send_json(200, {"client": update_client(int(client_match.group(1)), body)})
            return
        if client_match and method == "DELETE":
            delete_client_record(int(client_match.group(1)))
            self._send_json(200, {"ok": True})
            return
        raise ApiError(404, "接口不存在")

    def _read_json(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            raise ApiError(400, "请求长度不正确")
        if length > MAX_BODY:
            raise ApiError(413, "请求体过大")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ApiError(400, "请求体不是合法 JSON")
        if not isinstance(payload, dict):
            raise ApiError(400, "请求体应为 JSON 对象")
        return payload

    def _read_raw(self, limit: int) -> bytes:
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except ValueError:
            raise ApiError(400, "请求长度不正确")
        if length <= 0:
            raise ApiError(400, "请求体为空")
        if length > limit:
            raise ApiError(413, "文件过大")
        return self.rfile.read(length)

    def _static(self, path: str) -> None:
        if path in ("/", "/index.html"):
            filename = "index.html"
        else:
            filename = urllib.parse.unquote(path.lstrip("/"))
        candidate = (STATIC_DIR / filename).resolve()
        if STATIC_DIR.resolve() not in candidate.parents and candidate != STATIC_DIR.resolve():
            raise ApiError(403, "禁止访问")
        if not candidate.is_file():
            raise ApiError(404, "页面不存在")
        content_type = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".ico": "image/x-icon",
        }.get(candidate.suffix, "application/octet-stream")
        payload = candidate.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(payload)

    def _send_json(self, status: int, payload: dict) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def _send_text(self, status: int, message: str) -> None:
        data = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    db.init_db()
    if os.environ.get("POLL_DISABLED") != "1":
        poller.scheduler.start()

    bind = os.environ.get("BIND", "0.0.0.0")
    port = int(os.environ.get("PORT", "8080"))
    httpd = MonitorHTTPServer((bind, port), Handler)
    httpd.daemon_threads = True

    def shutdown(signum, frame):
        threading.Thread(target=httpd.shutdown, daemon=True).start()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, shutdown)
        except (ValueError, OSError):
            pass

    log.info(
        "Router Monitor %s listening on http://%s:%s | data=%s | tz=%s",
        __version__,
        bind,
        port,
        db.db_path(),
        timeutil.TZ_NAME,
    )
    try:
        httpd.serve_forever()
    finally:
        poller.scheduler.stop()
        httpd.server_close()
        log.info("server stopped")


if __name__ == "__main__":
    main()
