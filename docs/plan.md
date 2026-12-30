# PermGuard and Gridlock Lab: Implementation Plan (version 2)

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans, inline. Steps use checkbox (`- [ ]`) syntax. Every code step is test first: write the test, see it fail, write the code, see it pass, commit.

**Goal:** A read-only Linux permission auditor checked against the kernel, a warehouse deadlock simulation, and two reports built from saved results.

**Architecture:** `permguard/access.py` is pure logic on plain records, so it can be tested without touching a disk. The scanner turns a folder into those records, the rules turn records into findings, and the report prints them. `lab/` builds test folders and asks the kernel. `warehouse/` is separate and shares no code with PermGuard.

**Tech stack:** Python 3.11+ standard library, `unittest`, `matplotlib` (graphs), `python-docx` (reports).

**Spec:** `docs/design.md` (the approved master prompt, version 2).

## Global constraints

- Standard library only, except `matplotlib` and the Word builder. Tests use `unittest`, not pytest. No database, cloud, login, React or AI features.
- Split a file only past about 300 lines. No one-function files.
- `confirmed` and `not fully checked` results are never added into one count.
- Demo scenarios are labelled "demo" and never appear in `results/`.
- PermGuard only reads: no chmod, no opening of file contents, nothing it finds is ever run.
- PermGuard runs as a normal user. Only `lab/` may use `sudo`, only inside its own temporary folder. Every `sudo` command is shown and explained first. A person types the password.
- Everything lives in the Linux home, never under `/mnt/c`.
- Test files are empty or harmless. No root-owned SUID file. No real secrets.
- Every reported number comes from `results/`. The rough numbers in design section 10 never appear in code, comments, README or reports.
- Short functions, plain names, comments that say why.

## Facts about this machine (checked 30 Dec 2026)

Ubuntu 26.04.1 on WSL2, ext4 home, Python 3.14.4, git 2.53, 12 CPU threads. `sudo` asks for a password. `/tmp` is a separate `nosuid` filesystem, so we do not use it. `matplotlib` 3.10.7 and `python-docx` are installed. Missing: `setfacl`. Word is installed on the Windows side and can make the PDFs.

## Decisions the design left open

**PermGuard**
1. **Home is `750`, so strangers cannot enter it.** The design's example (`~/demo`, "home ok", HIGH) would correctly be R8, Low, here. We do not change the home folder. `--assume-reachable` starts the path check at the scanned folder, and the report says so at the top. Default stays the full path from `/`. A2 and the demo use the flag. A3 does not.
2. **A1 without opening up the home folder.** The child process enters the test folder while still root, drops identity, then uses relative paths. The kernel and the predictor both judge only the folders inside the test tree.
3. **A1 is split so the predictor cannot see the answers:** build and snapshot (root), predict (normal user, snapshot only), ask the kernel (root), compare (normal user).
4. **ACL tests** write `system.posix_acl_access` with `os.setxattr`, so `setfacl` is not needed.
5. **Deleting through a higher folder.** If a grandparent is writable, a stranger can swap the whole parent. R3 looks at the direct folder only. R2 reports the grandparent. Listed as a limit.
6. **"Wide group" in R5** means more than 5 members, or the group `users`.
7. **R1 "script or program"** is judged by an execute bit or extension (`.sh .py .pl .rb .js`). We cannot tell a script from a program without opening it, so `can_run` means "has `x`", with a note that a script also needs `r`.
8. **`owner` and `group member` are worked out per file**, since each file has its own. They answer "who can do what" and give no risk findings: an owner changing their own file is not a risk. For a named user or `--uid`, rules skip files that user owns.
9. **Moving to another folder** is checked in A1 too, as an extra table: one random destination per file. A stranger can move a file into a sticky folder and then not be allowed to move it back, so the root parent process puts it back, not the child.

**Gridlock Lab**
10. **Three random generators per run,** all from the seed: tasks, robot order, and the method's own choices. The first two give the same values to every method.
11. **Order in a tick:** robots act one after another in the shuffled order, so a robot may enter a cell freed earlier in the same tick. Detection runs after everyone has acted.
12. **Which robot is taken off:** the one in the cycle with the fewest moves so far, lowest number on a tie. It restarts the same task from its start cell. In narrow aisles there may be only one shortest route, so a "fresh" route can be the same one.
13. **Waiting** means ticks in a row without moving while holding an unfinished task, including waiting to enter and back-off.
14. **Labels fixed before we see results.** Deadlock: a cycle in the wait-for graph. Frozen: no robot moves from some tick to the end. Livelock: 100 ticks with at least 5 recoveries and no task finished. Starving: one robot waits 200 ticks while others finish tasks.
15. **Random order may break the naive livelock by luck.** We report whatever happens and do not change the rules to make it appear.
16. **"Fix this deadlock"** re-runs the same seed with "nothing" up to the shown tick, then switches to a recovery method.
17. **What one command can re-create.** `run_all.py` cannot repeat human work (A2 answer sheet, A3 labels), so it reuses the saved files. Timings differ on each run, so reports are always built from the same saved run. A1 asks for the `sudo` password.

## Review focus

1. Scanning inside a private home: findings are Low, and the report says why. (Task 7)
2. File names with newlines or terminal escape codes: shown escaped, never raw. (Task 8)
3. File names containing HTML such as `<script>`: escaped in the HTML report. (Task 9)
4. Start folder is a link, is relative, contains `..`, or does not exist: resolved, or one clear error line. (Task 3)
5. A folder that cannot be opened: counted as "not checked", exit code still normal. (Task 3)
6. Page asked for a bad method, seed or robot count, or a path like `/../`: plain 400 or 404, server keeps running. (Task 14)

---

## Phase 1: access logic and scanner

### Task 1: Who may do what

**Files:** `permguard/__init__.py`, `permguard/access.py`, `tests/test_access.py`

**Produces:**
```python
R, W, X = 4, 2, 1
Identity(name: str, uid: int, gids: frozenset[int])
Entry(name: str, kind: str, mode: int, uid: int, gid: int, has_acl: bool = False)  # kind: dir file link other
Access(reachable, can_read, can_write, can_delete, can_run: bool, blocked_by: int | None, unsure: str)  # unsure: reason or ""
allows(entry: Entry, who: Identity, bit: int) -> bool
may_remove(folder: Entry, target: Entry, who: Identity) -> bool
check_access(folders: list[Entry], target: Entry, who: Identity) -> Access
can_move(folders: list[Entry], target: Entry, to_folders: list[Entry], who: Identity) -> bool
owner_of(entry: Entry) -> Identity;  member_of(entry: Entry) -> Identity;  STRANGER: Identity
```
Renaming inside one folder is the same answer as `can_delete`.
`folders` runs from the top folder to the direct parent. `blocked_by` is the index of the first folder without `x`. `unsure` gives the reason if any ACL is on the path.

- [ ] Tests for one class only: mode 604 refuses a group member and allows a stranger; mode 077 refuses the owner.
- [ ] Tests for the path: 666 in a 700 folder is not readable; 600 in a 777 folder is not readable but `can_delete` is true; folder with `w` but no `x` gives `can_delete` false.
- [ ] Tests for sticky 1777: a stranger may not delete; the file owner, folder owner and uid 0 may.
- [ ] Tests for root: reads and writes mode 000, but runs a file only if some `x` bit is set.
- [ ] Tests for run and move: 644 does not run; 711 runs for a stranger; a move needs `w` and `x` on both folders; a sticky destination does not block moving in.
- [ ] Test for ACL: `unsure` names the reason.
- [ ] Implement, run `python3 -m unittest -v`, commit.

### Task 2: Refuse Windows folders

**Files:** `permguard/mounts.py`, `tests/test_mounts.py`

**Produces:** `find_mount(path: str, mountinfo: str) -> Mount(point, fstype, options)`; `is_windows(mount: Mount) -> bool`

- [ ] Tests use saved mountinfo text: `/mnt/c/x` (type `9p`, `aname=drvfs`) is Windows; `/home/a` on ext4 is not; the longest matching mount point wins; `/mnt/cat` does not match `/mnt/c`; `\040` in a mount point means a space.
- [ ] Implement, test, commit.

### Task 3: Safe scanner

**Files:** `permguard/scan.py`, `tests/test_scan.py`

**Consumes:** `Entry`, `find_mount`, `is_windows`
**Produces:**
```python
Item(path: str, folders: list[Entry], entry: Entry)
Stats(files, folders, links, others, acl, unreadable, vanished, other_filesystem: int)
scan(start: str, stats: Stats, assume_reachable: bool = False) -> Iterator[Item]
class ScanError(Exception)
```
- [ ] Tests: links are reported but never followed; a link loop ends; names with spaces, newlines and invalid UTF-8 survive; a 000 folder adds 1 to `unreadable`; a file removed mid-scan adds 1 to `vanished`; an ACL file is counted.
- [ ] Tests for the start folder: relative, `..` and link inputs are resolved with `os.path.realpath`; a missing folder or a Windows mount raises `ScanError` with a plain message.
- [ ] Test: modes and owners of the whole tree are identical before and after a scan.
- [ ] Implement with `os.scandir` and `lstat`, an explicit stack (deep folders must not hit the recursion limit), and `st_dev` to stay on one filesystem. Skip `/proc` and `/sys`. Commit.

## Phase 2: the kernel as judge

### Task 4: Random folders and the kernel's answers

**Files:** `lab/ids.py`, `lab/make_tree.py`, `lab/ask_kernel.py`, `tests/test_lab.py`

**Produces:**
```python
IDS: dict[str, Identity]                    # owner, member, stranger: unused numeric IDs, checked at start
random_plan(seed: int, files: int) -> list[Entry with relative path]   # pure, same seed gives same plan
build(plan, folder) -> None                 # root only
snapshot(folder) -> list[dict]              # lstat after building
ask(folder, paths, who) -> dict[path, {"read","write","delete","run","move": bool}]
```
- [ ] Tests that need no root: same seed gives same plan; no plan holds an SUID or SGID bit; `build` refuses a folder it did not create itself (marker file) and refuses to run outside the home folder.
- [ ] `ask` forks a child: `chdir` to the tree, `setgroups([])` or the member's group, `setgid`, `setuid`, then confirm with `getresuid` and by failing to regain uid 0.
- [ ] Actions: open `O_RDONLY`; open `O_WRONLY` with no create or truncate flag; rename and rename back. Run is `os.access(path, os.X_OK)` in the child, after its real user ID has changed; nothing is run. Move goes to one random folder, and the root parent puts it back. Only `EACCES` and `EPERM` mean "no". Any other error stops the run.
- [ ] Clean-up removes only the marked folder, also after a failure. Commit.

### Task 5: Experiment A1

**Files:** `experiments/a1.py`, `experiments/baseline.py`, `experiments/a1.sh`, `results/a1/`

**Consumes:** `check_access`, Task 4
**Produces:** `mode_only(target: Entry, who: Identity) -> dict`; `results/a1/raw.csv`, `results/a1/summary.json`

- [ ] The baseline uses the right class at the file but ignores folders. It has no answer for delete or move, so those are shown separately, not mixed into one score.
- [ ] Run 20 seeds, about 1,500 files, 3 identities. Report correct, false alarms and missed, per action and identity.
- [ ] Prove the test can fail: `--break sticky`, `--break first-class`, `--break path` each switch off one rule in a copy of the predictor. Each must produce mismatches. Save to `results/a1/broken.json`.
- [ ] Code review (superpowers:requesting-code-review). **CHECKPOINT.**

## Phase 3: rules, fixes, reports, A2 to A5

### Task 6: Known-good list
**Files:** `permguard/system.py`, `tests/test_system.py`
**Produces:** `packaged(paths: list[str]) -> set[str]` (`dpkg -S`, asks for both `/bin` and `/usr/bin` spellings; empty set if there is no dpkg); `group_size(gid) -> int`; `owner_exists(uid) -> bool`; `group_exists(gid) -> bool`; `path_folders() -> set[str]`
- [ ] Tests with a fake `dpkg` answer and with dpkg missing. Commit.

### Task 7: Rules R1 to R8
**Files:** `permguard/rules.py`, `tests/test_rules.py`
**Consumes:** `Item`, `check_access`, Task 6
**Produces:** `Finding(rule, level, path, who, actions, proof, sentence, fix, warning, certainty, reason)`; `check(item, who, system) -> list[Finding]`
- [ ] For each rule, one test that must fire and one look-alike that must not. Look-alikes: `/tmp` 1777, `/dev/null`, a 777 link, a socket, packaged `sudo`, `.ssh` at 755, a `.pub` key at 644.
- [ ] R4 is Critical if strangers can write to it. R1 is Critical for scripts, programs and PATH folders.
- [ ] R8 replaces R1, R2, R3 or R5 when a parent folder blocks access. It is never reported beside them for the same file.
- [ ] An ACL on the path gives certainty `not fully checked` with the reason "has ACL, not fully evaluated". Totals keep the two kinds apart. Commit.

### Task 8: Sentences and fixes
**Files:** `permguard/explain.py`, `tests/test_explain.py`
**Produces:** `explain(finding, item) -> Finding` with `sentence`, `fix`, `warning` filled in; `show(path) -> str` escapes control characters
- [ ] Tests: `chmod o-w` and never a whole mode; `shlex.quote` on a name with spaces, a quote, `$(x)` and a leading `-`; no `-R` anywhere; each fix states what may stop working. Commit.

### Task 9: Output and demo folder
**Files:** `permguard/report.py`, `permguard/__main__.py`, `lab/demo_tree.py`, `tests/test_report.py`
**Produces:** `python -m permguard FOLDER [--as stranger|owner|member|NAME] [--uid N --gids N,N] [--assume-reachable] [--json F] [--csv F] [--html F]`
- [ ] Unknown names, or `--uid` together with `--as`, give one clear error line.
- [ ] Every output starts with what was scanned, for whom, and how much could not be checked.
- [ ] HTML: one offline file with totals, checked and skipped, search, level filter, path proof, copy button for fixes, CSV and JSON download. Names are escaped in the page and inside the embedded data (`</script>` in a name must not end the script). CSV cells starting with `= + - @` are made safe.
- [ ] `demo_tree.py` builds one fixed folder with at least one finding for R1, R2, R3, R5, R7 and an ACL file. It needs no root.
- [ ] frontend-design for the look, then Playwright clicks every control. Commit.

### Task 10: A2, planted mistakes
**Files:** `lab/plant.py`, `lab/PLANTING.md`, `experiments/a2.py`, `results/a2/`
- [ ] **A teammate who did not write the rules** plants about 40 mistakes and 40 look-alikes and keeps the answer sheet out of the repository until PermGuard's output is saved.
- [ ] Compare with a fair set of `find` commands written down in the script. Report precision, recall and a list of misses. Rules are not changed after seeing the sheet; if one is a real bug, both results are reported.

### Task 11: A3, A4, A5
**Files:** `experiments/a3.py`, `a4.py`, `a5.py`, `results/a3/` to `a5/`
- [ ] A3: scan `/etc`, `/usr` and home. Save alert counts and 30 random alerts. **Two teammates** label them separately. Report agreement. Paths from home are masked before anything goes in a report.
- [ ] A4: 1,000, 10,000 and 100,000 files, 5 runs each, first run shown apart.
- [ ] A5: on a copy of the A2 folder, a lab script applies the fixes. Check the finding is gone and the owner can still use the file.
- [ ] Graphs. **CHECKPOINT.**

## Phase 4: Gridlock Lab

### Task 12: Simulation
**Files:** `warehouse/graph.py`, `warehouse/sim.py`, `tests/test_warehouse.py`
**Produces:**
```python
find_cycle(waits: dict[int, int]) -> list[int]        # robot -> robot it waits for
LAYOUTS = {"open": 5x5, "aisles": 7x7 from the design}
METHODS = ("nothing", "naive", "better", "reserve", "banker")   # plus "reserve_fcfs" for the extra run
shortest_route(layout, start, goal, rng) -> list[cell]   # breadth-first, random among equals
make_tasks(layout, robots, seed, ticks) -> list[list[route]]   # complete before the run
is_safe(positions, routes_left) -> bool
run(layout, method, robots, seed, ticks=2000, record=False, switch=None) -> Result
```
- [ ] Floor: two robots in one cell raises `RuntimeError` in any run, not only in tests. No robot enters a shelf or moves more than one cell per tick.
- [ ] Graph: two robots face to face form a cycle; a ring of four forms a cycle; a queue behind a moving robot does not.
- [ ] Fairness: all methods get identical task lists and identical order for the same seed; extra random calls inside a method change neither.
- [ ] Methods: Reserve and Banker's never deadlock on any test seed in either layout; Banker's refuses a hand-made unsafe move and allows a safe one; naive keeps the route, better waits 5-20 ticks.
- [ ] Demo set: four robots deadlock in under 10 ticks for 1,000 different robot orders. Commit.

### Task 13: Experiment
**Files:** `experiments/b1.py`, `results/warehouse/`
- [ ] 2 layouts, 5 methods, 4, 8 and 12 robots, 30 seeds, 2,000 ticks. Write `runs.csv`, `summary.csv`, `events.csv`, `waits.csv` with every measure in design section 9.
- [ ] Save one full naive trace and one reserve trace. Read each event by event and write what happened in `docs/experiments.md` before any claim of livelock or starvation.
- [ ] If starvation shows, run `reserve_fcfs` on the same seeds and report what it helps and what it costs. Commit.

### Task 14: Page
**Files:** `warehouse/server.py`, `warehouse/web/index.html`, `app.js`, `style.css`, `tests/test_server.py`
- [ ] Python runs the simulation and sends a recording. The browser only plays it. The server listens on 127.0.0.1 only and serves only the three web files and recordings.
- [ ] Grid, goals, shelves, wait-for graph, event list, counters; start, pause, step both ways, speed, reset; method, layout, robots, seed.
- [ ] Text labels DEADLOCK, LIVELOCK, STARVING. Compare view on the same tasks.
- [ ] "Fix this deadlock" offers the two recovery methods only, with the reason on screen.
- [ ] frontend-design, then Playwright clicks every button. Code review. **CHECKPOINT.**

## Phase 5: reports

### Task 15: Two papers
**Files:** `reports/build.py`, `reports/check_numbers.py`, `submission/`
- [ ] Layout copied from the sample: A4, Times New Roman 10 pt, title 24 pt, two columns, margins 0.75 in top, 1 in bottom, 0.625 in sides, 9 pt abstract, 8 pt tables and references.
- [ ] Open and check every reference before citing. Drop any that cannot be confirmed.
- [ ] Titles: "Linux File Permission Auditor: Path-Aware Checking Validated Against the Kernel" and "Warehouse Robots at a Standstill: Comparing Five Ways to Handle Deadlock".
- [ ] Names and emails as Vardan gives them. AI acknowledgment sentence approved first.
- [ ] Numbers come from `results/` by code. `check_numbers.py` fails if one does not match. PDFs, 4-6 and 2-4 pages. **CHECKPOINT.**

## Phase 6: understanding

### Task 16: Hand-over
**Files:** `README.md`, `docs/explain.md`, `docs/viva.md`, `docs/demo.md`, `docs/architecture.md` (one page), `run_all.py`
- [ ] `python3 run_all.py` does everything. `run_all.py tests|results|graphs|reports|submission` does one part.
- [ ] 25 viva questions, 4-minute demo, one area per member, then the quiz.
- [ ] Run `submission/` on a second laptop and go through design section 14 with output shown.
