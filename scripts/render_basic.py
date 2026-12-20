#!/usr/bin/env python3
"""Stage 4 — MVP renderer: one designed 1080x1920 card per scene + voice + burned captions.

    python scripts/render_basic.py episodes/<slug> [--no-captions]

Reads  04_storyboard.json, 05_audio/voice.wav, 05_audio/words.json + captions.srt (if present)
Writes 06_render/frames/*.png, 06_render/final.mp4
Exit   0 ok, 2 could not run

Visual types (storyboard scene.visual.type):
  title       heading + body
  text        heading + body (generic beat)
  date_card   big year/date in `heading`, `body` underneath
  quote_card  `body` as a quote, `heading` as attribution
  timeline    `points`: [{"label": "…", "year": "1788"}, …]
  map         SCHEMATIC only: `points`: [{"label": "Phú Xuân", "x": 0.5, "y": 0.8}, …] and
              `arrows`: [[from_index, to_index], …]; x/y are 0..1 inside the map box.
              The card always says it is not to scale.

Fonts: set FONT_PATH / FONT_BOLD_PATH in .env to any TTF with Vietnamese glyphs
(Be Vietnam Pro, Noto Sans, Roboto…). Defaults to DejaVu Sans if installed.
This is a starting point — replace with Remotion later, keeping the same inputs/outputs.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import wave
from pathlib import Path

from common import EXIT_PASS, die, episode_dir, load_env, read_json

load_env()
W, H, FPS = 1080, 1920, 30
BG, FG, ACCENT, MUTED = (20, 17, 15), (240, 232, 214), (200, 162, 74), (150, 140, 120)
SAFE_TOP, SAFE_BOTTOM = 220, 1350  # keep clear of the Shorts UI and the caption band


def _font(bold: bool, size: int):
    from PIL import ImageFont
    candidates = [os.environ.get("FONT_BOLD_PATH" if bold else "FONT_PATH", ""),
                  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
                  else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for c in candidates:
        if c and Path(c).exists():
            return ImageFont.truetype(c, size)
    die("no Vietnamese-capable font found — set FONT_PATH and FONT_BOLD_PATH in .env")


def wrap(draw, text: str, font, max_w: int) -> list[str]:
    lines = []
    for para in (text or "").split("\n"):
        cur = ""
        for word in para.split():
            trial = f"{cur} {word}".strip()
            if draw.textlength(trial, font=font) <= max_w:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = word
        lines.append(cur)
    return [l for l in lines if l]


def block(draw, text, font, y, color, max_w=W - 160, gap=1.25, align="center") -> int:
    for line in wrap(draw, text, font, max_w):
        w = draw.textlength(line, font=font)
        x = (W - w) / 2 if align == "center" else 80
        draw.text((x, y), line, font=font, fill=color)
        y += int(font.size * gap)
    return y


def card(scene: dict, idx: int, total: int, channel: str):
    from PIL import Image, ImageDraw
    v = scene.get("visual", {})
    kind = v.get("type", "text")
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([60, 120, W - 60, 124], fill=ACCENT)
    d.text((60, 140), channel.upper(), font=_font(True, 34), fill=ACCENT)
    pg = f"{idx + 1}/{total}"
    f_small = _font(False, 30)
    d.text((W - 60 - d.textlength(pg, font=f_small), 144), pg, font=f_small, fill=MUTED)

    heading, body = v.get("heading", ""), v.get("body", "")
    if kind == "date_card":
        y = block(d, heading, _font(True, 220), 520, ACCENT)
        block(d, body, _font(False, 58), y + 40, FG)
    elif kind == "quote_card":
        y = block(d, f"“{body}”", _font(False, 64), 480, FG, gap=1.35)
        block(d, f"— {heading}", _font(True, 44), y + 40, ACCENT)
    elif kind == "timeline":
        y = block(d, heading, _font(True, 72), 330, FG)
        pts = v.get("points", [])
        if pts:
            ly = max(y + 160, 760)
            d.line([120, ly, W - 120, ly], fill=MUTED, width=6)
            step = (W - 240) / max(1, len(pts) - 1) if len(pts) > 1 else 0
            for i, p in enumerate(pts):
                x = 120 + step * i if len(pts) > 1 else W / 2
                d.ellipse([x - 18, ly - 18, x + 18, ly + 18], fill=ACCENT)
                for text, font, dy in ((p.get("year", ""), _font(True, 46), -90),
                                       (p.get("label", ""), _font(False, 36), 40)):
                    for k, line in enumerate(wrap(d, text, font, 260)):
                        lw = d.textlength(line, font=font)
                        d.text((min(max(x - lw / 2, 40), W - 40 - lw), ly + dy + k * 44), line, font=font, fill=FG)
        block(d, body, _font(False, 48), max(y + 520, 1060), FG)
    elif kind == "map":
        y = block(d, heading, _font(True, 64), 300, FG)
        box = [100, y + 30, W - 100, min(y + 30 + 760, SAFE_BOTTOM - 80)]
        d.rectangle(box, outline=MUTED, width=3)
        pts = v.get("points", [])
        xy = [(box[0] + p.get("x", 0.5) * (box[2] - box[0]), box[1] + p.get("y", 0.5) * (box[3] - box[1])) for p in pts]
        for a, b in v.get("arrows", []):
            if a < len(xy) and b < len(xy):
                d.line([xy[a], xy[b]], fill=ACCENT, width=10)
                bx, by = xy[b]
                d.ellipse([bx - 22, by - 22, bx + 22, by + 22], outline=ACCENT, width=8)
        f_lab = _font(True, 40)
        for (x, yy), p in zip(xy, pts):
            d.ellipse([x - 12, yy - 12, x + 12, yy + 12], fill=FG)
            lab = p.get("label", "")
            lw = d.textlength(lab, font=f_lab)
            d.text((min(max(x + 36, box[0] + 10), box[2] - lw - 10), yy - 24), lab, font=f_lab, fill=FG)
        d.text((box[0], box[3] + 14), "Sơ đồ minh hoạ, không theo tỉ lệ", font=_font(False, 30), fill=MUTED)
    else:  # title / text
        size = 96 if kind == "title" else 76
        y = block(d, heading, _font(True, size), 460 if kind == "title" else 420, FG)
        d.rectangle([W / 2 - 80, y + 30, W / 2 + 80, y + 36], fill=ACCENT)
        block(d, body, _font(False, 54), y + 90, FG)
    if v.get("on_screen_text"):
        block(d, v["on_screen_text"], _font(True, 52), SAFE_TOP + 20, ACCENT)
    return img


def scene_durations(ep: Path, scenes: list[dict], total: float) -> list[float]:
    counts = [len(s["narration"].split()) for s in scenes]
    words_file = ep / "05_audio" / "words.json"
    if words_file.exists():
        words = read_json(words_file)
        if len(words) == sum(counts):
            starts, i = [], 0
            for c in counts:
                starts.append(0.0 if i == 0 else words[i]["start"])
                i += c
            ends = starts[1:] + [total]
            return [max(0.5, e - s) for s, e in zip(starts, ends)]
        print("warning: words.json does not match the storyboard word count; splitting by word share")
    share = sum(counts)
    return [total * c / share for c in counts]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    ap.add_argument("--no-captions", action="store_true")
    args = ap.parse_args()
    ep = episode_dir(args.episode)
    if not shutil.which("ffmpeg"):
        die("ffmpeg is not installed")

    board = read_json(ep / "04_storyboard.json")
    scenes = board.get("scenes", [])
    if not scenes:
        die("storyboard has no scenes")
    voice = ep / "05_audio" / "voice.wav"
    if not voice.exists():
        die(f"missing {voice}")
    with wave.open(str(voice)) as w:
        total = w.getnframes() / float(w.getframerate())

    out_dir = ep / "06_render"
    frames = out_dir / "frames"
    frames.mkdir(parents=True, exist_ok=True)
    channel = os.environ.get("CHANNEL_NAME", "Sử Việt 60 giây")
    durs = scene_durations(ep, scenes, total)
    concat = []
    for i, s in enumerate(scenes):
        p = frames / f"{i:02d}_{s.get('id', i)}.png"
        card(s, i, len(scenes), channel).save(p)
        concat += [f"file '{p.resolve()}'", f"duration {durs[i]:.3f}"]
    concat.append(f"file '{p.resolve()}'")  # concat demuxer needs the last file repeated
    (out_dir / "concat.txt").write_text("\n".join(concat) + "\n", encoding="utf-8")

    srt = ep / "05_audio" / "captions.srt"
    vf = f"fps={FPS},format=yuv420p"
    if srt.exists() and not args.no_captions:
        font = Path(os.environ.get("FONT_BOLD_PATH") or "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        style = ("FontName={},FontSize=11,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,"
                 "BorderStyle=1,Outline=2,Shadow=0,Alignment=2,MarginV=48").format(font.stem.split("-")[0])
        esc = str(srt.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
        # fps must come BEFORE subtitles: the concat input has one frame per scene, and captions
        # are only drawn on frames that exist when the subtitles filter runs
        vf = f"fps={FPS},subtitles='{esc}':fontsdir='{font.parent}':force_style='{style}',format=yuv420p"
    elif not args.no_captions:
        print("warning: no captions.srt — rendering without captions (QA will flag this)")

    final = out_dir / "final.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(out_dir / "concat.txt"),
           "-i", str(voice), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(final)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        die(f"ffmpeg failed: {r.stderr.strip()[-800:]}")
    print(f"wrote {final} ({total:.1f}s, {len(scenes)} scenes)")
    raise SystemExit(EXIT_PASS)


if __name__ == "__main__":
    main()
