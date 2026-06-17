"""
End-to-end: soundtrack -> beat analysis -> stereo render -> SBS video.

Usage:
    python -m src.pipeline --audio track.mp3 --out out/cosmic_sbs.mp4 \
        --eye-w 1920 --eye-h 1080 --fps 30 --ipd 0.065 --convergence 0.9

If --audio is omitted, pass --generate "<prompt>" to synthesize a track on a
RunPod GPU first (see src/music.py).
"""
from __future__ import annotations
import argparse
import tempfile
from pathlib import Path


def run(args):
    # heavy deps imported lazily so `--help` / arg parsing work on a bare machine
    from PIL import Image
    from tqdm import tqdm
    from src import audio as audio_mod
    from src import sbs as sbs_mod
    from src.render import StereoRenderer

    audio_path = args.audio
    if not audio_path and args.generate:
        from src import music
        audio_path = music.generate(args.generate, seconds=args.seconds,
                                     out_path=str(Path(args.out).with_suffix(".wav")),
                                     backend=args.music_backend,
                                     model=args.music_model)

    if not audio_path:
        raise SystemExit("Provide --audio PATH or --generate \"prompt\".")

    print(f"[1/3] analyzing audio: {audio_path}")
    info = audio_mod.analyze(audio_path, fps=args.fps, duration=args.seconds)
    n = info["n_frames"]
    frames = info["frames"]
    print(f"      {n} frames @ {args.fps}fps  (tempo ~{info['tempo']:.0f} bpm, "
          f"{info['duration']:.1f}s)")

    print(f"[2/3] rendering stereo {args.eye_w}x{args.eye_h} per eye "
          f"({2*args.eye_w}x{args.eye_h} SBS)")
    renderer = StereoRenderer(args.eye_w, args.eye_h,
                              ipd=args.ipd, convergence=args.convergence)

    frames_dir = Path(args.frames_dir or tempfile.mkdtemp(prefix="cosmic_"))
    frames_dir.mkdir(parents=True, exist_ok=True)

    lo = args.frame_start
    hi = min(args.frame_end, n) if args.frame_end >= 0 else n
    for i in tqdm(range(lo, hi)):
        u = {k: float(v[i]) for k, v in frames.items()}
        u["u_time"] = i / args.fps
        img = renderer.render_sbs(u)
        Image.fromarray(img).save(frames_dir / f"frame_{i:06d}.png")
    renderer.release()

    if args.frames_only:
        print(f"      frames written to {frames_dir} (frames-only mode)")
        return

    print(f"[3/3] muxing -> {args.out}")
    sbs_mod.mux(str(frames_dir), audio_path, args.out, fps=args.fps,
                codec=args.codec, half_sbs=args.half,
                eye_w=args.eye_w, eye_h=args.eye_h)
    print(f"done: {args.out}")


def build_parser():
    p = argparse.ArgumentParser(description="Cosmic 3D-SBS music video generator")
    p.add_argument("--audio", help="path to soundtrack (mp3/wav/flac)")
    p.add_argument("--generate", help="text prompt to synthesize a track instead")
    p.add_argument("--music-backend", choices=["musicgen", "stable_audio"],
                   default="musicgen", help="soundtrack generator backend")
    p.add_argument("--music-model", default=None,
                   help="musicgen model id, e.g. facebook/musicgen-medium")
    p.add_argument("--seconds", type=float, default=None, help="cap duration")
    p.add_argument("--out", default="out/cosmic_sbs.mp4")
    p.add_argument("--eye-w", type=int, default=1920)
    p.add_argument("--eye-h", type=int, default=1080)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--ipd", type=float, default=0.065, help="stereo separation")
    p.add_argument("--convergence", type=float, default=0.9,
                   help="zero-parallax plane control")
    p.add_argument("--codec", choices=["h264", "hevc"], default="h264")
    p.add_argument("--half", action="store_true", help="output half-SBS (16:9)")
    p.add_argument("--frames-dir", help="where to write PNG frames")
    # fan-out controls (used by the RunPod serverless handler)
    p.add_argument("--frame-start", type=int, default=0)
    p.add_argument("--frame-end", type=int, default=-1)
    p.add_argument("--frames-only", action="store_true")
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
