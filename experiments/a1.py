"""Experiment A1: does PermGuard agree with the Linux kernel?

    sudo python3 -B -m experiments.a1 run       build folders, predict, ask the kernel
    python3 -m experiments.a1 compare           count right and wrong answers

For every seed, `run` does this in order:
    1. root         builds a random folder and writes down what is on the disk
    2. normal user  predicts, in a separate process, from that description only
    3. root         becomes each test user in turn and tries everything for real
The predictor stops if the kernel's answers already exist.
"""
import argparse
import csv
import datetime
import glob
import gzip
import json
import os
import platform
import re
import subprocess
import sys

from experiments.baseline import mode_only
from lab.ask_kernel import ask, have_root
from lab.ids import IDS, LabError, check_all_unused
from lab.make_tree import build, home, lab_folder, random_plan, snapshot, stop_cleanly
from permguard.access import Entry, can_move, check_access

PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(PROJECT, "results", "a1")
WORK = os.path.join(RESULTS, "work")
SEEDS, FILES = 20, 1500
ACTIONS = ("read", "write", "run", "delete", "move")
METHODS = ("permguard", "mode_only")


# ---- small file helpers

def file_name(work, seed, step):
    return os.path.join(work, f"seed-{seed:02d}-{step}.json")


def save(path, data, for_user=False):
    """Write a new file. "x" refuses an existing name, and never follows a link."""
    with open(path, "x") as f:
        if for_user:
            # Files made under sudo should still belong to the person at the keyboard.
            os.fchown(f.fileno(), int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]))
        json.dump(data, f)


def load(path):
    with open(path) as f:
        return json.load(f)


def prepare(work):
    """Make the work folder and remove our own files from an earlier run."""
    work = os.path.abspath(work)
    if os.path.realpath(work) != work or not work.startswith(PROJECT + "/"):
        raise LabError("The work folder must be inside this project, and not a link.")
    missing = []
    folder = work
    while not os.path.isdir(folder):
        missing.append(folder)
        folder = os.path.dirname(folder)
    for folder in reversed(missing):
        os.mkdir(folder)
        os.chown(folder, int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]))
    for name in os.listdir(work):
        if re.fullmatch(r"run\.json|seed-\d+-(question|predicted|kernel)\.json", name):
            os.unlink(os.path.join(work, name))
    return work


def code_version(**as_user):
    done = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=PROJECT, check=True,
                          capture_output=True, text=True, env={**os.environ, "HOME": home()}, **as_user)
    return done.stdout.strip()


def normal_user():
    """Options that make subprocess.run drop root."""
    return {"user": int(os.environ["SUDO_UID"]), "group": int(os.environ["SUDO_GID"]), "extra_groups": []}


# ---- step 2: predict

def predict(question):
    """Both methods' answers, from the description of the folder and nothing else."""
    entries = {r["path"]: Entry(r["path"], r["kind"], r["mode"], r["uid"], r["gid"])
               for r in question["rows"]}
    said = {method: {name: {} for name in IDS} for method in METHODS}
    for path, move_to in question["moves"].items():
        target = entries[path]
        folders = folders_down_to(entries, os.path.dirname(path) or ".")
        to_folders = folders_down_to(entries, move_to)
        for name, who in IDS.items():
            answer = check_access(folders, target, who)
            said["permguard"][name][path] = {
                "read": answer.can_read, "write": answer.can_write, "run": answer.can_run,
                "delete": answer.can_delete, "move": can_move(folders, target, to_folders, who)}
            said["mode_only"][name][path] = mode_only(target, who)
    return said


def folders_down_to(entries, folder):
    """The top folder first, then each folder down to `folder`."""
    found = [entries["."]]
    if folder != ".":
        parts = folder.split("/")
        found += [entries["/".join(parts[:n])] for n in range(1, len(parts) + 1)]
    return found


def predict_file(work, seed):
    if os.path.lexists(file_name(work, seed, "kernel")):
        raise LabError("Predictions must be made before the kernel answers.")
    save(file_name(work, seed, "predicted"), predict(load(file_name(work, seed, "question"))))


# ---- steps 1 and 3: run

def run(seeds, files, work):
    if not have_root() or "SUDO_UID" not in os.environ:
        raise LabError("This part needs sudo, from your normal account.")
    check_all_unused()
    work = prepare(work)
    old = glob.glob(os.path.join(glob.escape(PROJECT), "tmp-lab-*"))
    if old:
        print("Left over from a run that was cut off, safe to delete:", *old)
    for seed in range(seeds):
        run_seed(seed, files, work)
        print(f"seed {seed}: {files} files, {len(IDS)} people, done", flush=True)
    # Written last, so an unfinished run can be recognised.
    save(os.path.join(work, "run.json"), {
        "commit": code_version(**(normal_user() if os.geteuid() == 0 else {})),
        "finished": datetime.datetime.now().isoformat(timespec="seconds"),
        "python": platform.python_version(), "kernel": platform.release()}, for_user=True)


def run_seed(seed, files, work):
    plan = random_plan(seed, files)
    moves = {row.path: row.move_to for row in plan if row.kind == "file"}
    with lab_folder() as folder:
        build(plan, folder)
        before = snapshot(folder)
        if len(before) != len(plan):
            raise LabError("the folder on the disk is not the one we planned")
        save(file_name(work, seed, "question"), {"rows": before, "moves": moves}, for_user=True)
        predict_as_normal_user(work, seed)
        answers = {}
        for name, who in IDS.items():
            answers[name] = ask(folder, moves, who)
            if snapshot(folder) != before:
                raise LabError(f"the folder changed while testing as {name}")
    save(file_name(work, seed, "kernel"), answers, for_user=True)


def predict_as_normal_user(work, seed):
    # PermGuard never runs as root, not even here.
    subprocess.run(
        [sys.executable, "-B", "-m", "experiments.a1", "predict", "--work", work, "--seed", str(seed)],
        cwd=PROJECT, check=True, **normal_user())


# ---- compare

def tally(kernel, said, action):
    """Count one action for one person. The kernel is right by definition."""
    if kernel.keys() != said.keys():
        raise LabError("the two sides answered for different files")
    pairs = [(kernel[path][action], said[path][action]) for path in kernel]
    answered = [(truth, guess) for truth, guess in pairs if guess is not None]
    return {
        "checked": len(answered),
        "kernel_yes": sum(truth for truth, _ in pairs),
        "said_yes": sum(guess for _, guess in answered),
        "correct": sum(truth == guess for truth, guess in answered),
        "false_alarms": sum(guess and not truth for truth, guess in answered),
        "missed": sum(truth and not guess for truth, guess in answered),
    }


def letters(answers):
    """Five answers in five letters: r w x d m, - for no, ? for cannot say."""
    return "".join("?" if answers[action] is None else letter if answers[action] else "-"
                   for action, letter in zip(ACTIONS, "rwxdm"))


def groups_of(question):
    """{row of the table: (person, files)}. The person called "owner" owns only
    some of the files, so their answers for other people's files are kept apart."""
    files = {r["path"]: r["uid"] for r in question["rows"] if r["kind"] == "file"}
    own = {path for path, uid in files.items() if uid == IDS["owner"].uid}
    return {"owner": ("owner", own), "owner, others' files": ("owner", files.keys() - own),
            "member": ("member", set(files)), "stranger": ("stranger", set(files))}


def only(answers, paths):
    return {path: answer for path, answer in answers.items() if path in paths}


def compare(work, results):
    done = sum(os.path.exists(file_name(work, seed, "kernel")) for seed in range(SEEDS))
    if done < SEEDS or not os.path.exists(os.path.join(work, "run.json")):
        raise LabError(f"The run is not complete ({done} of {SEEDS} seeds), or was made by older code. Do the sudo part first.")
    totals = {method: {} for method in METHODS}
    files = 0
    with gzip.open(os.path.join(results, "raw.csv.gz"), "wt", newline="", encoding="utf-8") as out:
        table = csv.writer(out)
        table.writerow(["seed", "person", "path", "kernel", *METHODS])
        for number in range(SEEDS):
            kernel = load(file_name(work, number, "kernel"))
            said = load(file_name(work, number, "predicted"))
            files += len(kernel["stranger"])
            for name in IDS:
                for path, truth in kernel[name].items():
                    table.writerow([number, name, path, letters(truth),
                                    *(letters(said[m][name][path]) for m in METHODS)])
            for group, (name, paths) in groups_of(load(file_name(work, number, "question"))).items():
                truth = only(kernel[name], paths)
                for method in METHODS:
                    guess = only(said[method][name], paths)
                    for action in ACTIONS:
                        total = totals[method].setdefault(group, {}).setdefault(action, {})
                        add(total, tally(truth, guess, action))
    summary = {"experiment": "A1", "run": load(os.path.join(work, "run.json")),
               "seeds": SEEDS, "files": files, "totals": totals}
    with open(os.path.join(results, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    return summary


def add(total, counts):
    for key, value in counts.items():
        total[key] = total.get(key, 0) + value


def show(summary):
    print(f"{summary['seeds']} seeds, {summary['files']} files")
    # Not "correct": most true answers are no, so always saying no would look good.
    print(f"{'method':<10} {'person':<21} {'action':<7}{'files':>6} {'really yes':>11}"
          f" {'said yes':>9} {'false alarms':>13} {'missed':>7} {'yes was right':>14}")
    for method, people in summary["totals"].items():
        for name, actions in people.items():
            for action, c in actions.items():
                start = f"{method:<10} {name:<21} {action:<7}"
                if not c["checked"]:
                    print(f"{start}{'-':>6} {c['kernel_yes']:>11}   cannot say")
                    continue
                right = (c["said_yes"] - c["false_alarms"]) / c["said_yes"] if c["said_yes"] else 0
                print(f"{start}{c['checked']:>6} {c['kernel_yes']:>11} {c['said_yes']:>9}"
                      f" {c['false_alarms']:>13} {c['missed']:>7} {right:>14.1%}")


def main():
    parser = argparse.ArgumentParser(prog="experiments.a1", description="Experiment A1")
    parser.add_argument("step", choices=("run", "predict", "compare"))
    parser.add_argument("--work", default=WORK, help="for predict only")
    parser.add_argument("--seed", type=int, default=0)
    options = parser.parse_args()
    try:
        if options.step == "run":
            stop_cleanly()
            run(SEEDS, FILES, WORK)
        elif options.step == "predict":
            predict_file(options.work, options.seed)
        else:
            show(compare(WORK, RESULTS))
    except LabError as error:
        sys.exit(f"Stopped: {error}")


if __name__ == "__main__":
    main()
