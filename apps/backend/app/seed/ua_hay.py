"""Channel data for ỦA, HAY! / series XÓM ỦA, HAY! (data, not code logic). Idempotent: safe to run repeatedly.

Everything here is a proposal in draft state: characters are `draft`, the pilot episode stays at `script_draft`
(never approved), no reference images are created. Existing rows are never overwritten.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.application import studio as svc
from app.models import Channel
from app.models.studio import (
    Character,
    CharacterRelationship,
    ContentPillar,
    Episode,
    EpisodeStatusEvent,
    Series,
    WorldLocation,
)

CHANNEL_NAME = "ỦA, HAY!"
SERIES_SLUG = "xom-ua-hay"

STYLE = (
    "stylized 3D cartoon comedy character, smooth clay-like materials, soft studio lighting, "
    "clean plain light-gray background, big expressive eyes, friendly modern Vietnamese young adult"
)
NEGATIVE = (
    "different outfit, wrong clothing color, extra fingers, distorted face, realistic photo, text, watermark, "
    "extra people, blurry, changed hairstyle"
)

CHARACTERS = [
    dict(
        code="ua_hay_host",
        display_name="Host",
        gender="male",
        age_range="23-28",
        role="Người dẫn chuyện: dẫn dắt, kết nối tình huống, bình luận hài, có thể tham gia hội thoại.",
        description="Chàng trai hoạt ngôn, duyên dáng, biết quan sát và dẫn dắt câu chuyện của cả xóm.",
        personality="Hoạt ngôn, duyên dáng, thông minh, linh hoạt, biết quan sát, dẫn dắt.",
        appearance="Mặt hơi dài, nét hài; tóc đen ngắn hơi rối tự nhiên; cao trung bình; dáng cân đối.",
        outfit="Hoodie xanh dương, quần jeans xanh navy đậm, sneaker thể thao nhiều màu; không phụ kiện.",
        voice_profile="Nam, tiếng Việt phổ thông trung tính, tự nhiên; đổi tốc độ và sắc thái theo nội dung.",
        positive_traits=["duyên", "thông minh", "linh hoạt"],
        flaws=["hay nói nhiều", "thích bình luận chen vào"],
        catchphrases=["Ủa, hay!"],
        prompt="young Vietnamese man around 25, slightly long face with a playful humorous look, short black slightly messy hair, medium height, balanced build, blue hoodie, dark navy jeans, colorful multi-color sneakers, no accessories",
    ),
    dict(
        code="ua_hay_male_01",
        display_name="Nam 01",
        gender="male",
        age_range="20-28",
        role="Nguồn tình huống dở khóc dở cười, hay hiểu nhầm; có thể là trung tâm câu chuyện.",
        description="Chàng trai ngây ngô, thật thà, nghĩ đơn giản đến mức gây ra tình huống hài.",
        personality="Ngây ngô, hậu đậu, thật thà, dễ tin người, nghĩ đơn giản.",
        appearance="Mặt tròn, hơi mũm mĩm, tóc đen hơi rối, mắt biểu cảm.",
        outfit="Hoodie cam; quần tối giản và sneaker trơn (đề xuất).",
        voice_profile="Nam, giọng hiền, hơi chậm, hay kéo dài chữ cuối khi bối rối.",
        positive_traits=["thật thà", "tốt bụng"],
        flaws=["hậu đậu", "dễ hiểu nhầm", "hay né việc khó"],
        catchphrases=["Ơ, vậy hả?"],
        prompt="young Vietnamese man, round face, slightly chubby body, short black slightly messy hair, expressive eyes, bright orange hoodie, simple dark pants, plain sneakers, naive and good-natured look",
    ),
    dict(
        code="ua_hay_male_02",
        display_name="Nam 02",
        gender="male",
        age_range="20-28",
        role="Tạo kế hoạch, trò đùa, tình huống trớ trêu; có thể khởi xướng. Không phải phản diện mặc định.",
        description="Chàng trai tự tin, lém lỉnh, thích bày mưu tính kế, đôi khi quá tự tin vào kế hoạch của mình.",
        personality="Tự tin, lém lỉnh, thích bày mưu, có sức thuyết phục, đôi khi quá tự tin.",
        appearance="Dáng cân đối thể thao, tóc đen ngắn, nụ cười nhếch tự tin.",
        outfit="Áo bomber xanh lá, áo thun trắng, quần đen; sneaker trơn (đề xuất).",
        voice_profile="Nam, giọng nhanh, rõ, hơi tếu, chuyển sang cao giọng khi kế hoạch hỏng.",
        positive_traits=["nhanh trí", "thuyết phục"],
        flaws=["quá tự tin", "hay tính toán"],
        catchphrases=["Kế hoạch hoàn hảo!"],
        prompt="young Vietnamese man, fit athletic build, short black hair, green bomber jacket over a white t-shirt, black pants, confident sly smirk, plain sneakers",
    ),
    dict(
        code="ua_hay_female_01",
        display_name="Nữ 01",
        gender="female",
        age_range="20-28",
        role="Phản biện, phát hiện và giải quyết vấn đề, cân bằng nhóm.",
        description="Cô gái thông minh, sắc sảo, độc lập, nhìn ra điều mà các bạn nam bỏ qua.",
        personality="Thông minh, sắc sảo, độc lập, quan sát tốt, thẳng thắn.",
        appearance="Ánh mắt sắc, vẻ ngoài gọn gàng; tóc buộc gọn hoặc dài ngang vai (đề xuất).",
        outfit="Áo khoác tím nhạt, áo trắng, quần jeans xanh đậm, sneaker trắng tím.",
        voice_profile="Nữ, giọng rõ, điềm tĩnh, mỉa nhẹ đúng lúc.",
        positive_traits=["sắc sảo", "công bằng"],
        flaws=["hơi thẳng", "hay mỉa mai"],
        catchphrases=["Nghe có vẻ không ổn."],
        prompt="young Vietnamese woman, sharp intelligent eyes, light purple jacket over a white top, dark blue jeans, white and purple sneakers, confident and observant look",
    ),
]

RELATIONSHIPS = [
    (
        "ua_hay_male_01",
        "ua_hay_male_02",
        "bạn thân hay vướng nhau",
        "Nam 01 thật thà làm hỏng kế hoạch của Nam 02.",
        "Kế hoạch quá khôn đụng phải sự ngây thơ quá thật.",
    ),
    (
        "ua_hay_female_01",
        "ua_hay_male_01",
        "người nhìn ra vấn đề",
        "Nữ 01 thường là người đầu tiên nhận ra Nam 01 làm gì.",
        "Nữ 01 mỉa nhẹ, Nam 01 không nhận ra là bị mỉa.",
    ),
    (
        "ua_hay_female_01",
        "ua_hay_male_02",
        "phản biện",
        "Nữ 01 nhìn thấu và chặn các kế hoạch của Nam 02.",
        "Nam 02 càng tự tin, Nữ 01 càng bình thản.",
    ),
    (
        "ua_hay_host",
        "ua_hay_female_01",
        "người dẫn và người bình luận",
        "Host dẫn chuyện, hay bắt nhịp với nhận xét của Nữ 01.",
        "Hai người cùng thấy cái dở khóc dở cười.",
    ),
]

LOCATIONS = [
    (
        "LOC_ALLEY",
        "Con hẻm chính",
        "Con hẻm trung tâm của xóm, nơi mọi người đi qua và gặp nhau.",
        "Hẻm hẹp, tường sơn nhiều màu, dây điện, cột điện, mái tôn.",
        ["thùng carton", "xe máy dựng", "chậu cây"],
    ),
    (
        "LOC_GROCERY",
        "Tiệm tạp hóa",
        "Tiệm nhỏ đầu hẻm bán đồ ăn vặt và đồ dùng hằng ngày.",
        "Quầy gỗ, kệ đầy hàng, tủ kem, biển hiệu cũ.",
        ["kẹo", "snack", "tủ kem", "máy tính tiền cũ"],
    ),
    (
        "LOC_CAFE",
        "Quán cà phê",
        "Quán cà phê vỉa hè, chỗ cả nhóm ngồi tán chuyện.",
        "Bàn ghế nhựa thấp, mái che, quầy pha chế nhỏ.",
        ["ly cà phê", "bàn ghế nhựa", "quạt"],
    ),
    (
        "LOC_COMMON",
        "Khu vực sinh hoạt chung",
        "Khoảng sân chung của xóm cho mọi người tụ tập.",
        "Sân xi măng, ghế đá, cây lớn, bảng tin.",
        ["ghế đá", "bảng tin", "bóng đá"],
    ),
    (
        "LOC_HOST_HOME",
        "Nhà nhân vật dẫn chuyện",
        "Căn phòng gọn gàng của Host, nơi dẫn dắt khi cần.",
        "Phòng nhỏ hiện đại, cửa sổ nhìn ra xóm.",
        ["laptop", "micro", "đèn bàn"],
    ),
    (
        "LOC_HOME_M1",
        "Nhà Nam 01",
        "Phòng của Nam 01, bừa bộn nhưng ấm cúng.",
        "Phòng trọ, giường, kệ sách, tông cam.",
        ["gối", "quần áo vứt", "đồ ăn vặt"],
    ),
    (
        "LOC_HOME_M2",
        "Nhà Nam 02",
        "Phòng của Nam 02, nhiều kế hoạch dán đầy tường.",
        "Phòng gọn, bảng ghi kế hoạch, tông xanh lá.",
        ["bảng trắng", "sơ đồ kế hoạch"],
    ),
    (
        "LOC_HOME_F1",
        "Nhà Nữ 01",
        "Phòng của Nữ 01, ngăn nắp, tông tím nhạt.",
        "Phòng sáng, bàn làm việc sạch, rèm tím.",
        ["sổ ghi chép", "cây nhỏ"],
    ),
]

PILLARS = [
    (
        "chuyen-xom-minh",
        "Chuyện xóm mình",
        "Hàng xóm, tiền bạc, mượn đồ, ăn uống, sinh hoạt, hiểu lầm thường ngày.",
    ),
    (
        "tinh-huong-do-khoc-do-cuoi",
        "Tình huống dở khóc dở cười",
        "Hiểu nhầm, tranh luận, nói một đằng hiểu một nẻo, kế hoạch thất bại.",
    ),
    (
        "hoi-ban-than-bat-on",
        "Hội bạn thân bất ổn",
        "Trêu chọc, giúp đỡ, cạnh tranh, chơi khăm, hợp tác không thành.",
    ),
    (
        "goc-nhin-cuoc-song-hai-huoc",
        "Góc nhìn cuộc sống hài hước",
        "Công việc, tình bạn, tiền bạc, tình yêu, công nghệ, thói quen người Việt.",
    ),
]

# Pilot: 8 scenes = 8 shots (~73 s, 9:16). code -> speaker; None = Host voice-over.
H, A, B, F = "ua_hay_host", "ua_hay_male_01", "ua_hay_male_02", "ua_hay_female_01"
PILOT_SCENES = [
    (
        "Hook: quy luật của xóm",
        "LOC_ALLEY",
        8,
        "Host nhìn thẳng camera giữa con hẻm, phía sau Nam 01 rón rén đi ngang.",
        "Cận cảnh Host, lia ra sau thấy Nam 01 đi nhón chân.",
        "Nhạc nhẹ vui, tiếng bước chân nhón.",
        [(H, "Xóm mình có một quy luật: mượn tiền thì dễ, nhắc trả mới khó.", "dí dỏm")],
    ),
    (
        "Nam 02 nhắc nợ",
        "LOC_CAFE",
        10,
        "Nam 02 ngồi quán cà phê, Nam 01 bước tới. Nam 02 nhắc khoản 500 nghìn; Nam 01 bỗng nhìn đồng hồ không đeo rồi chạy mất.",
        "Hai người ngồi, cắt qua cận mặt Nam 01 bối rối.",
        "Tiếng ly, tiếng chạy vút.",
        [
            (B, "Này, năm trăm nghìn hôm trước, nhớ chứ?", "lịch sự nhưng đòi"),
            (A, "À… tuần sau nha. Giờ tao có hẹn gấp!", "bối rối"),
        ],
    ),
    (
        "Núp sau cột điện",
        "LOC_ALLEY",
        9,
        "Nam 01 núp sau cột điện nhỏ khi Nam 02 đi tới. Nữ 01 đi ngang và thấy.",
        "Toàn cảnh con hẻm, Nam 01 trốn, Nữ 01 liếc nhìn.",
        "Nhạc hồi hộp hài hước.",
        [
            (F, "Cột điện không che nổi cái áo cam đâu.", "mỉa nhẹ"),
            (A, "Suỵt! Coi như không thấy tao nha!", "hốt hoảng"),
        ],
    ),
    (
        "Có tiền mua sắm",
        "LOC_GROCERY",
        10,
        "Nữ 01 và Nam 02 thấy Nam 01 ôm đầy túi đồ, trả tiền rất thoải mái ở tiệm tạp hóa.",
        "Hai người nhìn qua cửa kính, cắt cận Nam 01 trả tiền.",
        "Tiếng máy tính tiền, nhạc 'ting'.",
        [
            (F, "Có tiền mua cả giỏ đồ mà không có tiền trả nợ à?", "nghi ngờ"),
            (B, "Hôm nay tao đòi cho bằng được.", "quyết tâm"),
        ],
    ),
    (
        "Đối chất: 'cứ cầm đi'",
        "LOC_COMMON",
        10,
        "Nam 02 chặn Nam 01 ở sân chung, Nữ 01 khoanh tay đứng xem.",
        "Hai người đối mặt, Nữ 01 ở góc khung.",
        "Tiếng gió, nhạc căng thẳng nhẹ.",
        [
            (B, "Trả tiền đi, tao thấy mày vừa mua cả đống đồ.", "tức"),
            (A, "Trả gì? Hôm đó mày nói 'cứ cầm đi' mà, tao tưởng mày cho.", "ngây thơ"),
            (B, "'Cứ cầm đi' là cầm tạm thôi!", "nổ tung"),
        ],
    ),
    (
        "Cú lật: về nhà Nam 01",
        "LOC_HOME_M1",
        10,
        "Nam 01 kéo mọi người về phòng: bóng bay, bánh kem, quà đã sẵn sàng.",
        "Cửa mở, góc rộng cả phòng, cắt cận mặt Nam 02 sững sờ.",
        "Nhạc sinh nhật, tiếng bóng bay.",
        [
            (A, "Tao tưởng mày cho nên mua quà sinh nhật cho mày nè!", "háo hức"),
            (B, "Hôm nay là sinh nhật tao thật à…", "chết lặng"),
        ],
    ),
    (
        "Payoff: bánh mua bằng tiền của mình",
        "LOC_HOME_M1",
        9,
        "Nam 02 nhìn cái bánh, thở dài rồi bật cười, Nữ 01 vỗ tay.",
        "Cận cảnh cái bánh, cắt Nam 02 cười méo xệch.",
        "Nhạc vui, tiếng vỗ tay.",
        [
            (B, "Vậy là tao đang ăn bánh mua bằng tiền của tao.", "bất lực"),
            (F, "Tiền đi một vòng rồi quay về bụng. Hay!", "mỉa nhẹ"),
        ],
    ),
    (
        "Kết và tease",
        "LOC_ALLEY",
        7,
        "Host quay lại con hẻm, Nam 01 đang hỏi Nam 02 về món nợ mới.",
        "Host nhìn camera, sau lưng hai người cãi nhau nhỏ.",
        "Nhạc kết, âm 'ting' hài.",
        [(H, "Tuần sau: Nam 02 đòi nợ… cái bánh. Ủa, hay!", "dí dỏm")],
    ),
]


def seed_ua_hay(db: Session) -> dict:
    """Create the ỦA, HAY! channel data if missing. Returns ids and counts of what was created."""
    created: dict[str, int] = {}
    ch = db.scalar(select(Channel).where(Channel.name == CHANNEL_NAME))
    if ch is None:
        ch = Channel(
            name=CHANNEL_NAME,
            slug="ua-hay",
            language="vi",
            market="Vietnam",
            tagline="Cười một chút. Biết thêm nhiều.",
            description="Hoạt hình 3D hài về đời thường trong một khu xóm Việt Nam.",
            audience="18-35",
            platforms=["tiktok", "youtube", "facebook"],
        )
        db.add(ch)
        db.commit()
        created["channel"] = 1
    if svc.current_brand(db, ch.id) is None:
        svc.update_brand(
            db,
            ch.id,
            dict(
                positioning="Vietnamese Animated Comedy; Animated Sitcom; Slice of Life.",
                personality=["vui vẻ", "gần gũi", "hóm hỉnh", "thông minh", "tinh nghịch"],
                tone_of_voice="Gần gũi, tự nhiên, không văn viết; hài từ tình huống và tính cách, không hài tục.",
                visual_rules="Hoạt hình 3D clay, màu tươi sáng hiện đại; giữ nguyên trang phục từng nhân vật.",
            ),
        )
    series = db.scalar(select(Series).where(Series.channel_id == ch.id, Series.slug == SERIES_SLUG))
    if series is None:
        series = svc.create_series(
            db,
            ch.id,
            dict(
                slug=SERIES_SLUG,
                name="XÓM ỦA, HAY!",
                tagline="Một xóm nhỏ, bốn tính cách, trăm chuyện dở khóc dở cười.",
                description="Khu xóm Việt Nam hiện đại, hàng xóm gặp nhau thường xuyên.",
                world_setting="Hiện đại, gần gũi văn hóa Việt; sự kiện tập trước có thể ảnh hưởng tập sau.",
                target_audience="18-35",
                format="short",
            ),
        )
        created["series"] = 1
    have = {c.code: c for c in db.scalars(select(Character).where(Character.channel_id == ch.id))}
    for c in CHARACTERS:
        if c["code"] in have:
            continue
        data = dict(c)
        data["prompt_template"] = f"{STYLE}, " + data.pop("prompt")
        data["negative_prompt"] = NEGATIVE
        have[c["code"]] = svc.create_character(db, ch.id, data)
        created["characters"] = created.get("characters", 0) + 1
    existing_rel = {
        (r.from_character_id, r.to_character_id) for r in db.scalars(select(CharacterRelationship))
    }
    for a, b, rtype, desc, dyn in RELATIONSHIPS:
        if (have[a].id, have[b].id) not in existing_rel:
            svc.create_relationship(
                db,
                ch.id,
                dict(
                    from_character_id=have[a].id,
                    to_character_id=have[b].id,
                    relation_type=rtype,
                    description=desc,
                    dynamics=dyn,
                ),
            )
    locs = {x.code: x for x in db.scalars(select(WorldLocation).where(WorldLocation.channel_id == ch.id))}
    for pos, (code, name, desc, arch, props) in enumerate(LOCATIONS):
        if code not in locs:
            locs[code] = svc.create_location(
                db,
                ch.id,
                dict(
                    code=code,
                    name=name,
                    description=desc,
                    architecture=arch,
                    props=props,
                    series_id=series.id,
                    position=pos,
                ),
            )
            created["locations"] = created.get("locations", 0) + 1
    pillars = {p.slug: p for p in db.scalars(select(ContentPillar).where(ContentPillar.channel_id == ch.id))}
    for pos, (slug, name, themes) in enumerate(PILLARS):
        if slug not in pillars:
            pillars[slug] = svc.create_pillar(
                db, ch.id, dict(slug=slug, name=name, objective=themes, position=pos)
            )
    pilot = db.scalar(select(Episode).where(Episode.series_id == series.id, Episode.number == 1))
    if pilot is None:
        pilot = _create_pilot(db, ch, series, have, locs, pillars["chuyen-xom-minh"])
        created["episodes"] = 1
    return {"channel_id": ch.id, "series_id": series.id, "pilot_episode_id": pilot.id, "created": created}


def _create_pilot(db, ch, series, chars, locs, pillar) -> Episode:  # noqa: ANN001
    ep = svc.create_episode(
        db,
        ch.id,
        dict(
            series_id=series.id,
            title="Thằng bạn mượn tiền không trả",
            pillar_id=pillar.id,
            logline="Nam 02 đòi nợ 500 nghìn, nhưng Nam 01 đã dùng nó theo cách không ai ngờ.",
            premise="Nam 01 mượn Nam 02 500.000 đồng rồi liên tục né chuyện trả. Cả xóm thấy Nam 01 vẫn mua sắm thoải mái. "
            "Hóa ra Nam 01 hiểu nhầm câu 'cứ cầm đi' là được cho tiền.",
            platform="tiktok",
            format="short",
            target_duration_seconds=73,
            character_ids=[c.id for c in chars.values()],
            location_ids=[x.id for x in locs.values()],
        ),
    )
    svc.update_episode(
        db,
        ep.id,
        dict(
            main_conflict="Đòi nợ 500 nghìn vs hiểu nhầm 'cứ cầm đi'.",
            hook="Host: mượn tiền thì dễ, nhắc trả mới khó.",
            context="Nam 01 nợ Nam 02 năm trăm nghìn và né mặt.",
            conflict="Nam 02 đòi nợ, Nam 01 né tránh.",
            escalation="Nam 02 và Nữ 01 phát hiện Nam 01 mua sắm thoải mái.",
            climax="Đối chất ở sân chung: Nam 01 nói được tặng vì câu 'cứ cầm đi'.",
            payoff="Nam 01 mua quà sinh nhật cho Nam 02 bằng chính 500 nghìn đó.",
            ending="Nam 02 ăn bánh mua bằng tiền của mình.",
            next_tease="Tuần sau: Nam 02 đòi nợ cái bánh.",
        ),
    )
    for sc in PILOT_SCENES:
        title, loc, dur, action, shot, sound, lines = sc
        scene = svc.create_scene(
            db,
            ep.id,
            dict(
                title=title,
                location_id=locs[loc].id,
                action=action,
                summary=action,
                duration_seconds=dur,
                sound_notes=sound,
            ),
        )
        svc.save_storyboard(
            db,
            scene.id,
            shot,
            [{"shot_type": "medium", "camera": "static", "description": shot, "duration": dur}],
        )
        svc.replace_dialogue(
            db,
            scene.id,
            [dict(character_id=chars[code].id, line=text, emotion=emo) for code, text, emo in lines],
        )
    ep = db.get(Episode, ep.id)
    ep.script = "\n\n".join(
        f"[{i + 1}] {s[0]} ({s[2]}s) @ {s[1]}\n{s[3]}\n" + "\n".join(f"- {ln[0]}: {ln[1]}" for ln in s[6])
        for i, s in enumerate(PILOT_SCENES)
    )
    ep.status_events.append(
        EpisodeStatusEvent(from_status=ep.status, to_status="script_draft", note="Seeded draft")
    )
    ep.status = "script_draft"
    db.commit()
    return ep
