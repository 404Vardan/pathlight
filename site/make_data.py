"""Write data.js and example.html for the website, using Pathlight and the saved results.

    python3 site/make_data.py

The page holds no permission logic. Every answer it can show is worked out here,
so the website can never disagree with the tool.
"""
import itertools
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from lab import demo_tree  # noqa: E402
from pathlight import report  # noqa: E402
from pathlight.access import R, STICKY, W, Entry, allows, check_access, member_of, owner_of, STRANGER  # noqa: E402

FIRST = (0o755, 0o750, 0o700)
SECOND = (0o755, 0o750, 0o700, 0o711, 0o770, 0o777, 0o1777)
FILE = (0o644, 0o600, 0o640, 0o666, 0o604)
PEOPLE = ("stranger", "member", "owner")
CLASS = {"stranger": "others", "member": "the group", "owner": "the owner"}
WORDS = {"stranger": "a stranger", "member": "a group member", "owner": "the owner"}
DIGIT = {"owner": 6, "member": 3, "stranger": 0}


def digit(mode, person):
    return mode >> DIGIT[person] & 7


def judge(person, first, second, file):
    """One situation: which door stops them, what they can do, and why."""
    folders = (Entry("shared", "dir", first, 1000, 1000), Entry("team", "dir", second, 1000, 1000))
    target = Entry("notes.txt", "file", file, 1000, 1000)
    who = {"stranger": STRANGER, "member": member_of(target), "owner": owner_of(target)}[person]
    access = check_access(folders, target, who)
    return {
        "stop": access.blocked_by,
        "can": [access.can_read, access.can_write, access.can_delete],
        "alone": [allows(target, who, R), allows(target, who, W)],   # what a check of the file alone says
        "why": why(person, folders, target, access),
    }


def why(person, folders, target, access):
    if access.blocked_by is not None:
        folder = folders[access.blocked_by]
        return [f"The folder \"{folder.name}\" gives {CLASS[person]} {digit(folder.mode, person)}, which has no x. "
                f"So {WORDS[person]} cannot go in, whatever the file says."]
    number = digit(target.mode, person)
    reasons = [f"Every folder lets {WORDS[person]} through. At the file, only the digit for {CLASS[person]} counts: {number}."]
    folder = folders[-1]
    if access.can_delete:
        extra = " The sticky bit does not stop the file's own owner." if folder.mode & STICKY else ""
        reasons.append(f"Deleting is decided by the folder. \"{folder.name}\" lets {WORDS[person]} write, "
                       f"so the file can be deleted or replaced.{extra}")
    elif folder.mode & STICKY:
        reasons.append(f"\"{folder.name}\" is open to all, but its sticky bit (the 1 in front) "
                       "lets people delete only their own files.")
    else:
        reasons.append(f"Deleting is decided by the folder, and \"{folder.name}\" does not let {WORDS[person]} write.")
    return reasons


def every_situation():
    table = {}
    for person, first, second, file in itertools.product(PEOPLE, FIRST, SECOND, FILE):
        table[f"{person} {first:o} {second:o} {file:o}"] = judge(person, first, second, file)
    return table


def read_result(name):
    with open(os.path.join(ROOT, "results", "a1", name), encoding="utf-8") as f:
        return json.load(f)


def add_up(rows, key):
    return sum(rows[action][key] for action in ("read", "write", "run"))


def measured():
    """Numbers for the page, straight from the saved results of experiment A1."""
    summary, broken = read_result("summary.json"), read_result("broken.json")
    alone = summary["totals"]["mode_only"]["stranger"]
    # The saved file still uses the tool's old name.
    ours = summary["totals"]["permguard"]
    return {
        "files": summary["files"],
        "folders": summary["seeds"],
        "answers": sum(row["checked"] for person in ours.values() for row in person.values()),
        "wrong": sum(row["false_alarms"] + row["missed"] for person in ours.values() for row in person.values()),
        "alone_yes": add_up(alone, "said_yes"),
        "really_yes": add_up(alone, "said_yes") - add_up(alone, "false_alarms"),
        "broken": {name: sum(row["false_alarms"] + row["missed"] for row in actions.values())
                   for name, actions in broken.items()},
    }


def example_report():
    """A real report on the demo folder. Only the name of our own home folder is changed."""
    data = report.collect(demo_tree.make(), report.choose_person("stranger"), assume_reachable=True)
    return report.as_html(data).replace(demo_tree.place(), "/home/riya/demo")


def main():
    data = {"options": {"first": [f"{m:o}" for m in FIRST], "second": [f"{m:o}" for m in SECOND],
                        "file": [f"{m:o}" for m in FILE]},
            "situations": every_situation(), "measured": measured()}
    path = os.path.join(ROOT, "site", "data.js")
    with open(path, "w", encoding="utf-8") as f:
        f.write("// Made by site/make_data.py. Do not edit by hand.\nexport default " + json.dumps(data) + ";\n")
    with open(os.path.join(ROOT, "site", "example.html"), "w", encoding="utf-8") as f:
        f.write(example_report())
    print(f"Wrote {len(data['situations'])} situations and the measured numbers.")


if __name__ == "__main__":
    main()
