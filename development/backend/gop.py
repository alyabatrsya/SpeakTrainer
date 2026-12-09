"""GOP (Goodness of Pronunciation) scoring on top of a CTC acoustic model."""
from __future__ import annotations

import math
import time

import numpy as np

from backend.config import DEFAULT_THRESHOLD, scoring_config
from backend.ctc import force_align
from backend.models import AcousticModel, get_model

_EXCLUDED_CACHE: dict[str, np.ndarray] = {}


def _clarity(gop: float, threshold: float = DEFAULT_THRESHOLD) -> float:
    """Monotone 0-100 index of a GOP value, centred just above the threshold."""
    x = max(-20.0, min(20.0, (gop - threshold + 1.2) / 1.2))
    return round(100.0 / (1.0 + math.exp(-x)), 1)


def _tokens_for_word(model: AcousticModel, word: dict):
    """Return (token ids, per-phone token counts) for one word, or None."""
    text = word.get("text", "")
    if model.kind == "char":
        ids = []
        for ch in "".join(c for c in text.lower() if c.isalpha() or c == "'"):
            tid = model.token_id(ch)
            if tid is None:
                return None
            ids.append(tid)
        return (ids, [(i, 1) for i in range(len(ids))]) if ids else None

    phones = word.get("phones") or []
    ids: list[int] = []
    groups: list[tuple[int, int]] = []
    for pi, phone in enumerate(phones):
        seq = model.tokens_for_phone(phone)
        if not seq:
            return None
        mapped = []
        for tok in seq:
            tid = model.token_id(tok)
            if tid is None:
                return None
            mapped.append(tid)
        ids.extend(mapped)
        groups.append((pi, len(mapped)))
    return (ids, groups) if ids else None


def _competitor_mask(model: AcousticModel, size: int) -> np.ndarray:
    key = (model.key, size)
    if key not in _EXCLUDED_CACHE:
        mask = np.ones(size, dtype=bool)
        for tid in model.excluded_ids:
            if 0 <= tid < size:
                mask[tid] = False
        _EXCLUDED_CACHE[key] = mask
    return _EXCLUDED_CACHE[key]


def score_raw(audio: np.ndarray, words: list[dict], model_key: str) -> dict:
    """Align once and return per-word, per-phone token-level GOPs.

    Each phone keeps one GOP per token, computed twice: over all aligned frames
    (trim=0) and with the first and last frame dropped (trim=1). Aggregation
    happens later, so one pass serves every tuning configuration.
    """
    t0 = time.perf_counter()
    model = get_model(model_key)

    stream: list[int] = []
    per_word: list[list[tuple[int, int, list[int], list[int]]]] = []
    word_base: list[int] = []
    for word in words:
        built = _tokens_for_word(model, word)
        if not built:
            per_word.append([])
            word_base.append(-1)
            continue
        ids, groups = built
        if stream and model.word_delim_id is not None:
            stream.append(model.word_delim_id)
        word_base.append(len(stream))
        items = []
        cursor = 0
        for pi, count in groups:
            items.append((pi, cursor, ids[cursor:cursor + count], ids))
            cursor += count
        per_word.append(items)
        stream.extend(ids)

    if not stream:
        return {"model": model_key, "words": [],
                "error": "Nothing to score: no known pronunciations in the transcript."}

    logp = model.log_probs(audio)
    vocab_size = logp.shape[1]
    if any(tid >= vocab_size for tid in stream):
        return {"model": model_key, "words": [],
                "error": "This model's tokenizer and output head do not match."}
    base_mask = _competitor_mask(model, vocab_size)
    spans = force_align(logp, stream, model.blank_id)
    elapsed = time.perf_counter() - t0
    if spans is None:
        return {"model": model_key, "words": [], "frames": int(logp.shape[0]),
                "error": "CTC alignment failed: the audio is too short for this transcript.",
                "elapsed_s": round(elapsed, 3)}

    results = []
    for wi, word in enumerate(words):
        items = per_word[wi]
        if not items:
            results.append({"index": wi, "text": word.get("text", ""), "status": "unscored",
                            "reason": "No pronunciation dictionary entry."})
            continue
        phonemes = []
        base = word_base[wi]
        for pi, offset, ids, all_ids in items:
            gops = []
            frames = []
            for k, tid in enumerate(ids):
                a, b = spans[base + offset + k]
                frames.append([int(a), int(b)])
                mask = base_mask.copy()
                for other in all_ids:
                    mask[other] = False
                if not mask.any():
                    mask = ~base_mask
                for trim, (lo, hi) in ((0, (a, b)), (1, (a + 1, b - 1))):
                    if hi < lo:
                        lo, hi = a, b
                    seg = logp[lo:hi + 1]
                    competitor = float(np.max(seg[:, mask]))
                    gops.append((trim, float(np.mean(seg[:, tid] - competitor))))
            by_trim = {0: [g for t, g in gops if t == 0],
                       1: [g for t, g in gops if t == 1]}
            if model.kind == "char":
                phone_label = model.id_to_token.get(ids[0], "?")
            else:
                phones = word.get("phones") or []
                phone_label = phones[pi] if pi < len(phones) else f"phone{pi}"
            phonemes.append({"phone": phone_label, "tokens": by_trim, "frames": frames})
        results.append({"index": wi, "text": word.get("text", ""), "status": "scored",
                        "phonemes": phonemes, "start": word.get("start"), "end": word.get("end")})

    return {"model": model_key, "words": results, "frames": int(logp.shape[0]),
            "elapsed_s": round(elapsed, 3)}


def _agg(values: list[float], how: str) -> float:
    if not values:
        return 0.0
    if how == "median":
        return float(np.median(values))
    if how == "min":
        return float(np.min(values))
    return float(np.mean(values))


def aggregate(raw: dict, cfg: dict | None = None, threshold: float = DEFAULT_THRESHOLD,
              want_details: bool = True) -> dict:
    """Collapse raw token GOPs into phone and word scores."""
    cfg = cfg or scoring_config()
    trim = int(cfg.get("trim", 0))
    phone_agg = cfg.get("phone_agg", "mean")
    word_agg = cfg.get("word_agg", "mean")

    words_out = []
    for word in raw.get("words", []):
        if word.get("status") != "scored":
            words_out.append(word)
            continue
        phone_scores = []
        phoneme_details = []
        for ph in word["phonemes"]:
            token_vals = ph["tokens"].get(trim) or ph["tokens"].get(0) or [0.0]
            gop = _agg(token_vals, phone_agg)
            phone_scores.append(gop)
            if want_details:
                phoneme_details.append({"phone": ph["phone"], "gop": round(gop, 3),
                                        "clarity": _clarity(gop, threshold), "frames": ph["frames"]})
        word_gop = _agg(phone_scores, word_agg)
        words_out.append({
            "index": word["index"], "text": word["text"], "status": "scored",
            "gop": round(word_gop, 3), "clarity": _clarity(word_gop, threshold),
            "correct": word_gop >= threshold, "phonemes": phoneme_details,
            "start": word.get("start"), "end": word.get("end"),
        })

    scored = [w for w in words_out if w.get("status") == "scored"]
    return {
        "model": raw.get("model"),
        "threshold": threshold,
        "config": cfg,
        "words": words_out,
        "n_words": len(words_out),
        "n_scored": len(scored),
        "n_incorrect": sum(1 for w in scored if not w["correct"]),
        "mean_gop": round(float(np.mean([w["gop"] for w in scored])), 3) if scored else None,
        "clarity": round(float(np.mean([w["clarity"] for w in scored])), 1) if scored else None,
        "elapsed_s": raw.get("elapsed_s"),
        "frames": raw.get("frames"),
    }


def score_utterance(audio: np.ndarray, words: list[dict], model_key: str,
                    threshold: float = DEFAULT_THRESHOLD, want_details: bool = True,
                    cfg: dict | None = None) -> dict:
    """Score every word against the audio using the tuned aggregation config."""
    raw = score_raw(audio, words, model_key)
    if raw.get("error"):
        return {"model": model_key, "threshold": threshold, "words": [],
                "error": raw["error"], "elapsed_s": raw.get("elapsed_s", 0)}
    return aggregate(raw, cfg=cfg, threshold=threshold, want_details=want_details)