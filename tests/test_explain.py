"""Tests for sentences, fix commands and safe printing of names."""
import os
import subprocess
import unittest

from pathlight.access import STRANGER
from pathlight.explain import explain, quote, show
from tests.test_rules import BOB, fake_system, folder, item
from pathlight.rules import check


def explained(thing, who=STRANGER, **machine):
    return [explain(f, thing) for f in check(thing, who, fake_system(**machine))]


# One example of every rule.
EXAMPLES = {
    "R1": item("notes.txt", 0o666),
    "R2": item("shared", 0o777, kind="dir"),
    "R3": item("report.txt", 0o600, folder(0o755, "home"), folder(0o777, "team")),
    "R4": item("helper", 0o4755),
    "R5": item("site.key", 0o644),
    "R6": item("old", 0o644, uid=5555),
    "R7": item(".ssh", 0o775, kind="dir"),
    "R8": item("notes.txt", 0o666, folder(0o700, "private")),
}


class Sentences(unittest.TestCase):
    def test_every_rule_has_a_sentence_a_fix_and_a_warning(self):
        for rule, thing in EXAMPLES.items():
            finding = explained(thing, missing=[5555])[0]
            self.assertEqual(finding.rule, rule)
            for text in (finding.sentence, finding.fix, finding.warning):
                self.assertTrue(text, rule)

    def test_it_says_who(self):
        self.assertTrue(explained(EXAMPLES["R1"])[0].sentence.startswith("Any user on this computer can change"))
        self.assertTrue(explained(item("a", 0o660), BOB)[0].sentence.startswith("User bob can change"))
        secret = explained(item("a.key", 0o640, gid=50), sizes={50: 9})[0]
        self.assertTrue(secret.sentence.startswith("Members of group g50 (9 accounts) can read"))

    def test_r3_names_the_folder_and_both_modes(self):
        sentence = explained(EXAMPLES["R3"])[0].sentence
        for part in ("delete or replace", "600", '"team"', "777", "no sticky bit"):
            self.assertIn(part, sentence)

    def test_r8_says_which_folder_protects_it(self):
        sentence = explained(EXAMPLES["R8"])[0].sentence
        self.assertIn("Safe now", sentence)
        self.assertIn('"private"', sentence)

    def test_r6_names_what_is_missing(self):
        self.assertIn("user 5555", explained(EXAMPLES["R6"], missing=[5555])[0].sentence)

    def test_a_strange_name_is_escaped_in_the_sentence(self):
        thing = item("a", 0o600, folder(0o777, "bad\x1b[31m\nname"))
        sentence = explained(thing)[0].sentence
        self.assertNotIn("\x1b", sentence)
        self.assertNotIn("\n", sentence)


class Fixes(unittest.TestCase):
    def test_only_the_dangerous_bit_is_removed(self):
        self.assertEqual(explained(EXAMPLES["R1"])[0].fix, "chmod o-w -- /home/a/notes.txt")
        self.assertEqual(explained(EXAMPLES["R4"])[0].fix, "chmod u-s -- /home/a/helper")
        self.assertEqual(explained(EXAMPLES["R3"])[0].fix, "chmod o-w -- /home/a")

    def test_a_shared_folder_may_get_the_sticky_bit_instead(self):
        for rule in ("R2", "R3"):
            self.assertRegex(explained(EXAMPLES[rule])[0].other_fix, r"^chmod \+t -- /home/a")
        self.assertEqual(explained(EXAMPLES["R1"])[0].other_fix, "")

    def test_never_a_whole_mode_and_never_recursive(self):
        for thing in EXAMPLES.values():
            for finding in explained(thing, missing=[5555]):
                for command in (finding.fix, finding.other_fix):
                    self.assertNotRegex(command, r"chmod \d| -R|recursive")

    def test_a_missing_owner_gets_chown_or_chgrp(self):
        self.assertEqual(explained(item("a", 0o600, uid=5555), missing=[5555])[0].fix,
                         "sudo chown root -- /home/a/a")
        self.assertEqual(explained(item("a", 0o600, gid=5555), missing=[5555])[0].fix,
                         "sudo chgrp root -- /home/a/a")


class Names(unittest.TestCase):
    STRANGE = ("with space", "it's", "$(x)", "`x`", "-rf", "a;b", "*", "new\nline", "\x1b[31mred",
               "back\\slash", "caf\u00e9", "\u202egnp.exe", os.fsdecode(b"bad\xff"), "tab\t1")

    def test_bash_reads_the_quoted_name_back_exactly(self):
        for name in self.STRANGE:
            done = subprocess.run(["bash", "-c", "printf %s " + quote(name)], capture_output=True)
            self.assertEqual(done.stdout, os.fsencode(name), name)

    def test_nothing_unprintable_is_ever_shown(self):
        for name in self.STRANGE:
            self.assertTrue(quote(name).isprintable(), repr(name))
            self.assertTrue(show(name).isprintable(), repr(name))

    def test_show_keeps_normal_names_and_marks_strange_ones(self):
        self.assertEqual(show("/home/a/caf\u00e9 menu"), "/home/a/caf\u00e9 menu")
        self.assertEqual(show("new\nline"), "new\\nline")
        self.assertEqual(show("\x1b[31m"), "\\x1b[31m")
        self.assertEqual(show(os.fsdecode(b"bad\xff")), "bad\\xff")
        self.assertEqual(show("a\\nb"), "a\\\\nb")   # not the same as a real new line


if __name__ == "__main__":
    unittest.main()
