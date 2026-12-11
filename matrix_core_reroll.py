"""Matrix Core Reroll for Deep Rock Galactic (Steam).

Pick one of your UNFORGED matrix cores, get 3 random cores of the same kind that
you don't own yet, and choose one of them to replace it.

  --kind cosmetic   reroll cosmetic cores (overclocks are never touched)
  --kind overclock  reroll weapon overclock cores (cosmetics are never touched)

The game must be closed. A backup of your save is made before every change.
"""
import argparse
import datetime
import glob
import json
import os
import random
import re
import shutil
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from drg_assets import build_cosmetic_catalog, build_overclock_catalog  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_STEAM = r'C:\Program Files (x86)\Steam'
GAME_EXE = 'FSD-Win64-Shipping.exe'
OFFER_COUNT = 3
BACKUP_FOLDER = 'MatrixCoreReroll_Backups'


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


def find_save(game_dir):
    saves = [p for p in glob.glob(os.path.join(game_dir, 'FSD', 'Saved', 'SaveGames', '*_Player.sav'))
             if re.fullmatch(r'\d+_Player\.sav', os.path.basename(p))]
    return max(saves, key=os.path.getmtime) if saves else None


def game_is_running():
    try:
        out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {GAME_EXE}'],
                             capture_output=True, text=True).stdout
        return GAME_EXE.lower() in out.lower()
    except OSError:
        return False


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


def backup_save(save_path):
    folder = os.path.join(os.path.dirname(save_path), BACKUP_FOLDER)
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    dest = os.path.join(folder, f'{stamp}_{os.path.basename(save_path)}')
    shutil.copy2(save_path, dest)
    return dest


def write_swap(save_path, offset, old_guid, new_guid):
    data = bytearray(open(save_path, 'rb').read())
    if data[offset:offset + 16].hex() != old_guid:
        raise RuntimeError('Save file changed while the tool was running; nothing was written.')
    data[offset:offset + 16] = bytes.fromhex(new_guid)
    tmp = save_path + '.reroll_tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, save_path)


# ---------------------------------------------------------------- colours

def _enable_color():
    if os.environ.get('NO_COLOR'):
        return False
    if not sys.stdout.isatty():
        return bool(os.environ.get('FORCE_COLOR'))
    if os.name == 'nt':  # turn on ANSI escape codes in the Windows console
        try:
            import ctypes
            k = ctypes.windll.kernel32
            h = k.GetStdHandle(-11)
            mode = ctypes.c_uint32()
            if k.GetConsoleMode(h, ctypes.byref(mode)):
                k.SetConsoleMode(h, mode.value | 0x0004)
        except Exception:
            return False
    return True


try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
COLOR = _enable_color()


def c(text, *codes):
    return f"\033[{';'.join(map(str, codes))}m{text}\033[0m" if COLOR and codes else str(text)


BOLD, DIM = 1, 2
ACCENT = 33  # DRG orange-ish
DWARF_COLOR = {'Driller': 93, 'Scout': 94, 'Gunner': 92, 'Engineer': 91}


# ---------------------------------------------------------------- the two kinds of core

class Kind:
    def __init__(self, key, title, noun, builder, col3, col3_text, col4, col4_text, col4_color):
        self.key, self.title, self.noun, self.builder = key, title, noun, builder
        self.col3, self.col3_text = col3, col3_text          # middle column (field, display map)
        self.col4, self.col4_text, self.col4_color = col4, col4_text, col4_color  # last column
        self.catalog_path = os.path.join(HERE, f'{key}_catalog.json')

    def middle(self, core):
        return self.col3_text.get(core[self.col3], core[self.col3])

    def last(self, core):
        v = core[self.col4]
        return c(self.col4_text.get(v, v), *self.col4_color.get(v, ()))


KINDS = {
    'cosmetic': Kind(
        'cosmetic', 'COSMETIC MATRIX CORE REROLL', 'cosmetic core', build_cosmetic_catalog,
        'category', {'WeaponSkin': 'Paint Job', 'VictoryPose': 'Victory Pose'},
        'rarity', {'UnCommon': 'Uncommon'},
        {'Common': (37,), 'UnCommon': (96,), 'Rare': (95, BOLD)}),
    'overclock': Kind(
        'overclock', 'OVERCLOCK MATRIX CORE REROLL', 'overclock core', build_overclock_catalog,
        'weapon', {},
        'type', {},
        {'Clean': (97,), 'Balanced': (96,), 'Unstable': (95, BOLD)}),
}


def load_catalog(kind, pak_path):
    st = os.stat(pak_path)
    key = f'{st.st_size}:{int(st.st_mtime)}'
    if os.path.exists(kind.catalog_path):
        cached = json.load(open(kind.catalog_path, encoding='utf-8'))
        if cached.get('pak') == key:
            return cached['cores']
    print(c(f'  Reading the {kind.noun} list from your game files (only after game updates)...', DIM))
    cores = kind.builder(pak_path)
    if not cores:
        sys.exit(f'Could not find any {kind.noun}s in the game files. The game format may have changed.')
    json.dump({'pak': key, 'cores': cores}, open(kind.catalog_path, 'w', encoding='utf-8'),
              indent=1, ensure_ascii=False)
    return cores


# ---------------------------------------------------------------- UI

def banner(title):
    bar = '═' * (len(title) + 6)
    print(c(f'\n  ╔{bar}╗', ACCENT))
    print(c('  ║', ACCENT) + c(f'   {title}   ', ACCENT, BOLD) + c('║', ACCENT))
    print(c(f'  ╚{bar}╝', ACCENT))


def section(title):
    print('\n' + c(f'  ▌ {title}', ACCENT, BOLD))
    print(c('  ' + '─' * 72, DIM))


def core_table(kind, cores):
    """Print numbered, aligned, colour-coded rows."""
    w = max(len(x['name']) for x in cores)
    w3 = max(len(kind.middle(x)) for x in cores)
    for i, core in enumerate(cores, 1):
        dwarf = core['dwarf']
        print(f"  {c(f'{i:>2}', BOLD)}  {core['name']:<{w}}  "
              f"{c(f'{dwarf:<8}', DWARF_COLOR.get(dwarf, 0), BOLD)}  "
              f"{kind.middle(core):<{w3}}  {kind.last(core)}")


def label(kind, core):
    dwarf = core['dwarf']
    return (f"{c(core['name'], BOLD)} "
            f"({c(dwarf, DWARF_COLOR.get(dwarf, 0), BOLD)} {kind.middle(core)})")


def ok(msg):
    print(c('  ✔ ', 92, BOLD) + msg)


def warn(msg):
    print(c(f'  ! {msg}', 93, BOLD))


def ask(prompt, valid):
    while True:
        a = input(c('  ► ', ACCENT, BOLD) + prompt).strip().lower()
        if a in valid:
            return a
        warn('Please enter one of: ' + ', '.join(sorted(valid, key=lambda v: (len(v), v))))


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--kind', choices=KINDS, default='cosmetic', help='which cores to reroll')
    ap.add_argument('--game-dir', help='Deep Rock Galactic install folder (auto-detected for Steam)')
    ap.add_argument('--save', help='path to your *_Player.sav (auto-detected)')
    ap.add_argument('--same-dwarf', action='store_true',
                    help='only offer replacements for the same dwarf as the core you give up')
    ap.add_argument('--same-weapon', action='store_true',
                    help='(overclocks) only offer replacements for the same weapon')
    ap.add_argument('--list', action='store_true', help='just list your unforged cores and exit')
    args = ap.parse_args()
    kind = KINDS[args.kind]

    game_dir = args.game_dir or find_game_dir()
    if not game_dir:
        sys.exit('Could not find Deep Rock Galactic. Use --game-dir "<install folder>".')
    pak = os.path.join(game_dir, 'FSD', 'Content', 'Paks', 'FSD-WindowsNoEditor.pak')
    save_path = args.save or find_save(game_dir)
    if not save_path or not os.path.exists(save_path):
        sys.exit('Could not find your save file. Use --save "<path to ..._Player.sav>".')

    banner(kind.title)
    catalog = {x['guid']: x for x in load_catalog(kind, pak)}
    print(c(f'  Save: {save_path}', DIM))

    while True:
        data = open(save_path, 'rb').read()
        owned = GuidArray(data, 'OwnedSchematics')
        forged = GuidArray(data, 'ForgedSchematics')
        have = set(owned.guids) | set(forged.guids)
        mine = [(off, g) for off, g in zip(owned.offsets, owned.guids) if g in catalog]

        section(f'Your unforged {kind.noun}s ({len(mine)})')
        if not mine:
            warn(f'You have no unforged {kind.noun}s to reroll.')
            return
        core_table(kind, [catalog[g] for _, g in mine])
        if args.list:
            return

        print()
        pick = ask(f"Which core do you {c('NOT', BOLD)} want? (number, or q to quit): ",
                   {str(i) for i in range(1, len(mine) + 1)} | {'q'})
        if pick == 'q':
            return
        off, old = mine[int(pick) - 1]

        if game_is_running():
            warn('Deep Rock Galactic is running. Close the game completely, then try again.')
            continue

        pool = [x for g, x in catalog.items() if g not in have
                and (not args.same_dwarf or x['dwarf'] == catalog[old]['dwarf'])
                and (not args.same_weapon or x.get('weapon') == catalog[old].get('weapon'))]
        if not pool:
            warn(f'There are no {kind.noun}s left that you do not already have.')
            continue
        offers = random.sample(pool, min(OFFER_COUNT, len(pool)))
        section('Choose a replacement')
        print(f"  Trading in: {label(kind, catalog[old])}\n")
        core_table(kind, offers)
        print()
        choice = ask('Pick a number (or c to cancel, nothing changes): ',
                     {str(i) for i in range(1, len(offers) + 1)} | {'c'})
        if choice == 'c':
            continue
        new = offers[int(choice) - 1]

        if game_is_running():
            warn('Deep Rock Galactic is running. Close it first; nothing was changed.')
            continue
        backup = backup_save(save_path)
        write_swap(save_path, off, old, new['guid'])
        print()
        ok(f"Swapped {label(kind, catalog[old])} {c('→', ACCENT, BOLD)} {label(kind, new)}")
        print(c(f'    Backup: {backup}', DIM))
        print()
        if ask('Reroll another core? (y/n): ', {'y', 'n'}) == 'n':
            print(c('\n  Rock and Stone! ⛏\n', ACCENT, BOLD))
            return


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print('\n  Cancelled. Nothing was changed.')
    except Exception as e:  # show a readable message instead of a traceback
        print(c(f'\n  Error: {e}', 91, BOLD))
        print('  Nothing was changed unless a "Swapped" message was shown above.')
        sys.exit(1)
