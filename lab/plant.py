"""The answer sheet for experiment A2: 40 planted mistakes and 40 look-alikes that are fine.

Written and committed before Pathlight was run on it, and not changed afterwards. The people who wrote
the rules also wrote this sheet, so A2 shows how the rules behave. It is not an independent test.

Everything belongs to the person who runs it, so no root is needed. That also means that files
without an owner (rule R6) cannot be planted. All files are empty.
"""
import os
import stat

from lab.demo_tree import set_acl
from lab.make_tree import check_ours

# kind of problem: (path, mode). A path that ends in / is a folder.
MISTAKES = {
    "file others can change": (
        ("work/notes.txt", 0o666), ("work/deploy.sh", 0o666), ("work/run-all", 0o777), ("work/site.conf", 0o646),
        ("work/inbox.csv", 0o662), ("work/tools/build.py", 0o757), ("work/hall/list.txt", 0o666),
        ("work/plan 2026.txt", 0o666)),
    "folder others can change": (
        ("shared/", 0o777), ("uploads/", 0o757), ("dropzone/", 0o773), ("exports/", 0o777), ("web/cache/", 0o777)),
    "file others can replace": (
        ("shared/report.txt", 0o600), ("shared/start.sh", 0o755), ("uploads/list.csv", 0o640),
        ("dropzone/form.txt", 0o644), ("exports/totals.csv", 0o644), ("web/cache/index.html", 0o644),
        ("exports/2026/january.csv", 0o644)),   # through the folder above its own folder
    "unusual special program": (
        ("bin/helper", 0o4755), ("bin/report-tool", 0o2755), ("bin/quiet", 0o4711), ("bin/open-helper", 0o4777),
        ("bin/passwd", 0o4755)),                # a trusted name in the wrong place
    "secret others can read": (
        ("app/.env", 0o644), ("app/server.key", 0o644), ("app/db-backup.sql", 0o644), ("app/vault.kdbx", 0o604),
        ("app/.pgpass", 0o644), ("app/id_ed25519", 0o644),
        ("app/passwords.txt", 0o644), ("app/credentials.json", 0o644), ("app/wp-config.php", 0o644)),
    "SSH wider than allowed": (
        ("ana/.ssh/", 0o775), ("ben/.ssh/authorized_keys", 0o664), ("ben/.ssh/id_rsa", 0o640),
        ("ben/.ssh/config", 0o664)),
    "access given by an ACL": (("team/payroll.csv", 0o640), ("team/contracts.txt", 0o640)),
}
FINE = {
    "shielded by a private folder": (
        ("private/diary.txt", 0o666), ("private/backup.sh", 0o777), ("private/.env", 0o644), ("private/work/", 0o777),
        ("private/work/draft.txt", 0o600), ("private/server.key", 0o644), ("private/old.sql", 0o666),
        ("closed/data.csv", 0o666), ("closed/import/", 0o777), ("closed/id_rsa.bak", 0o644)),
    "sticky folder": (("drop-box/", 0o1777), ("drop-box/mine.txt", 0o600), ("drop-box/yours.txt", 0o644)),
    "link": (("links/latest", "../docs/readme.txt"), ("links/readme", "../docs/readme.txt"),
             ("links/.env", "../docs/readme.txt"), ("links/docs", "../docs")),
    "pipe": (("run/queue", "pipe"), ("run/events", "pipe")),
    "public by design": (
        ("docs/readme.txt", 0o644), ("docs/logo.svg", 0o644), ("docs/start", 0o755), ("docs/install.sh", 0o755),
        ("docs/images/", 0o755), ("docs/.env.example", 0o644), ("cara/.ssh/id_rsa.pub", 0o644),
        ("cara/.ssh/known_hosts", 0o644), ("cara/.ssh/", 0o755), ("cara/.ssh/id_rsa", 0o600)),
    "shared with a group only": (
        ("group/minutes.txt", 0o664), ("group/files/", 0o775), ("group/files/agenda.txt", 0o664),
        ("group/budget.csv", 0o660)),
    "special bit with no effect": (("docs/old-tool", 0o4644), ("group/box/", 0o2775)),
    "harmless name that looks private": (
        ("talks/lecture.key", 0o644), ("talks/public-cert.pem", 0o644), ("talks/recipes.bak", 0o644)),
    "normal, with an ACL": (("team/agenda.txt", 0o640), ("team/rooms.txt", 0o640)),
}
WITH_ACL = ("team/payroll.csv", "team/contracts.txt", "team/agenda.txt", "team/rooms.txt")
# Folders that only hold the others. Everything not listed here or above gets 755.
HOLDERS = {"private": 0o700, "closed": 0o750, "work/hall": 0o711}


def sheet():
    """{path: (is it a mistake, kind of problem)}"""
    return {path.rstrip("/"): (bad, kind) for bad, group in ((True, MISTAKES), (False, FINE))
            for kind, rows in group.items() for path, _ in rows}


def plant(folder):
    """Build the tree inside a folder made by lab_folder(). Returns its path."""
    check_ours(folder)
    tree = os.path.join(folder, "tree")
    os.mkdir(tree)
    modes = {".": 0o755}
    for path, what in (row for group in (MISTAKES, FINE) for rows in group.values() for row in rows):
        parts = path.rstrip("/").split("/")
        for depth in range(1, len(parts)):
            holder = "/".join(parts[:depth])
            modes.setdefault(holder, HOLDERS.get(holder, 0o755))
            os.makedirs(os.path.join(tree, holder), exist_ok=True)
        place = os.path.join(tree, path.rstrip("/"))
        if path.endswith("/"):
            os.makedirs(place, exist_ok=True)
        elif what == "pipe":
            os.mkfifo(place)
        elif isinstance(what, str):
            os.symlink(what, place)
        else:
            with open(place, "x"):
                pass
        if what == "pipe":
            modes[path] = 0o666
        elif isinstance(what, int):
            modes[path.rstrip("/")] = what
    # Deepest first, so that closing a folder does not lock us out of its contents.
    for path in sorted(modes, key=lambda p: -p.count("/") if p != "." else 1):
        os.chmod(os.path.join(tree, path), modes[path])
    for path in WITH_ACL:
        set_acl(os.path.join(tree, path))
    return tree


def modes_of(tree):
    """{path: (mode, owner, group, change time)}. The change time moves if anyone runs chmod."""
    found = {}
    for parent, folders, files in os.walk(tree):
        for path in [parent, *(os.path.join(parent, name) for name in folders + files)]:
            try:
                info = os.lstat(path)
            except OSError:
                continue
            found[path] = (stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid, info.st_ctime_ns)
    return found
