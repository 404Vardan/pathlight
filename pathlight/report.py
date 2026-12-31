"""Scan a folder for one person and write the result as text, JSON, CSV or HTML."""
import csv
import io
import json
import os
import pwd
from collections import Counter
from dataclasses import asdict
from datetime import datetime

from pathlight import system as this_machine
from pathlight.access import STRANGER, Identity, check_access, member_of, owner_of
from pathlight.explain import explain, people, show
from pathlight.rules import check
from pathlight.scan import ScanError, Stats, scan

LEVELS = ("Critical", "High", "Medium", "Low")
CERTAINTIES = ("confirmed", "not fully checked")
SHOWN = 50   # findings printed in the terminal; the files always hold all of them
COLUMNS = ("level", "rule", "certainty", "reason", "path", "who", "actions", "sentence",
           "fix", "other_fix", "warning", "proof")
PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "report.html")

# These two are different people for every file, so they are worked out per file.
PER_FILE = {"owner": owner_of, "member": member_of}
PER_FILE_TEXT = {"owner": "Each file's own owner", "member": "Someone in each file's group"}


def choose_person(name):
    """Turn the --as option into a person: an Identity, or "owner" or "member"."""
    if name == "stranger":
        return STRANGER
    if name in PER_FILE:
        return name
    try:
        account = pwd.getpwnam(name)
    except (KeyError, ValueError):
        raise ScanError(f"There is no user called \"{show(name)}\". "
                        "Use stranger, owner, member or a user name.") from None
    return Identity(name, account.pw_uid, frozenset(os.getgrouplist(name, account.pw_gid)))


def collect(start, person, assume_reachable=False, system=this_machine):
    """Scan and judge everything. The result is plain data that every report uses."""
    stats, access, findings = Stats(), Counter(), []
    for item in scan(start, stats, assume_reachable):
        who = PER_FILE[person](item.entry) if person in PER_FILE else person
        if item.entry.kind == "file":
            count_access(access, check_access(item.folders, item.entry, who))
        if person not in PER_FILE:
            findings += [explain(f, item) for f in check(item, who, system)]
    findings.sort(key=lambda f: (LEVELS.index(f.level), f.path, f.rule))
    totals = {c: {level: 0 for level in LEVELS} for c in CERTAINTIES}
    for finding in findings:
        totals[finding.certainty][finding.level] += 1
    name = person if person in PER_FILE else person.name
    return {
        "scanned": os.path.realpath(start),
        "who": name,
        "who_text": PER_FILE_TEXT.get(name) or people(name),
        "note": note(person),
        "assume_reachable": assume_reachable,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "stats": asdict(stats),
        "access": {key: access[key] for key in ("files", "read", "change", "delete", "run", "not sure")},
        "totals": totals,
        "findings": [asdict(f) for f in findings],
    }


def count_access(access, answer):
    """Answers we are not sure about are counted apart, never as a yes or a no."""
    access["files"] += 1
    if answer.unsure:
        access["not sure"] += 1
        return
    access["read"] += answer.can_read
    access["change"] += answer.can_write
    access["delete"] += answer.can_delete
    access["run"] += answer.can_run


def note(person):
    if person in PER_FILE:
        return "This view only counts who can do what. Use --as stranger or a user name to look for risks."
    if person.uid == 0:
        return "Root can do nearly everything, so only R4, R6 and R7 are reported."
    return ""


def summary(data):
    """The lines at the top of every report."""
    s, a = data["stats"], data["access"]
    lines = [f"Scanned: {show(data['scanned'])}", f"For: {data['who_text']}",
             f"Checked: {s['files']} files, {s['folders']} folders, {s['others']} other items",
             f"Not checked: {s['unreadable']} could not be opened, {s['vanished']} vanished, "
             f"{s['links']} links not followed, {s['other_filesystem']} on other disks, "
             f"{s['acl']} with an ACL (not fully judged)",
             f"Of {a['files']} files they can read {a['read']}, change {a['change']}, delete {a['delete']} "
             f"and run {a['run']}. Not sure about {a['not sure']}."]
    if data["assume_reachable"]:
        lines.append("Folders above the scanned folder were assumed to be open.")
    if data["note"]:
        lines.append(data["note"])
    return lines


def proof_text(proof):
    return " > ".join(f"{show(step['name'])} {step['note']}".strip() for step in proof)


def as_text(data):
    parts = ["\n".join(["Pathlight", *summary(data)])]
    for certainty in CERTAINTIES:
        counts = ", ".join(f"{n} {level}" for level, n in data["totals"][certainty].items())
        parts.append(f"Findings, {certainty}: {counts}")
    for f in data["findings"][:SHOWN]:
        lines = [f"{f['level'].upper()}  {f['rule']}  {show(f['path'])}", f["sentence"],
                 f"Path: {proof_text(f['proof'])}", f"Fix: {f['fix']}"]
        if f["other_fix"]:
            lines.append(f"Or, if sharing is intended: {f['other_fix']}")
        lines.append(f"Careful: {f['warning']}")
        if f["reason"]:
            lines.append(f"Not fully checked: {show(f['reason'])}")
        parts.append("\n".join(lines))
    more = len(data["findings"]) - SHOWN
    if more > 0:
        parts.append(f"... and {more} more. Use --html, --csv or --json to see all of them.")
    return "\n\n".join(parts) + "\n"


def as_json(data):
    return json.dumps(data, indent=1) + "\n"


def safe_cell(text):
    """Excel runs a cell that starts with one of these as a formula. A quote stops it."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def as_csv(data):
    out = io.StringIO()
    rows = csv.writer(out)
    rows.writerow(COLUMNS)
    for f in data["findings"]:
        cells = {**f, "path": show(f["path"]), "reason": show(f["reason"]), "who": show(f["who"]),
                 "actions": ", ".join(f["actions"]), "proof": proof_text(f["proof"])}
        rows.writerow([safe_cell(cells[name]) for name in COLUMNS])
    return out.getvalue()


def as_html(data):
    """One file that works offline. All data goes in one JSON block, never into the HTML."""
    findings = [{**f, "path": show(f["path"]), "reason": show(f["reason"]),
                 "proof": [{**s, "name": show(s["name"]), "mode": f"{s['mode']:03o}"} for s in f["proof"]]}
                for f in data["findings"]]
    page_data = {"summary": summary(data), "scanned": show(data["scanned"]), "who": data["who_text"],
                 "time": data["time"], "totals": data["totals"], "findings": findings,
                 "csv": as_csv(data), "json": as_json(data)}
    # Without < > and & no name can end the script block or start a tag.
    text = json.dumps(page_data)
    for char in "<>&":
        text = text.replace(char, f"\\u{ord(char):04x}")
    with open(PAGE, encoding="utf-8") as f:
        return f.read().replace("__DATA__", text)


def save(path, text):
    """Reports list weak spots, so a new report file is private to its maker."""
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with open(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
    except (OSError, ValueError) as error:
        why = getattr(error, "strerror", None) or "bad name"
        raise ScanError(f"Could not write \"{show(path)}\": {why}.") from None
