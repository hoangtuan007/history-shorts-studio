# Model split — Claude + Gemini

| Work | Model | Why | Paid from |
|---|---|---|---|
| Orchestration, research synthesis, Vietnamese script, storyboard, render code, packaging | **Claude** (Claude Code session + subagents) | long-form writing + coding | Claude plan quota |
| Independent fact-check with Google Search | **Gemini** (`scripts/factcheck.py`) | a *different* model checks Claude's work; native Search grounding | Gemini API key |
| Vietnamese voice-over | **Gemini TTS** (`scripts/tts.py`) | Vietnamese is supported; style controlled by prompt | Gemini API key |
| Watching the final video | **Gemini** (`scripts/video_qa.py`) | native video understanding with timestamps | Gemini API key |
| Deep background research (optional) | **Gemini app** — Tuấn runs Deep Research himself and drops the export in `01_research/inbox/` | uses his Google AI subscription the way it is meant to be used: a person triggers it | Google AI plan |

## Why not drive the consumer Gemini/Antigravity CLI from Claude?

Since 18 June 2026, Google AI Pro/Ultra plans use the Antigravity CLI (`agy`) rather than
Gemini CLI. A reply on Google's developer forum (Nov 2026, not labelled as Google staff) said
scripting `agy -p` for tasks you write and trigger yourself is supported, but having *other AI
assistants queue jobs* for it to run as an autonomous worker is not supported on consumer plans.
The reply pointed to the Gemini API or a Google Cloud project for that instead.
That is exactly what this pipeline would do, so the automated Gemini steps use an API key.
Re-check the Antigravity terms yourself before changing this.

## Cost control
- Model ids live in `.env` (`GEMINI_TEXT_MODEL`, `GEMINI_TTS_MODEL`) — pick Flash-tier models.
- Fact-check batches 5 claims per call; one video ≈ 2–3 calls. Video QA = 1 upload + 1 call.
- Set a budget alert in Google Cloud / AI Studio before the first run.
