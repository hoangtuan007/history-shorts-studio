#!/usr/bin/env python3
"""PHASE 2 ONLY — upload an APPROVED episode to YouTube as PRIVATE (optionally scheduled).

    python scripts/youtube_upload.py episodes/<slug> [--publish-at 2027-01-10T19:00:00+07:00] [--dry-run]

Refuses to run unless:
  * episodes/<slug>/APPROVAL.md exists, says "approved_by: Tuấn", and its video_sha256 matches the
    current final.mp4 (so an approval can never cover a different render), and
  * check_package.py passes right now.
Never uploads as public. With --publish-at the video stays private until YouTube publishes it.

IMPORTANT: videos uploaded through an UNVERIFIED Google Cloud project are locked private by
YouTube. Until your project passes the YouTube API audit, keep uploading in YouTube Studio by hand
(Phase 1). See docs/youtube-policy-notes.md.

Setup: pip install google-api-python-client google-auth-oauthlib
       YT_CLIENT_SECRETS=.secrets/client_secret.json  (OAuth "Desktop app" client)
       The first run opens a browser for consent; the token is saved in .secrets/ (git-ignored).
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

from common import REPO, die, episode_dir, load_env, read_json, sha256

load_env()
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def approved(ep: Path, video: Path) -> None:
    ap = ep / "APPROVAL.md"
    if not ap.exists():
        die("no APPROVAL.md — Tuấn has not approved this episode", 1)
    text = ap.read_text(encoding="utf-8")
    if not re.search(r"^approved_by:\s*Tuấn\s*$", text, re.M):
        die("APPROVAL.md must contain the line 'approved_by: Tuấn'", 1)
    m = re.search(r"^\s*video_sha256:\s*([0-9a-f]{64})\s*$", text, re.M)
    if not m or m.group(1) != sha256(video):
        die("APPROVAL.md video_sha256 does not match the current final.mp4 — re-review and re-approve", 1)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("episode")
    p.add_argument("--publish-at", help="RFC 3339 time; the video stays private until then")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    ep = episode_dir(args.episode)
    video = ep / "06_render" / "final.mp4"
    if not video.exists():
        die(f"missing {video}")

    approved(ep, video)
    gate = subprocess.run([sys.executable, str(REPO / "scripts" / "check_package.py"), str(ep)])
    if gate.returncode != 0:
        die("check_package.py failed — not uploading", 1)

    meta = read_json(ep / "07_package" / "metadata.json")
    status = {
        "privacyStatus": "private",
        "selfDeclaredMadeForKids": bool(meta["made_for_kids"]),
        "containsSyntheticMedia": bool(meta["ai_disclosure"]["contains_synthetic_media"]),
    }
    if args.publish_at:
        status["publishAt"] = args.publish_at
    body = {
        "snippet": {"title": meta["title"], "description": meta["description"], "tags": meta.get("tags", []),
                    "categoryId": str(meta.get("category_id", "27")),
                    "defaultLanguage": meta.get("language", "vi"), "defaultAudioLanguage": meta.get("language", "vi")},
        "status": status,
    }
    if args.dry_run:
        import json
        print(json.dumps(body, ensure_ascii=False, indent=2))
        return

    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        die("pip install google-api-python-client google-auth-oauthlib")

    secrets = Path(os.environ.get("YT_CLIENT_SECRETS", REPO / ".secrets" / "client_secret.json"))
    token = REPO / ".secrets" / "youtube_token.json"
    creds = Credentials.from_authorized_user_file(str(token), SCOPES) if token.exists() else None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not secrets.exists():
                die(f"OAuth client file not found: {secrets}")
            creds = InstalledAppFlow.from_client_secrets_file(str(secrets), SCOPES).run_local_server(port=0)
        token.parent.mkdir(exist_ok=True)
        token.write_text(creds.to_json(), encoding="utf-8")

    yt = build("youtube", "v3", credentials=creds)
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(video), chunksize=-1, resumable=True))
    resp = None
    while resp is None:
        prog, resp = req.next_chunk()
        if prog:
            print(f"  uploaded {int(prog.progress() * 100)}%")
    vid = resp["id"]
    (ep / "UPLOADED.md").write_text(f"video_id: {vid}\nurl: https://youtu.be/{vid}\nstatus: private\n", encoding="utf-8")
    print(f"uploaded as PRIVATE: https://youtu.be/{vid}  (review in YouTube Studio before it goes public)")


if __name__ == "__main__":
    main()
