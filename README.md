# Right of Way

Two operating-system questions that turn out to be the same one: **who may pass, and who is stuck?**

**Pathlight** looks at files. Most checks read one file's permissions and stop there. Linux checks
every folder on the way, so Pathlight does too. It tells you who can really read, change or delete
a file. It only reads, and its answers are tested against the Linux kernel.

**Gridlock Lab** looks at robots. On a warehouse floor each robot holds its square until the next
one is free. Sometimes four of them wait for each other and nothing ever moves again. That is a
deadlock, and the lab compares five ways of dealing with it.

| | Pathlight | Gridlock Lab |
|---|---|---|
| Asks | Can this person get to this file? | Can this robot get to its goal? |
| Blocked by | A closed folder on the way | A robot on the next square |
| Idea behind it | Access control | Deadlock |
| Report | Linux File Permission Auditor | Warehouse Robots at a Standstill |

## Run it

You need Linux or WSL2 and Python 3.11 or newer. Keep the folder in your Linux home, not under
`/mnt/c`, because Windows drives do not hold real Linux permissions.

```
python3 -m unittest
```

Three tests need root and are skipped without it.

## Made by

G.J.Chandrasekhar Reddy, G.Abhinav, Vardan Desai and Sufiyan Naveed

The plan is in `docs/plan.md` and the measured results are in `results/`.
