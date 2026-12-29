#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
out=${1:?Pass the shader build directory}
prefix=$(brew --prefix)
clang -std=c11 -O2 -I"$out" -I"$prefix/include" -c quad.c -o "$out/quad.o"
clang -fobjc-arc -O2 -dynamiclib read_texture.m "$out/quad.o" -L"$prefix/lib" -lvulkan -framework Foundation -framework Metal -o "$out/compare.dylib"
MTL_DEBUG_LAYER=1 python3 -B parity.py "$out/compare.dylib"
