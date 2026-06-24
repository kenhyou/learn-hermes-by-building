#!/usr/bin/env python3
"""LBI progress checker — ships with the Learn Hermes by Building template.

Run it any time to see which curriculum phase you are on and what to do next:

    python .lbi/check_progress.py                  # run phase tests, show status
    python .lbi/check_progress.py --status         # show status, don't run tests
    python .lbi/check_progress.py --mark-done phase-3   # mentor: record completion

Design
------
- The phase list is authoritative in ``.lbi/progress.template.json`` (tracked).
- Your live state lives in ``.lbi/progress.json`` (git-ignored), created from
  the template on first run.
- ``test_passed`` is *objective*: it runs ``workspace/tests/test_<phase>.py``.
- ``status`` (not_started / in_progress / done) is set by the mentor LLM AFTER
  the comprehension check (see docs/LBI_guidelines.md §7). A passing test is
  necessary but NOT sufficient, so use ``--mark-done`` to record a phase done.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

LBI_DIR = Path(__file__).resolve().parent
ROOT = LBI_DIR.parent
TEMPLATE = LBI_DIR / "progress.template.json"
PROGRESS = LBI_DIR / "progress.json"
TESTS_DIR = ROOT / "workspace" / "tests"

SYMBOL = {"done": "[x]", "in_progress": "[~]", "not_started": "[ ]"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_progress() -> dict:
    if PROGRESS.exists():
        with open(PROGRESS, encoding="utf-8") as f:
            return json.load(f)
    with open(TEMPLATE, encoding="utf-8") as f:
        data = json.load(f)
    save_progress(data)
    return data


def save_progress(data: dict) -> None:
    with open(PROGRESS, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")


def test_file_for(phase_id: str) -> Path:
    # phase-3 -> test_phase3.py ; phase-opt-mcp -> test_phase_opt_mcp.py
    m = re.fullmatch(r"phase-(\d+)", phase_id)
    if m:
        return TESTS_DIR / f"test_phase{m.group(1)}.py"
    stem = phase_id.replace("-", "_")
    return TESTS_DIR / f"test_{stem}.py"


def run_test(phase_id: str) -> str:
    """Return one of: 'pass', 'fail', 'missing', 'no-runner'."""
    test = test_file_for(phase_id)
    if not test.exists():
        return "missing"
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", str(test), "-q"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return "no-runner"
    if proc.returncode == 0:
        return "pass"
    if proc.returncode == 5:  # pytest exit code: no tests collected
        return "missing"
    return "fail"


def check(update: bool = True) -> dict:
    data = load_progress()
    for ph in data["phases"]:
        if not update:
            continue
        result = run_test(ph["id"])
        if result == "pass":
            ph["test_passed"] = True
            if ph["status"] == "not_started":
                ph["status"] = "in_progress"
        elif result == "fail":
            ph["test_passed"] = False
            if ph["status"] == "not_started":
                ph["status"] = "in_progress"
        # 'missing' / 'no-runner' -> leave status/test_passed as-is
        ph["last_check"] = _now()
    if update:
        save_progress(data)
    return data


def mark_done(phase_id: str) -> None:
    data = load_progress()
    for ph in data["phases"]:
        if ph["id"] == phase_id:
            if not ph.get("test_passed"):
                print(
                    f"!  {phase_id}: acceptance test has not passed yet. Confirm "
                    f"the test AND the comprehension check (Guidelines §7) first."
                )
            ph["status"] = "done"
            ph["updated"] = _now()
            save_progress(data)
            print(f"[x] {phase_id} marked done.")
            return
    print(f"Unknown phase id: {phase_id}")


def show(data: dict) -> None:
    print("\nLBI progress - Hermes Agent curriculum (docs/LBI_roadmap.md)")
    print("-" * 64)
    current = None
    for ph in data["phases"]:
        sym = SYMBOL.get(ph["status"], "[?]")
        test = "test:pass" if ph.get("test_passed") else "test:--  "
        print(f"  {sym} {ph['id']:<14} {ph['status']:<12} {test}  {ph['title']}")
        if current is None and ph["status"] != "done":
            current = ph
    print("-" * 64)
    if current is None:
        print("All core phases done. Continue with optional extensions (phase-opt-*).")
    else:
        print(f"-> Current: {current['id']} - {current['title']}")
        print(f"   Next: open docs/LBI_roadmap.md and follow '{current['id']}'.")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="LBI progress checker")
    parser.add_argument(
        "--status", action="store_true", help="show status without running tests"
    )
    parser.add_argument(
        "--mark-done", metavar="PHASE_ID", help="mentor: record a phase complete"
    )
    args = parser.parse_args()

    if args.mark_done:
        mark_done(args.mark_done)
        return

    data = check(update=not args.status)
    show(data)


if __name__ == "__main__":
    main()
