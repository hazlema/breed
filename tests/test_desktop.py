"""First-run and private window checks. Never start the model or touch the user's library."""
import contextlib
import http.client
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, call, patch

import model_files

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location("test_" + name, ROOT / (name + ".py"))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


class DesktopTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        profile = Path(folder.name) / "MoonGen profile"
        # Windows may spell TEMP with a short name. Compare against the same
        # resolved directory as the installer and server, but pass the original path.
        self.home = profile.resolve()
        environment = patch.dict(os.environ, MOONGEN_HOME=str(profile), MOONGEN_DESKTOP="1",
                                 XDG_CONFIG_HOME=str(Path(folder.name) / "config"))
        environment.start()
        self.addCleanup(environment.stop)
        self.setup = module("setup_moongen")
        self.output = io.StringIO()

    def test_model_reuse_does_not_need_the_network(self):
        with patch.object(model_files, "model_path") as load:
            self.setup.prepare_model()
        load.assert_called_once_with()

    def test_missing_model_resumes_and_reports_downloaded_bytes(self):
        loads = []
        def load(**kwargs):
            loads.append(kwargs.get("download", False))
            if not loads[-1]:
                raise FileNotFoundError("Interrupted download")
            bar = kwargs["progress"]()
            bar.unit, bar.desc, bar.n = "B", "Downloading bytes", 1062
            bar.display()
            bar.desc = "Reconstructing"
            bar.display()

        with patch.dict(sys.modules, {"tqdm": types.SimpleNamespace(tqdm=object)}), \
                patch.object(model_files, "model_path", load), contextlib.redirect_stdout(self.output):
            self.setup.prepare_model()
        self.assertEqual(loads, [False, True])
        self.assertEqual(self.output.getvalue(), "MOONGEN_BYTES 1062\n")

    def test_resume_after_interrupting_venv_creation(self):
        setup = self.setup
        setup.PYTHON.parent.mkdir(parents=True)
        setup.PYTHON.touch()
        (setup.ENV / "pyvenv.cfg").touch()
        with patch.object(setup, "run") as run, contextlib.redirect_stdout(self.output):
            setup.install(True)
        self.assertEqual(run.call_args_list[0], call(Path(sys.executable).resolve(), "-m", "venv", setup.ENV))
        self.assertTrue(setup.CPU_MARKER.is_file())
        self.assertTrue(setup.PYTHON.is_relative_to(self.home))
        self.assertIn("torch==2.11.0+cpu", run.call_args_list[1].args)
        self.assertIn("MOONGEN_STAGE model", self.output.getvalue())

    def test_unavailable_cuda_fails_before_the_model_download(self):
        torch = Mock()
        torch.cuda.is_available.return_value = False
        with patch.dict(sys.modules, {"torch": torch}), contextlib.redirect_stdout(self.output):
            with self.assertRaises(SystemExit):
                self.setup.check_cuda()
        self.assertIn("MOONGEN_STAGE cuda_missing", self.output.getvalue())

    def test_browser_and_desktop_respect_the_same_library_lock(self):
        server = module("server")
        server.DESKTOP = False
        with server.library_lock():
            with self.assertRaisesRegex(SystemExit, "Cannot lock"):
                with server.library_lock():
                    self.fail("A second server opened the same library")
        with server.library_lock():
            pass

    def test_desktop_session_is_scoped_to_its_own_path_and_port(self):
        app = module("server")
        self.assertEqual(app.OUT.parent, self.home)
        self.assertEqual(app.GALLERY.parent, self.home)
        self.assertNotEqual(app.HERE, self.home)
        with app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as server:
            prefix = server.desktop_prefix = "/" + "a" * 32 + "/"
            def request(path, expected=200, data=None, **headers):
                conn = http.client.HTTPConnection(*server.server_address, timeout=5)
                try:
                    conn.request("GET" if data is None else "POST", path, json.dumps(data) if data else None,
                                 {"Content-Type": "application/json", "Connection": "close", **headers})
                    server.handle_request()
                    response = conn.getresponse()
                    body = response.read()
                    self.assertEqual(response.status, expected, path)
                    self.assertEqual(response.getheader("Referrer-Policy"), "no-referrer")
                    self.assertEqual(response.getheader("X-Frame-Options"), "DENY")
                    return body
                finally:
                    conn.close()

            for path in ("/", "/state", "/settings", "/another/state", prefix + "setup_moongen.py",
                         prefix + "runtime/uv", prefix + "server.py", prefix + "install"):
                request(path, 404)
            request(prefix + "state", 404, Host="127.0.0.1:1")
            request(prefix + "settings", 404, {"keep": 42}, Origin="https://example.org")
            self.assertFalse(app.SETTINGS.exists())
            page = request(prefix)
            self.assertIn(b"<html data-desktop", page)
            self.assertIn(b'src="./ui.js"', page)
            for path in app.UI_ASSETS:
                request(prefix + path[1:])
            request(prefix + "settings", data={"keep": 42}, Origin=f"http://127.0.0.1:{server.server_port}")
            self.assertEqual(json.loads(app.SETTINGS.read_bytes())["keep"], 42)
            self.assertEqual(json.loads(request(prefix + "state"))["keep"], 42)
