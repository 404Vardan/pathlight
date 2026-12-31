# Pathlight

**Who can really open this file?** [See the website](https://404vardan.github.io/pathlight/) or [try the app on an invented computer](https://404vardan.github.io/pathlight/app.html).

![The Pathlight app: a map of every file, lit by what one person can reach](site/app.webp)

Most permission checks read one file's mode and stop there. Linux does not. It checks every folder on
the way first, so a file that says yes to everyone may be out of reach, and a locked file may still be
deleted by anyone.

Pathlight walks the whole path, as Linux does. It tells you who can read, change, delete or run each
file, explains why in one sentence, and prints a careful fix. It only looks: it never changes a
permission, opens a file or runs anything.

## Try it

You need Linux or WSL2, and Python 3.11 or newer. There is nothing to install. Keep the folder in your
Linux home, not under `/mnt/c`, because Windows drives do not hold real Linux permissions.

```
python3 -m pathlight.app ~
```

This prints an address. Open it in your browser to explore your home folder. In the app you can:

- see the computer as any person on it, on a map of every file
- ask "who can change backup" in plain words
- see break-ins: how one account could take over another, step by step
- try a fix on the map, see who loses access, and copy the commands

The app only answers this computer, and only with the key in that address. Nothing is uploaded.

For a report in the terminal, or a page to keep:

```
python3 -m pathlight ~ --html report.html
```

Use `--as NAME` to check for a real user instead of a stranger. `python3 -m lab.demo_tree` makes a small
folder with known problems to practise on.

To see the website, with the app on an invented computer:

```
python3 -m http.server 8000 --bind 127.0.0.1 --directory site
```

Then open http://localhost:8000.

## Is it right?

We let the Linux kernel decide. Pathlight predicted what three people can do with 30,000 files in
random folders, and then a small program became each person and tried it. All 450,000 answers matched.
When we switched off one rule at a time, the same test caught every break. The results are in
`results/a1/`. Random folders test the rules well, but they do not show how often a mistake happens on
a real computer.

```
python3 -m unittest
```

Three tests need root and are skipped without it. The app works out access again in the browser, so that
you can try a fix. `node --test tests/engine.test.mjs` checks that it always agrees with the Python code.

## What it cannot tell you

- Files with an access list (ACL) are marked "not fully checked", never called safe.
- It does not read SELinux, AppArmor, containers or network shares.
- A scan is one moment. Permissions can change a second later.
- Break-ins show what permissions allow. They do not prove that an account or key is in use.
- The app shows at most 40,000 items at once, and says so when it stops there.
- Private-looking files are judged by name, so a secret with an ordinary name is missed.

## Made by

G.J.Chandrasekhar Reddy, G.Abhinav, Vardan Desai and Sufiyan Naveed

3D is drawn with [three.js](https://threejs.org) (MIT). The typefaces are Funnel, JetBrains Mono
and Overpass (SIL Open Font License).
