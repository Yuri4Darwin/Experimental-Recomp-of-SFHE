# Changelog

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
