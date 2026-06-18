// SCENE: black hole — gravitationally-lensed rays, glowing accretion disk,
// dark event-horizon shadow. The ray is bent toward the center each step, so
// the disk wraps OVER the top of the shadow (the iconic Interstellar look).
void main() {
    float ca = u_time * 0.04;
    vec3 camPos = vec3(sin(ca)*5.0, 1.1 + sin(u_time*0.06)*0.5, cos(ca)*5.0);
    vec3 fwd = normalize(-camPos);          // look at the hole at the origin
    vec3 ro, rd;
    stereoRay(v_uv, camPos, fwd, vec3(0,1,0), 0.95, ro, rd);

    vec3 p = ro, v = rd, col = vec3(0.0);
    float horizon = 0.6, disk_in = horizon*1.6, disk_out = 5.0, step = 0.12;
    bool captured = false;

    for (int i = 0; i < 320; i++) {
        float r = length(p);
        if (r < horizon) { captured = true; break; }
        if (r > 40.0) break;
        v = normalize(v + (-p / (r*r*r)) * 0.18);   // gravitational lensing
        float y0 = p.y;
        p += v * step;
        float y1 = p.y;
        if (y0 * y1 < 0.0) {                          // crossed the disk plane
            float rr = length(p.xz);
            if (rr > disk_in && rr < disk_out) {
                float ang = atan(p.z, p.x);
                float swirl = fbm(vec3(cos(ang)*rr, sin(ang)*rr, u_time*0.4) * 0.7);
                float temp = smoothstep(disk_out, disk_in, rr);     // hotter inward
                vec3 c = palette(0.45 + temp*0.55) * (0.5 + swirl*1.1);
                float dop = 0.55 + 0.85 * smoothstep(-1.0, 1.0, v.x); // doppler beam
                float edge = smoothstep(disk_out, disk_out*0.7, rr)
                           * smoothstep(disk_in, disk_in*1.25, rr);
                col += c * dop * edge * (1.3 + u_pulse*1.6);
            }
        }
    }
    if (!captured) col += starfield(normalize(v)) * 0.9;   // lensed background
    f_color = vec4(tonemap(col), 1.0);
}
