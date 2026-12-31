"""A fixed folder with known problems, for the DEMO only. Never used for results.

    python3 -m lab.demo_tree            make it (again) and print how to scan it
    python3 -m lab.demo_tree --remove   take it away

All files are empty. No root is needed.
"""
import os
import struct
import sys

from lab.ids import LabError
from lab.make_tree import MARKER, PROJECT, check_in_home, clean_up

NAME = "tmp-lab-demo"

# path, mode. A path that ends in / is a folder.
TREE = (
    ("backup.sh", 0o666),              # R1: anyone can change a script
    ("notes.txt", 0o666),              # R1
    ("team/", 0o777),                  # R2: open folder, no sticky bit
    ("team/report.txt", 0o600),        # R3: private file that anyone can replace
    ("website/", 0o755),
    ("website/.env", 0o644),           # R5: private-looking and readable
    (".ssh/", 0o775),                  # R7: wider than SSH accepts
    (".ssh/id_rsa", 0o600),
    ("private/", 0o700),
    ("private/diary.txt", 0o666),      # R8: risky, but the folder protects it
    ("shared-by-acl.txt", 0o640),      # has an ACL: not fully judged
    ("safe/", 0o755),                  # looks odd, but all of this is fine
    ("safe/drop-box/", 0o1777),
    ("safe/drop-box/mine.txt", 0o600),
    ("safe/id_rsa.pub", 0o644),
)


def place():
    return os.path.join(PROJECT, NAME)


def set_acl(path):
    """Let user 1 read the file through an ACL. This is what setfacl would write."""
    nobody = 0xFFFFFFFF   # rows that are not about one named user
    rows = [(0x01, 6, nobody), (0x02, 4, 1), (0x04, 4, nobody), (0x10, 4, nobody), (0x20, 0, nobody)]
    data = struct.pack("<I", 2) + b"".join(struct.pack("<HHI", *row) for row in rows)
    os.setxattr(path, "system.posix_acl_access", data)


def remove():
    if os.path.lexists(place()):
        clean_up(place())   # refuses a folder without our marker


def make():
    check_in_home(PROJECT)
    remove()
    os.mkdir(place(), 0o755)
    with open(os.path.join(place(), MARKER), "x"):
        pass
    tree = os.path.join(place(), "tree")
    os.mkdir(tree)
    for name, _ in TREE:
        path = os.path.join(tree, name)
        if name.endswith("/"):
            os.mkdir(path)
        else:
            with open(path, "x"):
                pass
    for name, mode in reversed(TREE):
        os.chmod(os.path.join(tree, name), mode)
    os.chmod(tree, 0o755)
    set_acl(os.path.join(tree, "shared-by-acl.txt"))
    return tree


def main():
    try:
        if sys.argv[1:] == ["--remove"]:
            remove()
            print("Demo folder removed.")
        elif sys.argv[1:]:
            raise LabError("Use no option, or --remove.")
        else:
            tree = os.path.relpath(make())
            print(f"Demo folder ready. Look at it with:\n  python3 -m pathlight {tree} --assume-reachable")
    except LabError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
