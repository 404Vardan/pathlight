"""Find which mount a path is on, and spot Windows drives inside WSL.

Windows drives do not hold real Linux permissions by default, so any result
from there would be meaningless.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Mount:
    point: str
    fstype: str
    options: str


def decode(text):
    """mountinfo writes a space as \\040, and other odd characters the same way."""
    return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), text)


def find_mount(path, mountinfo):
    """The mount holding `path`: the longest mount point that is above it."""
    best = None
    for line in mountinfo.splitlines():
        left, _, right = line.partition(" - ")
        point = decode(left.split()[4])
        inside = path == point or path.startswith(point.rstrip("/") + "/")
        # >= because a later mount on the same point hides the earlier one.
        if inside and (best is None or len(point) >= len(best.point)):
            fields = right.split()
            best = Mount(point, fields[0], fields[-1])
    return best


def is_windows(mount):
    """WSL shares Windows folders over 9p and names the share drvfs or drivers."""
    if mount.fstype == "drvfs":
        return True
    return mount.fstype == "9p" and re.search(r"aname=(drvfs|drivers)", mount.options) is not None
