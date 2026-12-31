# Operating Systems PBL, Team 12

Woxsen University, second year B.Tech. Two pieces of work:

- **PBL 12, Linux File Permission Auditor (PermGuard).** A read-only tool that works out who can
  really read, change or delete a file. It checks every folder on the way to the file, not only the
  file's own mode. We test its answers against the Linux kernel.
- **Case Study 6, Warehouse robots at a standstill (Gridlock Lab).** A small simulation of robots
  that block each other, used to compare ways of handling deadlock. Not started yet.

## What works today

| Part | State |
|---|---|
| Access rules, scanner | done |
| Experiment A1: our answers against the kernel | done, results in `results/a1/` |
| Risk rules, fixes, reports | in progress |
| Warehouse simulation and page | to do |

## Run the tests

Needs Linux (or WSL2) and Python 3.11 or newer. Keep the folder in your Linux home, not under
`/mnt/c`: Windows drives do not hold real Linux permissions.

```
python3 -m unittest
```

Three tests need root, because they switch to other user numbers. Without root they are skipped.

The full plan is in `docs/plan.md`.
