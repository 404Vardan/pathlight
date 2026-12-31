# Pathlight

**Who can really open this file?**

![A cutaway house. Each room is a folder, and each door is that folder's permission](docs/house.png)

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
python3 -m lab.demo_tree
python3 -m pathlight tmp-lab-demo/tree --assume-reachable --html demo.html
```

The first line makes a demo folder with known problems. The second checks it as a stranger and saves a
page you can open in a browser. Use `--as NAME` to check for a real user instead.

To see the website:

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

Three tests need root and are skipped without it.

## What it cannot tell you

- Files with an access list (ACL) are marked "not fully checked", never called safe.
- It does not read SELinux, AppArmor, containers or network shares.
- A scan is one moment. Permissions can change a second later.
- Private-looking files are judged by name, so a secret with an ordinary name is missed.

## Made by

G.J.Chandrasekhar Reddy, G.Abhinav, Vardan Desai and Sufiyan Naveed

3D is drawn with [three.js](https://threejs.org) (MIT). The typeface is Overpass (SIL Open Font License).
