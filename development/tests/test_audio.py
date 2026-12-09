"""Audio format handling: any sample rate / channel count becomes 16 kHz mono."""
import io

import numpy as np
import soundfile as sf

from backend.audio import decode_audio_bytes


def _wav_bytes(sr: int, channels: int, seconds: float = 0.5) -> bytes:
    t = np.linspace(0, seconds, int(sr * seconds), endpoint=False)
    tone = 0.2 * np.sin(2 * np.pi * 220 * t).astype(np.float32)
    data = np.stack([tone] * channels, axis=1) if channels > 1 else tone
    buf = io.BytesIO()
    sf.write(buf, data, sr, format="WAV", subtype="PCM_16")
    return buf.getvalue()


def test_stereo_44k_is_converted():
    audio = decode_audio_bytes(_wav_bytes(44100, 2))
    assert audio.ndim == 1
    assert audio.dtype == np.float32
    # 0.5 s at 16 kHz, allowing one sample of rounding
    assert abs(len(audio) - 8000) <= 1


def test_mono_16k_is_untouched():
    audio = decode_audio_bytes(_wav_bytes(16000, 1))
    assert audio.ndim == 1
    assert abs(len(audio) - 8000) <= 1


def test_silence_is_rejected():
    import pytest

    from backend.audio import AudioError

    buf = io.BytesIO()
    sf.write(buf, np.zeros(16000, dtype=np.float32), 16000, format="WAV")
    with pytest.raises(AudioError):
        decode_audio_bytes(buf.getvalue())