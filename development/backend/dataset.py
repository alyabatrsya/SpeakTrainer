"""SpeechOcean762 dataset access from the local parquet files."""
from __future__ import annotations

import io
import random
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from backend.audio import decode_audio_bytes
from backend.config import DATASET_DIR


class DatasetNotFound(Exception):
    pass


SPLITS = ("train", "test")


def split_path(split: str) -> Path:
    path = DATASET_DIR / f"{split}-00000-of-00001.parquet"
    if not path.exists():
        raise DatasetNotFound(f"Missing dataset file: {path}")
    return path


def _row_words(row: dict) -> list[dict]:
    words = []
    for w in row.get("words") or []:
        words.append({
            "text": (w.get("text") or "").strip(),
            "phones": list(w.get("phones") or []),
            "mispronounced": bool(w.get("mispronunciations")),
            "mispronunciations": list(w.get("mispronunciations") or []),
            "accuracy": w.get("accuracy"),
        })
    return [w for w in words if w["text"]]


def load_utterances(split: str = "test", limit: int | None = None,
                    only_with_errors: bool = False, seed: int = 13) -> list[dict]:
    """Load whole utterances (audio decoded) from a split, in parquet order."""
    pf = pq.ParquetFile(split_path(split))
    out: list[dict] = []
    for gi in range(pf.metadata.num_row_groups):
        table = pf.read_row_group(gi, columns=["text", "words", "audio", "speaker", "gender", "age", "accuracy"])
        for row in table.to_pylist():
            words = _row_words(row)
            if not words:
                continue
            if only_with_errors and not any(w["mispronounced"] for w in words):
                continue
            audio_bytes = (row.get("audio") or {}).get("bytes")
            if not audio_bytes:
                continue
            out.append({
                "text": row.get("text", ""),
                "words": words,
                "audio_bytes": audio_bytes,
                "speaker": row.get("speaker"),
                "gender": row.get("gender"),
                "age": row.get("age"),
                "accuracy": row.get("accuracy"),
                "n_errors": sum(1 for w in words if w["mispronounced"]),
            })
            if limit and not only_with_errors and len(out) >= limit:
                return out
    return out


def sample_utterances(split: str, n: int, with_errors_ratio: float = 0.5, seed: int = 13) -> list[dict]:
    """Sample n utterances, part of them containing at least one annotated error."""
    rng = random.Random(seed)
    n_err = int(round(n * with_errors_ratio))
    n_clean = n - n_err

    pf = pq.ParquetFile(split_path(split))
    err_rows, clean_rows = [], []
    for gi in range(pf.metadata.num_row_groups):
        table = pf.read_row_group(gi, columns=["text", "words", "audio", "speaker", "gender", "age", "accuracy"])
        for row in table.to_pylist():
            words = _row_words(row)
            if not words:
                continue
            bucket = err_rows if any(w["mispronounced"] for w in words) else clean_rows
            if len(bucket) < max(n_err, n_clean) * 2:
                bucket.append((row, words))
        if len(err_rows) >= n_err * 2 and len(clean_rows) >= n_clean * 2:
            break

    picked = rng.sample(err_rows, min(n_err, len(err_rows))) + rng.sample(clean_rows, min(n_clean, len(clean_rows)))
    rng.shuffle(picked)
    out = []
    for row, words in picked:
        audio_bytes = (row.get("audio") or {}).get("bytes")
        if not audio_bytes:
            continue
        out.append({
            "text": row.get("text", ""),
            "words": words,
            "audio_bytes": audio_bytes,
            "speaker": row.get("speaker"),
            "gender": row.get("gender"),
            "age": row.get("age"),
            "accuracy": row.get("accuracy"),
            "n_errors": sum(1 for w in words if w["mispronounced"]),
        })
    return out


def audio_array(utterance: dict) -> np.ndarray:
    return decode_audio_bytes(utterance["audio_bytes"])


def dataset_summary(split: str = "test") -> dict:
    pf = pq.ParquetFile(split_path(split))
    n_rows = pf.metadata.num_rows
    words_total = words_err = utt_err = 0
    speakers = set()
    per_age = {}
    for gi in range(pf.metadata.num_row_groups):
        table = pf.read_row_group(gi, columns=["words", "speaker", "age"])
        for row in table.to_pylist():
            speakers.add(row.get("speaker"))
            age = row.get("age")
            per_age[age] = per_age.get(age, 0) + 1
            has_err = False
            for w in row.get("words") or []:
                words_total += 1
                if w.get("mispronunciations"):
                    words_err += 1
                    has_err = True
            utt_err += int(has_err)
    return {
        "split": split,
        "utterances": n_rows,
        "speakers": len(speakers),
        "words": words_total,
        "error_words": words_err,
        "error_utterances": utt_err,
        "error_rate": round(words_err / words_total, 4) if words_total else 0.0,
        "age_groups": {str(k): v for k, v in sorted(per_age.items(), key=lambda kv: (kv[0] is None, kv[0]))},
    }