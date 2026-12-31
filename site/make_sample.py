"""Write sample.js: an invented company computer, judged by the real Pathlight rules.

    python3 site/make_sample.py

The computer does not exist. Its files, people and modes are made up here, once,
and every finding about them comes from pathlight/. It also writes the answers that
tests/engine.test.mjs uses to check that the browser gives the same ones.
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pathlight.access import Entry, Identity, check_access  # noqa: E402
from pathlight.scan import Item, Stats  # noqa: E402
from pathlight.snapshot import KINDS, Snapshot  # noqa: E402

USERS = {0: "root", 33: "www-data", 1000: "riya", 1001: "arjun", 1002: "meera", 1003: "kabir"}
GROUPS = {0: "root", 33: "www-data", 42: "shadow", 1000: "riya", 1001: "arjun", 1002: "meera", 1003: "kabir",
          1100: "dev", 1101: "ops", 1102: "design"}
PEOPLE = (
    ("stranger", -1, (), "", "Any account with no special rights"),
    ("www-data", 33, (33,), "/var/www", "Runs the web server"),
    ("kabir", 1003, (1003, 1100), "/home/kabir", "Intern"),
    ("meera", 1002, (1002, 1102), "/home/meera", "Designer"),
    ("arjun", 1001, (1001, 1100, 1101), "/home/arjun", "Developer, runs the backups"),
    ("riya", 1000, (1000, 1100, 1101), "/home/riya", "Founder"),
    ("root", 0, (0,), "/root", "Can do nearly everything"),
)
WORDS = ("cart checkout invoice search login profile orders refund stock banner footer header price label ship "
         "parcel review coupon tax email report chart queue cache session").split()


class SampleSystem:
    """The answers a real machine would give about its packages, users and groups."""
    has_dpkg = staticmethod(lambda: True)
    packaged = staticmethod(lambda paths: {p for p in paths if p.startswith("/usr/bin/")})
    owner_exists = staticmethod(lambda uid: uid in USERS)
    group_exists = staticmethod(lambda gid: gid in GROUPS)
    group_name = staticmethod(lambda gid: GROUPS.get(gid, str(gid)))
    path_folders = staticmethod(lambda: {"/usr/bin", "/usr/local/bin"})

    @staticmethod
    def group_size(gid):
        return sum(gid in gids for _, _, gids, _, _ in PEOPLE)


class Tree:
    def __init__(self):
        self.found = {"/": Entry("/", "dir", 0o755, 0, 0)}

    def add(self, path, mode, uid=0, gid=None, kind="file", acl=False):
        parent = os.path.dirname(path)
        assert self.found[parent].kind == "dir" and path not in self.found, path
        self.found[path] = Entry(os.path.basename(path), kind, mode, uid, uid if gid is None else gid, acl)

    def folder(self, path, mode=0o755, uid=0, gid=None):
        self.add(path, mode, uid, gid, "dir")

    def many(self, folder, names, mode=0o644, uid=0, gid=None):
        for name in names:
            self.add(f"{folder}/{name}", mode, uid, gid)

    def items(self):
        """In scan order: every folder before what is inside it."""
        for path, entry in self.found.items():
            folders, above = [], path
            while above != "/":
                above = os.path.dirname(above)
                folders.insert(0, self.found[above])
            yield Item(path, tuple(folders), entry)


def names(pattern, count, start=1):
    """cart-1.js, checkout-2.js and so on."""
    return [pattern.format(w=WORDS[i % len(WORDS)], n=i + start) for i in range(count)]


def computer():
    t = Tree()
    for path in ("/etc", "/home", "/opt", "/srv", "/usr", "/var", "/usr/bin", "/usr/local", "/usr/local/bin"):
        t.folder(path)
    t.folder("/tmp", 0o1777)

    t.many("/etc", ("fstab", "hosts", "hostname", "passwd", "group", "profile", "bash.bashrc", "crontab", "resolv.conf"))
    t.many("/etc", ("shadow", "gshadow"), 0o640, 0, 42)
    t.many("/etc", names("{w}.conf", 24))
    t.folder("/etc/ssl")
    t.folder("/etc/ssl/private", 0o710)
    t.many("/etc/ssl/private", ("shop.key", "mail.key"), 0o600)
    t.folder("/etc/cron.daily")
    t.many("/etc/cron.daily", ("logrotate", "man-db", "dpkg"), 0o755)
    t.add("/etc/cron.daily/backup", 0o775, 0, 1101)          # ops can edit a job that root runs
    t.folder("/etc/nginx")
    t.many("/etc/nginx", names("{w}.conf", 14))

    t.many("/usr/bin", names("{w}-tool{n}", 150), 0o755)
    t.many("/usr/bin", ("sudo", "passwd", "su", "mount"), 0o4755)
    t.many("/usr/local/bin", ("deploy", "restart-shop", "sync-stock"), 0o755)
    t.add("/usr/local/bin/print-labels", 0o4755)             # SUID, and no package put it there
    t.folder("/opt/printer")
    t.many("/opt/printer", names("driver-{n}.bin", 22), 0o644, 1207, 0)   # its owner was deleted

    for name, uid, mode in (("riya", 1000, 0o750), ("arjun", 1001, 0o777), ("meera", 1002, 0o755),
                            ("kabir", 1003, 0o750)):
        home = f"/home/{name}"
        t.folder(home, mode, uid)                            # arjun once ran chmod 777 to fix an error
        t.many(home, (".bashrc", ".profile"), 0o644, uid)
        t.folder(f"{home}/.ssh", 0o700, uid)
        t.many(f"{home}/.ssh", ("id_ed25519", "authorized_keys"), 0o600, uid)
    t.folder("/home/riya/company", 0o700, 1000)
    t.many("/home/riya/company", names("{w}-plan-{n}.pdf", 46), 0o666, 1000)   # risky, but shielded
    t.folder("/home/riya/notes", 0o755, 1000)
    t.many("/home/riya/notes", names("{w}-{n}.md", 60), 0o644, 1000)
    t.folder("/home/arjun/code", 0o755, 1001)
    for part, count in (("api", 90), ("worker", 54), ("old", 38)):
        t.folder(f"/home/arjun/code/{part}", 0o755, 1001)
        t.many(f"/home/arjun/code/{part}", names("{w}_{n}.py", count), 0o644, 1001)
    t.add("/home/arjun/todo.txt", 0o600, 1001)
    t.folder("/home/meera/artwork", 0o775, 1002, 1102)
    t.many("/home/meera/artwork", names("{w}-{n}.svg", 130), 0o664, 1002, 1102)
    t.folder("/home/meera/private", 0o700, 1002)
    t.many("/home/meera/private", names("{w}-{n}.txt", 24), 0o644, 1002)
    t.folder("/home/kabir/practice", 0o755, 1003)
    t.many("/home/kabir/practice", names("day-{n}.sh", 40), 0o755, 1003)

    t.folder("/srv/shop", 0o775, 1000, 1100)
    t.add("/srv/shop/.env", 0o644, 1000, 1100)               # passwords that everyone can read
    t.add("/srv/shop/start.sh", 0o777, 1000, 1100)           # anyone can edit the program
    t.many("/srv/shop", ("package.json", "README.md", "server.js"), 0o664, 1000, 1100)
    for part, count in (("pages", 120), ("styles", 48), ("images", 170), ("tests", 72)):
        t.folder(f"/srv/shop/{part}", 0o775, 1000, 1100)
        end = {"pages": "html", "styles": "css", "images": "webp", "tests": "js"}[part]
        t.many(f"/srv/shop/{part}", names("{w}-{n}." + end, count), 0o664, 1000, 1100)
    t.folder("/srv/shop/uploads", 0o777, 33, 33)             # open to all, with no sticky bit
    t.many("/srv/shop/uploads", names("photo-{n}.jpg", 96), 0o644, 33)
    t.folder("/srv/backups", 0o750, 0, 1101)
    t.many("/srv/backups", names("shop-day-{n}.backup", 42), 0o644, 0, 1101)
    t.add("/srv/shared-calendar.ics", 0o660, 1000, 1100, acl=True)

    t.folder("/var/www", 0o755, 33)
    t.many("/var/www", names("{w}-{n}.html", 64), 0o644, 33)
    t.folder("/var/log")
    t.many("/var/log", names("{w}.log.{n}", 56), 0o640, 0, 1101)
    t.many("/tmp", names("session-{n}", 26), 0o600, 33)
    return t


def sample():
    items = list(computer().items())
    stats = Stats(files=sum(i.entry.kind == "file" for i in items),
                  folders=sum(i.entry.kind == "dir" for i in items), acl=sum(i.entry.has_acl for i in items))
    people = [{"name": n, "uid": u, "gids": list(g), "home": h, "text": t} for n, u, g, h, t in PEOPLE]
    return Snapshot(items, stats, people, SampleSystem, USERS, GROUPS)


def answer_code(a):
    """One number for one answer, the same in engine.js."""
    return (a.can_read | a.can_write << 1 | a.can_delete << 2 | a.can_run << 3 | a.reachable << 4
            | bool(a.unsure) << 5)


def answers(snapshot):
    who = [Identity(p["name"], p["uid"], frozenset(p["gids"])) for p in snapshot.people]
    return [[answer_code(check_access(i.folders, i.entry, w)) for i in snapshot.items] for w in who]


def random_computer(seed, count=600):
    """Strange modes, owners, ACLs and links that the sample does not have."""
    rnd, t, folders = random.Random(seed), Tree(), ["/"]
    for n in range(count):
        parent = rnd.choice(folders)
        path = f"{parent.rstrip('/')}/{n}"
        kind = rnd.choices(KINDS, (4, 10, 1, 1))[0]
        mode = rnd.choice((rnd.randrange(0o10000), 0o755, 0o711, 0o777, 0o1777))
        t.add(path, mode, rnd.choice(tuple(USERS)), rnd.choice(tuple(GROUPS)), kind, rnd.random() < 0.02)
        if kind == "dir":
            folders.append(path)
    people = sample().people
    return Snapshot(list(t.items()), Stats(), people, SampleSystem, USERS, GROUPS)


def module(data):
    return ("// Written by site/make_sample.py. This computer is invented. Do not edit by hand.\n"
            "export default " + json.dumps(data, separators=(",", ":")) + ";\n")


def test_cases():
    cases = []
    for snapshot in [sample()] + [random_computer(seed) for seed in range(8)]:
        cases.append({"nodes": snapshot.rows, "people": snapshot.people, "answers": answers(snapshot)})
    return json.dumps(cases, separators=(",", ":")) + "\n"


def warnings(s, found):
    """How many warnings a stranger causes, and how many causes the app groups them into."""
    def place(f):
        return f["change_node"] if f["rule"] == "R3" else f["node"] if f["rule"] in ("R2", "R4") else s.rows[f["node"]][0]
    return {"many": len(found), "causes": len({(f["level"], f["rule"], place(f), f["change"]) for f in found})}


def main():
    s = sample()
    findings = [s.findings(n) for n in range(len(s.people))]
    for name, text in (("site/sample.js", module({**s.data(), "warnings": warnings(s, findings[0])})), ("site/sample_findings.js", module(findings)),
                       ("tests/engine_cases.json", test_cases())):
        with open(os.path.join(ROOT, name), "w", encoding="utf-8") as f:
            f.write(text)
    print(f"{s.stats.files} files, {s.stats.folders} folders.",
          {p["name"]: len(f) for p, f in zip(s.people, findings)})


if __name__ == "__main__":
    main()
