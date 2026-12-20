#!/usr/bin/env python3
"""Lint a Vietnamese YouTube title + thumbnail-text pairing before publishing.

    python scripts/title_lint.py --title "…" --thumb "…"
    python scripts/title_lint.py titles.txt --thumb "…"      # one title per line, ranked
    python scripts/title_lint.py --title "…" --json

Adapted from title.py in ahmedsakri/youtube-agent-pro (MIT License,
Copyright (c) 2026 Ahmed Sakri, Copyright (c) 2026 Jake Schincariol — see NOTICE.md):
Unicode/diacritic-aware tokenising, Vietnamese stop words and vague words, and a year/number check
suited to history titles. The 60/40-character limits are conservative heuristics, not YouTube rules.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata

DESKTOP, MOBILE, HARD = 60, 40, 100
VAGUE = {"sốc", "bí mật", "khủng khiếp", "kinh hoàng", "không thể tin", "siêu", "cực", "đỉnh",
         "thật sự", "hay nhất", "tuyệt vời", "bất ngờ", "chấn động", "điên rồ"}
STOP = set(("của và là những các một trong với cho này đó về khi đã có không được thì mà để "
            "như nào gì ai sao tại vì bị ở ra vào lên từ").split())


def norm(t: str) -> str:
    return unicodedata.normalize("NFC", t).lower()


def words(t: str) -> list[str]:
    return re.findall(r"\w+", norm(t))


def check(title: str, thumb: str | None = None) -> dict:
    t = unicodedata.normalize("NFC", title.strip())
    n = len(t)
    issues, good = [], []
    if n > HARD:
        issues.append(("length", f"{n} ký tự — vượt giới hạn {HARD} của YouTube"))
    elif n > DESKTOP:
        issues.append(("length", f"{n} ký tự — desktop search thường cắt quanh {DESKTOP}"))
    else:
        good.append(f"{n} ký tự, trong ngưỡng {DESKTOP}")
    if n > MOBILE:
        head = t[:MOBILE].rsplit(" ", 1)[0]
        issues.append(("mobile", f'mobile feed có thể chỉ hiện "{head}…" — chủ thể còn trong đó không?'))
    caps = [w for w in t.split() if len(w) > 2 and w.isupper()]
    if len(caps) > 2:
        issues.append(("shouting", f"{len(caps)} từ VIẾT HOA — quá 2 là giống spam"))
    low = norm(t)
    vague = sorted(v for v in VAGUE if re.search(rf"(?<!\w){re.escape(v)}(?!\w)", low))
    if vague:
        issues.append(("vague", f"{', '.join(vague)} — thay bằng năm, tên người, con số"))
    years = re.findall(r"\b(1[0-9]{3}|[1-9][0-9]{2})\b", t)
    nums = re.findall(r"\d[\d.,]*", t)
    if years:
        good.append(f"có mốc năm ({', '.join(years[:2])})")
    elif nums:
        good.append(f"có con số cụ thể ({', '.join(nums[:2])})")
    else:
        issues.append(("no-number", "không có năm/con số — cân nhắc thêm nếu chính xác và hữu ích"))
    if "!!" in t or "??" in t:
        issues.append(("punctuation", "dấu !! / ?? lặp lại trông như clickbait"))
    if t.endswith("?"):
        good.append("tiêu đề dạng câu hỏi mở")
    front = [w for w in words(t)[:3] if w not in STOP]
    if not front:
        issues.append(("front-load", "3 từ đầu toàn hư từ — đưa chủ thể lên trước"))
    if thumb:
        tw, hw = set(words(t)) - STOP, set(words(thumb)) - STOP
        shared = tw & hw
        if shared:
            issues.append(("duplicate", f"thumbnail lặp lại tiêu đề ở: {', '.join(sorted(shared))}"))
        else:
            good.append("thumbnail và tiêu đề dùng từ khác nhau")
        if len(thumb.split()) > 4:
            issues.append(("thumb-length", f"{len(thumb.split())} từ trên thumbnail — tối đa 4 ở kích thước feed"))
    score = max(0, min(100, 100 - 14 * len(issues) + 4 * len(good)))
    return {"title": t, "chars": n, "score": score, "issues": issues, "good": good}


def show(r: dict) -> None:
    print(f'\n  "{r["title"]}"\n  {r["chars"]} ký tự   điểm {r["score"]}/100')
    for k, m in r["issues"]:
        print(f"    x  {k:<12} {m}")
    for m in r["good"]:
        print(f"    ok              {m}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?")
    ap.add_argument("--title")
    ap.add_argument("--thumb")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-score", type=int, default=None, help="exit 1 if the best title scores lower")
    args = ap.parse_args()
    if (args.file is None) == (args.title is None):
        ap.error("provide a text file or --title, not both")
    try:
        lines = [args.title] if args.title is not None else open(args.file, encoding="utf-8").read().splitlines()
    except OSError as exc:
        ap.error(str(exc))
    rows = sorted((check(x, args.thumb) for x in lines if x.strip()), key=lambda r: -r["score"])
    if not rows:
        ap.error("no non-empty title given")
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            show(r)
        print()
    if args.min_score is not None and rows[0]["score"] < args.min_score:
        sys.exit(1)


if __name__ == "__main__":
    main()
