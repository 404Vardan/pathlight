"""User and group numbers for the tests. None of them is a real account."""
import grp
import pwd

from permguard.access import Identity


class LabError(Exception):
    """The lab refuses to go on. The message is meant for the user."""


# Files in the test folder belong to one of these users and one of these groups.
OWNERS = (61001, 61004)
GROUPS = (61010, 61011)

# Each person also has a private main group with the same number as the user.
IDS = {
    "owner": Identity("owner", 61001, frozenset({61001, 61010})),
    "member": Identity("member", 61002, frozenset({61002, 61010})),
    "stranger": Identity("stranger", 61003, frozenset({61003})),
}


def check_unused(uids, gids):
    """Stop if a number belongs to a real account on this machine."""
    for kind, numbers, look_up in (("user", uids, pwd.getpwuid), ("group", gids, grp.getgrgid)):
        for number in numbers:
            try:
                name = look_up(number)[0]
            except KeyError:
                continue
            raise LabError(f"{kind} {number} is a real account here ({name}). Change lab/ids.py.")


def check_all_unused():
    uids, gids = set(OWNERS), set(GROUPS)
    for who in IDS.values():
        uids.add(who.uid)
        gids |= who.gids
    check_unused(sorted(uids), sorted(gids))
