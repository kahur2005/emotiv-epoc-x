"""M4 validation gate: find the serial+edition whose key actually decrypts the stream.

Heuristic: a correctly decrypted Emotiv stream contains a per-sample counter byte
that increments by a fixed small step (+1 or +2, wrapping) every report, plus several
near-constant bytes. A wrong key yields ~uniform noise, so no column behaves that way.
We score every candidate key and pick the best; a high counter-step fraction = confident.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from emotiv_reader.crypto import Decryptor, build_key


@dataclass
class KeyScore:
    serial: str
    edition: str
    counter_col: int
    step: int          # detected counter step (1 or 2)
    step_frac: float   # fraction of consecutive diffs matching the step
    const_cols: int    # count of byte columns that never change
    key: bytes

    @property
    def confident(self) -> bool:
        return self.step_frac >= 0.80


def _column_counter_fraction(col: np.ndarray, step: int) -> float:
    """Fraction of consecutive diffs equal to `step`, allowing wrap at 128 and 256."""
    d = np.diff(col.astype(int))
    match = (d == step) | (d == step - 128) | (d == step - 256)
    return float(np.mean(match)) if d.size else 0.0


def score_key(frames: list[bytes], key: bytes) -> tuple[int, int, float, int]:
    dec = Decryptor(key)
    mat = np.array([list(dec.decrypt(f)) for f in frames], dtype=int)  # [n, 32]
    best_col, best_step, best_frac = -1, 1, 0.0
    for j in range(mat.shape[1]):
        for step in (1, 2):
            frac = _column_counter_fraction(mat[:, j], step)
            if frac > best_frac:
                best_col, best_step, best_frac = j, step, frac
    const_cols = int(np.sum(mat.std(axis=0) == 0))
    return best_col, best_step, best_frac, const_cols


def detect_scheme(frames: list[bytes], serials: list[str]) -> list[KeyScore]:
    """Score every (serial, edition) candidate; return sorted best-first."""
    results: list[KeyScore] = []
    for serial in serials:
        for edition in ("consumer", "research"):
            key = build_key(serial, edition)
            col, step, frac, const = score_key(frames, key)
            results.append(KeyScore(serial, edition, col, step, frac, const, key))
    results.sort(key=lambda r: r.step_frac, reverse=True)
    return results
