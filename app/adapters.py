"""Router adapters: OpenWrt ubus, generic JSON API and the built-in demo."""

from __future__ import annotations

import base64
import hashlib
import json
import random
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from . import demo


class AdapterError(Exception):
    pass


@dataclass
class ClientInfo:
    mac: str
    ip: str = ""
    hostname: str = ""
    connection: str = ""
    band: str = ""
    ssid: str = ""
    channel: str = ""
    signal: int | None = None
    rx_rate: float | None = None
    tx_rate: float | None = None


def normalize_mac(value) -> str:
    return str(value or "").strip().upper().replace("-", ":")[:64]


def _first(item: dict, keys: tuple[str, ...], default: str = "") -> str:
    for key in keys:
        value = item.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return default


def _int_or_none(value):
    try:
        return int(float(value)) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _float_or_none(value):
    try:
        return round(float(value), 1) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _is_online(item: dict) -> bool:
    for key in ("online", "active", "connected", "is_online"):
        if key in item:
            value = item[key]
            if isinstance(value, str):
                if value.strip().lower() in ("0", "false", "no", "offline", "down"):
                    return False
            elif not value:
                return False
    state = str(item.get("state", "")).strip().lower()
    if state in ("offline", "down", "disconnected"):
        return False
    if item.get("online") is False:
        return False
    return True


def _looks_like_mac(value: str) -> bool:
    value = value.replace("-", ":")
    parts = value.split(":")
    return len(parts) == 6 and all(len(part) == 2 for part in parts)


class Adapter:
    def fetch(self) -> list[ClientInfo]:
        raise NotImplementedError


class DemoAdapter(Adapter):
    def fetch(self) -> list[ClientInfo]:
        return [
            ClientInfo(
                mac=item["mac"],
                ip=item["ip"],
                hostname=item["hostname"],
                connection=item.get("connection", ""),
                band=item.get("band", ""),
                ssid=item.get("ssid", ""),
                channel=item.get("channel", ""),
                signal=item.get("signal"),
                rx_rate=item.get("rx_rate"),
                tx_rate=item.get("tx_rate"),
            )
            for item in demo.online_clients()
        ]


class TpLinkAdapter(Adapter):
    """TP-Link home routers using the dynaform /stok=/ds API.

    Tested against TL-WDR6500 (CN firmware). The same flow is used by many
    WDR/Archer models; newer models with RSA/AES login need another adapter.
    """

    KEY = "RDpbLfCPsJZ7fiv"
    ALPHABET = (
        "yLwVl0zKqws7LgKPRQ84Mdt708T1qQ3Ha7xv3H7NyU84p21BriUWBU43odz3iP4rBL3cD02KZciXTysVXiV8ngg6vL48rPJyAUw0HurW20xqxv9aYb4M9wK1Ae0wlro510qXeU07kV57fQMc8L6aLgMLwygtc0F10a0Dg70TOoouyFhdysuRMO51yY5ZlOZZLEal1h0t9YQW0Ko7oBwmCAHoic4HYbUyVeU3sfQ1xtXcPcf1aT303wAQhv66qzW"
    )
    _sessions: dict[tuple[str, str], str] = {}

    def __init__(self, router: dict):
        raw = (router.get("url") or "").strip()
        if not raw:
            raise AdapterError("请填写 TP-Link 路由器地址")
        if "://" not in raw:
            raw = "http://" + raw
        parsed = urllib.parse.urlsplit(raw)
        if not parsed.netloc:
            raise AdapterError("TP-Link 地址格式不正确")
        self.base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.host = parsed.netloc
        self.password = router.get("password") or ""
        if not self.password:
            raise AdapterError("请填写 TP-Link 管理密码")
        self.insecure = bool(router.get("insecure", 1))

    @classmethod
    def encode_password(cls, password: str) -> str:
        """Reimplementation of TP-Link's JS orgAuthPwd() substitution."""
        out = []
        for index in range(max(len(cls.KEY), len(password))):
            key_char = ord(cls.KEY[index]) if index < len(cls.KEY) else 187
            pwd_char = ord(password[index]) if index < len(password) else 187
            out.append(cls.ALPHABET[(key_char ^ pwd_char) % len(cls.ALPHABET)])
        return "".join(out)

    def _post(self, path: str, payload: dict) -> dict:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            self.base + path,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json; charset=UTF-8",
                "Accept": "application/json, text/javascript, */*; q=0.01",
                "X-Requested-With": "XMLHttpRequest",
                "Referer": self.base + "/",
                "User-Agent": "RouterMonitor/1.0",
            },
        )
        context = ssl._create_unverified_context() if self.insecure else None
        try:
            with urllib.request.urlopen(request, timeout=10, context=context) as response:
                raw = response.read(2 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"TP-Link 返回 HTTP {exc.code}") from exc
        except (urllib.error.URLError, socket.timeout) as exc:
            raise AdapterError(f"无法连接 TP-Link：{_short_error(exc)}") from exc
        try:
            data = json.loads(raw.decode("utf-8-sig", errors="replace"))
        except json.JSONDecodeError as exc:
            raise AdapterError("TP-Link 返回内容不是 JSON，请确认地址正确") from exc
        if not isinstance(data, dict):
            raise AdapterError("TP-Link 返回了意外的数据")
        return data

    def _login(self) -> str:
        result = self._post(
            "/",
            {"method": "do", "login": {"password": self.encode_password(self.password)}},
        )
        stok = result.get("stok")
        if not stok:
            code = result.get("error_code", "unknown")
            raise AdapterError(f"TP-Link 登录失败（{code}），请检查管理密码")
        return str(stok)

    @staticmethod
    def parse_online_hosts(result: dict) -> list[ClientInfo]:
        hosts = result.get("hosts_info", {}).get("online_host", [])
        clients: list[ClientInfo] = []
        seen: set[str] = set()
        for wrapper in hosts if isinstance(hosts, list) else []:
            if not isinstance(wrapper, dict):
                continue
            for info in wrapper.values():
                if not isinstance(info, dict):
                    continue
                mac = normalize_mac(info.get("mac"))
                if not mac or mac in seen:
                    continue
                seen.add(mac)
                hostname = urllib.parse.unquote(str(info.get("hostname") or "")).strip()
                connection = ""
                band = ""
                if "wifi_mode" in info or str(info.get("type")) == "1":
                    connection = "wifi"
                    band = {"0": "2.4G", "1": "5G"}.get(str(info.get("wifi_mode")), "")
                elif "type" in info:
                    connection = "wired"
                clients.append(
                    ClientInfo(
                        mac=mac,
                        ip=str(info.get("ip") or "").strip(),
                        hostname=hostname,
                        connection=connection,
                        band=band,
                    )
                )
        return clients

    def _online_hosts(self, stok: str) -> list[ClientInfo]:
        result = self._post(
            f"/stok={urllib.parse.quote(stok, safe='')}/ds",
            {"hosts_info": {"table": "online_host"}, "method": "get"},
        )
        code = result.get("error_code", 0)
        if str(code) != "0":
            raise AdapterError(f"TP-Link 会话失效（{code}）")
        return self.parse_online_hosts(result)

    def fetch(self) -> list[ClientInfo]:
        key = (self.base, self.password)
        stok = self._sessions.get(key)
        if stok:
            try:
                return self._online_hosts(stok)
            except AdapterError:
                self._sessions.pop(key, None)
        stok = self._login()
        self._sessions[key] = stok
        try:
            return self._online_hosts(stok)
        except AdapterError:
            self._sessions.pop(key, None)
            raise


class H3cAdapter(Adapter):
    """H3C Magic home routers (tested on NX54).

    Login is a form post with a substitution-encrypted password; the resulting
    session id is used as USERLOGINIDFLAG to read the mobile overview page,
    which embeds the known/online client list as the mac_list JS array.
    """

    KEY1 = "0;1;2;3;4;5;6;7;8;9;a;b;c;d;e;f;g;h;i;j;k;l;m;n;o;p;q;r;s;t;u;v;w;x;y;z;A;B;C;D;E;F;G;H;I;J;K;L;M;N;O;P;Q;R;S;T;U;V;W;X;Y;Z".split(";")
    KEY2 = "T;U;b;c;1;2;n;o;p;q;3;4;5;V;W;X;8;9;a;P;Q;R;S;e;A;B;x;y;z;G;H;I;J;Y;Z;6;7;C;D;E;F;f;g;h;i;j;k;l;m;d;0;r;s;t;u;v;w;K;L;M;N;O".split(";")
    _sessions: dict[tuple[str, str], str] = {}

    def __init__(self, router: dict):
        raw = (router.get("url") or "").strip()
        if not raw:
            raise AdapterError("请填写 H3C 路由器地址")
        if "://" not in raw:
            raw = "http://" + raw
        parsed = urllib.parse.urlsplit(raw)
        if not parsed.netloc:
            raise AdapterError("H3C 地址格式不正确")
        self.base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.password = router.get("password") or ""
        if not self.password:
            raise AdapterError("请填写 H3C 管理密码")
        self.insecure = bool(router.get("insecure", 1))

    @classmethod
    def encode_password(cls, password: str) -> str:
        table = dict(zip(cls.KEY1, cls.KEY2))
        return "".join(table.get(char, char) for char in password)

    def _open(self, path: str, data: bytes | None = None, cookie: str = "") -> bytes:
        headers = {
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Referer": self.base + "/router_password_mobile.asp",
            "User-Agent": "RouterMonitor/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if cookie:
            headers["Cookie"] = cookie
        request = urllib.request.Request(self.base + path, data=data, headers=headers)
        context = ssl._create_unverified_context() if self.insecure else None
        try:
            with urllib.request.urlopen(request, timeout=12, context=context) as response:
                return response.read(4 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"H3C 返回 HTTP {exc.code}") from exc
        except (urllib.error.URLError, socket.timeout) as exc:
            raise AdapterError(f"无法连接 H3C：{_short_error(exc)}") from exc

    def _login(self) -> str:
        encoded = self.encode_password(self.password)
        body = urllib.parse.urlencode(
            {"psd": encoded, "login_passwd": encoded, "user_level": "1"}
        ).encode()
        text = self._open("/router_password_mobile.asp", data=body).decode(
            "gb18030", errors="replace"
        )
        match = re.search(r'var\s+resultInfo\s*=\s*"([^"]*)"', text)
        if not match:
            raise AdapterError("H3C 登录响应异常，请确认地址正确")
        flag, _, session_id = match.group(1).partition(";")
        if flag != "true" or not session_id:
            raise AdapterError("H3C 登录失败，请检查管理密码，或稍后再试")
        return session_id

    @staticmethod
    def parse_mac_list(html: str) -> list[ClientInfo]:
        match = re.search(r"var\s+mac_list\s*=\s*new\s+Array\((.*?)\);", html, re.S)
        if not match:
            raise AdapterError("H3C 页面中没有找到客户端列表，可能登录已失效")
        clients: list[ClientInfo] = []
        seen: set[str] = set()
        for entry in re.findall(r'"([^"]*)"', match.group(1)):
            parts = entry.split(";")
            if len(parts) < 6:
                continue
            ip = parts[0].strip()
            status = parts[5].strip().lower()
            mac = normalize_mac(parts[1])
            if not mac or mac in seen:
                continue
            if not ip or ip in ("离线", "offline") or status not in ("on", "online", "1"):
                continue
            seen.add(mac)
            clients.append(
                ClientInfo(
                    mac=mac,
                    ip=ip,
                    hostname=parts[3].strip(),
                )
            )
        return clients

    @staticmethod
    def parse_client_list(html: str) -> list[ClientInfo]:
        """Parse the richer wireless client list (band/channel/rate/RSSI)."""
        match = re.search(r"var\s+dhcpd_client_list\s*=\s*new\s+Array\((.*?)\);", html, re.S)
        if not match:
            raise AdapterError("H3C 客户端列表页面结构已变化")
        clients: list[ClientInfo] = []
        seen: set[str] = set()
        for entry in re.findall(r'"([^"]*)"', match.group(1)):
            parts = entry.split(";")
            if len(parts) < 8:
                continue
            mac = normalize_mac(parts[1])
            if not mac or mac in seen:
                continue
            seen.add(mac)
            band_channel = parts[5].strip()
            band, _, channel = band_channel.partition("-")
            try:
                signal = int(float(parts[6]))
            except (TypeError, ValueError):
                signal = None
            try:
                rate = float(parts[7])
            except (TypeError, ValueError):
                rate = None
            clients.append(
                ClientInfo(
                    mac=mac,
                    ip=parts[2].strip(),
                    hostname=parts[3].strip(),
                    connection="wifi",
                    band=band.strip(),
                    ssid=parts[4].strip(),
                    channel=channel.strip(),
                    signal=signal,
                    rx_rate=rate,
                    tx_rate=rate,
                )
            )
        return clients

    @staticmethod
    def parse_access_list(html: str) -> list[ClientInfo]:
        """Parse the access-control list, which includes wired LAN clients."""
        match = re.search(r"var\s+net_mac_list\s*=\s*new\s+Array\((.*?)\n\s*\);", html, re.S)
        if not match:
            raise AdapterError("H3C 接入用户页面结构已变化")
        clients: list[ClientInfo] = []
        seen: set[str] = set()
        for entry in re.findall(r'"([^"]*)"', match.group(1)):
            parts = entry.split(";")
            if len(parts) < 7:
                continue
            ip = parts[0].split("(")[0].strip()
            mac = normalize_mac(parts[1])
            if not mac or mac in seen or not ip or ip == "离线":
                continue
            if parts[5].strip().lower() not in ("on", "online", "1"):
                continue
            seen.add(mac)
            link = parts[6].strip().upper()
            connection = "wired" if link == "LAN" else ("wifi" if link.startswith("WLAN") else "")
            band = "5G" if link == "WLAN6" else ("2.4G" if link == "WLAN" else "")
            clients.append(
                ClientInfo(
                    mac=mac,
                    ip=ip,
                    hostname=parts[3].strip(),
                    connection=connection,
                    band=band,
                )
            )
        return clients

    def _access_list(self, session_id: str) -> list[ClientInfo]:
        raw = self._open(
            "/mobile_access_net_list.asp",
            cookie=f"USERLOGINIDFLAG={urllib.parse.quote(session_id, safe='')}",
        )
        return self.parse_access_list(raw.decode("gb18030", errors="replace"))

    def _client_list(self, session_id: str) -> list[ClientInfo]:
        cookie = f"USERLOGINIDFLAG={urllib.parse.quote(session_id, safe='')}"
        try:
            raw = self._open("/wlan_ap_client_list.asp?refresh=yes", cookie=cookie)
            rich = self.parse_client_list(raw.decode("gb18030", errors="replace"))
        except AdapterError:
            raw = self._open("/mobile.asp", cookie=cookie)
            rich = self.parse_mac_list(raw.decode("gb18030", errors="replace"))
        try:
            access = self._access_list(session_id)
        except AdapterError:
            return rich
        merged = {client.mac: client for client in rich}
        for client in access:
            existing = merged.get(client.mac)
            if existing is None:
                merged[client.mac] = client
                continue
            if client.connection:
                existing.connection = client.connection
            if not existing.band and client.band:
                existing.band = client.band
        return list(merged.values())

    def fetch(self) -> list[ClientInfo]:
        key = (self.base, self.password)
        session_id = self._sessions.get(key)
        if session_id:
            try:
                return self._client_list(session_id)
            except AdapterError:
                self._sessions.pop(key, None)
        session_id = self._login()
        self._sessions[key] = session_id
        try:
            return self._client_list(session_id)
        except AdapterError:
            self._sessions.pop(key, None)
            raise


class XiaomiAdapter(Adapter):
    """Xiaomi / Redmi MiWiFi (experimental, SHA1 and SHA256 login modes)."""

    _sessions: dict[tuple[str, str], str] = {}

    def __init__(self, router: dict):
        raw = (router.get("url") or "").strip()
        if not raw:
            raise AdapterError("请填写小米路由器地址")
        if "://" not in raw:
            raw = "http://" + raw
        parsed = urllib.parse.urlsplit(raw)
        if not parsed.netloc:
            raise AdapterError("小米路由器地址格式不正确")
        self.base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.username = (router.get("username") or "admin").strip() or "admin"
        self.password = router.get("password") or ""
        if not self.password:
            raise AdapterError("请填写小米路由器管理密码")
        self.insecure = bool(router.get("insecure", 1))

    def _request(self, path: str, data: bytes | None = None) -> bytes:
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Referer": self.base + "/cgi-bin/luci/web",
            "User-Agent": "RouterMonitor/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        request = urllib.request.Request(
            self.base + path,
            data=data,
            headers=headers,
        )
        context = ssl._create_unverified_context() if self.insecure else None
        try:
            with urllib.request.urlopen(request, timeout=10, context=context) as response:
                return response.read(4 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"小米路由器返回 HTTP {exc.code}") from exc
        except (urllib.error.URLError, socket.timeout) as exc:
            raise AdapterError(f"无法连接小米路由器：{_short_error(exc)}") from exc

    def _home_params(self) -> tuple[str, str, int]:
        try:
            html = self._request("/cgi-bin/luci/web/home").decode("utf-8", "replace")
        except AdapterError:
            html = ""
        key_match = re.search(r"(?:var\s+)?key\s*[:=]\s*['\"]([^'\"]+)['\"]", html)
        device_match = re.search(r"(?:var\s+)?deviceId\s*[:=]\s*['\"]([^'\"]+)['\"]", html)
        mode_match = re.search(r"newEncryptMode\s*[:=]\s*([01])", html)
        mode = int(mode_match.group(1)) if mode_match else 0
        if not key_match:
            try:
                init = json.loads(self._request("/cgi-bin/luci/api/xqsystem/init_info"))
                mode = int(init.get("newEncryptMode", mode) or mode)
            except Exception:
                pass
        if not key_match:
            raise AdapterError("无法读取小米登录参数，请确认地址和固件版本")
        device_id = device_match.group(1) if device_match else ""
        return key_match.group(1), device_id, mode

    def _login(self) -> str:
        key, device_id, mode = self._home_params()
        nonce = f"0_{device_id}_{int(time.time() * 1000)}_{random.randint(1000, 9999)}"
        digest = hashlib.sha256 if mode == 1 else hashlib.sha1
        inner = digest((self.password + key).encode("utf-8")).hexdigest()
        password_hash = digest((nonce + inner).encode("utf-8")).hexdigest()
        body = urllib.parse.urlencode(
            {
                "username": self.username,
                "password": password_hash,
                "logtype": "2",
                "nonce": nonce,
            }
        ).encode()
        try:
            payload = json.loads(
                self._request("/cgi-bin/luci/api/xqsystem/login", data=body).decode(
                    "utf-8", "replace"
                )
            )
        except json.JSONDecodeError as exc:
            raise AdapterError("小米登录返回内容不是 JSON") from exc
        token = payload.get("token")
        if str(payload.get("code", "")) != "0" or not token:
            message = payload.get("msg") or payload.get("code") or "未知错误"
            raise AdapterError(f"小米登录失败：{message}")
        return str(token)

    @staticmethod
    def parse_device_list(payload: dict) -> list[ClientInfo]:
        items = payload.get("list")
        if items is None:
            items = payload.get("devices") or payload.get("data") or []
        if isinstance(items, dict):
            items = list(items.values())
        result: list[ClientInfo] = []
        seen: set[str] = set()
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            stats = item.get("statistics") if isinstance(item.get("statistics"), dict) else {}
            mac = normalize_mac(item.get("mac") or stats.get("mac"))
            if not mac or mac in seen:
                continue
            online_value = item.get("online")
            if online_value is not None:
                if str(online_value).lower() in ("0", "false", "offline", "no"):
                    continue
            seen.add(mac)
            raw_type = str(item.get("type") or "").lower()
            connection = "wifi" if raw_type in ("wifi", "wireless") else ("wired" if raw_type in ("line", "wired") else "")
            result.append(
                ClientInfo(
                    mac=mac,
                    ip=str(stats.get("ip") or item.get("ip") or "").strip(),
                    hostname=str(
                        item.get("name")
                        or item.get("hostname")
                        or item.get("origin_name")
                        or ""
                    ).strip(),
                    connection=connection,
                )
            )
        return result

    def _fetch_with(self, token: str) -> list[ClientInfo]:
        paths = (
            f"/cgi-bin/luci/;stok={urllib.parse.quote(token, safe='')}/api/xqsystem/device_list?all=0",
            f"/cgi-bin/luci/;stok={urllib.parse.quote(token, safe='')}/api/misystem/devicelist",
        )
        last_error = None
        for path in paths:
            try:
                payload = json.loads(self._request(path).decode("utf-8", "replace"))
            except (json.JSONDecodeError, AdapterError) as exc:
                last_error = exc
                continue
            if str(payload.get("code", "")) == "0":
                return self.parse_device_list(payload)
            last_error = AdapterError(str(payload.get("msg") or payload.get("code")))
        raise AdapterError(f"小米设备列表读取失败：{last_error or '未知错误'}")

    def fetch(self) -> list[ClientInfo]:
        key = (self.base, self.password)
        token = self._sessions.get(key)
        if token:
            try:
                return self._fetch_with(token)
            except AdapterError:
                self._sessions.pop(key, None)
        token = self._login()
        self._sessions[key] = token
        try:
            return self._fetch_with(token)
        except AdapterError:
            self._sessions.pop(key, None)
            raise


class AsusAdapter(Adapter):
    """ASUSWRT legacy login.cgi + appGet.cgi client list (experimental)."""

    _sessions: dict[tuple[str, str], str] = {}

    def __init__(self, router: dict):
        raw = (router.get("url") or "").strip()
        if not raw:
            raise AdapterError("请填写华硕路由器地址")
        if "://" not in raw:
            raw = "http://" + raw
        parsed = urllib.parse.urlsplit(raw)
        if not parsed.netloc:
            raise AdapterError("华硕路由器地址格式不正确")
        self.base = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, "", "", ""))
        self.username = (router.get("username") or "admin").strip() or "admin"
        self.password = router.get("password") or ""
        if not self.password:
            raise AdapterError("请填写华硕路由器管理密码")
        self.insecure = bool(router.get("insecure", 1))

    def _open(self, path: str, data: bytes | None = None, cookie: str = "") -> tuple[bytes, dict]:
        headers = {
            "Accept": "application/json, text/javascript, */*; q=0.01",
            "Referer": self.base + "/",
            "User-Agent": "RouterMonitor/1.0",
        }
        if data is not None:
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        if cookie:
            headers["Cookie"] = cookie
        request = urllib.request.Request(self.base + path, data=data, headers=headers)
        context = ssl._create_unverified_context() if self.insecure else None
        try:
            with urllib.request.urlopen(request, timeout=10, context=context) as response:
                return response.read(4 * 1024 * 1024), dict(response.headers)
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"华硕路由器返回 HTTP {exc.code}") from exc
        except (urllib.error.URLError, socket.timeout) as exc:
            raise AdapterError(f"无法连接华硕路由器：{_short_error(exc)}") from exc

    def _login(self) -> str:
        auth = base64.b64encode(f"{self.username}:{self.password}".encode()).decode()
        body = urllib.parse.urlencode({"login_authorization": auth}).encode()
        raw, headers = self._open("/login.cgi", data=body)
        token = ""
        try:
            payload = json.loads(raw.decode("utf-8", "replace"))
            token = str(payload.get("asus_token") or payload.get("token") or "")
        except json.JSONDecodeError:
            pass
        if not token:
            cookie_header = headers.get("Set-Cookie") or headers.get("set-cookie") or ""
            match = re.search(r"asus_token=([^;]+)", cookie_header)
            if match:
                token = match.group(1)
        if not token:
            raise AdapterError("华硕登录失败，请检查用户名/密码或固件兼容性")
        return token

    @staticmethod
    def _parse_clients(node, result: list[ClientInfo], seen: set[str], inherited_mac: str = "") -> None:
        if isinstance(node, list):
            for item in node:
                AsusAdapter._parse_clients(item, result, seen)
            return
        if not isinstance(node, dict):
            return
        mac = normalize_mac(node.get("mac") or inherited_mac)
        if mac and ("ip" in node or "ipAddress" in node or "name" in node or "isOnline" in node):
            online_value = node.get("isOnline", node.get("online"))
            if online_value is None or str(online_value).lower() not in ("0", "false", "offline", "no"):
                if mac not in seen:
                    seen.add(mac)
                    is_wl = str(node.get("isWL", "")).lower()
                    connection = "wifi" if is_wl == "1" else ("wired" if is_wl == "0" else "")
                    try:
                        signal = int(float(node.get("rssi"))) if node.get("rssi") is not None else None
                    except (TypeError, ValueError):
                        signal = None
                    result.append(
                        ClientInfo(
                            mac=mac,
                            ip=str(node.get("ip") or node.get("ipAddress") or "").strip(),
                            hostname=str(
                                node.get("name")
                                or node.get("nickName")
                                or node.get("alias")
                                or node.get("hostname")
                                or ""
                            ).strip(),
                            connection=connection,
                            band=str(node.get("band") or "").strip(),
                            signal=signal,
                        )
                    )
            return
        for key, value in node.items():
            next_mac = normalize_mac(key) if _looks_like_mac(str(key)) else ""
            AsusAdapter._parse_clients(value, result, seen, next_mac)

    def _fetch_with(self, token: str) -> list[ClientInfo]:
        raw, _ = self._open(
            "/appGet.cgi?hook=get_clientlist()", cookie=f"asus_token={token}"
        )
        try:
            payload = json.loads(raw.decode("utf-8", "replace"))
        except json.JSONDecodeError as exc:
            raise AdapterError("华硕客户端列表不是 JSON") from exc
        root = payload.get("get_clientlist") or payload.get("get_cfg_clientlist") or payload
        result: list[ClientInfo] = []
        self._parse_clients(root, result, set())
        return result

    def fetch(self) -> list[ClientInfo]:
        key = (self.base, self.password)
        token = self._sessions.get(key)
        if token:
            try:
                return self._fetch_with(token)
            except AdapterError:
                self._sessions.pop(key, None)
        token = self._login()
        self._sessions[key] = token
        try:
            return self._fetch_with(token)
        except AdapterError:
            self._sessions.pop(key, None)
            raise


class JsonAdapter(Adapter):
    """Generic adapter for a custom endpoint returning a JSON client list."""

    def __init__(self, router: dict):
        self.url = (router.get("url") or "").strip()
        self.token = (router.get("token") or "").strip()
        self.insecure = bool(router.get("insecure", 1))

    def _extract(self, payload) -> list:
        if isinstance(payload, list):
            return payload
        if isinstance(payload, dict):
            for key in ("clients", "devices", "results", "data", "hosts", "leases", "items", "list", "result"):
                value = payload.get(key)
                if isinstance(value, list):
                    return value
                if isinstance(value, dict) and key in ("clients", "devices", "hosts", "data"):
                    payload = value
                    break
            if isinstance(payload, dict):
                items = []
                for key, value in payload.items():
                    if _looks_like_mac(str(key)):
                        if isinstance(value, dict):
                            entry = dict(value)
                        else:
                            entry = {"hostname": str(value)}
                        entry.setdefault("mac", key)
                        items.append(entry)
                if items:
                    return items
        raise AdapterError("JSON 结构无法识别：需要客户端数组，或 {clients:[...]}")

    def fetch(self) -> list[ClientInfo]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "RouterMonitor/1.0",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        req = urllib.request.Request(self.url, headers=headers)
        ctx = ssl._create_unverified_context() if self.insecure else None
        try:
            with urllib.request.urlopen(req, timeout=8, context=ctx) as response:
                raw = response.read(2 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"接口返回 HTTP {exc.code}") from exc
        except (urllib.error.URLError, socket.timeout) as exc:
            raise AdapterError(f"无法连接 JSON 接口：{_short_error(exc)}") from exc
        try:
            payload = json.loads(raw.decode("utf-8-sig", errors="replace"))
        except json.JSONDecodeError as exc:
            raise AdapterError("接口返回的内容不是合法 JSON") from exc

        result: list[ClientInfo] = []
        seen: set[str] = set()
        for item in self._extract(payload):
            if isinstance(item, str):
                item = {"mac": item}
            if not isinstance(item, dict):
                continue
            mac = normalize_mac(
                _first(item, ("mac", "macaddr", "mac_address", "hwaddr", "clientMac", "bssid"))
            )
            if not mac or mac in seen:
                continue
            if not _is_online(item):
                continue
            seen.add(mac)
            raw_connection = _first(item, ("connection", "link", "type", "connectionType")).lower()
            if raw_connection in ("wifi", "wireless", "无线"):
                connection = "wifi"
            elif raw_connection in ("wired", "ethernet", "line", "有线"):
                connection = "wired"
            else:
                connection = ""
            result.append(
                ClientInfo(
                    mac=mac,
                    ip=_first(item, ("ip", "ipaddr", "ip_address", "address", "ipv4")),
                    hostname=_first(item, ("hostname", "name", "host", "nickname", "label")),
                    connection=connection,
                    band=_first(item, ("band", "frequency_band")),
                    ssid=_first(item, ("ssid", "essid")),
                    channel=_first(item, ("channel", "channel_width")),
                    signal=_int_or_none(item.get("signal") or item.get("rssi")),
                    rx_rate=_float_or_none(item.get("rx_rate") or item.get("rxRate")),
                    tx_rate=_float_or_none(item.get("tx_rate") or item.get("txRate")),
                )
            )
        return result


class OpenWrtAdapter(Adapter):
    """OpenWrt / LuCI adapter using the ubus JSON-RPC endpoint."""

    def __init__(self, router: dict):
        url = (router.get("url") or "").strip().rstrip("/")
        if not url:
            raise AdapterError("请填写 OpenWrt 地址")
        if "://" not in url:
            url = "http://" + url
        parsed = urllib.parse.urlsplit(url)
        if not parsed.netloc:
            raise AdapterError("OpenWrt 地址格式不正确")
        path = parsed.path.rstrip("/")
        if not path.endswith("/ubus"):
            path = (path + "/ubus") if path else "/ubus"
        self.endpoint = urllib.parse.urlunsplit(
            (parsed.scheme, parsed.netloc, path, parsed.query, "")
        )
        self.username = (router.get("username") or "").strip()
        self.password = router.get("password") or ""
        self.insecure = bool(router.get("insecure", 1))

    def _post(self, params: list) -> dict:
        body = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": "call", "params": params}
        ).encode()
        req = urllib.request.Request(
            self.endpoint,
            data=body,
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        ctx = ssl._create_unverified_context() if self.insecure else None
        try:
            with urllib.request.urlopen(req, timeout=7, context=ctx) as response:
                raw = response.read(2 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            raise AdapterError(f"OpenWrt 返回 HTTP {exc.code}，请确认已启用 ubus/HTTP") from exc
        except (urllib.error.URLError, socket.timeout) as exc:
            raise AdapterError(f"无法连接 OpenWrt：{_short_error(exc)}") from exc
        try:
            payload = json.loads(raw.decode("utf-8-sig", errors="replace"))
        except json.JSONDecodeError as exc:
            raise AdapterError("OpenWrt 返回内容不是 JSON，请确认地址指向 ubus 接口") from exc
        if not isinstance(payload, dict):
            raise AdapterError("OpenWrt 返回了意外的数据")
        if payload.get("error"):
            err = payload["error"]
            message = err.get("message") if isinstance(err, dict) else str(err)
            raise AdapterError(f"ubus 调用失败：{message}")
        result = payload.get("result")
        if not isinstance(result, list) or not result:
            raise AdapterError("OpenWrt 返回了意外的结果")
        if result[0] != 0:
            detail = result[1] if len(result) > 1 else ""
            if isinstance(detail, dict):
                detail = detail.get("message") or detail.get("error") or str(detail)
            raise AdapterError(f"ubus 调用失败（{result[0]}）：{detail}")
        return result[1] if len(result) > 1 else {}

    def _login(self) -> str:
        data = self._post(
            [
                "00000000000000000000000000000000",
                "session",
                "login",
                {
                    "username": self.username,
                    "password": self.password,
                    "timeout": 300,
                },
            ]
        )
        sid = data.get("ubus_rpc_session") if isinstance(data, dict) else None
        if not sid:
            raise AdapterError("登录失败：请检查用户名和密码")
        return sid

    def _metadata(self, sid: str) -> dict[str, dict]:
        meta: dict[str, dict] = {}
        try:
            hints = self._post([sid, "luci-rpc", "getHostHints", {}])
            if isinstance(hints, dict):
                for mac, info in hints.items():
                    if not _looks_like_mac(str(mac)) or not isinstance(info, dict):
                        continue
                    name = str(info.get("name") or "").strip()
                    ip = ""
                    for key in ("ipv4", "ip"):
                        if info.get(key):
                            ip = str(info[key])
                            break
                    if not ip:
                        addrs = info.get("ipaddrs")
                        if isinstance(addrs, list) and addrs:
                            ip = str(addrs[0])
                    meta[normalize_mac(mac)] = {"hostname": name, "ip": ip}
        except AdapterError:
            pass
        try:
            leases = self._post([sid, "luci-rpc", "getDHCPLeases", {}])
            if isinstance(leases, dict):
                items = leases.get("dhcp_leases") or leases.get("leases") or []
                for lease in items if isinstance(items, list) else []:
                    if not isinstance(lease, dict):
                        continue
                    mac = normalize_mac(lease.get("macaddr") or lease.get("mac"))
                    if not mac:
                        continue
                    entry = meta.setdefault(mac, {"hostname": "", "ip": ""})
                    entry["hostname"] = str(lease.get("hostname") or entry["hostname"]).strip()
                    entry["ip"] = str(lease.get("ipaddr") or lease.get("ip") or entry["ip"]).strip()
        except AdapterError:
            pass
        return meta

    def fetch(self) -> list[ClientInfo]:
        sid = self._login()
        devices_raw = self._post([sid, "iwinfo", "devices", {}])
        if isinstance(devices_raw, dict):
            devices = devices_raw.get("devices") or []
        elif isinstance(devices_raw, list):
            devices = devices_raw
        else:
            devices = []
        meta = self._metadata(sid)
        result: list[ClientInfo] = []
        seen: set[str] = set()
        for device in devices:
            radio: dict = {}
            try:
                info = self._post([sid, "iwinfo", "info", {"device": device}])
                if isinstance(info, dict):
                    radio = info
            except AdapterError:
                pass
            band = _band_from_freq(radio.get("frequency") or radio.get("freq"))
            channel = str(radio.get("channel") or "").strip()
            ssid = str(radio.get("ssid") or "").strip()
            try:
                assoc = self._post([sid, "iwinfo", "assoclist", {"device": device}])
            except AdapterError as exc:
                # Some radios report a transient error; keep scanning the others.
                if len(devices) == 1:
                    raise AdapterError(f"读取无线客户端失败：{exc}") from exc
                continue
            if isinstance(assoc, dict):
                stations = assoc.get("results") or []
            elif isinstance(assoc, list):
                stations = assoc
            else:
                stations = []
            for station in stations:
                if not isinstance(station, dict):
                    continue
                mac = normalize_mac(station.get("mac") or station.get("addr"))
                if not mac or mac in seen:
                    continue
                seen.add(mac)
                info = meta.get(mac, {})
                rx_rate = _rate_to_mbps((station.get("rx") or {}).get("rate"))
                tx_rate = _rate_to_mbps((station.get("tx") or {}).get("rate"))
                try:
                    signal = int(station.get("signal")) if station.get("signal") is not None else None
                except (TypeError, ValueError):
                    signal = None
                result.append(
                    ClientInfo(
                        mac=mac,
                        ip=info.get("ip", ""),
                        hostname=info.get("hostname", ""),
                        connection="wifi",
                        band=band,
                        ssid=ssid,
                        channel=channel,
                        signal=signal,
                        rx_rate=rx_rate,
                        tx_rate=tx_rate,
                    )
                )
        return result


def _band_from_freq(freq) -> str:
    try:
        value = float(freq)
    except (TypeError, ValueError):
        return ""
    if 2400 <= value < 2500:
        return "2.4G"
    if 4900 <= value < 5925:
        return "5G"
    if value >= 5925:
        return "6G"
    return ""


def _rate_to_mbps(value) -> float | None:
    try:
        rate = float(value)
    except (TypeError, ValueError):
        return None
    if rate <= 0:
        return None
    if rate > 1_000_000:
        rate = rate / 1_000_000
    elif rate > 10_000:
        rate = rate / 1_000
    return round(rate, 1)


def _short_error(exc: Exception) -> str:
    reason = getattr(exc, "reason", None)
    text = str(reason or exc)
    return text[:160]


def build_adapter(config: dict) -> Adapter:
    kind = (config.get("kind") or "demo").strip()
    if kind == "openwrt":
        return OpenWrtAdapter(config)
    if kind == "tplink":
        return TpLinkAdapter(config)
    if kind == "h3c":
        return H3cAdapter(config)
    if kind == "xiaomi":
        return XiaomiAdapter(config)
    if kind == "asus":
        return AsusAdapter(config)
    if kind == "json":
        return JsonAdapter(config)
    if kind == "demo":
        return DemoAdapter()
    raise AdapterError(f"未知的路由器类型：{kind}")
