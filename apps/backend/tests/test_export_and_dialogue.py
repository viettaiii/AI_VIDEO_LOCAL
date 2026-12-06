from app.domain.export import qc_checks
from app.domain.timeline import SceneInput, plan_timeline, split_dialogue
from tests.conftest import needs_ffmpeg, upload, wait_task


def test_split_dialogue_is_proportional_ordered_and_inside_window():
    parts = split_dialogue("ngắn\n\nmột câu thoại dài hơn nhiều so với câu đầu", 0, 6000)
    assert len(parts) == 2
    (t1, s1, e1), (t2, s2, e2) = parts
    assert s1 == 0 and e1 < s2 and e2 <= 6000
    assert (e2 - s2) > (e1 - s1)


def test_single_newline_stays_one_cue_with_line_break():
    assert split_dialogue("dòng một\ndòng hai", 0, 3000) == []
    tl = plan_timeline([SceneInput(3, None, None, [("dòng một\ndòng hai", 0, None)])], "none", 0.5, None, 0.2)
    assert len(tl.clips[0].subtitles) == 1


def test_blank_line_makes_separate_timed_cues_on_timeline():
    tl = plan_timeline([SceneInput(6, None, None, [("A nói\n\nB đáp lại", 0, None)])], "none", 0.5, None, 0.2)
    cues = tl.clips[0].subtitles
    assert [c.text for c in cues] == ["A nói", "B đáp lại"]
    assert cues[0].end <= cues[1].start and cues[1].end <= 6


def test_qc_flags_wrong_values():
    checks = qc_checks(
        width=720,
        height=1280,
        fps=24.0,
        duration=100.0,
        video_codec="hevc",
        audio_codec=None,
        pix_fmt="yuv444p",
        expected_w=1080,
        expected_h=1920,
        expected_fps=30,
        expected_duration=75.0,
        max_seconds=90,
    )
    assert not any(c.ok for c in checks)


def test_presets_endpoint_and_apply(client, project):
    presets = client.get("/api/export-presets").json()
    assert presets["vertical_short"]["width"] == 1080
    r = client.post(f"/api/projects/{project['id']}/apply-preset", json={"preset": "vertical_short"})
    assert r.status_code == 200 and (r.json()["width"], r.json()["height"], r.json()["fps"]) == (
        1080,
        1920,
        30,
    )
    assert (
        client.post(f"/api/projects/{project['id']}/apply-preset", json={"preset": "nope"}).status_code == 422
    )


def test_publish_metadata_fields_persist(client, project):
    r = client.patch(
        f"/api/projects/{project['id']}",
        json={
            "publish_title": "Ủa, hay!",
            "publish_caption": "Mượn tiền",
            "publish_hashtags": ["uahay", "#hai"],
        },
    )
    assert r.status_code == 200 and r.json()["publish_hashtags"] == ["uahay", "#hai"]


@needs_ffmpeg
def test_qc_and_metadata_of_a_real_render(client, project, media):
    pid = project["id"]
    client.patch(
        f"/api/projects/{pid}",
        json={
            "aspect_ratio": "9:16",
            "width": 360,
            "height": 640,
            "fps": 30,
            "publish_title": "Pilot",
            "publish_hashtags": ["uahay"],
        },
    )
    img = upload(client, pid, media["red.png"]).json()
    client.post(
        f"/api/projects/{pid}/scenes",
        json={
            "title": "a",
            "duration_seconds": 2,
            "image_asset_id": img["id"],
            "subtitle_text": "Câu một\n\nCâu hai",
        },
    )
    r = client.post(f"/api/projects/{pid}/render")
    task = wait_task(client, r.json()["id"])
    assert task["status"] == "COMPLETED", task
    qc = client.get(f"/api/tasks/{task['id']}/qc").json()
    failed = [c["key"] for c in qc["checks"] if not c["ok"]]
    assert failed == [], qc
    md = client.get(f"/api/tasks/{task['id']}/metadata")
    assert md.status_code == 200 and "attachment" in md.headers["content-disposition"]
    body = md.json()
    assert body["title"] == "Pilot" and body["hashtags"] == ["#uahay"] and body["qc_passed"] is True
    assert body["video"]["width"] == 360 and body["video"]["audio_codec"] == "aac"


def test_qc_on_missing_render_is_404(client, project):
    assert client.get("/api/tasks/00000000-0000-4000-8000-000000000000/qc").status_code == 404
