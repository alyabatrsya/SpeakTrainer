"""Audio loading helpers."""
import io
from pathlib import Path

import numpy as np
import soundfile as sf

from backend.config import SAMPLE_RATE


class AudioError(Exception):
    pass


def decode_audio_bytes(raw: bytes) -> np.ndarray:
    """Decode WAV/FLAC bytes to mono float32 at 16 kHz."""
    try:
        data, sr = sf.read(io.BytesIO(raw), dtype="float32", always_2d=False)
    except Exception as exc:  # pragma: no cover - depends on codec
        raise AudioError(f"Could not read audio: {exc}") from exc

    if data.ndim > 1:
        data = data.mean(axis=1)

    if sr != SAMPLE_RATE:
        data = resample(data, sr, SAMPLE_RATE)

    data = np.asarray(data, dtype=np.float32)
    peak = float(np.max(np.abs(data))) if data.size else 0.0
    if peak < 1e-4:
        raise AudioError("The recording is silent.")
    if peak > 1.0:
        data = data / peak
    return data


def load_audio(path: str | Path) -> np.ndarray:
    return decode_audio_bytes(Path(path).read_bytes())


def resample(data: np.ndarray, sr_in: int, sr_out: int) -> np.ndarray:
    if sr_in == sr_out:
        return data
    try:
        import librosa

        return librosa.resample(data, orig_sr=sr_in, target_sr=sr_out, res_type="soxr_hq")
    except Exception:
        # Linear fallback, good enough for speech at 16 kHz.
        n_out = int(round(len(data) * sr_out / sr_in))
        x_old = np.linspace(0, 1, len(data), endpoint=False)
        x_new = np.linspace(0, 1, n_out, endpoint=False)
        return np.interp(x_new, x_old, data).astype(np.float32)


def write_wav(path: str | Path, data: np.ndarray, sr: int = SAMPLE_RATE) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, data, sr)
    return path