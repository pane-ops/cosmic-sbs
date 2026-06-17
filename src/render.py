"""
Headless stereo renderer.

Renders the cosmic raymarch shader twice per frame (left/right eye) into an
offscreen framebuffer and returns a side-by-side (SBS) RGB frame as a numpy
array. On a RunPod Linux GPU it uses the EGL backend (no display server
needed); on macOS/desktop it falls back to the default GL backend so you can
preview locally.
"""
from __future__ import annotations
import os
from pathlib import Path
import numpy as np
import moderngl

SHADER_DIR = Path(__file__).resolve().parent.parent / "shaders"

# fullscreen triangle-pair covering the viewport, with uv in 0..1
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
void main() {
    v_uv = in_uv;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""


class StereoRenderer:
    def __init__(self, eye_w: int, eye_h: int, ipd: float = 0.065,
                 convergence: float = 0.9):
        self.eye_w, self.eye_h = eye_w, eye_h
        self.ipd = ipd
        self.convergence = convergence

        # EGL on headless Linux GPU; default backend elsewhere (e.g. macOS).
        try:
            self.ctx = moderngl.create_context(
                standalone=True,
                backend="egl" if os.environ.get("COSMIC_EGL", "1") == "1"
                and os.name != "nt" and not _is_macos() else None,
            )
        except Exception:
            # last resort: let moderngl pick whatever it can
            self.ctx = moderngl.create_standalone_context()

        frag = (SHADER_DIR / "cosmic.frag").read_text()
        self.prog = self.ctx.program(vertex_shader=_VERT, fragment_shader=frag)

        vbo = self.ctx.buffer(_QUAD.tobytes())
        self.vao = self.ctx.vertex_array(
            self.prog, [(vbo, "2f 2f", "in_pos", "in_uv")]
        )

        # one offscreen target the size of a single eye
        self.tex = self.ctx.texture((eye_w, eye_h), 4)
        self.fbo = self.ctx.framebuffer(color_attachments=[self.tex])

        self._set("u_res", (float(eye_w), float(eye_h)))
        self._set("u_ipd", float(ipd))
        self._set("u_convergence", float(convergence))

    def _set(self, name: str, value):
        if name in self.prog:
            self.prog[name].value = value

    def _render_eye(self, eye: float) -> np.ndarray:
        self._set("u_eye", eye)
        self.fbo.use()
        self.ctx.clear(0.0, 0.0, 0.0, 1.0)
        self.vao.render(moderngl.TRIANGLE_STRIP)
        data = self.fbo.read(components=3, alignment=1)
        img = np.frombuffer(data, dtype=np.uint8).reshape(self.eye_h, self.eye_w, 3)
        return np.flipud(img)  # GL origin is bottom-left

    def render_sbs(self, uniforms: dict) -> np.ndarray:
        """Render one full-SBS frame: [left | right], shape (h, 2*w, 3)."""
        for k, v in uniforms.items():
            self._set(k, v)
        left = self._render_eye(-1.0)
        right = self._render_eye(+1.0)
        return np.hstack([left, right])

    def release(self):
        self.ctx.release()


def _is_macos() -> bool:
    import platform
    return platform.system() == "Darwin"
