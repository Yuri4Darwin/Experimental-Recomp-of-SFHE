#version 450
layout(location=0) in vec2 xy;
layout(location=1) in vec4 color;
layout(location=2) in vec2 uv;
layout(location=0) out vec4 tint;
layout(location=1) out vec2 texcoord;
layout(push_constant) uniform Params { mat4 projection; vec4 alpha; uint mode; } p;
void main(){
    gl_Position = p.projection * vec4(xy,0,1);
    gl_Position.y = -gl_Position.y;
    tint = p.mode == 1u ? vec4(1) : color * p.alpha;
    texcoord = uv;
}
