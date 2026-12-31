"""Experiment A5: do the suggested fixes work, and can the owner still use the files?

    python3 -m experiments.a5

The A2 folder is built again and this script, not Pathlight, types the commands that Pathlight printed.
Round "fix" uses the first command. Round "keep sharing" uses the +t command where there is one.
"""
import json
import os
import re
import subprocess

from experiments.a2 import ALERTS
from experiments.info import about_this_run
from lab.make_tree import LabError, lab_folder
from lab.plant import plant
from pathlight.access import STRANGER
from pathlight.report import collect

RESULTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "a5")


def alerts(tree):
    found = collect(tree, STRANGER, assume_reachable=True)["findings"]
    return {(f["rule"], os.path.relpath(f["path"], tree)): f for f in found if f["level"] in ALERTS}


def owner_can(tree):
    """What we, the owner, may do with each file and folder. The kernel answers, not Pathlight."""
    can = {}
    for parent, folders, files in os.walk(tree):
        for name in folders + files:
            path = os.path.join(parent, name)
            if not os.path.islink(path):
                can[os.path.relpath(path, tree)] = [os.access(path, bit) for bit in (os.R_OK, os.W_OK, os.X_OK)]
    return can


def type_command(command, tree):
    if not re.match(r"chmod [a-z]*[-+][rwxst]+ -- ", command) or tree not in command:
        raise LabError(f"This is not a fix we expected: {command}")
    subprocess.run(["bash", "-c", command], check=True)


def one_round(which):
    with lab_folder() as folder:
        tree = plant(folder)
        before, could = alerts(tree), owner_can(tree)
        commands = {f[which] or f["fix"] for f in before.values()}
        for command in sorted(commands):
            type_command(command, tree)
        after, can = alerts(tree), owner_can(tree)
    return {"alerts_before": len(before), "commands": len(commands),
            "gone": len(before.keys() - after.keys()), "still_there": sorted(map(list, before.keys() & after.keys())),
            "new": sorted(map(list, after.keys() - before.keys())),
            "owner_paths": len(could), "owner_lost": sorted(p for p in could if can.get(p) != could[p])}


def main():
    result = {"experiment": "A5", "run": about_this_run(),
              "fix": one_round("fix"), "keep sharing": one_round("other_fix")}
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump(result, f, indent=1)
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
