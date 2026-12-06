"""Desktop (production) entrypoint, launched as a sidecar by the Tauri shell.

Contract with the shell (all via environment variables, nothing on the command line):
  LACS_MODE=production        required in a source run; implied in a frozen build
  LACS_WORKSPACE_ROOT=<dir>   required; the Tauri app data dir (never inside the bundle)
  LACS_PORT=0                 optional; 0 = pick a free port (default 8765 otherwise)
  LACS_PARENT_PID=<pid>       optional; exit when this process disappears
  LACS_WATCH_STDIN=1          optional; exit when stdin reaches EOF (the shell holds the write end)
  LACS_FFMPEG_PATH / LACS_FFPROBE_PATH  optional absolute paths; see app.core.paths.resolve_tool

Stdout carries exactly one line the shell parses once the server accepts connections: `LACS_READY port=<n>`.
Logs go to stderr and <workspace>/logs/backend.log. SIGTERM/SIGINT, parent death and stdin EOF all lead to a
graceful uvicorn shutdown that cancels renders and terminates ffmpeg children; a hard deadline backs it up.
"""

import contextlib
import logging
import multiprocessing
import os
import socket
import sys
import threading
import time

import uvicorn

from app.core.config import Settings, get_settings
from app.infrastructure import processes
from app.main import create_app

log = logging.getLogger("app.desktop")
FORCE_EXIT_AFTER = 10.0  # seconds between a shutdown request and a hard exit
POLL_INTERVAL = 1.0


def ready_line(port: int) -> str:
    return f"LACS_READY port={port}"


def bind_socket(host: str, port: int) -> socket.socket:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))  # port 0 -> OS picks a free port
    return sock


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def request_shutdown(server: uvicorn.Server, reason: str, force_after: float = FORCE_EXIT_AFTER) -> None:
    if server.should_exit:
        return
    log.warning("Shutting down: %s", reason)
    server.should_exit = True

    def _force() -> None:
        time.sleep(force_after)
        log.error("Graceful shutdown timed out; forcing exit")
        processes.terminate_all(grace=1.0)
        os._exit(1)

    threading.Thread(target=_force, daemon=True, name="force-exit").start()


def watch_parent(
    server: uvicorn.Server, parent_pid: int, interval: float = POLL_INTERVAL
) -> threading.Thread:
    def _loop() -> None:
        while not server.should_exit:
            if not pid_alive(parent_pid):
                request_shutdown(server, f"parent process {parent_pid} is gone")
                return
            time.sleep(interval)

    t = threading.Thread(target=_loop, daemon=True, name="parent-watchdog")
    t.start()
    return t


def watch_stdin(server: uvicorn.Server, fd: int = 0) -> threading.Thread:
    def _loop() -> None:
        try:
            while os.read(fd, 4096):
                pass
        except OSError:
            pass
        request_shutdown(server, "stdin closed")

    t = threading.Thread(target=_loop, daemon=True, name="stdin-watchdog")
    t.start()
    return t


def announce_when_started(server: uvicorn.Server, port: int, out=None) -> threading.Thread:
    def _loop() -> None:
        while not server.started and not server.should_exit:
            time.sleep(0.05)
        if server.started:
            stream = out or sys.stdout
            stream.write(ready_line(port) + "\n")
            stream.flush()

    t = threading.Thread(target=_loop, daemon=True, name="ready-announcer")
    t.start()
    return t


def build_server(settings: Settings, sock: socket.socket) -> uvicorn.Server:
    config = uvicorn.Config(
        create_app(settings),
        log_level=settings.log_level.lower(),
        log_config=None,  # keep root logging from app.core.logging; no tty assumptions when frozen
        loop="asyncio",
        http="h11",
        ws="none",
    )
    return uvicorn.Server(config)


def main() -> None:
    multiprocessing.freeze_support()  # no-op outside PyInstaller
    os.environ.setdefault("LACS_MODE", "production")
    settings = get_settings()
    sock = bind_socket(settings.host, settings.port)
    port = sock.getsockname()[1]
    server = build_server(settings, sock)
    if (pp := os.environ.get("LACS_PARENT_PID", "").strip()).isdigit():
        watch_parent(server, int(pp))
    if os.environ.get("LACS_WATCH_STDIN") == "1":
        watch_stdin(server)
    announce_when_started(server, port)
    try:
        server.run(sockets=[sock])
    finally:
        processes.terminate_all(grace=2.0)
        with contextlib.suppress(OSError):
            sock.close()


if __name__ == "__main__":
    main()
