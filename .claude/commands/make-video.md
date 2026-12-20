---
description: Produce one history Short end to end, stopping at Tuấn's approval gate
argument-hint: <slug> (episodes/<slug>/00_brief.md must exist)
---

Produce episode `$ARGUMENTS` following `CLAUDE.md`.

1. Read `episodes/$ARGUMENTS/00_brief.md`. If it is missing, or the "Góc nhìn của Tuấn" section
   is empty, stop and ask Tuấn to fill it in (copy `templates/episode/00_brief.md`).
2. Delegate stage by stage: `researcher` → `scriptwriter` → `fact-checker` → `media` →
   `packager` → `qa`. Respect every gate and the 2-loop limit.
3. After each stage, append one line to `episodes/$ARGUMENTS/LOG.md`:
   `YYYY-MM-DD HH:MM | stage | pass/fail | one-line note`.
4. Finish with a short report for Tuấn: what is ready, what is contested, what he must decide
   (AI disclosure, made-for-kids), and the path to the package. Do not create `APPROVAL.md`.
