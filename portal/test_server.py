import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import server


class ConfigTests(unittest.TestCase):
    def test_parse_ini_strips_quotes_comments_and_sections(self):
        text = """
; comment
[WIFI]
WifiSSID = "Office WiFi"
WifiPassword = 'secret-value'
Empty=
"""
        parsed = server.parse_ini(text)
        self.assertEqual(parsed["wifissid"], "Office WiFi")
        self.assertEqual(parsed["wifipassword"], "secret-value")
        self.assertEqual(parsed["empty"], "")

    def test_load_wifi_config_never_returns_password(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.ini"
            path.write_text('WifiSSID="TestSSID"\nWifiPassword="SuperSecret123"\n', encoding="utf-8")
            cfg = server.load_wifi_config(path)
        self.assertTrue(cfg["present"])
        self.assertEqual(cfg["ssid"], "TestSSID")
        self.assertTrue(cfg["credentials_configured"])
        self.assertNotIn("SuperSecret123", json.dumps(cfg))

    def test_missing_config_is_safe(self):
        cfg = server.load_wifi_config("/definitely/not/present/config.ini")
        self.assertFalse(cfg["present"])
        self.assertEqual(cfg["ssid"], "")
        self.assertFalse(cfg["credentials_configured"])

    def test_network_reads_ssid_from_config_without_exposing_password(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.ini"
            path.write_text('WifiSSID="ConfiguredAP"\nWifiPassword="HiddenPass99"\n', encoding="utf-8")
            network = server.get_network(interface="no_such_wlan_test", config_path=path)
        self.assertEqual(network["ssid"], "ConfiguredAP")
        self.assertTrue(network["config_loaded"])
        self.assertTrue(network["credentials_configured"])
        self.assertFalse(network["connected"])
        self.assertNotIn("HiddenPass99", json.dumps(network))


class StatusTests(unittest.TestCase):
    def test_collect_status_is_read_only_metrics_only(self):
        status = server.collect_status()
        self.assertEqual(
            set(status.keys()),
            {"ok", "time", "version", "hostname", "uptime", "battery", "network", "memory", "load", "storage"},
        )
        self.assertEqual(status["version"], "3.0")
        self.assertNotIn("temperatures", status)
        self.assertNotIn("chromium", status)
        self.assertNotIn("display", status)

    def test_http_get_status_and_post_rejected(self):
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{httpd.server_address[1]}"
        try:
            with urllib.request.urlopen(base + "/api/status", timeout=3) as response:
                self.assertEqual(response.status, 200)
                payload = json.load(response)
                self.assertTrue(payload["ok"])
                self.assertEqual(payload["version"], "3.0")
            request = urllib.request.Request(base + "/api/wifi/radio", data=b"{}", method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(ctx.exception.code, 405)
            ctx.exception.close()
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()