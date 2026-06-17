"""
Assemble rendered SBS frames + audio into a Viture-ready video with ffmpeg.

Output is FULL side-by-side: the frame is [left_eye | right_eye] at double
width. On the Lumas you play this and toggle 3D / SBS mode; the glasses send
each half to one eye. Use --half to squeeze to half-SBS if your player expects
a 16:9 container.
"""
from __future__ import annotations
import subprocess
from pathlib import Path


def mux(frames_dir: str, audio_path: str | None, out_path: str,
        fps: int, codec: str = "h264", half_sbs: bool = False,
        eye_w: int = 1920, eye_h: int = 1080) -> str:
    frames_dir = str(frames_dir)
    vcodec = {"h264": "libx264", "hevc": "libx265"}[codec]

    vf = []
    if half_sbs:
        # squash double-width frame back into a single eye_w container
        vf.append(f"scale={eye_w}:{eye_h}")
    vf.append("format=yuv420p")

    cmd = ["ffmpeg", "-y", "-framerate", str(fps),
           "-i", f"{frames_dir}/frame_%06d.png"]
    if audio_path:
        cmd += ["-i", audio_path]
    cmd += ["-vf", ",".join(vf), "-c:v", vcodec, "-crf", "18", "-preset", "slow",
            "-pix_fmt", "yuv420p"]
    if audio_path:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += [out_path]

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(cmd, check=True)
    return out_path
