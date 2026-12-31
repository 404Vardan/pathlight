"""Tests for what the machine knows: packages, users, groups and PATH."""
import os
import subprocess
import unittest
from types import SimpleNamespace
from unittest import mock

from pathlight import system


def answer(text):
    """Stand in for dpkg: remember what was asked and give a fixed answer."""
    return mock.patch.object(system.subprocess, "run", return_value=SimpleNamespace(stdout=os.fsencode(text)))


class Packaged(unittest.TestCase):
    def test_only_paths_dpkg_names_are_packaged(self):
        with answer("sudo: /usr/bin/sudo\n"):
            self.assertEqual(system.packaged(["/usr/bin/sudo", "/usr/bin/evil"]), {"/usr/bin/sudo"})

    def test_a_file_shared_by_two_packages_counts(self):
        with answer("one, two:amd64: /usr/bin/x\n"):
            self.assertEqual(system.packaged(["/usr/bin/x"]), {"/usr/bin/x"})

    def test_old_and_new_spelling_are_both_asked(self):
        # /bin is a link to /usr/bin. Packages may know the file by either name.
        with answer("login: /bin/su\n") as run:
            self.assertEqual(system.packaged(["/usr/bin/su"]), {"/usr/bin/su"})
        self.assertIn("/bin/su", run.call_args.args[0])

    def test_wildcards_in_a_name_are_not_wildcards_for_dpkg(self):
        with answer("sudo: /usr/bin/sudo\n") as run:
            self.assertEqual(system.packaged(["/usr/bin/s*"]), set())
        self.assertIn("/usr/bin/s\\*", run.call_args.args[0])

    def test_a_diversion_is_not_ownership(self):
        with answer("diversion by dash from: /usr/bin/sh\n"):
            self.assertEqual(system.packaged(["/usr/bin/sh"]), set())

    def test_a_name_with_a_new_line_is_never_packaged(self):
        with answer("sudo: /usr/bin/sudo\n") as run:
            self.assertEqual(system.packaged(["/x\nsudo: /usr/bin/sudo"]), set())
        run.assert_not_called()

    def test_no_dpkg_or_a_stuck_one_gives_an_empty_set(self):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("dpkg", 1)):
            with mock.patch.object(system.subprocess, "run", side_effect=error):
                self.assertEqual(system.packaged(["/usr/bin/sudo"]), set())

    def test_whether_dpkg_exists(self):
        with mock.patch.object(system.shutil, "which", return_value=None):
            self.assertFalse(system.has_dpkg())

    def test_nothing_asked_means_dpkg_is_not_started(self):
        with answer("") as run:
            self.assertEqual(system.packaged([]), set())
        run.assert_not_called()


class Accounts(unittest.TestCase):
    def test_root_exists_and_a_made_up_number_does_not(self):
        self.assertTrue(system.owner_exists(0))
        self.assertTrue(system.group_exists(0))
        self.assertFalse(system.owner_exists(61001))
        self.assertFalse(system.group_exists(61010))

    def test_group_size_counts_main_and_extra_members_once(self):
        group = SimpleNamespace(gr_name="team", gr_mem=["ann", "bob"])
        people = [SimpleNamespace(pw_name=n, pw_gid=g) for n, g in (("bob", 7), ("cat", 7), ("dan", 8))]
        system.group_size.cache_clear()
        self.addCleanup(system.group_size.cache_clear)
        with mock.patch.object(system.grp, "getgrgid", return_value=group), \
             mock.patch.object(system.pwd, "getpwall", return_value=people):
            self.assertEqual(system.group_size(7), 3)

    def test_an_unknown_group_is_empty_and_named_by_number(self):
        self.assertEqual(system.group_size(61010), 0)
        self.assertEqual(system.group_name(61010), "61010")
        self.assertEqual(system.group_name(0), "root")


class PathFolders(unittest.TestCase):
    def test_real_folders_from_path(self):
        with mock.patch.dict(os.environ, {"PATH": "/usr/share/./man::relative:/usr/sbin"}):
            self.assertEqual(system.path_folders(), {"/usr/share/man", "/usr/sbin"})


if __name__ == "__main__":
    unittest.main()
