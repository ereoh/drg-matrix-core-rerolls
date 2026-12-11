# DRG Matrix Core Rerolls

Reroll your **unforged matrix cores** in *Deep Rock Galactic*. Pick a core you don't want, get **3 random cores you don't own yet**, and choose one to replace it.

There are two rerollers, one per kind of core:

| Launcher | Rerolls | Never touches |
|---|---|---|
| `Reroll Cosmetic Cores.bat` | Cosmetic cores: beards, moustaches, sideburns, headwear, victory poses, paint jobs | Overclocks |
| `Reroll Overclock Cores.bat` | Weapon overclock cores (Clean / Balanced / Unstable) | Cosmetics |

- Only cores still **waiting at the Forge** can be rerolled. Forged items are never changed.
- The 3 offers never include anything you already have, forged or unforged.
- The core list is read from **your installed game**, so cores added in future updates show up automatically.
- Colour-coded terminal output: **Driller** yellow, **Scout** blue, **Gunner** green, **Engineer** red.

```
  ╔══════════════════════════════════╗
  ║   OVERCLOCK MATRIX CORE REROLL   ║
  ╚══════════════════════════════════╝

  ▌ Your unforged overclock cores (3)
  ──────────────────────────────────────────────────────────────
   1  Bullet Hell       Gunner    Lead Storm Minigun     Unstable
   2  Explosive Reload  Driller   Subata 120             Unstable
   3  Jumbo Shells      Scout     Jury-Rigged Boomstick  Unstable

  ► Which core do you NOT want? (number, or q to quit): 1

  ▌ Choose a replacement
  ──────────────────────────────────────────────────────────────
  Trading in: Bullet Hell (Gunner Lead Storm Minigun)

   1  Overdrive Booster   Engineer  Shard Diffractor   Unstable
   2  Executioner         Engineer  LOK-1 Smart Rifle  Unstable
   3  Backfeeding Module  Gunner    ArmsKore Coil Gun  Balanced

  ► Pick a number (or c to cancel, nothing changes): 2

  ✔ Swapped Bullet Hell (Gunner Lead Storm Minigun) → Executioner (Engineer LOK-1 Smart Rifle)
```

> **How it works:** This is not an in-game `.pak` mod. DRG moves you to a separate *sandbox* save whenever a locally installed mod is active, so a pak mod could not change your real cores. Instead, this tool edits your save file while the game is closed. It swaps only the ID of the one core you pick and backs up your save first, every time.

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

On first run, each reroller reads its core list from your game files and caches it (`cosmetic_catalog.json` / `overclock_catalog.json`). This takes a few seconds and repeats automatically after game updates.

## Usage

1. **Close Deep Rock Galactic completely.** The tool checks this and won't change anything while the game is running.
2. Double-click **`Reroll Cosmetic Cores.bat`** or **`Reroll Overclock Cores.bat`**.
3. Your unforged cores of that kind are listed. Type the number of the one you **don't** want and press **Enter**.
4. You get 3 random cores you don't own. Type the number of the one you want, or **c** to cancel with no changes.
5. You'll see a green `✔ Swapped …` line and where the backup was saved. Choose **y** to reroll another core or **n** to finish.
6. Launch the game and visit the **Forge**. The new core is waiting, ready to forge as usual (normal credit and material costs apply).

Each set of 3 offers is random. If you cancel and pick the same core again, you'll get a fresh set.

### Options

To use these, run the script from a terminal in the tool's folder:

```
python matrix_core_reroll.py --kind overclock --same-weapon
```

| Option | What it does |
|---|---|
| `--kind cosmetic` / `--kind overclock` | Which kind of core to reroll (the `.bat` files set this for you) |
| `--same-dwarf` | Only offer cores for the same dwarf as the one you're giving up |
| `--same-weapon` | Overclocks only: only offer overclocks for the same weapon |
| `--list` | Show your unforged cores and exit, with no changes |
| `--save "<path>"` | Use a specific save file instead of the auto-detected one |
| `--game-dir "<path>"` | Use this if DRG is in a Steam library the tool can't find |

You can also pass options to a launcher, e.g. `"Reroll Overclock Cores.bat" --same-weapon`.

## Backups and undoing a change

Before every change, the tool copies your save to:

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
| `'python' is not recognized` | Install Python with "Add python.exe to PATH" ticked. |
| "Deep Rock Galactic is running" | Close the game fully. Check Task Manager for `FSD-Win64-Shipping.exe`. |
| "Could not find Deep Rock Galactic" | Use `--game-dir "D:\SteamLibrary\steamapps\common\Deep Rock Galactic"` (your path). |
| "Could not find your save file" | Use `--save "<path to your ..._Player.sav>"`. |
| "You have no unforged … cores" | You need at least one core of that kind waiting at the Forge. |
| "unexpected save layout" | A game update changed the save format. Nothing was changed; wait for a tool update. |
| Old core is back after launching | Steam Cloud restored the old save. See [Steam Cloud](#steam-cloud). |
| Colours show as garbled codes | Set the environment variable `NO_COLOR=1`, or use Windows Terminal. |

## Files

| File | Purpose |
|---|---|
| `Reroll Cosmetic Cores.bat` | Double-click launcher for cosmetic cores |
| `Reroll Overclock Cores.bat` | Double-click launcher for overclock cores |
| `matrix_core_reroll.py` | The reroll tool: finds your save, lists cores, swaps, and makes backups |
| `drg_assets.py` | Read-only reader for the game's `.pak` that builds the core lists |

## Disclaimer

This tool edits your save file. It changes only the 16-byte ID of the core you replace and makes a backup every time, but **use it at your own risk**. It only affects your own save: other players in your lobby aren't affected and don't need it. Not affiliated with or endorsed by Ghost Ship Games; don't send them crash reports for problems caused by save editing.

Rock and Stone! ⛏
