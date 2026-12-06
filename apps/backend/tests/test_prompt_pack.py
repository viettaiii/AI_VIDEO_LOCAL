import json

import pytest

from app.domain import prompt_pack as pp

CHARS = {"ua_hay_host", "ua_hay_male_01", "ua_hay_male_02", "ua_hay_female_01"}
LOCS = {"LOC_ALLEY", "LOC_GROCERY", "LOC_CAFE", "LOC_COMMON", "LOC_HOME_M1"}
BEATS = ("hook", "context", "conflict", "escalation", "climax", "payoff", "ending", "next_tease")


def scene(**kw):
    base = {
        "title": "Mở đầu",
        "location_code": "LOC_ALLEY",
        "duration_seconds": 10,
        "action": "Hai người cãi nhau",
        "image_description": "Hai người đứng giữa hẻm",
        "motion_description": "Camera đẩy vào mặt anh A",
        "camera": "medium shot",
        "sound": "tiếng xe",
        "dialogue": [
            {"character_code": "ua_hay_host", "line": "Ủa, sao vậy?", "emotion": "ngạc nhiên"},
            {"character_code": "ua_hay_male_01", "line": "Hay thật.", "emotion": "vui"},
        ],
    }
    base.update(kw)
    return base


def episode(scenes=None, beats=True, **kw):
    data = {"title": "Tập thử", "logline": "ll", "premise": "pp"}
    if beats:
        data.update({b: f"{b} text" for b in BEATS})
    data["scenes"] = scenes if scenes is not None else [scene(), scene(), scene(), scene()]
    data.update(kw)
    return data


def parse(data):
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return pp.parse_episode(text, CHARS, LOCS)


# ---- (1) pure parser -------------------------------------------------------------------------------------
def test_accepts_raw_json():
    p = parse(episode())
    assert p.fields["title"] == "Tập thử" and len(p.scenes) == 4
    assert p.warnings == []
    assert p.scenes[0].dialogue[0]["character_code"] == "ua_hay_host"


def test_accepts_fenced_json():
    text = "```json\n" + json.dumps(episode(), ensure_ascii=False) + "\n```"
    assert parse(text).fields["title"] == "Tập thử"
    assert parse("```\n" + json.dumps(episode()) + "\n```").fields["title"] == "Tập thử"


def test_accepts_chatter_and_curly_quotes():
    small = "{“title”: “Tập”, “scenes”: [{“title”: “a”, “duration_seconds”: 40, “dialogue”: []}]}"
    text = f"Chắc chắn rồi! Đây là kịch bản:\n{small}\nChúc bạn quay vui."
    p = parse(text)
    assert p.fields["title"] == "Tập" and len(p.scenes) == 1


@pytest.mark.parametrize(
    ("data", "fragment"),
    [
        (episode(title=""), "title"),
        ({k: v for k, v in episode().items() if k != "title"}, "title"),
        (episode(scenes=[]), "scenes"),
        (episode(scenes=[scene(location_code="LOC_MARS")]), "LOC_MARS"),
        (episode(scenes=[scene(dialogue=[{"character_code": "nobody", "line": "x"}])]), "nobody"),
        (episode(scenes=[scene(duration_seconds=0)]), "1 đến 60"),
        (episode(scenes=[scene(duration_seconds=61)]), "1 đến 60"),
        (episode(scenes=[scene(duration_seconds="abc")]), "duration_seconds"),
        (
            episode(scenes=[scene(dialogue=[{"character_code": "ua_hay_host", "line": "  "}])]),
            "trống",
        ),
    ],
)
def test_rejects_bad_episode(data, fragment):
    with pytest.raises(pp.PackError) as e:
        parse(data)
    assert fragment in str(e.value)


@pytest.mark.parametrize("text", ["xin chào, không có json", "{ not json }", "[1, 2, 3]", ""])
def test_rejects_non_json(text):
    with pytest.raises(pp.PackError):
        pp.parse_episode(text, CHARS, LOCS)


def test_error_messages_name_the_scene():
    with pytest.raises(pp.PackError) as e:
        parse(episode(scenes=[scene(), scene(location_code="LOC_MARS")]))
    assert "Cảnh 2" in str(e.value)


def test_duration_boundaries_accepted():
    parse(episode(scenes=[scene(duration_seconds=1), scene(duration_seconds=60)]))


def test_warnings():
    p = parse(episode(beats=False))
    assert any("Thiếu các mốc truyện" in w and "hook" in w for w in p.warnings)
    p = parse(episode(scenes=[scene(dialogue=[])] * 4))
    assert any("chưa có thoại" in w for w in p.warnings)
    p = parse(episode(scenes=[scene(image_description="")] * 4))
    assert any("image_description" in w for w in p.warnings)
    assert any(
        "ngoài khoảng 30-120s" in w for w in parse(episode(scenes=[scene(duration_seconds=5)])).warnings
    )
    assert any(
        "ngoài khoảng 30-120s" in w for w in parse(episode(scenes=[scene(duration_seconds=60)] * 3)).warnings
    )
    assert not any("30-120s" in w for w in parse(episode(scenes=[scene(duration_seconds=30)])).warnings)


# ---- helpers for API tests -------------------------------------------------------------------------------
def _seed(client):
    r = client.post("/api/studio/seed/ua-hay")
    assert r.status_code == 200, r.text
    return r.json()


def _episodes(client, cid):
    return client.get(f"/api/channels/{cid}/episodes").json()


def _chars(client, cid):
    return {c["code"]: c for c in client.get(f"/api/channels/{cid}/characters").json()}


def _locs(client, cid):
    return {x["code"]: x for x in client.get(f"/api/channels/{cid}/locations").json()}


def _import(client, s, data):
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return client.post(
        f"/api/channels/{s['channel_id']}/episodes/import",
        json={"text": text, "series_id": s["series_id"]},
    )


# ---- (2) episode prompt ----------------------------------------------------------------------------------
def test_episode_prompt_contents(client):
    s = _seed(client)
    r = client.post(
        f"/api/channels/{s['channel_id']}/episode-prompt",
        json={"topic": "Hàng xóm mượn cái thang", "target_seconds": 60, "shot_count": 6},
    )
    assert r.status_code == 200, r.text
    p = r.json()["prompt"]
    for code in CHARS | set(_locs(client, s["channel_id"])):
        assert code in p
    assert "Hàng xóm mượn cái thang" in p
    for key in (
        "title",
        "scenes",
        "location_code",
        "duration_seconds",
        "image_description",
        "motion_description",
        "dialogue",
        "character_code",
        "line",
        "emotion",
        "hook",
        "next_tease",
    ):
        assert f'"{key}"' in p
    assert "60 giây" in p


def test_episode_prompt_requires_characters(client):
    ch = client.post("/api/channels", json={"name": "Bare"}).json()
    r = client.post(f"/api/channels/{ch['id']}/episode-prompt", json={"topic": "Chủ đề bất kỳ"})
    assert r.status_code == 422


def test_episode_prompt_validates_input(client):
    s = _seed(client)
    r = client.post(f"/api/channels/{s['channel_id']}/episode-prompt", json={"topic": "x"})
    assert r.status_code == 422


# ---- (3) import ------------------------------------------------------------------------------------------
def test_import_creates_draft_episode(client):
    s = _seed(client)
    cid = s["channel_id"]
    before = len(_episodes(client, cid))
    data = episode(
        scenes=[
            scene(title="A", location_code="LOC_ALLEY", duration_seconds=12),
            scene(
                title="B",
                location_code="LOC_CAFE",
                duration_seconds=15,
                image_description="Quán cà phê",
                motion_description="Pan sang phải",
                dialogue=[{"character_code": "ua_hay_female_01", "line": "Alo", "emotion": "gắt"}],
            ),
            scene(title="C", location_code="LOC_ALLEY", duration_seconds=15),
        ]
    )
    r = _import(client, s, data)
    assert r.status_code == 201, r.text
    assert r.json()["warnings"] == []
    ep = client.get(f"/api/episodes/{r.json()['episode_id']}").json()
    assert ep["status"] == "script_draft" and ep["review_status"] != "approved"
    assert ep["title"] == "Tập thử" and ep["hook"] == "hook text" and ep["next_tease"] == "next_tease text"
    assert len(_episodes(client, cid)) == before + 1
    assert len(ep["scenes"]) == 3
    chars, locs = _chars(client, cid), _locs(client, cid)
    sc = ep["scenes"][1]
    assert sc["storyboard"] == "Quán cà phê"
    assert sc["shots"][0]["description"] == "Pan sang phải"
    assert sc["location_id"] == locs["LOC_CAFE"]["id"]
    assert sc["dialogue"][0]["character_id"] == chars["ua_hay_female_01"]["id"]
    assert sc["dialogue"][0]["line"] == "Alo" and sc["dialogue"][0]["emotion"] == "gắt"
    assert set(ep["character_ids"]) == {
        chars[c]["id"] for c in ("ua_hay_host", "ua_hay_male_01", "ua_hay_female_01")
    }
    assert set(ep["location_ids"]) == {locs["LOC_ALLEY"]["id"], locs["LOC_CAFE"]["id"]}
    assert "Alo" in ep["script"] and "A" in ep["script"]
    assert any(e["to_status"] == "script_draft" for e in ep["status_events"])


def test_second_import_is_episode_two(client):
    s = _seed(client)
    # seeded pilot is episode 1, so use a fresh channel-independent check via numbers
    nums_before = {e["number"] for e in _episodes(client, s["channel_id"])}
    a = _import(client, s, episode()).json()["episode_id"]
    b = _import(client, s, episode()).json()["episode_id"]
    na = client.get(f"/api/episodes/{a}").json()["number"]
    nb = client.get(f"/api/episodes/{b}").json()["number"]
    assert nb == na + 1 and na not in nums_before


def test_import_numbers_from_one_on_fresh_series(client):
    s = _seed(client)
    nums = sorted(e["number"] for e in _episodes(client, s["channel_id"]))
    assert nums == list(range(1, len(nums) + 1))


@pytest.mark.parametrize(
    "text",
    [
        "không phải json",
        json.dumps({"title": "x", "scenes": []}),
        json.dumps(episode(scenes=[scene(location_code="LOC_MARS")])),
    ],
)
def test_bad_paste_imports_nothing(client, text):
    s = _seed(client)
    n = len(_episodes(client, s["channel_id"]))
    r = _import(client, s, text)
    assert r.status_code == 422 and r.json()
    assert len(_episodes(client, s["channel_id"])) == n


def test_import_requires_series(client):
    s = _seed(client)
    r = client.post(f"/api/channels/{s['channel_id']}/episodes/import", json={"text": json.dumps(episode())})
    assert r.status_code in (404, 422)


def test_preview_creates_nothing_and_reports(client):
    s = _seed(client)
    cid = s["channel_id"]
    n = len(_episodes(client, cid))
    r = client.post(
        f"/api/channels/{cid}/episodes/import-preview",
        json={"text": json.dumps(episode(beats=False), ensure_ascii=False)},
    )
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["title"] == "Tập thử" and j["scene_count"] == 4 and j["total_seconds"] == 40
    assert any("mốc truyện" in w for w in j["warnings"])
    assert len(_episodes(client, cid)) == n
    bad = client.post(f"/api/channels/{cid}/episodes/import-preview", json={"text": "hello world"})
    assert bad.status_code == 422 and "JSON" in json.dumps(bad.json(), ensure_ascii=False)


# ---- (4) shot prompts ------------------------------------------------------------------------------------
def test_shot_prompts_for_imported_scene(client):
    s = _seed(client)
    cid = s["channel_id"]
    ep_id = _import(client, s, episode(scenes=[scene(), scene(), scene()])).json()["episode_id"]
    sc = client.get(f"/api/episodes/{ep_id}").json()["scenes"][0]
    r = client.get(f"/api/episode-scenes/{sc['id']}/prompts")
    assert r.status_code == 200, r.text
    img, mo = r.json()["image_prompt"], r.json()["motion_prompt"]
    chars, locs = _chars(client, cid), _locs(client, cid)
    for code in ("ua_hay_host", "ua_hay_male_01"):
        assert chars[code]["prompt_template"] and chars[code]["prompt_template"] in img
        assert chars[code]["display_name"] in img
    assert locs["LOC_ALLEY"]["name"] in img
    assert "Hai người đứng giữa hẻm" in img
    assert "Camera đẩy vào mặt anh A" in mo
    assert "exactly as in the image" in mo and "medium shot" in mo


def test_shot_prompts_fallbacks_on_pilot(client):
    s = _seed(client)
    ep = client.get(f"/api/episodes/{s['pilot_episode_id']}").json()
    for sc in ep["scenes"]:
        r = client.get(f"/api/episode-scenes/{sc['id']}/prompts")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["image_prompt"].strip() and j["motion_prompt"].strip()
        assert "Scene:" in j["image_prompt"] and "Keep every character" in j["motion_prompt"]


def test_shot_prompts_fallback_to_action_when_descriptions_missing(client):
    s = _seed(client)
    ep_id = _import(
        client, s, episode(scenes=[scene(image_description="", motion_description="", action="Anh A chạy")])
    ).json()["episode_id"]
    sc = client.get(f"/api/episodes/{ep_id}").json()["scenes"][0]
    j = client.get(f"/api/episode-scenes/{sc['id']}/prompts").json()
    assert "Anh A chạy" in j["image_prompt"] and "Anh A chạy" in j["motion_prompt"]


def test_shot_prompts_unknown_scene_404(client):
    assert client.get("/api/episode-scenes/nope/prompts").status_code == 404


# ---- (5) voice script ------------------------------------------------------------------------------------
def test_voice_script_numbering(client):
    s = _seed(client)
    cid = s["channel_id"]
    ep_id = _import(
        client,
        s,
        episode(
            scenes=[
                scene(),
                scene(
                    title="Hai",
                    dialogue=[{"character_code": "ua_hay_male_02", "line": "Thôi nào", "emotion": ""}],
                ),
            ]
        ),
    ).json()["episode_id"]
    r = client.get(f"/api/episodes/{ep_id}/voice-script")
    assert r.status_code == 200
    lines = r.json()["text"].splitlines()
    chars = _chars(client, cid)
    assert lines[0] == "## Cảnh 1: Mở đầu"
    assert lines[1] == f"01. {chars['ua_hay_host']['display_name']} (ngạc nhiên): Ủa, sao vậy?"
    assert lines[2] == f"02. {chars['ua_hay_male_01']['display_name']} (vui): Hay thật."
    assert lines[3] == "## Cảnh 2: Hai"
    assert lines[4] == f"03. {chars['ua_hay_male_02']['display_name']}: Thôi nào"


def test_voice_script_pilot(client):
    s = _seed(client)
    r = client.get(f"/api/episodes/{s['pilot_episode_id']}/voice-script")
    assert r.status_code == 200 and "01. " in r.json()["text"]
    assert client.get("/api/episodes/nope/voice-script").status_code == 404
