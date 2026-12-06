"""Overlay (V2) and sound-effect (A3) tracks: API validation and real rendered output."""

import array
import json
import math
import subprocess

from app.domain.timeline import OverlayInput, SceneInput, SfxInput, plan_timeline
from tests.conftest import needs_ffmpeg, upload, wait_task


def pixel(video, t, x, y):
    out = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(t),
            "-i",
            str(video),
            "-frames:v",
            "1",
            "-vf",
            f"crop=2:2:{x}:{y}",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        capture_output=True,
        check=True,
    )
    return tuple(out.stdout[:3])


def pcm(video):
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
        capture_output=True,
        check=True,
    ).stdout
    a = array.array("h")
    a.frombytes(out)
    return a


def rms(samples, t0, t1, rate=8000):
    seg = samples[int(t0 * rate) : int(t1 * rate)]
    return math.sqrt(sum(s * s for s in seg) / max(1, len(seg))) / 32768


def probe(path):
    return json.loads(
        subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )


def setup_project(client, project):
    pid = project["id"]
    client.patch(f"/api/projects/{pid}", json={"aspect_ratio": "16:9", "width": 320, "height": 180})
    client.post(f"/api/projects/{pid}/scenes", json={"duration_seconds": 3})  # black frame
    return pid


def test_plan_timeline_clamps_and_validates():
    tl = plan_timeline(
        [SceneInput(4, None, None, [])],
        "none",
        0.5,
        None,
        0.2,
        overlays=[OverlayInput("/a.png", 0, 0, 10, 10, 1, 99, 1)],
        sfx=[SfxInput("/s.wav", 3, 5, 1)],
    )
    assert tl.overlays[0].end == 4 and tl.sfx[0].duration == 1
    import pytest

    with pytest.raises(ValueError):
        plan_timeline(
            [SceneInput(2, None, None, [])],
            "none",
            0.5,
            None,
            0.2,
            overlays=[OverlayInput("/a", 0, 0, 1, 1, 5, 6, 1)],
        )


@needs_ffmpeg
def test_track_api_validation(client, project, media):
    pid = setup_project(client, project)
    img = upload(client, pid, media["red.png"]).json()
    voice = upload(client, pid, media["voice.wav"]).json()
    base = {"asset_id": img["id"], "width": 50, "height": 50, "start_seconds": 0, "end_seconds": 1}
    assert client.post(f"/api/projects/{pid}/overlays", json=base).status_code == 201
    assert (
        client.post(f"/api/projects/{pid}/overlays", json={**base, "asset_id": voice["id"]}).status_code
        == 422
    )  # wrong kind
    assert client.post(f"/api/projects/{pid}/overlays", json={**base, "end_seconds": 0}).status_code == 422
    assert client.post(f"/api/projects/{pid}/overlays", json={**base, "opacity": 2}).status_code == 422
    assert client.post(f"/api/projects/{pid}/overlays", json={**base, "width": 0}).status_code == 422
    assert client.post(f"/api/projects/{pid}/sound-effects", json={"asset_id": img["id"]}).status_code == 422
    assert (
        client.post(
            f"/api/projects/{pid}/sound-effects", json={"asset_id": voice["id"], "volume": 9}
        ).status_code
        == 422
    )
    sfx = client.post(
        f"/api/projects/{pid}/sound-effects", json={"asset_id": voice["id"], "start_seconds": 1}
    )
    assert sfx.status_code == 201
    # an asset used by a track cannot be deleted
    assert client.delete(f"/api/projects/{pid}/assets/{img['id']}").status_code == 409
    assert client.delete(f"/api/projects/{pid}/assets/{voice['id']}").status_code == 409
    d = client.get(f"/api/projects/{pid}").json()
    assert len(d["overlays"]) == 1 and len(d["sound_effects"]) == 1
    # update merges with stored values (end must stay after start)
    ov = d["overlays"][0]
    assert (
        client.patch(f"/api/projects/{pid}/overlays/{ov['id']}", json={"start_seconds": 5}).status_code == 422
    )
    assert (
        client.patch(f"/api/projects/{pid}/overlays/{ov['id']}", json={"opacity": 0.5}).json()["opacity"]
        == 0.5
    )
    assert client.delete(f"/api/projects/{pid}/overlays/{ov['id']}").status_code == 204
    assert client.delete(f"/api/projects/{pid}/sound-effects/{sfx.json()['id']}").status_code == 204


@needs_ffmpeg
def test_overlay_is_rendered_only_inside_its_time_window(client, project, media, settings):
    pid = setup_project(client, project)
    img = upload(client, pid, media["red.png"]).json()
    client.post(
        f"/api/projects/{pid}/overlays",
        json={
            "asset_id": img["id"],
            "x": 20,
            "y": 20,
            "width": 100,
            "height": 100,
            "start_seconds": 1,
            "end_seconds": 2,
        },
    )
    t = wait_task(client, client.post(f"/api/projects/{pid}/render").json()["id"])
    assert t["status"] == "COMPLETED", t
    assert t["settings_snapshot"]["overlays"] == 1
    out = settings.workspace_root / t["output_relative_path"]
    r, g, b = pixel(out, 1.5, 60, 60)
    assert r > 200 and g < 60 and b < 60  # red overlay visible inside the window
    assert max(pixel(out, 0.5, 60, 60)) < 30  # black before
    assert max(pixel(out, 2.6, 60, 60)) < 30  # black after
    assert max(pixel(out, 1.5, 250, 150)) < 30  # black outside the overlay rectangle


@needs_ffmpeg
def test_overlay_opacity_blends(client, project, media, settings):
    pid = setup_project(client, project)
    img = upload(client, pid, media["red.png"]).json()
    client.post(
        f"/api/projects/{pid}/overlays",
        json={
            "asset_id": img["id"],
            "x": 0,
            "y": 0,
            "width": 320,
            "height": 180,
            "start_seconds": 0,
            "end_seconds": 3,
            "opacity": 0.5,
        },
    )
    t = wait_task(client, client.post(f"/api/projects/{pid}/render").json()["id"])
    assert t["status"] == "COMPLETED", t
    r, g, b = pixel(settings.workspace_root / t["output_relative_path"], 1, 100, 100)
    assert 90 < r < 150 and g < 40 and b < 40  # ~50% red over black


@needs_ffmpeg
def test_sound_effects_are_mixed_at_their_start_time(client, project, media, settings):
    pid = setup_project(client, project)
    sfx_asset = upload(client, pid, media["voice.wav"]).json()  # 1.5 s 440 Hz tone
    client.post(
        f"/api/projects/{pid}/sound-effects",
        json={"asset_id": sfx_asset["id"], "start_seconds": 1, "duration_seconds": 0.5, "volume": 1},
    )
    client.post(
        f"/api/projects/{pid}/sound-effects",
        json={"asset_id": sfx_asset["id"], "start_seconds": 2.2, "volume": 0.5},
    )
    t = wait_task(client, client.post(f"/api/projects/{pid}/render").json()["id"])
    assert t["status"] == "COMPLETED", t
    out = settings.workspace_root / t["output_relative_path"]
    a = pcm(out)
    assert rms(a, 0.1, 0.9) < 0.005  # silence before the first effect
    first = rms(a, 1.05, 1.45)
    assert first > 0.04  # first effect audible
    assert rms(a, 1.65, 2.1) < 0.005  # trimmed to 0.5 s, then silence
    assert 0.35 * first < rms(a, 2.3, 2.9) < 0.65 * first  # second effect at half volume
    streams = probe(out)["streams"]
    assert {s["codec_type"] for s in streams} == {"video", "audio"}


@needs_ffmpeg
def test_mix_of_all_audio_tracks_does_not_clip(client, project, media, settings, tmp_path):
    pid = setup_project(client, project)
    loud = tmp_path / "loud.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=300:duration=3",
            "-af",
            "volume=0.99",
            str(loud),
        ],
        check=True,
    )
    a = upload(client, pid, loud).json()
    scene = client.get(f"/api/projects/{pid}").json()["scenes"][0]
    client.patch(f"/api/projects/{pid}/scenes/{scene['id']}", json={"voice_asset_id": a["id"]})
    client.patch(f"/api/projects/{pid}", json={"music_asset_id": a["id"], "music_volume": 1})
    for _ in range(3):
        client.post(f"/api/projects/{pid}/sound-effects", json={"asset_id": a["id"], "volume": 1})
    t = wait_task(client, client.post(f"/api/projects/{pid}/render").json()["id"])
    assert t["status"] == "COMPLETED", t
    samples = pcm(settings.workspace_root / t["output_relative_path"])
    assert (
        max(abs(s) for s in samples) < 32768 * 0.99
    )  # four ~0 dBFS tracks summed would hit full scale without the limiter
    assert rms(samples, 0.5, 2.5) > 0.2  # and it is not silent


def test_filter_graph_contains_tracks():
    from pathlib import Path

    from app.infrastructure.ffmpeg import FFmpegAdapter, RenderSpec

    tl = plan_timeline(
        [SceneInput(4, None, None, [])],
        "none",
        0.5,
        None,
        0.2,
        overlays=[OverlayInput("/w/o.png", 10, 20, 100, 50, 1, 2, 0.5)],
        sfx=[SfxInput("/w/s.wav", 1.5, None, 0.8)],
    )
    args = FFmpegAdapter().build_render_args(
        RenderSpec(tl, 320, 180, 30, "contain", False, "subs.ass"), Path("/w/out.mp4")
    )
    g = args[args.index("-filter_complex") + 1]
    assert "overlay=x=10:y=20" in g and "between(t,1.000,2.000)" in g and "colorchannelmixer=aa=0.500" in g
    assert "adelay=1500:all=1" in g and "alimiter" in g
    assert all(isinstance(a, str) for a in args)
