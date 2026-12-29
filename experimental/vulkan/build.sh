#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:-$(mktemp -d)}
mkdir -p "$out"
for stage in vert frag; do
    glslangValidator -V --target-env vulkan1.0 --vn "quad_$stage" -o "$out/$stage.h" "quad.$stage"
done
flags=(-I"$out" -std=c11 -O2 -Wall -Wextra -Werror)
if [[ $(uname) == Darwin ]]; then
    prefix=$(brew --prefix)
    clang "${flags[@]}" -I"$prefix/include" -L"$prefix/lib" quad.c test.c -lvulkan -o "$out/test"
    "$out/test"
else
    cc "${flags[@]}" quad.c test.c -lvulkan -o "$out/test"
    "$out/test"
fi
if [[ -n ${ANDROID_NDK_HOME:-} ]]; then
    tools=("$ANDROID_NDK_HOME"/toolchains/llvm/prebuilt/*/bin)
    cc="${tools[0]}/aarch64-linux-android26-clang"
    "$cc" "${flags[@]}" -fPIC -shared quad.c -lvulkan -Wl,--no-undefined,-z,max-page-size=16384 -o "$out/libsfhe_vk.so"
    "$cc" "${flags[@]}" test.c -L"$out" -lsfhe_vk -o "$out/test-android"
    "${tools[0]}/llvm-readelf" -h "$out/libsfhe_vk.so" | grep Machine
fi
echo "$out"
