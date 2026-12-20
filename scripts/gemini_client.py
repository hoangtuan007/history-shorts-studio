"""Thin wrapper around the google-genai SDK, so model ids and SDK changes live in one place.

Model ids come from .env so you can follow Google's renames without touching code:
    GEMINI_TEXT_MODEL   default gemini-3.8-flash      (fact-check, video QA)
    GEMINI_TTS_MODEL    default gemini-3.8-flash-tts  (Vietnamese voice)

Verify the current ids at https://ai.google.dev/gemini-api/docs/models before first use.
Everything here raises on failure; callers turn that into exit code 2 (never a pass).
"""
from __future__ import annotations

import io
import os
import time
import wave
from pathlib import Path

from common import load_env

load_env()


def _client():
    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY is not set (put it in .env)")
    try:
        from google import genai
    except ImportError as exc:
        raise RuntimeError("pip install google-genai") from exc
    return genai.Client(api_key=key)


def text_model() -> str:
    return os.environ.get("GEMINI_TEXT_MODEL", "gemini-3.8-flash")


def tts_model() -> str:
    return os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")


def generate(prompt: str, *, grounded: bool = False, media=None) -> tuple[str, list[dict]]:
    """Return (reply_text, sources). sources = [{"title", "url"}] from Search grounding, if any."""
    from google.genai import types

    client = _client()
    config = None
    if grounded:
        config = types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())])
    contents = [media, prompt] if media is not None else prompt
    resp = client.models.generate_content(model=text_model(), contents=contents, config=config)
    text = resp.text or ""
    sources: list[dict] = []
    try:
        meta = resp.candidates[0].grounding_metadata
        for chunk in (meta.grounding_chunks or []) if meta else []:
            web = getattr(chunk, "web", None)
            if web and web.uri:
                sources.append({"title": web.title or "", "url": web.uri})
    except (AttributeError, IndexError, TypeError):
        pass  # grounding metadata shape varies by SDK version; text is still usable
    return text, sources


def upload_and_wait(path: Path, timeout_s: int = 300):
    """Upload a file with the Files API and wait until it is ACTIVE."""
    client = _client()
    f = client.files.upload(file=str(path))
    deadline = time.time() + timeout_s
    while f.state.name == "PROCESSING":
        if time.time() > deadline:
            raise TimeoutError(f"Gemini is still processing {path.name} after {timeout_s}s")
        time.sleep(3)
        f = client.files.get(name=f.name)
    if f.state.name != "ACTIVE":
        raise RuntimeError(f"Gemini could not process {path.name}: state {f.state.name}")
    return f


def synthesize_speech(text: str, voice: str, style: str | None = None) -> bytes:
    """Return WAV bytes. Handles both WAV replies and raw 24 kHz/16-bit/mono PCM replies."""
    from google.genai import types

    client = _client()
    prompt = f"{style}:\n{text}" if style else text
    resp = client.models.generate_content(
        model=tts_model(),
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)
                )
            ),
        ),
    )
    data = None
    for part in (resp.candidates[0].content.parts if resp.candidates else []):
        if getattr(part, "inline_data", None) and part.inline_data.data:
            data = part.inline_data.data
            break
    if not data:
        raise RuntimeError("Gemini TTS returned no audio")
    if data[:4] == b"RIFF":
        return data
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(data)
    return buf.getvalue()
