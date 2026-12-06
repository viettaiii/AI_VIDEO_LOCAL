import json
import subprocess

from app.domain.timeline import SceneInput, plan_timeline
from app.infrastructure.ffmpeg import FFmpegAdapter, RenderSpec
from tests.conftest import needs_ffmpeg, upload, wait_task


def probe(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


def test_build_args_are_a_list_of_strings_without_shell():
    tl = plan_timeline(
        [SceneInput(2, "/w/a.png", "/w/v.wav", [("hi", 0, None)]), SceneInput(2, None, None, [])],
        "fade",
        0.5,
        "/w/m.mp3",
        0.3,
    )
    args = FFmpegAdapter().build_render_args(
        RenderSpec(tl, 1080, 1920, 30, "contain", True, "subs.ass"), __import__("pathlib").Path("/w/o.mp4")
    )
    assert all(isinstance(a, str) for a in args)
    graph = args[args.index("-filter_complex") + 1]
    assert "xfade=transition=fade" in graph and "subtitles=filename=subs.ass" in graph and "amix" in graph
    assert "hi" not in graph  # user text never enters the filter graph


@needs_ffmpeg
def test_end_to_end_render(client, project, media, settings):
    pid = project["id"]
    img1 = upload(client, pid, media["red.png"]).json()
    img2 = upload(client, pid, media["blue.jpg"]).json()
    voice = upload(client, pid, media["voice.wav"]).json()
    music = upload(client, pid, media["music.mp3"]).json()
    client.patch(
        f"/api/projects/{pid}",
        json={
            "aspect_ratio": "9:16",
            "width": 360,
            "height": 640,
            "fps": 30,
            "transition": "fade",
            "transition_duration": 0.4,
            "music_asset_id": music["id"],
            "image_fit": "cover",
        },
    )
    client.post(
        f"/api/projects/{pid}/scenes",
        json={
            "title": "one",
            "duration_seconds": 1.5,
            "image_asset_id": img1["id"],
            "voice_asset_id": voice["id"],
            "subtitle_text": "Xin chào\nThế giới",
        },
    )
    client.post(
        f"/api/projects/{pid}/scenes",
        json={
            "title": "two",
            "duration_seconds": 1.5,
            "image_asset_id": img2["id"],
            "subtitle_text": "Ủa, hay!",
        },
    )
    client.post(f"/api/projects/{pid}/scenes", json={"title": "blank", "duration_seconds": 1.0})
    r = client.post(f"/api/projects/{pid}/render")
    assert r.status_code == 202, r.text
    task = wait_task(client, r.json()["id"])
    assert task["status"] == "COMPLETED", task
    assert task["progress"] == 100 and task["completed_at"] and task["started_at"]

    out = settings.workspace_root / task["output_relative_path"]
    info = probe(out)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    a = next(s for s in info["streams"] if s["codec_type"] == "audio")
    assert (v["codec_name"], v["width"], v["height"]) == ("h264", 360, 640)
    assert v["r_frame_rate"] == "30/1" and a["codec_name"] == "aac"
    expected = 1.5 + 1.5 + 1.0 - 2 * 0.4
    assert abs(float(info["format"]["duration"]) - expected) < 0.2
    assert not list((settings.workspace_root / "projects" / pid / "temp").iterdir())  # temp cleaned
    dl = client.get(f"/api/tasks/{task['id']}/download")
    assert dl.status_code == 200 and dl.headers["content-type"] == "video/mp4"
    part = client.get(f"/api/tasks/{task['id']}/download", headers={"Range": "bytes=0-99"})
    assert part.status_code == 206 and len(part.content) == 100  # streaming/seeking works for <video>
    assert client.get("/api/tasks/nope/download").status_code == 404
    assert len(client.get(f"/api/tasks?project_id={pid}").json()) == 1


@needs_ffmpeg
def test_corrupted_input_is_rejected_before_render(client, project, media, settings):
    pid = project["id"]
    img = upload(client, pid, media["red.png"]).json()
    client.post(f"/api/projects/{pid}/scenes", json={"image_asset_id": img["id"], "duration_seconds": 1})
    # corrupt the stored image after validation so ffmpeg fails
    (
        settings.workspace_root
        / "projects"
        / pid
        / "images"
        / [p.name for p in (settings.workspace_root / "projects" / pid / "images").iterdir()][0]
    ).write_bytes(b"garbage")
    r = client.post(f"/api/projects/{pid}/render")
    assert r.status_code == 422 and "corrupt" in r.json()["message"]  # caught by pre-flight probe


@needs_ffmpeg
def test_missing_file_blocks_render(client, project, media, settings):
    pid = project["id"]
    img = upload(client, pid, media["red.png"]).json()
    client.post(f"/api/projects/{pid}/scenes", json={"image_asset_id": img["id"], "duration_seconds": 1})
    (
        settings.workspace_root
        / "projects"
        / pid
        / "images"
        / next(iter((settings.workspace_root / "projects" / pid / "images").iterdir())).name
    ).unlink()
    r = client.post(f"/api/projects/{pid}/render")
    assert r.status_code == 422 and "Missing or unreadable" in r.json()["message"]


@needs_ffmpeg
def test_cancel_render(client, project, media):
    pid = project["id"]
    img = upload(client, pid, media["red.png"]).json()
    client.patch(f"/api/projects/{pid}", json={"width": 1920, "height": 1080})
    for _ in range(4):
        client.post(
            f"/api/projects/{pid}/scenes", json={"image_asset_id": img["id"], "duration_seconds": 120}
        )
    t = client.post(f"/api/projects/{pid}/render").json()
    assert client.post(f"/api/projects/{pid}/render").status_code == 409  # one active render per project
    client.post(f"/api/tasks/{t['id']}/cancel")
    final = wait_task(client, t["id"])
    assert final["status"] == "CANCELLED"
    assert client.post(f"/api/tasks/{t['id']}/cancel").status_code == 409


def test_missing_ffmpeg_reports_clearly(settings, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    settings.ffmpeg_path = "/nonexistent/ffmpeg"
    settings.ffprobe_path = "/nonexistent/ffprobe"
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/health").json()["media_tools"]["available"] is False
        ch = c.post("/api/channels", json={"name": "x"}).json()
        p = c.post("/api/projects", json={"channel_id": ch["id"], "name": "p"}).json()
        c.post(f"/api/projects/{p['id']}/scenes", json={})
        r = c.post(f"/api/projects/{p['id']}/render")
        assert r.status_code == 500 and "not available" in r.json()["message"]


def test_ffmpeg_failure_is_reported_as_failed_task(client, project, settings, monkeypatch):
    """Simulate an encoder failure (bad argument) through the real runner: task must end FAILED with the error."""
    import app.application.render as render_mod

    pid = project["id"]
    client.post(f"/api/projects/{pid}/scenes", json={"duration_seconds": 1})
    real = FFmpegAdapter.build_render_args

    def bad(self, spec, out):
        return real(self, spec, out) + ["--definitely-not-an-option"]

    monkeypatch.setattr(FFmpegAdapter, "build_render_args", bad)
    r = client.post(f"/api/projects/{pid}/render")
    if r.status_code != 202:  # ffmpeg not installed: explicit error, covered elsewhere
        return
    task = wait_task(client, r.json()["id"])
    assert task["status"] == "FAILED" and "FFmpeg failed" in task["error"]
    assert render_mod  # keep import used
