"""Offline test fixtures. The episode built here is DUMMY data for exercising the gates —
it is not real history and must never be used as content."""
import json
import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))


def write(p: Path, data) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(data if isinstance(data, str) else json.dumps(data, ensure_ascii=False), encoding="utf-8")


def tone_wav(path: Path, seconds: float = 12.0, rate: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * 220 * i / rate)))
                               for i in range(int(seconds * rate))))


SCENES = [
    {"id": "S1", "narration": "Câu mở đầu thử nghiệm với năm 1789.",
     "visual": {"type": "date_card", "heading": "1789", "body": "Mốc thời gian thử nghiệm"}},
    {"id": "S2", "narration": "Cảnh thứ hai thử bản đồ sơ đồ từ nam ra bắc.",
     "visual": {"type": "map", "heading": "Sơ đồ thử nghiệm",
                "points": [{"label": "Điểm A", "x": 0.5, "y": 0.85}, {"label": "Điểm B", "x": 0.45, "y": 0.15}],
                "arrows": [[0, 1]]}},
    {"id": "S3", "narration": "Cảnh thứ ba thử dòng thời gian và kết thúc.",
     "visual": {"type": "timeline", "heading": "Dòng thời gian",
                "points": [{"year": "1785", "label": "Mốc một"}, {"year": "1789", "label": "Mốc hai"}],
                "body": "Chữ tiếng Việt có dấu: Đ ơ ư ầ ể ỗ ự"}},
]


@pytest.fixture
def episode(tmp_path) -> Path:
    ep = tmp_path / "test-ep"
    write(ep / "00_brief.md", "# Brief\n\n## Chủ đề\nthử\n\n## Góc nhìn của Tuấn\n"
          "Đây là góc nhìn thử nghiệm đủ dài để vượt ngưỡng kiểm tra.\n\n## Khác\n")
    write(ep / "01_research" / "facts.json", [
        {"id": "F01", "claim": "dummy", "type": "date",
         "sources": [{"title": "A", "url": "https://example.org/a"}, {"title": "B", "url": "https://example.org/b"}]},
        {"id": "F02", "claim": "dummy 2", "type": "event", "sources": [{"title": "A", "url": "https://example.org/a"}]},
    ])
    write(ep / "02_claims.json", [{"sentence": "Câu mở đầu thử nghiệm với năm 1789.", "fact_ids": ["F01"]}])
    write(ep / "03_factcheck.json", {"passed": True, "summary": {"supported": 1}})
    write(ep / "04_storyboard.json", {"design": "dai-viet-dark", "scenes": SCENES})
    tone_wav(ep / "05_audio" / "voice.wav")
    write(ep / "05_audio" / "captions.srt", "1\n00:00:00,000 --> 00:00:02,000\nCâu mở đầu\n")
    vid = ep / "06_render" / "final.mp4"
    vid.parent.mkdir(parents=True)
    if shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=3",
                        "-f", "lavfi", "-i", "sine=d=3", "-shortest", "-c:v", "libx264", "-preset", "ultrafast",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", str(vid)], check=True)
    write(ep / "07_package" / "metadata.json", {
        "title": "Năm 1789: tiêu đề thử nghiệm cho kênh", "thumbnail_text": "MỐC LỊCH SỬ",
        "description": "Mô tả.\n\nNguồn:\n- A (https://example.org/a)", "tags": ["lịch sử"],
        "made_for_kids": False, "ai_disclosure": {"contains_synthetic_media": False, "reason": "thẻ minh hoạ"}})
    write(ep / "08_qa" / "gemini_video_qa.json", {"passed": True, "counts": {"blocker": 0}, "looks_realistic": False})
    return ep
