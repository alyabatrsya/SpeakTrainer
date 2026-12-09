import numpy as np

from backend.ctc import force_align


def _logp(path):
    """Build a log-prob matrix that follows a known frame path."""
    vocab = {"_": 0, "a": 1, "b": 2, "c": 3}
    inv = {v: k for k, v in vocab.items()}
    T = len(path)
    logp = np.full((T, len(vocab)), -12.0)
    for t, sym in enumerate(path):
        logp[t, vocab[sym]] = -0.05
    return logp, vocab


def test_alignment_recovers_known_path():
    logp, vocab = _logp("__aa__bb__")
    spans = force_align(logp, [vocab["a"], vocab["b"]], 0)
    assert spans is not None
    (a0, a1), (b0, b1) = spans
    assert a0 <= 2 and a1 >= 3
    assert b0 >= 5 and b1 >= 6


def test_alignment_handles_repeated_tokens():
    logp, vocab = _logp("__aa__aa__")
    spans = force_align(logp, [vocab["a"], vocab["a"]], 0)
    assert spans is not None
    assert spans[0][1] < spans[1][0]


def test_alignment_fails_when_audio_too_short():
    logp, vocab = _logp("_")
    assert force_align(logp, [vocab["a"], vocab["b"], vocab["c"]], 0) is None