"""A fair set of `find` commands: what a careful administrator would run by hand.

Each one looks at one file or folder at a time, as find does. There is no command for "can be replaced
through its folder", because find cannot join a file's answer to its folder's.
"""
import os
import subprocess

from pathlight.rules import PRIVATE

NAMES = ["(", *[part for name in PRIVATE for part in ("-o", "-name", name)][1:], ")"]
COMMANDS = {
    "file anyone may write": ["-type", "f", "-perm", "-o+w"],
    "folder anyone may write, no sticky bit": ["-type", "d", "-perm", "-o+w", "!", "-perm", "-1000"],
    "SUID or SGID file": ["-type", "f", "-perm", "/6000"],
    "private name anyone may read": ["-type", "f", *NAMES, "-perm", "-o+r"],
    "no owner or group": ["(", "-nouser", "-o", "-nogroup", ")"],
    "SSH folder or file too open": ["(", "-name", ".ssh", "-type", "d", "-perm", "/022", "-o", "-path", "*/.ssh/*",
                                    "-type", "f", "!", "-name", "*.pub", "!", "-name", "known_hosts", "-perm", "/022",
                                    "-o", "-path", "*/.ssh/id_*", "-type", "f", "!", "-name", "*.pub",
                                    "-perm", "/077", ")"],
}


def run_find(folder):
    """{command name: set of paths}"""
    found = {}
    for name, tests in COMMANDS.items():
        # find prints an error for a folder it cannot open and goes on, which is what we want here.
        done = subprocess.run(["find", folder, "-xdev", *tests, "-print0"], stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL)
        found[name] = {os.fsdecode(path) for path in done.stdout.split(b"\0") if path}
    return found
