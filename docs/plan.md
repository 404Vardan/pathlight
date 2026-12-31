# Pathlight: Implementation Plan (version 2)

**Goal:** A read-only Linux permission auditor checked against the kernel, and a report built from saved results.

**Architecture:** `pathlight/access.py` is pure logic on plain records, so it can be tested without touching a disk. The scanner turns a folder into those records, the rules turn records into findings, and the report prints them. `lab/` builds test folders and asks the kernel.

**Tech stack:** Python 3.11+ standard library, `unittest`, `matplotlib` (graphs), `python-docx` (reports).

**Spec:** `docs/design.md` (the approved master prompt, version 2).

## Global constraints

- Standard library only, except `matplotlib` and the Word builder. Tests use `unittest`, not pytest. No database, cloud, login, React or AI features.
- Split a file only past about 300 lines. No one-function files.
- `confirmed` and `not fully checked` results are never added into one count.
- Demo scenarios are labelled "demo" and never appear in `results/`.
- Pathlight only reads: no chmod, no opening of file contents, nothing it finds is ever run.
- Pathlight runs as a normal user. Only `lab/` may use `sudo`, only inside its own temporary folder. Every `sudo` command is shown and explained first. A person types the password.
- Everything lives in the Linux home, never under `/mnt/c`.
- Test files are empty or harmless. No root-owned SUID file. No real secrets.
- Every reported number comes from `results/`. The rough numbers in design section 10 never appear in code, comments, README or reports.
- Short functions, plain names, comments that say why.

## Facts about this machine (checked 30 Dec 2026)

Ubuntu 26.04.1 on WSL2, ext4 home, Python 3.14.4, git 2.53, 12 CPU threads. `sudo` asks for a password. `/tmp` is a separate `nosuid` filesystem, so we do not use it. `matplotlib` 3.10.7 and `python-docx` are installed. Missing: `setfacl`. Word is installed on the Windows side and can make the PDFs.

## Decisions the design left open

**Pathlight**
1. **Home is `750`, so strangers cannot enter it.** The design's example (`~/demo`, "home ok", HIGH) would correctly be R8, Low, here. We do not change the home folder. `--assume-reachable` starts the path check at the scanned folder, and the report says so at the top. Default stays the full path from `/`. A2 and the demo use the flag. A3 does not.
2. **A1 without opening up the home folder.** The child process enters the test folder while still root, drops identity, then uses relative paths. The kernel and the predictor both judge only the folders inside the test tree.
3. **A1 is split so the predictor cannot see the answers:** build and snapshot (root), predict (normal user, snapshot only), ask the kernel (root), compare (normal user).
4. **ACL tests** write `system.posix_acl_access` with `os.setxattr`, so `setfacl` is not needed.
5. **Deleting through a higher folder.** If a grandparent is writable, a stranger can swap the whole parent. R3 looks at the direct folder only. R2 reports the grandparent. Listed as a limit.
6. **"Wide group" in R5** means more than 5 members, or the group `users`.
7. **R1 "script or program"** is judged by an execute bit or extension (`.sh .py .pl .rb .js`). We cannot tell a script from a program without opening it, so `can_run` means "has `x`", with a note that a script also needs `r`.
8. **`owner` and `group member` are worked out per file**, since each file has its own. They answer "who can do what" and give no risk findings: an owner changing their own file is not a risk. For a named user or `--uid`, rules skip files that user owns.
9. **Moving to another folder** is checked in A1 too, as an extra table: one random destination per file. A stranger can move a file into a sticky folder and then not be allowed to move it back, so the root parent process puts it back, not the child.

10. **What one command can re-create.** `run_all.py` cannot repeat human work (A2 answer sheet, A3 labels), so it reuses the saved files. Timings differ on each run, so reports are always built from the same saved run. A1 asks for the `sudo` password.
11. **Which SUID programs are normal (R4).** Three things must hold: the name is on a short list in `rules.py`, root owns the file, and a package installed it. A package alone is not enough, because someone may add SUID to a packaged program such as `bash`. The list was written before any A3 scan and is not changed to make A3 look better.
12. **App and website.** `pathlight/app.py` serves the app to this computer only, with a secret key, and never writes. `site/engine.js` repeats the rules of `access.py` so that a fix can be tried before it is real; `tests/engine.test.mjs` compares both on random trees. The website (`site/index.html`) shows the same app on an invented computer made by `site/make_sample.py`. The first landing page, the 3D house, is kept as `site/house.html`.

## Review focus

1. Scanning inside a private home: findings are Low, and the report says why. (Task 7)
2. File names with newlines or terminal escape codes: shown escaped, never raw. (Task 8)
3. File names containing HTML such as `<script>`: escaped in the HTML report. (Task 9)
4. Start folder is a link, is relative, contains `..`, or does not exist: resolved, or one clear error line. (Task 3)
5. A folder that cannot be opened: counted as "not checked", exit code still normal. (Task 3)

---

## Phase 1: access logic and scanner

### Task 1: Who may do what

**Files:** `pathlight/__init__.py`, `pathlight/access.py`, `tests/test_access.py`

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

- [x] Tests for one class only: mode 604 refuses a group member and allows a stranger; mode 077 refuses the owner.
- [x] Tests for the path: 666 in a 700 folder is not readable; 600 in a 777 folder is not readable but `can_delete` is true; folder with `w` but no `x` gives `can_delete` false.
- [x] Tests for sticky 1777: a stranger may not delete; the file owner, folder owner and uid 0 may.
- [x] Tests for root: reads and writes mode 000, but runs a file only if some `x` bit is set.
- [x] Tests for run and move: 644 does not run; 711 runs for a stranger; a move needs `w` and `x` on both folders; a sticky destination does not block moving in.
- [x] Test for ACL: `unsure` names the reason.
- [x] Implement, run `python3 -m unittest -v`, commit.

### Task 2: Refuse Windows folders

**Files:** `pathlight/mounts.py`, `tests/test_mounts.py`

**Produces:** `find_mount(path: str, mountinfo: str) -> Mount(point, fstype, options)`; `is_windows(mount: Mount) -> bool`

- [x] Tests use saved mountinfo text: `/mnt/c/x` (type `9p`, `aname=drvfs`) is Windows; `/home/a` on ext4 is not; the longest matching mount point wins; `/mnt/cat` does not match `/mnt/c`; `\040` in a mount point means a space.
- [x] Implement, test, commit.

### Task 3: Safe scanner

**Files:** `pathlight/scan.py`, `tests/test_scan.py`

**Consumes:** `Entry`, `find_mount`, `is_windows`
**Produces:**
```python
Item(path: str, folders: list[Entry], entry: Entry)
Stats(files, folders, links, others, acl, unreadable, vanished, other_filesystem: int)
scan(start: str, stats: Stats, assume_reachable: bool = False) -> Iterator[Item]
class ScanError(Exception)
```
- [x] Tests: links are reported but never followed; a link loop ends; names with spaces, newlines and invalid UTF-8 survive; a 000 folder adds 1 to `unreadable`; a file removed mid-scan adds 1 to `vanished`; an ACL file is counted.
- [x] Tests for the start folder: relative, `..` and link inputs are resolved with `os.path.realpath`; a missing folder or a Windows mount raises `ScanError` with a plain message.
- [x] Test: modes and owners of the whole tree are identical before and after a scan.
- [x] Implement with `os.scandir` and `lstat`, an explicit stack (deep folders must not hit the recursion limit), and `st_dev` to stay on one filesystem. Skip `/proc` and `/sys`. Commit.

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
- [x] Tests that need no root: same seed gives same plan; no plan holds an SUID or SGID bit; `build` refuses a folder it did not create itself (marker file) and refuses to run outside the home folder.
- [x] `ask` forks a child: `chdir` to the tree, `setgroups([])` or the member's group, `setgid`, `setuid`, then confirm with `getresuid` and by failing to regain uid 0.
- [x] Actions: open `O_RDONLY`; open `O_WRONLY` with no create or truncate flag; rename and rename back. Run is `os.access(path, os.X_OK)` in the child, after its real user ID has changed; nothing is run. Move goes to one random folder, and the root parent puts it back. Only `EACCES` and `EPERM` mean "no". Any other error stops the run.
- [x] Clean-up removes only the marked folder, also after a failure. Commit.

### Task 5: Experiment A1

**Files:** `experiments/a1.py`, `experiments/baseline.py`, `experiments/a1.sh`, `results/a1/`

**Consumes:** `check_access`, Task 4
**Produces:** `mode_only(target: Entry, who: Identity) -> dict`; `results/a1/raw.csv`, `results/a1/summary.json`

- [x] The baseline uses the right class at the file but ignores folders. It has no answer for delete or move, so those are shown separately, not mixed into one score.
- [x] Run 20 seeds, about 1,500 files, 3 identities. Report correct, false alarms and missed, per action and identity.
- [x] Prove the test can fail: `--break sticky`, `--break first-class`, `--break path` each switch off one rule in a copy of the predictor. Each must produce mismatches. Save to `results/a1/broken.json`.
- [ ] Code review. **CHECKPOINT.**

## Phase 3: rules, fixes, reports, A2 to A5

### Task 6: Known-good list
**Files:** `pathlight/system.py`, `tests/test_system.py`
**Produces:** `packaged(paths: list[str]) -> set[str]` (`dpkg -S`, asks for both `/bin` and `/usr/bin` spellings; empty set if there is no dpkg); `group_size(gid) -> int`; `owner_exists(uid) -> bool`; `group_exists(gid) -> bool`; `path_folders() -> set[str]`
- [x] Tests with a fake `dpkg` answer and with dpkg missing. Commit.

### Task 7: Rules R1 to R8
**Files:** `pathlight/rules.py`, `tests/test_rules.py`
**Consumes:** `Item`, `check_access`, Task 6
**Produces:** `Finding(rule, level, path, who, actions, proof, sentence, fix, warning, certainty, reason)`; `check(item, who, system) -> list[Finding]`
- [x] For each rule, one test that must fire and one look-alike that must not. Look-alikes: `/tmp` 1777, `/dev/null`, a 777 link, a socket, packaged `sudo`, `.ssh` at 755, a `.pub` key at 644.
- [x] R4 is Critical if strangers can write to it. R1 is Critical for scripts, programs and PATH folders.
- [x] R8 replaces R1, R2, R3 or R5 when a parent folder blocks access. It is never reported beside them for the same file.
- [x] An ACL on the path gives certainty `not fully checked` with the reason "has ACL, not fully evaluated". Totals keep the two kinds apart. Commit.

### Task 8: Sentences and fixes
**Files:** `pathlight/explain.py`, `tests/test_explain.py`
**Produces:** `explain(finding, item) -> Finding` with `sentence`, `fix`, `warning` filled in; `show(path) -> str` escapes control characters
- [x] Tests: `chmod o-w` and never a whole mode; `shlex.quote` on a name with spaces, a quote, `$(x)` and a leading `-`; no `-R` anywhere; each fix states what may stop working. Commit.

### Task 9: Output and demo folder
**Files:** `pathlight/report.py`, `pathlight/__main__.py`, `lab/demo_tree.py`, `tests/test_report.py`
**Produces:** `python -m pathlight FOLDER [--as stranger|owner|member|NAME] [--uid N --gids N,N] [--assume-reachable] [--json F] [--csv F] [--html F]`
- [x] Unknown names, or `--uid` together with `--as`, give one clear error line.
- [x] Every output starts with what was scanned, for whom, and how much could not be checked.
- [x] HTML: one offline file with totals, checked and skipped, search, level filter, path proof, copy button for fixes, CSV and JSON download. Names are escaped in the page and inside the embedded data (`</script>` in a name must not end the script). CSV cells starting with `= + - @` are made safe.
- [x] `demo_tree.py` builds one fixed folder with at least one finding for R1, R2, R3, R5, R7 and an ACL file. It needs no root.
- [x] frontend-design for the look, then Playwright clicks every control. Commit.

### Task 10: A2, planted mistakes
**Files:** `lab/plant.py`, `lab/PLANTING.md`, `experiments/a2.py`, `results/a2/`
- [ ] **Still open.** A first round used our own sheet (`lab/plant.py`) and the paper says so. **A teammate who did not write the rules** plants about 40 mistakes and 40 look-alikes and keeps the answer sheet out of the repository until Pathlight's output is saved.
- [x] Compare with a fair set of `find` commands written down in the script. Report precision, recall and a list of misses. Rules are not changed after seeing the sheet; if one is a real bug, both results are reported.

### Task 11: A3, A4, A5
**Files:** `experiments/a3.py`, `a4.py`, `a5.py`, `results/a3/` to `a5/`
- [ ] A3: scan `/etc`, `/usr` and home. Alert counts are done. Still open: 30 random alerts. **Two teammates** label them separately. Report agreement. Paths from home are masked before anything goes in a report.
- [x] A4: 1,000, 10,000 and 100,000 files, 5 runs each, first run shown apart.
- [x] A5: on a copy of the A2 folder, a lab script applies the fixes. Check the finding is gone and the owner can still use the file.
- [ ] Graphs. **CHECKPOINT.**

## Phase 5: reports

### Task 15: Paper
**Files:** `reports/build.py`, `reports/check_numbers.py`, `submission/`
- [x] Layout copied from the sample: A4, Times New Roman 10 pt, title 24 pt, two columns, margins 0.75 in top, 1 in bottom, 0.625 in sides, 9 pt abstract, 8 pt tables and references.
- [x] Open and check every reference before citing. Drop any that cannot be confirmed.
- [x] Title: "Linux File Permission Auditor: Path-Aware Checking Validated Against the Kernel".
- [ ] Names and emails as Vardan gives them. AI acknowledgment sentence approved first.
- [ ] Numbers come from `results/` by code. `check_numbers.py` fails if one does not match. PDFs, 4-6 and 2-4 pages. **CHECKPOINT.**

## Phase 6: understanding

### Task 16: Hand-over
**Files:** `README.md`, `docs/explain.md`, `docs/viva.md`, `docs/demo.md`, `docs/architecture.md` (one page), `run_all.py`
- [ ] `python3 run_all.py` does everything. `run_all.py tests|results|graphs|reports|submission` does one part.
- [ ] 25 viva questions, 4-minute demo, one area per member, then the quiz.
- [ ] Run `submission/` on a second laptop and go through design section 14 with output shown.
