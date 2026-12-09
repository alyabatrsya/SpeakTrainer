"""Offline evaluation and model comparison on SpeechOcean762."""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import numpy as np

from backend.asr import release_whisper, transcribe, word_error_rate
from backend.config import ASR_MODELS, DEFAULT_THRESHOLD, MODELS, RESULTS_DIR, scoring_config
from backend.dataset import audio_array, sample_utterances
from backend.gop import score_utterance
from backend.models import release_model

STATUS_PATH = RESULTS_DIR / "eval_status.json"
COMPARISON_PATH = RESULTS_DIR / "model_comparison.json"
THRESHOLD_GRID = [round(x, 2) for x in np.arange(-2.0, 8.01, 0.2)]


def _write_status(**payload) -> None:
    payload["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    STATUS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def read_status() -> dict:
    try:
        return json.loads(STATUS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"state": "idle", "message": "No evaluation has run yet."}


def score_split(model_key: str, utterances: list[dict], threshold: float = DEFAULT_THRESHOLD) -> dict:
    records = []
    latencies = []
    failures = 0
    for i, utt in enumerate(utterances):
        audio = audio_array(utt)
        words = [{"text": w["text"], "phones": w["phones"]} for w in utt["words"]]
        result = score_utterance(audio, words, model_key, threshold, want_details=False)
        if result.get("error"):
            failures += 1
            continue
        latencies.append(result["elapsed_s"])
        for got, ref in zip(result["words"], utt["words"]):
            if not got or got.get("status") != "scored":
                continue
            records.append({
                "gop": got["gop"],
                "label": int(ref["mispronounced"]),
                "word": got["text"],
                "speaker": utt.get("speaker"),
            })
        if i % 10 == 0:
            _write_status(state="running", stage=f"{model_key}: {i}/{len(utterances)} utterances",
                          model=model_key, done=i, total=len(utterances))
    return {"records": records, "failures": failures,
            "mean_seconds": float(np.mean(latencies)) if latencies else None,
            "n_utterances": len(utterances)}


def metrics_at(records: list[dict], threshold: float) -> dict:
    tp = fp = fn = tn = 0
    for r in records:
        pred = r["gop"] < threshold
        true = r["label"] == 1
        if true and pred:
            tp += 1
        elif true and not pred:
            fn += 1
        elif not true and pred:
            fp += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    total = tp + fp + fn + tn
    return {
        "threshold": round(threshold, 3),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "accuracy": round((tp + tn) / total, 4) if total else 0.0,
        "specificity": round(tn / (tn + fp), 4) if tn + fp else 0.0,
    }


def sweep(records: list[dict], grid: list[float] | None = None) -> list[dict]:
    return [metrics_at(records, t) for t in (grid or THRESHOLD_GRID)]


def best_threshold(records: list[dict]) -> dict:
    points = sweep(records)
    best = max(points, key=lambda p: (p["f1"], p["recall"], p["precision"]))
    return best


def distribution(records: list[dict]) -> dict:
    correct = [r["gop"] for r in records if r["label"] == 0]
    errors = [r["gop"] for r in records if r["label"] == 1]
    edges = [round(float(x), 2) for x in np.arange(-10, 1.01, 0.5)]

    def hist(values):
        counts, _ = np.histogram(values, bins=edges)
        return [int(c) for c in counts]

    return {
        "edges": edges,
        "correct": hist(correct),
        "error": hist(errors),
        "correct_mean": round(float(np.mean(correct)), 3) if correct else None,
        "error_mean": round(float(np.mean(errors)), 3) if errors else None,
    }


def _asr_block(n: int) -> dict:
    utterances = sample_utterances("test", n, with_errors_ratio=0.3, seed=7)
    rows = []
    for size, spec in ASR_MODELS.items():
        wers, latencies, samples = [], [], []
        error = None
        for utt in utterances:
            audio = audio_array(utt)
            try:
                out = transcribe(audio, size)
            except Exception as exc:  # model download/OOM/timeout
                error = str(exc)
                break
            wers.append(word_error_rate(utt["text"], out["text"]))
            latencies.append(out["elapsed_s"])
            if len(samples) < 2:
                samples.append({"reference": utt["text"], "hypothesis": out["text"]})
        row = {
            "model": size,
            "label": spec["label"],
            "params": spec["params"],
            "n": len(wers),
            "samples": samples,
        }
        if wers:
            row.update({"wer": round(float(np.mean(wers)), 4),
                        "mean_seconds": round(float(np.mean(latencies)), 2)})
        if error and not wers:
            row["error"] = error
        rows.append(row)
        release_whisper(size)
    return {"utterances": len(utterances), "models": rows}


def run_evaluation(n_val: int = 100, n_test: int = 100, asr_n: int = 12,
                   model_keys: list[str] | None = None) -> dict:
    started = time.time()
    model_keys = model_keys or list(MODELS.keys())
    _write_status(state="running", stage="loading dataset", done=0, total=1)

    val = sample_utterances("train", n_val, with_errors_ratio=0.5, seed=13)
    test = sample_utterances("test", n_test, with_errors_ratio=0.5, seed=29)

    out_models = []
    for key in model_keys:
        _write_status(state="running", stage=f"scoring validation set with {key}", model=key)
        val_block = score_split(key, val)
        best = best_threshold(val_block["records"])
        _write_status(state="running", stage=f"scoring test set with {key}", model=key)
        test_block = score_split(key, test)
        final = metrics_at(test_block["records"], best["threshold"])
        out_models.append({
            "key": key,
            "label": MODELS[key]["label"],
            "hf_id": MODELS[key]["hf_id"],
            "note": MODELS[key]["note"],
            "kind": MODELS[key]["kind"],
            "tuned_threshold": best["threshold"],
            "validation": best,
            "test": final,
            "sweep": sweep(test_block["records"]),
            "distribution": distribution(test_block["records"]),
            "mean_seconds": test_block["mean_seconds"],
            "n_words": len(test_block["records"]),
            "n_errors": sum(r["label"] for r in test_block["records"]),
            "failures": test_block["failures"],
            "utterances": test_block["n_utterances"],
        })
        release_model(key)

    _write_status(state="running", stage="running ASR comparison")
    asr = _asr_block(asr_n)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "elapsed_s": round(time.time() - started, 1),
        "validation": {"utterances": len(val), "words": sum(len(u["words"]) for u in val)},
        "test": {"utterances": len(test), "words": sum(len(u["words"]) for u in test)},
        "default_threshold": DEFAULT_THRESHOLD,
        "scoring_config": scoring_config(),
        "models": out_models,
        "asr": asr,
    }
    COMPARISON_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    _write_status(state="complete", stage="finished", elapsed_s=payload["elapsed_s"])
    return payload


def read_results() -> dict | None:
    try:
        return json.loads(COMPARISON_PATH.read_text(encoding="utf-8"))
    except Exception:
        return None

def tuned_thresholds() -> dict:
    """Map model key -> threshold tuned on validation, if an evaluation exists."""
    data = read_results()
    if not data:
        return {}
    return {m["key"]: m["tuned_threshold"] for m in data.get("models", [])}
