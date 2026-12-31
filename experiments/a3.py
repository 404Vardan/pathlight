"""Experiment A3: how many alerts on a real system, and what does the path check take away?

    python3 -m experiments.a3

Only counts are saved. File names from the home folder never leave this program.
"""
import json
import os
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from experiments.a2 import ALERTS
from experiments.find_rules import run_find
from experiments.info import about_this_run
from lab.plant import modes_of
from pathlight.access import STRANGER
from pathlight.report import collect

RESULTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "a3")
# name in the results: (folder, pretend that the folders above it and the folder itself are open)
PLACES = {"/etc": ("/etc", False), "/usr": ("/usr", False), "home": ("~", False), "home, if it were open": ("~", True)}


def look(name):
    folder, opened = PLACES[name]
    folder = os.path.realpath(os.path.expanduser(folder))
    before = None if name.startswith("home") else modes_of(folder)   # programs change files in home all the time
    data = collect_open(folder) if opened else collect(folder, STRANGER)
    findings = data["findings"]
    sure = [f for f in findings if f["certainty"] == "confirmed"]
    alerts = {f["path"] for f in sure if f["level"] in ALERTS}
    low = {f["path"] for f in sure if f["level"] == "Low"} - alerts
    result = {
        "stats": data["stats"], "access": data["access"],
        "alerts": len(alerts), "low": len(low), "not_sure": len(findings) - len(sure),
        "by_rule": dict(sorted(Counter(f["rule"] for f in sure).items())),
        "low_hides": dict(Counter(f["hides"] for f in sure if f["rule"] == "R8")),
        "changed_by_the_scan": None if before is None else before != modes_of(folder),
    }
    if not opened:
        find = run_find(folder)
        flagged = set().union(*find.values())
        result["find"] = {"alerts": len(flagged), "by_command": {k: len(v) for k, v in find.items()},
                          "also_pathlight_alert": len(flagged & alerts), "pathlight_says_low": len(flagged & low),
                          "pathlight_says_fine": len(flagged - alerts - low),
                          "only_pathlight": len(alerts - flagged)}
    if folder in ("/etc", "/usr"):   # public system files, so the names may be shown
        result["alert_list"] = [{k: f[k] for k in ("rule", "level", "path", "sentence")} for f in sure if f["path"] in alerts]
        result["find_only"] = sorted(flagged - alerts)[:60]
    return name, result


def collect_open(folder):
    """The home folder judged as if its own mode were 755, as many systems have it. Nothing is changed."""
    from dataclasses import replace
    from unittest import mock
    from pathlight import report, scan

    def opened(*arguments):
        for item in scan.scan(*arguments):
            open_home = tuple(replace(f, mode=f.mode | 0o055) if i == 0 else f for i, f in enumerate(item.folders))
            entry = item.entry if item.folders else replace(item.entry, mode=item.entry.mode | 0o055)
            yield replace(item, folders=open_home, entry=entry)
    with mock.patch.object(report, "scan", opened):
        return collect(folder, STRANGER, assume_reachable=True)


def main():
    with ProcessPoolExecutor(4) as pool:
        places = dict(pool.map(look, PLACES))
    result = {"experiment": "A3", "run": about_this_run(), "places": places}
    os.makedirs(RESULTS, exist_ok=True)
    text = json.dumps(result, indent=1)
    if re.search(re.escape(os.path.expanduser("~")), text):
        raise SystemExit("A path from the home folder is in the result. Nothing was saved.")
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        f.write(text)
    print(text[:9000])


if __name__ == "__main__":
    main()
