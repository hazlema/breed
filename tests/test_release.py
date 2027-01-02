"""Exercise a packaged MoonGen install without CUDA, external requests or a model download."""
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import release

TARGET = "windows-x64" if os.name == "nt" else "linux-x64"
ARCHIVE = release.DIST / release.TARGETS[TARGET]


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dest = Path(self.temp.name) / "clean installation"
        self.dest.mkdir()

    @unittest.skipUnless(ARCHIVE.exists(), "Build the release for this platform first")
    def test_clean_install(self):
        if os.name == "nt":
            with zipfile.ZipFile(ARCHIVE) as z:
                desktop = "MoonGen/MoonGen.exe" in z.namelist()
        else:
            with tarfile.open(ARCHIVE, "r:xz") as tar:
                desktop = "MoonGen/MoonGen" in tar.getnames()
        if os.environ.get("MOONGEN_TEST_WINDOW") == "1":
            self.assertTrue(desktop, "Missing desktop launcher")
        release.verify(TARGET if desktop else None)
        if os.name == "nt":
            with zipfile.ZipFile(release.DIST / release.WINDOWS) as z:
                z.extractall(self.dest)
            launch = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                      str(self.dest / "MoonGen/run.ps1"), "-Check"]
        else:
            with tarfile.open(release.DIST / release.LINUX) as tar:
                tar.extractall(self.dest, filter="data")
            launch = [str(self.dest / "MoonGen/run.sh"), "--check"]
        app = self.dest / "MoonGen"
        if desktop:
            exe = ".exe" if os.name == "nt" else ""
            uv = app / "runtime" / ("uv" + exe)
            self.assertTrue(subprocess.check_output([uv, "--version"], text=True).startswith("uv "))
            if os.environ.get("MOONGEN_TEST_WINDOW") == "1":
                self.check_window(app / ("MoonGen" + exe))
        self.assertIn("MoonGen is not running", subprocess.check_output(launch, cwd=self.dest, text=True))
        help_text = subprocess.check_output([sys.executable, app / "setup_moongen.py", "--help"], cwd=self.dest, text=True)
        self.assertIn("--cpu", help_text)
        self.assertFalse((app / ".venv").exists())
        self.assertFalse((app / "gallery").exists())
        self.assertFalse((app / "out").exists())
        # Import from the extracted copy in a separate interpreter. Neither a model nor Torch is needed.
        subprocess.run([sys.executable, "-c", """
import http.client, json, threading
import server
assert not server.items and not server.gallery and not server.keyed()
with server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler) as httpd:
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    conn = http.client.HTTPConnection(*httpd.server_address, timeout=5)
    for path in ["/", "/state", "/favicon.ico", *server.UI_ASSETS, "/server.py", "/pexafy.key", "/brand/../server.py"]:
        conn.request("GET", path)
        response = conn.getresponse()
        body = response.read()
        assert response.status == (404 if path.endswith((".key", ".py")) else 200), path
        if path == "/":
            assert b"MoonGen" in body and server.VERSION.encode() in body and b"cow-body" in body
            assert b"{{VERSION}}" not in body and b"<!--cow-->" not in body
        if path == "/state":
            state = json.loads(body)
            assert not state["online"] and not state["hasPexafyKey"] and not state["items"]
    conn.close()
    httpd.shutdown()
"""], cwd=app, env={**os.environ, "XDG_CONFIG_HOME": str(self.dest / "empty-profile"), "MOONGEN_HOME": str(app)}, check=True)

    def check_window(self, binary):
        # The document only sets this title after it has received the native setup status.
        profile = self.dest / "profile"
        env = dict(os.environ, MOONGEN_HOME=str(profile), WEBVIEW2_USER_DATA_FOLDER=str(self.dest / "webview"),
                   XDG_DATA_HOME=str(self.dest / "data"), XDG_CACHE_HOME=str(self.dest / "cache"),
                   XDG_CONFIG_HOME=str(self.dest / "config"), PIP_NO_INDEX="1", UV_OFFLINE="1", HF_HUB_OFFLINE="1",
                   WEBKIT_DISABLE_DMABUF_RENDERER="1", LIBGL_ALWAYS_SOFTWARE="1")
        title = "MoonGen Setup"
        with subprocess.Popen([binary], cwd=self.dest, env=env) as window:
            try:
                if os.name == "nt":
                    import ctypes
                    from ctypes import wintypes
                    user = ctypes.windll.user32
                    user.FindWindowW.restype = wintypes.HWND
                    pid = wintypes.DWORD()
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    self.assertIsNone(window.poll(), "MoonGen exited before displaying setup")
                    if os.name == "nt":
                        hwnd = wintypes.HWND(user.FindWindowW(None, title))
                        if hwnd and user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)) and pid.value == window.pid:
                            user.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
                            self.assertEqual(window.wait(10), 0)
                            break
                    elif not subprocess.run(["xdotool", "search", "--onlyvisible", "--all", "--pid", str(window.pid),
                                             "--name", "^" + title + "$"], stdout=subprocess.DEVNULL).returncode:
                        break
                    time.sleep(.2)
                else:
                    self.fail("The first-run page did not reach the device selection")
                self.assertTrue((profile / ".moongen.lock").is_file())
                for name in ("python", ".venv", ".moongen-installing", "out", "gallery"):
                    self.assertFalse((profile / name).exists(), f"Created {name} before consent")
            finally:
                if window.poll() is None:
                    window.terminate()
                    window.wait(10)

    def test_rejects_mismatched_tag(self):
        bad = subprocess.run([sys.executable, ROOT / "tools/release.py", "--tag", "v99.99.99", "--verify"],
                             capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("requires tag " + release.TAG, bad.stderr)
