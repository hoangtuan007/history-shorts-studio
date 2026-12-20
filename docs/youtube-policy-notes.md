# YouTube policy notes (checked Dec 2026 — re-check before relying on them)

## 1. Uploading through the API
- Videos uploaded with `videos.insert` from an **unverified** Google Cloud project created after
  28 July 2020 are restricted to **private**. Lifting that needs a YouTube API compliance audit.
  Locked videos cannot be appealed; they must be re-uploaded through a verified client or Studio.
  → Phase 1: upload by hand in YouTube Studio. Phase 2: pass the audit, then `youtube_upload.py`.
  Source: https://developers.google.com/youtube/v3/docs/videos/insert
- Default quota: 100 `videos.insert` calls/day in their own bucket — far more than we need.
  Source: https://developers.google.com/youtube/v3/determine_quota_cost
- `status.containsSyntheticMedia` (AI disclosure) and `status.selfDeclaredMadeForKids` can be
  set on upload. `youtube_upload.py` takes both from `metadata.json`.

## 2. Monetization — "inauthentic content"
- YPP excludes mass-produced or repetitive content, including AI content made with generic
  templates and little variation. The policy is applied to the **whole channel**.
  Source: https://support.google.com/youtube/answer/1311392
- July 2026 guidance split inauthentic content into three categories: generic/repetitive/
  template-based; unsatisfying or off-putting; AI personas on sensitive topics.
- What this repo does about it: mandatory "Góc nhìn của Tuấn" in every brief, varied visual types
  per scene, real research with sources, a human approval on every video. Also vary the
  series format over time (not every video the same five cards).

## 3. AI disclosure
- Realistic AI-generated or meaningfully altered content must be disclosed; clearly unrealistic
  content (animation, stylized cards) and minor edits do not need it. Disclosing does not limit
  reach or monetization eligibility.
  Source: https://support.google.com/youtube/answer/14328491
- Our default (stylized cards + AI voice) is usually *not* "realistic", but an AI voice that
  could be taken for a real person, or any photorealistic image, changes that. Tuấn decides; the
  packager must explain its suggestion in `notes_for_tuan`.

## 4. Made for kids
- Decide per video from the brief's audience. History for teenagers/adults → usually `false`.
  If the content is primarily aimed at children, it is `true` (and comments, some features are
  disabled). When unsure, ask Tuấn.
