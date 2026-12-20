# Review of the 6 reference repos (20 Dec 2026)

Cloned with `--depth 1`, read, **not executed**. "Taken" = code or text adapted with attribution
(see `NOTICE.md`). "Idea" = design idea only, re-written from scratch.

| Repo | License | Last commit | Verdict |
|---|---|---|---|
| ahmedsakri/youtube-agent-pro | MIT | 2026-10 | **Best agent design. Taken.** |
| khaoss85/youtube-autopilot | **none** ("Add your license here") | 2025-12 | Ideas only — no code can be reused |
| yashaiguy-dev/faceless-youtube-agents | README says MIT, no LICENSE file | 2026-04 | Ideas only; security issues |
| harry0703/MoneyPrinterTurbo | MIT | 2026-12 (active) | Not agents; reference for subtitle alignment |
| gyoridavid/short-video-maker | MIT | 2026-12 | Remotion + Whisper reference; voices English-only |
| ivalenzuela/remotion-mcp-server | MIT | 2026-07 | Gemini TTS call pattern; avoid its mock fallback |

## What came from where

### ahmedsakri/youtube-agent-pro → agent architecture, packaging
- **Taken:** agent file convention (`name`/`description`/`tools`/`model` frontmatter, one specialist
  per file, "delegate here for…" descriptions); the producer → packager split; the rules "never
  invent a number, a result or a source" and "do not claim anything was uploaded or published";
  title + thumbnail as one pairing; `title.py` → ported to `scripts/title_lint.py` for Vietnamese
  (Unicode tokenising, VN stop/vague words, year check).
- **Not taken:** the 27 general creator skills (sponsors, collabs, analytics) — out of scope for
  an MVP; English-only heuristics (hook formulas, chapters — Shorts do not need chapters).
- Security: helpers are pure Python, no network calls in the skill scripts.

### khaoss85/youtube-autopilot → QA layering (idea only)
- **Idea:** two-layer quality gate (deterministic rules + LLM semantic check) and a separate
  monetization/compliance QA → our `check_package.py` + `video_qa.py`.
- **Avoided:** its reviewer *passes* when the AI check crashes ("falling back to pattern
  checks"). Our gates fail closed. Its trend-hunting → daily auto-publish loop is the
  mass-production pattern YouTube demonetizes; we keep a human gate on every video.

### yashaiguy-dev/faceless-youtube-agents → visual rules (idea only)
- **Idea:** "the image must depict exactly what the narration says"; a locked design system
  before generating visuals; uploading as private drafts. Re-written in `docs/style-guide.md`
  and `scripts/youtube_upload.py`.
- **Avoided:** `lib/media_host.py` uploads your files to file.io / an arbitrary endpoint to get
  public URLs — a data-leak risk. "Clone any channel's style" mode — copyright and
  inauthentic-content risk. `selfDeclaredMadeForKids` hard-coded to False and no AI-disclosure
  field.

### harry0703/MoneyPrinterTurbo → caption approach (idea only)
- **Idea:** use Whisper only for *timing* and keep the script as the spelling authority (its
  `subtitle.correct()` aligns script lines to Whisper cues). Our `captions.py` does this per word,
  which matters for Vietnamese diacritics and proper names.
- **Not taken:** the stock-footage matcher (Pexels has no Đại Việt footage) and the 40+ paid
  provider integrations.

### gyoridavid/short-video-maker → future renderer
- Clean Remotion composition (Portrait/Landscape) + whisper.cpp captions. Kokoro voices in this
  repo are English only, so it cannot voice Vietnamese. Candidate for replacing
  `render_basic.py` later.

### ivalenzuela/remotion-mcp-server → Gemini TTS
- **Idea:** the `generate_content` + `response_modalities=["AUDIO"]` + prebuilt voice pattern,
  re-written in `scripts/gemini_client.py`.
- **Avoided:** silent fallback to a 440 Hz "mock" WAV when the key is missing, and caption timings
  estimated from character counts. We fail instead, and take timings from Whisper.
