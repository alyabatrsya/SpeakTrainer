"""CTC forced alignment (Viterbi) over a frame-level log-probability matrix."""
from __future__ import annotations

import numpy as np

NEG_INF = -1e30


def extended_states(tokens: list[int], blank_id: int) -> list[int]:
    states = [blank_id]
    for tok in tokens:
        states.append(tok)
        states.append(blank_id)
    return states


def force_align(logp: np.ndarray, tokens: list[int], blank_id: int) -> list[tuple[int, int]] | None:
    """Return (start, end) inclusive frame spans for each expected token.

    ``None`` means the sequence could not be aligned (too short / degenerate).
    """
    if not tokens:
        return []
    T, _ = logp.shape
    states = extended_states(tokens, blank_id)
    S = len(states)
    if T < (S + 1) // 2:
        return None

    state_tokens = np.asarray(states, dtype=np.int64)
    # Emission costs: logp[t, state_token] for every state.
    emit = logp[:, state_tokens]  # (T, S)

    dp = np.full(S, NEG_INF, dtype=np.float64)
    dp[0] = emit[0, 0]
    if S > 1:
        dp[1] = emit[0, 1]

    back = np.zeros((T, S), dtype=np.int8)
    for t in range(1, T):
        prev = dp
        stay = prev
        step = np.concatenate(([NEG_INF], prev[:-1]))
        skip = np.full(S, NEG_INF)
        for s in range(3, S, 2):
            # Only a label state may be entered from two states back, and only
            # when the label before it differs (no merging of repeated phones).
            if tokens[s // 2] != tokens[s // 2 - 1]:
                skip[s] = prev[s - 2]
        best = np.maximum(np.maximum(stay, step), skip)
        choice = np.zeros(S, dtype=np.int8)
        choice = np.where(step > stay, 1, choice)
        choice = np.where(skip > np.maximum(stay, step), 2, choice)
        dp = emit[t] + best
        back[t] = choice

    end_state = int(np.argmax(dp)) if S == 1 else int(max(S - 1, S - 2, key=lambda s: dp[s]))
    if dp[end_state] <= NEG_INF / 2:
        return None

    spans: list[list[int]] = [[-1, -1] for _ in tokens]
    s = end_state
    for t in range(T - 1, -1, -1):
        if s % 2 == 1:
            idx = s // 2
            if 0 <= idx < len(spans):
                if spans[idx][1] == -1:
                    spans[idx][1] = t
                spans[idx][0] = t
        move = back[t, s] if t > 0 else 0
        if t > 0:
            s = s - move

    for a, b in spans:
        if b == -1:
            return None
    return [(int(a), int(b)) for a, b in spans]