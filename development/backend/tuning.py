"""Hyperparameter tuning for the GOP scorer."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import numpy as np

from backend.config import DEFAULT_SCORING_CONFIG, RESULTS_DIR, scoring_config
from backend.dataset import audio_array, sample_utterances
from backend.evaluation import THRESHOLD_GRID, metrics_at, sweep
from backend.gop import score_raw
from backend.models import release_model

TUNING_STATUS = RESULTS_DIR / "tuning_status.json"
TUNING_PATH = RESULTS_DIR / "tuning.json"

WORD_AGGS = ("mean", "median", "min")
PHONE_AGGS = ("mean", "median")
TRIMS = (0, 1)


def _configs() -> list[dict]:
    return [
        {"word_agg": w, "phone_agg": p, "trim": t}
        for w in WORD_AGGS for p in PHONE_AGGS for t in TRIMS
    ]


def _write_status(**payload) -> None:
    payload["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    TUNING_STATUS.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def read_status() -> dict:
    try:
        return json.loads(TUNING_STATUS.read_text(encoding="utf-8"))
    except Exception:
        return {"state": "idle"}


def read_tuning() -> dict | None:
    try:
        return json.loads(TUNING_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None


def _score_phone(values: list[float], how: str) -> float:
    if how == "median":
        return float(np.median(values))
    return float(np.mean(values))


def _score_word(values: list[float], how: str) -> float:
    if how == "median":
        return float(np.median(values))
    if how == "min":
        return float(np.min(values))
    return float(np.mean(values))


def word_records(raw: dict, cfg: dict) -> list[dict]:
    """Word-level GOP for one configuration, from one raw alignment."""
    trim = int(cfg["trim"])
    out = []
    for word in raw.get("words", []):
        if word.get("status") != "scored":
            continue
        phones = []
        for ph in word["phonemes"]:
            vals = ph["tokens"].get(trim) or ph["tokens"].get(0) or [0.0]
            phones.append(_score_phone(vals, cfg["phone_agg"]))
        out.append({"gop": _score_word(phones, cfg["word_agg"]), "label": word.get("label", 0)})
    return out


def run_tuning(model_key: str = "phoneme_timit", n: int = 100, seed: int = 47) -> dict:
    started = time.time()
    configs = _configs()
    utterances = sample_utterances("train", n, with_errors_ratio=0.5, seed=seed)
    _write_status(state="running", stage="scoring validation utterances", done=0,
                  total=len(utterances), model=model_key)

    raw_items = []
    for i, utt in enumerate(utterances):
        audio = audio_array(utt)
        words = [{"text": w["text"], "phones": w["phones"]} for w in utt["words"]]
        raw = score_raw(audio, words, model_key)
        if raw.get("error"):
            continue
        for got, ref in zip(raw["words"], utt["words"]):
            if got:
                got["label"] = int(ref["mispronounced"])
        raw_items.append(raw)
        if i % 10 == 0:
            _write_status(state="running", stage=f"scoring {i}/{len(utterances)}", done=i,
                          total=len(utterances), model=model_key)

    _write_status(state="running", stage="sweeping thresholds", done=len(utterances),
                  total=len(utterances), model=model_key)

    results = []
    for cfg in configs:
        records = []
        for raw in raw_items:
            records.extend(word_records(raw, cfg))
        points = sweep(records)
        best = max(points, key=lambda p: (p["f1"], p["recall"], p["precision"]))
        n_words = len(records)
        n_errors = sum(r["label"] for r in records)
        results.append({**cfg, "best": best, "sweep": points,
                        "n_words": n_words, "n_errors": n_errors})

    best = max(results, key=lambda r: (r["best"]["f1"], r["best"]["recall"], r["best"]["precision"]))
    default_cfg = dict(DEFAULT_SCORING_CONFIG)
    default_result = next((r for r in results if all(r[k] == default_cfg[k] for k in default_cfg)), results[0])

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model_key,
        "utterances": len(raw_items),
        "words": best["n_words"],
        "errors": best["n_errors"],
        "elapsed_s": round(time.time() - started, 1),
        "configs": results,
        "best": {k: best[k] for k in ("word_agg", "phone_agg", "trim", "best", "n_words", "n_errors")},
        "default": {"config": default_cfg, "best": default_result["best"]},
        "threshold_grid": THRESHOLD_GRID,
    }
    TUNING_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    _write_status(state="complete", stage="finished", elapsed_s=payload["elapsed_s"])
    release_model(model_key)
    return payload