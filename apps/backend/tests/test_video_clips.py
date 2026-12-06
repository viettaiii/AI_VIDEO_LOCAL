import subprocess

from tests.conftest import needs_ffmpeg, upload, wait_task
from tests.test_render import probe


def _clip(tmp_path, name, color, seconds, size="160x284"):
    p = tmp_path / name
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={size}:r=24:d={seconds}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(p),
        ],
        check=True,
    )
    return p


def _frame_rgb(video, t):
    out = subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-ss",
            str(t),
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-vf",
            "scale=1:1,format=rgb24",
            "-f",
            "rawvideo",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    return tuple(out.stdout[:3])


def _render(client, pid):
    r = client.post(f"/api/projects/{pid}/render")
    assert r.status_code == 202, r.text
    task = wait_task(client, r.json()["id"])
    assert task["status"] == "COMPLETED", task
    return client.app.state.settings.workspace_root / task["output_relative_path"]


@needs_ffmpeg
def test_import_video_clip_records_probe_data(client, project, tmp_path):
    clip = upload(client, project["id"], _clip(tmp_path, "c.mp4", "red", 2))
    assert clip.status_code == 201, clip.text
    body = clip.json()
    assert body["kind"] == "video" and body["width"] == 160 and body["height"] == 284
    assert 1.8 < body["duration_seconds"] < 2.3


@needs_ffmpeg
def test_fake_video_file_is_rejected(client, project, tmp_path):
    fake = tmp_path / "fake.mp4"
    fake.write_text("not a video at all")
    assert upload(client, project["id"], fake).status_code == 422


@needs_ffmpeg
def test_still_image_cannot_masquerade_as_video(client, project, media):
    renamed = media["red.png"].with_name("x.mp4")
    renamed.write_bytes(media["red.png"].read_bytes())
    assert upload(client, project["id"], renamed).status_code == 422


@needs_ffmpeg
def test_render_uses_video_clip_motion_hold_and_trim(client, project, tmp_path):
    pid = project["id"]
    client.patch(
        f"/api/projects/{pid}", json={"aspect_ratio": "9:16", "width": 180, "height": 320, "fps": 24}
    )
    short = upload(client, pid, _clip(tmp_path, "short.mp4", "red", 1)).json()
    long = upload(client, pid, _clip(tmp_path, "long.mp4", "blue", 4)).json()
    for title, asset in (("short", short), ("long", long)):
        r = client.post(
            f"/api/projects/{pid}/scenes",
            json={"title": title, "duration_seconds": 2.0, "image_asset_id": asset["id"]},
        )
        assert r.status_code == 201, r.text
    out = _render(client, pid)
    info = probe(out)
    assert abs(float(info["format"]["duration"]) - 4.0) < 0.2
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert (v["width"], v["height"]) == (180, 320)
    r, g, b = _frame_rgb(out, 1.8)  # short clip ended at 1s: last frame is held (red)
    assert r > 150 and b < 100
    r, g, b = _frame_rgb(out, 3.5)  # long clip trimmed to scene length (blue)
    assert b > 150 and r < 100


@needs_ffmpeg
def test_audio_asset_still_rejected_as_scene_visual(client, project, media):
    audio = upload(client, project["id"], media["voice.wav"]).json()
    r = client.post(
        f"/api/projects/{project['id']}/scenes",
        json={"title": "x", "duration_seconds": 2, "image_asset_id": audio["id"]},
    )
    assert r.status_code == 422


@needs_ffmpeg
def test_video_asset_in_use_cannot_be_deleted(client, project, tmp_path):
    pid = project["id"]
    clip = upload(client, pid, _clip(tmp_path, "c.mp4", "red", 2)).json()
    client.post(
        f"/api/projects/{pid}/scenes",
        json={"title": "a", "duration_seconds": 2, "image_asset_id": clip["id"]},
    )
    assert client.delete(f"/api/projects/{pid}/assets/{clip['id']}").status_code == 409
