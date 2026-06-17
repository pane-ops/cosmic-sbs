"""
Optional soundtrack generation on a RunPod GPU.

Backends:
  * "musicgen"     (default) — Meta MusicGen via Hugging Face transformers.
                    Public weights, NO gated-model token needed, plain torch.
                    Sizes: facebook/musicgen-{small,medium,large}.
  * "stable_audio" — Stable Audio Open 1.0 (nicer ambient textures, up to ~47s)
                    but the weights are GATED on Hugging Face: accept the
                    license and `export HF_TOKEN=...` before using.

generate() writes a .wav and returns its path. Imports are lazy so the base
render path never needs these heavy deps.
"""
from __future__ import annotations
from pathlib import Path


def generate(prompt: str, seconds: float | None = None,
             out_path: str = "out/track.wav",
             backend: str = "musicgen", model: str | None = None) -> str:
    seconds = int(seconds or 30)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    if backend == "stable_audio":
        return _stable_audio(prompt, seconds, out_path)
    return _musicgen(prompt, seconds, out_path, model or "facebook/musicgen-small")


def _musicgen(prompt: str, seconds: int, out_path: str, model_id: str) -> str:
    import torch
    import soundfile as sf
    from transformers import AutoProcessor, MusicgenForConditionalGeneration

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[music] MusicGen ({model_id}) on {device}: \"{prompt}\"")
    processor = AutoProcessor.from_pretrained(model_id)
    model = MusicgenForConditionalGeneration.from_pretrained(model_id).to(device)

    inputs = processor(text=[prompt], padding=True, return_tensors="pt").to(device)
    # MusicGen's EnCodec stream runs at ~50 Hz, so tokens ≈ seconds * 50.
    max_new_tokens = int(seconds * 50)
    with torch.no_grad():
        audio = model.generate(**inputs, do_sample=True, guidance_scale=3.0,
                               max_new_tokens=max_new_tokens)
    sr = model.config.audio_encoder.sampling_rate
    wav = audio[0, 0].cpu().numpy()  # mono
    sf.write(out_path, wav, sr)
    print(f"[music] wrote {out_path} ({len(wav)/sr:.1f}s @ {sr}Hz)")
    return out_path


def _stable_audio(prompt: str, seconds: int, out_path: str) -> str:
    import torch
    import torchaudio
    from einops import rearrange
    from stable_audio_tools import get_pretrained_model
    from stable_audio_tools.inference.generation import generate_diffusion_cond

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model, cfg = get_pretrained_model("stabilityai/stable-audio-open-1.0")
    sr = cfg["sample_rate"]
    sample_size = cfg["sample_size"]
    model = model.to(device)

    cond = [{"prompt": prompt, "seconds_start": 0, "seconds_total": seconds}]
    output = generate_diffusion_cond(
        model, steps=100, cfg_scale=7, conditioning=cond,
        sample_size=sample_size, sigma_min=0.3, sigma_max=500,
        sampler_type="dpmpp-3m-sde", device=device,
    )
    output = rearrange(output, "b d n -> d (b n)").to(torch.float32)
    output = output / torch.max(torch.abs(output)).clamp(min=1e-8)
    output = output.clamp(-1, 1).mul(32767).to(torch.int16).cpu()
    torchaudio.save(out_path, output, sr)
    return out_path
