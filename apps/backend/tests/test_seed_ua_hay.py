def _seed(client):
    r = client.post("/api/studio/seed/ua-hay")
    assert r.status_code == 200, r.text
    return r.json()


def test_seed_creates_channel_data_as_drafts(client):
    s = _seed(client)
    cid = s["channel_id"]
    chars = client.get(f"/api/channels/{cid}/characters").json()
    assert {c["code"] for c in chars} == {
        "ua_hay_host",
        "ua_hay_male_01",
        "ua_hay_male_02",
        "ua_hay_female_01",
    }
    assert all(c["approval_status"] == "draft" and c["references"] == [] for c in chars)
    assert len(client.get(f"/api/channels/{cid}/locations").json()) == 8
    assert len(client.get(f"/api/channels/{cid}/pillars").json()) == 4
    assert len(client.get(f"/api/channels/{cid}/relationships").json()) == 4


def test_seed_is_idempotent(client):
    a = _seed(client)
    b = _seed(client)
    assert a["channel_id"] == b["channel_id"] and a["pilot_episode_id"] == b["pilot_episode_id"]
    assert b["created"] == {}
    cid = a["channel_id"]
    assert len(client.get(f"/api/channels/{cid}/characters").json()) == 4
    assert len(client.get(f"/api/channels/{cid}/episodes").json()) == 1


def test_pilot_is_a_draft_with_dialogue_in_target_range(client):
    ep = client.get(f"/api/episodes/{_seed(client)['pilot_episode_id']}").json()
    assert ep["status"] == "script_draft" and ep["review_status"] != "approved"
    assert 6 <= len(ep["scenes"]) <= 10
    assert 60 <= sum(s["duration_seconds"] for s in ep["scenes"]) <= 90
    assert all(s["dialogue"] for s in ep["scenes"])
    assert ep["hook"] and ep["payoff"] and ep["ending"]


def test_pilot_cannot_skip_to_approval_and_makes_a_video_project(client):
    ep_id = _seed(client)["pilot_episode_id"]
    assert client.post(f"/api/episodes/{ep_id}/status", json={"status": "completed"}).status_code == 409
    r = client.post(f"/api/episodes/{ep_id}/video-project")
    assert r.status_code == 201, r.text
    pid = r.json()["project_id"]
    project = client.get(f"/api/projects/{pid}").json()
    assert project["aspect_ratio"] == "9:16" and len(project["scenes"]) == 8
    assert "cứ cầm đi" in project["scenes"][4]["subtitle_text"]  # dialogue becomes subtitles
    assert all(s["review_status"] == "draft" for s in project["scenes"])
