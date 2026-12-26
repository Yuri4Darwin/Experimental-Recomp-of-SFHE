# Experimental Recomp of SFHE

0.0.2 (BETA) · Yuri4Darwin

I started this project to bring *Strike Force Heroes Extraction* back to life on Apple Silicon Macs. If you still have the original iOS game, you can use the launcher to build a Mac app from your copy.

The Rust launcher uses static recompilation. It runs a translator that converts the game's ARMv7 instructions to C, then calls Clang to build an ARM64 library. When you press Play, a compatibility layer handles the calls the game expects from its original runtime, and Metal draws each frame.

## What works so far

I tested character selection, replay after defeat, and saving and reloading the first mission. An automated run finished Wetwork with simulated graphics. I also tested its tutorial and shooting on Metal. Later missions, equipment combinations and long sessions still need testing. Long sessions can exhaust the game's 128 MiB heap. Online services are unavailable. News, Games, Gift, social links and Game Center show an offline notice.

## Before you build

You'll need your own copy of the Extraction HD IPA. This unofficial repository contains the source for the launcher, translator and runtime. It excludes game files, screenshots, compiled game code and saves. The game and its assets belong to their respective owners.

This beta supports one IPA build. Before extracting anything, the launcher checks that the file's SHA-256 digest matches this value.

~~~text
51cafc6522f7972549952270d28481b63dfa83ab3994d7b8807d37d1213840f3
~~~

On an Apple Silicon Mac, install Rust with Cargo, Apple's Command Line Tools with Clang and `llvm-objdump`, and a framework build of Python 3. I tested this release with Python 3.15. Keep the Apple tools installed after building. The game uses them at startup.

## Build and play

Runtime revision 6 requires a matching launcher and game. If the launcher finds only older builds, select your IPA to recompile. Your progress stays in its existing location.

Run these commands from the repository root.

~~~sh
bash build.sh
open "$(cat target/build-root.txt)/Experimental Recomp of SFHE.app"
~~~

The build script prints the launcher's temporary location. The second command opens it. Move the app somewhere permanent before clearing temporary files. It has a local signature and hasn't been notarized.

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

- Frame rate limit defaults to 30 FPS. At 60 or 120 FPS, the renderer can draw intermediate positions between updates. Game logic still runs at 30 updates per simulated second. The frame rate you see depends on your Mac and the scene.
- Show FPS counts frames submitted to the game window.
- Generate logs is off by default. Turn it on before reproducing a bug. Each session gets a local file with timing, memory use and errors. Click `Open logs` to browse `~/Library/Logs/Experimental Recomp of SFHE`.

The game window uses a Metal display layer. To diagnose a display issue, launch the game executable with `SFHE_READBACK=1` to use the previous presentation path. Screenshot capture also uses that path.

## Reporting a bug

Describe how to reproduce the bug and how the result differed from what you expected. Include the beta version, your macOS version and your Mac's chip. If you have a log, share only the relevant lines after removing usernames, paths and other personal details. Keep full logs, IPAs, saves and compiled builds out of the repository.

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
