#version 450
layout(location = 0) out vec4 color;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    color = vec4(float(p.x >= 32), float(p.y >= 32),
                 float(((p.x ^ p.y) & 4) != 0), 1.0);
}
