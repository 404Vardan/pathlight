import http.client
import json
import os
import tempfile
import threading
import unittest

from pathlight import app, system
from pathlight.snapshot import take


class WithFolder(unittest.TestCase):
    def setUp(self):
        spot = tempfile.TemporaryDirectory(dir=os.path.expanduser("~"), prefix="tmp-lab-app-")
        self.addCleanup(spot.cleanup)
        self.top = spot.name
        os.chmod(self.top, 0o755)
        os.mkdir(os.path.join(self.top, "open"))
        for name, mode in (("open/run.sh", 0o666), ("own.txt", 0o600), ("odd\nname", 0o644)):
            path = os.path.join(self.top, name)
            with open(path, "x"):
                pass
            os.chmod(path, mode)


class Snapshots(WithFolder):
    def test_every_row_points_to_the_folder_that_holds_it(self):
        snap = take(self.top, system)
        rows = snap.data()["nodes"]
        for path, number in snap.place.items():
            parts, at = [], number
            while at != -1:
                self.assertLess(rows[at][0], at)
                parts.append(rows[at][1])
                at = rows[at][0]
            self.assertEqual(os.path.join(*reversed(parts)), path.replace("\n", "\\n"))

    def test_findings_point_at_the_right_rows(self):
        snap = take(self.top, system)
        place = snap.place[os.path.join(self.top, "open/run.sh")]
        # Folders above may be closed to strangers. Then the same risk is R8.
        found = [f for f in snap.findings(0) if f["node"] == place]
        self.assertEqual([(f["change"], f["change_node"]) for f in found], [("o-w", place)])

    def test_people_start_with_a_stranger_and_include_me_and_root(self):
        people = take(self.top, system).people
        self.assertEqual(people[0]["name"], "stranger")
        self.assertLessEqual({os.getuid(), 0}, {p["uid"] for p in people})

    def test_a_big_folder_is_cut_and_says_so(self):
        self.assertFalse(take(self.top, system).data()["stopped"])
        small = take(self.top, system, most=2)
        self.assertEqual((len(small.items), small.data()["stopped"]), (2, True))

    def test_scanning_changes_nothing(self):
        def times():
            return [os.lstat(os.path.join(f, n)).st_ctime_ns for f, d, names in os.walk(self.top) for n in names + d]
        before = times()
        take(self.top, system).findings(0)
        self.assertEqual(before, times())


class Server(WithFolder):
    def setUp(self):
        super().setUp()
        self.app = app.App(self.top)
        threading.Thread(target=self.app.serve_forever, daemon=True).start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)

    def ask(self, method, path, body=None, **headers):
        link = http.client.HTTPConnection("127.0.0.1", self.app.server_port, timeout=10)
        self.addCleanup(link.close)
        link.request(method, path, body, headers)
        reply = link.getresponse()
        return reply.status, reply.read()

    def post(self, path, data, key=None):
        code, body = self.ask("POST", path, json.dumps(data), **{"X-Pathlight-Key": key or self.app.key})
        return code, json.loads(body)

    def test_listens_only_on_this_computer(self):
        self.assertEqual(self.app.server_address[0], "127.0.0.1")

    def test_scan_and_findings(self):
        code, data = self.post("/api/scan", {})
        self.assertEqual((code, data["scanned"]), (200, self.top))
        code, found = self.post("/api/findings", {"scan": data["scan"], "person": 1})
        self.assertEqual((code, type(found)), (200, list))

    def test_the_key_is_needed(self):
        self.assertEqual(self.post("/api/scan", {}, key="wrong")[0], 403)
        self.assertEqual(self.ask("POST", "/api/scan", "{}")[0], 403)

    def test_other_host_names_are_refused(self):
        self.assertEqual(self.ask("GET", "/index.html", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("POST", "/api/scan", "{}", Host="evil.example",
                                  **{"X-Pathlight-Key": self.app.key})[0], 403)

    def test_only_site_files_are_served(self):
        self.assertEqual(self.ask("GET", "/index.html")[0], 200)
        for path in ("/../README.md", "/%2e%2e/README.md", "//etc/passwd", "/make_data.py"):
            self.assertEqual(self.ask("GET", path)[0], 404, path)

    def test_bad_requests_get_a_plain_answer(self):
        key = {"X-Pathlight-Key": self.app.key}
        for body in ("", "[]", "{", "x" * 20_000):
            self.assertEqual(self.ask("POST", "/api/scan", body, **key)[0], 400)
        for folder in ("/no/such", "/proc", 5, "a\0b"):
            code, data = self.post("/api/scan", {"folder": folder})
            self.assertEqual((code, list(data)), (400, ["error"]), folder)
        self.assertEqual(self.post("/api/findings", {"scan": 99, "person": 0})[0], 400)
        number = self.post("/api/scan", {})[1]["scan"]
        for person in (-1, 999, "0", True, None):
            self.assertEqual(self.post("/api/findings", {"scan": number, "person": person})[0], 400)


if __name__ == "__main__":
    unittest.main()
