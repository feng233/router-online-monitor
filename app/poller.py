"""Background scheduler that turns router client lists into online sessions."""

from __future__ import annotations

import logging
import os
import threading
import time

from . import adapters, db

log = logging.getLogger("router-monitor.poller")


class Poller:
    def __init__(self, retention_days: int = 365):
        self.retention_days = retention_days
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._inflight: set[int] = set()
        self._last_purge = 0.0

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="router-poller", daemon=True)
        self._thread.start()
        log.info("poller started (retention=%s days)", self.retention_days)

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=3)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._tick()
            except Exception:  # keep the scheduler alive no matter what
                log.exception("scheduler tick failed")
            self._stop.wait(2)

    def _tick(self) -> None:
        now = time.time()
        conn = db.connect()
        try:
            routers = [dict(r) for r in conn.execute(
                "SELECT * FROM routers WHERE enabled = 1 ORDER BY id"
            ).fetchall()]
        finally:
            conn.close()
        for router in routers:
            interval = max(10, int(router.get("interval_sec") or 30))
            last = router.get("last_poll_at") or 0
            if now - last >= interval:
                self._spawn(router)

        if now - self._last_purge > 3600:
            self._last_purge = now
            try:
                removed = db.purge_old_sessions(self.retention_days)
                if removed:
                    log.info("purged %s expired sessions", removed)
            except Exception:
                log.exception("retention purge failed")

    def _spawn(self, router: dict) -> None:
        thread = threading.Thread(
            target=self._safe_poll,
            args=(router,),
            name=f"poll-router-{router['id']}",
            daemon=True,
        )
        thread.start()

    def _safe_poll(self, router: dict) -> None:
        try:
            self.poll_once(router)
        except Exception:
            log.exception("unexpected poll failure for router %s", router.get("id"))

    def poll_router(self, router_id: int) -> dict:
        router = db.get_router_raw(router_id)
        if not router:
            raise KeyError("router not found")
        return self.poll_once(router)

    def poll_once(self, router: dict) -> dict:
        router_id = int(router["id"])
        with self._lock:
            if router_id in self._inflight:
                return {"ok": False, "busy": True, "error": "该路由器正在采集中，请稍后再试"}
            self._inflight.add(router_id)
        started = time.time()
        try:
            adapter = adapters.build_adapter(router)
            clients = adapter.fetch()
            deduped: dict[str, adapters.ClientInfo] = {}
            for client in clients:
                mac = adapters.normalize_mac(client.mac)
                if mac:
                    deduped[mac] = adapters.ClientInfo(
                        mac=mac, ip=client.ip, hostname=client.hostname
                    )
            values = list(deduped.values())
            self._store(router, values)
            elapsed = int((time.time() - started) * 1000)
            log.info(
                "router %s (%s) polled: %s online, %sms",
                router_id,
                router.get("name", ""),
                len(values),
                elapsed,
            )
            return {
                "ok": True,
                "count": len(values),
                "elapsedMs": elapsed,
                "clients": [
                    {"mac": c.mac, "ip": c.ip, "hostname": c.hostname} for c in values[:100]
                ],
            }
        except adapters.AdapterError as exc:
            message = str(exc)[:400]
            self._mark_error(router_id, message)
            return {"ok": False, "error": message}
        except Exception as exc:  # defensive: never kill the scheduler
            log.exception("poll crashed for router %s", router_id)
            self._mark_error(router_id, f"采集失败：{type(exc).__name__}: {exc}"[:400])
            return {"ok": False, "error": "采集失败，请查看服务日志"}
        finally:
            with self._lock:
                self._inflight.discard(router_id)

    def _mark_error(self, router_id: int, message: str) -> None:
        conn = db.connect()
        try:
            conn.execute(
                "UPDATE routers SET last_poll_at = ?, last_error = ? WHERE id = ?",
                (int(time.time()), message, router_id),
            )
            conn.commit()
        finally:
            conn.close()

    def _store(self, router: dict, clients: list[adapters.ClientInfo]) -> None:
        now = int(time.time())
        interval = max(10, int(router.get("interval_sec") or 30))
        gap = max(120, interval * 3)
        conn = db.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            seen_client_ids: set[int] = set()
            for client in clients:
                row = conn.execute(
                    "SELECT id FROM clients WHERE router_id = ? AND mac = ?",
                    (router["id"], client.mac),
                ).fetchone()
                if row:
                    client_id = int(row["id"])
                    updates = ["last_seen = ?"]
                    params: list = [now]
                    for field, value in (
                        ("ip", client.ip),
                        ("hostname", client.hostname),
                        ("connection_type", client.connection),
                        ("band", client.band),
                        ("ssid", client.ssid),
                        ("channel", client.channel),
                        ("signal", client.signal),
                        ("rx_rate", client.rx_rate),
                        ("tx_rate", client.tx_rate),
                    ):
                        if value not in (None, ""):
                            updates.append(f"{field} = ?")
                            params.append(value)
                    params.append(client_id)
                    conn.execute(
                        f"UPDATE clients SET {', '.join(updates)} WHERE id = ?", params
                    )
                else:
                    next_order = conn.execute(
                        "SELECT COALESCE(MAX(sort_order), 0) + 1 FROM clients WHERE router_id = ?",
                        (router["id"],),
                    ).fetchone()[0]
                    cur = conn.execute(
                        "INSERT INTO clients (router_id, mac, ip, hostname, sort_order, "
                        "connection_type, band, ssid, channel, signal, rx_rate, tx_rate, "
                        "first_seen, last_seen) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (
                            router["id"],
                            client.mac,
                            client.ip,
                            client.hostname,
                            next_order,
                            client.connection,
                            client.band,
                            client.ssid,
                            client.channel,
                            client.signal,
                            client.rx_rate,
                            client.tx_rate,
                            now,
                            now,
                        ),
                    )
                    client_id = int(cur.lastrowid)
                seen_client_ids.add(client_id)

                opens = conn.execute(
                    "SELECT id, last_ts FROM sessions WHERE client_id = ? AND open = 1 "
                    "ORDER BY start_ts DESC",
                    (client_id,),
                ).fetchall()
                if len(opens) > 1:
                    for extra in opens[1:]:
                        conn.execute(
                            "UPDATE sessions SET end_ts = ?, open = 0 WHERE id = ?",
                            (extra["last_ts"], extra["id"]),
                        )
                if opens:
                    session = opens[0]
                    if now - session["last_ts"] > gap:
                        conn.execute(
                            "UPDATE sessions SET end_ts = ?, open = 0 WHERE id = ?",
                            (session["last_ts"], session["id"]),
                        )
                        conn.execute(
                            "INSERT INTO sessions (client_id, start_ts, last_ts, open) "
                            "VALUES (?, ?, ?, 1)",
                            (client_id, now, now),
                        )
                    else:
                        conn.execute(
                            "UPDATE sessions SET last_ts = ? WHERE id = ?",
                            (now, session["id"]),
                        )
                else:
                    conn.execute(
                        "INSERT INTO sessions (client_id, start_ts, last_ts, open) "
                        "VALUES (?, ?, ?, 1)",
                        (client_id, now, now),
                    )

            stale = conn.execute(
                "SELECT s.id, s.client_id, s.last_ts FROM sessions s "
                "JOIN clients c ON c.id = s.client_id "
                "WHERE c.router_id = ? AND s.open = 1",
                (router["id"],),
            ).fetchall()
            for session in stale:
                if int(session["client_id"]) in seen_client_ids:
                    continue
                if now - int(session["last_ts"]) > gap:
                    conn.execute(
                        "UPDATE sessions SET end_ts = ?, open = 0 WHERE id = ?",
                        (session["last_ts"], session["id"]),
                    )

            conn.execute(
                "UPDATE routers SET last_poll_at = ?, last_ok_at = ?, last_error = NULL WHERE id = ?",
                (now, now, router["id"]),
            )
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


def _retention_days() -> int:
    try:
        return max(0, int(os.environ.get("RETENTION_DAYS", "365")))
    except ValueError:
        return 365


scheduler = Poller(retention_days=_retention_days())
