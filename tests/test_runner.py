#!/usr/bin/env python3
"""Cross-platform smoke tests for scripts/agy_image.py.

Runs the real runner against a fake `agy` executable, so no generation and no
agy login are needed. Typical run: ~10 s.

    python -m unittest discover -s tests -v

Works on Windows, macOS and Linux. Needs Pillow (same as the runner).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "scripts" / "agy_image.py"

FAKE_AGY = '''\
import os, sys, time

mode = os.environ.get("AGY_FAKE_MODE", "write")
open(os.environ["AGY_FAKE_PID"], "w").write(str(os.getpid()))
sys.stderr.write("fake agy argv: %s\\n" % " ".join(sys.argv[1:]))

if mode == "fail":
    sys.stderr.write("error: HTTP 503 No capacity available\\n")
    raise SystemExit(1)
if mode == "never":
    time.sleep(120)
    raise SystemExit(0)

time.sleep(1)
brain = os.environ["AGY_BRAIN_DIR"]
os.makedirs(os.path.join(brain, "session-1"), exist_ok=True)
from PIL import Image

Image.new("RGB", (64, 48), (10, 20, 30)).save(os.path.join(brain, "session-1", "img.jpg"), "JPEG")
sys.stderr.write("image written\\n")
time.sleep(120)  # a polish pass the runner is supposed to stop
'''

SHIM_POSIX = '#!/bin/sh\nexec "$AGY_FAKE_PYTHON" "$AGY_FAKE_SCRIPT" "$@"\n'
SHIM_WINDOWS = '@echo off\r\n"%AGY_FAKE_PYTHON%" "%AGY_FAKE_SCRIPT%" %*\r\n'


def _is_alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


class RunnerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(prefix="agy-image-test-")
        self.root = Path(self.tmp.name)
        self.bin = self.root / "bin"
        self.brain = self.root / "brain"
        self.out = self.root / "out"
        for directory in (self.bin, self.brain, self.out):
            directory.mkdir()
        self.fake = self.root / "fake_agy.py"
        self.fake.write_text(FAKE_AGY, encoding="utf-8")
        self.pid_file = self.root / "agy.pid"
        if os.name == "nt":
            shim = self.bin / "agy.cmd"
            shim.write_text(SHIM_WINDOWS, encoding="utf-8")
        else:
            shim = self.bin / "agy"
            shim.write_text(SHIM_POSIX, encoding="utf-8")
            shim.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": str(self.bin) + os.pathsep + os.environ.get("PATH", ""),
            "AGY_BRAIN_DIR": str(self.brain),
            "AGY_FAKE_SCRIPT": str(self.fake),
            "AGY_FAKE_PYTHON": sys.executable,
            "AGY_FAKE_PID": str(self.pid_file),
        }

    def tearDown(self) -> None:
        pid_file = self.pid_file
        if pid_file.exists():
            pid = int(pid_file.read_text() or 0)
            if pid and _is_alive(pid):
                try:
                    os.kill(pid, 9)
                except OSError:
                    pass
        self.tmp.cleanup()

    def run_runner(self, target: Path, timeout: int = 20, mode: str = "write") -> tuple[dict, float]:
        env = {**self.env, "AGY_FAKE_MODE": mode}
        started = time.monotonic()
        proc = subprocess.run(
            [sys.executable, str(RUNNER), "Call generate_image exactly once.", str(target), str(timeout)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        return json.loads(proc.stdout.strip().splitlines()[-1]), time.monotonic() - started

    def test_png_success_stops_agy(self) -> None:
        target = self.out / "a.png"
        result, _ = self.run_runner(target)
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["dimensions"], "64x48")
        self.assertTrue(target.is_file())
        self.assertEqual(target.read_bytes()[:4], b"\x89PNG")
        self.assertFalse(_is_alive(int(self.pid_file.read_text())), "agy was left running")

    def test_jpg_into_new_directory(self) -> None:
        target = self.out / "deep dir" / "böyle.jpg"
        result, _ = self.run_runner(target)
        self.assertEqual(result["status"], "ok", result)
        self.assertTrue(target.is_file())

    def test_relative_target_is_rejected(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(RUNNER), "p", "relative.png", "5"],
            capture_output=True,
            text=True,
            env={**self.env, "AGY_FAKE_MODE": "write"},
            check=False,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("absolute", json.loads(proc.stdout)["error"])

    def test_failure_reports_agy_tail(self) -> None:
        result, _ = self.run_runner(self.out / "c.png", timeout=5, mode="fail")
        self.assertEqual(result["status"], "error")
        self.assertIn("503", result["agy_tail"])
        self.assertIn("capacity", result.get("hint", ""))

    def test_timeout_is_bounded_and_leaves_nothing(self) -> None:
        _, elapsed = self.run_runner(self.out / "d.png", timeout=2, mode="never")
        self.assertLess(elapsed, 30, "runner ignored its time budget")
        pid = int(self.pid_file.read_text())
        self.assertFalse(_is_alive(pid), "agy survived the timeout")


if __name__ == "__main__":
    unittest.main()
