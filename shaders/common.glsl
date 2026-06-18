#version 330

/*
  Shared core for every scene shader. Each file in shaders/scenes/*.frag is
  concatenated AFTER this (no #version / no redeclarations) and supplies its
  own main(). The stereo math lives in stereoRay(): the only difference between
  the left and right eye is a sideways camera shift (u_ipd) plus a convergence
  shift that sets the zero-parallax plane. Because every scene is real 3D, the
  parallax is geometrically correct — no depth estimation, no artifacts.
*/

in vec2 v_uv;          // 0..1 across the per-eye viewport
out vec4 f_color;

uniform vec2  u_res;
uniform float u_time;
uniform float u_eye;          // -1.0 left, +1.0 right
uniform float u_ipd;
uniform float u_convergence;

// audio-reactive (0..1 unless noted)
uniform float u_energy;
uniform float u_bass;
uniform float u_mid;
uniform float u_treble;
uniform float u_pulse;
uniform float u_fly;          // accumulated travel distance

// ---------- math helpers ----------
#define PI 3.14159265359

mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }

float hash11(float p){ p = fract(p*0.1031); p *= p+33.33; p *= p+p; return fract(p); }

float hash13(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.yzx + 33.33);
    return fract((p.x + p.y) * p.z);
}

vec3 hash33(vec3 p){
    p = fract(p * vec3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yxz + 33.33);
    return fract((p.xxy + p.yxx) * p.zyx);
}

float vnoise(vec3 p) {
    vec3 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float n000=hash13(i+vec3(0,0,0)), n100=hash13(i+vec3(1,0,0));
    float n010=hash13(i+vec3(0,1,0)), n110=hash13(i+vec3(1,1,0));
    float n001=hash13(i+vec3(0,0,1)), n101=hash13(i+vec3(1,0,1));
    float n011=hash13(i+vec3(0,1,1)), n111=hash13(i+vec3(1,1,1));
    return mix(mix(mix(n000,n100,f.x), mix(n010,n110,f.x), f.y),
               mix(mix(n001,n101,f.x), mix(n011,n111,f.x), f.y), f.z);
}

float fbm(vec3 p) {
    float a = 0.5, s = 0.0;
    for (int i = 0; i < 5; i++) { s += a*vnoise(p); p = p*2.02 + vec3(11.7,3.1,7.5); a *= 0.5; }
    return s;
}

// cosmic palette: void -> deep blue -> violet -> magenta -> warm core
vec3 palette(float t) {
    t = clamp(t, 0.0, 1.0);
    vec3 c1=vec3(0.02,0.02,0.08), c2=vec3(0.10,0.12,0.50), c3=vec3(0.42,0.15,0.68);
    vec3 c4=vec3(0.95,0.32,0.55), c5=vec3(1.00,0.88,0.78);
    vec3 col = mix(c1,c2, smoothstep(0.00,0.30,t));
    col = mix(col,c3, smoothstep(0.30,0.55,t));
    col = mix(col,c4, smoothstep(0.55,0.80,t));
    col = mix(col,c5, smoothstep(0.80,1.00,t));
    return col;
}

// shared deep-space starfield along a direction (parallax via shells)
vec3 starfield(vec3 rd) {
    vec3 col = vec3(0.0);
    for (int s = 0; s < 3; s++) {
        float scale = 180.0 + float(s)*220.0;
        vec3 cell = floor(rd * scale);
        float h = hash13(cell + float(s)*17.0);
        if (h > 0.988) {
            float tw = 0.6 + 0.4*sin(u_time*(2.0+h*6.0) + h*30.0);
            float br = (h-0.988)/0.012;
            vec3 sc = mix(vec3(1.0), palette(0.4+h*0.5), 0.5);
            col += sc * br*br * tw * (1.2 + u_treble*1.0);
        }
    }
    return col;
}

// build aspect-correct, stereo-offset camera ray for a pixel
void stereoRay(vec2 uv, vec3 camPos, vec3 fwd, vec3 worldUp, float fov,
               out vec3 ro, out vec3 rd) {
    uv = uv * 2.0 - 1.0;
    uv.x *= u_res.x / u_res.y;
    fwd = normalize(fwd);
    vec3 right = normalize(cross(fwd, worldUp));
    vec3 up = cross(right, fwd);
    camPos += right * (u_eye * u_ipd * 0.5);      // eye separation
    uv.x   -= u_eye * u_ipd * u_convergence;       // zero-parallax plane
    ro = camPos;
    rd = normalize(fwd + uv.x * right * fov + uv.y * up * fov);
}

vec3 tonemap(vec3 c) { c = c / (1.0 + c); return pow(c, vec3(0.85)); }
