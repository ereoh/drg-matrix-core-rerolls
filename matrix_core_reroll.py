"""Matrix Core Reroll for Deep Rock Galactic (Steam): save-file and catalog logic.

Rerolls swap the ID of an UNFORGED matrix core for another core of the same kind:
cosmetics stay cosmetics, overclocks stay overclocks. A replacement must
  - be a core you don't already have (forged or unforged),
  - belong to a dwarf class in your whitelist,
  - (overclocks) be for a weapon you own.

The GUI lives in reroll_gui.py. The game must be closed; a backup of the save is
made before every change.
"""
import datetime
import glob
import json
import os
import random
import re
import shutil
import struct
import subprocess

from drg_assets import STARTER_WEAPONS, build_cosmetic_catalog, build_overclock_catalog

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_STEAM = r'C:\Program Files (x86)\Steam'
GAME_EXE = 'FSD-Win64-Shipping.exe'
BACKUP_FOLDER = 'MatrixCoreReroll_Backups'
CATALOG_VERSION = 2  # bump when catalog entries gain fields, to rebuild old caches
DWARVES = ('Driller', 'Engineer', 'Gunner', 'Scout')
SETTINGS_PATH = os.path.join(HERE, 'reroll_settings.json')

KINDS = {  # key: (display name, catalog builder)
    'cosmetic': ('Cosmetic', build_cosmetic_catalog),
    'overclock': ('Overclock', build_overclock_catalog),
}


# ---------------------------------------------------------------- locating files

def find_game_dir():
    libraries = [DEFAULT_STEAM]
    vdf = os.path.join(DEFAULT_STEAM, 'steamapps', 'libraryfolders.vdf')
    if os.path.exists(vdf):
        text = open(vdf, encoding='utf-8', errors='replace').read()
        libraries += [p.replace('\\\\', '\\') for p in re.findall(r'"path"\s+"([^"]+)"', text)]
    for lib in libraries:
        d = os.path.join(lib, 'steamapps', 'common', 'Deep Rock Galactic')
        if os.path.isdir(d):
            return d
    return None


def pak_path(game_dir):
    return os.path.join(game_dir, 'FSD', 'Content', 'Paks', 'FSD-WindowsNoEditor.pak')


def find_save(game_dir):
    saves = [p for p in glob.glob(os.path.join(game_dir, 'FSD', 'Saved', 'SaveGames', '*_Player.sav'))
             if re.fullmatch(r'\d+_Player\.sav', os.path.basename(p))]
    return max(saves, key=os.path.getmtime) if saves else None


def game_is_running():
    try:
        out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {GAME_EXE}'], capture_output=True,
                             text=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
        return GAME_EXE.lower() in out.lower()
    except OSError:
        return False


# ---------------------------------------------------------------- settings

def load_settings():
    try:
        s = json.load(open(SETTINGS_PATH, encoding='utf-8'))
    except (OSError, ValueError):
        s = {}
    classes = [d for d in s.get('classes', DWARVES) if d in DWARVES]
    wishlist = [g for g in s.get('wishlist', []) if isinstance(g, str)]
    return {'classes': classes, 'wishlist': wishlist}


def save_settings(settings):
    with open(SETTINGS_PATH, 'w', encoding='utf-8') as f:
        json.dump(settings, f, indent=1)


# ---------------------------------------------------------------- catalogs

def load_catalog(pak, log=print):
    """Return {guid: core} for every cosmetic and overclock core; each core has a 'kind'."""
    st = os.stat(pak)
    key = f'v{CATALOG_VERSION}:{st.st_size}:{int(st.st_mtime)}'
    catalog = {}
    for kind, (name, builder) in KINDS.items():
        path = os.path.join(HERE, f'{kind}_catalog.json')
        cores = None
        if os.path.exists(path):
            try:
                cached = json.load(open(path, encoding='utf-8'))
                if cached.get('pak') == key:
                    cores = cached['cores']
            except (OSError, ValueError):
                pass
        if cores is None:
            log(f'Reading the {name.lower()} core list from your game files (only after game updates)...')
            cores = builder(pak)
            if not cores:
                raise RuntimeError(f'Could not find any {name.lower()} cores in the game files. '
                                   'The game format may have changed.')
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({'pak': key, 'cores': cores}, f, indent=1, ensure_ascii=False)
        for core in cores:
            catalog[core['guid']] = dict(core, kind=kind)
    return catalog


# ---------------------------------------------------------------- save file

class GuidArray:
    """Locates a TArray<FGuid> property in a GVAS save; offsets of each element."""

    def __init__(self, data, name):
        tag = struct.pack('<i', len(name) + 1) + name.encode() + b'\0'
        if data.count(tag) != 2:  # property tag + inner struct tag
            raise ValueError(f'unexpected save layout for {name}')
        o = data.find(tag) + len(tag)

        def fstr():
            nonlocal o
            n = struct.unpack_from('<i', data, o)[0]
            s = data[o + 4:o + 4 + n - 1].decode('latin1')
            o += 4 + n
            return s
        if fstr() != 'ArrayProperty':
            raise ValueError(f'{name} is not an array')
        o += 8
        if fstr() != 'StructProperty':
            raise ValueError(f'{name} has unexpected element type')
        o += 1
        count = struct.unpack_from('<i', data, o)[0]; o += 4
        if fstr() != name or fstr() != 'StructProperty':
            raise ValueError(f'{name} inner tag mismatch')
        o += 8
        if fstr() != 'Guid':
            raise ValueError(f'{name} is not a Guid array')
        o += 16 + 1
        self.offsets = [o + 16 * k for k in range(count)]
        self.guids = [data[x:x + 16].hex() for x in self.offsets]


class SaveState:
    """What the save says you have, read fresh from disk."""

    def __init__(self, save_path, catalog):
        data = open(save_path, 'rb').read()
        owned = GuidArray(data, 'OwnedSchematics')
        forged = GuidArray(data, 'ForgedSchematics')
        self.forged = set(forged.guids)
        self.have = set(owned.guids) | self.forged
        # unforged cores we know how to reroll: [(offset in save, guid)]
        self.unforged = [(off, g) for off, g in zip(owned.offsets, owned.guids) if g in catalog]
        try:
            self.owned_items = set(GuidArray(data, 'OwnedItems').guids)
        except ValueError:  # no weapons bought yet (or unknown layout): starters only
            self.owned_items = set()

    def owns_weapon(self, core):
        return core.get('weapon_id') in STARTER_WEAPONS or core.get('weapon_guid') in self.owned_items


def eligible(kind, catalog, state, classes):
    """Cores of this kind that a reroll may hand out."""
    return [x for x in catalog.values()
            if x['kind'] == kind and x['guid'] not in state.have and x['dwarf'] in classes
            and (kind != 'overclock' or state.owns_weapon(x))]


WISH_STATUS = {  # status: text shown next to a wishlisted core
    'waiting': '★ at Forge',
    'forged': 'forged',
    'can': 'can roll',
    'class': 'class off',
    'weapon': 'weapon not owned',
}


def wish_status(core, state, classes):
    """Where a wishlisted core stands: one of the WISH_STATUS keys."""
    if core['guid'] in state.forged:
        return 'forged'
    if core['guid'] in state.have:
        return 'waiting'
    if core['dwarf'] not in classes:
        return 'class'
    if core['kind'] == 'overclock' and not state.owns_weapon(core):
        return 'weapon'
    return 'can'


def plan_rerolls(picks, catalog, state, classes, rng=random):
    """For each (offset, guid) picked, choose a distinct random replacement.

    Returns [(offset, old_guid, new_core or None)]; None means nothing was eligible."""
    taken = set()
    plan = []
    for off, old in picks:
        pool = [x for x in eligible(catalog[old]['kind'], catalog, state, classes) if x['guid'] not in taken]
        new = rng.choice(pool) if pool else None
        if new:
            taken.add(new['guid'])
        plan.append((off, old, new))
    return plan


def backup_save(save_path):
    folder = os.path.join(os.path.dirname(save_path), BACKUP_FOLDER)
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    dest = os.path.join(folder, f'{stamp}_{os.path.basename(save_path)}')
    shutil.copy2(save_path, dest)
    return dest


def write_swaps(save_path, swaps):
    """swaps: [(offset, old_guid, new_guid)]. All-or-nothing; backs up first. Returns backup path."""
    data = bytearray(open(save_path, 'rb').read())
    for off, old, _ in swaps:
        if data[off:off + 16].hex() != old:
            raise RuntimeError('Save file changed since it was loaded; nothing was written. Reload and try again.')
    for off, _, new in swaps:
        data[off:off + 16] = bytes.fromhex(new)
    backup = backup_save(save_path)
    tmp = save_path + '.reroll_tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, save_path)
    return backup


if __name__ == '__main__':
    import reroll_gui
    reroll_gui.main()
