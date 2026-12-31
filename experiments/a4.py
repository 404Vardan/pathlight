"""Experiment A4: how long does a scan take?

    python3 -m experiments.a4

Each size is scanned 5 times by a new process. The folder has just been made, so Linux still has it in
memory: these are times for a warm cache. The first run is kept apart in the results.
"""
import csv
import json
import os
import random
import statistics
import subprocess
import sys
import time

from experiments.find_rules import run_find
from experiments.info import about_this_run
from lab.make_tree import EVERYDAY_FOLDERS, check_ours, lab_folder

RESULTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results", "a4")
SIZES = (1000, 10000, 100000)
RUNS = 5
FILE_MODES = (0o644, 0o644, 0o644, 0o600, 0o640, 0o755, 0o664, 0o666)
CHILD = ("import resource, time; from pathlight.access import STRANGER; from pathlight.report import collect; import sys;"
         "a = time.perf_counter(); d = collect(sys.argv[1], STRANGER, True); b = time.perf_counter();"
         "print(b - a, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, d['stats']['files'], len(d['findings']))")


def grow(folder, files):
    check_ours(folder)
    rng = random.Random(files)
    tree = os.path.join(folder, "tree")
    os.mkdir(tree)
    folders = [tree]
    for number in range(files // 10):
        folders.append(os.path.join(rng.choice(folders), f"d{number}"))
        os.mkdir(folders[-1])
    for number in range(files):
        path = os.path.join(rng.choice(folders), f"f{number}")
        os.close(os.open(path, os.O_CREAT | os.O_EXCL, 0o600))
        os.chmod(path, rng.choice(FILE_MODES))
    for path in reversed(folders[1:]):
        os.chmod(path, rng.choice(EVERYDAY_FOLDERS))
    return tree


def main():
    rows = []
    for files in SIZES:
        with lab_folder() as folder:
            tree = grow(folder, files)
            for number in range(1, RUNS + 1):
                done = subprocess.run([sys.executable, "-c", CHILD, tree], capture_output=True, text=True, check=True)
                seconds, memory, seen, findings = done.stdout.split()
                if int(seen) != files:
                    raise SystemExit(f"{seen} files seen, {files} made")
                start = time.perf_counter()
                run_find(tree)
                rows.append({"files": files, "run": number, "seconds": round(float(seconds), 4),
                             "memory_mb": round(int(memory) / 1024, 1), "findings": findings,
                             "find_seconds": round(time.perf_counter() - start, 4)})
                print(rows[-1], flush=True)
    os.makedirs(RESULTS, exist_ok=True)
    with open(os.path.join(RESULTS, "runs.csv"), "w", newline="") as f:
        table = csv.DictWriter(f, rows[0])
        table.writeheader()
        table.writerows(rows)
    sizes = {}
    for files in SIZES:
        mine = [r for r in rows if r["files"] == files]
        sizes[files] = {"first": mine[0]["seconds"], "median_of_rest": statistics.median(r["seconds"] for r in mine[1:]),
                        "slowest": max(r["seconds"] for r in mine), "memory_mb": max(r["memory_mb"] for r in mine),
                        "find_median": statistics.median(r["find_seconds"] for r in mine[1:])}
    with open(os.path.join(RESULTS, "summary.json"), "w") as f:
        json.dump({"experiment": "A4", "run": about_this_run(), "sizes": sizes}, f, indent=1)
    print(json.dumps(sizes, indent=1))


if __name__ == "__main__":
    main()
