"""Skylander toy files (.sky, 1 KB): making maxed-out figures and reading what is on one.

Format notes: github.com/NefariousTechSupport/Runes (Docs/SkylanderFormat.md), Cemu's Skylander.cpp,
and what Skylanders Giants itself wrote back to figures while testing.
"""
import os, struct, hashlib
from Crypto.Cipher import AES

KEY_TEXT = b' Copyright (C) 2010 Activision. All Rights Reserved. '
SIZE = 1024
LEVEL_XP = [0, 1000, 2200, 3800, 6000, 9000, 13000, 18200, 24800, 33000,
            42700, 53900, 66600, 80800, 96500, 115735, 134435, 154635, 176335, 199535]
GIANTS_LEVEL_CAP = 15
XP_2011_MAX, XP_2012_MAX = 33000, 63500          # 96500 together = level 15
GEARBITS_MAX = 33000


def crc16(data, c=0xFFFF):                        # crc16-ccitt/false
    for x in data:
        c ^= x << 8
        for _ in range(8):
            c = (c << 1 ^ 0x1021 if c & 0x8000 else c << 1) & 0xFFFF
    return c


BLOCKS = [0, 1, 2, 4, 5, 6, 8, 9, 10, 12, 13]     # one data area (relative to its header block), lock blocks skipped
AREA_START = (0x08, 0x24)
USED = {b + s for b in BLOCKS for s in AREA_START}


def is_lock_block(i):
    return i % 4 == 3


def _cipher(d, i):
    return AES.new(hashlib.md5(bytes(d[:32]) + bytes([i]) + KEY_TEXT).digest(), AES.MODE_ECB)


def crypt(d, encrypt, blocks=None):
    """Scrambles (encrypt=True) or unscrambles the data blocks the way the game does."""
    o = bytearray(d)
    for i in (blocks if blocks is not None else sorted(USED)):
        c = _cipher(d, i)
        o[i*16:i*16+16] = (c.encrypt if encrypt else c.decrypt)(bytes(d[i*16:i*16+16]))
    return o


def area(d, n):
    return bytearray(b''.join(d[(b + AREA_START[n]) * 16:(b + AREA_START[n] + 1) * 16] for b in BLOCKS))


def put_area(d, n, a, first=0, last=len(BLOCKS)):
    for k in range(first, last):
        b = BLOCKS[k] + AREA_START[n]
        d[b*16:b*16+16] = a[k*16:k*16+16]


def area_checksums(a):
    """(offset, value) of the four check numbers of one data area."""
    s = [(0x0A, crc16(a[0x40:0x70] + bytes(0xE0))), (0x0C, crc16(a[0x10:0x40])), (0x70, crc16(b'\x06\x01' + a[0x72:0xB0]))]
    t = bytearray(a[:0x10])
    for o, v in s[:2]:
        struct.pack_into('<H', t, o, v)
    return s + [(0x0E, crc16(t[:14] + b'\x05\x00'))]


def make_figure(toy_id, variant=0, wow_pow=False, path_bottom=False, game='giants'):
    """A brand-new figure as far as the game allows (level 15 in Giants, 20 from Swap Force on) with every
    upgrade on one path and its soul gem ability (plus its Wow Pow when it has one). It is marked as used in
    Giants (later games read Giants-era figures like any other), so Giants keeps levels 11-15.
    From Swap Force on the other path's upgrades are bought too (SuperChargers lets you switch paths)."""
    later = game != 'giants'
    d = _header(toy_id, variant)
    upgrades = 1 | (int(path_bottom) << 1) | 0b1111 << 2 | 0b111 << 6 | 1 << 9   # on a path, 4 basic, 3 path, soul gem
    flags2 = int(wow_pow) | (0b111 << 1 if later else 0)    # upgrade bits 10-13 live in Flags2 bits 0-3
    # how much each part can hold (as the Runes editor does): Swap Force-era figures stop at 63500 in part 2
    xp2012 = (65535 if variant >> 12 <= 1 else 63500) if later else XP_2012_MAX
    for n, seq in ((0, 2), (1, 1)):
        a = bytearray(0xB0)
        a[0:3] = XP_2011_MAX.to_bytes(3, 'little'); a[9] = seq; a[0x72] = 1
        a[0x10:0x13] = upgrades.to_bytes(3, 'little')
        struct.pack_into('<H', a, 0x73, xp2012)
        struct.pack_into('<H', a, 0x76, flags2)
        if later:
            struct.pack_into('<I', a, 0x78, LEVEL_XP[-1] - XP_2011_MAX - xp2012)    # the rest of the way to level 20
        a[0x16] = 1; a[0x4C:0x4F] = b'\x0c\x09\x1d'      # last used by Giants (its build date); without it levels 11-15 get reset
        for o, v in area_checksums(a):
            struct.pack_into('<H', a, o, v)
        put_area(d, n, a)
    d = crypt(d, True)
    for b in BLOCKS[7:]:                                   # Giants keeps only one copy of the 2012 part: the first stays blank
        d[(b + AREA_START[0])*16:(b + AREA_START[0] + 1)*16] = bytes(16)
    return bytes(d)


def set_path(raw, bottom):
    """The same figure with its upgrades on the top or the bottom path. Only that one setting changes: coins, hat,
    nickname and everything else on it stay. None if it's already on that path (or there's nothing on it yet)."""
    raw = bytes(raw); d = crypt(raw, False); out, done = bytearray(raw), False
    for n in (0, 1):
        a = area(d, n)
        good = dict(area_checksums(a))
        if not any(a[:0x40]) or any(struct.unpack_from('<H', a, o)[0] != good[o] for o in (0x0C, 0x0E)):
            continue                                       # a blank or broken copy: leave it alone
        if bool(a[0x10] & 2) == bool(bottom):
            continue
        a[0x10] ^= 2
        struct.pack_into('<H', a, 0x0C, dict(area_checksums(a))[0x0C])
        struct.pack_into('<H', a, 0x0E, dict(area_checksums(a))[0x0E])
        put_area(d, n, a, last=2)
        blocks = [BLOCKS[k] + AREA_START[n] for k in (0, 1)]
        enc = crypt(d, True, blocks)
        for b in blocks:
            out[b*16:b*16+16] = enc[b*16:b*16+16]
        done = True
    return bytes(out) if done else None


def time_played(raw):
    """How long a figure has been played, as the games count it (to tell which of two saves is the real one)."""
    d = crypt(bytes(raw), False); best = (0, 0)
    for n in (0, 1):
        a = area(d, n)
        if struct.unpack_from('<H', a, 0x0E)[0] == dict(area_checksums(a))[0x0E]:
            best = max(best, (int.from_bytes(a[5:9], 'little'), a[9]))
    return best


def _header(toy_id, variant):
    d = bytearray(SIZE)
    d[0:4] = os.urandom(4); d[4] = d[0] ^ d[1] ^ d[2] ^ d[3]; d[5:8] = b'\x81\x01\x0f'
    for s in range(16):
        d[s*64+0x36:s*64+0x3A] = b'\x0f\x0f\x0f\x69' if s == 0 else b'\x7f\x0f\x08\x69'
    struct.pack_into('<H', d, 0x10, toy_id); struct.pack_into('<H', d, 0x1C, variant)
    struct.pack_into('<H', d, 0x1E, crc16(d[:0x1E]))
    return d


def make_blank(toy_id, variant=0):
    """A toy straight out of the box (what Cemu's own "Create" makes): just its name tag, no data yet.
    Used for traps: the game fills them in when they catch a villain."""
    return bytes(_header(toy_id, variant))


def make_vehicle(toy_id, variant=0):
    """A SuperChargers vehicle with every shield and weapon level bought and the most gearbits it can hold."""
    d = _header(toy_id, variant)
    for n, seq in ((0, 1), (1, 0)):
        a = bytearray(0xB0)
        a[9] = seq; a[0x72] = seq; a[0x16] = 1
        a[0x10:0x13] = (0b11111 | 0b11111 << 5).to_bytes(3, 'little')       # shield 1-5, weapon 1-5
        struct.pack_into('<H', a, 0x78, GEARBITS_MAX)
        for o, v in area_checksums(a):
            struct.pack_into('<H', a, o, v)
        put_area(d, n, a)
    return bytes(crypt(d, True))


def trap_info(raw):
    """What a trap holds: dict(villain=id or 0, evolved=bool, caught=number of different villains)."""
    d = crypt(bytes(raw), False)
    best = None
    for n in (0, 1):
        a = area(d, n)
        if not any(a[:0x40]):
            continue
        t = bytearray(a[:0x10]); ok = struct.unpack_from('<H', a, 0x0E)[0] == crc16(bytes(t[:14]) + b'\x05\x00')
        if ok and (best is None or _newest(a[9], best[9]) == 0):
            best = a
    if best is None:
        return dict(villain=0, evolved=False, caught=0)
    return dict(villain=best[0x10], evolved=bool(best[0x11]), caught=best[1])


def top_up(raw):
    """A figure made for Giants (level 15), raised to level 20 for Swap Force onwards: only the experience in
    its second part changes (and the other path's upgrades get bought). None if there's nothing to do."""
    raw = bytes(raw); d = crypt(raw, False)
    variant = struct.unpack_from('<H', raw, 0x1C)[0]
    x12 = 65535 if variant >> 12 <= 1 else 63500
    x13 = LEVEL_XP[-1] - XP_2011_MAX - x12
    out, done = bytearray(raw), False
    for n in (0, 1):
        a = area(d, n)
        if not any(a[0x72:0xB0]) or struct.unpack_from('<H', a, 0x70)[0] != crc16(b'\x06\x01' + a[0x72:0xB0]):
            continue                                       # a blank or broken copy: leave it alone
        if struct.unpack_from('<H', a, 0x73)[0] + struct.unpack_from('<I', a, 0x78)[0] >= x12 + x13:
            continue
        if int.from_bytes(area(d, 0 if _newest(area(d, 0)[9], area(d, 1)[9]) == 0 else 1)[0:3], 'little') < XP_2011_MAX \
                or struct.unpack_from('<H', a, 0x73)[0] < 63500:
            continue                                       # not a maxed figure (one levelling up on its own): leave it
        struct.pack_into('<H', a, 0x73, x12); struct.pack_into('<I', a, 0x78, x13)
        struct.pack_into('<H', a, 0x76, struct.unpack_from('<H', a, 0x76)[0] | 0b1110)
        struct.pack_into('<H', a, 0x70, crc16(b'\x06\x01' + a[0x72:0xB0]))
        put_area(d, n, a, first=7)
        blocks = [BLOCKS[k] + AREA_START[n] for k in range(7, len(BLOCKS))]
        enc = crypt(d, True, blocks)
        for b in blocks:
            out[b*16:b*16+16] = enc[b*16:b*16+16]
        done = True
    return bytes(out) if done else None


def _long_area(d, n):
    """A whole data area of a trap or Creation Crystal (0x150 bytes: it runs past a Skylander's area)."""
    start = AREA_START[n]
    return bytearray(b''.join(d[(start + k + k // 3) * 16:(start + k + k // 3 + 1) * 16] for k in range(21)))


ALL_DATA_BLOCKS = [i for i in range(8, 64) if not is_lock_block(i)]


def crystal_info(raw):
    """What a Creation Crystal holds: dict(made=bool, name=the Imaginator's name or '', battle_class=1-11 or 0)."""
    d = crypt(bytes(raw), False, ALL_DATA_BLOCKS)
    best = None
    for n in (0, 1):
        a = _long_area(d, n)
        if any(a[:0x40]) and struct.unpack_from('<H', a, 0x0E)[0] == crc16(bytes(a[:14]) + b'\x05\x00'):
            if best is None or _newest(a[9], best[9]) == 0:
                best = a
    if best is None:
        return dict(made=False, name='', battle_class=0)
    try:
        name = bytes(best[0x20:0x40]).decode('utf-16-le').split('\x00')[0].strip()
        name = name if name.isprintable() else ''
    except UnicodeDecodeError:
        name = ''
    bits = int.from_bytes(bytes(best[0x7C:0x7C + 0x45]), 'little')
    cls = (bits >> 0x1D8) & 0x7F
    cls = cls if 1 <= cls <= 11 else 0
    # the game writes a little to a new crystal as soon as it goes on; it holds an Imaginator once it has a Battle Class
    return dict(made=bool(cls), name=name if cls else '', battle_class=cls)


def _newest(seq_a, seq_b):
    """Which of two area copies is newer (sequence numbers wrap at 256)."""
    return 0 if (seq_a - seq_b) & 0xFF < 0x80 else 1


def read_figure(raw):
    """What a figure is: dict with id, variant, serial, xp, level, gold, upgrades, valid."""
    raw = bytes(raw)
    info = {'id': struct.unpack_from('<H', raw, 0x10)[0], 'variant': struct.unpack_from('<H', raw, 0x1C)[0],
            'serial': raw[:4].hex(), 'header_ok': struct.unpack_from('<H', raw, 0x1E)[0] == crc16(raw[:0x1E])}
    if len(raw) < SIZE:
        return info
    d = crypt(raw, False)
    g = lambda a, o: struct.unpack_from('<H', a, o)[0]
    areas = [area(d, 0), area(d, 1)]
    ok = [all(g(a, o) == v for o, v in area_checksums(a) if o != 0x70) for a in areas]
    ok12 = [g(a, 0x70) == crc16(b'\x06\x01' + a[0x72:0xB0]) for a in areas]
    blank = all(raw[i*16:i*16+16] == bytes(16) for i in range(8, 64) if not is_lock_block(i))   # fresh out of the box
    if not any(ok):
        info.update(valid=blank, blank=blank, xp=0, level=1, gold=0, upgrades=0)
        return info
    m = _newest(areas[0][9], areas[1][9]) if all(ok) else ok.index(True)
    a = areas[m]
    xp = int.from_bytes(a[0:3], 'little')
    good12 = [i for i in (0, 1) if ok12[i]]
    if good12:
        k = good12[0] if len(good12) == 1 else _newest(areas[0][0x72], areas[1][0x72])
        b = areas[k]; xp += g(b, 0x73) + struct.unpack_from('<I', b, 0x78)[0]; flags2 = g(b, 0x76)
    else:
        flags2 = 0
    level = 1
    for i, need in enumerate(LEVEL_XP):
        if xp >= need:
            level = i + 1
    info.update(valid=True, blank=False, xp=xp, level=level, gold=g(a, 3),
                upgrades=((flags2 & 0xF) << 10) | (int.from_bytes(a[0x10:0x13], 'little') & 0x3FF))
    return info


def changed_data_blocks(old, new):
    """Blocks a game write changed that are safe to copy onto a real toy (never block 0/1 or lock blocks)."""
    return [i for i in range(8, 64) if not is_lock_block(i) and old[i*16:i*16+16] != new[i*16:i*16+16]]
