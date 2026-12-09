"""Unit tests for router-specific parsers (no network access required)."""

import unittest

from app import adapters


class AdapterParserTest(unittest.TestCase):
    def test_tplink_password_encoder_is_deterministic(self):
        first = adapters.TpLinkAdapter.encode_password("test-password")
        second = adapters.TpLinkAdapter.encode_password("test-password")
        self.assertEqual(first, second)
        self.assertEqual(len(first), max(len(adapters.TpLinkAdapter.KEY), len("test-password")))
        self.assertNotEqual(first, "test-password")

    def test_tplink_online_hosts(self):
        payload = {
            "hosts_info": {
                "online_host": [
                    {
                        "online_host_1": {
                            "mac": "84-9A-40-D4-E0-30",
                            "ip": "192.168.0.202",
                            "hostname": "202",
                        }
                    },
                    {
                        "online_host_2": {
                            "mac": "FE-39-82-A7-A7-31",
                            "ip": "192.168.0.108",
                            "hostname": "vivo-Y37%20M",
                        }
                    },
                ]
            },
            "error_code": 0,
        }
        clients = adapters.TpLinkAdapter.parse_online_hosts(payload)
        self.assertEqual(len(clients), 2)
        self.assertEqual(clients[0].mac, "84:9A:40:D4:E0:30")
        self.assertEqual(clients[0].ip, "192.168.0.202")
        self.assertEqual(clients[1].hostname, "vivo-Y37 M")

    def test_tplink_parser_ignores_malformed_entries(self):
        payload = {"hosts_info": {"online_host": [{}, {"x": {}}, {"x": {"mac": ""}}]}}
        self.assertEqual(adapters.TpLinkAdapter.parse_online_hosts(payload), [])

    def test_h3c_mac_list_parser(self):
        html = """
        var mac_list=new Array("192.168.124.102;88:F2:BD:31:45:96;;冰箱;allow;on;WLAN;0;static;0;"
        ,"离线;08:D2:3E:22:DA:17;;Silence;allow;out;WLAN;0;static;0;"
        ,"192.168.124.101;E8:4A:54:0B:26:29;;米家智能插座3;allow;on;WLAN;0;static;0;"
        ,"192.168.124.105;EA:BB:AE:42:F4:BE;;2333;allow;on;WLAN6;0;dynamic;0;"
        );
        var onlineuser_curnum='3';
        """
        clients = adapters.H3cAdapter.parse_mac_list(html)
        self.assertEqual(len(clients), 3)
        self.assertEqual(clients[0].mac, "88:F2:BD:31:45:96")
        self.assertEqual(clients[0].hostname, "冰箱")
        self.assertEqual(clients[2].ip, "192.168.124.105")
        self.assertTrue(all(client.ip != "离线" for client in clients))

    def test_h3c_parser_rejects_missing_list(self):
        with self.assertRaises(adapters.AdapterError):
            adapters.H3cAdapter.parse_mac_list("<html>login page</html>")

    def test_h3c_rich_client_list(self):
        html = """
        var dhcpd_client_list=new Array(
        "0;e8:4a:54:0b:26:29;192.168.124.101;米家智能插座3;H3C_7C1E04;2.4G-6;65;72;直连",
        "1;ea:bb:ae:42:f4:be;192.168.124.105;2333;H3C_7C1E04_5G;5G-36;26;144;直连"
        );
        """
        clients = adapters.H3cAdapter.parse_client_list(html)
        self.assertEqual(len(clients), 2)
        self.assertEqual(clients[0].band, "2.4G")
        self.assertEqual(clients[0].channel, "6")
        self.assertEqual(clients[0].signal, 65)
        self.assertEqual(clients[0].rx_rate, 72)
        self.assertEqual(clients[1].band, "5G")
        self.assertEqual(clients[1].ssid, "H3C_7C1E04_5G")

    def test_h3c_access_list_includes_wired(self):
        html = """
        var net_mac_list=new Array("192.168.124.108(本机);D6:51:EB:55:BD:27;;Oec-turbo;allow;on;LAN;0;static;0;"
        ,"192.168.124.106;00:2B:67:79:9E:C0;;LEGION;allow;on;LAN;0;static;0;"
        ,"离线;08:D2:3E:22:DA:17;;Silence;allow;out;WLAN6;0;static;0;"
        );
        """
        clients = adapters.H3cAdapter.parse_access_list(html)
        self.assertEqual(len(clients), 2)
        self.assertEqual(clients[0].ip, "192.168.124.108")
        self.assertEqual(clients[0].connection, "wired")
        self.assertEqual(clients[0].hostname, "Oec-turbo")
        self.assertEqual(clients[1].mac, "00:2B:67:79:9E:C0")

    def test_h3c_password_encoder(self):
        encoded = adapters.H3cAdapter.encode_password("abc123")
        self.assertEqual(len(encoded), 6)
        self.assertNotEqual(encoded, "abc123")

    def test_xiaomi_device_list(self):
        payload = {
            "code": 0,
            "list": [
                {
                    "mac": "AA:BB:CC:DD:EE:01",
                    "name": "小米手机",
                    "online": 1,
                    "statistics": {"ip": "192.168.31.20"},
                },
                {
                    "mac": "AA:BB:CC:DD:EE:02",
                    "name": "离线设备",
                    "online": 0,
                    "statistics": {"ip": "192.168.31.21"},
                },
            ],
        }
        clients = adapters.XiaomiAdapter.parse_device_list(payload)
        self.assertEqual(len(clients), 1)
        self.assertEqual(clients[0].mac, "AA:BB:CC:DD:EE:01")
        self.assertEqual(clients[0].hostname, "小米手机")
        self.assertEqual(clients[0].ip, "192.168.31.20")

    def test_asus_client_list(self):
        payload = {
            "get_clientlist": {
                "AA:BB:CC:DD:EE:01": {
                    "mac": "AA:BB:CC:DD:EE:01",
                    "ip": "192.168.50.10",
                    "name": "ASUS-PC",
                    "isOnline": "1",
                },
                "AA:BB:CC:DD:EE:02": {
                    "mac": "AA:BB:CC:DD:EE:02",
                    "ip": "192.168.50.11",
                    "name": "Offline",
                    "isOnline": "0",
                },
            }
        }
        result = []
        adapters.AsusAdapter._parse_clients(payload["get_clientlist"], result, set())
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].mac, "AA:BB:CC:DD:EE:01")
        self.assertEqual(result[0].hostname, "ASUS-PC")


if __name__ == "__main__":
    unittest.main(verbosity=2)
