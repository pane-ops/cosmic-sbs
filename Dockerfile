# GPU image for RunPod (Pod or Serverless).
# CUDA + EGL headless GL + ffmpeg + python deps.
FROM nvidia/cuda:12.4.1-runtime-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip ffmpeg \
        libegl1 libgl1 libgles2 libglvnd0 libglib2.0-0 \
        ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Tell libglvnd to use NVIDIA's EGL so moderngl gets the GPU, not software GL.
ENV NVIDIA_DRIVER_CAPABILITIES=all
ENV COSMIC_EGL=1

WORKDIR /app
COPY requirements.txt .
RUN pip3 install --no-cache-dir -r requirements.txt
# soundtrack generation (--generate). MusicGen default needs transformers+torch;
# stable_audio backend additionally needs: stable-audio-tools torchaudio (+ HF_TOKEN).
RUN pip3 install --no-cache-dir transformers torch

COPY . .

# Serverless entrypoint (RunPod calls handler). For a Pod, just exec bash.
CMD ["python3", "-u", "runpod/handler.py"]
