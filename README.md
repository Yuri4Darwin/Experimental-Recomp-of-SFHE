# Experimental Recomp of SFHE

0.0.2 (BETA) · Yuri4Darwin

I started this because I wanted to play *Strike Force Heroes Extraction* again, this time on my Mac. If you've still got your Extraction HD IPA and an Apple Silicon Mac, you can try it too.

## What's new in 0.0.2

Wetwork finally loads. I tested the shooting tutorial and firing on Metal. An automated run finished the mission with simulated graphics, too. I still haven't played the whole campaign through on Metal.

One of the weirder crashes was in the Armory. You'd scroll through a few characters and the game would quit. Even putting a comma in a price like `1,000` could crash it. I fixed that and the way the game looks up character stats while you scroll.

I also fixed the arm rotation in Wetwork and a bug that made sprites disappear for a frame when they flipped. The window now gets frames directly from Metal, which saves a trip through the CPU. Wetwork still ran at around 12 FPS in my automated Metal test, though.

News, Games, Gift, Facebook, Twitter and Game Center now show a message you can dismiss. You can go right back to playing. The services themselves are still unavailable.

I've tested character selection, replaying after a defeat, and saving and reloading the first mission. Plenty of gear combinations and later missions are still untested. Long sessions can run through the game's 128 MiB heap.

## How it works

The Rust launcher translates the game's ARMv7 instructions into C and runs Clang to build an ARM64 library. That's the static recompilation part. When you hit `Play`, a compatibility layer handles calls the game makes to its original runtime. Metal draws the frames.

## Before you build

Bring your own Extraction HD IPA. This unofficial repo has the source for the launcher, translator and runtime. I haven't included game files, screenshots, compiled game code or saves. The game and its assets belong to their respective owners.

This beta only supports one IPA build. The launcher checks the SHA-256 before it extracts any files. Here's the hash it expects.

~~~text
51cafc6522f7972549952270d28481b63dfa83ab3994d7b8807d37d1213840f3
~~~

On an Apple Silicon Mac, install Rust with Cargo, Apple's Command Line Tools with Clang and `llvm-objdump`, and a framework build of Python 3. I tested this release with Python 3.15. Keep the Apple tools installed after building. The game uses them at startup.

## Build and play

**Coming from 0.0.1?** If you see `Recompile` again, that's expected. The launcher needs a game build with runtime revision 6. Pick your IPA again. Your save stays where it is.

Run these commands from the repository root.

~~~sh
bash build.sh
open "$(cat target/build-root.txt)/Experimental Recomp of SFHE.app"
~~~

One thing that's easy to miss is that the script prints the path to a **temporary folder** and the second command opens the launcher from there. Move the app somewhere permanent before you clear your temp files. The app has a local signature and hasn't been notarized.

On first launch, click `Recompile` and choose your IPA. The launcher builds and signs the game on your Mac. When the button changes to `Play`, you're ready. Press Esc to return to the launcher.

If a compatible game app sits next to the launcher, it takes priority over builds in `~/Library/Application Support/Extraction HD/Builds`. Your progress lives in `~/Library/Application Support/Extraction HD/progress.json`.

## Controls

Open `Controls…` before starting the game. Choose Mouse & Keyboard or Controller, adjust the bindings and click Save. Each profile keeps its own settings.

| Action | Mouse & Keyboard | Controller |
| --- | --- | --- |
| Jump | Z | A / Cross |
| Fire | X | RT / R2 |
| Pause or resume | P | Menu / Options |
| Advance intro | Space | Y / Triangle |
| Select | Left click | X / Square |

Assigning a button that's already in use swaps the two actions. You can bind the right and middle mouse buttons too. Left click and Esc stay available. Reset defaults affects only the selected profile, and Cancel discards your edits.

On a controller, move the cursor with the left stick or D-pad and hold Select to drag. The game handles one touch at a time. It uses the first compatible extended gamepad macOS detects and falls back to the keyboard profile while disconnected. To switch modes manually, press Esc and choose the other profile before restarting.

## Display and debugging

Turn off Watermark in the launcher to hide the bundled avatar and “recomp by Yuri4Darwin” credit. Both the watermark and FPS counter start enabled.

Open `Debug…` before you play. Click Save to keep your changes or Cancel to discard them.

- `Frame rate limit` starts at 30 FPS. At 60 or 120 FPS, the renderer can draw intermediate positions between updates. Game logic still runs at 30 updates per simulated second. The frame rate you see depends on your Mac and the scene.
- `Show FPS` counts frames submitted to the game window.
- `Generate logs` is off by default. Turn it on before reproducing a bug. Each session gets a local file with timing, memory use and errors. Click `Open logs` to browse `~/Library/Logs/Experimental Recomp of SFHE`.

The game window uses a Metal display layer. To diagnose a display issue, launch the game executable with `SFHE_READBACK=1` to use the previous presentation path. Screenshot capture also uses that path.

## Reporting a bug

Tell me what you clicked right before it broke, what you expected and what actually happened. Even the direction you swiped in the Armory helps. Include the beta version, your macOS version and your Mac's chip. If you have a log, share only the relevant lines after removing usernames, paths and other personal details. Keep full logs, IPAs, saves and compiled builds out of the repository.

## Tests

~~~sh
cargo test --locked --offline
bash check_input.sh
python3 -B air/check_debug.py
~~~

For a full local rebuild after running `bash build.sh`, set `SFHE_IPA` to the absolute path of your IPA outside the repository.

~~~sh
BUILD_ROOT="$(cat target/build-root.txt)" SFHE_IPA="$SFHE_IPA" cargo test --locked --offline -- --include-ignored
~~~
