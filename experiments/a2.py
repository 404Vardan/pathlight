"""Experiment A2: do the rules find planted mistakes and leave harmless files alone?

    python3 -m experiments.a2
"""
import json
import os

from experiments.find_rules import run_find
from experiments.info import about_this_run
from lab.make_tree import lab_folder
from lab.plant import modes_of, plant, sheet
from pathlight.access import STRANGER
from pathlight.report import collect

RESULTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "a2")
ALERTS = ("Critical", "High", "Medium")   # Low means "safe now", so it is not an alert


def score(flagged, answers):
    bad = {path for path, (mistake, _) in answers.items() if mistake}
    fine = answers.keys() - bad
    found, false = flagged & bad, flagged & fine
    return {"found": len(found), "mistakes": len(bad), "fine": len(fine),
            "missed": sorted(bad - flagged), "false_alarms": sorted(false),
            "not_on_the_sheet": sorted(flagged - answers.keys()),
            "precision": len(found) / len(flagged) if flagged else None,
            "recall": len(found) / len(bad)}


def by_kind(flagged, answers):
    table = {}
    for path, (mistake, kind) in answers.items():
        row = table.setdefault(kind, {"mistake": mistake, "planted": 0, "flagged": 0})
        row["planted"] += 1
        row["flagged"] += path in flagged
    return table


def main():
    answers = sheet()
    with lab_folder() as folder:
        tree = plant(folder)
        before = modes_of(tree)
        data = collect(tree, STRANGER, assume_reachable=True)
        unchanged = before == modes_of(tree)
        findings = [{**{k: f[k] for k in ("rule", "level", "certainty", "sentence")},
                     "path": os.path.relpath(f["path"], tree)} for f in data["findings"]]
        find = {name: sorted(os.path.relpath(p, tree) for p in paths) for name, paths in run_find(tree).items()}
    flagged = {"pathlight": {f["path"] for f in findings if f["level"] in ALERTS},
               "find": {path for paths in find.values() for path in paths}}
    result = {"experiment": "A2", "run": about_this_run(), "nothing_changed_by_the_scan": unchanged,
              "methods": {m: {**score(paths, answers), "by_kind": by_kind(paths, answers)} for m, paths in flagged.items()},
              "marked_low": sorted({f["path"] for f in findings if f["level"] == "Low"}),
              "marked_acl": data["stats"]["acl"], "findings": findings, "find_commands": find}
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump(result, f, indent=1)
    for method, r in result["methods"].items():
        print(f"{method}: found {r['found']} of {r['mistakes']}, {len(r['false_alarms'])} false alarms on {r['fine']}")
        print("  missed:", r["missed"], "\n  false:", r["false_alarms"], "\n  other:", r["not_on_the_sheet"])
    print("low:", result["marked_low"], "\nunchanged:", unchanged)


if __name__ == "__main__":
    main()
