#!/usr/bin/env python3
"""Stage 4 — Vietnamese captions from the real voice track (Whisper word timings).

    python scripts/captions.py episodes/<slug> [--model small] [--max-words 6]

Reads  05_audio/voice.wav, 04_storyboard.json (the script text is the spelling authority)
Writes 05_audio/captions.srt, 05_audio/words.json (per-word times, used by render_basic.py)
Exit   0 ok, 2 could not run.

Whisper gives the TIMING; the words shown come from the script, so diacritics are always right
even when Whisper mis-hears a name. Requires: pip install faster-whisper (runs on CPU).
"""
from __future__ import annotations

import argparse
import re
import unicodedata

from common import EXIT_PASS, die, episode_dir, read_json, write_json


def _norm(w: str) -> str:
    w = unicodedata.normalize("NFC", w.lower())
    return re.sub(r"[^\w]", "", w)


def ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def align(script_words: list[str], heard: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    """Give each script word a time by walking both sequences; unmatched words borrow neighbours."""
    out, j = [], 0
    for w in script_words:
        nw = _norm(w)
        hit = None
        for k in range(j, min(j + 4, len(heard))):  # small look-ahead absorbs Whisper slips
            if _norm(heard[k][0]) == nw:
                hit = k
                break
        if hit is not None:
            out.append((w, heard[hit][1], heard[hit][2]))
            j = hit + 1
        elif j < len(heard):
            out.append((w, heard[j][1], heard[j][2]))
            j += 1
        else:
            last = out[-1][2] if out else 0.0
            out.append((w, last, last + 0.3))
    return out


def to_srt(timed: list[tuple[str, float, float]], max_words: int) -> str:
    blocks, i, n = [], 0, 1
    while i < len(timed):
        chunk = timed[i:i + max_words]
        # break early at sentence punctuation so a caption never spans two sentences
        for k, (w, _, _) in enumerate(chunk):
            if w.endswith((".", "!", "?", ":")) and k < len(chunk) - 1:
                chunk = chunk[:k + 1]
                break
        start, end = chunk[0][1], max(chunk[-1][2], chunk[0][1] + 0.4)
        blocks.append(f"{n}\n{ts(start)} --> {ts(end)}\n{' '.join(w for w, _, _ in chunk)}\n")
        i += len(chunk)
        n += 1
    return "\n".join(blocks)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    ap.add_argument("--model", default="small")
    ap.add_argument("--max-words", type=int, default=6)
    args = ap.parse_args()
    ep = episode_dir(args.episode)

    wav = ep / "05_audio" / "voice.wav"
    if not wav.exists():
        die(f"missing {wav} — run scripts/tts.py first")
    board = read_json(ep / "04_storyboard.json")
    script_words = " ".join(s["narration"] for s in board["scenes"]).split()

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        die("pip install faster-whisper")
    try:
        model = WhisperModel(args.model, device="cpu", compute_type="int8")
        segments, _ = model.transcribe(str(wav), language="vi", word_timestamps=True)
        heard = [(w.word.strip(), w.start, w.end) for seg in segments for w in (seg.words or [])]
    except Exception as exc:
        die(f"Whisper failed: {exc}")
    if not heard:
        die("Whisper heard no words — check the voice track")

    timed = align(script_words, heard)
    srt = to_srt(timed, args.max_words)
    out = ep / "05_audio" / "captions.srt"
    out.write_text(srt, encoding="utf-8")
    # per-word timings let the renderer cut scenes exactly where their narration starts
    write_json(ep / "05_audio" / "words.json",
               [{"word": w, "start": round(s, 3), "end": round(e, 3)} for w, s, e in timed])
    print(f"wrote {out} ({len(script_words)} words, {srt.count('-->')} captions)")
    raise SystemExit(EXIT_PASS)


if __name__ == "__main__":
    main()
