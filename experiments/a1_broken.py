"""Can experiment A1 fail? Break one rule at a time and see whether it notices.

    python3 -m experiments.a1_broken

Needs no sudo: the kernel's answers were saved by A1, and the same seed always
gives the same folders. The rules are broken only in memory, never in the files.
"""
import csv
import gzip
import json
import os
from unittest import mock

from experiments import a1
from lab.ids import IDS
from lab.make_tree import random_plan
from pathlight import access


def any_class(entry, who, bit):
    """Wrong: takes the best of all matching classes, not only the first."""
    if who.uid == 0:
        return True
    bits = entry.mode
    if who.uid == entry.uid:
        bits |= entry.mode >> 6
    if entry.gid in who.gids:
        bits |= entry.mode >> 3
    return bits & bit != 0


def no_sticky(folder, target, who):
    """Wrong: forgets the sticky bit."""
    return access.allows(folder, who, access.W) and access.allows(folder, who, access.X)


def no_path(folders, who):
    """Wrong: never lets a folder block anything."""
    return None


def no_folder_owner(folder, target, who):
    """Wrong: forgets that the owner of a sticky folder may delete anything in it."""
    may = no_sticky(folder, target, who)
    return may and (not folder.mode & access.STICKY or who.uid in (0, target.uid))


def group_first(entry, who, bit):
    """Wrong: looks at the group before the owner."""
    shift = 3 if entry.gid in who.gids else 6 if who.uid == entry.uid else 0
    return entry.mode >> shift & bit != 0


# The first three say yes too often. The last two say no too often, which is
# worse in an auditor: it would overlook real access.
BREAKS = {
    "first class": ("allows", any_class),
    "sticky": ("may_remove", no_sticky),
    "path": ("first_block", no_path),
    "sticky folder owner": ("may_remove", no_folder_owner),
    "group before owner": ("allows", group_first),
}


def broken(rule):
    """While this is active, Pathlight uses the wrong version of one rule."""
    name, wrong = BREAKS[rule]
    return mock.patch.object(access, name, wrong)


def from_letters(text):
    return {action: letter != "-" for action, letter in zip(a1.ACTIONS, text)}


def kernel_answers():
    """{seed: {person: {path: answers}}} from the results saved by A1."""
    found = {}
    with gzip.open(os.path.join(a1.RESULTS, "raw.csv.gz"), "rt", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            people = found.setdefault(int(row["seed"]), {name: {} for name in IDS})
            people[row["person"]][row["path"]] = from_letters(row["kernel"])
    return found


def question_for(seed, files):
    plan = random_plan(seed, files)
    return {
        "rows": [{"path": r.path, "kind": r.kind, "mode": r.mode, "uid": r.uid, "gid": r.gid} for r in plan],
        "moves": {r.path: r.move_to for r in plan if r.kind == "file"}}


def count_wrong(kernel):
    """False alarms and missed answers for every action, over all seeds and people."""
    totals = {action: {} for action in a1.ACTIONS}
    for seed, people in kernel.items():
        said = a1.predict(question_for(seed, len(people["stranger"])))["pathlight"]
        for name in IDS:
            for action in a1.ACTIONS:
                a1.add(totals[action], a1.tally(people[name], said[name], action))
    return {action: {"false_alarms": c["false_alarms"], "missed": c["missed"]} for action, c in totals.items()}


def main():
    kernel = kernel_answers()
    results = {"nothing broken": count_wrong(kernel)}
    for rule in BREAKS:
        with broken(rule):
            results[rule] = count_wrong(kernel)
    with open(os.path.join(a1.RESULTS, "broken.json"), "w") as f:
        json.dump(results, f, indent=2)
    print(f"{'rule broken':<21}{'false alarms':>13}{'missed':>8}   wrong answers by action")
    for rule, actions in results.items():
        alarms = sum(c["false_alarms"] for c in actions.values())
        missed = sum(c["missed"] for c in actions.values())
        detail = ", ".join(f"{a} {c['false_alarms'] + c['missed']}" for a, c in actions.items())
        print(f"{rule:<21}{alarms:>13}{missed:>8}   {detail}")


if __name__ == "__main__":
    main()
