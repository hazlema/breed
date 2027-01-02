"""Exercise a packaged MoonGen install without CUDA, external requests or a model download."""
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import release


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dest = Path(self.temp.name) / "clean installation"
        self.dest.mkdir()

    @unittest.skipUnless((release.DIST / release.LINUX).exists(), "Run python tools/release.py first")
    def test_clean_install(self):
        release.verify()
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
"""], cwd=app, env={**os.environ, "XDG_CONFIG_HOME": str(self.dest / "empty-profile")}, check=True)

    def test_rejects_mismatched_tag(self):
        bad = subprocess.run([sys.executable, ROOT / "tools/release.py", "--tag", "v99.99.99", "--verify"],
                             capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("requires tag " + release.TAG, bad.stderr)
