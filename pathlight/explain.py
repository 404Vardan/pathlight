"""Turn a finding into one plain sentence, a fix command and a warning.

The commands are only printed. A person reads them and decides.
"""
import os
import shlex
from dataclasses import replace

DANGER = {"R1": "change this file", "R2": "add, delete and replace files in this folder",
          "R3": "delete or replace this file", "R5": "read this private-looking file"}

WARNINGS = {
    "R1": "Anyone who is meant to edit this file through these permissions will be stopped.",
    "R2": "People who share this folder can no longer add files. If sharing is intended, use the +t command: "
          "everyone can still add files, but not delete each other's.",
    "R3": "This changes the folder, so it affects every file in it. If sharing is intended, use the +t command.",
    "R4": "The program may stop working for normal users. First find out what installed it.",
    "R5": "Programs that read this file as another user will be stopped. "
          "If it held a real secret, also change that secret: it may already have been read.",
    "R6": "First find out whose file this was. Root is only a safe place to park it.",
    "R7": "Other users lose the access they had here. SSH itself does not need them to have it.",
    "R8": "Little should change, because the private folder already keeps these people out.",
}


def show(text):
    """Make a name safe to print: no new lines, colours or hidden characters."""
    return "".join(show_char(char) for char in text)


def show_char(char):
    if char == "\\":
        return "\\\\"
    if char.isprintable():
        return char
    if char == "\n":
        return "\\n"
    code = ord(char)
    if 0xDC80 <= code <= 0xDCFF:   # how Python keeps a byte that is not UTF-8
        return f"\\x{code - 0xDC00:02x}"
    return f"\\x{code:02x}" if code < 0x100 else f"\\u{code:04x}"


def quote(path):
    """Quote a path for bash. Hidden characters are written as codes, never raw."""
    if path.isprintable():
        return shlex.quote(path)
    text = "".join(chr(b) if 32 <= b < 127 and chr(b) not in "\\'" else f"\\{b:03o}" for b in os.fsencode(path))
    return f"$'{text}'"


def explain(finding, item):
    """The same finding with its sentence, fix, other_fix and warning filled in."""
    return replace(finding, sentence=sentence(finding, item), fix=fix(finding),
                   other_fix=sticky_fix(finding), warning=WARNINGS[finding.rule])


def people(who):
    if who == "stranger":
        return "Any user on this computer"
    if who.startswith("members of group "):
        return show(who[0].upper() + who[1:])
    return f"User {show(who)}"


def sentence(finding, item):
    mode = f"{item.entry.mode:03o}"
    who = people(finding.who)
    if finding.rule == "R8":
        return shielded_sentence(finding, who, mode)
    if finding.rule == "R4":
        rights = " and ".join(name for letter, name in (("u", "owner"), ("g", "group"))
                              if letter in finding.change.partition("-")[0])
        extra = f" {who} can also change it." if finding.level == "Critical" else ""
        return (f"Whoever runs this program gets the rights of its {rights}, and it is not one of the "
                f"system programs known to need that (mode {mode}).{extra}")
    if finding.rule == "R6":
        return f"It belongs to {finding.who}, which no longer exists. A new account with that number would get it."
    if finding.rule == "R7":
        return f"The mode is {mode}, which is wider than SSH accepts, so SSH may refuse to use it."
    danger = f"{who} can {DANGER[finding.rule]}"
    if finding.rule == "R3":
        folder = item.folders[-1]
        return (f"{danger}: the file itself is {mode}, but its folder \"{show(folder.name)}\" "
                f"is {folder.mode:03o} with no sticky bit.")
    if finding.rule == "R2":
        return f"{danger}: it is {mode} with no sticky bit."
    after = " Whoever runs it next runs their version." if finding.level == "Critical" else ""
    return f"{danger}: it is {mode} and every folder on the way lets them through.{after}"


def shielded_sentence(finding, who, mode):
    blocker = next((step.name for step in finding.proof if step.note.startswith("blocks")), "above")
    who = who[0].lower() + who[1:] if who.startswith(("Any", "Members")) else who
    return (f"Safe now, because the folder \"{show(blocker)}\" keeps others out. "
            f"If that folder is opened, {who} could {DANGER[finding.hides]} (mode {mode}).")


def fix(finding):
    path = quote(finding.change_path)
    if finding.rule != "R6":
        return f"chmod {finding.change} -- {path}"
    user_gone, group_gone = "user " in finding.who, "group " in finding.who
    if user_gone and group_gone:
        return f"sudo chown root:root -- {path}"
    return f"sudo {'chown' if user_gone else 'chgrp'} root -- {path}"


def sticky_fix(finding):
    """For a folder that is shared on purpose: keep it open, but protect the files."""
    if "R2" in (finding.rule, finding.hides) or "R3" in (finding.rule, finding.hides):
        return f"chmod +t -- {quote(finding.change_path)}"
    return ""
