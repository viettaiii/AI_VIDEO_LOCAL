import pytest

from tests.conftest import needs_ffmpeg, upload


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["database"] == "ok"
    assert "media_tools" in body


def test_channel_crud_and_validation(client):
    assert client.post("/api/channels", json={"name": ""}).status_code == 422
    r = client.post(
        "/api/channels", json={"name": "ỦA, HAY!", "platforms": ["tiktok"], "content_pillars": ["a"]}
    )
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.post("/api/channels", json={"name": "ỦA, HAY!"}).status_code == 409
    r = client.patch(f"/api/channels/{cid}", json={"audience": "teens"})
    assert r.json()["audience"] == "teens" and r.json()["platforms"] == ["tiktok"]
    assert len(client.get("/api/channels").json()) == 1
    assert client.delete(f"/api/channels/{cid}").status_code == 204
    assert client.get(f"/api/channels/{cid}").status_code == 404


def test_project_settings_and_persistence(client, project):
    assert (project["width"], project["height"]) == (1920, 1080)
    r = client.patch(
        f"/api/projects/{project['id']}", json={"aspect_ratio": "9:16", "fps": 24, "transition": "fade"}
    )
    assert r.status_code == 200
    d = r.json()
    assert (d["width"], d["height"], d["fps"], d["transition"]) == (1080, 1920, 24, "fade")
    assert (
        client.patch(f"/api/projects/{project['id']}", json={"width": 1001, "height": 500}).status_code == 422
    )
    assert client.patch(f"/api/projects/{project['id']}", json={"fps": 500}).status_code == 422
    assert client.patch(f"/api/projects/{project['id']}", json={"aspect_ratio": "4:3"}).status_code == 422


def test_channel_with_projects_cannot_be_deleted(client, project):
    assert client.delete(f"/api/channels/{project['channel_id']}").status_code == 409


def test_scene_crud_reorder_and_subtitle(client, project):
    pid = project["id"]
    ids = []
    for i in range(3):
        r = client.post(
            f"/api/projects/{pid}/scenes",
            json={"title": f"S{i}", "duration_seconds": 2, "subtitle_text": f"hi {i}"},
        )
        assert r.status_code == 201
        ids.append(r.json()["id"])
    assert client.post(f"/api/projects/{pid}/scenes", json={"duration_seconds": 0}).status_code == 422
    r = client.patch(f"/api/projects/{pid}/scenes/{ids[2]}", json={"position": 0, "subtitle_text": ""})
    assert r.status_code == 200
    scenes = client.get(f"/api/projects/{pid}").json()["scenes"]
    assert [s["id"] for s in scenes] == [ids[2], ids[0], ids[1]]
    assert [s["position"] for s in scenes] == [0, 1, 2]
    assert scenes[0]["subtitle_text"] == "" and scenes[1]["subtitle_text"] == "hi 0"
    assert client.delete(f"/api/projects/{pid}/scenes/{ids[0]}").status_code == 204
    scenes = client.get(f"/api/projects/{pid}").json()["scenes"]
    assert [s["position"] for s in scenes] == [0, 1]


def test_scene_rejects_foreign_asset(client, project):
    r = client.post(f"/api/projects/{project['id']}/scenes", json={"image_asset_id": "nope"})
    assert r.status_code == 422


@needs_ffmpeg
def test_asset_import_validation_and_delete(client, project, media, settings, tmp_path):
    pid = project["id"]
    img = upload(client, pid, media["red.png"])
    assert img.status_code == 201, img.text
    a = img.json()
    assert a["kind"] == "image" and (a["width"], a["height"]) == (320, 240)
    aud = upload(client, pid, media["voice.wav"]).json()
    assert aud["kind"] == "audio" and 1.4 < aud["duration_seconds"] < 1.6
    # unsupported type, fake image, path traversal in name
    bad = client.post(f"/api/projects/{pid}/assets", files={"file": ("x.exe", b"abc")})
    assert bad.status_code == 422
    fake = client.post(f"/api/projects/{pid}/assets", files={"file": ("x.png", b"not an image")})
    assert fake.status_code == 422
    evil = client.post(
        f"/api/projects/{pid}/assets", files={"file": ("../../evil.png", media["red.png"].read_bytes())}
    )
    assert evil.status_code == 201
    stored = list((settings.workspace_root / "projects" / pid / "images").iterdir())
    assert len(stored) == 2 and not (settings.workspace_root.parent / "evil.png").exists()
    # in-use asset cannot be deleted
    sc = client.post(f"/api/projects/{pid}/scenes", json={"image_asset_id": a["id"]}).json()
    assert client.delete(f"/api/projects/{pid}/assets/{a['id']}").status_code == 409
    client.patch(f"/api/projects/{pid}/scenes/{sc['id']}", json={"image_asset_id": None})
    assert client.delete(f"/api/projects/{pid}/assets/{a['id']}").status_code == 204
    # content serving + missing detection
    other = evil.json()
    assert client.get(f"/api/projects/{pid}/assets/{other['id']}/content").status_code == 200
    for f in (settings.workspace_root / "projects" / pid / "images").iterdir():
        f.unlink()
    listed = client.get(f"/api/projects/{pid}/assets").json()
    assert any(x["missing"] for x in listed)


def test_render_without_scenes_is_rejected(client, project):
    r = client.post(f"/api/projects/{project['id']}/render")
    assert r.status_code in (422, 500)  # 500 only if ffmpeg missing -> explicit error, never fake success
    if r.status_code == 500:
        assert r.json()["error"] == "media_tool_error"


def test_unknown_project_404(client):
    assert client.get("/api/projects/does-not-exist").status_code == 404


def test_settings_roundtrip(client):
    assert client.put("/api/settings/default_aspect_ratio", json={"value": "1:1"}).status_code == 200
    assert client.put("/api/settings/default_aspect_ratio", json={"value": "5:4"}).status_code == 422
    assert client.put("/api/settings/other", json={"value": "x"}).status_code == 404
    assert client.get("/api/settings").json()["default_aspect_ratio"] == "1:1"


@pytest.mark.parametrize("bad", ["../x", "/etc/passwd", ""])
def test_workspace_rejects_unsafe_paths(settings, bad):
    from app.core.errors import UnsafePathError
    from app.infrastructure.workspace import Workspace

    ws = Workspace(settings.workspace_root)
    ws.ensure_layout()
    with pytest.raises(UnsafePathError):
        ws.resolve(bad)
    with pytest.raises(UnsafePathError):
        ws.project_dir("../../etc")
