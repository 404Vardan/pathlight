"""Tests for rules R1 to R8. Each rule has a case that must fire and a look-alike."""
import unittest
from types import SimpleNamespace

from pathlight.access import STRANGER, Entry, Identity
from pathlight.rules import check
from pathlight.scan import Item

OWNER, TEAM = 1000, 1000
BOB = Identity("bob", 1001, frozenset({1001, TEAM}))
ROOT = Identity("root", 0, frozenset({0}))


def fake_system(packaged=(), has_dpkg=True, sizes=None, missing=()):
    """A made-up machine, so the tests do not depend on this one."""
    sizes = sizes or {}
    return SimpleNamespace(
        packaged=lambda paths: set(paths) & set(packaged),
        has_dpkg=lambda: has_dpkg,
        group_size=lambda gid: sizes.get(gid, 1),
        group_name=lambda gid: "users" if gid == 100 else f"g{gid}",
        owner_exists=lambda uid: uid not in missing,
        group_exists=lambda gid: gid not in missing,
        path_folders=lambda: {"/usr/bin"},
    )


def folder(mode, name="d", uid=OWNER, acl=False):
    return Entry(name, "dir", mode, uid, TEAM, acl)


def item(name, mode, *folders, kind="file", uid=OWNER, gid=TEAM, acl=False, where="/home/a"):
    folders = folders or (folder(0o755),)
    return Item(f"{where}/{name}", tuple(folders), Entry(name, kind, mode, uid, gid, acl))


def found(thing, who=STRANGER, **machine):
    return check(thing, who, fake_system(**machine))


class RuleCase(unittest.TestCase):
    def assertRules(self, findings, *expected):
        """`expected` is like "R1 High"."""
        self.assertEqual([f"{f.rule} {f.level}" for f in findings], list(expected))


class R1ChangeableFile(RuleCase):
    def test_fires_on_a_reachable_666_file(self):
        findings = found(item("notes.txt", 0o666))
        self.assertRules(findings, "R1 High")
        self.assertEqual(findings[0].change, "o-w")
        self.assertEqual(findings[0].change_path, "/home/a/notes.txt")
        self.assertIn("change", findings[0].actions)

    def test_programs_scripts_and_path_folders_are_critical(self):
        self.assertRules(found(item("tool", 0o777)), "R1 Critical")
        self.assertRules(found(item("backup.sh", 0o666)), "R1 Critical")
        self.assertRules(found(item("data", 0o666, where="/usr/bin")), "R1 Critical")

    def test_look_alikes_are_quiet(self):
        self.assertRules(found(item("notes.txt", 0o644)))
        self.assertRules(found(item("link", 0o777, kind="link")))
        self.assertRules(found(item("null", 0o666, kind="other", uid=0, where="/dev")))
        self.assertRules(found(item("socket", 0o777, kind="other")))

    def test_a_named_user_who_owns_the_file_is_no_risk(self):
        self.assertRules(found(item("mine", 0o600, uid=BOB.uid), BOB))

    def test_a_group_member_is_stopped_at_the_group_bits_and_others(self):
        self.assertEqual(found(item("a", 0o660), BOB)[0].change, "g-w")
        self.assertEqual(found(item("a", 0o666), BOB)[0].change, "go-w")

    def test_root_can_always_change_files_so_it_is_not_reported(self):
        self.assertRules(found(item("a", 0o600), ROOT))


class R2OpenFolder(RuleCase):
    def test_fires_on_777_without_sticky(self):
        findings = found(item("shared", 0o777, kind="dir"))
        self.assertRules(findings, "R2 High")
        self.assertEqual(findings[0].change, "o-w")

    def test_tmp_with_sticky_is_normal(self):
        self.assertRules(found(item("tmp", 0o1777, kind="dir", uid=0)))

    def test_write_without_x_gives_nothing(self):
        self.assertRules(found(item("odd", 0o772, kind="dir")))

    def test_a_team_folder_is_not_open_to_everyone(self):
        self.assertRules(found(item("team", 0o775, kind="dir"), BOB))


class R3ReplaceableFile(RuleCase):
    def test_fires_on_a_private_file_in_an_open_folder(self):
        findings = found(item("report.txt", 0o600, folder(0o755), folder(0o777, "team")))
        self.assertRules(findings, "R3 High")
        self.assertEqual(findings[0].change_path, "/home/a")   # the folder, not the file
        self.assertEqual(findings[0].actions, ("delete",))

    def test_sticky_folder_protects_the_file(self):
        self.assertRules(found(item("report.txt", 0o600, folder(0o1777))))

    def test_a_changeable_file_is_r1_only(self):
        self.assertRules(found(item("report.txt", 0o666, folder(0o777))), "R1 High")

    def test_your_own_folder_is_no_risk(self):
        self.assertRules(found(item("x", 0o600, folder(0o700, uid=BOB.uid)), BOB))


class R4SpecialPrograms(RuleCase):
    def test_fires_on_an_unknown_suid_program(self):
        findings = found(item("helper", 0o4755))
        self.assertRules(findings, "R4 High")
        self.assertEqual(findings[0].change, "u-s")

    def test_sgid_and_both(self):
        self.assertEqual(found(item("helper", 0o2755))[0].change, "g-s")
        self.assertEqual(found(item("helper", 0o6755))[0].change, "ug-s")

    def test_critical_if_a_stranger_can_change_it(self):
        self.assertRules(found(item("helper", 0o4777)), "R1 Critical", "R4 Critical")

    def test_packaged_sudo_is_normal(self):
        sudo = item("sudo", 0o4755, uid=0, where="/usr/bin")
        self.assertRules(found(sudo, packaged=["/usr/bin/sudo"]))
        self.assertRules(found(sudo, has_dpkg=False))

    def test_a_file_that_only_borrows_the_name_is_not(self):
        self.assertRules(found(item("sudo", 0o4755, uid=0)), "R4 High")
        self.assertRules(found(item("sudo", 0o4755, uid=0), has_dpkg=False), "R4 High")
        self.assertRules(found(item("sudo", 0o4755, where="/usr/bin"), packaged=["/usr/bin/sudo"]), "R4 High")

    def test_a_packaged_program_that_should_not_have_suid(self):
        # The package owns bash, but someone added the SUID bit by hand.
        bash = item("bash", 0o4755, uid=0, where="/usr/bin")
        self.assertRules(found(bash, packaged=["/usr/bin/bash"]), "R4 High")

    def test_bits_that_do_nothing_are_quiet(self):
        self.assertRules(found(item("data", 0o4644)))
        self.assertRules(found(item("data", 0o2745)))    # SGID without group x
        self.assertRules(found(item("shared", 0o2755, kind="dir")))


class R5PrivateFiles(RuleCase):
    def test_fires_on_readable_private_names(self):
        for name in ("server.pem", "site.key", ".env", ".env.local", "shadow", "db.bak", "site-backup.tar.gz"):
            findings = found(item(name, 0o644))
            self.assertRules(findings, "R5 High")
            self.assertEqual(findings[0].change, "o-r")

    def test_look_alikes_are_quiet(self):
        for name, mode in (("server.pem", 0o600), (".env.example", 0o644), ("keys.txt", 0o644),
                           ("id_rsa.pub", 0o644), ("monkey", 0o644)):
            self.assertRules(found(item(name, mode)))

    def test_a_wide_group_counts_but_a_small_one_does_not(self):
        secret = item("site.key", 0o640, gid=50)
        self.assertRules(found(secret, sizes={50: 5}))
        findings = found(secret, sizes={50: 6})
        self.assertRules(findings, "R5 High")
        self.assertEqual((findings[0].who, findings[0].change), ("members of group g50 (6 accounts)", "g-r"))

    def test_the_users_group_is_always_wide(self):
        self.assertRules(found(item("site.key", 0o640, gid=100)), "R5 High")

    def test_strangers_and_a_wide_group_together(self):
        findings = found(item("site.key", 0o644, gid=50), sizes={50: 9})
        self.assertEqual([f.change for f in findings], ["go-r"])


class R6MissingOwner(RuleCase):
    def test_fires_on_a_missing_user_or_group(self):
        self.assertRules(found(item("old", 0o644, uid=5555), missing=[5555]), "R6 Medium")
        self.assertRules(found(item("old", 0o755, kind="dir", gid=5555), missing=[5555]), "R6 Medium")

    def test_known_owner_and_links_are_quiet(self):
        self.assertRules(found(item("new", 0o644)))
        self.assertRules(found(item("link", 0o777, kind="link", uid=5555), missing=[5555]))


class R7Ssh(RuleCase):
    def test_fires_when_ssh_would_refuse(self):
        self.assertRules(found(item(".ssh", 0o775, kind="dir")), "R7 Medium")
        inside = folder(0o700, ".ssh")
        self.assertRules(found(item("authorized_keys", 0o664, inside)), "R7 Medium")
        self.assertRules(found(item("id_work", 0o640, inside)), "R7 Medium")

    def test_the_fix_removes_only_what_ssh_objects_to(self):
        inside = folder(0o700, ".ssh")
        self.assertEqual(found(item(".ssh", 0o775, kind="dir"))[0].change, "go-w")
        self.assertEqual(found(item("id_rsa", 0o640, inside))[0].change, "go-rwx")

    def test_look_alikes_are_quiet(self):
        inside = folder(0o755, ".ssh")
        self.assertRules(found(item(".ssh", 0o755, kind="dir")))
        self.assertRules(found(item("id_rsa.pub", 0o644, inside)))
        self.assertRules(found(item("id_rsa", 0o600, inside)))
        self.assertRules(found(item("known_hosts", 0o644, inside)))
        self.assertRules(found(item("id_card.txt", 0o644)))   # not a key, not in .ssh


class R8Shielded(RuleCase):
    def test_replaces_the_other_rules_when_a_folder_blocks(self):
        private = folder(0o700, "private")
        for thing, hidden in ((item("a.txt", 0o666, private), "R1"),
                              (item("d", 0o777, private, kind="dir"), "R2"),
                              (item("a.txt", 0o600, private, folder(0o777)), "R3"),
                              (item("a.key", 0o644, private), "R5")):
            findings = found(thing)
            self.assertRules(findings, "R8 Low")
            self.assertEqual(findings[0].hides, hidden)

    def test_a_safe_file_in_a_private_folder_is_quiet(self):
        self.assertRules(found(item("a.txt", 0o600, folder(0o700))))

    def test_never_beside_a_real_finding_for_the_same_file(self):
        # Strangers are blocked, but the wide group gets through.
        findings = found(item("a.key", 0o644, folder(0o750), gid=TEAM), sizes={TEAM: 9})
        self.assertRules(findings, "R5 High")

    def test_the_proof_shows_which_folder_blocks(self):
        findings = found(item("a.txt", 0o666, folder(0o755, "home"), folder(0o700, "private")))
        self.assertEqual([(s.name, s.note) for s in findings[0].proof[:2]],
                         [("home", "ok"), ("private", "blocks them")])


class Certainty(RuleCase):
    def test_a_plain_path_is_confirmed(self):
        finding = found(item("a", 0o666))[0]
        self.assertEqual((finding.certainty, finding.reason), ("confirmed", ""))

    def test_an_acl_on_the_path_is_not_fully_checked(self):
        for thing in (item("a", 0o666, acl=True), item("a", 0o666, folder(0o755, acl=True))):
            finding = found(thing)[0]
            self.assertEqual(finding.certainty, "not fully checked")
            self.assertIn("has ACL, not fully evaluated", finding.reason)

    def test_facts_about_the_mode_alone_stay_confirmed(self):
        self.assertEqual(found(item("helper", 0o4755, acl=True))[0].certainty, "confirmed")


if __name__ == "__main__":
    unittest.main()
