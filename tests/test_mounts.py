"""Tests for spotting Windows drives. The text is copied from a real WSL2 machine."""
import unittest

from permguard.mounts import find_mount, is_windows

MOUNTINFO = r"""85 69 8:48 / / rw,relatime - ext4 /dev/sdd rw,discard,errors=remount-ro,data=ordered
82 85 0:36 / /usr/lib/wsl/drivers ro,nosuid,nodev,noatime - 9p drivers ro,aname=drivers;fmask=222;dmask=222,cache=0x5
134 85 0:69 / /mnt/c rw,noatime - 9p C:\134 rw,aname=drvfs;path=C:\;uid=1000;gid=1000;symlinkroot=/mnt/,cache=0x5
139 85 0:70 / /tmp rw,nosuid,nodev shared:9 master:2 - tmpfs tmpfs rw,nr_inodes=1048576
150 85 0:90 / /media/my\040disk rw - ext4 /dev/sde rw
"""


class FindMount(unittest.TestCase):
    def test_windows_drive_is_found(self):
        self.assertTrue(is_windows(find_mount("/mnt/c/x", MOUNTINFO)))
        self.assertTrue(is_windows(find_mount("/mnt/c", MOUNTINFO)))

    def test_linux_home_is_not_windows(self):
        mount = find_mount("/home/a", MOUNTINFO)
        self.assertEqual((mount.point, mount.fstype), ("/", "ext4"))
        self.assertFalse(is_windows(mount))

    def test_windows_driver_folder_is_windows(self):
        self.assertTrue(is_windows(find_mount("/usr/lib/wsl/drivers/a", MOUNTINFO)))

    def test_longest_mount_point_wins(self):
        self.assertEqual(find_mount("/tmp/a/b", MOUNTINFO).point, "/tmp")

    def test_similar_name_is_not_a_match(self):
        self.assertEqual(find_mount("/mnt/cat", MOUNTINFO).point, "/")

    def test_octal_space_is_decoded(self):
        self.assertEqual(find_mount("/media/my disk/x", MOUNTINFO).point, "/media/my disk")

    def test_later_mount_on_the_same_point_wins(self):
        extra = MOUNTINFO + "200 85 0:99 / /mnt/c rw - ext4 /dev/sdf rw\n"
        self.assertFalse(is_windows(find_mount("/mnt/c/x", extra)))


if __name__ == "__main__":
    unittest.main()
