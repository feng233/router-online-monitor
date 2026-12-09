"""Deterministic demo router data, used to preview the UI without hardware."""

from __future__ import annotations

import random
import time
from datetime import date, timedelta

from . import db, timeutil

# Times are local minutes since midnight. Weekday: Monday=0.
DEMO_CLIENTS: list[dict] = [
    {
        "mac": "A4:CF:12:8B:31:0A",
        "hostname": "小明的 iPhone",
        "ip": "192.168.1.101",
        "connection": "wifi",
        "band": "5G",
        "ssid": "Home-5G",
        "channel": "36",
        "signal": -48,
        "rx_rate": 866,
        "tx_rate": 866,
        "weekday": [(430, 485), (740, 790), (1085, 1420)],
        "weekend": [(540, 720), (780, 840), (1020, 1435)],
        "split": True,
    },
    {
        "mac": "D8:3A:DD:4E:72:11",
        "hostname": "客厅电视",
        "ip": "192.168.1.102",
        "connection": "wifi",
        "band": "5G",
        "ssid": "Home-5G",
        "channel": "149",
        "signal": -62,
        "rx_rate": 780,
        "tx_rate": 780,
        "weekday": [(1140, 1400)],
        "weekend": [(600, 705), (1140, 1415)],
        "split": False,
    },
    {
        "mac": "3C:22:FB:9A:04:C7",
        "hostname": "工作笔记本",
        "ip": "192.168.1.103",
        "connection": "wifi",
        "band": "5G",
        "ssid": "Home-5G",
        "channel": "44",
        "signal": -45,
        "rx_rate": 1200,
        "tx_rate": 1200,
        "weekday": [(520, 720), (810, 1105)],
        "weekend": [(600, 690), (930, 1080)],
        "split": True,
    },
    {
        "mac": "7E:5B:6C:21:8F:33",
        "hostname": "iPad",
        "ip": "192.168.1.104",
        "connection": "wifi",
        "band": "5G",
        "ssid": "Home-5G",
        "channel": "36",
        "signal": -55,
        "rx_rate": 866,
        "tx_rate": 866,
        "weekday": [(1200, 1350)],
        "weekend": [(600, 700), (1200, 1350)],
        "split": False,
    },
    {
        "mac": "54:48:E6:0D:19:B2",
        "hostname": "智能音箱",
        "ip": "192.168.1.105",
        "connection": "wifi",
        "band": "2.4G",
        "ssid": "Home-2.4G",
        "channel": "6",
        "signal": -60,
        "rx_rate": 72,
        "tx_rate": 72,
        "weekday": [(390, 1385)],
        "weekend": [(405, 1390)],
        "split": False,
    },
    {
        "mac": "B0:4E:26:77:AA:90",
        "hostname": "门口摄像头",
        "ip": "192.168.1.106",
        "connection": "wired",
        "band": "",
        "ssid": "",
        "channel": "",
        "signal": None,
        "rx_rate": 1000,
        "tx_rate": 1000,
        "weekday": [(0, 1440)],
        "weekend": [(0, 1440)],
        "split": False,
        "jitter": False,
    },
    {
        "mac": "6A:11:9F:C3:52:0E",
        "hostname": "访客手机",
        "ip": "192.168.1.107",
        "connection": "wifi",
        "band": "2.4G",
        "ssid": "Home-Guest",
        "channel": "11",
        "signal": -70,
        "rx_rate": 144,
        "tx_rate": 144,
        "weekday": [(870, 975)],
        "weekend": [(840, 990)],
        "split": False,
        "days": [1, 3, 4, 5],
    },
]


def _rules_for(client: dict, day: date) -> list[tuple[int, int]]:
    if "days" in client and day.weekday() not in client["days"]:
        return []
    if day.weekday() >= 5:
        return list(client["weekend"])
    return list(client["weekday"])


def segments_for(mac: str, day: date) -> list[tuple[int, int]]:
    """Return deterministic online epoch ranges for one demo client and day."""
    client = next((c for c in DEMO_CLIENTS if c["mac"] == mac), None)
    if client is None:
        return []
    rng = random.Random(f"{mac}|{day.isoformat()}")
    day_start, day_end = timeutil.day_bounds(day)
    result: list[tuple[int, int]] = []
    for raw_start, raw_end in _rules_for(client, day):
        start, end = raw_start, raw_end
        if client.get("jitter", True):
            start += rng.randint(-7, 7)
            end += rng.randint(-7, 7)
        start = max(0, min(1440, start))
        end = max(0, min(1440, end))
        if end - start < 5:
            continue
        pieces = [(start, end)]
        if client.get("split", False) and end - start >= 150 and rng.random() < 0.85:
            cut = rng.randint(start + 45, end - 45)
            gap = rng.randint(2, 9)
            pieces = [(start, cut), (min(end, cut + gap), end)]
        for a, b in pieces:
            if b - a < 3:
                continue
            result.append((day_start + a * 60, day_start + b * 60))
    result.sort()
    return result


def is_online(mac: str, now: int | None = None) -> bool:
    if now is None:
        now = int(time.time())
    day = timeutil.parse_date(timeutil.today_str(now))
    return any(start <= now < end for start, end in segments_for(mac, day))


def create_demo_clients(router_id: int, days: int = 14) -> None:
    """Create the demo devices and backfill closed sessions for past days."""
    now = int(time.time())
    today = timeutil.parse_date(timeutil.today_str(now))
    conn = db.connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        for index, client in enumerate(DEMO_CLIENTS, start=1):
            existing = conn.execute(
                "SELECT id FROM clients WHERE router_id = ? AND mac = ?",
                (router_id, client["mac"]),
            ).fetchone()
            if existing:
                client_id = existing["id"]
            else:
                cur = conn.execute(
                    "INSERT INTO clients (router_id, mac, ip, hostname, sort_order, "
                    "connection_type, band, ssid, channel, signal, rx_rate, tx_rate, "
                    "first_seen, last_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        router_id,
                        client["mac"],
                        client["ip"],
                        client["hostname"],
                        index,
                        client.get("connection", ""),
                        client.get("band", ""),
                        client.get("ssid", ""),
                        client.get("channel", ""),
                        client.get("signal"),
                        client.get("rx_rate"),
                        client.get("tx_rate"),
                        now,
                        now,
                    ),
                )
                client_id = cur.lastrowid

            session_count = conn.execute(
                "SELECT COUNT(*) FROM sessions WHERE client_id = ?", (client_id,)
            ).fetchone()[0]
            if session_count:
                continue

            first_seen = None
            last_seen = None
            for offset in range(days, -1, -1):
                day = today - timedelta(days=offset)
                for start, end in segments_for(client["mac"], day):
                    start = min(start, now)
                    end = min(end, now)
                    if end - start < 60:
                        continue
                    conn.execute(
                        "INSERT INTO sessions (client_id, start_ts, end_ts, last_ts, open) "
                        "VALUES (?, ?, ?, ?, 0)",
                        (client_id, start, end, end),
                    )
                    first_seen = start if first_seen is None else min(first_seen, start)
                    last_seen = end if last_seen is None else max(last_seen, end)

            if first_seen is not None:
                conn.execute(
                    "UPDATE clients SET first_seen = ?, last_seen = ? WHERE id = ?",
                    (first_seen, last_seen or now, client_id),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def online_clients(now: int | None = None) -> list[dict]:
    if now is None:
        now = int(time.time())
    day = timeutil.parse_date(timeutil.today_str(now))
    result = []
    for client in DEMO_CLIENTS:
        if any(start <= now < end for start, end in segments_for(client["mac"], day)):
            result.append(
                {
                    "mac": client["mac"],
                    "ip": client["ip"],
                    "hostname": client["hostname"],
                    "connection": client.get("connection", ""),
                    "band": client.get("band", ""),
                    "ssid": client.get("ssid", ""),
                    "channel": client.get("channel", ""),
                    "signal": client.get("signal"),
                    "rx_rate": client.get("rx_rate"),
                    "tx_rate": client.get("tx_rate"),
                }
            )
    return result
