"""
Scene scheduler — turns an album timeline into a sequence of scene segments
with crossfades. Scenes change at every track boundary and every ~segment
seconds within long tracks, cycling through a curated order so adjacent
segments never repeat. Deterministic: same inputs -> same timeline (so a
fan-out render across workers stays consistent).
"""
from __future__ import annotations

PREFERRED = ["nebula", "wormhole", "planet", "asteroids", "blackhole", "megastructure"]


def _scene_order(scenes: list[str], seed: int) -> list[str]:
    base = [s for s in PREFERRED if s in scenes] + \
           [s for s in scenes if s not in PREFERRED]
    if not base:
        base = list(scenes)
    k = seed % len(base)
    return base[k:] + base[:k]


def build_timeline(total_frames: int, fps: int, scenes: list[str],
                   seg_seconds: float = 60.0, xfade_seconds: float = 2.0,
                   boundaries_frames: list[int] | None = None, seed: int = 1):
    """Return (segments, xfade_frames). segments: [{scene,start,end}, ...]."""
    seg_frames = max(int(seg_seconds * fps), 1)
    cuts = {0, total_frames}
    for b in (boundaries_frames or []):
        if 0 < b < total_frames:
            cuts.add(b)
    f = 0
    while f < total_frames:
        cuts.add(f)
        f += seg_frames
    cuts = sorted(cuts)

    order = _scene_order(scenes, seed)
    segments = []
    for i in range(len(cuts) - 1):
        segments.append({"scene": order[i % len(order)],
                         "start": cuts[i], "end": cuts[i + 1]})
    return segments, int(xfade_seconds * fps)


def scene_at(frame: int, segments: list[dict], xfade_frames: int):
    """Return (scene_a, scene_b, blend) for a frame. blend>0 during crossfade."""
    for idx, seg in enumerate(segments):
        if seg["start"] <= frame < seg["end"]:
            if idx + 1 < len(segments) and xfade_frames > 0:
                start_x = seg["end"] - xfade_frames
                if frame >= start_x:
                    blend = (frame - start_x) / xfade_frames
                    return seg["scene"], segments[idx + 1]["scene"], min(max(blend, 0.0), 1.0)
            return seg["scene"], seg["scene"], 0.0
    last = segments[-1]["scene"]
    return last, last, 0.0
