"""Tests for the broken-rule proof."""
import unittest

from experiments import a1, a1_broken
from lab.ids import GROUPS, OWNERS

OWNER, TEAM = OWNERS[0], GROUPS[0]


def row(path, kind, mode):
    return {"path": path, "kind": kind, "mode": mode, "uid": OWNER, "gid": TEAM}


QUESTION = {
    "rows": [
        row(".", "dir", 0o755), row("sticky", "dir", 0o1777), row("private", "dir", 0o700),
        row("sticky/a", "file", 0o604), row("private/b", "file", 0o666),
        {**row("sticky/c", "file", 0o600), "uid": OWNERS[1]},
    ],
    "moves": {"sticky/a": ".", "private/b": ".", "sticky/c": "."},
}


class BrokenRules(unittest.TestCase):
    def answers(self, rule):
        with a1_broken.broken(rule):
            return a1.predict(QUESTION)["permguard"]

    def test_each_break_gives_the_wrong_answer_it_should(self):
        good = a1.predict(QUESTION)["permguard"]
        self.assertFalse(good["stranger"]["sticky/a"]["delete"])
        self.assertTrue(self.answers("sticky")["stranger"]["sticky/a"]["delete"])
        self.assertFalse(good["member"]["sticky/a"]["read"])
        self.assertTrue(self.answers("first class")["member"]["sticky/a"]["read"])
        self.assertFalse(good["stranger"]["private/b"]["read"])
        self.assertTrue(self.answers("path")["stranger"]["private/b"]["read"])

    def test_some_breaks_are_too_strict_so_real_access_is_missed(self):
        good = a1.predict(QUESTION)["permguard"]
        self.assertTrue(good["owner"]["sticky/a"]["read"])
        self.assertFalse(self.answers("group before owner")["owner"]["sticky/a"]["read"])
        self.assertTrue(good["owner"]["sticky/c"]["delete"])
        self.assertFalse(self.answers("sticky folder owner")["owner"]["sticky/c"]["delete"])

    def test_the_rule_works_again_afterwards(self):
        good = a1.predict(QUESTION)
        for rule in a1_broken.BREAKS:
            self.answers(rule)
            self.assertEqual(a1.predict(QUESTION), good)

    def test_letters_are_read_back_correctly(self):
        self.assertEqual(a1_broken.from_letters("r-x-m"), {
            "read": True, "write": False, "run": True, "delete": False, "move": True})


if __name__ == "__main__":
    unittest.main()
