#!/usr/bin/env python3
"""Stage 3 gate — independent fact-check of the script by Gemini (Google Search grounded).

    python scripts/factcheck.py episodes/<slug> [--batch 5]

Reads  02_claims.json, 01_research/facts.json
Writes 03_factcheck.json
Exit   0 all claims supported, or contested AND hedged in the narration
       1 at least one unsupported claim, or a contested claim stated as settled fact
       2 could not run (key, API, unparseable reply, a claim with no verdict)
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone

from common import EXIT_ERROR, EXIT_FAIL, EXIT_PASS, die, episode_dir, extract_json, read_json, write_json

VERDICTS = {"supported", "contested", "unsupported"}

PROMPT = """You are an independent fact-checker for a Vietnamese history education video.
Another AI wrote the script; your job is to catch its mistakes. Be strict and use Google Search.

For EACH claim below:
1. Check it against the cited sources AND your own search of reputable sources
   (chính sử, academic, museum, encyclopedia). Novels and blogs are not enough on their own.
2. verdict:
   - "supported": reputable sources agree with the claim as worded.
   - "contested": reputable sources genuinely disagree (e.g. different troop counts or dates).
   - "unsupported": wrong, exaggerated, anachronistic, or you cannot find reputable support.
3. hedged: true if the sentence itself signals uncertainty/attribution
   (e.g. "theo sử cũ", "có nguồn ghi", "ước tính", "khoảng"); otherwise false.
4. reason: 1-2 sentences in Vietnamese. If unsupported, say what is wrong and the correct fact.

Return ONLY a JSON array, one object per claim, same order:
[{{"index": 0, "verdict": "supported|contested|unsupported", "hedged": true, "reason": "…",
   "source_urls": ["…"]}}]

Claims (with the facts and sources the script cites):
{claims}
"""


def build_items(claims, facts_by_id):
    items = []
    for i, c in enumerate(claims):
        cited = [facts_by_id[f] for f in c.get("fact_ids", []) if f in facts_by_id]
        items.append({
            "index": i,
            "sentence": c["sentence"],
            "cited_facts": [{"claim": f["claim"], "contested_in_research": f.get("contested", False),
                             "sources": f.get("sources", [])} for f in cited],
        })
    return items


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode")
    ap.add_argument("--batch", type=int, default=5)
    args = ap.parse_args()
    ep = episode_dir(args.episode)

    claims = read_json(ep / "02_claims.json")
    facts = read_json(ep / "01_research" / "facts.json")
    if not claims:
        die("02_claims.json is empty — a history script with no factual claims is suspicious")
    facts_by_id = {f["id"]: f for f in facts}

    missing = [c["sentence"] for c in claims if not c.get("fact_ids")]
    unknown = sorted({fid for c in claims for fid in c.get("fact_ids", []) if fid not in facts_by_id})
    if unknown:
        die(f"claims cite fact ids that are not in facts.json: {unknown}", EXIT_FAIL)

    import gemini_client  # imported late so --help works without the SDK

    items = build_items(claims, facts_by_id)
    results = []
    for start in range(0, len(items), args.batch):
        batch = items[start:start + args.batch]
        local = [dict(it, index=j) for j, it in enumerate(batch)]
        try:
            text, grounding = gemini_client.generate(
                PROMPT.format(claims=json.dumps(local, ensure_ascii=False, indent=1)), grounded=True)
            reply = extract_json(text)
        except Exception as exc:  # any API/parse failure is "could not run", never a pass
            die(f"Gemini fact-check failed on claims {start}-{start + len(batch) - 1}: {exc}")
        if not isinstance(reply, list):
            die("Gemini reply is not a JSON array")
        by_idx = {r.get("index"): r for r in reply if isinstance(r, dict)}
        for j, it in enumerate(batch):
            r = by_idx.get(j)
            if not r or r.get("verdict") not in VERDICTS:
                die(f"no valid verdict for claim: {it['sentence'][:80]}")
            results.append({
                "sentence": it["sentence"],
                "fact_ids": claims[start + j].get("fact_ids", []),
                "verdict": r["verdict"],
                "hedged": bool(r.get("hedged")),
                "reason": r.get("reason", ""),
                "source_urls": r.get("source_urls", []),
                "grounding_urls": [g["url"] for g in grounding][:8],
            })

    unsupported = [r for r in results if r["verdict"] == "unsupported"]
    unhedged = [r for r in results if r["verdict"] == "contested" and not r["hedged"]]
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "checker": f"gemini:{gemini_client.text_model()} + google_search",
        "summary": {v: sum(r["verdict"] == v for r in results) for v in sorted(VERDICTS)},
        "unhedged_contested": len(unhedged),
        "sentences_without_fact_ids": missing,
        "passed": not unsupported and not unhedged and not missing,
        "results": results,
    }
    write_json(ep / "03_factcheck.json", report)

    print(f"supported={report['summary']['supported']} contested={report['summary']['contested']} "
          f"unsupported={report['summary']['unsupported']} unhedged_contested={len(unhedged)}")
    for r in unsupported:
        print(f"  UNSUPPORTED: {r['sentence']}\n     -> {r['reason']}")
    for r in unhedged:
        print(f"  CONTESTED BUT STATED AS FACT: {r['sentence']}\n     -> {r['reason']}")
    for s in missing:
        print(f"  NO FACT IDS: {s}")
    sys.exit(EXIT_PASS if report["passed"] else EXIT_FAIL)


if __name__ == "__main__":
    main()
