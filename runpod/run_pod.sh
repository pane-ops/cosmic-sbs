#!/usr/bin/env bash
# One-shot render on a single RunPod GPU Pod (simplest path; no fan-out).
# Launch a pod from the image built by ../Dockerfile, then run this.
set -euo pipefail

AUDIO="${1:-/workspace/track.mp3}"
OUT="${2:-/workspace/out/cosmic_sbs.mp4}"
SECONDS_CAP="${3:-}"

cd "$(dirname "$0")/.."

ARGS=(--audio "$AUDIO" --out "$OUT" --eye-w 1920 --eye-h 1080 --fps 30 \
      --ipd 0.065 --convergence 0.9 --codec h264)
[[ -n "$SECONDS_CAP" ]] && ARGS+=(--seconds "$SECONDS_CAP")

COSMIC_EGL=1 python -m src.pipeline "${ARGS[@]}"
echo "Output: $OUT  — copy it to the glasses and toggle 3D/SBS mode."
