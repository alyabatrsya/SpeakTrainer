"""Whisper transcription with word timestamps."""
from __future__ import annotations

import os
import threading
import time

import numpy as np

from backend.config import ASR_MODELS

_LOCK = threading.Lock()
_CACHE: dict[str, object] = {}
_CACHE_ORDER: list[str] = []


def get_whisper(size: str = "base"):
    if size not in ASR_MODELS:
        raise KeyError(size)
    with _LOCK:
        if size not in _CACHE:
            import whisper

            _CACHE[size] = whisper.load_model(size)
            _CACHE_ORDER.append(size)
            # Keep at most one model resident on an 8 GB machine.
            while len(_CACHE_ORDER) > 1:
                old = _CACHE_ORDER.pop(0)
                _CACHE.pop(old, None)
    return _CACHE[size]


def transcribe(audio: np.ndarray, size: str = "base") -> dict:
    model = get_whisper(size)
    t0 = time.perf_counter()
    result = model.transcribe(
        audio,
        language="en",
        word_timestamps=True,
        fp16=False,
        condition_on_previous_text=False,
        temperature=0.0,
    )
    words = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []) or []:
            words.append({
                "word": w["word"].strip(),
                "start": float(w["start"]),
                "end": float(w["end"]),
            })
    return {
        "text": (result.get("text") or "").strip(),
        "words": [w for w in words if w["word"]],
        "language": result.get("language", "en"),
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "model": f"whisper-{size}",
    }


def release_whisper(size: str | None = None) -> None:
    """Drop cached Whisper models (optionally just one) to free RAM."""
    with _LOCK:
        keys = [size] if size in _CACHE else list(_CACHE.keys())
        for key in keys:
            _CACHE.pop(key, None)
            if key in _CACHE_ORDER:
                _CACHE_ORDER.remove(key)
    try:
        import gc

        gc.collect()
    except Exception:
        pass


def word_error_rate(reference: str, hypothesis: str) -> float:
    ref = reference.upper().split()
    hyp = hypothesis.upper().split()
    if not ref:
        return 0.0 if not hyp else 1.0
    prev = np.arange(len(hyp) + 1)
    for i, r in enumerate(ref, 1):
        cur = np.full(len(hyp) + 1, i)
        for j, h in enumerate(hyp, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (r != h))
        prev = cur
    return float(prev[-1] / len(ref))