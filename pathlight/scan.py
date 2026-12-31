"""Walk a folder safely and describe what is there. Read-only.

Files are never opened. Links are never followed. Anything we could not look
at is counted, so that silence is never mistaken for safety.
"""
import errno
import os
import stat
from dataclasses import dataclass

from pathlight.access import Entry
from pathlight.mounts import find_mount, is_windows

ACL = "system.posix_acl_access"


class ScanError(Exception):
    """The scan cannot start. The message is meant for the user."""


@dataclass
class Stats:
    files: int = 0
    folders: int = 0
    links: int = 0
    others: int = 0
    acl: int = 0
    unreadable: int = 0
    vanished: int = 0
    other_filesystem: int = 0


@dataclass(frozen=True)
class Item:
    path: str
    folders: tuple   # Entry of every folder above it, top first
    entry: Entry


def read_mountinfo():
    with open("/proc/self/mountinfo", encoding="utf-8", errors="surrogateescape") as f:
        return f.read()


def has_acl(path):
    try:
        return ACL in os.listxattr(path, follow_symlinks=False)
    except OSError as error:
        if error.errno == errno.ENOTSUP:
            return False   # this filesystem has no ACLs at all
        raise   # we do not know, and must not call that safe


def describe(path, info):
    """Turn an lstat result into an Entry."""
    kinds = {stat.S_IFREG: "file", stat.S_IFDIR: "dir", stat.S_IFLNK: "link"}
    kind = kinds.get(stat.S_IFMT(info.st_mode), "other")
    acl = kind != "link" and has_acl(path)
    name = os.path.basename(path) or "/"
    return Entry(name, kind, stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid, acl)


def check_start(start):
    """Return the real path of the start folder, or explain why we cannot scan it."""
    if not start or "\0" in start:
        raise ScanError(f"{start!r} is not a folder name.")
    path = os.path.realpath(start)
    if not os.path.lexists(path):
        raise ScanError(f"{start!r} does not exist, or a folder above it is closed to you.")
    if not os.path.isdir(path):
        raise ScanError(f"{start!r} is not a folder.")
    if path.startswith(("/proc/", "/sys/")) or path in ("/proc", "/sys"):
        raise ScanError(f"{start!r} holds kernel information, not real files.")
    if is_windows(find_mount(path, read_mountinfo())):
        raise ScanError(
            f"{start!r} is on a Windows drive. Windows drives do not hold real Linux "
            "permissions, so the result would be meaningless. Use a folder in your Linux home.")
    return path


def folders_above(path):
    """Entries for every folder above `path`, starting with /."""
    found = []
    while path != "/":
        path = os.path.dirname(path)
        found.append(describe(path, os.lstat(path)))
    return tuple(reversed(found))


def list_names(path, stats):
    """Names inside a folder. O_NOFOLLOW: it may have been swapped for a link."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    except (FileNotFoundError, NotADirectoryError):
        stats.vanished += 1
        return []
    except OSError:
        stats.unreadable += 1
        return []
    try:
        with os.scandir(fd) as entries:
            return sorted(entry.name for entry in entries)
    except OSError:
        stats.unreadable += 1
        return []
    finally:
        os.close(fd)


def count(entry, stats):
    group = {"file": "files", "dir": "folders", "link": "links"}.get(entry.kind, "others")
    setattr(stats, group, getattr(stats, group) + 1)
    stats.acl += entry.has_acl


def scan(start, stats, assume_reachable=False):
    """Give an Item for the start folder and everything below it.

    `assume_reachable` ignores the folders above the start folder.
    """
    path = check_start(start)
    above = () if assume_reachable else folders_above(path)
    # The checks above run now; the walk itself runs as the caller loops.
    return walk(path, above, stats)


def walk(start, above, stats):
    info = os.lstat(start)
    device = info.st_dev
    first = Item(start, above, describe(start, info))
    count(first.entry, stats)
    yield first
    waiting = [first]   # our own list, so deep folders cannot overflow Python's stack
    while waiting:
        folder = waiting.pop()
        inside = folder.folders + (folder.entry,)
        for name in list_names(folder.path, stats):
            path = os.path.join(folder.path, name)
            try:
                info = os.lstat(path)
                if info.st_dev != device:
                    stats.other_filesystem += 1
                    continue
                item = Item(path, inside, describe(path, info))
            except FileNotFoundError:
                stats.vanished += 1
                continue
            except OSError:
                stats.unreadable += 1
                continue
            count(item.entry, stats)
            yield item
            if item.entry.kind == "dir":
                waiting.append(item)
