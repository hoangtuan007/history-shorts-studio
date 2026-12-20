# History Shorts Studio

Đội agent Claude + Gemini làm YouTube Shorts lịch sử Việt Nam, **có cổng duyệt của Tuấn**
trước khi bất cứ thứ gì được public. Đây là bản chắt lọc từ 6 repo mã nguồn mở (xem
`docs/repo-review.md`).

A Claude + Gemini agent team for Vietnamese history Shorts. Claude writes and builds; Gemini
independently fact-checks, voices and watches the video; a human approves every upload.

## Pipeline

```
00 brief (Tuấn) → 1 researcher → 2 scriptwriter → 3 fact-checker[Gemini] ─┐
                         ▲                                  │ unsupported│
                         └──────────────────────────────────┘            ▼
          4 media[Gemini TTS] → 5 packager → 6 qa[Gemini watches + DoD] → 7 APPROVAL.md (Tuấn) → upload
```

| Agent (`.claude/agents/`) | Model | Output |
|---|---|---|
| `researcher` | Claude | `01_research/facts.json` — every fact sourced |
| `scriptwriter` | Claude | `02_script.md`, `02_claims.json` |
| `fact-checker` | **Gemini** + Google Search | `03_factcheck.json` |
| `media` | Claude + **Gemini TTS** + Whisper | storyboard, voice, captions, `final.mp4` |
| `packager` | Claude | `07_package/metadata.json` |
| `qa` | **Gemini** (watches video) + rules | `08_qa/` |

Every gate is a script with exit codes `0` pass / `1` fix-and-loop / `2` could-not-run
(**never** a pass). Details: `docs/definition-of-done.md`.

## Setup (máy nhà, Windows/macOS/Linux)

```bash
git clone <your-repo> && cd history-shorts-studio
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# + ffmpeg (with libass) on PATH
cp .env.example .env     # add GEMINI_API_KEY, pick a voice, set a Vietnamese font
python -m pytest -q      # offline tests, no API key needed
```

## Make one video

```bash
mkdir -p episodes/quang-trung-ra-bac
cp templates/episode/00_brief.md episodes/quang-trung-ra-bac/
# Tuấn fills in the brief — especially "Góc nhìn của Tuấn"
claude                    # open Claude Code in this folder
> /make-video quang-trung-ra-bac
```

Claude runs the stages and stops with a report. Then **Tuấn**:
1. watches `06_render/final.mp4` on his phone,
2. copies `templates/episode/APPROVAL.md` into the episode, pastes the `video_sha256` line from
   `08_qa/dod_report.md`, ticks the checklist,
3. uploads in **YouTube Studio** (Phase 1) using `07_package/metadata.json`.

Phase 2 (after the YouTube API audit): `python scripts/youtube_upload.py episodes/<slug>` —
uploads **private** only, and only if the approval's sha256 matches the current render.

## Scripts

| Script | Stage | What it does |
|---|---|---|
| `factcheck.py` | 3 | Gemini + Google Search verdict per claim |
| `tts.py` | 4 | Vietnamese voice via Gemini TTS (no mock fallback) |
| `captions.py` | 4 | Whisper timing + script spelling → `captions.srt`, `words.json` |
| `render_basic.py` | 4 | MVP renderer: designed cards + voice + burned captions, 1080×1920 |
| `title_lint.py` | 5 | Vietnamese title/thumbnail lint (adapted from youtube-agent-pro, MIT) |
| `video_qa.py` | 6 | Gemini watches `final.mp4`, issues with MM:SS |
| `check_package.py` | 6 | Deterministic Definition of Done |
| `youtube_upload.py` | Phase 2 | Private upload guarded by `APPROVAL.md` |

## Read before the first real video
- `docs/youtube-policy-notes.md` — API private-lock, "inauthentic content", AI disclosure
- `docs/model-split.md` — why Gemini runs through an API key, not the consumer CLI
- `docs/style-guide.md` — voice, never-do list, locked design system

## Known limits
- Model ids in `.env` are from Google's docs as of Dec 2026 — verify before first run.
- `render_basic.py` is static cards (no motion). Replace with Remotion when the format is proven.
- Gemini calls (`factcheck`, `tts`, `video_qa`) were not run live while building this repo; the
  offline tests fake Gemini. Do one supervised run and fix any SDK drift.

Third-party notices: `NOTICE.md`.
