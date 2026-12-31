"""Tests for the A2 answer sheet, the find commands and how answers are scored."""
import os
import stat
import unittest

from experiments.a2 import score
from experiments.find_rules import run_find
from lab.make_tree import lab_folder
from lab.plant import FINE, MISTAKES, modes_of, plant, sheet


class Sheet(unittest.TestCase):
    def test_forty_of_each_and_no_path_twice(self):
        for group in (MISTAKES, FINE):
            self.assertEqual(sum(len(rows) for rows in group.values()), 40)
        self.assertEqual(len(sheet()), 80)

    def test_the_disk_matches_the_sheet(self):
        with lab_folder() as folder:
            tree = plant(folder)
            for group in (MISTAKES, FINE):
                for path, what in (row for rows in group.values() for row in rows):
                    info = os.lstat(os.path.join(tree, path.rstrip("/")))
                    if isinstance(what, int):
                        self.assertEqual(stat.S_IMODE(info.st_mode), what, path)
                        self.assertEqual(stat.S_ISDIR(info.st_mode), path.endswith("/"), path)
                    self.assertEqual(info.st_uid, os.getuid())
                    self.assertEqual(info.st_size if stat.S_ISREG(info.st_mode) else 0, 0)

    def test_modes_of_notices_a_chmod(self):
        with lab_folder() as folder:
            tree = plant(folder)
            before = modes_of(tree)
            self.assertEqual(before, modes_of(tree))
            os.chmod(os.path.join(tree, "work"), 0o755)   # same mode, but the change time moves
            self.assertNotEqual(before, modes_of(tree))


class Find(unittest.TestCase):
    def test_find_sees_the_mode_but_not_the_path(self):
        with lab_folder() as folder:
            tree = plant(folder)
            found = run_find(tree)
            files = {os.path.relpath(p, tree) for p in found["file anyone may write"]}
            self.assertIn("work/notes.txt", files)
            self.assertIn("private/diary.txt", files)
            self.assertNotIn("drop-box", {os.path.relpath(p, tree) for p in
                                          found["folder anyone may write, no sticky bit"]})
            self.assertIn("app/.env", {os.path.relpath(p, tree) for p in found["private name anyone may read"]})


class Score(unittest.TestCase):
    def test_counts(self):
        sheet = {"a": (True, "x"), "b": (True, "x"), "c": (False, "y"), "d": (False, "y")}
        result = score({"a", "c"}, sheet)
        self.assertEqual((result["found"], result["missed"], result["false_alarms"]), (1, ["b"], ["c"]))
        self.assertEqual((result["precision"], result["recall"]), (0.5, 0.5))

    def test_an_alert_on_something_not_on_the_sheet_is_not_hidden(self):
        self.assertEqual(score({"z"}, {"a": (True, "x")})["not_on_the_sheet"], ["z"])


if __name__ == "__main__":
    unittest.main()
