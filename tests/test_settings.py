"""Exercise the real HTTP handler with a temporary library and no model or external traffic."""
import http.client
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from http.server import HTTPServer
from unittest.mock import patch
from urllib.error import HTTPError

from PIL import Image


class SettingsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copyfile(Path(__file__).resolve().parents[1] / "server.py", self.root / "server.py")
        self.key = self.root / "config" / "moongen" / "pexafy.key"
        self.load()
        network = patch("urllib.request.urlopen", side_effect=AssertionError("Unexpected network request"))
        self.urlopen = network.start()
        self.addCleanup(network.stop)

    def load(self):
        spec = importlib.util.spec_from_file_location("moongen_test", self.root / "server.py")
        self.app = importlib.util.module_from_spec(spec)
        with patch.dict(os.environ, XDG_CONFIG_HOME=str(self.root / "config"), MOONGEN_HOME=str(self.root)):
            spec.loader.exec_module(self.app)

    def request(self, path, data=None, status=200, **headers):
        with HTTPServer(("127.0.0.1", 0), self.app.Handler) as server:
            conn = http.client.HTTPConnection(*server.server_address, timeout=3)
            try:
                conn.request("GET" if data is None else "POST", path, None if data is None else json.dumps(data),
                             {"Connection": "close", "Content-Type": "application/json", **headers})
                server.handle_request()
                response = conn.getresponse()
                body = response.read()
                self.assertEqual(response.status, status, body)
                self.assertNotIn(b"test-secret", body)
                return json.loads(body)
            finally:
                conn.close()

    def test_local_default_and_own_photos(self):
        self.assertFalse(self.request("/state")["online"])
        self.app.state["ready"] = True
        self.assertEqual(self.request("/search?q=horse")["photos"], [])
        self.assertTrue(self.app.jobs.empty())
        self.app.photos["a" * 32] = {"src": "https://images.pexels.com/old.jpg"}
        self.request("/photo/" + "a" * 32 + ".jpg", status=404)
        data = io.BytesIO()
        Image.new("RGB", (32, 32)).save(data, "PNG")
        own = self.app.add_own(data.getvalue())
        self.assertTrue(self.app.photo_file(own["id"]).exists())
        self.urlopen.assert_not_called()

    def test_unstar_keeps_history_and_protects_the_last_copy(self):
        pid = "1" * 12
        source = self.app.OUT / f"{pid}.png"
        Image.new("RGB", (32, 32)).save(source)
        self.app.items[pid] = {"id": pid, "status": "done", "concept": "dragon"}
        saved = self.request("/save", {"id": pid})["gallery"][pid]
        copy = self.app.GALLERY / saved["file"]
        self.assertEqual(copy.read_bytes(), source.read_bytes())
        self.assertNotIn(pid, self.request("/unsave", {"id": pid})["gallery"])
        self.assertFalse(copy.exists())
        self.assertTrue(source.exists())
        self.assertIn(pid, self.app.items)

        # The image can leave History between the last UI poll and an unstar.
        self.request("/save", {"id": pid})
        self.request("/forget", {"ids": [pid]})
        self.request("/unsave", {"id": pid}, status=409)
        self.assertIn(pid, self.request("/state")["gallery"])
        self.assertEqual(copy.read_bytes(), source.read_bytes())
        self.request("/unsave", {"id": pid, "deleteLast": True})
        self.assertFalse(copy.exists())
        self.assertFalse(source.exists())
        self.assertNotIn(pid, self.app.items)

    def test_save_replace_remove_and_restart(self):
        result = self.request("/settings", {"online": True, "pexafyKey": "  test-secret-1  "})
        self.assertTrue(result["hasPexafyKey"])
        self.assertEqual(self.key.read_text().strip(), "test-secret-1")
        if os.name != "nt":
            self.assertEqual(self.key.stat().st_mode & 0o777, 0o600)
        self.assertNotIn("test-secret", self.app.SETTINGS.read_text())
        self.assertFalse((self.root / "pexafy.key").exists())
        self.load()
        state = self.request("/state")
        self.assertTrue(state["online"] and state["hasPexafyKey"])
        self.request("/settings", {"keep": 200})
        self.assertEqual(self.key.read_text().strip(), "test-secret-1")
        self.app.resting["Pexafy"] = float("inf")
        self.request("/settings", {"pexafyKey": "test-secret-2"})
        self.assertNotIn("Pexafy", self.app.resting)
        self.assertEqual(self.key.read_text().strip(), "test-secret-2")
        self.request("/settings", {"online": False})
        self.assertTrue(self.request("/state")["hasPexafyKey"])
        self.assertEqual(self.request("/search?q=dragon")["photos"], [])
        result = self.request("/settings", {"pexafyKey": None})
        self.assertFalse(result["hasPexafyKey"])
        self.assertFalse(self.key.exists())
        self.assertEqual(self.request("/state")["keep"], 200)

    def test_invalid_and_cross_origin_requests_do_not_change_settings(self):
        bad = ["  ", "test-secret\nsecond", "has spaces", "x" * 513, 12, {}]
        for key in bad:
            self.request("/settings", {"pexafyKey": key, "online": True}, status=400)
        self.request("/settings", {"online": "false"}, status=400)
        self.request("/settings", {"online": True}, status=403, Origin="https://other.example")
        self.request("/settings", {"pexafyKey": "test-secret"}, status=403, Host="other.example")
        self.request("/search?q=cat", status=403, **{"Sec-Fetch-Site": "cross-site"})
        self.assertFalse(self.request("/state")["online"])
        self.assertFalse(self.key.exists())

    def test_keyless_search_and_switching_off(self):
        self.request("/settings", {"online": True})
        self.urlopen.side_effect = None
        self.urlopen.return_value = io.BytesIO(json.dumps({"results": [
            {"id": "example", "title": "Wicker", "license": "cc0"}
        ]}).encode())
        result = self.request("/search?q=wicker")
        self.assertEqual(result["photos"][0]["source"], "Openverse")
        self.assertEqual(self.urlopen.call_args.args[0].host, "api.openverse.org")
        self.request("/settings", {"online": False})
        self.assertEqual(self.request("/search?q=willow")["photos"], [])
        self.urlopen.assert_called_once()

    def test_settings_write_failure_leaves_search_off(self):
        with patch.object(self.app, "write_settings", side_effect=PermissionError):
            self.request("/settings", {"online": True}, status=500)
        self.assertFalse(self.request("/state")["online"])

    def test_legacy_profile_is_used_in_place(self):
        old = self.root / "config" / "breed" / "pexafy.key"
        old.parent.mkdir(parents=True)
        old.write_text("test-secret-old")
        self.load()
        self.assertTrue(self.request("/state")["hasPexafyKey"])
        self.request("/settings", {"pexafyKey": "test-secret-new"})
        self.assertEqual(old.read_text().strip(), "test-secret-new")
        self.assertFalse(self.key.exists())

    def test_launcher_options_prefer_new_names(self):
        with patch.dict(os.environ, {"BREED_PORT": "8881"}, clear=True):
            self.assertEqual(self.app.option("PORT"), "8881")
            os.environ["MOONGEN_PORT"] = "8882"
            self.assertEqual(self.app.option("PORT"), "8882")

    def test_manual_and_daily_checks_request_only_public_metadata(self):
        self.request("/state")
        self.request("/updates", {}, status=403, Origin="https://other.example")
        self.request("/updates/daily", {}, status=403, Host="other.example")
        self.urlopen.assert_not_called()
        self.urlopen.side_effect = None
        for path, url in [
            ("/updates", "https://api.github.com/repos/hazlema/moongen/releases/latest"),
            ("/updates/daily", "https://github.com/hazlema/moongen/releases/latest/download/moongen-version.json"),
        ]:
            self.urlopen.return_value = io.BytesIO(b'{"tag_name":"v1.2.3","other":"unused"}')
            self.assertEqual(self.request(path, {}), {"tag_name": "v1.2.3"})
            req = self.urlopen.call_args.args[0]
            self.assertEqual(req.full_url, url)
            self.assertEqual(req.get_method(), "GET")
            self.assertIsNone(req.data)
            self.assertEqual(req.header_items(), [("User-agent", "MoonGen/" + self.app.VERSION)])

    def test_update_failure_errors_stay_local(self):
        self.urlopen.side_effect = None
        for data in [b'{}', b'[]', b'{"tag_name": 100}', b'{"tag_name":"v1.2.3-rc1"}',
                     b'{"tag_name":"v1.2.3","draft":true}', b'{"tag_name":"v1.2.3","prerelease":true}', b'invalid']:
            self.urlopen.return_value = io.BytesIO(data)
            self.request("/updates", {}, status=502)
        self.urlopen.side_effect = TimeoutError("test-secret")
        self.request("/updates/daily", {}, status=502)

    def test_legacy_key_and_pexafy_requests(self):
        legacy = self.root / "pexafy.key"
        legacy.write_text("test-secret-old")
        self.load()
        self.assertTrue(self.request("/state")["hasPexafyKey"])
        self.request("/settings", {"online": True, "pexafyKey": "test-secret-new"})
        self.assertEqual(legacy.read_text().strip(), "test-secret-new")
        self.urlopen.side_effect = None
        self.urlopen.return_value = io.BytesIO(json.dumps({"data": [
            {"photo_id": "123", "urls": {"small": "https://images.pexels.com/willow.jpg"}}
        ]}).encode())
        self.assertEqual(self.request("/search?q=willow")["photos"][0]["source"], "Pexafy")
        req = self.urlopen.call_args.args[0]
        self.assertEqual(req.host, "api.pexafy.com")
        self.assertEqual(req.get_header("X-api-key"), "test-secret-new")
        self.assertNotIn("test-secret", req.full_url)
        self.assertNotIn("test-secret", self.app.MEMORY.read_text())
        self.request("/search?q=willow")
        self.urlopen.assert_called_once()
        self.urlopen.side_effect = HTTPError(req.full_url, 401, "test-secret", {}, None)
        error = self.request("/search?q=horse", status=502)
        self.assertIn("Settings", error["error"])
        self.request("/settings", {"pexafyKey": None})
        self.assertFalse(legacy.exists())


if __name__ == "__main__":
    unittest.main()
