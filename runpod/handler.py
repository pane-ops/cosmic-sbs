"""
RunPod Serverless handler — renders a FRAME RANGE so a long video can be
fanned out across many workers in parallel.

Job input:
  {
    "audio_url": "https://.../track.mp3",   # or a path on the network volume
    "frame_start": 0,
    "frame_end": 300,
    "eye_w": 1920, "eye_h": 1080, "fps": 30,
    "ipd": 0.065, "convergence": 0.9,
    "out_prefix": "/runpod-volume/jobs/abc"  # network volume; frames land here
  }

Pattern: attach a RunPod Network Volume to the endpoint so every worker writes
frames to the same shared path, then run a final CPU job that ffmpeg-muxes
them (see src/sbs.py). Each worker renders only its slice -> linear speedup.
"""
import os
import urllib.request
from pathlib import Path

import runpod

from src import audio as audio_mod
from src.render import StereoRenderer
from PIL import Image


def _fetch(url_or_path: str, dest_dir: str) -> str:
    if url_or_path.startswith(("http://", "https://")):
        dest = os.path.join(dest_dir, "track" + Path(url_or_path).suffix)
        urllib.request.urlretrieve(url_or_path, dest)
        return dest
    return url_or_path


def handler(job):
    inp = job["input"]
    work = "/tmp/cosmic"
    os.makedirs(work, exist_ok=True)

    audio_path = _fetch(inp["audio_url"], work)
    fps = int(inp.get("fps", 30))
    info = audio_mod.analyze(audio_path, fps=fps, duration=inp.get("seconds"))
    frames = info["frames"]
    n = info["n_frames"]

    eye_w = int(inp.get("eye_w", 1920))
    eye_h = int(inp.get("eye_h", 1080))
    lo = int(inp.get("frame_start", 0))
    hi = min(int(inp.get("frame_end", n)), n)

    out_dir = inp.get("out_prefix", os.path.join(work, "frames"))
    os.makedirs(out_dir, exist_ok=True)

    r = StereoRenderer(eye_w, eye_h,
                       ipd=float(inp.get("ipd", 0.065)),
                       convergence=float(inp.get("convergence", 0.9)))
    for i in range(lo, hi):
        u = {k: float(v[i]) for k, v in frames.items()}
        u["u_time"] = i / fps
        img = r.render_sbs(u)
        Image.fromarray(img).save(os.path.join(out_dir, f"frame_{i:06d}.png"))
    r.release()

    return {"frames": hi - lo, "frame_start": lo, "frame_end": hi,
            "total_frames": n, "out_dir": out_dir}


runpod.serverless.start({"handler": handler})
