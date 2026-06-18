"""
Album -> one long 3D-SBS sci-fi video.

Point it at a FOLDER of audio files (or a single file). It concatenates them
into one soundtrack, analyzes beats/bands across the whole album, schedules a
different sci-fi scene per track/segment with crossfades, renders true-stereo
frames, and muxes the full-SBS mp4.

    python -m src.album --album /workspace/myalbum \
        --out /workspace/out/album_sbs.mp4 \
        --eye-w 1920 --eye-h 1080 --fps 30 --segment 60

Fan-out: the timeline is deterministic, so you can render slices on N workers
with matching --frame-start/--frame-end (same --album/--segment/--scenes) and
mux the combined frames at the end.
"""
from __future__ import annotations
import argparse
import tempfile
from pathlib import Path

AUDIO_EXTS = (".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus")


def gather_tracks(path: str) -> list[str]:
    p = Path(path)
    if p.is_dir():
        return [str(f) for f in sorted(p.iterdir())
                if f.suffix.lower() in AUDIO_EXTS]
    return [str(p)]


def combine_audio(tracks: list[str], out_wav: str, sr: int = 44100):
    import numpy as np
    import librosa
    import soundfile as sf
    parts, boundaries, t = [], [], 0.0
    for tr in tracks:
        y, _ = librosa.load(tr, sr=sr, mono=True)
        boundaries.append(t)
        parts.append(y)
        t += len(y) / sr
    y = np.concatenate(parts) if parts else np.zeros(sr, dtype="f4")
    sf.write(out_wav, y, sr)
    return out_wav, boundaries, t


def run(args):
    from tqdm import tqdm
    from PIL import Image
    from src import audio as audio_mod
    from src import sbs as sbs_mod
    from src import scheduler as sched
    from src.render import SceneRenderer, available_scenes

    tracks = gather_tracks(args.album)
    if not tracks:
        raise SystemExit(f"no audio files found in {args.album}")
    print(f"[album] {len(tracks)} track(s)")

    work = Path(args.frames_dir or tempfile.mkdtemp(prefix="album_"))
    work.mkdir(parents=True, exist_ok=True)
    album_wav = str(work / "album_audio.wav")

    print("[1/4] combining + analyzing audio")
    album_wav, boundaries, dur = combine_audio(tracks, album_wav)
    info = audio_mod.analyze(album_wav, fps=args.fps, duration=args.seconds)
    n, frames = info["n_frames"], info["frames"]
    print(f"      {dur:.0f}s -> {n} frames @ {args.fps}fps")

    scenes = args.scenes.split(",") if args.scenes else available_scenes()
    segments, xf = sched.build_timeline(
        n, args.fps, scenes, seg_seconds=args.segment, xfade_seconds=args.xfade,
        boundaries_frames=[int(b * args.fps) for b in boundaries])
    print(f"[2/4] {len(segments)} scene segments across {len(scenes)} scene types")

    print(f"[3/4] rendering stereo {args.eye_w}x{args.eye_h} per eye")
    r = SceneRenderer(args.eye_w, args.eye_h, ipd=args.ipd, convergence=args.convergence)
    lo = args.frame_start
    hi = min(args.frame_end, n) if args.frame_end >= 0 else n
    for i in tqdm(range(lo, hi)):
        u = {k: float(v[i]) for k, v in frames.items()}
        u["u_time"] = i / args.fps
        sa, sb, bl = sched.scene_at(i, segments, xf)
        img = r.render_sbs_blend(u, sa, sb, bl)
        Image.fromarray(img).save(work / f"frame_{i:06d}.png")
    r.release()

    if args.frames_only:
        print(f"      frames in {work} (frames-only)")
        return

    print(f"[4/4] muxing -> {args.out}")
    sbs_mod.mux(str(work), album_wav, args.out, fps=args.fps, codec=args.codec,
                half_sbs=args.half, eye_w=args.eye_w, eye_h=args.eye_h)
    print(f"done: {args.out}")


def build_parser():
    p = argparse.ArgumentParser(description="Album -> 3D-SBS sci-fi video")
    p.add_argument("--album", required=True, help="folder of tracks (or one file)")
    p.add_argument("--out", default="out/album_sbs.mp4")
    p.add_argument("--scenes", default=None,
                   help="comma list to restrict/order scenes (default: all)")
    p.add_argument("--segment", type=float, default=60.0,
                   help="seconds per scene before it can switch")
    p.add_argument("--xfade", type=float, default=2.0, help="crossfade seconds")
    p.add_argument("--eye-w", type=int, default=1920)
    p.add_argument("--eye-h", type=int, default=1080)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--ipd", type=float, default=0.065)
    p.add_argument("--convergence", type=float, default=0.9)
    p.add_argument("--codec", choices=["h264", "hevc"], default="h264")
    p.add_argument("--half", action="store_true")
    p.add_argument("--seconds", type=float, default=None, help="cap total duration")
    p.add_argument("--frames-dir", help="where to write frames")
    p.add_argument("--frame-start", type=int, default=0)
    p.add_argument("--frame-end", type=int, default=-1)
    p.add_argument("--frames-only", action="store_true")
    return p


if __name__ == "__main__":
    run(build_parser().parse_args())
