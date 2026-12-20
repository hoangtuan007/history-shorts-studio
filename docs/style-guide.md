# Style guide — Sử Việt 60 giây

## Voice / Giọng kể
- Tiếng Việt chuẩn, câu ngắn, động từ mạnh. Kể như người dẫn phim tài liệu, không như bài giảng.
- Không mở đầu bằng "Xin chào các bạn". Câu đầu tiên là hook.
- Gọi tên đầy đủ lần đầu (Nguyễn Huệ – Quang Trung), sau đó dùng một tên cố định.
- Mốc thời gian: ghi cả âm lịch và dương lịch khi nguồn có (Tết Kỷ Dậu, đầu năm 1789).
- Số liệu tranh cãi luôn kèm nguồn trong câu: "sử nhà Thanh ghi…", "nhiều tài liệu ước tính…".

## What we never do
- Invent facts, quotes or "fun facts". Attribute quotes to historical figures only with a
  primary-source locator.
- Use novels (e.g. Hoàng Lê nhất thống chí) as if they were chronicles.
- Modern political commentary, insulting any nation or ethnic group, glorifying violence.
- Photorealistic depictions of real historical people or events.
- Other people's paintings, film stills, footage or music without a license.

## Locked design system: `dai-viet-dark`
Lock it so every video looks like the same channel (idea adapted from the "locked design system"
step in faceless-youtube-agents' presentation-slides skill).

| Token | Value |
|---|---|
| Background | `#14110F` (near-black, warm) |
| Text | `#F0E8D6` (parchment) |
| Accent | `#C8A24A` (old gold) — years, arrows, highlights |
| Muted | `#968C78` — labels, page counter |
| Fonts | one sans with Vietnamese glyphs (Be Vietnam Pro recommended), bold for headings |
| Safe area | keep text between y=220 and y=1350 on 1080×1920; captions live below |
| Motifs | thin gold rule, schematic maps (always labelled "không theo tỉ lệ"), timelines, date cards |

**Rule from faceless-youtube-agents' script-to-slides: the picture must show what the narration
says.** If the line is about a march north, the card is a map arrow, not a generic battle.

## Shorts format (MVP)
- 9:16, 1080×1920, 30 fps, ≤ 60 s (configurable: `SHORTS_MAX_SECONDS`).
- 5–7 scenes, ~8–10 s each. One idea per scene.
- Captions always on (burned in), max 6 words per caption.
