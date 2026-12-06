"""Reliability: restarts, migrations, stale tasks, missing files, unsafe paths, no overwrites."""

import sqlite3
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from fastapi.testclient import TestClient

from alembic import command
from app.core.config import Settings
from app.core.errors import UnsafePathError
from app.infrastructure.workspace import Workspace
from app.main import BACKEND_DIR, create_app
from app.models import MediaAsset, RenderTask
from tests.conftest import needs_ffmpeg, upload, wait_task


def alembic_cfg(db_url: str) -> Config:
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


def head_revision() -> str:
    return ScriptDirectory.from_config(alembic_cfg("sqlite://")).get_current_head()


def db_file(settings: Settings) -> Path:
    return settings.workspace_root / "studio.db"


def sql(settings: Settings, query: str, args: tuple = ()):
    con = sqlite3.connect(db_file(settings))
    try:
        rows = con.execute(query, args).fetchall()
        con.commit()
        return rows
    finally:
        con.close()


def make_project(client, name="P", **extra):
    ch = client.post("/api/channels", json={"name": f"ch-{name}"}).json()
    body = {"channel_id": ch["id"], "name": name, "aspect_ratio": "16:9", "width": 320, "height": 180}
    return client.post("/api/projects", json=body | extra).json()


def build_full_project(client, media):
    """Channel, project, scene with image+voice+subtitle, fade, overlay, sfx, music."""
    p = make_project(client, "Full")
    pid = p["id"]
    img = upload(client, pid, media["red.png"]).json()
    ovl = upload(client, pid, media["blue.jpg"]).json()
    voice = upload(client, pid, media["voice.wav"]).json()
    music = upload(client, pid, media["music.mp3"]).json()
    sfx_asset = upload(client, pid, media["voice.wav"]).json()
    for _ in range(2):
        r = client.post(
            f"/api/projects/{pid}/scenes",
            json={"duration_seconds": 2, "image_asset_id": img["id"], "voice_asset_id": voice["id"]},
        )
        assert r.status_code == 201
    scene = client.get(f"/api/projects/{pid}").json()["scenes"][0]
    r = client.patch(
        f"/api/projects/{pid}/scenes/{scene['id']}", json={"subtitle_text": "Xin chào, thế giới"}
    )
    assert r.status_code == 200
    assert (
        client.patch(
            f"/api/projects/{pid}", json={"transition": "fade", "transition_duration": 0.4}
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/projects/{pid}", json={"music_asset_id": music["id"], "music_volume": 0.3}
        ).status_code
        == 200
    )
    r = client.post(
        f"/api/projects/{pid}/overlays",
        json={
            "asset_id": ovl["id"],
            "x": 10,
            "y": 20,
            "width": 50,
            "height": 40,
            "start_seconds": 0.5,
            "end_seconds": 2,
            "opacity": 0.8,
        },
    )
    assert r.status_code == 201, r.text
    r = client.post(
        f"/api/projects/{pid}/sound-effects",
        json={"asset_id": sfx_asset["id"], "start_seconds": 1, "duration_seconds": 0.5, "volume": 1.5},
    )
    assert r.status_code == 201, r.text
    return pid


# ---- 1. restart -------------------------------------------------------------
@needs_ffmpeg
def test_data_survives_restart(settings, media):
    with TestClient(create_app(settings)) as a:
        pid = build_full_project(a, media)
        before = a.get(f"/api/projects/{pid}").json()
        channels_before = a.get("/api/channels").json()
        r = a.post(f"/api/projects/{pid}/render")
        assert wait_task(a, r.json()["id"])["status"] == "COMPLETED"
    # app A fully closed (lifespan exited: runner + engine shut down)

    with TestClient(create_app(settings)) as b:
        after = b.get(f"/api/projects/{pid}").json()
        assert after == before
        assert b.get("/api/channels").json() == channels_before
        assert after["transition"] == "fade"
        assert after["scenes"][0]["subtitle_text"] == "Xin chào, thế giới"
        assert len(after["overlays"]) == 1 and len(after["sound_effects"]) == 1
        assert after["music_asset_id"]
        ws = Workspace(settings.workspace_root)
        assert len(after["assets"]) == 5
        for a_out in after["assets"]:
            assert a_out["missing"] is False
            content = b.get(f"/api/projects/{pid}/assets/{a_out['id']}/content")
            assert content.status_code == 200
            assert len(content.content) == a_out["size_bytes"]
        with b.app.state.session_factory() as db:
            for row in db.query(MediaAsset).all():
                assert not Path(row.relative_path).is_absolute()
                assert ws.resolve(row.relative_path).is_file()
        # earlier completed render is still downloadable, and a new one works
        done = [t for t in b.get("/api/tasks").json() if t["status"] == "COMPLETED"]
        assert b.get(f"/api/tasks/{done[0]['id']}/download").status_code == 200
        r = b.post(f"/api/projects/{pid}/render")
        assert r.status_code == 202, r.text
        assert wait_task(b, r.json()["id"])["status"] == "COMPLETED"


# ---- 2/3. database creation and migration ----------------------------------------
def test_fresh_database_created_and_migrated(settings):
    assert not db_file(settings).exists()
    with TestClient(create_app(settings)) as c:
        assert c.get("/api/health").json()["database"] == "ok"
    assert db_file(settings).is_file()
    assert sql(settings, "select version_num from alembic_version") == [(head_revision(),)]
    tables = {r[0] for r in sql(settings, "select name from sqlite_master where type='table'")}
    assert {
        "channels",
        "projects",
        "media_assets",
        "scenes",
        "subtitles",
        "render_tasks",
        "app_settings",
        "overlays",
        "sound_effects",
    } <= tables


def test_old_database_migrates_without_losing_rows(settings):
    settings.workspace_root.mkdir(parents=True)
    url = settings.resolved_database_url
    command.upgrade(alembic_cfg(url), "0001")
    assert sql(settings, "select version_num from alembic_version") == [("0001",)]
    assert head_revision() != "0001"
    ts = "2024-01-01 00:00:00.000000"
    sql(
        settings,
        "insert into channels (id,name,description,audience,platforms,content_pillars,visual_style,"
        "publishing_settings,notes,created_at,updated_at) values ('c1','Old channel','','','[]','[]','','','',?,?)",
        (ts, ts),
    )
    sql(
        settings,
        "insert into projects (id,channel_id,name,description,aspect_ratio,width,height,fps,image_fit,"
        "transition,transition_duration,subtitles_enabled,music_volume,created_at,updated_at) values "
        "('p1','c1','Old project','','16:9',1920,1080,30,'contain','none',0.5,1,0.25,?,?)",
        (ts, ts),
    )
    sql(
        settings,
        "insert into media_assets (id,project_id,kind,original_name,stored_name,relative_path,size_bytes,"
        "created_at) values ('a1','p1','image','x.png','x.png','projects/p1/images/x.png',10,?)",
        (ts,),
    )
    sql(
        settings,
        "insert into scenes (id,project_id,position,title,duration_seconds,image_asset_id,created_at,"
        "updated_at) values ('s1','p1',0,'Old scene',3.0,'a1',?,?)",
        (ts, ts),
    )
    with TestClient(create_app(settings)) as c:
        assert [x["name"] for x in c.get("/api/channels").json()] == ["Old channel"]
        d = c.get("/api/projects/p1").json()
        assert d["name"] == "Old project"
        assert d["scenes"][0]["title"] == "Old scene"
        assert d["assets"][0]["id"] == "a1" and d["assets"][0]["missing"] is True
        assert d["overlays"] == [] and d["sound_effects"] == []
    assert sql(settings, "select version_num from alembic_version") == [(head_revision(),)]
    assert sql(settings, "select count(*) from overlays") == [(0,)]


def test_restart_on_head_database_is_idempotent(settings):
    with TestClient(create_app(settings)) as c:
        c.post("/api/channels", json={"name": "keep"})
    with TestClient(create_app(settings)) as c:
        assert [x["name"] for x in c.get("/api/channels").json()] == ["keep"]


# ---- 4. stale tasks ------------------------------------------------------------
def test_stale_active_tasks_marked_failed_on_startup(settings):
    with TestClient(create_app(settings)) as a:
        pid = make_project(a)["id"]
        with a.app.state.session_factory() as db:
            db.add_all(
                [
                    RenderTask(project_id=pid, status="PENDING"),
                    RenderTask(project_id=pid, status="RUNNING"),
                    RenderTask(project_id=pid, status="COMPLETED"),
                ]
            )
            db.commit()
    with TestClient(create_app(settings)) as b:
        tasks = b.get("/api/tasks", params={"project_id": pid}).json()
        by_status = sorted(t["status"] for t in tasks)
        assert by_status == ["COMPLETED", "FAILED", "FAILED"]
        for t in tasks:
            if t["status"] == "FAILED":
                assert t["error"] == "Interrupted by application restart"
        # project is not stuck: deleting is allowed again
        assert b.delete(f"/api/projects/{pid}").status_code == 204


# ---- 5. missing media -----------------------------------------------------------
@needs_ffmpeg
def test_missing_media_file_is_reported_and_recoverable(client, settings, media):
    p = make_project(client)
    pid = p["id"]
    img = upload(client, pid, media["red.png"]).json()
    spare = upload(client, pid, media["blue.jpg"]).json()
    client.post(f"/api/projects/{pid}/scenes", json={"duration_seconds": 2, "image_asset_id": img["id"]})
    ws = Workspace(settings.workspace_root)
    with client.app.state.session_factory() as db:
        for aid in (img["id"], spare["id"]):
            ws.resolve(db.get(MediaAsset, aid).relative_path).unlink()

    detail = client.get(f"/api/projects/{pid}")  # still loadable
    assert detail.status_code == 200
    assert {a["id"]: a["missing"] for a in detail.json()["assets"]} == {img["id"]: True, spare["id"]: True}
    r = client.post(f"/api/projects/{pid}/render")
    assert r.status_code == 422
    assert "Missing or unreadable media files" in r.json()["message"] and "red.png" in r.json()["message"]
    assert client.get(f"/api/projects/{pid}/assets/{img['id']}/content").status_code == 404
    # clean up: unused asset deletes fine (file already gone); used asset after unassigning
    assert client.delete(f"/api/projects/{pid}/assets/{spare['id']}").status_code == 204
    scene = detail.json()["scenes"][0]
    client.patch(f"/api/projects/{pid}/scenes/{scene['id']}", json={"image_asset_id": None})
    assert client.delete(f"/api/projects/{pid}/assets/{img['id']}").status_code == 204
    assert client.get(f"/api/projects/{pid}").json()["assets"] == []


# ---- 6. invalid paths ------------------------------------------------------------
def test_workspace_resolve_rejects_unsafe_paths(tmp_path):
    ws = Workspace(tmp_path / "ws")
    ws.ensure_layout()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("secret")
    (ws.root / "projects" / "link").symlink_to(outside, target_is_directory=True)
    (ws.root / "projects" / "filelink").symlink_to(outside / "secret.txt")
    for bad in [
        "",
        "/etc/passwd",
        str(outside / "secret.txt"),
        "..",
        "../outside/secret.txt",
        "projects/../../outside/secret.txt",
        "projects/link/secret.txt",
        "projects/filelink",
    ]:
        with pytest.raises(UnsafePathError):
            ws.resolve(bad)
        assert ws.exists(bad) is False
    assert ws.resolve("projects/../logs") == ws.root / "logs"  # inside-workspace '..' is fine
    with pytest.raises(UnsafePathError):
        ws.relative(outside / "secret.txt")
    with pytest.raises(UnsafePathError):
        ws.delete_tree(ws.root)
    with pytest.raises(UnsafePathError):
        ws.delete_tree(outside)
    assert (outside / "secret.txt").exists()
    with pytest.raises(UnsafePathError):
        ws.project_dir("../../x")
    with pytest.raises(UnsafePathError):
        ws.new_asset_path("0" * 8 + "-0000-0000-0000-" + "0" * 12, "image", "/../x")


def all_files(root: Path) -> set[Path]:
    return {p for p in root.rglob("*") if p.is_file()}


@needs_ffmpeg
def test_upload_traversal_filenames_stay_inside_workspace(client, settings, media, tmp_path):
    pid = make_project(client)["id"]
    ws_root = settings.workspace_root.resolve()
    sandbox_before = {p for p in tmp_path.rglob("*") if p.is_file() and ws_root not in p.parents}
    for name in [
        "../../evil.png",
        "..\\..\\evil.png",
        "/etc/evil.png",
        "a/../../../evil.png",
        "%2e%2e/evil.png",
    ]:
        with media["red.png"].open("rb") as f:
            r = client.post(f"/api/projects/{pid}/assets", files={"file": (name, f)})
        assert r.status_code in (201, 422), (name, r.text)
        if r.status_code == 201:
            body = r.json()
            assert "/" not in body["original_name"]
    sandbox_after = {p for p in tmp_path.rglob("*") if p.is_file() and ws_root not in p.parents}
    assert sandbox_after == sandbox_before
    with client.app.state.session_factory() as db:
        for row in db.query(MediaAsset).all():
            assert row.relative_path.startswith(f"projects/{pid}/images/")
            assert (ws_root / row.relative_path).is_file()
            assert row.stored_name == Path(row.relative_path).name


@needs_ffmpeg
def test_tampered_relative_path_is_never_served_or_rendered(client, settings, media, tmp_path):
    pid = make_project(client)["id"]
    img = upload(client, pid, media["red.png"]).json()
    client.post(f"/api/projects/{pid}/scenes", json={"duration_seconds": 2, "image_asset_id": img["id"]})
    secret = tmp_path / "secret.txt"
    secret.write_text("TOP-SECRET")
    (settings.workspace_root / "projects" / "escape").symlink_to(tmp_path, target_is_directory=True)
    for bad in [
        "../../etc/passwd",
        "../secret.txt",
        "/etc/passwd",
        str(secret),
        "projects/escape/secret.txt",
    ]:
        with client.app.state.session_factory() as db:
            db.get(MediaAsset, img["id"]).relative_path = bad
            db.commit()
        r = client.get(f"/api/projects/{pid}/assets/{img['id']}/content")
        assert r.status_code == 404, bad
        assert b"TOP-SECRET" not in r.content and b"root:" not in r.content
        assert client.get(f"/api/projects/{pid}").json()["assets"][0]["missing"] is True
        r = client.post(f"/api/projects/{pid}/render")
        assert r.status_code == 422, (bad, r.text)
        assert "Missing or unreadable" in r.json()["message"]
    # deleting the tampered asset (after unassigning) must not delete or touch outside files
    scene = client.get(f"/api/projects/{pid}").json()["scenes"][0]
    client.patch(f"/api/projects/{pid}/scenes/{scene['id']}", json={"image_asset_id": None})
    assert client.delete(f"/api/projects/{pid}/assets/{img['id']}").status_code == 204
    assert secret.read_text() == "TOP-SECRET"
    assert client.get(f"/api/projects/{pid}").json()["assets"] == []  # row cleaned up, no 500


# ---- 7. no unintended overwrite --------------------------------------------------
@needs_ffmpeg
def test_uploads_never_overwrite_and_deletes_are_scoped(client, settings, media):
    p1 = make_project(client, "one")["id"]
    p2 = make_project(client, "two")["id"]
    a1 = upload(client, p1, media["red.png"]).json()
    a1b = upload(client, p1, media["red.png"]).json()  # same original name
    a2 = upload(client, p2, media["red.png"]).json()
    ws = Workspace(settings.workspace_root)
    with client.app.state.session_factory() as db:
        rows = {a: db.get(MediaAsset, a) for a in (a1["id"], a1b["id"], a2["id"])}
    paths = {a: ws.resolve(r.relative_path) for a, r in rows.items()}
    assert len(set(paths.values())) == 3 and all(p.is_file() for p in paths.values())
    assert len({r.stored_name for r in rows.values()}) == 3
    first_bytes = paths[a1["id"]].read_bytes()
    # a different file under the same name must not alter the first one
    other = media["blue.jpg"].parent / "other" / "red.png"
    other.parent.mkdir()
    other.write_bytes(media["blue.jpg"].read_bytes())
    up = upload(client, p1, other)
    assert up.status_code in (201, 422)
    assert paths[a1["id"]].read_bytes() == first_bytes
    assert client.get(f"/api/projects/{p1}/assets/{a1['id']}/content").content == first_bytes

    # deleting an asset leaves the same-named asset (other project + same project) alone
    assert client.delete(f"/api/projects/{p1}/assets/{a1['id']}").status_code == 204
    assert not paths[a1["id"]].exists()
    assert paths[a1b["id"]].is_file() and paths[a2["id"]].is_file()
    # cross-project access is refused
    assert client.delete(f"/api/projects/{p1}/assets/{a2['id']}").status_code == 404
    assert paths[a2["id"]].is_file()

    # deleting a project removes only its own folder
    assert client.delete(f"/api/projects/{p1}").status_code == 204
    assert not (ws.root / "projects" / p1).exists()
    assert paths[a2["id"]].is_file() and (ws.root / "projects" / p2).is_dir()
    assert client.get(f"/api/projects/{p2}/assets/{a2['id']}/content").status_code == 200


def test_delete_project_refused_during_active_render(client, settings):
    pid = make_project(client)["id"]
    with client.app.state.session_factory() as db:
        t = RenderTask(project_id=pid, status="RUNNING")
        db.add(t)
        db.commit()
        tid = t.id
    marker = settings.workspace_root / "projects" / pid / "temp" / "keep.txt"
    marker.write_text("x")
    r = client.delete(f"/api/projects/{pid}")
    assert r.status_code == 409
    assert client.get(f"/api/projects/{pid}").status_code == 200
    assert marker.exists()
    client.post(f"/api/tasks/{tid}/cancel")  # cancel is a DB-only transition for foreign tasks
    assert client.delete(f"/api/projects/{pid}").status_code == 204
