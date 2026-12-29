# Changelog

## 1.0.0 BETA “Commando”

This macOS beta includes runtime revisions 7 through 12. The launcher accepts games built with revision 12. Existing saves stay in the same folder.

### Runtime revision 12

- Show a notice for Coming Soon content instead of opening the unavailable external link.
- Keep App Store purchases, restores and leaderboards offline. Local gold purchases and Play still use the original game logic.
- Test the unavailable entries on Metal and verify that the next local purchase equips the weapon.

### Runtime revision 11

- Set a temporary starting balance in Debug. Spending gold still reduces the balance.
- Make Metal texture readback verification opt-in during uploads.
- Add an experimental offscreen Vulkan renderer with an Android ARM64 test build. The game still uses Metal on macOS.

### Runtime revision 10

- Format decimal values in the Upgrades tab without interrupting the armory update.
- Handle string searches in shop item IDs when opening the Shop tab.
- Add regression tests for both crashes.

### Runtime revision 9

- Skip empty enemy slots when taking cover in Ice, Ice Baby.
- Add separate switches for health, ammunition and mission access in Debug.
- Keep assisted progress in memory. Restarting the launcher disables the assists.
- Test the launcher switches, their game settings and save isolation.

### Runtime revision 8

- Handle character data, enemy activation and enemy death checks when spawning waves and fighting from cover.
- Forward bullet impacts to the coin fall animation so pickups can drop without interrupting combat.
- Allow explosive projectiles to finish processing their effects within a larger instruction budget.
- Raise the guest memory limit from 128 MiB to 512 MiB with on-demand allocation. Recompile the game to match the new runtime.
- Add regression tests for enemy properties, memory allocation and individual campaign missions.

### Runtime revision 7

- Restore the Metal drawable size when it drifts from the game resolution. Skip stale frames during a resize.
- Fix Armory crashes when buying or equipping characters and weapons.

## SFHE RECOMP 0.0.2

Beta release by Yuri4Darwin.

### Runtime revision 6

- Fixed a crash when swiping through characters in the Armory. The runtime now resolves dynamically named character stats and formats four-digit and larger prices.
- Gift, Facebook, Twitter and Game Center display an offline notice and return to the menu.
- Fixed disappearing sprites when interpolation crossed a reflection or a half turn.
- Moved window presentation to a Metal layer and reduced redundant state changes between draw calls.

### Runtime revision 5

- Fixed nested character part lookups and arm rotation during Wetwork loading.
- News and Games show an offline notice instead of opening the unsupported iOS web view.
- Frame timing now includes presentation work in the frame interval. Logs show average update, Metal and presentation times in milliseconds.

## 0.0.1 (BETA)

Initial source package by Yuri4Darwin.

- Local ARMv7 to ARM64 static recompilation from a matching user-supplied IPA.
- Rust launcher with Play and Recompile, customizable controls and optional attribution.
- Metal rendering with 30, 60 and 120 FPS limits, frame counter and optional session logs.
- Restored sprite pivots and prevented a persistent muzzle flash during movement.
- Fixed a crash when opening Characters and improved campaign map input handling.
