"""The website may only show what the tool and the saved results say."""
import glob
import importlib.util
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site")


def load(name):
    """Loaded by path, because Python already has a module called "site"."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(SITE, name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return f.read()


def exported(path):
    return json.loads(read(path).split("export default ", 1)[1].rstrip().rstrip(";"))


class Site(unittest.TestCase):
    def test_the_measured_numbers_are_the_saved_results(self):
        self.assertEqual(exported("site/data.js"), {"measured": load("make_data").measured()})

    def test_the_sample_is_what_the_rules_say_today(self):
        make_sample = load("make_sample")
        snapshot = make_sample.sample()
        findings = [snapshot.findings(n) for n in range(len(snapshot.people))]
        self.assertEqual(exported("site/sample_findings.js"), findings)
        self.assertEqual(exported("site/sample.js")["nodes"], snapshot.rows)
        self.assertEqual(exported("site/sample.js")["warnings"], make_sample.warnings(snapshot, findings[0]))
        self.assertEqual(read("tests/engine_cases.json"), make_sample.test_cases())

    def test_no_page_loads_anything_from_another_site(self):
        for path in glob.glob(os.path.join(SITE, "*.*")):
            if path.endswith((".html", ".css", ".js")):
                self.assertNotRegex(read(path), r"""(src|import|from|url)\s*[=(]?\s*["'(]?https?:""", path)


if __name__ == "__main__":
    unittest.main()
