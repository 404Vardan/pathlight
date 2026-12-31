"""What this machine knows: installed packages, users, groups and PATH."""
import functools
import grp
import os
import pwd
import re
import shutil
import subprocess

MERGED = ("/usr/bin/", "/usr/sbin/", "/usr/lib/")


def has_dpkg():
    return shutil.which("dpkg") is not None


def packaged(paths):
    """Which of these files came from an installed package? Empty if dpkg is missing."""
    asked = {}
    for path in paths:
        if "\n" in path:
            continue   # it could fake a line of dpkg's answer
        asked[path] = path
        if path.startswith(MERGED):
            asked[path.removeprefix("/usr")] = path   # the older name of the same file
    if not asked:
        return set()
    # dpkg reads * ? [ and \ as wildcards. A file could be named to abuse that.
    names = [re.sub(r"([*?\[\\])", r"\\\1", name) for name in asked]
    try:
        done = subprocess.run(["dpkg", "-S", "--", *names], capture_output=True, timeout=30,
                              env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return set()
    found = set()
    for line in os.fsdecode(done.stdout).splitlines():
        name = line.partition(": /")[2]
        if name and not line.startswith("diversion by "):
            found.add(asked.get("/" + name))
    return found - {None}


@functools.lru_cache(maxsize=None)
def owner_exists(uid):
    try:
        pwd.getpwuid(uid)
    except KeyError:
        return False
    return True


@functools.lru_cache(maxsize=None)
def group_exists(gid):
    try:
        grp.getgrgid(gid)
    except KeyError:
        return False
    return True


def group_name(gid):
    """The group's name, or its number if it has none."""
    return grp.getgrgid(gid).gr_name if group_exists(gid) else str(gid)


@functools.lru_cache(maxsize=None)
def group_size(gid):
    """How many accounts are in the group, as their main group or an extra one."""
    try:
        members = set(grp.getgrgid(gid).gr_mem)
    except KeyError:
        return 0
    return len(members | {person.pw_name for person in pwd.getpwall() if person.pw_gid == gid})


@functools.lru_cache(maxsize=None)
def real_folders(path):
    return frozenset(os.path.realpath(f) for f in path.split(":") if f.startswith("/"))


def path_folders():
    """Folders that commands are run from, for whoever runs Pathlight."""
    return real_folders(os.environ.get("PATH", ""))
