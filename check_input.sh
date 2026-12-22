#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p target
for name in controls_test input_test;do
    clang -fobjc-arc -Wall -Werror -framework AppKit -framework GameController -framework QuartzCore "$name.m" -o "target/$name"
    "target/$name"
done
