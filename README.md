# Experimental Recomp of SFHE

**BETA 1.0.0 “Commando”** · Apple Silicon Macs · Yuri4Darwin

I wanted to play *Strike Force Heroes Extraction* on my Mac, so I built a launcher that takes the original iOS game and recompiles it for Apple Silicon.

If you still have your Extraction HD IPA, you can try it on your own Mac. This is an unofficial project, and the game and its artwork belong to their respective owners. You won’t find the IPA, game assets or anyone’s save in this repo.

## Getting into the game

You’ll need an Apple Silicon Mac and Apple’s Command Line Tools. Keep them installed. The game calls `llvm-objdump` through `xcrun` each time it starts.

Open `Experimental Recomp of SFHE` and look at the big button.

- `Play` means the launcher found a game it can run. Click it and you’re in.
- `Recompile` means you’ll need to pick your IPA. The first build takes a little while. Once the launcher finishes compiling and signing the game, the button changes to `Play`.

Press `Esc` to get back to the launcher. If you have a separate game app, keep it beside the launcher. That’s where it looks first.

Commando needs runtime revision 12. If you’ve played an older build and the launcher asks for your IPA again, go ahead and recompile. Your progress lives in a separate file.

| On your Mac | Location |
| --- | --- |
| Save | `~/Library/Application Support/Extraction HD/progress.json` |
| Games built by the launcher | `~/Library/Application Support/Extraction HD/Builds/` |
| Logs, if enabled | `~/Library/Logs/Experimental Recomp of SFHE/` |

### Check your IPA

This beta supports one build of Extraction HD. The launcher checks the file’s SHA-256 before it extracts the game. If it rejects your file, run `shasum -a 256` followed by the path to your IPA in Terminal and compare the result with this one.

~~~text
51cafc6522f7972549952270d28481b63dfa83ab3994d7b8807d37d1213840f3
~~~

## Controls

| In the game | Mouse & Keyboard | Controller |
| --- | --- | --- |
| Jump | Z | A / Cross |
| Fire | X | RT / R2 |
| Pause or resume | P | Menu / Options |
| Advance the intro | Space | Y / Triangle |
| Select | Left click | X / Square |

To scroll through the Armory with a controller, hold the button bound to Select and move the left stick or D-pad. You’re dragging the list just as you would with a finger on the original touchscreen. The game still handles one touch at a time.

In Controller mode, the game uses the first compatible extended gamepad macOS detects. If you unplug it, the keyboard takes over.

You can change bindings in `Controls…` before you start. Each profile remembers its own layout, so resetting one leaves the other alone. Pick a button that’s already taken and the two actions swap places. You can also bind the right and middle mouse buttons. Left click and Esc stay available.

Click `Save` to keep your changes or `Cancel` to leave things as they were.

## A quick way to try out gear

Open `Debug…`, put `5000` in `Starting gold` and click `Save`. Buy a weapon in the Armory. The game equips your new weapon straight away, and you’ll see the price come out of that balance.

**While any assist is active, the game won’t write to your save.** That includes mission progress. The Save button in the Debug panel only applies your settings.

| Assist | What it does |
| --- | --- |
| Starting gold | Sets your balance once at the start of the session. Enter 0 to 99999999 without commas. Leave it blank for your usual balance. |
| Unlock all missions | Gives you 90 stars and temporary ranks on earlier missions. |
| Unlimited ammo | Refills the magazine before each update. |
| Extra health + auto refill | Raises your health limit to at least 100,000 and refills it before each update. |

All four start off. To keep your next run, clear the gold field, switch off the other assists and click `Save` before pressing `Play`. Quitting the launcher resets them all.

## What changed in Commando

The strangest crash I ran into was one slot past the last weapon. Click *Coming Soon!* and the game would quit. It happened at the end of the character list too.

You can now close that notice and carry on shopping. To check the fix, I spent 224,465 gold in a single test session. I went back through the save and found all 32 extra weapons, all 19 extra characters and every one of the 100 upgrade levels.

App Store purchases and restores are still unavailable. You’ll get a notice if you try them, open a leaderboard or follow a news or social link. Close it to return to the game.

### How far I’ve tested it

I checked all 33 weapons on Metal by watching the ammo count drop as each one fired. All 30 campaign missions started in separate runs. I haven’t verified a full campaign in one sitting on Metal yet.

On the three Survival maps and the three Free Run maps, I checked that I could pause, resume and quit. Wetwork’s shooting tutorial also passed on Metal. An automated run finished Wetwork with simulated graphics.

Performance varies quite a bit. One earlier Metal run in Wetwork managed about 12 FPS. The default cap is 30 FPS, and raising it to 60 or 120 lets Metal draw frames between updates when there’s time. Game logic still runs at 30 updates per simulated second.

The FPS counter measures frames submitted to the window. It starts on, as does the optional “recomp by Yuri4Darwin” watermark.

## Building the launcher from source

Along with the Apple tools, you’ll need Rust with Cargo and a framework build of Python 3. I used Python 3.15. Run these commands from the repository root.

~~~sh
bash build.sh
open "$(cat target/build-root.txt)/Experimental Recomp of SFHE.app"
~~~

The launcher opens from a temporary folder. Move it somewhere permanent before you clear that folder. It’s signed locally with an ad hoc signature and hasn’t been notarized.

When you choose an IPA, the launcher translates the original ARMv7 instructions into C. Clang compiles that code into an ARM64 library. A compatibility layer handles calls to the original runtime as you play, and Metal draws directly to the window. The game can allocate up to 512 MiB of guest memory. Long sessions can still hit that limit.

The [changelog](CHANGELOG.md) covers each runtime revision. If you’re working on the code, [Testing Commando](TESTING.md) explains how to run the same checks.

## If you hit a crash

Tell me the last thing you did. If you were in the Armory, even knowing which way you scrolled helps me retrace your steps.

Include the mission, what you expected and what happened instead, along with your Mac’s chip, macOS version and beta version. Logs are off by default. To capture a repeatable problem, turn on `Generate logs` in `Debug…` before your next attempt, then click `Open logs`.

Please share only the relevant lines after removing personal details. Keep full logs, IPAs, saves and compiled games out of the repository.
