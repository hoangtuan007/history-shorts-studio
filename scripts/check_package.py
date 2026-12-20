#!/usr/bin/env python3
"""Stage 6, layer 2 — deterministic Definition-of-Done gate (no AI involved).

    python scripts/check_package.py episodes/<slug>

Writes 08_qa/dod_report.md
Exit   0 every check passed, 1 at least one failed

Each check is a plain rule from docs/definition-of-done.md. A missing file is a failure, never
a skip. Warnings do not block, but they are shown to Tuấn.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from common import EXIT_FAIL, EXIT_PASS, episode_dir, load_env, sha256
from title_lint import check as lint_title

load_env()
MAX_SECONDS = float(os.environ.get("SHORTS_MAX_SECONDS", "60"))
MIN_TITLE_SCORE = int(os.environ.get("MIN_TITLE_SCORE", "70"))


class Report:
    def __init__(self):
        self.rows: list[tuple[str, str, str]] = []

    def add(self, ok: bool | None, name: str, detail: str = "") -> None:
        self.rows.append(("PASS" if ok else "WARN" if ok is None else "FAIL", name, detail))

    @property
    def passed(self) -> bool:
        return all(s != "FAIL" for s, _, _ in self.rows)


def load(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def newer(a: Path, b: Path) -> bool:
    return a.exists() and b.exists() and a.stat().st_mtime >= b.stat().st_mtime


def check_brief(ep: Path, r: Report) -> None:
    brief = ep / "00_brief.md"
    if not brief.exists():
        return r.add(False, "brief", "00_brief.md missing")
    text = brief.read_text(encoding="utf-8")
    m = re.search(r"^##\s*Góc nhìn của Tuấn\s*$(.*?)(?=^##\s|\Z)", text, re.S | re.M)
    body = re.sub(r"<!--.*?-->", "", m.group(1), flags=re.S).strip() if m else ""
    r.add(len(body) >= 20, "góc nhìn của Tuấn", "filled in" if len(body) >= 20 else
          "section missing or empty — Tuấn must write the angle (anti 'inauthentic content')")


def check_research(ep: Path, r: Report) -> None:
    facts = load(ep / "01_research" / "facts.json")
    if not isinstance(facts, list) or not facts:
        return r.add(False, "facts.json", "missing or empty")
    no_src = [f.get("id") for f in facts if not any(s.get("url") or s.get("title") for s in f.get("sources", []))]
    r.add(not no_src, "every fact has a source", f"no source: {no_src}" if no_src else f"{len(facts)} facts")
    weak = [f.get("id") for f in facts if f.get("type") in ("number", "date")
            and len(f.get("sources", [])) < 2 and not f.get("contested")]
    r.add(not weak, "numbers/dates have ≥2 sources or are flagged contested",
          f"weak: {weak}" if weak else "ok")


def check_script(ep: Path, r: Report) -> None:
    claims = load(ep / "02_claims.json")
    if not isinstance(claims, list) or not claims:
        return r.add(False, "02_claims.json", "missing or empty")
    orphan = [c.get("sentence", "")[:50] for c in claims if not c.get("fact_ids")]
    r.add(not orphan, "every factual sentence cites fact ids", f"orphans: {orphan}" if orphan else f"{len(claims)} claims")
    fc_path = ep / "03_factcheck.json"
    fc = load(fc_path)
    if not isinstance(fc, dict):
        return r.add(False, "fact-check", "03_factcheck.json missing — run scripts/factcheck.py")
    r.add(bool(fc.get("passed")), "fact-check passed", json.dumps(fc.get("summary", {}), ensure_ascii=False))
    r.add(newer(fc_path, ep / "02_claims.json"), "fact-check is newer than the claims",
          "ok" if newer(fc_path, ep / "02_claims.json") else "claims changed after the fact-check — re-run it")


def check_storyboard(ep: Path, r: Report) -> None:
    board = load(ep / "04_storyboard.json")
    if not isinstance(board, dict) or not board.get("scenes"):
        return r.add(False, "storyboard", "04_storyboard.json missing or has no scenes")
    unlicensed = [f"{s.get('id')}:{a.get('path')}" for s in board["scenes"] for a in s.get("assets", [])
                  if not a.get("license") or not a.get("source")]
    r.add(not unlicensed, "every asset has source + license", f"missing: {unlicensed}" if unlicensed else "ok")


def ffprobe(path: Path) -> dict | None:
    if not shutil.which("ffprobe"):
        return None
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(out.stdout) if out.returncode == 0 else None


def check_video(ep: Path, r: Report) -> None:
    video = ep / "06_render" / "final.mp4"
    if not video.exists():
        return r.add(False, "final.mp4", "missing")
    info = ffprobe(video)
    if not info:
        return r.add(False, "video probe", "ffprobe missing or failed")
    vs = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    has_audio = any(s.get("codec_type") == "audio" for s in info.get("streams", []))
    dur = float(info.get("format", {}).get("duration", 0))
    if vs:
        w, h = vs[0].get("width", 0), vs[0].get("height", 0)
        r.add(h > 0 and abs(w / h - 9 / 16) < 0.01, "9:16 vertical", f"{w}x{h}")
    else:
        r.add(False, "video stream", "none found")
    r.add(has_audio, "has audio track")
    r.add(0 < dur <= MAX_SECONDS, f"duration ≤ {MAX_SECONDS:.0f}s", f"{dur:.1f}s")
    srt = ep / "05_audio" / "captions.srt"
    r.add(srt.exists() and "-->" in srt.read_text(encoding="utf-8"), "captions.srt present")


def check_metadata(ep: Path, r: Report) -> dict | None:
    meta = load(ep / "07_package" / "metadata.json")
    if not isinstance(meta, dict):
        r.add(False, "metadata.json", "missing or invalid")
        return None
    title = meta.get("title", "")
    r.add(0 < len(title) <= 100, "title length 1–100", f"{len(title)} chars")
    lint = lint_title(title, meta.get("thumbnail_text")) if title else {"score": 0, "issues": []}
    r.add(lint["score"] >= MIN_TITLE_SCORE, f"title lint ≥ {MIN_TITLE_SCORE}",
          f"{lint['score']} — " + "; ".join(k for k, _ in lint["issues"]))
    desc = meta.get("description", "")
    r.add("Nguồn" in desc and "http" in desc, "description has a 'Nguồn:' block with links")
    tags = meta.get("tags", [])
    tag_len = sum(len(t) for t in tags) + max(0, len(tags) - 1)
    r.add(isinstance(tags, list) and 0 < tag_len <= 500, "tags present, ≤ 500 chars total", f"{tag_len} chars")
    r.add(isinstance(meta.get("made_for_kids"), bool), "made_for_kids set explicitly")
    ai = meta.get("ai_disclosure", {})
    r.add(isinstance(ai.get("contains_synthetic_media"), bool) and bool(ai.get("reason")),
          "ai_disclosure set explicitly with a reason")
    thumb = ep / "07_package" / "thumbnail.png"
    r.add(True if thumb.exists() else None, "thumbnail.png", "ok" if thumb.exists() else "none (optional for Shorts)")
    return meta


def check_video_qa(ep: Path, r: Report, meta: dict | None) -> None:
    qa_path = ep / "08_qa" / "gemini_video_qa.json"
    qa = load(qa_path)
    if not isinstance(qa, dict):
        return r.add(False, "Gemini video QA", "missing — run scripts/video_qa.py")
    r.add(bool(qa.get("passed")), "Gemini video QA: no blockers", json.dumps(qa.get("counts", {})))
    video = ep / "06_render" / "final.mp4"
    r.add(newer(qa_path, video), "video QA is newer than the render",
          "ok" if newer(qa_path, video) else "video re-rendered after QA — re-run it")
    if meta and qa.get("looks_realistic"):
        disclosed = meta.get("ai_disclosure", {}).get("contains_synthetic_media") is True
        r.add(disclosed, "realistic-looking frames are disclosed",
              "Gemini says some frames look realistic, but contains_synthetic_media is not true")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    args = ap.parse_args()
    ep = episode_dir(args.episode)

    r = Report()
    check_brief(ep, r)
    check_research(ep, r)
    check_script(ep, r)
    check_storyboard(ep, r)
    check_video(ep, r)
    meta = check_metadata(ep, r)
    check_video_qa(ep, r, meta)
    r.add(True if not (ep / "APPROVAL.md").exists() else None, "not yet approved",
          "awaiting Tuấn" if not (ep / "APPROVAL.md").exists() else "APPROVAL.md already exists — re-check it is current")

    verdict = "PASS — ready for Tuấn's review" if r.passed else "FAIL — fix and re-run"
    lines = [f"# DoD report — {ep.name}", "", f"**{verdict}**", "", "| | Check | Detail |", "|---|---|---|"]
    lines += [f"| {s} | {n} | {d} |" for s, n, d in r.rows]
    video = ep / "06_render" / "final.mp4"
    if r.passed and video.exists():
        lines += ["", "To approve, copy `templates/episode/APPROVAL.md` into this folder, review the video,",
                  f"and paste this exact line into it:", "", f"    video_sha256: {sha256(video)}"]
    out = ep / "08_qa" / "dod_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for s, n, d in r.rows:
        print(f"{s:4}  {n}{'  — ' + d if d else ''}")
    print(f"\n{verdict}  ({out})")
    sys.exit(EXIT_PASS if r.passed else EXIT_FAIL)


if __name__ == "__main__":
    main()
