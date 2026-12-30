"""Tests for experiment A1. The full run needs root and is skipped without it."""
import json
import os
import tempfile
import unittest

from experiments import a1
from experiments.baseline import mode_only
from lab.ids import GROUPS, IDS, OWNERS, LabError
from permguard.access import Entry

IS_ROOT = os.geteuid() == 0
OWNER, TEAM = OWNERS[0], GROUPS[0]


def row(path, kind, mode):
    return {"path": path, "kind": kind, "mode": mode, "uid": OWNER, "gid": TEAM}


QUESTION = {
    "rows": [
        row(".", "dir", 0o755), row("open", "dir", 0o777), row("private", "dir", 0o700),
        row("open/a", "file", 0o604), row("private/b", "file", 0o666),
    ],
    "moves": {"open/a": "private", "private/b": "open"},
}


class ModeOnly(unittest.TestCase):
    def test_uses_the_right_class_at_the_file(self):
        target = Entry("f", "file", 0o604, OWNER, TEAM)
        self.assertTrue(mode_only(target, IDS["stranger"])["read"])
        self.assertFalse(mode_only(target, IDS["member"])["read"])
        self.assertTrue(mode_only(target, IDS["owner"])["write"])

    def test_has_no_answer_for_delete_and_move(self):
        said = mode_only(Entry("f", "file", 0o777, OWNER, TEAM), IDS["stranger"])
        self.assertIsNone(said["delete"])
        self.assertIsNone(said["move"])


class Predict(unittest.TestCase):
    def test_permguard_uses_the_path_and_mode_only_does_not(self):
        said = a1.predict(QUESTION)
        self.assertFalse(said["permguard"]["stranger"]["private/b"]["read"])
        self.assertTrue(said["mode_only"]["stranger"]["private/b"]["read"])

    def test_all_five_answers_for_a_known_file(self):
        self.assertEqual(
            a1.predict(QUESTION)["permguard"]["stranger"]["open/a"],
            {"read": True, "write": False, "run": False, "delete": True, "move": False})
        self.assertTrue(a1.predict(QUESTION)["permguard"]["owner"]["private/b"]["move"])

    def test_refuses_to_predict_once_the_kernel_has_answered(self):
        with tempfile.TemporaryDirectory(prefix="tmp-test-", dir=a1.PROJECT) as work:
            a1.save(a1.file_name(work, 1, "question"), QUESTION)
            a1.predict_file(work, 1)
            self.assertTrue(os.path.exists(a1.file_name(work, 1, "predicted")))
            a1.save(a1.file_name(work, 1, "kernel"), {})
            with self.assertRaisesRegex(LabError, "before"):
                a1.predict_file(work, 1)


class Compare(unittest.TestCase):
    def test_counts_each_kind_of_mistake(self):
        kernel = {"a": {"read": True}, "b": {"read": True}, "c": {"read": False}, "d": {"read": False}}
        said = {"a": {"read": True}, "b": {"read": False}, "c": {"read": True}, "d": {"read": False}}
        self.assertEqual(a1.tally(kernel, said, "read"), {
            "checked": 4, "kernel_yes": 2, "correct": 2, "false_alarms": 1, "missed": 1})

    def test_no_answer_is_not_counted_as_right_or_wrong(self):
        self.assertEqual(a1.tally({"a": {"move": True}}, {"a": {"move": None}}, "move"), {
            "checked": 0, "kernel_yes": 1, "correct": 0, "false_alarms": 0, "missed": 0})

    def test_a_different_set_of_files_is_an_error(self):
        with self.assertRaisesRegex(LabError, "different files"):
            a1.tally({"a": {"read": True}}, {}, "read")

    def test_letters_show_yes_no_and_no_answer(self):
        self.assertEqual(a1.letters(
            {"read": True, "write": False, "run": True, "delete": None, "move": None}), "r-x??")


class Run(unittest.TestCase):
    @unittest.skipIf(IS_ROOT, "only a normal user is refused")
    def test_a_normal_user_is_told_to_use_sudo(self):
        with self.assertRaisesRegex(LabError, "sudo"):
            a1.run(1, 20, "unused")

    @unittest.skipUnless(IS_ROOT and "SUDO_UID" in os.environ, "needs sudo")
    def test_small_run_from_start_to_finish(self):
        user = int(os.environ["SUDO_UID"])
        with tempfile.TemporaryDirectory(prefix="tmp-test-", dir=a1.PROJECT) as top:
            os.chown(top, user, int(os.environ["SUDO_GID"]))
            work = os.path.join(top, "work")
            a1.run(2, 60, work)
            for seed in (0, 1):
                times = []
                for step in ("question", "predicted", "kernel"):
                    path = a1.file_name(work, seed, step)
                    info = os.stat(path)
                    self.assertEqual(info.st_uid, user)
                    times.append(info.st_mtime_ns)
                self.assertEqual(times, sorted(times))
                with open(path) as f:
                    self.assertEqual(len(json.load(f)["stranger"]), 60)


if __name__ == "__main__":
    unittest.main()
