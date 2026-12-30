"""Build random test folders to try permissions on.

Everything happens inside one new private folder in this project:

    tmp-lab-xxxx/        only its maker may enter
        MADE_BY_LAB      proof that we made it
        tree/            the test files

Files are empty. No SUID or SGID bit is ever set.
"""
import contextlib
import os
import pwd
import random
import shutil
import signal
import stat
import sys
import tempfile
from dataclasses import dataclass

from lab.ids import GROUPS, OWNERS, LabError

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKER = "MADE_BY_LAB"
KINDS = {stat.S_IFREG: "file", stat.S_IFDIR: "dir"}

# Half the folders get an everyday mode. With fully random modes nearly every
# path would be blocked, and the interesting cases would hardly be tested.
EVERYDAY_FOLDERS = (0o755, 0o750, 0o700, 0o711, 0o770, 0o775, 0o777, 0o1777)
STRANGE_ENDINGS = ("", "", "", " with space", "\nnew line", "'quote", ";semi")


@dataclass(frozen=True)
class Planned:
    path: str      # relative to the tree; "." is the tree itself
    kind: str
    mode: int
    uid: int
    gid: int
    move_to: str = ""   # for files: the folder we will try to move it into


def random_plan(seed, files):
    """Decide the whole tree from the seed. Nothing is created here."""
    rng = random.Random(seed)

    def owner_and_group():
        return rng.choice(OWNERS), rng.choice(GROUPS)

    # The top stays open. If it were blocked, the whole seed would test nothing.
    plan = [Planned(".", "dir", 0o755, OWNERS[0], GROUPS[0])]
    folders = ["."]
    for number in range(max(2, files // 10)):
        path = inside(rng.choice(folders), f"d{number}{rng.choice(STRANGE_ENDINGS)}")
        mode = rng.choice(EVERYDAY_FOLDERS) if rng.random() < 0.5 else random_folder_mode(rng)
        plan.append(Planned(path, "dir", mode, *owner_and_group()))
        folders.append(path)
    for number in range(files):
        parent = rng.choice(folders)
        path = inside(parent, f"f{number}{rng.choice(STRANGE_ENDINGS)}")
        move_to = rng.choice([f for f in folders if f != parent])
        plan.append(Planned(path, "file", rng.randrange(0o1000), *owner_and_group(), move_to))
    return plan


def random_folder_mode(rng):
    sticky = 0o1000 if rng.random() < 0.25 else 0
    return rng.randrange(0o1000) | sticky


def inside(folder, name):
    return name if folder == "." else f"{folder}/{name}"


def home():
    """Home of the person at the keyboard. Under sudo that is not root's home."""
    if os.geteuid() == 0 and "SUDO_UID" in os.environ:
        return pwd.getpwuid(int(os.environ["SUDO_UID"])).pw_dir
    return os.path.expanduser("~")


def check_in_home(folder):
    real = os.path.realpath(folder)
    if not real.startswith(os.path.realpath(home()) + "/"):
        raise LabError(f"{folder!r} is not inside the home folder.")
    return real


def check_ours(folder):
    """Stop unless `folder` is in the home folder and carries our marker."""
    real = check_in_home(folder)
    if not os.path.isfile(os.path.join(real, MARKER)):
        raise LabError(f"The lab did not make {folder!r}, so it will not touch it.")


def stop_cleanly():
    """Let the clean-up run if the terminal is closed or the program is stopped."""
    for number in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: sys.exit("Stopped early."))


@contextlib.contextmanager
def lab_folder():
    """A new private folder. It is removed at the end, even after an error."""
    check_in_home(PROJECT)   # before making anything we could not remove
    folder = tempfile.mkdtemp(prefix="tmp-lab-", dir=PROJECT)   # mode 700
    with open(os.path.join(folder, MARKER), "x"):
        pass
    try:
        yield folder
    finally:
        clean_up(folder)


def clean_up(folder):
    check_ours(folder)
    # A normal user cannot empty their own closed folders until they are opened.
    # os.walk does not follow links, but it does list them, so skip those.
    for parent, names, _ in os.walk(folder):
        for name in names:
            path = os.path.join(parent, name)
            if not os.path.islink(path):
                os.chmod(path, 0o700)
    shutil.rmtree(folder)


def build(plan, folder):
    """Create the planned tree inside a folder made by lab_folder()."""
    check_ours(folder)
    tree = os.path.join(folder, "tree")
    for row in plan:
        path = os.path.join(tree, row.path)
        if row.kind == "dir":
            os.mkdir(os.path.normpath(path))
        else:
            with open(path, "x"):
                pass
    # Deepest first, so that closing a folder does not lock us out of its contents.
    for row in reversed(plan):
        path = os.path.join(tree, row.path)
        os.chown(path, row.uid, row.gid)
        os.chmod(path, row.mode)   # after chown, which can clear mode bits


def snapshot(folder):
    """What is really on the disk, as plain rows. This is all the predictor sees."""
    tree = os.path.join(folder, "tree")
    rows = []

    def add(path):
        info = os.lstat(path)
        rows.append({"path": os.path.relpath(path, tree), "kind": KINDS[stat.S_IFMT(info.st_mode)],
                     "mode": stat.S_IMODE(info.st_mode), "uid": info.st_uid, "gid": info.st_gid})

    def stop(error):
        raise error   # os.walk hides errors unless told otherwise

    add(tree)
    for parent, folders, files in os.walk(tree, onerror=stop):
        for name in folders + files:
            add(os.path.join(parent, name))
    return sorted(rows, key=lambda row: row["path"])
