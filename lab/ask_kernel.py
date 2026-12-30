"""Ask Linux what a person may really do, by becoming them and trying.

This file knows nothing about PermGuard's answers and uses none of its rules.
It needs root for one reason only: to switch to another user in a child process.
"""
import errno
import json
import os

from lab.ids import LabError
from lab.make_tree import check_ours

REFUSED = (errno.EACCES, errno.EPERM)


def have_root():
    return os.geteuid() == 0


def become(who):
    """Turn this process into `who` for good, then prove there is no way back."""
    main_group = who.uid   # see lab/ids.py: same number as the user
    # Order matters. Once the user changes, we may no longer change groups.
    os.setgroups(sorted(who.gids - {main_group}))
    os.setresgid(main_group, main_group, main_group)
    os.setresuid(who.uid, who.uid, who.uid)
    groups = set(os.getgroups()) | {os.getgid()}
    if os.getresuid() != (who.uid,) * 3 or groups != who.gids:
        raise LabError(f"could not become {who.name}")
    try:
        os.setuid(0)
    except PermissionError:
        return
    raise LabError("could still turn back into root, so every answer would be wrong")


def allowed(action, *args):
    """Try something. Only a refusal means no; any other error is a broken test."""
    try:
        action(*args)
    except OSError as error:
        if error.errno in REFUSED:
            return False
        raise
    return True


def open_and_close(path, flags):
    # No O_CREAT and no O_TRUNC: opening for writing changes nothing.
    os.close(os.open(path, flags | os.O_NOFOLLOW))


def rename_and_back(path):
    """Renaming asks the kernel the same question as deleting, but can be undone."""
    other = os.path.join(os.path.dirname(path), ".renamed-by-lab")
    os.rename(path, other)
    try:
        os.rename(other, path)
    except OSError as error:
        raise RuntimeError(f"could not rename back: {error}") from error


def moved_name(number, folder):
    return os.path.join(folder, f".moved-by-lab-{number}")


def try_all(moves):
    """Try every action on every file. `moves` maps a file to a folder to move it to.

    Paths are relative to the current folder. A file that moves is left there:
    a sticky folder may let someone put a file in but not take it out again.
    """
    answers = {}
    for number, (path, folder) in enumerate(moves.items()):
        answers[path] = {
            "read": allowed(open_and_close, path, os.O_RDONLY),
            "write": allowed(open_and_close, path, os.O_WRONLY),
            # Asks the kernel about x for our real user. The file is never run.
            "run": os.access(path, os.X_OK),
            "delete": allowed(rename_and_back, path),
            "move": allowed(os.rename, path, moved_name(number, folder)),
        }
    return answers


def put_back(tree, moves, answers):
    for number, (path, folder) in enumerate(moves.items()):
        if answers[path]["move"]:
            os.rename(os.path.join(tree, moved_name(number, folder)), os.path.join(tree, path))


def child(tree, moves, who, pipe):
    """Runs in the child process and never returns."""
    try:
        # Enter while still root, so the private folders above do not matter.
        os.chdir(tree)
        become(who)
        message = {"answers": try_all(moves)}
    except BaseException as error:
        message = {"error": f"{type(error).__name__}: {error}"}
    try:
        with os.fdopen(pipe, "w") as out:
            json.dump(message, out)
    finally:
        os._exit(0)   # skip the parent's clean-up code, which this copy also has


def ask(folder, moves, who):
    """What may `who` do to each file in `moves`? The tree is left as it was."""
    if not have_root():
        raise LabError("Asking the kernel needs root, to switch to a test user.")
    check_ours(folder)
    tree = os.path.join(folder, "tree")
    reader, writer = os.pipe()
    pid = os.fork()
    if pid == 0:
        os.close(reader)
        child(tree, moves, who, writer)
    os.close(writer)
    with os.fdopen(reader) as source:
        text = source.read()
    os.waitpid(pid, 0)
    message = json.loads(text) if text else {"error": "the child stopped without an answer"}
    if "error" in message:
        raise LabError(f"as {who.name}: {message['error']}")
    put_back(tree, moves, message["answers"])
    return message["answers"]
