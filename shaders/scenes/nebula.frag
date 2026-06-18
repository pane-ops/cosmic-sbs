// SCENE: nebula — volumetric dust clouds + starfield, slow forward drift.
float nebDensity(vec3 p) {
    p.xz *= rot(u_time * 0.05);
    float d = fbm(p * 0.5 + vec3(0.0, 0.0, u_time * 0.02));
    d = d - 0.66 + u_bass * 0.08;
    return clamp(d * 3.0, 0.0, 1.0);
}

void main() {
    vec3 camPos = vec3(sin(u_time*0.07)*1.5, cos(u_time*0.05)*0.8, u_fly);
    vec3 ro, rd;
    stereoRay(v_uv, camPos, vec3(0,0,1), vec3(0,1,0), 1.2 - u_energy*0.15, ro, rd);

    vec3 col = vec3(0.0); float tr = 1.0; float t = 0.0;
    for (int i = 0; i < 64; i++) {
        vec3 p = ro + rd * t;
        float dens = nebDensity(p);
        if (dens > 0.001) {
            float radial = exp(-length(p.xy) * 0.16);
            vec3 emit = palette(0.18 + dens*0.45 + u_mid*0.15 + radial*0.45);
            emit *= (1.1 + u_pulse * 1.8);
            float a = dens * 0.12 * 2.4;
            col += tr * emit * a; tr *= (1.0 - a);
            if (tr < 0.02) break;
        }
        t += 0.12 * (1.0 + t * 0.02);
    }
    col += starfield(rd) * tr;
    vec2 uv = v_uv*2.0-1.0; uv.x *= u_res.x/u_res.y;
    col += palette(0.6) * exp(-length(uv)*1.6) * (0.15 + u_pulse*0.5);
    f_color = vec4(tonemap(col), 1.0);
}
