"""
Audio -> per-frame envelopes.

Loads a soundtrack, extracts loudness / frequency-band energy / beat pulses,
and resamples everything to the video frame rate so each rendered frame has a
matching set of audio-reactive uniform values.
"""
from __future__ import annotations
import numpy as np
import librosa


def _norm(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype="f4")
    lo, hi = np.percentile(x, 2), np.percentile(x, 98)
    if hi - lo < 1e-6:
        return np.zeros_like(x)
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0)


def analyze(audio_path: str, fps: int, duration: float | None = None) -> dict:
    """Return dict of float32 arrays (length = n_frames) keyed by uniform name."""
    y, sr = librosa.load(audio_path, sr=22050, mono=True, duration=duration)
    total_dur = len(y) / sr
    n_frames = int(round(total_dur * fps))
    hop = 512
    frame_times = np.arange(n_frames) / fps

    def to_frames(values, times):
        return np.interp(frame_times, times, values).astype("f4")

    # overall energy (RMS)
    rms = librosa.feature.rms(y=y, hop_length=hop)[0]
    rms_t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
    energy = to_frames(_norm(rms), rms_t)

    # frequency bands from a mel spectrogram
    S = librosa.feature.melspectrogram(y=y, sr=sr, hop_length=hop, n_mels=48)
    S_db = librosa.power_to_db(S, ref=np.max)
    S_t = librosa.frames_to_time(np.arange(S.shape[1]), sr=sr, hop_length=hop)
    bass = to_frames(_norm(S_db[:8].mean(axis=0)), S_t)
    mid = to_frames(_norm(S_db[8:24].mean(axis=0)), S_t)
    treble = to_frames(_norm(S_db[24:].mean(axis=0)), S_t)

    # beat pulses: spike at each beat, exponential decay between
    tempo, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop)
    beat_times = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
    pulse = np.zeros(n_frames, dtype="f4")
    for bt in beat_times:
        fi = int(round(bt * fps))
        if 0 <= fi < n_frames:
            pulse[fi] = 1.0
    decay = np.exp(-np.arange(0, fps) / (fps * 0.18))  # ~180ms tail
    pulse = np.convolve(pulse, decay)[:n_frames].astype("f4")
    pulse = np.clip(pulse, 0.0, 1.0)

    # camera dolly: integrate a speed driven by energy so loud parts fly faster
    speed = 0.8 + energy * 2.4 + bass * 1.2
    fly = np.cumsum(speed / fps).astype("f4")

    return {
        "n_frames": n_frames,
        "fps": fps,
        "duration": total_dur,
        "tempo": float(np.atleast_1d(tempo)[0]),
        "frames": {
            "u_energy": energy,
            "u_bass": bass,
            "u_mid": mid,
            "u_treble": treble,
            "u_pulse": pulse,
            "u_fly": fly,
        },
    }
