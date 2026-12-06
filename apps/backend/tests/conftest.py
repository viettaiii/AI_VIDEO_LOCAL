import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

HAS_FFMPEG = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg/ffprobe not installed")


@pytest.fixture
def settings(tmp_path):
    return Settings(workspace_root=tmp_path / "ws", _env_file=None)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def media(tmp_path):
    """Small real media files generated with ffmpeg."""
    if not HAS_FFMPEG:
        return {}
    out = {}

    def run(name, *args):
        p = tmp_path / name
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *args, str(p)], check=True)
        out[name] = p

    run("red.png", "-f", "lavfi", "-i", "color=c=red:s=320x240", "-frames:v", "1")
    run("blue.jpg", "-f", "lavfi", "-i", "color=c=blue:s=200x300", "-frames:v", "1")
    run("voice.wav", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5")
    run("music.mp3", "-f", "lavfi", "-i", "sine=frequency=220:duration=1")
    return out


def upload(client, project_id, path):
    with path.open("rb") as f:
        return client.post(f"/api/projects/{project_id}/assets", files={"file": (path.name, f)})


def wait_task(client, task_id, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        t = client.get(f"/api/tasks/{task_id}").json()
        if t["status"] in ("COMPLETED", "FAILED", "CANCELLED"):
            return t
        time.sleep(0.2)
    raise AssertionError("task timed out")


@pytest.fixture
def project(client):
    ch = client.post("/api/channels", json={"name": "ỦA, HAY!"}).json()
    return client.post(
        "/api/projects", json={"channel_id": ch["id"], "name": "Demo", "aspect_ratio": "16:9"}
    ).json()
