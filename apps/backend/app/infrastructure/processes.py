"""Registry of child processes (ffmpeg) so shutdown paths can terminate them and leave no orphans."""

import subprocess
import threading
import time

_lock = threading.Lock()
_children: set[subprocess.Popen] = set()


def register(proc: subprocess.Popen) -> None:
    with _lock:
        _children.add(proc)


def unregister(proc: subprocess.Popen) -> None:
    with _lock:
        _children.discard(proc)


def terminate_all(grace: float = 3.0) -> int:
    """SIGTERM every running child, then SIGKILL stragglers after `grace` seconds. Returns how many were running."""
    with _lock:
        running = [p for p in _children if p.poll() is None]
    for p in running:
        try:
            p.terminate()
        except OSError:
            pass
    deadline = time.monotonic() + grace
    for p in running:
        try:
            p.wait(timeout=max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            try:
                p.kill()
            except OSError:
                pass
    return len(running)
