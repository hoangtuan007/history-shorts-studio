# Definition of Done — one episode

An episode is **Done** (ready for Tuấn's review) only when `python scripts/check_package.py
episodes/<slug>` exits 0. That script is this document in code; if you change one, change both.

| Area | Rule | Checked by |
|---|---|---|
| Authenticity | "Góc nhìn của Tuấn" in `00_brief.md` is written by Tuấn (≥ 20 chars) | check_package |
| Research | every fact has a source; numbers/dates have ≥ 2 or are `contested` | check_package |
| Script | every factual sentence maps to fact ids | check_package |
| Fact-check | Gemini verdicts: 0 `unsupported`, every `contested` is hedged; check is newer than the claims | factcheck.py + check_package |
| Assets | every external asset has source + license | check_package |
| Video | 9:16, has audio, ≤ 60 s, captions present | check_package (ffprobe) |
| Watch test | Gemini watched it: 0 `blocker` issues; QA newer than the render | video_qa.py + check_package |
| Disclosure | if Gemini thinks any frame looks realistic, `contains_synthetic_media` must be true | check_package |
| Package | title ≤ 100 chars, title lint ≥ 70, `Nguồn:` block with links, tags ≤ 500 chars, `made_for_kids` + `ai_disclosure` set explicitly | check_package |
| Human gate | Tuấn writes `APPROVAL.md` with the video's sha256 | Tuấn (upload script verifies) |

Exit codes everywhere: `0` pass · `1` content problem (loop back) · `2` could not run (**not** a pass).

Lesson taken from reviewing youtube-autopilot: its quality reviewer returned "approved" when the
AI check crashed ("falling back to pattern checks"). Here a crashed check is always a failure.
