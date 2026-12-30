"""Tests for the test-folder builder and the kernel judge.

Most run as a normal user. The ones that switch identity need root and are
skipped without it:

    sudo python3 -B -m unittest -v tests.test_lab
"""
import os
import signal
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from lab import ask_kernel, make_tree
from lab.ask_kernel import ask, become, try_all
from lab.ids import GROUPS, IDS, OWNERS, LabError, check_unused
from lab.make_tree import (
    MARKER, Planned, build, clean_up, lab_folder, random_plan, snapshot,
)

IS_ROOT = os.geteuid() == 0
ME, MY_GROUP = os.getuid(), os.getgid()


def mine(path, kind, mode, move_to=""):
    return Planned(path, kind, mode, ME, MY_GROUP, move_to)


class Ids(unittest.TestCase):
    def test_the_three_people_are_different(self):
        self.assertEqual(set(IDS), {"owner", "member", "stranger"})
        self.assertEqual(len({who.uid for who in IDS.values()}), 3)

    def test_member_shares_a_group_with_files_but_stranger_does_not(self):
        self.assertTrue(IDS["member"].gids & set(GROUPS))
        self.assertFalse(IDS["stranger"].gids & set(GROUPS))
        self.assertNotIn(IDS["member"].uid, OWNERS)
        self.assertNotIn(IDS["stranger"].uid, OWNERS)

    def test_an_id_that_belongs_to_a_real_account_is_refused(self):
        check_unused([61001], [61010])
        with self.assertRaisesRegex(LabError, "user 0"):
            check_unused([0], [])
        with self.assertRaisesRegex(LabError, "group 0"):
            check_unused([], [0])


class RandomPlan(unittest.TestCase):
    def test_same_seed_same_plan(self):
        self.assertEqual(random_plan(7, 200), random_plan(7, 200))
        self.assertNotEqual(random_plan(7, 200), random_plan(8, 200))

    def test_never_suid_or_sgid_and_never_a_real_owner(self):
        for seed in range(20):
            for row in random_plan(seed, 200):
                self.assertEqual(row.mode & 0o6000, 0)
                self.assertIn(row.uid, OWNERS)
                self.assertIn(row.gid, GROUPS)

    def test_has_the_cases_the_rules_care_about(self):
        plan = random_plan(1, 1500)
        folders = [r for r in plan if r.kind == "dir"]
        self.assertEqual(sum(r.kind == "file" for r in plan), 1500)
        self.assertTrue(any(r.mode & 0o1000 for r in folders))
        self.assertTrue(any("\n" in r.path for r in plan))
        self.assertGreaterEqual(max(r.path.count("/") for r in plan), 3)

    def test_folders_come_before_what_is_inside_them(self):
        seen = set()
        for row in random_plan(3, 300):
            if row.path != ".":
                self.assertIn(os.path.dirname(row.path) or ".", seen)
            self.assertNotIn(row.path, seen)
            seen.add(row.path)

    def test_every_file_moves_to_a_different_folder(self):
        plan = random_plan(3, 300)
        folders = {r.path for r in plan if r.kind == "dir"}
        for row in plan:
            if row.kind == "file":
                self.assertIn(row.move_to, folders)
                self.assertNotEqual(row.move_to, os.path.dirname(row.path) or ".")


class SafeFolder(unittest.TestCase):
    def test_build_and_clean_up_refuse_a_folder_we_did_not_make(self):
        with tempfile.TemporaryDirectory(prefix="tmp-test-", dir=".") as folder:
            for action in (lambda: build([], folder), lambda: clean_up(folder)):
                with self.assertRaisesRegex(LabError, "did not make"):
                    action()
            self.assertTrue(os.path.isdir(folder))

    def test_build_and_clean_up_refuse_a_folder_outside_home(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as folder:
            with open(os.path.join(folder, MARKER), "w"):
                pass
            for action in (lambda: build([], folder), lambda: clean_up(folder)):
                with self.assertRaisesRegex(LabError, "home"):
                    action()
            self.assertTrue(os.path.isdir(folder))

    def test_folder_is_private_and_removed_even_after_a_failure(self):
        with self.assertRaises(ZeroDivisionError):
            with lab_folder() as folder:
                self.assertEqual(os.stat(folder).st_mode & 0o777, 0o700)
                build([mine(".", "dir", 0o755), mine("shut", "dir", 0o000)], folder)
                1 / 0
        self.assertFalse(os.path.exists(folder))

    def test_no_folder_is_made_if_the_project_is_outside_home(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as elsewhere, \
                mock.patch.object(make_tree, "PROJECT", elsewhere):
            with self.assertRaisesRegex(LabError, "home"):
                with lab_folder():
                    pass
            self.assertEqual(os.listdir(elsewhere), [])

    def test_folder_is_removed_when_the_program_is_told_to_stop(self):
        code = ("import time\nfrom lab.make_tree import *\nstop_cleanly()\n"
                "with lab_folder() as f:\n    print(f, flush=True)\n    time.sleep(30)\n")
        for stop in (signal.SIGTERM, signal.SIGHUP):
            with subprocess.Popen([sys.executable, "-B", "-c", code], cwd=make_tree.PROJECT,
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as program:
                folder = program.stdout.readline().strip()
                self.assertTrue(os.path.isdir(folder))
                program.send_signal(stop)
                program.wait(10)
            self.assertFalse(os.path.exists(folder))

    def test_clean_up_does_not_follow_a_link_out(self):
        with tempfile.TemporaryDirectory(prefix="tmp-test-", dir=".") as outside:
            keep = os.path.join(outside, "keep")
            with open(keep, "w"):
                pass
            os.chmod(outside, 0o755)
            with lab_folder() as folder:
                os.symlink(os.path.abspath(outside), os.path.join(folder, "link"))
            self.assertTrue(os.path.exists(keep))
            self.assertEqual(os.stat(outside).st_mode & 0o777, 0o755)


class BuildAndTry(unittest.TestCase):
    PLAN = [
        mine(".", "dir", 0o755),
        mine("open", "dir", 0o755),
        mine("no write", "dir", 0o555),
        mine("shut", "dir", 0o600),
        mine("open/rw", "file", 0o600, "."),
        mine("open/none", "file", 0o077, "no write"),
        mine("open/run\nme", "file", 0o500, "shut"),
        mine("no write/f", "file", 0o644, "open"),
        mine("shut/f", "file", 0o777, "open"),
    ]

    def test_snapshot_shows_exactly_what_was_planned(self):
        with lab_folder() as folder:
            build(self.PLAN[:7], folder)
            found = {(r["path"], r["kind"], r["mode"], r["uid"], r["gid"]) for r in snapshot(folder)}
        self.assertEqual(found, {(r.path, r.kind, r.mode, r.uid, r.gid) for r in self.PLAN[:7]})

    @unittest.skipIf(IS_ROOT, "root is allowed nearly everything")
    def test_answers_for_my_own_files(self):
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        with lab_folder() as folder:
            build(self.PLAN, folder)
            os.chdir(os.path.join(folder, "tree"))
            answers = try_all({r.path: r.move_to for r in self.PLAN if r.kind == "file"})
            os.chdir(old)

        def yes(path):
            return {name for name, ok in answers[path].items() if ok}

        self.assertEqual(yes("open/rw"), {"read", "write", "delete", "move"})
        self.assertEqual(yes("open/none"), {"delete"})
        self.assertEqual(yes("open/run\nme"), {"read", "run", "delete"})
        self.assertEqual(yes("no write/f"), {"read", "write"})
        self.assertEqual(yes("shut/f"), set())

    @unittest.skipIf(IS_ROOT, "the real switch is tested below when we are root")
    def test_everything_around_the_switch(self):
        """The child, its answers and putting files back, without changing identity."""
        with mock.patch.object(ask_kernel, "become"), \
                mock.patch.object(ask_kernel, "have_root", return_value=True), \
                lab_folder() as folder:
            build(self.PLAN[:6], folder)
            before = snapshot(folder)
            answers = ask(folder, {"open/rw": ".", "open/none": "no write"}, IDS["stranger"])
            self.assertEqual(snapshot(folder), before)
            with self.assertRaisesRegex(LabError, "FileNotFoundError"):
                ask(folder, {"missing": "."}, IDS["stranger"])
        self.assertTrue(answers["open/rw"]["move"])
        self.assertFalse(answers["open/none"]["move"])

    def test_an_unexpected_error_stops_the_run(self):
        # A missing file is a broken test, not an answer of "no".
        with self.assertRaises(FileNotFoundError):
            try_all({"does-not-exist": "."})

    @unittest.skipIf(IS_ROOT, "only a normal user is refused")
    def test_a_normal_user_cannot_switch_identity(self):
        with self.assertRaises(PermissionError):
            become(IDS["stranger"])
        with self.assertRaisesRegex(LabError, "root"):
            ask("anything", {}, IDS["stranger"])


@unittest.skipUnless(IS_ROOT, "needs root, see the top of this file")
class AskAsSomeoneElse(unittest.TestCase):
    OWNER, OTHER = OWNERS
    TEAM, OTHER_GROUP = GROUPS

    def plan(self):
        rows = [
            (".", "dir", 0o755), ("shared", "dir", 0o777), ("sticky", "dir", 0o1777),
            ("private", "dir", 0o700), ("team", "dir", 0o770),
            ("shared/604", "file", 0o604, "sticky"), ("shared/600", "file", 0o600, "private"),
            ("sticky/666", "file", 0o666, "shared"), ("private/777", "file", 0o777, "shared"),
            ("team/060", "file", 0o060, "shared"), ("shared/711", "file", 0o711, "team"),
        ]
        plan = [Planned(p, k, m, self.OWNER, self.TEAM, *rest) for p, k, m, *rest in rows]
        # In a sticky folder owned by someone else, but the file is the owner's.
        plan.append(Planned("sticky2", "dir", 0o1777, self.OTHER, self.OTHER_GROUP, ""))
        plan.append(Planned("sticky2/mine", "file", 0o600, self.OWNER, self.TEAM, "shared"))
        return plan

    def answers(self):
        plan = self.plan()
        moves = {r.path: r.move_to for r in plan if r.kind == "file"}
        with lab_folder() as folder:
            build(plan, folder)
            before = snapshot(folder)
            result = {}
            for name, who in IDS.items():
                got = ask(folder, moves, who)
                result[name] = {p: {k for k, ok in a.items() if ok} for p, a in got.items()}
                # Everything must be back in place before the next person tries.
                self.assertEqual(snapshot(folder), before)
        return result

    def test_known_answers(self):
        got = self.answers()
        self.assertEqual(got["stranger"], {
            "shared/604": {"read", "delete", "move"},
            "shared/600": {"delete"},
            "sticky/666": {"read", "write"},
            "private/777": set(),
            "team/060": set(),
            "shared/711": {"run", "delete"},
            "sticky2/mine": set(),
        })
        self.assertEqual(got["member"], {
            "shared/604": {"delete", "move"},
            "shared/600": {"delete"},
            "sticky/666": {"read", "write"},
            "private/777": set(),
            "team/060": {"read", "write", "delete", "move"},
            "shared/711": {"run", "delete", "move"},
            "sticky2/mine": set(),
        })
        self.assertEqual(got["owner"], {
            "shared/604": {"read", "write", "delete", "move"},
            "shared/600": {"read", "write", "delete", "move"},
            "sticky/666": {"read", "write", "delete", "move"},
            "private/777": {"read", "write", "run", "delete", "move"},
            "team/060": {"delete", "move"},
            "shared/711": {"read", "write", "run", "delete", "move"},
            "sticky2/mine": {"read", "write", "delete", "move"},
        })

    def test_a_failure_in_the_child_is_reported(self):
        with lab_folder() as folder:
            build([Planned(".", "dir", 0o755, self.OWNER, self.TEAM, "")], folder)
            with self.assertRaisesRegex(LabError, "FileNotFoundError"):
                ask(folder, {"missing": "."}, IDS["stranger"])


if __name__ == "__main__":
    unittest.main()
