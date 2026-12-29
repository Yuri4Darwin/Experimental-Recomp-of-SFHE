#version 450
layout(location=0) in vec4 tint;
layout(location=1) in vec2 texcoord;
layout(location=0) out vec4 result;
layout(push_constant) uniform Params { mat4 projection; vec4 alpha; uint mode; } p;
layout(binding=0) uniform sampler2D atlas;
void main(){
    result = p.mode == 0u ? tint : texture(atlas,texcoord) * tint;
}
