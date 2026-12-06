"""Desktop/sidecar mode: config guard, port announcement, watchdogs, signal handling, child cleanup."""

import json
import os
import signal
import subprocess
import sys
import textwrap
import time
import urllib.request
from pathlib import Path

import pytest

from app.core import paths
from app.core.config import Settings
from app.desktop import pid_alive, ready_line
from app.infrastructure import processes

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _env(tmp_path, **extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith("LACS_")}
    env.update(
        LACS_MODE="production",
        LACS_WORKSPACE_ROOT=str(tmp_path / "appdata"),
        LACS_PORT="0",
        LACS_LOG_LEVEL="WARNING",
        PYTHONUNBUFFERED="1",
    )
    env.update(extra)
    return env


def _start(tmp_path, **extra) -> subprocess.Popen:
    return subprocess.Popen(
        [sys.executable, "-m", "app.desktop"],
        cwd=BACKEND_DIR,
        env=_env(tmp_path, **extra),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _read_port(proc: subprocess.Popen) -> int:
    line = proc.stdout.readline().strip()
    if not line:
        proc.wait(timeout=10)
    assert line.startswith("LACS_READY port="), (line, proc.returncode, proc.stderr.read()[-2000:])
    port = int(line.split("=", 1)[1])
    assert port > 0
    return port


def _wait_exit(proc: subprocess.Popen, timeout=15):
    return proc.wait(timeout=timeout)


def _wait_dead(pid: int, timeout=15) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if not pid_alive(pid):
            return True
        time.sleep(0.2)
    return False


@pytest.fixture
def sidecar(tmp_path):
    procs: list[subprocess.Popen] = []

    def start(**extra):
        p = _start(tmp_path, **extra)
        procs.append(p)
        return p

    yield start
    for p in procs:
        if p.poll() is None:
            p.kill()
            p.wait()


# ---- config ---------------------------------------------------------------
def test_production_requires_explicit_workspace():
    with pytest.raises(ValueError, match="LACS_WORKSPACE_ROOT"):
        Settings(mode="production", _env_file=None)


def test_production_rejects_relative_workspace():
    with pytest.raises(ValueError, match="absolute"):
        Settings(mode="production", workspace_root=Path("relative/dir"), _env_file=None)


def test_production_accepts_explicit_workspace(tmp_path):
    s = Settings(mode="production", workspace_root=tmp_path, _env_file=None)
    assert s.resolved_database_url == f"sqlite:///{(tmp_path / 'studio.db').resolve()}"


def test_dev_mode_keeps_repo_default():
    s = Settings(mode="dev", _env_file=None)
    assert s.workspace_root.name == "workspace" and s.port == 8765


def test_frozen_workspace_inside_bundle_rejected(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "bundle"), raising=False)
    with pytest.raises(ValueError, match="bundle"):
        Settings(workspace_root=tmp_path / "bundle" / "ws", _env_file=None)
    assert Settings(workspace_root=tmp_path / "data", _env_file=None).mode == "production"


# ---- paths ----------------------------------------------------------------
def test_bundle_dir_source_has_alembic():
    assert (paths.bundle_dir() / "alembic" / "env.py").is_file()
    assert (paths.bundle_dir() / "alembic.ini").is_file()


def test_bundle_dir_frozen_uses_meipass(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    assert paths.bundle_dir() == tmp_path


def test_resolve_tool_explicit_path_untouched():
    assert paths.resolve_tool("ffmpeg", "/some/where/ffmpeg") == "/some/where/ffmpeg"


def test_resolve_tool_finds_extra_dirs_when_not_on_path(tmp_path, monkeypatch):
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", "/nonexistent")
    monkeypatch.setattr(paths, "EXTRA_TOOL_DIRS", (str(tmp_path),))
    assert paths.resolve_tool("ffmpeg", "ffmpeg") == str(fake)
    assert paths.resolve_tool("definitely-missing-tool") == "definitely-missing-tool"


# ---- child registry -------------------------------------------------------
def test_terminate_all_kills_registered_children():
    p = subprocess.Popen(["sleep", "60"])
    processes.register(p)
    assert processes.terminate_all(grace=2.0) == 1
    assert p.poll() is not None
    processes.unregister(p)


# ---- real subprocess behaviour -------------------------------------------
def test_ready_line_format():
    assert ready_line(1234) == "LACS_READY port=1234"


def test_sidecar_announces_port_and_serves_health(sidecar, tmp_path):
    proc = sidecar()
    port = _read_port(proc)
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=10) as r:
        assert json.load(r)["status"] == "ok"
    assert (tmp_path / "appdata" / "studio.db").is_file()  # data lives in the injected workspace
    proc.send_signal(signal.SIGTERM)
    assert _wait_exit(proc) is not None


def test_sidecar_refuses_to_start_without_workspace(tmp_path):
    env = _env(tmp_path)
    del env["LACS_WORKSPACE_ROOT"]
    p = subprocess.run(
        [sys.executable, "-m", "app.desktop"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert p.returncode != 0 and "LACS_WORKSPACE_ROOT" in p.stderr


def test_sidecar_exits_on_stdin_eof(sidecar):
    proc = sidecar(LACS_WATCH_STDIN="1")
    _read_port(proc)
    proc.stdin.close()
    assert _wait_exit(proc) == 0


def test_sidecar_ignores_stdin_eof_unless_enabled(sidecar):
    proc = sidecar()
    _read_port(proc)
    proc.stdin.close()
    time.sleep(2)
    assert proc.poll() is None


def test_sidecar_exits_when_parent_dies(tmp_path):
    """Parent (an intermediary python) is SIGKILLed; the sidecar must notice via LACS_PARENT_PID and exit."""
    script = textwrap.dedent(
        """
        import os, subprocess, sys
        env = dict(os.environ, LACS_PARENT_PID=str(os.getpid()))
        p = subprocess.Popen([sys.executable, "-m", "app.desktop"], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True)
        line = p.stdout.readline()
        print(p.pid, flush=True)
        import time; time.sleep(120)
        """
    )
    parent = subprocess.Popen(
        [sys.executable, "-c", script], cwd=BACKEND_DIR, env=_env(tmp_path), stdout=subprocess.PIPE, text=True
    )
    child_pid = int(parent.stdout.readline())
    try:
        assert pid_alive(child_pid)
        parent.kill()
        parent.wait()
        assert _wait_dead(child_pid, 20), "sidecar outlived its parent"
    finally:
        if pid_alive(child_pid):
            os.kill(child_pid, signal.SIGKILL)
