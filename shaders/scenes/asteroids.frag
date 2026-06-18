// SCENE: asteroid field — flight through lumpy rocks via repeated SDF.
float astroMap(vec3 p) {
    vec3 c = vec3(7.0);
    vec3 cell = floor((p + 0.5*c) / c);
    vec3 q = mod(p + 0.5*c, c) - 0.5*c;
    vec3 off = (hash33(cell) - 0.5) * c * 0.45;
    float rad = 0.7 + hash13(cell) * 1.3;
    float d = length(q - off) - rad;
    d += 0.18 * fbm(p*1.4) * rad;        // lumpy surface
    return d;
}

void main() {
    vec3 camPos = vec3(sin(u_time*0.1)*1.0, cos(u_time*0.08)*0.6, u_fly*4.0);
    vec3 ro, rd;
    stereoRay(v_uv, camPos, vec3(0,0,1), vec3(0,1,0), 1.1, ro, rd);

    float t = 0.0; bool hit = false;
    for (int i = 0; i < 96; i++) {
        vec3 p = ro + rd*t;
        float d = astroMap(p);
        if (d < 0.01) { hit = true; break; }
        t += d * 0.7;                    // understep (displacement breaks Lipschitz)
        if (t > 70.0) break;
    }

    vec3 col = vec3(0.0);
    if (hit) {
        vec3 p = ro + rd*t;
        vec2 e = vec2(0.015, 0.0);
        vec3 n = normalize(vec3(
            astroMap(p+e.xyy) - astroMap(p-e.xyy),
            astroMap(p+e.yxy) - astroMap(p-e.yxy),
            astroMap(p+e.yyx) - astroMap(p-e.yyx)));
        vec3 ld = normalize(vec3(0.6, 0.5, 0.4));
        float diff = clamp(dot(n, ld), 0.0, 1.0);
        vec3 base = mix(vec3(0.22,0.2,0.18), vec3(0.42,0.36,0.3), hash13(floor(p)));
        col = base * (0.12 + diff);
        col += vec3(0.35,0.5,0.8) * pow(1.0 - clamp(dot(n,-rd),0.0,1.0), 3.0) * 0.2;
        col *= (0.85 + u_bass*0.4);
    } else {
        col += starfield(rd) + palette(0.2) * 0.04;
    }
    f_color = vec4(tonemap(col), 1.0);
}
