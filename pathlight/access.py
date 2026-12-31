"""Who can really reach a file? Pure logic: nothing here touches the disk.

The rules follow the Linux manual pages path_resolution(7) and inode(7).
"""
from dataclasses import dataclass

R, W, X = 4, 2, 1
STICKY = 0o1000

# No real file is owned by user -1, so these identities never match an owner.
NOBODY = -1


@dataclass(frozen=True)
class Identity:
    name: str
    uid: int
    gids: frozenset


@dataclass(frozen=True)
class Entry:
    """What we know about one file or folder. `kind` is dir, file, link or other."""
    name: str
    kind: str
    mode: int
    uid: int
    gid: int
    has_acl: bool = False


@dataclass(frozen=True)
class Access:
    reachable: bool
    can_read: bool
    can_write: bool
    can_delete: bool   # also the answer for renaming inside the same folder
    can_run: bool      # the file has x; a script also needs can_read
    blocked_by: int | None   # position of the first folder that stops this user
    unsure: str        # why the answer may be wrong, or "" if it is firm


STRANGER = Identity("stranger", NOBODY, frozenset())


def owner_of(entry):
    """The file's own owner. We assume they are also in the file's group."""
    return Identity("owner", entry.uid, frozenset({entry.gid}))


def member_of(entry):
    """Someone who is in the file's group but does not own it."""
    return Identity("group member", NOBODY, frozenset({entry.gid}))


def allows(entry, who, bit):
    """Does this one file or folder give `who` the r, w or x bit?"""
    if who.uid == 0:
        # Root skips r and w, but can run a file only if someone has x.
        return bit != X or entry.kind == "dir" or entry.mode & 0o111 != 0
    # Only the first class that matches counts, even if a later one gives more.
    if who.uid == entry.uid:
        return entry.mode >> 6 & bit != 0
    if entry.gid in who.gids:
        return entry.mode >> 3 & bit != 0
    return entry.mode & bit != 0


def may_remove(folder, target, who):
    """May `who` delete or rename `target`? The folder decides, not the file."""
    if not (allows(folder, who, W) and allows(folder, who, X)):
        return False
    if folder.mode & STICKY:
        return who.uid in (0, target.uid, folder.uid)
    return True


def first_block(folders, who):
    """Position of the first folder that does not let `who` through, or None."""
    for position, folder in enumerate(folders):
        if not allows(folder, who, X):
            return position
    return None


def check_access(folders, target, who):
    """Judge the whole path. `folders` runs from the top to the direct parent."""
    blocked_by = first_block(folders, who)
    reachable = blocked_by is None
    # The mode of a link is always 777 and means nothing. See doubt() below.
    usable = reachable and target.kind != "link"
    return Access(
        reachable=reachable,
        can_read=usable and allows(target, who, R),
        can_write=usable and allows(target, who, W),
        can_delete=reachable and bool(folders) and may_remove(folders[-1], target, who),
        can_run=usable and allows(target, who, X),
        blocked_by=blocked_by,
        unsure=doubt(folders, target, blocked_by),
    )


def doubt(folders, target, blocked_by):
    """Reasons why read, write and run may be wrong here, or ""."""
    if blocked_by is None and target.kind == "link":
        return "link: its target was not checked"
    # An ACL can give more or less than the mode shows.
    # Past a folder that surely blocks, nothing can change the answer.
    path = [*folders, target] if blocked_by is None else folders[:blocked_by + 1]
    names = [entry.name for entry in path if entry.has_acl]
    return "has ACL, not fully evaluated: " + ", ".join(names) if names else ""


def can_move(folders, target, to_folders, who):
    """May `who` move `target` into a different folder (the last of `to_folders`)?"""
    if first_block(folders, who) is not None or first_block(to_folders, who) is not None:
        return False
    if not may_remove(folders[-1], target, who):
        return False
    # Moving a folder rewrites its "..", so Linux also wants w on the folder itself.
    if target.kind == "dir" and not allows(target, who, W):
        return False
    # Sticky on the destination only protects files already in it.
    return allows(to_folders[-1], who, W)
