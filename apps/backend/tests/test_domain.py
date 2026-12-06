import pytest

from app.domain.ass import build_ass
from app.domain.timeline import SceneInput, plan_timeline


def sc(d, subs=()):
    return SceneInput(d, None, None, list(subs))


def test_timeline_no_transition():
    tl = plan_timeline([sc(2), sc(3)], "none", 0.5, None, 0.2)
    assert tl.total_duration == 5 and [c.start for c in tl.clips] == [0, 2]


def test_timeline_fade_overlap():
    tl = plan_timeline([sc(2), sc(3), sc(2)], "fade", 0.5, None, 0.2)
    assert [c.start for c in tl.clips] == [0, 1.5, 4.0]
    assert tl.total_duration == 6.0


def test_transition_too_long_and_empty():
    with pytest.raises(ValueError):
        plan_timeline([sc(1), sc(1)], "fade", 1.0, None, 0.2)
    with pytest.raises(ValueError):
        plan_timeline([], "none", 0.5, None, 0.2)


def test_subtitle_cues_clamped_and_toggle():
    tl = plan_timeline([sc(2), sc(2, [("hello", 500, 9000)])], "none", 0.5, None, 0.2)
    cue = tl.clips[1].subtitles[0]
    assert (cue.start, cue.end) == (2.5, 4.0)
    assert (
        plan_timeline([sc(2, [("x", 0, None)])], "none", 0.5, None, 0.2, subtitles_enabled=False)
        .clips[0]
        .subtitles
        == []
    )


def test_ass_escapes_override_braces_and_newlines():
    tl = plan_timeline([sc(2, [("a {\\b1}b\nxin chào", 0, None)])], "none", 0.5, None, 0.2)
    ass = build_ass(tl.clips[0].subtitles, 1080, 1920)
    assert "{\\b1}" not in ass.split("[Events]")[1]
    assert "\\N" in ass and "xin chào" in ass
