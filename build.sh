#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export COPYFILE_DISABLE=1
export CARGO_TARGET_DIR="$PWD/target"
export RUSTFLAGS="--remap-path-prefix=$PWD=. --remap-path-prefix=$HOME=~"
test "$(uname -m)" = arm64
python3 -c 'import sys,pathlib; assert (pathlib.Path(sys.base_prefix)/"Python").is_file(), "Framework Python required"'
cargo build --offline --locked --release
stage=$(mktemp -d /private/tmp/sfhe.XXXXXXXX)
app="$stage/Experimental Recomp of SFHE Game.app"
root="$app/Contents/Resources"
air="$root/analysis/recomp/air"
mkdir -p "$air" "$app/Contents/MacOS" "$stage/analysis/recomp/air"
cp Info.plist "$app/Contents/"
. ./embed.sh
cp avatar.jpg "$root/"
echo 12 > "$root/launcher-version"
cp translator/index.py abi.py "$air/../"
cp air/{assets_air,audio_air,buffers_air,capture,cheats,draw_air,host,metal,platform_air,pointer_air,preview,run,save_air,swf_air,text_air,timing}.py "$air/"
native(){
 local name=$1
 shift
 clang -arch arm64 -fobjc-arc -Wall -Werror -O2 -dynamiclib "$@" -framework Foundation -Wl,-install_name,@rpath/air_"$name".dylib -o "$air/air_$name.dylib"
}
native audio air/audio.m -framework AVFoundation
native metal air/metal.m -framework QuartzCore -framework Metal -framework ImageIO -framework CoreGraphics -framework CoreText
native window window.m -framework GameController -framework AppKit -framework QuartzCore -framework CoreGraphics
cp translator/{batch.py,engine.py,emit32.py,index.py,queue.txt,runtime.py} "$stage/analysis/recomp/"
cp translator/air/{build,relink}.py "$stage/analysis/recomp/air/"
(cd "$stage" && zip -Xqr recipe.zip analysis && zip -Xqr template.zip "Experimental Recomp of SFHE Game.app")
launcher="$stage/Experimental Recomp of SFHE.app"
mkdir -p "$launcher/Contents/"{MacOS,Resources}
cp target/release/extraction-launcher "$launcher/Contents/MacOS/ExtractionLauncher"
sed -e 's/ExtractionHD/ExtractionLauncher/g' -e 's/local.extractionhd.preview/local.extractionhd.launcher/g' Info.plist > "$launcher/Contents/Info.plist"
cp avatar.jpg "$stage"/{template,recipe}.zip "$launcher/Contents/Resources/"
codesign --force --sign - "$launcher"
codesign --verify --deep --strict "$launcher"
echo "$stage" > target/build-root.txt
echo "$launcher"
