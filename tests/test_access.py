"""Tests for the permission rules. No disk is touched: every entry is made by hand."""
import unittest

from pathlight.access import (
    R, STRANGER, W, X, Entry, Identity, allows, can_move, check_access,
    may_remove, member_of, owner_of,
)

OWNER = Identity("owner", 1001, frozenset({2001}))
MEMBER = Identity("member", 1002, frozenset({2001}))
ROOT = Identity("root", 0, frozenset({0}))


def folder(mode, uid=1001, gid=2001, acl=False):
    return Entry("folder", "dir", mode, uid, gid, acl)


def file(mode, uid=1001, gid=2001, acl=False):
    return Entry("file", "file", mode, uid, gid, acl)


OPEN = folder(0o755)


class OneClassOnly(unittest.TestCase):
    def test_604_refuses_a_group_member_but_allows_a_stranger(self):
        self.assertFalse(allows(file(0o604), MEMBER, R))
        self.assertTrue(allows(file(0o604), STRANGER, R))

    def test_077_refuses_the_owner(self):
        for bit in (R, W, X):
            self.assertFalse(allows(file(0o077), OWNER, bit))

    def test_owner_is_matched_before_group(self):
        # OWNER is also in the file's group, but only the owner bits count.
        self.assertFalse(allows(file(0o060), OWNER, R))

    def test_each_bit_is_read_from_the_right_place(self):
        self.assertTrue(allows(file(0o640), MEMBER, R))
        self.assertFalse(allows(file(0o640), MEMBER, W))
        self.assertTrue(allows(file(0o602), STRANGER, W))
        self.assertFalse(allows(file(0o602), STRANGER, R))


class WholePath(unittest.TestCase):
    def test_666_in_a_private_folder_is_not_reachable(self):
        answer = check_access([OPEN, folder(0o700)], file(0o666), STRANGER)
        self.assertFalse(answer.reachable)
        self.assertFalse(answer.can_read)
        self.assertFalse(answer.can_write)
        self.assertEqual(answer.blocked_by, 1)

    def test_a_blocked_grandparent_blocks_everything_below(self):
        answer = check_access([folder(0o700), folder(0o777)], file(0o777), STRANGER)
        self.assertFalse(answer.can_delete)
        self.assertFalse(answer.can_run)
        self.assertEqual(answer.blocked_by, 0)

    def test_open_path_leaves_the_decision_to_the_file(self):
        answer = check_access([OPEN, OPEN], file(0o644), STRANGER)
        self.assertTrue(answer.can_read)
        self.assertFalse(answer.can_write)
        self.assertFalse(answer.can_delete)
        self.assertIsNone(answer.blocked_by)

    def test_folder_with_x_but_no_r_still_lets_a_known_name_through(self):
        self.assertTrue(check_access([folder(0o711)], file(0o644), STRANGER).can_read)


class Deleting(unittest.TestCase):
    def test_600_in_a_777_folder_can_be_deleted_but_not_read(self):
        answer = check_access([folder(0o777)], file(0o600), STRANGER)
        self.assertFalse(answer.can_read)
        self.assertTrue(answer.can_delete)

    def test_folder_with_w_but_no_x_does_not_allow_delete(self):
        self.assertFalse(check_access([folder(0o772)], file(0o666), STRANGER).can_delete)

    def test_sticky_folder_protects_other_peoples_files(self):
        sticky = folder(0o1777, uid=1009)
        self.assertFalse(may_remove(sticky, file(0o666), STRANGER))
        self.assertFalse(may_remove(sticky, file(0o666), MEMBER))

    def test_sticky_folder_lets_file_owner_folder_owner_and_root_delete(self):
        self.assertTrue(may_remove(folder(0o1777, uid=1009), file(0o600), OWNER))
        self.assertTrue(may_remove(folder(0o1777, uid=1001), file(0o600, uid=1009), OWNER))
        self.assertTrue(may_remove(folder(0o1777, uid=1009), file(0o600), ROOT))

    def test_sticky_does_not_replace_the_need_for_w(self):
        self.assertFalse(may_remove(folder(0o1755, uid=1009), file(0o600), OWNER))

    def test_the_top_folder_itself_cannot_be_deleted(self):
        self.assertFalse(check_access([], folder(0o777), STRANGER).can_delete)


class Root(unittest.TestCase):
    def test_root_reads_and_writes_mode_000(self):
        answer = check_access([folder(0o000)], file(0o000), ROOT)
        self.assertTrue(answer.can_read)
        self.assertTrue(answer.can_write)
        self.assertTrue(answer.can_delete)

    def test_root_runs_a_file_only_if_someone_has_x(self):
        self.assertFalse(allows(file(0o666), ROOT, X))
        self.assertTrue(allows(file(0o001), ROOT, X))


class RunningAndMoving(unittest.TestCase):
    def test_run_needs_x(self):
        self.assertFalse(check_access([OPEN], file(0o644), STRANGER).can_run)
        self.assertTrue(check_access([OPEN], file(0o711), STRANGER).can_run)

    def test_move_needs_w_and_x_on_both_folders(self):
        shared = folder(0o777)
        self.assertTrue(can_move([shared], file(0o600), [shared], STRANGER))
        self.assertFalse(can_move([shared], file(0o600), [OPEN], STRANGER))
        self.assertFalse(can_move([OPEN], file(0o600), [shared], STRANGER))
        self.assertFalse(can_move([shared], file(0o600), [folder(0o772)], STRANGER))

    def test_move_needs_the_whole_path_to_the_destination(self):
        shared, private = folder(0o777), folder(0o700)
        self.assertFalse(can_move([shared], file(0o600), [private, shared], STRANGER))

    def test_sticky_destination_does_not_block_moving_in(self):
        self.assertTrue(can_move([folder(0o777)], file(0o600), [folder(0o1777)], STRANGER))

    def test_moving_a_folder_also_needs_w_on_that_folder(self):
        # Its ".." entry has to change, so the kernel asks for w on it.
        shared = folder(0o777)
        self.assertFalse(can_move([shared], folder(0o755), [shared], STRANGER))
        self.assertTrue(can_move([shared], folder(0o757), [shared], STRANGER))


class Links(unittest.TestCase):
    def test_777_on_a_link_means_nothing_but_the_link_can_be_deleted(self):
        link = Entry("link", "link", 0o777, 1001, 2001)
        answer = check_access([folder(0o777)], link, STRANGER)
        self.assertFalse(answer.can_read or answer.can_write or answer.can_run)
        self.assertTrue(answer.can_delete)

    def test_a_link_is_never_a_firm_no(self):
        link = Entry("link", "link", 0o777, 1001, 2001)
        self.assertIn("target", check_access([OPEN], link, STRANGER).unsure)
        # Behind a closed folder the link cannot even be reached, so that is firm.
        self.assertEqual(check_access([folder(0o700)], link, STRANGER).unsure, "")


class Acl(unittest.TestCase):
    def test_acl_on_the_file_or_a_folder_makes_us_unsure(self):
        self.assertIn("ACL", check_access([OPEN], file(0o640, acl=True), MEMBER).unsure)
        self.assertIn("ACL", check_access([folder(0o750, acl=True)], file(0o644), MEMBER).unsure)

    def test_no_acl_means_no_doubt(self):
        self.assertEqual(check_access([OPEN], file(0o640), MEMBER).unsure, "")

    def test_acl_below_a_plain_blocked_folder_does_not_matter(self):
        answer = check_access([folder(0o700)], file(0o666, acl=True), STRANGER)
        self.assertEqual(answer.unsure, "")


class PerFileIdentities(unittest.TestCase):
    def test_owner_and_member_come_from_the_file(self):
        target = file(0o640)
        self.assertTrue(allows(target, owner_of(target), W))
        self.assertTrue(allows(target, member_of(target), R))
        self.assertFalse(allows(target, member_of(target), W))

    def test_member_is_never_mistaken_for_the_owner(self):
        self.assertNotEqual(member_of(file(0o640)).uid, 1001)


if __name__ == "__main__":
    unittest.main()
