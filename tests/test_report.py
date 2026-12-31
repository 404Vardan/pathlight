"""Tests for the command line, the four kinds of report and the demo folder."""
import contextlib
import csv
import io
import json
import os
import stat
import unittest
from unittest import mock

from lab import demo_tree
from pathlight import report
from pathlight.__main__ import main
from pathlight.explain import show
from pathlight.scan import ScanError
from tests.test_scan import ScanCase, add_acl


class ReportCase(ScanCase):
    def setUp(self):
        super().setUp()
        os.chmod(self.top, 0o755)

    def run_main(self, *options, start=None):
        """Run the program as from a terminal. Gives exit code, output and errors."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main([start or self.top, "--assume-reachable", *options])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def data(self, *options):
        path = self.path("..", os.path.basename(self.top) + "-out.json")
        self.addCleanup(lambda: os.path.exists(path) and os.unlink(path))
        code, _, err = self.run_main("--json", path, *options)
        self.assertEqual((code, err), (0, ""))
        with open(path) as f:
            return json.load(f)


class CommandLine(ReportCase):
    def test_a_normal_scan_ends_with_code_0_even_with_findings(self):
        self.make("open.txt", mode=0o666)
        code, out, err = self.run_main()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("HIGH", out)
        self.assertIn("open.txt", out)

    def test_wrong_options_give_one_clear_line(self):
        for options, words in ((["--as", "nobody-by-this-name"], "no user called"),
                               (["--as", "stranger", "--uid", "5"], "not both"),
                               (["--gids", "5"], "--gids needs --uid"),
                               (["--uid", "-1"], "0 or more"),
                               (["--uid", "abc"], "number"),
                               (["--uid", "5", "--gids", "a,b"], "number")):
            code, out, err = self.run_main(*options)
            self.assertEqual((code, out), (2, ""), options)
            self.assertIn(words, err)
            self.assertEqual(err.count("\n"), 1, err)

    def test_a_bad_start_folder_gives_one_clear_line(self):
        code, _, err = self.run_main(start="/nope\x1b[31m")
        self.assertEqual((code, err.count("\n")), (2, 1))
        self.assertNotIn("\x1b", err)

    def test_an_output_that_cannot_be_written_gives_one_clear_line(self):
        code, _, err = self.run_main("--csv", self.path("no", "such", "x.csv"))
        self.assertEqual((code, err.count("\n")), (2, 1))

    def test_a_user_number_and_groups_can_be_given(self):
        path = self.make("team.txt", mode=0o660)
        gid = str(os.stat(path).st_gid)
        self.assertEqual(self.data("--uid", "61002")["findings"], [])
        findings = self.data("--uid", "61002", "--gids", gid)["findings"]
        self.assertEqual([f["rule"] for f in findings], ["R1"])

    def test_a_named_user_gets_their_own_groups(self):
        self.make("mine.txt", mode=0o600)
        data = self.data("--as", "root")
        self.assertEqual((data["who"], data["findings"]), ("root", []))
        self.assertEqual(data["access"]["change"], 1)
        self.assertIn("Root", data["note"])

    def test_report_files_are_private(self):
        path = self.path("out.csv")
        self.run_main("--csv", path)
        self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)


class WhatTheReportSays(ReportCase):
    def test_it_starts_with_what_was_scanned_for_whom_and_what_was_not_checked(self):
        self.make("closed", "x")
        os.chmod(self.path("closed"), 0o000)
        out = self.run_main()[1]
        top = out.split("\n\n")[0]
        self.assertIn(show(self.top), top)
        self.assertIn("Any user on this computer", top)
        self.assertIn("assumed", top)
        if os.getuid() != 0:
            self.assertIn("1 could not be opened", top)

    def test_confirmed_and_not_fully_checked_are_counted_apart(self):
        self.make("sure.txt", mode=0o666)
        add_acl(self.make("unsure.txt"))
        os.chmod(self.path("unsure.txt"), 0o666)   # adding the ACL changed the mode
        data = self.data()
        self.assertEqual(data["totals"]["confirmed"]["High"], 1)
        self.assertEqual(data["totals"]["not fully checked"]["High"], 1)
        self.assertEqual(data["access"]["not sure"], 1)
        self.assertEqual(data["access"]["change"], 1)   # only the sure one

    def test_worst_findings_come_first(self):
        self.make("a.txt", mode=0o666)
        self.make("b.sh", mode=0o666)
        self.assertEqual([f["level"] for f in self.data()["findings"]], ["Critical", "High"])

    def test_owner_and_member_get_counts_but_no_risks(self):
        self.make("a.txt", mode=0o640)
        for who, change in (("owner", 1), ("member", 0)):
            data = self.data("--as", who)
            self.assertEqual((data["access"]["read"], data["access"]["change"]), (1, change), who)
            self.assertEqual(data["findings"], [])
            self.assertTrue(data["note"])

    def test_a_long_list_is_cut_in_the_terminal_and_says_so(self):
        for number in range(report.SHOWN + 3):
            self.make(f"f{number}", mode=0o666)
        out = self.run_main()[1]
        self.assertEqual(out.count("HIGH"), report.SHOWN)
        self.assertIn("3 more", out)

    def test_without_the_flag_a_private_folder_above_makes_it_low(self):
        os.mkdir(self.path("home"), 0o700)
        path = self.make("home", "demo", "a.txt", mode=0o666)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main([os.path.dirname(path)])
        self.assertIn("LOW  R8", out.getvalue())
        self.assertNotIn("HIGH", out.getvalue())

    def test_a_scan_changes_nothing(self):
        path = self.make("a.txt", mode=0o666)
        before = os.stat(path)
        self.run_main()
        after = os.stat(path)
        self.assertEqual((before.st_mode, before.st_mtime_ns, before.st_ctime_ns),
                         (after.st_mode, after.st_mtime_ns, after.st_ctime_ns))


class HostileNames(ReportCase):
    # A file name cannot hold a slash, so the closing tag is split over a folder.
    def make_bad(self):
        self.make("<img src=x onerror=alert(1)><", "script><b>\n\x1b[31m.txt", mode=0o666)
        self.make("=cmd|' /C calc'!A0", mode=0o666)

    def test_the_terminal_gets_no_raw_control_characters(self):
        self.make_bad()
        out = self.run_main()[1]
        self.assertNotIn("\x1b", out)
        self.assertIn("\\x1b[31m.txt", out)

    def test_the_page_never_holds_a_raw_name(self):
        self.make_bad()
        self.run_main("--html", self.path("out.html"))
        with open(self.path("out.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertNotIn("<img", page)
        self.assertNotIn("</script><b>", page)
        self.assertEqual(page.count("</script>"), page.count("<script"))
        self.assertIn("\\u003cimg", page)

    def test_the_page_loads_nothing_from_outside(self):
        self.run_main("--html", self.path("out.html"))
        with open(self.path("out.html"), encoding="utf-8") as f:
            page = f.read()
        self.assertNotRegex(page, r"https?://|<link|@import|src=")
        self.assertIn("default-src 'none'", page)

    def test_a_csv_cell_can_never_be_a_formula(self):
        for bad in ("=1+1", "+1", "-1", "@x", "\t=1", "\r=1"):
            self.assertEqual(report.safe_cell(bad), "'" + bad)
        self.assertEqual(report.safe_cell("/home/a"), "/home/a")

    def test_the_csv_reads_back_with_one_row_for_each_finding(self):
        self.make_bad()
        self.run_main("--csv", self.path("out.csv"))
        with open(self.path("out.csv"), encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["rule"] for r in rows], ["R1", "R1"])
        self.assertIn("certainty", rows[0])


class DemoFolder(unittest.TestCase):
    def use_name(self, name):
        """Work in a folder of our own, so a real demo folder is never touched."""
        patch = mock.patch.object(demo_tree, "NAME", name)
        patch.start()
        self.addCleanup(patch.stop)   # clean-ups run last to first, so this one runs last

    def test_it_holds_every_promised_rule_and_can_be_made_twice(self):
        self.use_name("tmp-lab-demo-test")
        self.addCleanup(demo_tree.remove)
        demo_tree.make()
        tree = demo_tree.make()
        data = report.collect(tree, report.choose_person("stranger"), assume_reachable=True)
        rules = {f["rule"] for f in data["findings"]}
        self.assertLessEqual({"R1", "R2", "R3", "R5", "R7", "R8"}, rules)
        self.assertEqual(data["stats"]["acl"], 1)
        self.assertNotIn("safe", {f["path"].split("/tree/")[1].split("/")[0] for f in data["findings"]})

    def test_it_will_not_replace_a_folder_it_did_not_make(self):
        self.use_name("tmp-lab-demo-other")
        path = demo_tree.place()
        os.mkdir(path)
        self.addCleanup(os.rmdir, path)
        with self.assertRaises(demo_tree.LabError):
            demo_tree.make()


class Choosing(unittest.TestCase):
    def test_a_missing_name_is_reported_safely(self):
        with self.assertRaises(ScanError) as caught:
            report.choose_person("x\x1b[31m")
        self.assertNotIn("\x1b", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
