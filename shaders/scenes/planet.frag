// SCENE: planet — alien world with oceans/land, atmosphere rim, night-side
// city lights (a nod to "civilization"), and a ring system.
float sphHit(vec3 ro, vec3 rd, float ra, out float t) {
    float b = dot(ro, rd), c = dot(ro, ro) - ra*ra, h = b*b - c;
    if (h < 0.0) return -1.0;
    t = -b - sqrt(h);
    return t;
}

void main() {
    vec3 camPos = vec3(sin(u_time*0.03)*1.2, 0.4, -6.0 + sin(u_time*0.05)*0.6);
    vec3 fwd = normalize(vec3(0.6, 0.0, 1.0) * 1.0 - camPos*0.0 + vec3(0.0));
    fwd = normalize(-camPos + vec3(1.2, 0.1, 0.0));   // frame the planet off-center
    vec3 ro, rd;
    stereoRay(v_uv, camPos, fwd, vec3(0,1,0), 1.0, ro, rd);

    vec3 lightDir = normalize(vec3(0.7, 0.35, 0.4));
    float pr = 2.5;
    vec3 col = vec3(0.0);

    float t;
    float hit = sphHit(ro, rd, pr, t);
    bool hitp = (hit > 0.0 && t > 0.0);

    if (hitp) {
        vec3 pos = ro + rd*t;
        vec3 n = normalize(pos);
        float diff = clamp(dot(n, lightDir), 0.0, 1.0);
        float land = fbm(n*3.0 + 5.0);
        vec3 surf = mix(vec3(0.04,0.12,0.4), vec3(0.15,0.45,0.22), smoothstep(0.45,0.6,land));
        surf = mix(surf, vec3(0.55,0.45,0.35), smoothstep(0.72,0.86,land));
        vec3 dayCol = surf * (0.15 + diff);
        float night = smoothstep(0.05, -0.15, dot(n, lightDir));
        float cities = smoothstep(0.62, 0.78, fbm(n*9.0)) * night;
        col = dayCol + vec3(1.0,0.8,0.45) * cities * 1.6;
        float rim = pow(1.0 - clamp(dot(n, -rd), 0.0, 1.0), 3.0);
        col += vec3(0.3,0.55,1.0) * rim * (0.4 + diff);
    }

    // ring system (equatorial plane y=0), drawn if in front of the planet hit
    if (abs(rd.y) > 1e-3) {
        float tr = -ro.y / rd.y;
        if (tr > 0.0 && (!hitp || tr < t)) {
            vec3 rp = ro + rd*tr;
            float rr = length(rp.xz);
            if (rr > pr*1.4 && rr < pr*2.3) {
                float band = 0.45 + 0.55*sin(rr*28.0) * fbm(vec3(rr*4.0, 0.0, 0.0));
                vec3 rc = mix(palette(0.55), vec3(0.85,0.75,0.6), band);
                float lit = clamp(dot(normalize(rp), lightDir)*0.5+0.6, 0.2, 1.0);
                col = rc * band * lit;
            }
        }
    }

    if (!hitp && col == vec3(0.0)) col += starfield(rd);
    f_color = vec4(tonemap(col), 1.0);
}
