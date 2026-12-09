"""Cached text-to-speech for correct pronunciation examples."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from backend.config import TTS_DIR

PUBLIC_DIR = Path(__file__).resolve().parent.parent / "assets" / "tts"


def _slug(text: str) -> str:
    clean = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return clean[:40] or "word"


def speech_file(text: str) -> Path | None:
    """Return a local mp3 path for ``text``, generating it on first use."""
    text = (text or "").strip()
    if not text:
        return None
    key = hashlib.sha1(text.lower().encode()).hexdigest()[:10]
    out_dir = PUBLIC_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{_slug(text)}-{key}.mp3"
    if path.exists() and path.stat().st_size > 0:
        return path
    try:
        from gtts import gTTS

        gTTS(text=text, lang="en", slow=False).save(str(path))
        return path
    except Exception as exc:
        print(f"[TTS] failed for '{text}': {exc}", flush=True)
        return None