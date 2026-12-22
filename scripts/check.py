"""Run Subtext's offline checks manually or as a Codex Stop hook."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

ROOT = Path(__file__).resolve().parents[1]
PYTHON = ".venv/bin/python"
FAST = (
    ("Python tests", PYTHON, "-m", "pytest", "-q", "-x"),
    ("Synthetic scoring", PYTHON, "-m", "subtext_eval", "fixtures/scoring.json"),
    ("Extension tests", "bun", "run", "test"),
)
FULL = (
    ("Python lock", "uv", "lock", "--check", "--offline", "--no-cache"),
    ("Bun lock", "bun", "install", "--frozen-lockfile", "--offline", "--dry-run"),
    ("Python lint", PYTHON, "-m", "ruff", "check", "."),
    ("Python format", PYTHON, "-m", "ruff", "format", "--check", "."),
    ("TypeScript", "bun", "run", "typecheck"),
    ("Extension build", "bun", "run", "build"),
    ("Website build", "bun", "run", "build:website"),
)


def verify(*, full: bool, quiet: bool):
    env = {
        **os.environ,
        "PATH": str(ROOT / ".tools/bin") + os.pathsep + os.environ.get("PATH", ""),
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONHASHSEED": "0",
        "UV_OFFLINE": "1",
        "TZ": "UTC",
    }
    # Leave time to send Codex valid JSON before the hook's 30-second timeout.
    deadline = monotonic() + (120 if full else 20)
    for name, *command in FAST + (FULL if full else ()):
        if not quiet:
            print(f"$ {' '.join(command)}", flush=True)
        try:
            subprocess.run(
                command,
                cwd=ROOT,
                env=env,
                check=True,
                timeout=max(0, deadline - monotonic()),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL if quiet else None,
                stderr=subprocess.DEVNULL if quiet else None,
            )
        except OSError:
            return f"{name} could not start. Check {command[0]} and the setup steps in AGENTS.md."
        except subprocess.TimeoutExpired:
            return f"{name} timed out."
        except subprocess.CalledProcessError as error:
            return f"{name} failed (exit {error.returncode})."
    return None


def on_stop(event):
    if (
        not isinstance(event, dict)
        or event.get("hook_event_name") != "Stop"
        or not isinstance(event.get("stop_hook_active"), bool)
    ):
        return {"systemMessage": "Invalid Stop event. Subtext checks did not run."}
    failure = verify(full=False, quiet=True)
    if not failure:
        return {}

    # A block reason becomes a prompt. Never include raw test output or page text.
    message = f"{failure} Run python3 scripts/check.py for details."
    if event["stop_hook_active"]:
        return {"systemMessage": f"Subtext checks still failing. {message}"}
    return {
        "decision": "block",
        "reason": f"{message} Fix the regression within scope and rerun. Report any blocker.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--full", action="store_true", help="Also check locks, lint, types and build")
    mode.add_argument("--hook", action="store_true", help="Read a Codex Stop event on stdin")
    args = parser.parse_args()
    if args.hook:
        try:
            event = json.load(sys.stdin)
        except ValueError:
            event = None
        print(json.dumps(on_stop(event)))
        return 0

    failure = verify(full=args.full, quiet=False)
    if failure:
        print(failure, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
