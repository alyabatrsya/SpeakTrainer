"""Lazy model registry for the acoustic scoring models."""
from __future__ import annotations

import os
import threading

import numpy as np

from backend.config import ARPABET_CANDIDATES, EXCLUDED_TOKENS, MODELS, strip_stress

_LOCK = threading.Lock()
_CACHE: dict[str, "AcousticModel"] = {}


def _set_threads() -> None:
    try:
        import torch

        torch.set_num_threads(max(1, min(8, (os.cpu_count() or 4) - 1)))
    except Exception:
        pass


class AcousticModel:
    """Thin wrapper around a Wav2Vec2 CTC checkpoint."""

    def __init__(self, key: str):
        if key not in MODELS:
            raise KeyError(f"Unknown model '{key}'")
        import torch
        from transformers import AutoModelForCTC, Wav2Vec2Processor

        _set_threads()
        self.key = key
        self.spec = MODELS[key]
        self.hf_id = self.spec["hf_id"]
        self.kind = self.spec["kind"]
        self.torch = torch
        self.processor = Wav2Vec2Processor.from_pretrained(self.hf_id)
        self.model = AutoModelForCTC.from_pretrained(self.hf_id)
        self.model.eval()

        self.vocab = self.processor.tokenizer.get_vocab()
        self.id_to_token = {v: k for k, v in self.vocab.items()}
        self.blank_id = getattr(self.model.config, "pad_token_id", 0)
        if self.blank_id is None or self.blank_id not in self.id_to_token:
            self.blank_id = 0
        self.excluded_ids = {self.blank_id}
        for tok in EXCLUDED_TOKENS:
            tid = self.vocab.get(tok)
            if tid is not None:
                self.excluded_ids.add(tid)
        self.word_delim_id = self.vocab.get("|")

        # Resolve the ARPAbet -> model-token map for this vocabulary once.
        self.phone_map: dict[str, list[str]] = {}
        self.missing_phones: list[str] = []
        if self.kind == "phoneme":
            for phone, candidates in ARPABET_CANDIDATES.items():
                for seq in candidates:
                    if all(tok in self.vocab for tok in seq):
                        self.phone_map[phone] = seq
                        break
            self.missing_phones = sorted(set(ARPABET_CANDIDATES) - set(self.phone_map))

    # ------------------------------------------------------------------
    def token_id(self, token: str) -> int | None:
        if self.kind == "char":
            return self.vocab.get(token) or self.vocab.get(token.upper())
        return self.vocab.get(token)

    def tokens_for_phone(self, phone: str) -> list[str] | None:
        if self.kind != "phoneme":
            return None
        return self.phone_map.get(strip_stress(phone))

    def log_probs(self, audio: np.ndarray) -> np.ndarray:
        import torch

        inputs = self.processor(audio, sampling_rate=16_000, return_tensors="pt")
        with torch.inference_mode():
            logits = self.model(inputs.input_values).logits[0]
            logp = torch.log_softmax(logits.float(), dim=-1)
        return logp.numpy()

    def unload(self) -> None:
        self.model = None
        try:
            import gc

            gc.collect()
        except Exception:
            pass


def get_model(key: str) -> AcousticModel:
    if key in _CACHE:
        return _CACHE[key]
    with _LOCK:
        if key not in _CACHE:
            _CACHE[key] = AcousticModel(key)
    return _CACHE[key]


def release_model(key: str) -> None:
    with _LOCK:
        model = _CACHE.pop(key, None)
    if model is not None:
        model.unload()


def loaded_models() -> list[str]:
    return list(_CACHE.keys())