#!/usr/bin/env python3
"""agy_image.py — one-shot image generation/editing through the agy CLI.

Cross-platform runner: Windows, macOS and Linux.
Usage: python agy_image.py "<prompt>" "<absolute target path>" [timeout_seconds]

Prints exactly one JSON line on stdout:
  {"status":"ok","target":"...","source":"...","dimensions":"WxH","elapsed":N,"attempts":N}
  {"status":"error","error":"...","agy_tail":"...","attempts":N}
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}
SAVE_FORMATS = {
    ".png": "PNG",
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".webp": "WEBP",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
}
POLL_SECONDS = 1.0
STABLE_POLLS = 3
WATCH_GRACE_SECONDS = 15
MAX_ATTEMPTS = 2


def emit(payload: dict, code: int = 0) -> None:
    """Print the single JSON line result and exit."""
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    raise SystemExit(code)


def brain_dir() -> Path:
    """agy's brain folder: ~/.gemini/antigravity-cli/brain, overridable with AGY_BRAIN_DIR."""
    override = os.environ.get("AGY_BRAIN_DIR") or os.environ.get("AGY_BRAIN")
    if override:
        return Path(override).expanduser()
    return Path.home() / ".gemini" / "antigravity-cli" / "brain"


def newest_image(brain: Path, since: float, exclude: set) -> Path | None:
    """Newest image file under brain written at or after `since`, skipping `exclude`."""
    best: Path | None = None
    best_mtime = -1.0
    stack = [brain]
    while stack:
        directory = stack.pop()
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(Path(entry.path))
                            continue
                        if not entry.is_file(follow_symlinks=False):
                            continue
                        if os.path.splitext(entry.name)[1].lower() not in IMAGE_SUFFIXES:
                            continue
                        stat = entry.stat()
                    except OSError:
                        continue
                    path = Path(entry.path)
                    if path in exclude or stat.st_mtime < since:
                        continue
                    if stat.st_mtime > best_mtime:
                        best, best_mtime = path, stat.st_mtime
        except OSError:
            continue
    return best


def stop_process(proc: subprocess.Popen) -> None:
    """Kill agy and anything it spawned, then reap it.

    A plain terminate() only signals agy itself: its own child processes (the
    polish-pass steps this skill exists to prevent) would keep running.
    """
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
        except OSError:
            try:
                proc.terminate()
            except OSError:
                pass
    try:
        proc.wait(timeout=3)
        return
    except subprocess.TimeoutExpired:
        pass
    if os.name == "nt":
        try:
            proc.kill()
        except OSError:
            pass
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except OSError:
            try:
                proc.kill()
            except OSError:
                pass
    try:
        proc.wait(timeout=3)
    except (OSError, subprocess.TimeoutExpired):
        pass


def run_once(prompt: str, timeout: int, brain: Path, exclude: set, overall_deadline: float) -> tuple[Path | None, str]:
    """Run agy once, watch the brain folder, return (image or None, log path)."""
    fd, log_path = tempfile.mkstemp(prefix="agy-image-", suffix=".log")
    os.close(fd)
    started = time.time()
    cmd = [
        "agy",
        "--dangerously-skip-permissions",
        "--effort",
        "low",
        "--print-timeout",
        f"{timeout}s",
        "--print",
        prompt,
    ]
    found: Path | None = None
    with open(log_path, "wb") as log:
        try:
            proc = subprocess.Popen(
                cmd,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                start_new_session=os.name != "nt",
            )
        except OSError:
            return None, log_path
        deadline = min(overall_deadline, time.monotonic() + timeout + WATCH_GRACE_SECONDS)
        last = None
        stable = 0
        while proc.poll() is None:
            candidate = newest_image(brain, started - 1.0, exclude)
            if candidate is not None:
                try:
                    key = (candidate, candidate.stat().st_size)
                except OSError:
                    key = (candidate, -1)
                stable = stable + 1 if key == last else 0
                last = key
                if stable >= STABLE_POLLS:
                    found = candidate
                    stop_process(proc)
                    break
            if time.monotonic() > deadline:
                stop_process(proc)
                break
            time.sleep(POLL_SECONDS)
        if proc.poll() is None:
            stop_process(proc)
    if found is None:
        # agy can exit right after writing: take whatever appeared during this run.
        found = newest_image(brain, started - 1.0, exclude)
    return found, log_path


def copy_image(source: Path, target: Path) -> tuple[bool, str]:
    """Validate `source` with Pillow, convert it, and write it to `target`."""
    try:
        from PIL import Image
    except ImportError:
        return False, "Pillow missing: install it with `python -m pip install pillow`"
    try:
        with Image.open(source) as probe:
            probe.verify()
        with Image.open(source) as image:
            image.load()
            width, height = image.size
            frame = image if image.mode in ("RGB", "L") else image.convert("RGB")
            image_format = SAVE_FORMATS.get(target.suffix.lower(), "PNG")
            if image_format == "JPEG":
                frame.save(target, "JPEG", quality=95)
            else:
                frame.save(target, image_format)
        return True, f"{width}x{height}"
    except Exception as exc:  # Pillow raises many unrelated types on a partial file
        return False, f"{type(exc).__name__}: {exc}"


def log_tail(log_path: str) -> str:
    try:
        with open(log_path, "rb") as handle:
            data = handle.read()
    except OSError:
        return ""
    text = data.decode("utf-8", "replace")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return " ".join(lines[-3:])[:400]


def main(argv: list[str]) -> None:
    if len(argv) == 2 and argv[1] in ("-h", "--help"):
        sys.stdout.write(__doc__ or "")
        return
    if len(argv) < 3:
        emit({"status": "error", "error": "usage: agy_image.py <prompt> <absolute target path> [timeout]"}, 2)

    prompt = argv[1]
    target = Path(argv[2])
    try:
        timeout = int(argv[3]) if len(argv) > 3 else 300
    except ValueError:
        emit({"status": "error", "error": "timeout must be an integer number of seconds"}, 2)

    if not target.is_absolute():
        emit({"status": "error", "error": "target path must be absolute"}, 2)
    try:
        import PIL  # noqa: F401  (preflight: give a clear message, not a traceback)
    except ImportError:
        emit({"status": "error", "error": "Pillow is not installed; run `python -m pip install pillow`"}, 2)
    if shutil.which("agy") is None:
        emit(
            {
                "status": "error",
                "error": "agy is not on PATH; install it and run `agy login` (Windows: check agy.exe is on PATH)",
            },
            2,
        )
    brain = brain_dir()
    if not brain.is_dir():
        emit(
            {
                "status": "error",
                "error": f"agy brain folder not found: {brain}; run `agy --version` once, or set AGY_BRAIN_DIR",
            },
            2,
        )
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        emit({"status": "error", "error": f"cannot create {target.parent}: {exc}"}, 2)

    started = time.time()
    overall_deadline = time.monotonic() + timeout + WATCH_GRACE_SECONDS
    tried: set = set()
    tail = ""
    attempts_run = 0
    for attempt in range(1, MAX_ATTEMPTS + 1):
        if time.monotonic() >= overall_deadline:
            break
        attempts_run = attempt
        source, log_path = run_once(prompt, timeout, brain, tried, overall_deadline)
        try:
            if source is not None and source.is_file():
                # The file may still be flushing: retry the decode for a few seconds.
                for _ in range(6):
                    ok, info = copy_image(source, target)
                    if ok:
                        emit(
                            {
                                "status": "ok",
                                "target": str(target),
                                "source": str(source),
                                "dimensions": info,
                                "elapsed": int(time.time() - started),
                                "attempts": attempt,
                            }
                        )
                    time.sleep(1)
                tail = f"{info} (copy failed for {source})"
                tried.add(source)
            else:
                tail = log_tail(log_path)
        finally:
            try:
                os.unlink(log_path)
            except OSError:
                pass

    hint = ""
    if "503" in tail or "capacity" in tail.lower():
        hint = "image model capacity, not your connection; retry in 10-60 s"
    payload = {
        "status": "error",
        "error": "no valid image produced",
        "agy_tail": tail,
        "attempts": attempts_run,
        "elapsed": int(time.time() - started),
    }
    if hint:
        payload["hint"] = hint
    emit(payload, 1)


if __name__ == "__main__":
    main(sys.argv)
