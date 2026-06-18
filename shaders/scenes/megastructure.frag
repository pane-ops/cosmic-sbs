// SCENE: alien megastructure — flight over a vast glowing city grid (Tron /
// Dyson-surface vibe). The procedural stand-in for "alien civilization".
void main() {
    vec3 camPos = vec3(0.0, 1.6, u_fly*3.0);
    vec3 ro, rd;
    stereoRay(v_uv, camPos, normalize(vec3(0.0, -0.16, 1.0)), vec3(0,1,0), 1.1, ro, rd);

    vec3 col = vec3(0.0);
    if (rd.y < -0.001) {
        float t = camPos.y / (-rd.y);            // hit the ground plane y=0
        vec3 p = ro + rd*t;
        vec2 g = abs(fract(p.xz * 0.25) - 0.5);
        float grid = smoothstep(0.46, 0.5, max(g.x, g.y));
        vec2 cell = floor(p.xz * 0.25);
        float b = hash13(vec3(cell, 1.0));
        vec3 emit = palette(0.3 + b*0.6);
        col = emit * grid * (0.5 + u_mid*0.9);
        col += emit * step(0.78, b) * (0.4 + u_pulse*0.5);   // lit super-blocks
        // pulsing data-streams along avenues
        col += palette(0.85) * smoothstep(0.49, 0.5, g.x)
             * (0.3 + 0.5*sin(p.z*0.3 - u_time*3.0));
        col *= exp(-t * 0.025);                   // distance haze
    }
    float sky = clamp(rd.y, 0.0, 1.0);
    col += palette(0.5) * pow(sky, 1.5) * 0.15;
    col += starfield(rd) * sky;
    col += palette(0.72) * exp(-abs(rd.y)*8.0) * 0.35;   // glowing horizon
    f_color = vec4(tonemap(col), 1.0);
}
