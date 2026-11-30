# language: Python 3.14, file: backend/cinema_dsp.py, target: Windows 11
"""
Zero-Artifact, Stateful Real-Time 24kHz Cinema Mastering Voice Shaper (v12.5 VECTOR-GODMODE).
- V.E.C.T.O.R. (Orus)   : Paul Bettany crisp aristocratic clarity & studio air.
- V.O.I.D.     (Algenib): James Spader deep sub-chest menace + dual-tap titanium armor resonance (0% crackle).
- N.O.V.A.     (Aoede)  : Warm-bright energetic tactical vocal polish.
"""
from __future__ import annotations

import math
import numpy as np


class _Biquad:
    """Direct Form II Transposed stateful biquad filter (zero boundary clicks)."""

    def __init__(self, b0: float, b1: float, b2: float, a1: float, a2: float) -> None:
        self.b0 = b0
        self.b1 = b1
        self.b2 = b2
        self.a1 = a1
        self.a2 = a2
        self.z1 = 0.0
        self.z2 = 0.0

    @classmethod
    def low_shelf(cls, sr: int, freq: float, gain_db: float, q: float = 0.707) -> "_Biquad":
        a = 10.0 ** (gain_db / 40.0)
        w0 = 2.0 * math.pi * freq / sr
        cw = math.cos(w0)
        sw = math.sin(w0)
        alpha = sw / (2.0 * q)
        sq = 2.0 * math.sqrt(a) * alpha
        b0 = a * ((a + 1) - (a - 1) * cw + sq)
        b1 = 2 * a * ((a - 1) - (a + 1) * cw)
        b2 = a * ((a + 1) - (a - 1) * cw - sq)
        a0 = (a + 1) + (a - 1) * cw + sq
        a1 = -2 * ((a - 1) + (a + 1) * cw)
        a2 = (a + 1) + (a - 1) * cw - sq
        return cls(b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)

    @classmethod
    def high_shelf(cls, sr: int, freq: float, gain_db: float, q: float = 0.707) -> "_Biquad":
        a = 10.0 ** (gain_db / 40.0)
        w0 = 2.0 * math.pi * freq / sr
        cw = math.cos(w0)
        sw = math.sin(w0)
        alpha = sw / (2.0 * q)
        sq = 2.0 * math.sqrt(a) * alpha
        b0 = a * ((a + 1) + (a - 1) * cw + sq)
        b1 = -2 * a * ((a - 1) + (a + 1) * cw)
        b2 = a * ((a + 1) + (a - 1) * cw - sq)
        a0 = (a + 1) - (a - 1) * cw + sq
        a1 = 2 * ((a - 1) - (a + 1) * cw)
        a2 = (a + 1) - (a - 1) * cw - sq
        return cls(b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)

    @classmethod
    def peaking(cls, sr: int, freq: float, gain_db: float, q: float = 1.0) -> "_Biquad":
        a = 10.0 ** (gain_db / 40.0)
        w0 = 2.0 * math.pi * freq / sr
        cw = math.cos(w0)
        sw = math.sin(w0)
        alpha = sw / (2.0 * q)
        b0 = 1 + alpha * a
        b1 = -2 * cw
        b2 = 1 - alpha * a
        a0 = 1 + alpha / a
        a1 = -2 * cw
        a2 = 1 - alpha / a
        return cls(b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0)

    def reset(self) -> None:
        self.z1 = 0.0
        self.z2 = 0.0

    def process(self, x: np.ndarray) -> np.ndarray:
        b0, b1, b2, a1, a2 = self.b0, self.b1, self.b2, self.a1, self.a2
        z1, z2 = self.z1, self.z2
        y = np.empty_like(x)
        xs = x.tolist()
        ys = [0.0] * len(xs)
        for i, xi in enumerate(xs):
            yi = b0 * xi + z1
            z1 = b1 * xi - a1 * yi + z2
            z2 = b2 * xi - a2 * yi
            ys[i] = yi
        self.z1 = z1
        self.z2 = z2
        y[:] = ys
        return y


class CinemaVoiceShaper:
    def __init__(self, chip: str = "jarvis", sample_rate: int = 24000) -> None:
        self.sr = sample_rate
        self.chip = "jarvis"
        self.filters: list[_Biquad] = []
        self._comb1_len = int(sample_rate * 0.0078)
        self._comb2_len = int(sample_rate * 0.0132)
        self._comb1_buf = np.zeros(self._comb1_len, dtype=np.float32)
        self._comb2_buf = np.zeros(self._comb2_len, dtype=np.float32)
        self._comb_wet = 0.0
        self._gain = 0.94
        self.configure(chip)

    def configure(self, chip: str) -> None:
        ch = str(chip or "jarvis").lower()
        self.chip = ch
        self._comb1_buf.fill(0.0)
        self._comb2_buf.fill(0.0)
        if ch == "ultron":
            # V.O.I.D. — Deep dark cinematic menace + subtle dual-tap titanium armor resonance
            self.filters = [
                _Biquad.low_shelf(self.sr, 95.0, +5.8, 0.72),
                _Biquad.peaking(self.sr, 210.0, +2.8, 1.1),
                _Biquad.high_shelf(self.sr, 3800.0, -2.4, 0.8),
            ]
            self._comb_wet = 0.085
            self._gain = 0.84
        elif ch == "friday":
            # N.O.V.A. — Warm, lively, crisp tactical clarity
            self.filters = [
                _Biquad.peaking(self.sr, 180.0, +1.4, 1.0),
                _Biquad.high_shelf(self.sr, 3400.0, +2.2, 0.75),
            ]
            self._comb_wet = 0.0
            self._gain = 0.95
        else:
            # V.E.C.T.O.R. — Paul Bettany crystal studio authority & aristocratic air
            self.filters = [
                _Biquad.low_shelf(self.sr, 115.0, -2.2, 0.72),
                _Biquad.peaking(self.sr, 2800.0, +2.8, 1.05),
                _Biquad.high_shelf(self.sr, 5500.0, +2.0, 0.75),
            ]
            self._comb_wet = 0.0
            self._gain = 0.95

    def reset(self) -> None:
        for f in self.filters:
            f.reset()
        self._comb1_buf.fill(0.0)
        self._comb2_buf.fill(0.0)

    def process_pcm16(self, pcm_bytes: bytes) -> bytes:
        if not pcm_bytes or len(pcm_bytes) < 4:
            return pcm_bytes
        arr = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) * (1.0 / 32768.0)
        x = arr
        for flt in self.filters:
            x = flt.process(x)

        if self._comb_wet > 0.0:
            n = len(x)
            cat1 = np.concatenate((self._comb1_buf, x))
            d1 = cat1[:n]
            self._comb1_buf = cat1[n : n + self._comb1_len].copy()

            cat2 = np.concatenate((self._comb2_buf, x))
            d2 = cat2[:n]
            self._comb2_buf = cat2[n : n + self._comb2_len].copy()

            x = x * (1.0 - self._comb_wet) + (d1 * 0.6 + d2 * 0.4) * self._comb_wet

        x = x * self._gain
        peak = float(np.max(np.abs(x))) if x.size else 0.0
        if peak > 0.93:
            x = x * (0.93 / peak)
        return (np.clip(x, -1.0, 1.0) * 32767.0).astype(np.int16).tobytes()
