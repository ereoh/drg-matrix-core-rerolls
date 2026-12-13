"""Read-only access to DRG game files: UE4.27 pak (v11) + cooked uasset parsing,
used to build the lists of cosmetic and overclock matrix cores straight from the installed game."""
import os
import struct
import zlib

MAGIC = 0x5A6F12E1


class Reader:
    def __init__(self, data, o=0):
        self.d, self.o = data, o

    def u32(self):
        v = struct.unpack_from('<I', self.d, self.o)[0]; self.o += 4; return v

    def i32(self):
        v = struct.unpack_from('<i', self.d, self.o)[0]; self.o += 4; return v

    def u64(self):
        v = struct.unpack_from('<Q', self.d, self.o)[0]; self.o += 8; return v

    def bytes(self, n):
        v = self.d[self.o:self.o + n]; self.o += n; return v

    def fstr(self):
        n = self.i32()
        if n == 0:
            return ''
        if n < 0:
            return self.bytes(-2 * n).decode('utf-16-le').rstrip('\0')
        return self.bytes(n).decode('utf-8', 'replace').rstrip('\0')


class Pak:
    def __init__(self, path):
        self.f = open(path, 'rb')
        size = os.path.getsize(path)
        self.f.seek(size - 512)
        tail = self.f.read()
        i = tail.rfind(struct.pack('<I', MAGIC))
        _, ver, idx_off, idx_size = struct.unpack_from('<IiQQ', tail, i)
        assert ver == 11, ver
        methods = tail[i + 44:]
        self.methods = [None] + [methods[k:k + 32].rstrip(b'\0').decode() for k in range(0, len(methods), 32) if methods[k]]
        self.f.seek(idx_off)
        r = Reader(self.f.read(idx_size))
        self.mount = r.fstr()
        r.u32()  # entry count
        r.u64()  # path hash seed
        if r.u32():
            r.u64(); r.u64(); r.bytes(20)
        assert r.u32(), 'no full directory index'
        fdi_off, fdi_size = r.u64(), r.u64(); r.bytes(20)
        self.encoded = r.bytes(r.u32())
        n_unenc = r.u32()
        assert n_unenc == 0, 'unencoded entries unsupported'
        self.f.seek(fdi_off)
        d = Reader(self.f.read(fdi_size))
        self.files = {}
        for _ in range(d.u32()):
            dirname = d.fstr()
            for _ in range(d.u32()):
                name = d.fstr()
                self.files[(self.mount + dirname + name).replace('../../../', '')] = d.i32()

    def _decode(self, off):
        r = Reader(self.encoded, off)
        v = r.u32()
        bs = v & 0x3f
        block_size = r.u32() if bs == 0x3f else bs << 11
        method = (v >> 23) & 0x3f
        offset = r.u32() if v & (1 << 31) else r.u64()
        usize = r.u32() if v & (1 << 30) else r.u64()
        if method:
            csize = r.u32() if v & (1 << 29) else r.u64()
        else:
            csize = usize
        encrypted = bool(v & (1 << 22))
        assert not encrypted
        nblocks = (v >> 6) & 0xffff
        header = 8 + 8 + 8 + 4 + 20 + (4 + 16 * nblocks if method else 0) + 1 + 4
        blocks = []
        if nblocks:
            if nblocks == 1:
                blocks.append((header, header + csize))
            else:
                start = header
                for _ in range(nblocks):
                    s = r.u32()
                    blocks.append((start, start + s))
                    start += s
        return offset, usize, csize, method, blocks, header

    def read(self, path):
        offset, usize, csize, method, blocks, header = self._decode(self.files[path])
        if not method:
            self.f.seek(offset + header)
            return self.f.read(usize)
        out = bytearray()
        for s, e in blocks:
            self.f.seek(offset + s)
            out += zlib.decompress(self.f.read(e - s))
        return bytes(out)


class StringTableRef:
    """Text that points into a string table asset (table path + key)."""

    def __init__(self, data, o):
        self.data, self.o = data, o

    def resolve(self, pkg):
        r = Reader(self.data, self.o)
        table = pkg.fname(r)
        key = r.fstr()
        return table.split('.')[0], key


class ObjRef(str):
    """Object name that also remembers its raw package index."""
    index = 0


class Package:
    def __init__(self, ua, ex):
        self.ua, self.ex = ua, ex
        r = Reader(ua)
        r.u32()
        assert r.i32() == -7
        r.i32(); r.i32(); r.i32()
        for _ in range(r.i32()):
            r.bytes(20)
        self.header_size = r.i32()
        r.fstr()
        flags = r.u32()
        ncount, noff = r.i32(), r.i32()
        if not flags & 0x80000000:
            r.fstr()  # localization id
        r.i32(); r.i32()  # gatherable text
        ecount, eoff = r.i32(), r.i32()
        icount, ioff = r.i32(), r.i32()
        r.o = noff
        self.names = []
        for _ in range(ncount):
            self.names.append(r.fstr()); r.u32()
        r.o = ioff
        self.imports = []
        for _ in range(icount):
            r.bytes(16)  # class package, class name
            r.i32()      # outer
            self.imports.append(self.fname(r))
        r.o = eoff
        self.exports = []
        for _ in range(ecount):
            start = r.o
            r.i32(); r.i32(); r.i32(); r.i32()
            name = self.fname(r)
            r.u32()
            size, off = r.u64(), r.u64()
            self.exports.append((name, off - self.header_size, size))
            r.o = start + 104

    def fname(self, r):
        i, n = r.i32(), r.i32()
        s = self.names[i]
        return f'{s}_{n - 1}' if n else s

    def ref(self, idx):
        if idx < 0:
            return self.imports[-idx - 1]
        if idx > 0:
            return self.exports[idx - 1][0]
        return None

    def props(self, off):
        """Return {name: (type, value)} for simple property types at export offset."""
        r = Reader(self.ex, off)
        out = {}
        while True:
            n = self.fname(r)
            if n == 'None':
                self.props_end = r.o
                return out
            t = self.fname(r); size = r.i32(); r.i32()
            extra = None
            if t == 'StructProperty':
                extra = self.fname(r); r.bytes(16)
            elif t in ('ByteProperty', 'EnumProperty', 'ArrayProperty', 'SetProperty'):
                extra = self.fname(r)
            elif t == 'MapProperty':
                self.fname(r); self.fname(r)
            elif t == 'BoolProperty':
                extra = r.bytes(1)[0]
            if r.bytes(1)[0]:
                r.bytes(16)
            start = r.o
            val = None
            if t == 'ObjectProperty':
                idx = struct.unpack_from('<i', self.ex, start)[0]
                val = ObjRef(self.ref(idx) or '')
                val.index = idx
            elif t == 'StructProperty' and extra == 'Guid':
                val = self.ex[start:start + 16]
            elif t == 'TextProperty':
                val = self.text(Reader(self.ex, start))
            elif t == 'BoolProperty':
                val = bool(extra)
            out[n] = (t, val)
            r.o = start + size

    @staticmethod
    def text(r):
        r.u32()
        hist = struct.unpack_from('<b', r.d, r.o)[0]; r.o += 1
        if hist == 0:
            r.fstr(); r.fstr()
            return r.fstr()
        if hist == -1:
            return r.fstr() if r.i32() else ''
        if hist == 11:  # string table entry: resolved later via read_string_table
            return StringTableRef(r.d, r.o)
        return None


NAME_PROPS = ('ItemName', 'SkinName')


def build_cosmetic_catalog(pak_path):
    """Return a list of every cosmetic matrix core schematic in the game."""
    pak = Pak(pak_path)
    entries = []
    for path in sorted(pak.files):
        if not path.endswith('.uasset') or not path.startswith('FSD/Content/'):
            continue
        ua = pak.read(path)
        if b'Default__Schematic\0' not in ua or b'SCAT_Vanity' not in ua:
            continue
        pkg = Package(ua, pak.read(path[:-7] + '.uexp'))
        item_name = None
        schematics = []
        for name, off, _ in pkg.exports:
            props = pkg.props(off)
            if 'SaveGameID' in props and 'Category' in props:
                schematics.append(props)
            elif not item_name:
                for k in NAME_PROPS:
                    if props.get(k, (None, None))[1]:
                        item_name = props[k][1]
                        break
        for props in schematics:
            cat = props['Category'][1] or ''
            if not cat.startswith('SCAT_Vanity'):
                continue
            entries.append({
                'guid': props['SaveGameID'][1].hex(),
                'name': item_name or path.rsplit('/', 1)[1][:-7],
                'category': cat.replace('SCAT_Vanity_', ''),
                'dwarf': (props.get('UsedByCharacter', (0, ''))[1] or '').replace('ID', ''),
                'rarity': (props.get('Rarity', (0, ''))[1] or '').split('_')[-1],
            })
    return entries


WEAPON_NAMES = {
    'ID_AssaultRifle': 'Deepcore GK2', 'ID_Autocannon': 'Thunderhead Autocannon',
    'ID_M1000': 'M1000 Classic', 'ID_BurstPistol': 'BRT7 Burst Fire Gun',
    'ID_ChargeBlaster': 'Experimental Plasma Charger', 'ID_CoilGun': 'ArmsKore Coil Gun',
    'ID_CombatShotgun': 'Warthog Auto 210', 'ID_Crossbow': 'Nishanka Boltshark X-80',
    'ID_Cryospray': 'Cryo Cannon', 'ID_DualMPs': 'Zhukov NUK17',
    'ID_FlameThrower': 'CRSPR Flamethrower', 'ID_Gatling': 'Lead Storm Minigun',
    'ID_GooCannon': 'Corrosive Sludge Pump', 'ID_GrenadeLauncher': 'Deepcore 40mm PGL',
    'ID_HeavyParticleCannon': 'Shard Diffractor', 'ID_LineCutter': 'Breach Cutter',
    'ID_LockOnRifle': 'LOK-1 Smart Rifle', 'ID_MicroMissileLauncher': 'Hurricane GRS',
    'ID_MicrowaveGun': 'Colette Wave Cooker', 'ID_Pistol': 'Subata 120',
    'ID_PlasmaCarbine': 'DRAK-25 Plasma Carbine', 'ID_Revolver': 'Bulldog Revolver',
    'ID_SMG': 'Stubby Voltaic SMG', 'ID_SawedOffShotgun': 'Jury-Rigged Boomstick',
}


# Each dwarf's starting primary + secondary: always owned, never listed in the save.
STARTER_WEAPONS = {
    'ID_FlameThrower', 'ID_Pistol',              # Driller
    'ID_CombatShotgun', 'ID_GrenadeLauncher',    # Engineer
    'ID_Gatling', 'ID_Revolver',                 # Gunner
    'ID_AssaultRifle', 'ID_SawedOffShotgun',     # Scout
}


def read_string_table(pak, game_path):
    """Return {key: text} for a /Game/... string table asset."""
    base = 'FSD/Content/' + game_path[len('/Game/'):]
    pkg = Package(pak.read(base + '.uasset'), pak.read(base + '.uexp'))
    pkg.props(pkg.exports[0][1])
    r = Reader(pkg.ex, pkg.props_end)
    r.i32()   # object guid flag
    r.fstr()  # namespace
    table = {}
    for _ in range(r.i32()):
        k = r.fstr()
        table[k] = r.fstr()
    return table


def text_value(pak, pkg, value, cache):
    """Turn a parsed TextProperty value into a plain string."""
    if isinstance(value, StringTableRef):
        table, key = value.resolve(pkg)
        if table not in cache:
            try:
                cache[table] = read_string_table(pak, table)
            except Exception:
                cache[table] = {}
        return cache[table].get(key)
    return value


def build_overclock_catalog(pak_path):
    """Return a list of every weapon overclock schematic in the game."""
    pak = Pak(pak_path)
    by_base = {}
    for path in pak.files:
        if path.endswith('.uasset'):
            by_base.setdefault(path.rsplit('/', 1)[1][:-7], []).append(path)
    entries = []
    tables = {}
    weapon_guids = {}

    def weapon_guid(weapon_id):
        """SaveGameID of the weapon's ID_ asset: what the save lists in OwnedItems."""
        if weapon_id not in weapon_guids:
            weapon_guids[weapon_id] = ''
            for p in by_base.get(weapon_id, []):
                wpkg = Package(pak.read(p), pak.read(p[:-7] + '.uexp'))
                for exp_name, exp_off, _ in wpkg.exports:
                    g = wpkg.props(exp_off).get('SaveGameID', (0, None))[1] if exp_name == weapon_id else None
                    if g:
                        weapon_guids[weapon_id] = g.hex()
        return weapon_guids[weapon_id]

    for path in sorted(pak.files):
        if '/OSB_' not in path or not path.endswith('.uasset'):
            continue
        pkg = Package(pak.read(path), pak.read(path[:-7] + '.uexp'))
        folder = path.rsplit('/', 1)[0]
        props = [pkg.props(off) for _, off, _ in pkg.exports]
        weapon_id = str(next((p['OwningItem'][1] for p in props if 'OwningItem' in p), ''))
        for pr in props:
            if 'SaveGameID' not in pr or 'Item' not in pr:
                continue
            cat = pr.get('Category', (0, ''))[1] or ''
            if not cat.startswith('SCAT_OC_'):
                continue
            item = props[pr['Item'][1].index - 1]
            oc = item.get('Overclock', (0, ''))[1] or ''
            oc_name = oc
            candidates = [p for p in by_base.get(oc, []) if p.startswith(folder)] or by_base.get(oc, [])
            if candidates:
                oc_pkg = Package(pak.read(candidates[0]), pak.read(candidates[0][:-7] + '.uexp'))
                for exp_name, exp_off, _ in oc_pkg.exports:
                    if exp_name == oc:
                        raw = oc_pkg.props(exp_off).get('Name', (0, None))[1]
                        oc_name = text_value(pak, oc_pkg, raw, tables) or oc
                        break
            entries.append({
                'guid': pr['SaveGameID'][1].hex(),
                'name': oc_name,
                'weapon': WEAPON_NAMES.get(weapon_id, weapon_id.replace('ID_', '')),
                'weapon_id': weapon_id,
                'weapon_guid': weapon_guid(weapon_id),
                'dwarf': (pr.get('UsedByCharacter', (0, ''))[1] or '').replace('ID', ''),
                'type': cat.replace('SCAT_OC_', ''),
            })
    return entries
