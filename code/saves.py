"""Backups of your Skylanders, and bringing in the ones you already had in another emulator (.sky, .dump, .dmp or .bin)."""
import datetime, glob, os, threading, zipfile
import hub as h, places, roster, toys

BACKUPS = os.path.join(places.APP_DIR, 'Backups')
REPLACED = os.path.join(BACKUPS, 'Replaced saves')
KEEP = 10


def backup(daily=False):
    """Put every Skylander in one zip. Returns its path."""
    os.makedirs(BACKUPS, exist_ok=True)
    now = datetime.datetime.now()
    path = os.path.join(BACKUPS, now.strftime('Daily %Y-%m-%d.zip' if daily else 'Skylanders %Y-%m-%d %H-%M-%S.zip'))
    with zipfile.ZipFile(path + '.new', 'w', zipfile.ZIP_DEFLATED) as z:
        for top in (h.FIGURES_DIR, h.REAL_DIR):
            for folder, _, names in os.walk(top):
                for n in names:
                    file = os.path.join(folder, n)
                    z.write(file, os.path.relpath(file, places.APP_DIR))
    os.replace(path + '.new', path)
    return path


def daily_backup():
    """Once a day, on its own so the window doesn't wait. Only the daily ones are ever cleaned up."""
    def work():
        try:
            if not os.path.exists(os.path.join(BACKUPS, datetime.datetime.now().strftime('Daily %Y-%m-%d.zip'))):
                backup(daily=True)
                for old in sorted(glob.glob(os.path.join(glob.escape(BACKUPS), 'Daily ????-??-??.zip')))[:-KEEP]:
                    os.remove(old)
        except Exception as e:
            h.log('daily backup: %r' % e)
    threading.Thread(target=work, daemon=True).start()


def _entry(toy_id, variant):
    """The Skylander, vehicle or pack in the lists a file belongs to: the exact edition, or else the closest one."""
    same = [e for g in roster.GAMES for e in roster.entries_for(g.key)
            if toy_id == e.id or (e.kind == 'swap' and toy_id == e.bottom_id)]
    return min(same, key=lambda e: (e.variant != variant, e.variant >> 12 != variant >> 12, e.variant != 0), default=None)


def _make_room(path, serial):
    """The file that's there now moves over: the same toy to the Replaced saves folder, another one gets the next number."""
    if not os.path.exists(path):
        return None
    base = path[:-4]; n = 2
    if open(path, 'rb').read(4) == serial:
        os.makedirs(REPLACED, exist_ok=True)
        os.replace(path, os.path.join(REPLACED, os.path.basename(base) + datetime.datetime.now().strftime(' %Y-%m-%d %H-%M-%S-%f.sky')))
        return None
    while os.path.exists('%s_%d.sky' % (base, n)):
        n += 1
    os.replace(path, '%s_%d.sky' % (base, n))
    return '%s_%d.sky' % (base, n)


def bring_in(files, used):
    """Copy old Skylander files to where EveryLander keeps them. The old files stay as they are.
    used: the files that are on the portal now. Returns (names that came in, [(file name, why not)], any that level up?)."""
    done, failed, levels, fresh = [], [], False, set()
    close = dict(places._cfg().get('imported') or {})        # files of an edition that isn't in the list, and which one they're used for
    used = {os.path.normcase(u) for u in used}
    for file in files:
        label = os.path.basename(file)
        try:
            if os.path.getsize(file) != toys.SIZE:
                raise ValueError("isn't a Skylander file")
            raw = open(file, 'rb').read()
            info = toys.read_figure(raw); toy, variant = info['id'], info['variant']
            if not info['header_ok']:
                raise ValueError("isn't a Skylander file")
            entry = None
            if toy in h._TRAP_IDS or toy in h._CRYSTAL_IDS:
                trap = toy in h._TRAP_IDS
                folder = h.TRAPS_DIR if trap else h.CRYSTALS_DIR
                os.makedirs(folder, exist_ok=True)
                same = next((p for p in glob.glob(os.path.join(glob.escape(folder), '*.sky')) if open(p, 'rb').read(4) == raw[:4]), None)
                path, n = same, 1
                while path is None or (path != same and os.path.exists(path)):
                    path = os.path.join(folder, ('%s trap %d.sky' if trap else '%s Crystal %d.sky') % ((h._TRAP_IDS if trap else h._CRYSTAL_IDS)[toy][0], n))
                    n += 1
                name = os.path.splitext(os.path.basename(path))[0]
            else:
                entry = _entry(toy, variant)
                if not entry:
                    raise ValueError("isn't in EveryLander's lists")
                if entry.kind in ('char', 'swap') and not info.get('valid'):
                    raise ValueError('is damaged')
                half = '' if entry.kind != 'swap' else '_top' if toy == entry.top_id else '_bottom'
                folder = h.PACKS_DIR if entry.kind == 'pack' else h.PROGRESS_DIR
                path = os.path.join(folder, entry.file_key + half + '.sky')
                name = entry.name + half.replace('_', ' ')
            if os.path.normcase(path) in used:
                raise ValueError('is on the portal now, take it off first')
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if path in fresh and open(path, 'rb').read(4) != raw[:4]:   # two of the same in one go: both stay
                n = 2
                while os.path.exists('%s_%d.sky' % (path[:-4], n)):
                    n += 1
                path = '%s_%d.sky' % (path[:-4], n)
            else:
                moved, edition = _make_room(path, raw[:4]), close.pop(os.path.relpath(path, h.FIGURES_DIR), None)
                if moved and edition is not None:
                    close[os.path.relpath(moved, h.FIGURES_DIR)] = edition
            with open(path, 'wb') as f:
                f.write(raw)
            fresh.add(path)
            if entry and entry.variant != variant:
                close[os.path.relpath(path, h.FIGURES_DIR)] = entry.variant
            levels = levels or bool(entry and entry.kind != 'pack')
            done.append(name)
            h.log('imported %s as %s' % (label, os.path.relpath(path, places.APP_DIR)))
        except (OSError, ValueError) as e:
            failed.append((label, str(e) if isinstance(e, ValueError) else "couldn't be copied"))
            h.log('not imported: %s: %s' % (label, e))
    places.save(imported=close)
    return done, failed, levels
