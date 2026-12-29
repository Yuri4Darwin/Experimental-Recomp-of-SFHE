# Testing Commando on macOS

Run these commands from the repository root on Apple Silicon. Use a disposable profile for gameplay tests. Keep the IPA and test data outside the repository.

## Quick checks

~~~sh
cargo test --locked --offline
bash check_input.sh
python3 -B air/check_debug.py
~~~

## Full rebuild

For a full local rebuild after running `bash build.sh`, set `SFHE_IPA` to the absolute path of your IPA outside the repository.

~~~sh
BUILD_ROOT="$(cat target/build-root.txt)" SFHE_IPA="$SFHE_IPA" cargo test --locked --offline -- --include-ignored
~~~

## Metal and Armory

To check Metal resize recovery, run the following in a graphical macOS session.

~~~sh
bin=$(mktemp -d)
clang -fobjc-arc -Wall -Werror -O2 tests/metal_display.m -framework Metal -framework Foundation -framework QuartzCore -framework ImageIO -framework CoreGraphics -framework CoreText -o "$bin/resize"
MTL_DEBUG_LAYER=1 "$bin/resize"
~~~

To test equipment changes after recompilation, set `GAME_APP` to the path of the matching game app. This test uses an in-memory inventory.

~~~sh
PYTHONPATH="$GAME_APP/Contents/Resources/analysis/recomp/air" python3 -B tests/armory.py
PYTHONPATH="$GAME_APP/Contents/Resources/analysis/recomp/air" python3 -B tests/armory_numbers.py
PYTHONPATH="$GAME_APP/Contents/Resources/analysis/recomp/air" python3 -B tests/armory_search.py
~~~

### Campaign regression tests

On macOS, set `GAME_APP` to the matching game bundle. This 2,350-frame test uses offscreen Metal with saving, audio and assists disabled. It opens Campaign and Armory, checks jump and fire input, waits for defeat and verifies that Replay creates a new mission with a player. It needs no existing save.

~~~sh
PYTHONPATH="$GAME_APP/Contents/Resources/analysis/recomp/air" MTL_DEBUG_LAYER=1 python3 -B tests/metal_replay.py
~~~

Set `GAME_APP` to the rebuilt game bundle and `PROFILE` to a test save past the intro. The mission test reads the profile and uses a temporary copy with prerequisites unlocked. Pass a mission number from 1 to 30. Remove `--gear` to use the original loadout.

~~~sh
export PYTHONPATH="$GAME_APP/Contents/Resources/analysis/recomp/air"
python3 -B tests/enemies.py
python3 -B tests/debug_cheats.py
python3 -B tests/gold.py
python3 -B tests/coins.py
python3 -B tests/heap.py
MTL_DEBUG_LAYER=1 python3 -B tests/armory_offline.py "$PROFILE"
MTL_DEBUG_LAYER=1 python3 -B tests/campaign.py 10 "$PROFILE" --gear
~~~

The offline armory test checks the three Coming Soon entries and all six store buttons, then buys a weapon with local gold. It uses a temporary copy of the test profile.

Add `--cheats` to test the launcher assists with the original prerequisites from the test save. The driver taps the screen to fire, jump and leave cover. Exit code 0 means the mission completed. Code 3 means the player lost. A timeout requires inspection. These isolated runs do not verify progression between missions.

## Graphics diagnostics

Set `SFHE_VERIFY_UPLOADS=1` to compare uploaded textures with the CPU copy. To investigate a display problem, launch the game executable with `SFHE_READBACK=1` to use the previous presentation path. Screenshot capture also uses this path.
