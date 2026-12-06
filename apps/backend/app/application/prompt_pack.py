"""Use cases around prompt packs: episode prompt, importing a pasted result, per-shot prompts, voice script."""

from sqlalchemy.orm import Session

from app.application import studio as svc
from app.core.errors import ValidationFailed
from app.domain import prompt_pack as pp
from app.models.studio import Character, Episode, EpisodeScene, EpisodeStatusEvent, WorldLocation

STYLE = (
    "Stylized 3D cartoon comedy, smooth clay-like materials, soft lighting, expressive faces, "
    "modern Vietnamese everyday setting."
)


def _char(c: Character) -> dict:
    return {
        "code": c.code,
        "display_name": c.display_name,
        "personality": c.personality,
        "outfit": c.outfit,
        "role": c.role,
        "prompt_template": c.prompt_template,
        "negative_prompt": c.negative_prompt,
    }


def _loc(x: WorldLocation) -> dict:
    return {
        "code": x.code,
        "name": x.name,
        "description": x.description,
        "architecture": x.architecture,
        "props": x.props,
    }


def episode_prompt(db: Session, channel_id: str, topic: str, target_seconds: int, shot_count: int) -> str:
    ch = svc.channel(db, channel_id)
    chars = svc.list_characters(db, channel_id)
    locs = svc.list_locations(db, channel_id)
    if not chars or not locs:
        raise ValidationFailed("Load the channel starter data first (characters and locations are missing)")
    series = next(iter(svc.list_series(db, channel_id)), None)
    return pp.build_episode_prompt(
        channel={"name": ch.name, "tagline": ch.tagline, "audience": ch.audience},
        series={"name": series.name, "world_setting": series.world_setting} if series else None,
        characters=[_char(c) for c in chars],
        locations=[_loc(x) for x in locs],
        topic=topic.strip(),
        target_seconds=target_seconds,
        shot_count=shot_count,
    )


def preview_import(db: Session, channel_id: str, text: str) -> pp.ParsedEpisode:
    svc.channel(db, channel_id)
    chars = {c.code for c in svc.list_characters(db, channel_id)}
    locs = {x.code for x in svc.list_locations(db, channel_id)}
    try:
        return pp.parse_episode(text, chars, locs)
    except pp.PackError as exc:
        raise ValidationFailed(str(exc)) from exc


def import_episode(db: Session, channel_id: str, series_id: str, text: str) -> tuple[Episode, list[str]]:
    parsed = preview_import(db, channel_id, text)
    chars = {c.code: c for c in svc.list_characters(db, channel_id)}
    locs = {x.code: x for x in svc.list_locations(db, channel_id)}
    f = parsed.fields
    used_chars = {d["character_code"] for s in parsed.scenes for d in s.dialogue}
    used_locs = {s.location_code for s in parsed.scenes if s.location_code}
    ep = svc.create_episode(
        db,
        channel_id,
        {
            "series_id": series_id,
            "title": f["title"],
            "logline": f["logline"],
            "premise": f["premise"],
            "platform": "tiktok",
            "format": "short",
            "target_duration_seconds": round(sum(s.duration_seconds for s in parsed.scenes)),
            "character_ids": [chars[c].id for c in used_chars],
            "location_ids": [locs[c].id for c in used_locs],
        },
    )
    svc.update_episode(db, ep.id, {b: f[b] for b in pp.BEATS})
    for ps in parsed.scenes:
        sc = svc.create_scene(
            db,
            ep.id,
            {
                "title": ps.title,
                "location_id": locs[ps.location_code].id if ps.location_code else None,
                "action": ps.action,
                "summary": ps.action,
                "duration_seconds": ps.duration_seconds,
                "sound_notes": ps.sound,
            },
        )
        svc.save_storyboard(
            db,
            sc.id,
            ps.image_description,
            [
                {
                    "shot_type": "",
                    "camera": ps.camera,
                    "description": ps.motion_description,
                    "duration": ps.duration_seconds,
                }
            ],
        )
        svc.replace_dialogue(
            db,
            sc.id,
            [
                {"character_id": chars[d["character_code"]].id, "line": d["line"], "emotion": d["emotion"]}
                for d in ps.dialogue
            ],
        )
    ep = db.get(Episode, ep.id)
    ep.script = "\n\n".join(
        f"[{i}] {s.title} ({s.duration_seconds:g}s)\n{s.action}\n"
        + "\n".join(f"- {d['character_code']}: {d['line']}" for d in s.dialogue)
        for i, s in enumerate(parsed.scenes, 1)
    )
    ep.status_events.append(
        EpisodeStatusEvent(
            from_status=ep.status, to_status="script_draft", note="Imported from pasted AI result"
        )
    )
    ep.status = "script_draft"  # a draft only: approval is always the user's decision
    db.commit()
    return ep, parsed.warnings


def _scene_context(db: Session, scene_id: str) -> tuple[EpisodeScene, list[Character], WorldLocation | None]:
    sc = svc.get_or_404(db, EpisodeScene, scene_id, "Scene")
    ordered: list[Character] = []
    for d in sc.dialogue:
        c = db.get(Character, d.character_id) if d.character_id else None
        if c and c not in ordered:
            ordered.append(c)
    loc = db.get(WorldLocation, sc.location_id) if sc.location_id else None
    return sc, ordered, loc


def shot_prompts(db: Session, scene_id: str) -> dict:
    sc, chars, loc = _scene_context(db, scene_id)
    motion = sc.shots[0] if sc.shots else {}
    negative = next((c.negative_prompt for c in chars if c.negative_prompt), "")
    return {
        "image_prompt": pp.build_image_prompt(
            characters=[_char(c) for c in chars],
            location=_loc(loc) if loc else None,
            image_description=sc.storyboard,
            fallback=sc.action,
            style=STYLE,
            negative=negative,
        ),
        "motion_prompt": pp.build_motion_prompt(
            motion_description=motion.get("description", ""),
            fallback=sc.action,
            camera=motion.get("camera", ""),
            seconds=sc.duration_seconds,
        ),
    }


def voice_script(db: Session, episode_id: str) -> str:
    ep = svc.get_or_404(db, Episode, episode_id, "Episode")
    out, n = [], 0
    for i, sc in enumerate(ep.scenes, 1):
        out.append(f"## Cảnh {i}: {sc.title}")
        for d in sc.dialogue:
            n += 1
            who = db.get(Character, d.character_id).display_name if d.character_id else d.speaker_label
            tone = f" ({d.emotion})" if d.emotion else ""
            out.append(f"{n:02d}. {who}{tone}: {d.line}")
    return "\n".join(out)
