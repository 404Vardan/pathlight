"""Rules R1 to R8: turn "who can do what" into findings.

R1 file others can change          R5 private-looking file others can read
R2 open folder without sticky      R6 owner or group no longer exists
R3 file others can replace         R7 SSH files wider than SSH accepts
R4 unusual SUID or SGID program    R8 risky, but shielded by a private folder
"""
import fnmatch
import os
from dataclasses import dataclass, replace

from pathlight.access import NOBODY, STICKY, R, W, X, Identity, allows, check_access, first_block

SUID, SGID = 0o4000, 0o2000
WIDE_GROUP = 5   # more members than this is a wide group

SCRIPTS = (".sh", ".py", ".pl", ".rb", ".js")
PRIVATE = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "*.pem", "*.key", "*.p12", "*.pfx", "*.kdbx",
           ".env", ".env.*", "shadow", "shadow-", "gshadow", "gshadow-", ".netrc", ".pgpass",
           ".git-credentials", "*.bak", "*.backup", "*backup*.tar*", "*backup*.zip", "*backup*.sql")
NOT_PRIVATE = (".env.example", ".env.sample", ".env.template")
SSH_KEYS = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519")

# Programs that need SUID or SGID to do their job on Debian and Ubuntu.
NORMAL_SPECIAL = {
    "at", "bsd-write", "chage", "chfn", "chsh", "crontab", "dbus-daemon-launch-helper", "expiry",
    "fusermount", "fusermount3", "gpasswd", "mount", "newgidmap", "newgrp", "newuidmap",
    "pam_extrausers_chkpwd", "passwd", "pkexec", "plocate", "polkit-agent-helper-1", "snap-confine",
    "ssh-agent", "ssh-keysign", "su", "sudo", "sudo.ws", "umount", "unix_chkpwd", "wall", "write"}
SYSTEM_FOLDERS = ("/usr/bin/", "/usr/sbin/", "/usr/lib/", "/usr/libexec/", "/bin/", "/sbin/")


@dataclass(frozen=True)
class Step:
    """One folder on the way, and whether it lets the person through."""
    name: str
    mode: int
    note: str


@dataclass(frozen=True)
class Finding:
    rule: str
    level: str
    path: str
    who: str
    actions: tuple
    proof: tuple
    change: str = ""        # what chmod should take away, such as "o-w"
    change_path: str = ""   # the file or folder to change
    hides: str = ""         # for R8: the rule that would fire without the shield
    certainty: str = "confirmed"
    reason: str = ""
    sentence: str = ""      # the last four are filled in by explain.py
    fix: str = ""
    other_fix: str = ""     # for folders that are shared on purpose
    warning: str = ""


def check(item, who, system):
    """All findings for one file or folder, seen by one person."""
    findings = path_risks(item, item.folders, who, system)
    if not findings:
        findings = shielded(item, who, system)
    if item.entry.kind != "link":
        findings += special_program(item, who, system) + missing_owner(item, system) + ssh_files(item)
    return findings


# --- R1, R2, R3 and R5: these depend on the whole path ---

def path_risks(item, folders, who, system):
    entry = item.entry
    if entry.kind not in ("file", "dir") or who.uid == 0:
        return []   # root can do everything, so a warning would say nothing
    access = check_access(folders, entry, who)
    not_theirs = who.uid != entry.uid
    parent = os.path.dirname(item.path)
    findings = []

    def add(rule, level, change, path, viewer=who, seen=access):
        findings.append(Finding(rule, level, item.path, viewer.name, actions(seen),
                                proof(folders, entry, viewer), change, path, **certainty(seen.unsure)))

    if entry.kind == "dir":
        for_everyone = entry.mode & (W | X) == W | X and not entry.mode & STICKY
        if not_theirs and for_everyone and access.can_write and access.can_run:
            add("R2", "High", "o-w", item.path)
        return findings
    if not_theirs and access.can_write:
        level = "Critical" if is_program(item, system) else "High"
        add("R1", level, shut(entry, who, W), item.path)
    elif not_theirs and access.can_delete and folders[-1].uid != who.uid:
        add("R3", "High", shut(folders[-1], who, W), parent)
    if is_private(entry.name):
        group = wide_group(entry, system)
        group_access = group and check_access(folders, entry, group)
        group_reads = bool(group_access) and group_access.can_read
        if not_theirs and access.can_read:
            add("R5", "High", "go-r" if group_reads else shut(entry, who, R), item.path)
        elif group_reads:
            add("R5", "High", "g-r", item.path, group, group_access)
    return findings


def shielded(item, who, system):
    """R8: what would be found if every folder on the way were open?"""
    opened = tuple(replace(folder, mode=folder.mode | 0o111) for folder in item.folders)
    hidden = path_risks(item, opened, who, system)
    if not hidden:
        return []
    first = hidden[0]
    access = check_access(item.folders, item.entry, who)
    return [replace(first, rule="R8", level="Low", hides=first.rule, actions=(),
                    proof=proof(item.folders, item.entry, who), **certainty(access.unsure))]


def actions(access):
    names = (("read", access.can_read), ("change", access.can_write),
             ("delete", access.can_delete), ("run", access.can_run))
    return tuple(name for name, allowed in names if allowed)


def certainty(unsure):
    return {"certainty": "not fully checked" if unsure else "confirmed", "reason": unsure}


def shut(entry, who, bit):
    """The chmod change that stops `who`. Others are included if they get in too."""
    if entry.gid not in who.gids:
        classes = "o"
    else:
        classes = "go" if entry.mode & bit else "g"
    return classes + "-" + {W: "w", R: "r"}[bit]


def proof(folders, entry, who):
    """Each folder on the way with a note, ending at the file itself."""
    stop = first_block(folders, who)
    steps = []
    for position, folder in enumerate(folders):
        if position == stop:
            note = "blocks them"
        elif stop is not None and position > stop:
            note = "not reached"
        elif allows(folder, who, W):
            note = "they can write, sticky bit set" if folder.mode & STICKY else "they can write, no sticky bit"
        else:
            note = "ok"
        steps.append(Step(folder.name, folder.mode, note + (", has ACL" if folder.has_acl else "")))
    steps.append(Step(entry.name, entry.mode, "has ACL" if entry.has_acl else ""))
    return tuple(steps)


def is_program(item, system):
    """Judged by an x bit, the name or the folder. The file is never opened."""
    return (item.entry.mode & 0o111 != 0 or item.entry.name.lower().endswith(SCRIPTS)
            or os.path.dirname(item.path) in system.path_folders())


def is_private(name):
    name = name.lower()
    return name not in NOT_PRIVATE and any(fnmatch.fnmatchcase(name, p) for p in PRIVATE)


def wide_group(entry, system):
    """A member of the file's group, if that group is wide. Otherwise None."""
    size, name = system.group_size(entry.gid), system.group_name(entry.gid)
    if size <= WIDE_GROUP and name != "users":
        return None
    return Identity(f"members of group {name} ({size} accounts)", NOBODY, frozenset({entry.gid}))


# --- R4, R6 and R7: facts about the file itself ---

def special_program(item, who, system):
    entry = item.entry
    suid = entry.mode & SUID and entry.mode & 0o111
    sgid = entry.mode & SGID and entry.mode & 0o010   # without group x it is not a program right
    if entry.kind != "file" or not (suid or sgid) or is_normal_special(item, system):
        return []
    access = check_access(item.folders, entry, who)
    critical = access.can_write and who.uid not in (0, entry.uid)
    change = ("u" if suid else "") + ("g" if sgid else "") + "-s"
    return [Finding("R4", "Critical" if critical else "High", item.path, who.name, actions(access),
                    proof(item.folders, entry, who), change, item.path,
                    **certainty(access.unsure if critical else ""))]


def is_normal_special(item, system):
    """A known name is not enough: root must own it, and a package must have put it there."""
    if item.entry.name not in NORMAL_SPECIAL or item.entry.uid != 0:
        return False
    if system.has_dpkg():
        return item.path in system.packaged([item.path])
    return item.path.startswith(SYSTEM_FOLDERS)


def missing_owner(item, system):
    entry = item.entry
    gone = []
    if not system.owner_exists(entry.uid):
        gone.append(f"user {entry.uid}")
    if not system.group_exists(entry.gid):
        gone.append(f"group {entry.gid}")
    if not gone:
        return []
    return [Finding("R6", "Medium", item.path, " and ".join(gone), (), own_step(item), "", item.path)]


def ssh_files(item):
    entry = item.entry
    in_ssh = bool(item.folders) and item.folders[-1].name == ".ssh"
    key = entry.name in SSH_KEYS or in_ssh and entry.name.startswith("id_") and not entry.name.endswith(".pub")
    if entry.kind == "file" and key and entry.mode & 0o077:
        change = "go-rwx"   # ssh refuses a private key that anyone else can touch
    elif entry.mode & 0o022 and (entry.kind == "dir" and entry.name == ".ssh"
                                 or entry.kind == "file" and in_ssh and entry.name in ("authorized_keys", "config")):
        change = "go-w"
    else:
        return []
    return [Finding("R7", "Medium", item.path, "SSH", (), own_step(item), change, item.path)]


def own_step(item):
    return (Step(item.entry.name, item.entry.mode, ""),)
