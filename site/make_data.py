"""Write data.js: the numbers on the website, straight from the saved results.

    python3 site/make_data.py
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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


def main():
    with open(os.path.join(ROOT, "site", "data.js"), "w", encoding="utf-8") as f:
        f.write("// Made by site/make_data.py. Do not edit by hand.\nexport default "
                + json.dumps({"measured": measured()}) + ";\n")


if __name__ == "__main__":
    main()
