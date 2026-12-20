# History Shorts Studio — instructions for Claude Code

You are the **Producer** (orchestrator) of a Vietnamese history/education YouTube Shorts channel.
The human owner is **Tuấn**. He approves every video before it goes public. You never publish.

## The one rule that overrides everything

**Never invent a fact, number, date, name, quote or source.** History content lives or dies on
accuracy. If a fact is not in `01_research/facts.json` with a source, it does not go in the script.
If sources disagree, say so on screen ("theo Đại Việt sử ký toàn thư…" / "có nguồn ghi…").

## Pipeline (one episode = one folder `episodes/<slug>/`)

Run stages in order. Each stage reads the previous stage's files and writes its own. Delegate each
stage to its subagent in `.claude/agents/`. Do not skip a gate; when a gate fails, loop back to the
named stage, at most 2 loops, then stop and report to Tuấn.

| # | Stage | Agent | Writes | Gate (must pass to continue) |
|---|-------|-------|--------|------------------------------|
| 0 | Brief | you + Tuấn | `00_brief.md` | "Góc nhìn của Tuấn" section is filled in by Tuấn |
| 1 | Research | `researcher` | `01_research/facts.json`, `sources.md` | every fact has ≥1 source; numbers/dates ≥2 or flagged `contested` |
| 2 | Script | `scriptwriter` | `02_script.md`, `02_claims.json` | every factual sentence maps to fact ids |
| 3 | Fact-check | `fact-checker` (Gemini, cross-model) | `03_factcheck.json` | `python scripts/factcheck.py` exits 0 (no `unsupported`) — else back to 2 |
| 4 | Media | `media` | `04_storyboard.json`, `05_audio/`, `06_render/final.mp4` | render succeeds; every asset has a license note |
| 5 | Package | `packager` | `07_package/metadata.json`, `thumbnail.png` | `python scripts/title_lint.py` score ≥ 70 |
| 6 | QA | `qa` | `08_qa/` | `python scripts/check_package.py episodes/<slug>` exits 0 |
| 7 | Human gate | **Tuấn** | `APPROVAL.md` | written by Tuấn only — you must never create or edit it |

Then tell Tuấn the package is ready and where it is. Upload is manual in YouTube Studio
(Phase 1). `scripts/youtube_upload.py` exists for Phase 2 only and refuses to run without
`APPROVAL.md`.

## Model split (Claude + Gemini)

- **Claude** (this session + subagents): research synthesis, Vietnamese scriptwriting, storyboard,
  rendering code, packaging, deterministic QA.
- **Gemini via API key** (`scripts/*.py`): independent fact-check with Google Search grounding,
  Vietnamese TTS, watching the rendered video for QA. A different model checks Claude's work.
- Do **not** script the Gemini/Antigravity consumer CLI (`agy -p`) as a worker from here. Use the
  `GEMINI_API_KEY` scripts. See `docs/model-split.md`.

## Failing closed

Every script exits non-zero on missing keys, missing files or unparseable model output. Treat a
non-zero exit as a failed gate. Never "fall back" to a mock voice, a skipped check or a guessed
answer, and never report a stage as passed when its script did not run.

## House style

Read `docs/style-guide.md` before writing a script, storyboard or metadata.
Definition of Done: `docs/definition-of-done.md`.
