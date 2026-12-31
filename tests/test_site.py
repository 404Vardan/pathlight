"""Tests for the website's data: it must say exactly what the tool says."""
import importlib.util
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")

# Loaded by path, because Python already has a module called "site".
spec = importlib.util.spec_from_file_location("make_data", os.path.join(SITE, "make_data.py"))
make_data = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_data)


def read(name):
    with open(os.path.join(SITE, name), encoding="utf-8") as f:
        return f.read()


class Situations(unittest.TestCase):
    def test_a_private_folder_beats_an_open_file(self):
        seen = make_data.judge("stranger", 0o755, 0o700, 0o666)
        self.assertEqual((seen["stop"], seen["can"], seen["alone"]), (1, [False] * 3, [True, True]))

    def test_an_open_folder_gives_up_a_private_file(self):
        self.assertEqual(make_data.judge("stranger", 0o755, 0o777, 0o600)["can"], [False, False, True])

    def test_the_sticky_bit_protects_it(self):
        seen = make_data.judge("stranger", 0o755, 0o1777, 0o600)
        self.assertEqual(seen["can"], [False] * 3)
        self.assertIn("sticky", " ".join(seen["why"]))

    def test_604_is_worse_for_the_group_than_for_strangers(self):
        self.assertFalse(make_data.judge("member", 0o755, 0o755, 0o604)["can"][0])
        self.assertTrue(make_data.judge("stranger", 0o755, 0o755, 0o604)["can"][0])


class SavedFile(unittest.TestCase):
    def test_data_js_is_up_to_date(self):
        body = read("data.js").split("export default ", 1)[1].rstrip().rstrip(";")
        data = json.loads(body)
        self.assertEqual(data["situations"], make_data.every_situation())
        self.assertEqual(data["measured"], make_data.measured())

    def test_the_page_loads_nothing_from_other_sites(self):
        for name in ("index.html", "demo.html", "style.css", "main.js", "demo.js", "util.js", "world.js"):
            self.assertNotRegex(read(name), r"""(src|import|from|url)\s*[=(]?\s*["'(]?https?:""", name)


if __name__ == "__main__":
    unittest.main()
