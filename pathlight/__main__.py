"""python3 -m pathlight FOLDER: who can really read, change or delete what is in it?"""
import argparse
import sys

from pathlight import report
from pathlight.access import Identity
from pathlight.explain import show
from pathlight.scan import ScanError


class Parser(argparse.ArgumentParser):
    def error(self, message):
        """One line instead of the usual page of help."""
        raise ScanError(f"{show(message)} (see --help)")


def number(text):
    if not text.isascii() or not text.isdigit():
        raise argparse.ArgumentTypeError(f"\"{text}\" is not a number that is 0 or more")
    return int(text)


def numbers(text):
    return frozenset(number(part) for part in text.split(","))


def read_options(arguments):
    parser = Parser(prog="python3 -m pathlight", description="Read-only check of who can really reach your files.")
    parser.add_argument("folder", help="the folder to check")
    parser.add_argument("--as", dest="person", metavar="WHO", help="stranger (default), owner, member or a user name")
    parser.add_argument("--uid", type=number, help="a user number instead of a name")
    parser.add_argument("--gids", type=numbers, metavar="N,N", help="group numbers for --uid")
    parser.add_argument("--assume-reachable", action="store_true",
                        help="ignore the folders above FOLDER, as if everyone could get to it")
    parser.add_argument("--json", metavar="FILE", help="save the full result as JSON")
    parser.add_argument("--csv", metavar="FILE", help="save the findings as a table")
    parser.add_argument("--html", metavar="FILE", help="save one page that works offline")
    options = parser.parse_args(arguments)
    if options.person is not None and options.uid is not None:
        parser.error("use --as or --uid, not both")
    if options.gids is not None and options.uid is None:
        parser.error("--gids needs --uid")
    return options


def main(arguments=None):
    try:
        options = read_options(arguments)
        if options.uid is not None:
            person = Identity(f"number {options.uid}", options.uid, options.gids or frozenset())
        else:
            person = report.choose_person("stranger" if options.person is None else options.person)
        data = report.collect(options.folder, person, options.assume_reachable)
        for path, make in ((options.json, report.as_json), (options.csv, report.as_csv),
                           (options.html, report.as_html)):
            if path is not None:
                report.save(path, make(data))
    except ScanError as error:
        print(f"Pathlight: {show(str(error))}", file=sys.stderr)
        return 2
    print(report.as_text(data), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
