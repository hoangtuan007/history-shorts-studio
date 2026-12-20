import json
import os
import shutil
import subprocess
import sys
import time
import types

import pytest

import check_package
import common
import factcheck
import title_lint
from captions import align, to_srt
from conftest import SCRIPTS, write

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


def run_main(module, argv, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x", *argv])
    with pytest.raises(SystemExit) as e:
        module.main()
    return e.value.code


# ---------- common ----------
@pytest.mark.parametrize("reply", [
    '[{"a": 1}]', '```json\n[{"a": 1}]\n```', 'Kết quả:\n[{"a": 1}]\nHết.'])
def test_extract_json_variants(reply):
    assert common.extract_json(reply) == [{"a": 1}]


@pytest.mark.parametrize("reply", ["", "không có json", "{broken"])
def test_extract_json_rejects_garbage(reply):
    with pytest.raises(ValueError):
        common.extract_json(reply)


# ---------- title lint ----------
def test_title_lint_vietnamese():
    good = title_lint.check("Quang Trung đại phá quân Thanh năm 1789", "5 NGÀY THẦN TỐC")
    bad = title_lint.check("SỐC!! Bí mật KINH HOÀNG không thể tin được về lịch sử", "bí mật lịch sử")
    assert good["score"] >= 70, good
    kinds = {k for k, _ in bad["issues"]}
    assert {"vague", "punctuation", "duplicate"} <= kinds
    assert good["score"] > bad["score"]


# ---------- captions ----------
def test_align_keeps_script_spelling():
    script = "Quang Trung tiến quân ra Bắc.".split()
    heard = [("quang", 0.0, 0.3), ("chung", 0.3, 0.6), ("tiến", 0.6, 0.9), ("quân", 0.9, 1.2),
             ("ra", 1.2, 1.4), ("bắc", 1.4, 1.8)]
    timed = align(script, heard)
    assert [w for w, _, _ in timed] == script            # spelling from the script, not Whisper
    assert timed[1][1] == pytest.approx(0.3)              # mis-heard word still gets a time
    srt = to_srt(timed, 6)
    assert "Quang Trung tiến quân ra Bắc." in srt and srt.startswith("1\n00:00:00,000")


# ---------- check_package ----------
@needs_ffmpeg
def test_valid_episode_passes(episode, monkeypatch):
    assert run_main(check_package, [str(episode)], monkeypatch) == 0
    assert "video_sha256:" in (episode / "08_qa" / "dod_report.md").read_text(encoding="utf-8")


@needs_ffmpeg
def test_missing_tuan_angle_fails(episode, monkeypatch):
    write(episode / "00_brief.md", "# Brief\n\n## Góc nhìn của Tuấn\n<!-- Tuấn viết ở đây -->\n")
    assert run_main(check_package, [str(episode)], monkeypatch) == 1


@needs_ffmpeg
def test_stale_factcheck_fails(episode, monkeypatch):
    time.sleep(0.05)
    (episode / "02_claims.json").touch()  # script edited after the fact-check
    assert run_main(check_package, [str(episode)], monkeypatch) == 1


@needs_ffmpeg
def test_realistic_frames_must_be_disclosed(episode, monkeypatch):
    write(episode / "08_qa" / "gemini_video_qa.json", {"passed": True, "counts": {}, "looks_realistic": True})
    assert run_main(check_package, [str(episode)], monkeypatch) == 1


@needs_ffmpeg
def test_missing_qa_report_fails(episode, monkeypatch):
    (episode / "08_qa" / "gemini_video_qa.json").unlink()
    assert run_main(check_package, [str(episode)], monkeypatch) == 1


# ---------- factcheck (Gemini faked, offline) ----------
def fake_gemini(reply_text):
    m = types.ModuleType("gemini_client")
    m.text_model = lambda: "fake"
    m.generate = lambda prompt, grounded=False, media=None: (reply_text, [])
    return m


@pytest.mark.parametrize("reply,code", [
    ('[{"index": 0, "verdict": "supported", "hedged": false, "reason": "ok"}]', 0),
    ('[{"index": 0, "verdict": "unsupported", "hedged": false, "reason": "sai năm"}]', 1),
    ('[{"index": 0, "verdict": "contested", "hedged": false, "reason": "nguồn khác nhau"}]', 1),
    ('[{"index": 0, "verdict": "contested", "hedged": true, "reason": "nguồn khác nhau"}]', 0),
    ("xin lỗi, tôi không chắc", 2),
    ('[{"index": 0, "verdict": "probably fine"}]', 2),
])
def test_factcheck_verdicts(episode, monkeypatch, reply, code):
    monkeypatch.setitem(sys.modules, "gemini_client", fake_gemini(reply))
    assert run_main(factcheck, [str(episode)], monkeypatch) == code


def test_factcheck_without_key_cannot_pass(episode):
    env = {k: v for k, v in os.environ.items() if k != "GEMINI_API_KEY"}
    env["GEMINI_API_KEY"] = ""
    r = subprocess.run([sys.executable, str(SCRIPTS / "factcheck.py"), str(episode)],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 2, r.stderr


def test_factcheck_rejects_unknown_fact_ids(episode, monkeypatch):
    write(episode / "02_claims.json", [{"sentence": "x", "fact_ids": ["F99"]}])
    monkeypatch.setitem(sys.modules, "gemini_client", fake_gemini("[]"))
    assert run_main(factcheck, [str(episode)], monkeypatch) == 1


# ---------- upload guard ----------
def test_upload_refuses_without_matching_approval(episode):
    script = str(SCRIPTS / "youtube_upload.py")
    r = subprocess.run([sys.executable, script, str(episode), "--dry-run"], capture_output=True, text=True)
    assert r.returncode == 1 and "APPROVAL" in r.stderr
    write(episode / "APPROVAL.md", "approved_by: Tuấn\nvideo_sha256: " + "0" * 64 + "\n")
    r = subprocess.run([sys.executable, script, str(episode), "--dry-run"], capture_output=True, text=True)
    assert r.returncode == 1 and "does not match" in r.stderr


@needs_ffmpeg
def test_upload_dry_run_is_private(episode):
    sha = common.sha256(episode / "06_render" / "final.mp4")
    write(episode / "APPROVAL.md", f"approved_by: Tuấn\nvideo_sha256: {sha}\n")
    r = subprocess.run([sys.executable, str(SCRIPTS / "youtube_upload.py"), str(episode), "--dry-run"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    body = json.loads(r.stdout[r.stdout.index("{\n  \"snippet\""):])
    assert body["status"]["privacyStatus"] == "private"
    assert body["status"]["containsSyntheticMedia"] is False


# ---------- renderer ----------
@needs_ffmpeg
def test_render_basic(episode):
    r = subprocess.run([sys.executable, str(SCRIPTS / "render_basic.py"), str(episode)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height:format=duration",
                            "-of", "json", str(episode / "06_render" / "final.mp4")], capture_output=True, text=True)
    info = json.loads(probe.stdout)
    assert info["streams"][0]["width"] == 1080 and info["streams"][0]["height"] == 1920
    assert float(info["format"]["duration"]) == pytest.approx(12.0, abs=0.5)
    # regression: captions must actually be burned in, inside the caption band below the cards
    still = episode / "still.png"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", "1", "-i", str(episode / "06_render" / "final.mp4"),
                    "-frames:v", "1", str(still)], check=True)
    from PIL import Image
    px = Image.open(still).convert("L").crop((0, 1350, 1080, 1700)).tobytes()
    assert sum(1 for p in px if p > 230) > 500, "no caption pixels in the caption band"
