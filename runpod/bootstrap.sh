#!/usr/bin/env bash
# Provision a fresh RunPod GPU Pod WITHOUT a custom Docker image.
# Launch any CUDA/PyTorch pod (e.g. "RunPod PyTorch 2.x"), open its web
# terminal or SSH in, then run this. Override REPO with your fork's URL.
#
#   REPO=https://github.com/<you>/cosmic-sbs.git bash bootstrap.sh
# or one-shot:
#   bash <(curl -fsSL https://raw.githubusercontent.com/pane-ops/cosmic-sbs/main/runpod/bootstrap.sh)
set -euo pipefail

REPO="${REPO:-https://github.com/pane-ops/cosmic-sbs.git}"
WORK="${WORK:-/workspace}"

export DEBIAN_FRONTEND=noninteractive
echo ">> installing system deps (ffmpeg + headless EGL GL)…"
apt-get update -qq
apt-get install -y -qq ffmpeg libegl1 libgl1 libgles2 libglvnd0 git >/dev/null

cd "$WORK"
if [ ! -d cosmic-sbs ]; then
  echo ">> cloning $REPO"
  git clone "$REPO"
fi
cd cosmic-sbs
echo ">> pip install"
pip install -q -r requirements.txt
# MusicGen soundtrack generator (public weights, no token). torch is already
# on the pod image. Set GEN=0 to skip if you'll only bring your own audio.
if [ "${GEN:-1}" = "1" ]; then
  echo ">> installing MusicGen deps (transformers)…"
  pip install -q transformers
fi

cat <<EOF

Ready. IMPORTANT: run the commands from inside the repo dir (the cd is included).

A) Type a vibe — generate the soundtrack AND video in one shot (no upload):

  cd $WORK/cosmic-sbs && COSMIC_EGL=1 python -m src.pipeline \\
      --generate "slow cosmic ambient drone, deep space, evolving pads, no drums" \\
      --seconds 30 \\
      --out $WORK/out/cosmic_sbs.mp4 \\
      --eye-w 1920 --eye-h 1080 --fps 30
  # nicer audio: add  --music-model facebook/musicgen-medium
  # fast first test: --seconds 15 --eye-w 960 --eye-h 540

B) Bring your own track — drop it at $WORK/track.mp3, then:

  cd $WORK/cosmic-sbs && COSMIC_EGL=1 python -m src.pipeline \\
      --audio $WORK/track.mp3 \\
      --out $WORK/out/cosmic_sbs.mp4 \\
      --eye-w 1920 --eye-h 1080 --fps 30 --seconds 30

C) WHOLE ALBUM -> sci-fi journey (planets, black holes, wormholes, alien cities,
   asteroid fields, nebulae — a different scene per track/segment, crossfaded):

  mkdir -p $WORK/album   # then upload your track files (mp3/wav/flac) into it
  cd $WORK/cosmic-sbs && COSMIC_EGL=1 python -m src.album \\
      --album $WORK/album \\
      --out $WORK/out/album_sbs.mp4 \\
      --eye-w 1920 --eye-h 1080 --fps 30 --segment 60

Then download the mp4 from $WORK/out, play on the Lumas, toggle 3D/SBS mode.
First run of (A) downloads the MusicGen weights (~1-3 min); after that it's cached.
EOF
