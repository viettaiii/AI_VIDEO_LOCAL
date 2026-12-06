from tests.conftest import needs_ffmpeg, upload, wait_task


def _scene(client, pid, **kw):
    r = client.post(f"/api/projects/{pid}/scenes", json={"title": "s", "duration_seconds": 2, **kw})
    assert r.status_code == 201, r.text
    return r.json()


def _review(client, pid, sid, status, note=""):
    return client.post(f"/api/projects/{pid}/scenes/{sid}/review", json={"status": status, "note": note})


def test_new_shot_is_draft_revision_1(client, project):
    s = _scene(client, project["id"])
    assert (s["review_status"], s["revision"]) == ("draft", 1)


def test_cannot_approve_shot_without_visual(client, project):
    s = _scene(client, project["id"])
    assert _review(client, project["id"], s["id"], "approved").status_code == 422


def test_reject_requires_note(client, project):
    s = _scene(client, project["id"])
    assert _review(client, project["id"], s["id"], "rejected").status_code == 422
    r = _review(client, project["id"], s["id"], "rejected", "face changed")
    assert r.status_code == 200 and r.json()["review_note"] == "face changed"


@needs_ffmpeg
def test_replacing_visual_resets_approval_and_bumps_revision(client, project, media):
    pid = project["id"]
    a = upload(client, pid, media["red.png"]).json()
    b = upload(client, pid, media["blue.jpg"]).json()
    s = _scene(client, pid, image_asset_id=a["id"])
    assert _review(client, pid, s["id"], "approved").json()["review_status"] == "approved"
    client.patch(f"/api/projects/{pid}/scenes/{s['id']}", json={"title": "renamed"})
    again = client.get(f"/api/projects/{pid}").json()["scenes"][0]
    assert again["review_status"] == "approved" and again["revision"] == 1  # unrelated edit keeps approval
    r = client.patch(f"/api/projects/{pid}/scenes/{s['id']}", json={"image_asset_id": b["id"]}).json()
    assert (r["review_status"], r["revision"]) == ("draft", 2)


@needs_ffmpeg
def test_render_can_require_approved_shots(client, project, media):
    pid = project["id"]
    a = upload(client, pid, media["red.png"]).json()
    s = _scene(client, pid, image_asset_id=a["id"])
    r = client.post(f"/api/projects/{pid}/render?require_approved=true")
    assert r.status_code == 422
    _review(client, pid, s["id"], "approved")
    ok = client.post(f"/api/projects/{pid}/render?require_approved=true")
    assert ok.status_code == 202
    assert wait_task(client, ok.json()["id"])["status"] == "COMPLETED"
