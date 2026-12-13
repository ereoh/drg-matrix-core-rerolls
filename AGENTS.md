# AGENTS.md

A Windows desktop tool (Python + tkinter) that rerolls unforged Deep Rock Galactic matrix cores by editing the Steam save file while the game is closed. It is not a `.pak` mod: DRG puts you in a sandbox save when local mods are active.

## Layout

| File | Role |
|---|---|
| `reroll_gui.py` | tkinter window: class whitelist, core list (click to tick), wishlist sidebar, reroll button, log. Entry point. |
| `matrix_core_reroll.py` | Logic, no UI: finds the game and save, loads catalogs, `SaveState`, `eligible()`, `plan_rerolls()`, `write_swaps()`. |
| `drg_assets.py` | Read-only parser for the game's UE4.27 pak (v11) and cooked uassets. Builds the cosmetic and overclock catalogs. |
| `Matrix Core Reroll.bat` | Launcher (`pyw` / `pythonw reroll_gui.py`). |

Generated at runtime and git-ignored: `cosmetic_catalog.json`, `overclock_catalog.json`, `reroll_settings.json` (the saved class whitelist and wishlist GUIDs).

## Reroll rules (keep these intact)

A ticked unforged core is swapped for a random core that:
1. is the **same kind** (cosmetic → cosmetic, overclock → overclock);
2. is for a dwarf in the **class whitelist**;
3. for overclocks, is for a **weapon the player owns**: an `ID_*` in `STARTER_WEAPONS` (`drg_assets.py`), or one whose `weapon_guid` is in the save's `OwnedItems`;
4. is **not already owned**, forged or unforged (`OwnedSchematics` ∪ `ForgedSchematics`), and not handed to another core in the same batch.

## Wishlist

`settings['wishlist']` is a list of catalog GUIDs. It is display-only and must never bias `plan_rerolls`. `wish_status()` in `matrix_core_reroll.py` gives each wished core a status (`waiting` / `forged` / `can` / `class` / `weapon`). The GUI emphasizes wished cores with `WISH_BG`/`GOLD` and a ★ in the table, the sidebar and the log. It also asks for confirmation before rerolling a wished core.

## Save-editing invariants

- Only the 16-byte GUIDs inside `OwnedSchematics` change. Never change the file length, and never touch forged cores.
- `write_swaps` checks every old GUID is still at its offset before writing anything. It backs up to `SaveGames/MatrixCoreReroll_Backups/`, then writes a temp file and `os.replace`s it. Keep it all-or-nothing.
- Refuse to write while `FSD-Win64-Shipping.exe` is running. The check happens before the confirm dialog and again right before writing.
- `GuidArray` requires the property name tag to appear exactly twice. If the layout is unexpected, raise and write nothing.

## Working on it

- When testing the GUI, point `mcr.SETTINGS_PATH` at a temp file so the user's `reroll_settings.json` isn't overwritten.
- **Never run anything against the user's real save** (`...\Deep Rock Galactic\FSD\Saved\SaveGames\*_Player.sav`). Copy it to a temp folder and pass `--save <copy>`. Backups are made next to whichever save you pass.
- Use the standard library only, and stay compatible with Python 3.8+. Windows only (Steam install).
- Run it with `python reroll_gui.py [--save PATH] [--game-dir PATH]`.
- There is no test suite. To check logic, import `matrix_core_reroll` and call `load_catalog` → `SaveState` → `plan_rerolls` → `write_swaps` on a save copy, then compare bytes with the original. To check the UI, drive `reroll_gui.App` from a script with `messagebox.askyesno` patched to return `True`.
- When a catalog entry gains or changes fields, bump `CATALOG_VERSION` in `matrix_core_reroll.py` so cached catalogs rebuild.
- Building the catalogs reads the whole pak and takes seconds. The GUI does it on a worker thread and passes results back through `self.jobs` (a queue polled with `after`). Don't touch tk widgets from that thread.
- The Windows console is cp1252, so printing `✔` / `→` from test scripts raises `UnicodeEncodeError`. That is not an app bug.

## Known quirks

- Some victory poses show internal asset names (e.g. `VP_HulkFlex`), and the same name can appear under different dwarves.
- `STARTER_WEAPONS` and `WEAPON_NAMES` in `drg_assets.py` are hard-coded. The game files don't mark starter weapons.
- After user-facing changes, update `README.md` (usage, rules, troubleshooting).
