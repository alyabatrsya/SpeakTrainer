"""Grapheme-to-phoneme for free speech (CMUdict based)."""
from __future__ import annotations

import re
import threading

_LOCK = threading.Lock()
_CMU = None


class G2PError(Exception):
    pass


def _load_cmudict():
    global _CMU
    with _LOCK:
        if _CMU is None:
            import nltk

            try:
                from nltk.corpus import cmudict

                _CMU = cmudict.dict()
            except LookupError:
                nltk.download("cmudict", quiet=True)
                from nltk.corpus import cmudict

                _CMU = cmudict.dict()
    return _CMU


def word_phones(word: str) -> list[str] | None:
    """ARPAbet phones for a word, stress stripped, or None when unknown."""
    clean = re.sub(r"[^a-zA-Z']", "", word).lower()
    if not clean:
        return None
    cmu = _load_cmudict()
    entry = cmu.get(clean)
    if not entry:
        return None
    return [re.sub(r"\d", "", p) for p in entry[0]]


def phonemize_text(text: str) -> list[dict]:
    """Split text into words with phones; unknown words keep phones=None."""
    out = []
    for raw in text.split():
        out.append({"text": raw, "phones": word_phones(raw)})
    return out