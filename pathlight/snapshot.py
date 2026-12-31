"""Everything the app needs to draw one scan: the tree, the people and the findings.

The tree is sent as short rows, because a folder can hold thousands of files.
"""
import grp
import os
import pwd
from dataclasses import asdict

from pathlight.access import STRANGER, Identity
from pathlight.explain import explain, show
from pathlight.rules import check
from pathlight.scan import Stats, scan

MOST_ITEMS = 40_000
MOST_PEOPLE = 14
KINDS = ("dir", "file", "link", "other")
NO_LOGIN = ("nologin", "false", "sync")
LEVELS = ("Critical", "High", "Medium", "Low")


class CachedSystem:
    """dpkg is slow, and its answer is the same whoever we ask for."""

    def __init__(self, system):
        self.system, self.known = system, {}

    def __getattr__(self, name):
        return getattr(self.system, name)

    def packaged(self, paths):
        key = tuple(paths)
        if key not in self.known:
            self.known[key] = self.system.packaged(paths)
        return self.known[key]


def person_row(who, home="", text=""):
    return {"name": who.name, "uid": who.uid, "gids": sorted(who.gids), "home": home, "text": text}


def people_here(uids):
    """A stranger, everyone who can log in, root, and accounts that own something in the scan."""
    rows, seen = [person_row(STRANGER, text="Any account with no special rights")], set()
    accounts = sorted(pwd.getpwall(), key=lambda a: (a.pw_uid == 0, a.pw_uid < 1000, a.pw_uid))
    for a in accounts:
        logs_in = 1000 <= a.pw_uid < 65534 and not a.pw_shell.endswith(NO_LOGIN)
        if a.pw_uid in seen or not (logs_in or a.pw_uid == 0 or a.pw_uid in uids):
            continue
        seen.add(a.pw_uid)
        text = "Can do nearly everything" if a.pw_uid == 0 else "Can log in" if logs_in else "Runs a service"
        who = Identity(a.pw_name, a.pw_uid, frozenset(os.getgrouplist(a.pw_name, a.pw_gid)))
        rows.append(person_row(who, a.pw_dir, text))
    if len(rows) > MOST_PEOPLE:   # always keep root
        rows = [r for r in rows if r["uid"] != 0][:MOST_PEOPLE - 1] + [r for r in rows if r["uid"] == 0]
    return rows


def names_of(numbers, look_up):
    found = {}
    for number in sorted(numbers):
        try:
            found[number] = look_up(number)[0]
        except (KeyError, OverflowError):
            pass   # R6 reports owners that no longer exist
    return found


class Snapshot:
    """One finished scan, kept in memory so that findings can be worked out per person."""

    def __init__(self, items, stats, people, system, users, groups, stopped=False):
        self.items, self.stats, self.people = items, stats, people
        self.system, self.users, self.groups = CachedSystem(system), users, groups
        self.stopped, self.done = stopped, {}
        self.rows, self.place = self.number_the_tree()

    def number_the_tree(self):
        """Row: parent's number, name, kind, mode, owner, group, has ACL. Parents come first."""
        rows, place, path = [], {}, ""
        for folder in self.items[0].folders:
            path = "/" if folder.name == "/" else os.path.join(path, folder.name)
            place[path] = len(rows)
            rows.append(self.row(len(rows) - 1, folder))
        for item in self.items:
            parent = place.get(os.path.dirname(item.path), -1) if item.path != "/" else -1
            place[item.path] = len(rows)
            rows.append(self.row(parent, item.entry))
        return rows, place

    @staticmethod
    def row(parent, e):
        return [parent, show(e.name), KINDS.index(e.kind), e.mode, e.uid, e.gid, int(e.has_acl)]

    def data(self):
        start = self.items[0]
        return {"scanned": show(start.path), "start": len(start.folders), "nodes": self.rows,
                "people": self.people, "users": self.users, "groups": self.groups,
                "stats": asdict(self.stats), "stopped": self.stopped}

    def findings(self, number):
        """Findings for one of the people. `node` and `change_node` point into the tree."""
        if number not in self.done:
            row = self.people[number]
            who = Identity(row["name"], row["uid"], frozenset(row["gids"]))
            found = [self.finding_row(explain(f, item))
                     for item in self.items for f in check(item, who, self.system)]
            self.done[number] = sorted(found, key=lambda f: (LEVELS.index(f["level"]), f["node"], f["rule"]))
        return self.done[number]

    def finding_row(self, f):
        return {"rule": f.rule, "level": f.level, "node": self.place[f.path],
                "change": f.change, "change_node": self.place.get(f.change_path, -1),
                "sentence": f.sentence, "fix": f.fix, "other_fix": f.other_fix, "warning": f.warning,
                "reason": show(f.reason)}


def take(start, system, most=MOST_ITEMS):
    """Scan a real folder. A very big one is cut short, and the result says so."""
    stats, items, stopped = Stats(), [], False
    for item in scan(start, stats):
        if len(items) == most:
            stopped = True
            break
        items.append(item)
    entries = [i.entry for i in items] + list(items[0].folders)
    uids, gids = {e.uid for e in entries}, {e.gid for e in entries}
    return Snapshot(items, stats, people_here(uids), system, names_of(uids, pwd.getpwuid),
                    names_of(gids, grp.getgrgid), stopped)
