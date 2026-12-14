"""Shared spectral/high-frequency onset detection for reference and QA audio analysis."""

import numpy as np
from scipy import ndimage, signal

DEFAULT_SAMPLE_RATE = 48000
STFT_NPERSEG = 1024
STFT_NOVERLAP = 544  # 480-sample hop = 10 ms at 48 kHz
HF_FLUX_MIN_HZ = 2500.0  # ~bin 53 at 48 kHz (53 * 48000 / 1024 = 2484 Hz)


def detect_audio_onsets(samples: np.ndarray, sr: int = DEFAULT_SAMPLE_RATE) -> tuple[list[float], list[float]]:
    """Return (all_onset_ms, strong_sfx_ms) from an audio waveform using spectral flux."""
    y = np.asarray(samples, dtype=np.float32)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if len(y) < STFT_NPERSEG:
        return [], []

    _, _, zxx = signal.stft(y, fs=sr, nperseg=STFT_NPERSEG, noverlap=STFT_NOVERLAP)
    mag = np.abs(zxx)
    peak = float(np.max(mag))
    if peak <= 0.0:
        return [], []

    mag_norm = mag / (peak + 1e-9)
    log_mag = np.log1p(1000.0 * mag_norm)
    flux = np.maximum(0.0, np.diff(log_mag, axis=1)).mean(axis=0)

    hf_min_bin = min(log_mag.shape[0] - 1, max(1, int(round(HF_FLUX_MIN_HZ * STFT_NPERSEG / max(1, sr)))))
    hf_flux = np.maximum(0.0, np.diff(log_mag[hf_min_bin:, :], axis=1)).mean(axis=0)

    comb = 0.5 * flux + 0.5 * hf_flux
    base = ndimage.median_filter(comb, size=51)
    excess = np.maximum(0.0, comb - base)

    thr = float(np.percentile(excess, 75) + 1.2 * np.std(excess))
    peaks, _ = signal.find_peaks(excess, height=thr, distance=25)

    sfx_thr = float(np.percentile(excess, 85) + 2.0 * np.std(excess))
    sfx_peaks, _ = signal.find_peaks(excess, height=sfx_thr, distance=35)

    hop_ms = ((STFT_NPERSEG - STFT_NOVERLAP) / float(sr)) * 1000.0
    onset_ms = [round((int(p) + 1) * hop_ms, 1) for p in peaks]
    sfx_ms = [round((int(p) + 1) * hop_ms, 1) for p in sfx_peaks]
    return onset_ms, sfx_ms
