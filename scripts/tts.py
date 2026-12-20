#!/usr/bin/env python3
"""Stage 4 — Vietnamese voice-over with Gemini TTS.

    python scripts/tts.py episodes/<slug> [--voice Kore] [--style "…"]

Reads  04_storyboard.json (scene narration, in order)
Writes 05_audio/voice.wav, 05_audio/voice.json (duration, model, voice)
Exit   0 ok, 2 could not run. There is deliberately NO mock/silent fallback.

Pick a voice once, by ear, then keep it for the whole channel (set GEMINI_TTS_VOICE in .env).
"""
from __future__ import annotations

import argparse
import io
import os
import wave

from common import EXIT_PASS, die, episode_dir, read_json, write_json

DEFAULT_STYLE = ("Đọc bằng giọng tiếng Việt chuẩn, trầm và rõ ràng như người dẫn phim tài liệu "
                 "lịch sử, tốc độ vừa phải, ngắt nghỉ tự nhiên ở dấu câu")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    ap.add_argument("--voice", default=os.environ.get("GEMINI_TTS_VOICE", "Kore"))
    ap.add_argument("--style", default=DEFAULT_STYLE)
    args = ap.parse_args()
    ep = episode_dir(args.episode)

    board = read_json(ep / "04_storyboard.json")
    lines = [s.get("narration", "").strip() for s in board.get("scenes", [])]
    if not all(lines):
        die("every scene in 04_storyboard.json needs non-empty narration")
    text = "\n".join(lines)

    import gemini_client

    try:
        wav = gemini_client.synthesize_speech(text, args.voice, args.style)
    except Exception as exc:
        die(f"Gemini TTS failed: {exc}")

    out = ep / "05_audio" / "voice.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(wav)
    with wave.open(io.BytesIO(wav)) as w:
        duration = w.getnframes() / float(w.getframerate())
    if duration < 5:
        die(f"voice is only {duration:.1f}s — TTS output looks broken")
    write_json(ep / "05_audio" / "voice.json",
               {"duration_s": round(duration, 2), "model": gemini_client.tts_model(), "voice": args.voice})
    print(f"wrote {out} ({duration:.1f}s, voice {args.voice})")
    raise SystemExit(EXIT_PASS)


if __name__ == "__main__":
    main()
