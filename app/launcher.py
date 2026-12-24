from __future__ import annotations

import os
import subprocess
import sys
from typing import Sequence


def launch_detached(
    program: str,
    args: Sequence[str] | None = None,
    cwd: str | None = None,
) -> subprocess.Popen:
    """Start a process that survives the termination of TermDock."""
    cmd = [program] + list(args or [])
    kwargs = {
        "cwd": cwd,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if sys.platform == "win32":
        # DETACHED_PROCESS prevents hidden PowerShell scripts (-File) from running
        # at all on some Windows configurations; CREATE_NO_WINDOW keeps them hidden
        # while still allowing the child to survive the parent's exit.
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
        kwargs["creationflags"] = flags
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(cmd, **kwargs)


def current_executable_command() -> tuple[str, list[str], str]:
    """Return (program, args, cwd) to relaunch TermDock in the same mode."""
    if getattr(sys, "frozen", False):
        program = os.path.abspath(sys.executable)
        return program, list(sys.argv[1:]), os.path.dirname(program)
    main_py = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "main.py"))
    return sys.executable, [main_py] + list(sys.argv[1:]), os.path.dirname(main_py)
