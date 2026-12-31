"""Which code and machine made a result."""
import os
import platform
import subprocess
from datetime import datetime


def about_this_run():
    here = os.path.dirname(os.path.abspath(__file__))
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=here)
    return {"commit": commit.stdout.strip(), "finished": datetime.now().isoformat(timespec="seconds"),
            "python": platform.python_version(), "kernel": platform.release()}
