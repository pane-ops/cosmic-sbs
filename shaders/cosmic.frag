#version 330

/*
  Cosmic volumetric raymarcher with true-stereo support.

  The stereo trick (this is what makes the SBS depth effect work):
    - We render the SAME scene twice per frame, once per eye.
    - u_eye = -1.0 for the left eye, +1.0 for the right eye.
    - The ray ORIGIN is shifted sideways by (u_eye * u_ipd * 0.5).
    - The screen-space x is shifted by (u_eye * u_ipd * u_convergence) to set
      the "zero-parallax plane" (the depth that sits exactly on the screen;
      nearer things pop OUT, farther things recede IN).
  Because the geometry is real, parallax grows correctly with distance —
  no depth estimation, no inpainting, no artifacts.
*/

in vec2 v_uv;          // 0..1 across the per-eye viewport
out vec4 f_color;

uniform vec2  u_res;        // per-eye render size (px)
uniform float u_time;       // seconds
uniform float u_eye;        // -1.0 left, +1.0 right
uniform float u_ipd;        // interaxial separation (world units)
uniform float u_convergence;// zero-parallax distance control

// --- audio-reactive uniforms (0..1 unless noted) ---
uniform float u_energy;     // overall loudness envelope
uniform float u_bass;       // low band
uniform float u_mid;        // mid band
uniform float u_treble;     // high band
uniform float u_pulse;      // decaying spike on each beat
uniform float u_fly;        // accumulated travel distance (camera dolly)

// ---------- noise ----------
float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

float vnoise(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000 = hash13(i + vec3(0,0,0));
    float n100 = hash13(i + vec3(1,0,0));
    float n010 = hash13(i + vec3(0,1,0));
    float n110 = hash13(i + vec3(1,1,0));
    float n001 = hash13(i + vec3(0,0,1));
    float n101 = hash13(i + vec3(1,0,1));
    float n011 = hash13(i + vec3(0,1,1));
    float n111 = hash13(i + vec3(1,1,1));
    return mix(mix(mix(n000, n100, f.x), mix(n010, n110, f.x), f.y),
               mix(mix(n001, n101, f.x), mix(n011, n111, f.x), f.y), f.z);
}

float fbm(vec3 p) {
    float a = 0.5, s = 0.0;
    for (int i = 0; i < 5; i++) {
        s += a * vnoise(p);
        p = p * 2.02 + vec3(11.7, 3.1, 7.5);
        a *= 0.5;
    }
    return s;
}

// nebula density field — wispy with real gaps so depth & stars read
float density(vec3 p) {
    // slow swirl so the cloud breathes over time
    float t = u_time * 0.05;
    p.xz *= mat2(cos(t), -sin(t), sin(t), cos(t));
    float d = fbm(p * 0.5 + vec3(0.0, 0.0, u_time * 0.02));
    d = d - 0.66 + u_bass * 0.08;          // high threshold => lots of empty space
    return clamp(d * 3.0, 0.0, 1.0);
}

// cosmic palette: void -> deep blue -> violet -> magenta -> warm core
vec3 palette(float t) {
    t = clamp(t, 0.0, 1.0);
    vec3 c1 = vec3(0.02, 0.02, 0.08);  // void
    vec3 c2 = vec3(0.10, 0.12, 0.50);  // deep blue
    vec3 c3 = vec3(0.42, 0.15, 0.68);  // violet
    vec3 c4 = vec3(0.95, 0.32, 0.55);  // magenta
    vec3 c5 = vec3(1.00, 0.88, 0.78);  // warm white core
    vec3 col = mix(c1, c2, smoothstep(0.00, 0.30, t));
    col = mix(col, c3, smoothstep(0.30, 0.55, t));
    col = mix(col, c4, smoothstep(0.55, 0.80, t));
    col = mix(col, c5, smoothstep(0.80, 1.00, t));
    return col;
}

// starfield sampled along the escape direction
vec3 stars(vec3 rd) {
    vec3 col = vec3(0.0);
    // three depth shells of stars for a parallax-friendly look
    for (int s = 0; s < 3; s++) {
        float scale = 180.0 + float(s) * 220.0;
        vec3 q = rd * scale;
        vec3 cell = floor(q);
        float h = hash13(cell + float(s) * 17.0);
        if (h > 0.988) {
            float tw = 0.6 + 0.4 * sin(u_time * (2.0 + h * 6.0) + h * 30.0);
            float br = (h - 0.988) / 0.012;
            vec3 sc = mix(vec3(1.0), palette(0.4 + h * 0.5), 0.5);  // mostly white stars
            col += sc * br * br * tw * (1.4 + u_treble * 1.2);
        }
    }
    return col;
}

void main() {
    // per-eye normalized screen coords, aspect-correct, centered
    vec2 uv = (v_uv * 2.0 - 1.0);
    uv.x *= u_res.x / u_res.y;

    // ---- camera ----
    vec3 fwd   = normalize(vec3(0.0, 0.0, 1.0));
    vec3 right = vec3(1.0, 0.0, 0.0);
    vec3 up    = vec3(0.0, 1.0, 0.0);

    // gentle drift target so the flight feels alive
    vec3 camPos = vec3(sin(u_time * 0.07) * 1.5,
                       cos(u_time * 0.05) * 0.8,
                       u_fly);

    // STEREO: offset the eye sideways and shift convergence
    float eyeShift = u_eye * u_ipd * 0.5;
    camPos += right * eyeShift;
    uv.x   -= u_eye * u_ipd * u_convergence;

    float fov = 1.2 - u_energy * 0.15;     // loud passages widen the view a touch
    vec3 ro = camPos;
    vec3 rd = normalize(fwd + uv.x * right * fov + uv.y * up * fov);

    // ---- volumetric raymarch ----
    vec3  col = vec3(0.0);
    float transmittance = 1.0;
    float t = 0.0;
    const int STEPS = 64;
    float stepSize = 0.12;

    for (int i = 0; i < STEPS; i++) {
        vec3 p = ro + rd * t;
        float dens = density(p);
        if (dens > 0.001) {
            // emission colored by position + audio, warmer toward the core
            float radial = exp(-length(p.xy) * 0.16);
            vec3 emit = palette(0.18 + dens * 0.45 + u_mid * 0.15 + radial * 0.45);
            emit *= (1.1 + u_pulse * 1.8);          // beats flash the cloud
            float a = dens * stepSize * 2.4;
            col += transmittance * emit * a;
            transmittance *= (1.0 - a);
            if (transmittance < 0.02) break;
        }
        t += stepSize * (1.0 + t * 0.02);           // stride grows with distance
    }

    // stars show through wherever the cloud is thin
    col += stars(rd) * transmittance;

    // bloom-ish core glow centered ahead
    float glow = exp(-length(uv) * 1.6) * (0.15 + u_pulse * 0.5);
    col += palette(0.6) * glow;

    // tone map + mild gamma
    col = col / (1.0 + col);
    col = pow(col, vec3(0.85));
    f_color = vec4(col, 1.0);
}
