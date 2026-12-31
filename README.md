# Pathlight

**Who can really open this file?** Pathlight walks the whole path to every file, as Linux does, and tells you
who can read, change, delete or run it. It only looks. It never changes anything.

![Two walks along a path. An open file is hidden by a closed folder. A locked file can still be deleted, because its folder is open to everyone.](docs/pictures/walk.svg)

A file's own mode is only the last door. `ls -l` shows you that door and nothing before it, so it can be wrong
both ways: an open file may be out of reach, and a locked file may be gone tomorrow.

[Visit the website](https://404vardan.github.io/pathlight/)

## What it does

- **Answers for a person.** Pick a stranger, a group member or a real user, and see what each of them can reach.
- **Explains every finding** in one plain sentence, with the folder or file that causes it.
- **Shows break-ins.** It links open files into the steps that turn one account into another.
- **Lets you try a fix first.** The map shows who would lose access before you run a command.
- **Prints the fix, and leaves it to you.** Pathlight never runs it.
- **Stays on your computer.** There is nothing to install and nothing is uploaded.

## Start

You need Linux or WSL2, and Python 3.11 or newer.

```bash
git clone https://github.com/404Vardan/pathlight.git
cd pathlight
python3 -m pathlight.app ~
```

The last line prints an address. Open it in your browser to see your home folder on a map. Only this computer
can open it, and only with the key in that address.

On WSL, clone into your Linux home. Drives under `/mnt/c` do not hold real Linux permissions.

### In the terminal

| You want | Run |
|---|---|
| A report on a folder | `python3 -m pathlight ~` |
| The same for a real user | `python3 -m pathlight /srv --as asha` |
| One page that works offline | `python3 -m pathlight ~ --html report.html` |
| A table of findings | `python3 -m pathlight ~ --csv findings.csv` |
| Everything, for another program | `python3 -m pathlight ~ --json result.json` |
| To ignore the folders above | `python3 -m pathlight ~ --assume-reachable` |

## How one open file becomes root

![A stranger replaces asha's .bashrc and becomes asha, then changes a backup job and becomes root.](docs/pictures/chain.svg)

Asha's home folder is open, so a stranger can swap her `.bashrc`. It runs the next time she opens a shell, and
the stranger now acts as Asha. She may edit a backup job that root runs each night, so the next step is root.
Close her home folder and the whole way is gone.

Pathlight looks for these steps in shell start-up files, private SSH keys, scheduled jobs, system services and
the account files in `/etc`.

## What it looks for

| Rule | Finding |
|---|---|
| R1 | A file that others can change |
| R2 | A folder that others can write to, with no sticky bit |
| R3 | A file that others can delete or replace |
| R4 | A program that runs with its owner's or group's rights, and is not known to need them |
| R5 | A private-looking file that others can read |
| R6 | A file whose owner or group no longer exists |
| R7 | SSH files that are wider open than SSH accepts |
| R8 | Any of R1, R2, R3 or R5, hidden for now by a closed folder |

R8 is always marked low. It is safe today, and it stops being safe when somebody opens that folder.

## Is it right?

![All 450,000 answers matched the Linux kernel. Of 40 planted mistakes, Pathlight found 34 with 3 false alarms, and find commands found 28 with 14.](docs/pictures/results.svg)

| Test | Result |
|---|---|
| Against the kernel: a small program became three different people and tried 30,000 random files | All 450,000 answers matched |
| 40 planted mistakes among 40 files that only look wrong | 34 found, 3 false alarms |
| A real home folder with 210,922 files | `find` raised 867 alerts. Pathlight raised none, because the folder is closed, and listed 1,847 hidden risks as low |
| Running the printed fixes on a test folder | All 39 alerts gone, and the owner lost nothing |
| Speed on 100,000 files | About 7 seconds |

We planted the 40 mistakes ourselves and knew the rules, so that test is not independent. The real home folder is
one laptop. The raw numbers are in [results](results), and the code that made them is in [experiments](experiments).

## How it works

```mermaid
flowchart LR
    A[Your folder] -->|names and modes only| B[scan]
    B --> C[access<br>walks each path]
    C --> D[rules<br>R1 to R8]
    D --> E[explain<br>reason and fix]
    E --> F[Terminal]
    E --> G[HTML, CSV, JSON]
    E --> H[App with the map]
```

| Folder | What is in it |
|---|---|
| [pathlight](pathlight) | The tool: scanner, access check, rules, explanations and the app's server |
| [site](site) | The website and the app's pages |
| [lab](lab) | Builds test folders and asks the kernel for the true answer |
| [experiments](experiments) | One script for each test above |
| [results](results) | What those scripts measured |
| [tests](tests) | The automatic tests |

To run the tests:

```bash
python3 -m unittest
node --test tests/engine.test.mjs
```

The first line skips three tests that need root. The second needs Node, and checks that the app in the browser
gives the same answers as the Python code.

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
