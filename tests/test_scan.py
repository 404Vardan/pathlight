"""Tests for the scanner, on small real folders inside the project."""
import errno
import os
import shutil
import socket
import struct
import tempfile
import unittest
from unittest import mock

from permguard import scan as scan_module
from permguard.access import STRANGER, check_access
from permguard.scan import ScanError, Stats, scan

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def add_acl(path):
    """Give user 1 read access through an ACL, written by hand so setfacl is not needed."""
    nobody = 0xFFFFFFFF
    rows = [(0x01, 6, nobody), (0x02, 4, 1), (0x04, 4, nobody), (0x10, 4, nobody), (0x20, 0, nobody)]
    data = struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *row) for row in rows)
    os.setxattr(path, "system.posix_acl_access", data)


class ScanCase(unittest.TestCase):
    def setUp(self):
        self.top = tempfile.mkdtemp(prefix="tmp-test-", dir=PROJECT)
        self.addCleanup(self.clean)
        self.stats = Stats()

    def clean(self):
        for folder, names, _ in os.walk(self.top):
            for name in names:
                path = os.path.join(folder, name)
                if not os.path.islink(path):
                    os.chmod(path, 0o700)
        shutil.rmtree(self.top)

    def path(self, *parts):
        return os.path.join(self.top, *parts)

    def make(self, *parts, mode=0o644):
        path = self.path(*parts)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w"):
            pass
        os.chmod(path, mode)
        return path

    def items(self, start=None, **options):
        return {i.path: i for i in scan(start or self.top, self.stats, **options)}


class Walking(ScanCase):
    def test_finds_everything_with_its_real_mode(self):
        path = self.make("a", "b", "file", mode=0o604)
        found = self.items()
        self.assertEqual(set(found), {self.top, self.path("a"), self.path("a", "b"), path})
        self.assertEqual(found[path].entry.mode, 0o604)
        self.assertEqual(found[path].entry.uid, os.getuid())
        self.assertEqual((self.stats.files, self.stats.folders), (1, 3))

    def test_special_bits_are_kept(self):
        os.mkdir(self.path("shared"))
        os.chmod(self.path("shared"), 0o1777)
        self.assertEqual(self.items()[self.path("shared")].entry.mode, 0o1777)

    def test_folders_run_from_the_top_to_the_direct_parent(self):
        path = self.make("a", "b", "file")
        names = [f.name for f in self.items()[path].folders]
        self.assertEqual(names[0], "/")
        self.assertEqual(names[-2:], ["a", "b"])

    def test_assume_reachable_starts_at_the_scanned_folder(self):
        path = self.make("a", "file")
        os.chmod(self.top, 0o755)
        os.chmod(self.path("a"), 0o755)
        item = self.items(assume_reachable=True)[path]
        self.assertEqual([f.name for f in item.folders], [os.path.basename(self.top), "a"])
        self.assertTrue(check_access(item.folders, item.entry, STRANGER).can_read)

    def test_socket_counts_as_other(self):
        # A short relative name, because socket paths have a length limit.
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.top)
        with socket.socket(socket.AF_UNIX) as s:
            s.bind("s")
        self.assertEqual(self.items()[self.path("s")].entry.kind, "other")
        self.assertEqual(self.stats.others, 1)

    def test_very_deep_folders_do_not_crash(self):
        depth, path = 1200, self.top
        for _ in range(depth):
            path += "/d"
            os.mkdir(path)
        self.assertEqual(len(self.items()), depth + 1)
        # Taken apart here because older versions of rmtree cannot go this deep.
        while path != self.top:
            os.rmdir(path)
            path = os.path.dirname(path)


class LinksAndNames(ScanCase):
    def test_links_are_listed_but_never_followed(self):
        self.make("real", "secret")
        os.symlink(self.path("real"), self.path("link"))
        found = self.items()
        self.assertEqual(found[self.path("link")].entry.kind, "link")
        self.assertNotIn(self.path("link", "secret"), found)
        self.assertEqual(self.stats.links, 1)

    def test_a_link_loop_ends(self):
        os.symlink(self.top, self.path("loop"))
        self.assertEqual(len(self.items()), 2)

    def test_strange_names_survive(self):
        names = ["with space", "new\nline", "-rf", "'quote", os.fsdecode(b"bad\xff")]
        for name in names:
            self.make(name)
        self.assertLessEqual({self.path(n) for n in names}, set(self.items()))


class WhatCouldNotBeChecked(ScanCase):
    @unittest.skipIf(os.getuid() == 0, "root can open every folder")
    def test_a_closed_folder_is_counted_and_still_listed(self):
        self.make("closed", "hidden")
        os.chmod(self.path("closed"), 0o000)
        found = self.items()
        self.assertIn(self.path("closed"), found)
        self.assertNotIn(self.path("closed", "hidden"), found)
        self.assertEqual(self.stats.unreadable, 1)

    @unittest.skipIf(os.getuid() == 0, "root can open every folder")
    def test_names_visible_but_details_hidden_is_counted(self):
        self.make("half", "a")
        self.make("half", "b")
        os.chmod(self.path("half"), 0o400)
        self.items()
        self.assertEqual(self.stats.unreadable, 2)

    def test_a_file_that_vanishes_is_counted(self):
        self.make("a")
        gone = self.make("b")
        for item in scan(self.top, self.stats):
            if item.path == self.path("a"):
                os.unlink(gone)
        self.assertEqual(self.stats.vanished, 1)

    def test_a_folder_swapped_for_a_link_is_not_followed(self):
        self.make("target", "secret")
        self.make("z", "x")
        found = []
        for item in scan(self.path(), self.stats):
            found.append(item.path)
            if item.path == self.path("z"):
                shutil.rmtree(self.path("z"))
                os.symlink(self.path("target"), self.path("z"))
        self.assertNotIn(self.path("z", "secret"), found)
        self.assertEqual(self.stats.vanished, 1)

    def test_an_acl_is_seen_and_counted(self):
        path = self.make("shared")
        add_acl(path)
        self.assertTrue(self.items()[path].entry.has_acl)
        self.assertEqual(self.stats.acl, 1)

    def test_a_failed_acl_check_is_counted_not_called_safe(self):
        bad, gone = self.make("bad"), self.make("gone")
        real = os.listxattr

        def listxattr(path, **options):
            if path == bad:
                raise OSError(errno.EIO, "disk error")
            if path == gone:
                raise FileNotFoundError(errno.ENOENT, "gone")
            return real(path, **options)

        with mock.patch.object(scan_module.os, "listxattr", listxattr):
            found = self.items()
        self.assertEqual(set(found), {self.top})
        self.assertEqual((self.stats.unreadable, self.stats.vanished), (1, 1))

    def test_a_filesystem_without_acls_is_fine(self):
        path = self.make("file")
        error = OSError(errno.ENOTSUP, "not supported")
        with mock.patch.object(scan_module.os, "listxattr", side_effect=error):
            self.assertFalse(self.items()[path].entry.has_acl)

    def test_other_filesystems_are_skipped_and_counted(self):
        self.make("mounted", "x")
        real = os.lstat

        def lstat(path, **options):
            info = real(path, **options)
            if path != self.path("mounted"):
                return info
            fields = list(info)
            fields[2] = info.st_dev + 1
            return os.stat_result(fields)

        with mock.patch.object(scan_module.os, "lstat", lstat):
            found = self.items()
        self.assertNotIn(self.path("mounted", "x"), found)
        self.assertEqual(self.stats.other_filesystem, 1)


class StartFolder(ScanCase):
    def test_relative_dotdot_and_link_starts_are_resolved(self):
        self.make("real", "file")
        os.symlink(self.path("real"), self.path("link"))
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.path("real"))
        for start in (".", "../real", self.path("link")):
            self.assertIn(self.path("real", "file"), self.items(start))

    def test_missing_folder_and_plain_file_give_a_clear_error(self):
        with self.assertRaisesRegex(ScanError, "does not exist"):
            scan(self.path("nothing"), self.stats)
        with self.assertRaisesRegex(ScanError, "not a folder"):
            scan(self.make("file"), self.stats)

    def test_empty_and_impossible_names_give_a_clear_error(self):
        for start in ("", "a\0b"):
            with self.assertRaisesRegex(ScanError, "not a folder name"):
                scan(start, self.stats)

    def test_proc_and_sys_are_refused(self):
        for start in ("/proc", "/sys/kernel"):
            with self.assertRaisesRegex(ScanError, "not real files"):
                scan(start, self.stats)

    def test_windows_folder_is_refused(self):
        text = "1 0 8:1 / / rw - ext4 /dev/sda rw\n2 1 0:9 / %s rw - 9p C: rw,aname=drvfs;path=C:\n" % self.top
        with mock.patch.object(scan_module, "read_mountinfo", lambda: text):
            with self.assertRaisesRegex(ScanError, "Windows"):
                scan(self.top, self.stats)


class ReadOnly(ScanCase):
    def test_a_scan_changes_no_mode_and_no_owner(self):
        for number, mode in enumerate((0o000, 0o604, 0o666, 0o777, 0o4755)):
            self.make("d%d" % number, "file", mode=mode)

        def picture():
            result = {}
            for folder, _, names in os.walk(self.top):
                for path in [folder] + [os.path.join(folder, n) for n in names]:
                    info = os.lstat(path)
                    result[path] = (info.st_mode, info.st_uid, info.st_gid, info.st_mtime_ns)
            return result

        before = picture()
        self.items()
        self.assertEqual(before, picture())
        self.assertEqual(len(before), 11)


if __name__ == "__main__":
    unittest.main()
