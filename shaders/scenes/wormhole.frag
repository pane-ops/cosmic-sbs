// SCENE: wormhole — flight down a glowing tube. Real cylinder intersection
// gives genuine parallax (the far wall sits at true depth).
void main() {
    vec3 ro, rd;
    stereoRay(v_uv, vec3(0,0,u_fly*3.0), vec3(0,0,1), vec3(0,1,0), 1.1, ro, rd);

    float tubeR = 3.0;
    vec2 o = ro.xy, d = rd.xy;
    float A = dot(d,d), B = 2.0*dot(o,d), C = dot(o,o) - tubeR*tubeR;
    float disc = B*B - 4.0*A*C;
    vec3 col = vec3(0.0);
    if (disc > 0.0) {
        float t = (-B + sqrt(disc)) / (2.0*A);     // far wall (inside looking out)
        vec3 hit = ro + rd * t;
        float a = atan(hit.y, hit.x);
        float z = hit.z;
        float swirl = fbm(vec3(a*3.0/PI, z*0.4, u_time*0.3));
        float rings = 0.5 + 0.5*sin(z*2.0 - u_fly*6.0);
        col = palette(0.25 + swirl*0.5 + rings*0.25 + u_mid*0.2);
        col *= (0.45 + 0.75*rings);
        col *= exp(-max(t-2.0, 0.0) * 0.02);        // depth fade
        col *= (1.0 + u_pulse*1.0);
    }
    vec2 uv = v_uv*2.0-1.0; uv.x *= u_res.x/u_res.y;
    uv.x -= u_eye * u_ipd * u_convergence;
    col += palette(0.9) * exp(-length(uv)*3.0) * (0.6 + u_energy*0.8);   // vanishing point
    col += starfield(rd) * 0.25;
    f_color = vec4(tonemap(col), 1.0);
}
