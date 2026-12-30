"""The usual way: look at one file's own mode, as `find -perm` does."""
from permguard.access import R, W, X, allows


def mode_only(target, who):
    """Uses the right class at the file, but ignores every folder above it.

    A file's mode says nothing about deleting or moving it, so the honest
    answer there is None, "cannot say", rather than a guess of no.
    """
    return {
        "read": allows(target, who, R),
        "write": allows(target, who, W),
        "run": allows(target, who, X),
        "delete": None,
        "move": None,
    }
