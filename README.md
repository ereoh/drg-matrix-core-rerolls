# Deep Rock Galactic Matrix Core Rerolls

Reroll your **unforged matrix cores** in *Deep Rock Galactic* from a small window. Tick the cores you don't want, press **Reroll**, and each one becomes a random core you don't own yet.

![The Matrix Core Reroll window: class whitelist, unforged cores with a wishlisted core highlighted, and the wishlist sidebar](screenshot.png)

Rerolls follow these rules:

- **Cores keep their kind.** A cosmetic core becomes another cosmetic core (beard, moustache, sideburns, headwear, victory pose or paint job). An overclock core becomes another overclock core.
- **Class whitelist.** Replacements only come from the dwarves you tick (Driller, Engineer, Gunner, Scout). Your choice is remembered.
- **Only weapons you own.** An overclock is only offered if you own its weapon: the starting weapons, plus any you've bought at the Equipment Terminal.
- **Nothing you already have.** Replacements are never cores you already own, forged or unforged, and two cores rerolled together never get the same replacement.
- Only cores still **waiting at the Forge** can be rerolled. Forged items are never changed.
- The core list is read from **your installed game**, so cores added in future updates show up automatically.

### Wishlist

The sidebar on the right holds your **wishlist**: cores you hope to roll. Type in the search box (name, dwarf or weapon), then double-click a result or press **Add to wishlist**. To remove a core, select it and press **Remove selected** (or Delete). Wishlisted cores are emphasized with a gold highlight and a ★ wherever they show up:

- **In your unforged cores:** the row is starred and highlighted. If you tick one to reroll, you're asked to confirm.
- **In the log:** a reroll that lands on a wishlisted core gets a **★ WISHLIST** badge, and the batch header counts the hits.
- **In the wishlist itself**, each core shows its status: **★ at Forge** (it's waiting for you), **can roll**, **class off** (its dwarf isn't whitelisted), **weapon not owned**, or **forged** (you already have it).

The wishlist only highlights cores. It doesn't change the odds. It's saved in `reroll_settings.json`.

The window lists your unforged cores, colour-coded by dwarf (**Driller** yellow, **Engineer** red, **Gunner** green, **Scout** blue). Click a row to tick or untick it. Above the list, it shows how many replacements your whitelist allows. Rerolled cores stay highlighted in green, and the log at the bottom shows each `old → new` swap and where the backup was saved.

> **How it works:** This is not an in-game `.pak` mod. DRG moves you to a separate *sandbox* save whenever a locally installed mod is active, so a pak mod could not change your real cores. Instead, this tool edits your save file while the game is closed. It swaps only the IDs of the cores you tick, and backs up your save before every reroll.

---

## Requirements

- Windows, with **Deep Rock Galactic on Steam**. Xbox / Microsoft Store / Game Pass saves are not supported.
- **Python 3.8 or newer.** To check, run `python --version` in a terminal.
  If it's missing, install it from [python.org](https://www.python.org/downloads/) and tick **"Add python.exe to PATH"** during setup.

No other packages are needed.

## Installation

1. On this repo's GitHub page, click **Code → Download ZIP** (or `git clone https://github.com/ereoh/drg-matrix-core-rerolls`).
2. Extract the ZIP anywhere, for example `Documents\drg-matrix-core-rerolls`.

That's it. You don't need to put anything in the game folder.

On first run, the tool reads its core lists from your game files and caches them (`cosmetic_catalog.json` / `overclock_catalog.json`). This takes a few seconds and repeats automatically after game updates. Your class whitelist and wishlist are saved in `reroll_settings.json`.

## Usage

1. **Close Deep Rock Galactic completely.** The tool checks this and won't change anything while the game is running.
2. Double-click **`Matrix Core Reroll.bat`**.
3. Under **Class whitelist**, tick the dwarves whose cores you want to be able to get.
4. Click the unforged cores you want to reroll (☑). Use **Show** to list only cosmetic or only overclock cores, and **Select all** / **Clear** to tick or untick every row shown.
5. Press **Reroll selected** and confirm. Each ticked core is replaced by a random eligible core of the same kind.
6. Launch the game and visit the **Forge**. The new cores are waiting, ready to forge as usual (normal credit and material costs apply).

If a ticked core has no eligible replacement left (for example, you own every overclock for your whitelisted weapons), it is kept, and the log says so.

### Options

To use these, run the tool from a terminal in its folder:

```
python reroll_gui.py --game-dir "D:\SteamLibrary\steamapps\common\Deep Rock Galactic"
```

| Option | What it does |
|---|---|
| `--save "<path>"` | Use a specific save file instead of the auto-detected one |
| `--game-dir "<path>"` | Use this if DRG is in a Steam library the tool can't find |

You can also pass these to the launcher, e.g. `"Matrix Core Reroll.bat" --save "<path>"`.

## Backups and undoing a change

Before every reroll, the tool copies your save to:

```
...\Steam\steamapps\common\Deep Rock Galactic\FSD\Saved\SaveGames\MatrixCoreReroll_Backups\
```

Each backup is named with the date and time, e.g. `20261211_000117_7656119..._Player.sav`.

**To undo:** close the game, copy the backup you want into the `SaveGames` folder, and rename it to the original name (`<your Steam ID>_Player.sav`), replacing the current file.

For extra safety before your first use, also use the game's own save backup / clone feature.

## Steam Cloud

Your save is synced by Steam Cloud. Run the tool only with the game closed and Steam finished syncing. If Steam shows a **Cloud Sync Conflict** on your next launch, choose the **local** files (the newest ones on this PC), or Steam may restore the old core.

## Troubleshooting

| Problem | Fix |
|---|---|
| Nothing happens when you double-click the launcher | Install Python with "Add python.exe to PATH" ticked, and keep "tcl/tk and IDLE" ticked (it is by default). Or run `python reroll_gui.py` in a terminal to see the error. |
| "Deep Rock Galactic is running" | Close the game fully. Check Task Manager for `FSD-Win64-Shipping.exe`. |
| "Could not find Deep Rock Galactic" | Use `--game-dir "D:\SteamLibrary\steamapps\common\Deep Rock Galactic"` (your path). |
| "Could not find your save file" | Use `--save "<path to your ..._Player.sav>"`. |
| The list is empty | You need at least one core waiting at the Forge. |
| "Reroll selected" is greyed out | Tick at least one core and at least one class. |
| Few or no overclocks offered | Overclocks are only offered for weapons you own. Buy more weapons, or whitelist more classes. |
| "unexpected save layout" | A game update changed the save format. Nothing was changed; wait for a tool update. |
| Old core is back after launching | Steam Cloud restored the old save. See [Steam Cloud](#steam-cloud). |

## Files

| File | Purpose |
|---|---|
| `Matrix Core Reroll.bat` | Double-click launcher |
| `reroll_gui.py` | The window: core list, class whitelist, wishlist sidebar, reroll button and log |
| `matrix_core_reroll.py` | Reroll logic: finds your save, works out eligible cores, swaps them, and makes backups |
| `drg_assets.py` | Read-only reader for the game's `.pak` that builds the core lists |

## Disclaimer

This tool edits your save file. It changes only the 16-byte IDs of the cores you replace and makes a backup every time, but **use it at your own risk**. It only affects your own save: other players in your lobby aren't affected and don't need it. Not affiliated with or endorsed by Ghost Ship Games; don't send them crash reports for problems caused by save editing.

Rock and Stone! ⛏
