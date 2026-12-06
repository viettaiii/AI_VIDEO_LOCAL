"""Prompt packs for external AI tools and validation of the JSON they return (pure logic, no I/O).

The app never calls an AI service: it builds a prompt for the user to copy, and parses what the user pastes back.
"""

import json
import re
from dataclasses import dataclass, field

# Field names of the JSON the external AI must return. Kept flat and simple so any chat AI can follow it.
RESULT_SCHEMA = """{
  "title": "tên tập",
  "logline": "một câu tóm tắt",
  "premise": "tiền đề 2-3 câu",
  "hook": "...", "context": "...", "conflict": "...", "escalation": "...",
  "climax": "...", "payoff": "...", "ending": "...", "next_tease": "...",
  "scenes": [
    {
      "title": "tên cảnh",
      "location_code": "một mã địa điểm trong danh sách, ví dụ LOC_ALLEY",
      "duration_seconds": 9,
      "action": "hành động và biểu cảm diễn ra",
      "image_description": "khung hình tĩnh đầu cảnh: ai ở đâu, tư thế, góc máy",
      "motion_description": "chuyển động trong clip 5-9 giây: nhân vật và camera làm gì",
      "camera": "cỡ cảnh và góc máy",
      "sound": "âm thanh, nhạc, hiệu ứng",
      "dialogue": [ {"character_code": "một mã nhân vật trong danh sách", "line": "câu thoại", "emotion": "cảm xúc"} ]
    }
  ]
}"""


def build_episode_prompt(
    *,
    channel: dict,
    series: dict | None,
    characters: list[dict],
    locations: list[dict],
    topic: str,
    target_seconds: int,
    shot_count: int,
) -> str:
    chars = "\n".join(
        f"- {c['code']} ({c['display_name']}): {c['personality']} Trang phục: {c['outfit']} Vai trò: {c['role']}"
        for c in characters
    )
    locs = "\n".join(f"- {x['code']} ({x['name']}): {x['description']}" for x in locations)
    world = f"\nBối cảnh series: {series['name']} - {series['world_setting']}" if series else ""
    per_shot = max(3, round(target_seconds / max(shot_count, 1)))
    return f"""Bạn là biên kịch cho kênh hoạt hình 3D hài "{channel["name"]}" {("(" + channel["tagline"] + ")") if channel.get("tagline") else ""}.
Khán giả: {channel.get("audience") or "18-35"}, tiếng Việt. Giọng điệu: gần gũi, hóm hỉnh, hội thoại tự nhiên không văn viết, hài từ tình huống và tính cách, không hài tục, không dùng slang lạm dụng.{world}

NHÂN VẬT (chỉ dùng các mã này, giữ đúng tính cách):
{chars}

ĐỊA ĐIỂM (chỉ dùng các mã này):
{locs}

CHỦ ĐỀ TẬP: {topic}

YÊU CẦU:
- Tổng thời lượng khoảng {target_seconds} giây, khoảng {shot_count} cảnh, mỗi cảnh khoảng {per_shot} giây, mỗi cảnh là một shot quay.
- Có đủ: hook ngay đầu, bối cảnh, xung đột, leo thang, cao trào, payoff, kết, và câu hé lộ tập sau.
- Mỗi cảnh có 1-3 câu thoại ngắn. Hành động đúng tính cách từng người.
- Đừng sao chép nhân vật hay kịch bản của kênh khác.
- image_description phải mô tả được thành MỘT ảnh tĩnh (không có chuyển động); motion_description mô tả chuyển động trong clip ngắn.

ĐỊNH DẠNG TRẢ LỜI: chỉ trả về MỘT khối JSON hợp lệ theo mẫu dưới đây, không giải thích thêm, không dùng dấu nháy cong.
{RESULT_SCHEMA}"""


@dataclass
class ParsedScene:
    title: str
    location_code: str | None
    duration_seconds: float
    action: str
    image_description: str
    motion_description: str
    camera: str
    sound: str
    dialogue: list[dict]


@dataclass
class ParsedEpisode:
    fields: dict
    scenes: list[ParsedScene]
    warnings: list[str] = field(default_factory=list)


class PackError(ValueError):
    """The pasted text cannot be imported; the message says what to fix."""


BEATS = ("hook", "context", "conflict", "escalation", "climax", "payoff", "ending", "next_tease")


def extract_json(text: str) -> dict:
    cleaned = re.sub(r"```(?:json)?", "", text).strip()
    cleaned = cleaned.replace("“", '"').replace("”", '"')
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise PackError("Không tìm thấy khối JSON trong văn bản đã dán.")
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise PackError(f"JSON không hợp lệ (dòng {exc.lineno}, cột {exc.colno}): {exc.msg}") from exc
    if not isinstance(data, dict):
        raise PackError("JSON phải là một đối tượng.")
    return data


def _s(v: object) -> str:
    return v.strip() if isinstance(v, str) else ""


def parse_episode(text: str, character_codes: set[str], location_codes: set[str]) -> ParsedEpisode:
    data = extract_json(text)
    title = _s(data.get("title"))
    if not title:
        raise PackError('Thiếu "title".')
    raw_scenes = data.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise PackError('Thiếu danh sách "scenes".')
    warnings: list[str] = []
    scenes: list[ParsedScene] = []
    for i, sc in enumerate(raw_scenes, 1):
        if not isinstance(sc, dict):
            raise PackError(f"Cảnh {i} không phải đối tượng JSON.")
        loc = _s(sc.get("location_code")) or None
        if loc and loc not in location_codes:
            raise PackError(
                f"Cảnh {i}: địa điểm {loc!r} không có trong danh sách ({', '.join(sorted(location_codes))})."
            )
        try:
            dur = float(sc.get("duration_seconds", 0))
        except (TypeError, ValueError):
            raise PackError(f"Cảnh {i}: duration_seconds phải là số.") from None
        if not 1 <= dur <= 60:
            raise PackError(f"Cảnh {i}: duration_seconds phải từ 1 đến 60 (nhận {dur}).")
        lines = []
        for j, d in enumerate(sc.get("dialogue") or [], 1):
            code, line = (
                _s(d.get("character_code")) if isinstance(d, dict) else "",
                _s(d.get("line")) if isinstance(d, dict) else "",
            )
            if code not in character_codes:
                raise PackError(
                    f"Cảnh {i}, thoại {j}: nhân vật {code!r} không có trong danh sách ({', '.join(sorted(character_codes))})."
                )
            if not line:
                raise PackError(f"Cảnh {i}, thoại {j}: câu thoại trống.")
            lines.append({"character_code": code, "line": line, "emotion": _s(d.get("emotion"))})
        if not lines:
            warnings.append(f"Cảnh {i} chưa có thoại.")
        if not _s(sc.get("image_description")):
            warnings.append(f"Cảnh {i} thiếu image_description (prompt ảnh sẽ dùng phần hành động).")
        scenes.append(
            ParsedScene(
                title=_s(sc.get("title")) or f"Cảnh {i}",
                location_code=loc,
                duration_seconds=dur,
                action=_s(sc.get("action")),
                image_description=_s(sc.get("image_description")),
                motion_description=_s(sc.get("motion_description")),
                camera=_s(sc.get("camera")),
                sound=_s(sc.get("sound")),
                dialogue=lines,
            )
        )
    total = sum(s.duration_seconds for s in scenes)
    if not 30 <= total <= 120:
        warnings.append(f"Tổng thời lượng {total:.0f}s nằm ngoài khoảng 30-120s của video ngắn.")
    fields = {"title": title[:300], "logline": _s(data.get("logline")), "premise": _s(data.get("premise"))}
    for b in BEATS:
        fields[b] = _s(data.get(b))
    missing = [b for b in BEATS if not fields[b]]
    if missing:
        warnings.append("Thiếu các mốc truyện: " + ", ".join(missing))
    return ParsedEpisode(fields, scenes, warnings)


def build_image_prompt(
    *,
    characters: list[dict],
    location: dict | None,
    image_description: str,
    fallback: str,
    style: str,
    negative: str,
) -> str:
    who = (
        "\n".join(f"- {c['display_name']}: {c['prompt_template']}" for c in characters) or "- (no characters)"
    )
    where = ""
    if location:
        where = f"Location: {location['name']}. {location['description']} {location['architecture']} Props: {', '.join(location['props'])}.\n"
    scene = image_description or fallback
    return (
        f"{style}\nCharacters (keep each design exactly the same as its reference image):\n{who}\n{where}"
        f"Scene: {scene}\nVertical 9:16 composition, one single still frame, no text, no watermark.\n"
        f"Negative prompt: {negative}"
    )


def build_motion_prompt(*, motion_description: str, fallback: str, camera: str, seconds: float) -> str:
    motion = motion_description or fallback
    cam = f" Camera: {camera}." if camera else ""
    return (
        f"Animate this still image into a {min(max(round(seconds), 3), 10)}-second clip. {motion}.{cam} "
        "Keep every character's face, hair and outfit exactly as in the image. Smooth natural motion, "
        "no scene change, no text, no new characters."
    )
