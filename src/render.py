"""
Headless multi-scene stereo renderer.

Each scene in shaders/scenes/*.frag is compiled (common.glsl prepended) into its
own GPU program, cached, and rendered twice per frame (left/right eye) into an
offscreen framebuffer. render_sbs() returns a side-by-side RGB numpy frame.
Scene-to-scene transitions are an alpha blend of two scenes' SBS frames.

EGL backend on a headless Linux GPU (RunPod); native GL fallback on desktop.
"""
from __future__ import annotations
import os
import platform
from pathlib import Path
import numpy as np
import moderngl

SHADER_DIR = Path(__file__).resolve().parent.parent / "shaders"
SCENE_DIR = SHADER_DIR / "scenes"

_QUAD = np.array([
    -1.0, -1.0, 0.0, 0.0,
     1.0, -1.0, 1.0, 0.0,
    -1.0,  1.0, 0.0, 1.0,
     1.0,  1.0, 1.0, 1.0,
], dtype="f4")

_VERT = """
#version 330
in vec2 in_pos;
in vec2 in_uv;
out vec2 v_uv;
void main() { v_uv = in_uv; gl_Position = vec4(in_pos, 0.0, 1.0); }
"""


def available_scenes() -> list[str]:
    return sorted(p.stem for p in SCENE_DIR.glob("*.frag"))


class SceneRenderer:
    def __init__(self, eye_w: int, eye_h: int, ipd: float = 0.065,
                 convergence: float = 0.9):
        self.eye_w, self.eye_h = eye_w, eye_h
        try:
            use_egl = (os.environ.get("COSMIC_EGL", "1") == "1"
                       and os.name != "nt"
                       and platform.system() != "Darwin")
            self.ctx = moderngl.create_context(
                standalone=True, backend="egl" if use_egl else None)
        except Exception:
            self.ctx = moderngl.create_standalone_context()

        self._common = (SHADER_DIR / "common.glsl").read_text()
        self._vbo = self.ctx.buffer(_QUAD.tobytes())
        self._progs: dict[str, tuple] = {}

        self.tex = self.ctx.texture((eye_w, eye_h), 4)
        self.fbo = self.ctx.framebuffer(color_attachments=[self.tex])
        self._base = {"u_res": (float(eye_w), float(eye_h)),
                      "u_ipd": float(ipd), "u_convergence": float(convergence)}

    def _program(self, scene: str):
        if scene not in self._progs:
            frag_path = SCENE_DIR / f"{scene}.frag"
            frag = self._common + "\n" + frag_path.read_text()
            prog = self.ctx.program(vertex_shader=_VERT, fragment_shader=frag)
            vao = self.ctx.vertex_array(
                prog, [(self._vbo, "2f 2f", "in_pos", "in_uv")])
            self._progs[scene] = (prog, vao)
        return self._progs[scene]

    def _render_eye(self, scene: str, eye: float, uniforms: dict) -> np.ndarray:
        prog, vao = self._program(scene)
        for k, v in {**self._base, **uniforms, "u_eye": eye}.items():
            if k in prog:
                prog[k].value = v
        self.fbo.use()
        self.ctx.clear(0.0, 0.0, 0.0, 1.0)
        vao.render(moderngl.TRIANGLE_STRIP)
        data = self.fbo.read(components=3, alignment=1)
        img = np.frombuffer(data, dtype=np.uint8).reshape(self.eye_h, self.eye_w, 3)
        return np.flipud(img)

    def render_sbs(self, uniforms: dict, scene: str = "nebula") -> np.ndarray:
        left = self._render_eye(scene, -1.0, uniforms)
        right = self._render_eye(scene, +1.0, uniforms)
        return np.hstack([left, right])

    def render_sbs_blend(self, uniforms: dict, scene_a: str, scene_b: str,
                         blend: float) -> np.ndarray:
        if blend <= 0.0:
            return self.render_sbs(uniforms, scene_a)
        if blend >= 1.0:
            return self.render_sbs(uniforms, scene_b)
        a = self.render_sbs(uniforms, scene_a).astype(np.float32)
        b = self.render_sbs(uniforms, scene_b).astype(np.float32)
        return (a * (1.0 - blend) + b * blend).astype(np.uint8)

    def release(self):
        self.ctx.release()


# backward-compatible alias for the single-scene pipeline/handler
StereoRenderer = SceneRenderer
