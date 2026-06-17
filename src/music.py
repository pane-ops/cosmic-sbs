"""
Optional soundtrack generation on a RunPod GPU.

Default backend is Stable Audio Open (open weights, good for ambient/cosmic
textures up to ~47s). Swap in MusicGen or ACE-Step by editing generate().
Requires: pip install stable-audio-tools torch torchaudio  (in the GPU image).
"""
from __future__ import annotations


def generate(prompt: str, seconds: float | None = None,
             out_path: str = "out/track.wav") -> str:
    import torch, torchaudio
    from einops import rearrange
    from stable_audio_tools import get_pretrained_model
    from stable_audio_tools.inference.generation import generate_diffusion_cond
    from pathlib import Path

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model, cfg = get_pretrained_model("stabilityai/stable-audio-open-1.0")
    sr = cfg["sample_rate"]
    sample_size = cfg["sample_size"]
    model = model.to(device)

    seconds_total = int(seconds or 30)
    cond = [{"prompt": prompt, "seconds_start": 0, "seconds_total": seconds_total}]
    output = generate_diffusion_cond(
        model, steps=100, cfg_scale=7, conditioning=cond,
        sample_size=sample_size, sigma_min=0.3, sigma_max=500,
        sampler_type="dpmpp-3m-sde", device=device,
    )
    output = rearrange(output, "b d n -> d (b n)")
    output = output.to(torch.float32).div(torch.max(torch.abs(output))).clamp(-1, 1)
    output = output.mul(32767).to(torch.int16).cpu()

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    torchaudio.save(out_path, output, sr)
    return out_path
