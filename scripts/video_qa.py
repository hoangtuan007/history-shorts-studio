#!/usr/bin/env python3
"""Stage 6, layer 1 — Gemini watches the rendered video and reports problems with timestamps.

    python scripts/video_qa.py episodes/<slug>

Reads  06_render/final.mp4, 04_storyboard.json, 05_audio/captions.srt (if present)
Writes 08_qa/gemini_video_qa.json
Exit   0 no blocker, 1 at least one blocker, 2 could not run
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from common import EXIT_FAIL, EXIT_PASS, die, episode_dir, extract_json, read_json, write_json

SEVERITIES = {"blocker", "major", "minor"}

PROMPT = """You are the final QA reviewer for a 9:16 Vietnamese history YouTube Short.
Watch the whole video (picture AND audio). The intended content is the storyboard below.

Report every problem you can see or hear, with a timestamp in MM:SS:
- text overflowing the frame, overlapping other text, or too small/low-contrast to read on a phone
- on-screen text or captions that contradict the narration or the storyboard
- Vietnamese spelling or diacritic errors (on screen or in captions)
- captions out of sync with the voice by more than ~0.5s
- mispronounced Vietnamese names/places in the voice-over
- any frame that could be mistaken for REAL footage or a real photo of a real person/event
- dead air, abrupt cuts, audio clipping

severity: "blocker" = must fix before publishing (wrong fact on screen, unreadable text,
misleading realistic imagery, broken audio); "major" = should fix; "minor" = polish.

Return ONLY JSON:
{{"issues": [{{"time": "MM:SS", "severity": "blocker|major|minor", "type": "…",
   "description": "… (Vietnamese)", "fix": "…"}}],
  "looks_realistic": false,
  "overall": "1-2 sentence verdict in Vietnamese"}}

Storyboard:
{storyboard}

Captions (SRT):
{captions}
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    args = ap.parse_args()
    ep = episode_dir(args.episode)

    video = ep / "06_render" / "final.mp4"
    if not video.exists():
        die(f"missing {video}")
    board = read_json(ep / "04_storyboard.json")
    srt_path = ep / "05_audio" / "captions.srt"
    captions = srt_path.read_text(encoding="utf-8") if srt_path.exists() else "(none)"

    import gemini_client

    try:
        f = gemini_client.upload_and_wait(video)
        text, _ = gemini_client.generate(
            PROMPT.format(storyboard=json.dumps(board, ensure_ascii=False, indent=1), captions=captions),
            media=f)
        reply = extract_json(text)
    except Exception as exc:
        die(f"Gemini video QA failed: {exc}")

    issues = reply.get("issues") if isinstance(reply, dict) else None
    if not isinstance(issues, list):
        die("Gemini reply has no 'issues' list")
    bad = [i for i in issues if i.get("severity") not in SEVERITIES]
    if bad:
        die(f"Gemini returned issues without a valid severity: {bad[:2]}")

    blockers = [i for i in issues if i["severity"] == "blocker"]
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "checker": f"gemini:{gemini_client.text_model()}",
        "looks_realistic": bool(reply.get("looks_realistic")),
        "overall": reply.get("overall", ""),
        "counts": {s: sum(i["severity"] == s for i in issues) for s in sorted(SEVERITIES)},
        "passed": not blockers,
        "issues": sorted(issues, key=lambda i: i.get("time", "")),
    }
    write_json(ep / "08_qa" / "gemini_video_qa.json", report)
    print(f"blocker={report['counts']['blocker']} major={report['counts']['major']} "
          f"minor={report['counts']['minor']} looks_realistic={report['looks_realistic']}")
    for i in report["issues"]:
        print(f"  [{i['severity']}] {i.get('time', '??:??')} {i.get('description', '')}")
    sys.exit(EXIT_PASS if report["passed"] else EXIT_FAIL)


if __name__ == "__main__":
    main()
