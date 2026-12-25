"""The brain of the app: which Skylander is on which player's portal (and which trap or vehicle is on the
small portal), kept in step with Cemu's pretend portal and with a real portal.

How players work: the first Skylander placed is Player 1, the next is Player 2; when one is lifted off,
the next one placed takes that player's place. The app loads figures into Cemu in exactly that order,
so its two portals match what the game does. A Swap Force swapper is two toys (a top and a bottom half)
that make one player together.

Real toys go through the app: it reads them from the real portal, gives Cemu a copy, and copies anything
the game saves back onto the toy, like a real console would.
"""
import os, time, threading, queue, datetime, xml.etree.ElementTree as ET
import toys, roster, places
from real_portal import GIANTS_BLOCKS
from cemu_ctl import Cemu, ROWS, MemPortal, PRESENT

APP_DIR = places.APP_DIR
FIGURES_DIR = os.path.join(APP_DIR, 'Figures')                   # Skylanders added from the list (they keep their progress)
TRAPS_DIR = os.path.join(FIGURES_DIR, 'Traps')
CRYSTALS_DIR = os.path.join(FIGURES_DIR, 'Creation Crystals')
PACKS_DIR = os.path.join(FIGURES_DIR, 'DLC packs')               # adventure packs, magic items, trophies...   # Imaginators: crystals made in the app
PROGRESS_DIR = os.path.join(FIGURES_DIR, 'Individual progression')   # Skylanders that start from scratch and level up                    # traps made in the app (and the villains in them)
REAL_DIR = os.path.join(APP_DIR, 'Real toys')                    # working copies of real toys while they're on the portal
BACKUP_DIR = os.path.join(APP_DIR, 'Real toy backups')           # a copy of each real toy the first time the app sees it
GIANTS_TITLE = '0005000010116000'
LOG = os.path.join(APP_DIR, 'everylander.log')


SAVE_WAIT = 1.6                  # seconds the game gets to save a Skylander that's about to come off
QUICK_SAVES = ('ssa', 'giants', 'sf', 'tt', 'sc', 'si')    # the games whose 30 seconds between saves can be made shorter


def log(msg):
    """Everything the app does with real toys, for when something needs explaining."""
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 2_000_000:
            os.replace(LOG, LOG + '.old')
        with open(LOG, 'a', encoding='utf8') as f:
            f.write('%s  %s\n' % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S.%f')[:-3], msg))
    except OSError:
        pass




# ---- traps ---------------------------------------------------------------------------------------------
_TRAP_IDS = {tid: (el, var) for el, tid, var in roster.TRAPS}


def make_trap(element):
    """A new, empty trap of an element. Returns its file."""
    os.makedirs(TRAPS_DIR, exist_ok=True)
    tid, var = next((t, v) for el, t, v in roster.TRAPS if el == element)
    n = 1
    while os.path.exists(os.path.join(TRAPS_DIR, '%s trap %d.sky' % (element, n))):
        n += 1
    path = os.path.join(TRAPS_DIR, '%s trap %d.sky' % (element, n))
    with open(path, 'wb') as f:
        f.write(toys.make_blank(tid, var))
    return path


_trap_cache = {}


def trap_details(path):
    """dict(path, name, element, villain, villain_name) for a trap file, or None."""
    try:
        m = os.path.getmtime(path)
    except OSError:
        return None
    hit = _trap_cache.get(path)
    if hit and hit[0] == m:
        return hit[1]
    try:
        raw = open(path, 'rb').read()
    except OSError:
        return None
    tid = int.from_bytes(raw[0x10:0x12], 'little')
    if tid not in _TRAP_IDS:
        return None
    element = _TRAP_IDS[tid][0]
    info = toys.trap_info(raw)
    v = info['villain']
    d = dict(path=path, name=os.path.splitext(os.path.basename(path))[0].replace(' trap ', ' Trap '), element=element,
             id=tid, variant=int.from_bytes(raw[0x1C:0x1E], 'little'), villain=v,
             villain_name=(('Evolved ' if info['evolved'] else '') + roster.villain_name(v)) if v else '')
    _trap_cache[path] = (m, d)
    return d


def list_traps():
    try:
        names = sorted(os.listdir(TRAPS_DIR), key=lambda n: os.path.getctime(os.path.join(TRAPS_DIR, n)))
    except OSError:
        return []
    return [t for t in (trap_details(os.path.join(TRAPS_DIR, n)) for n in names if n.endswith('.sky')) if t]


# ---- Creation Crystals (Imaginators) ---------------------------------------------------------------------
_CRYSTAL_IDS = {tid: (el, var) for el, tid, var in roster.CRYSTALS}


def default_crystal_name(element):
    n = 1
    while os.path.exists(os.path.join(CRYSTALS_DIR, '%s Crystal %d.sky' % (element, n))):
        n += 1
    return '%s Crystal %d' % (element, n)


def _crystal_path(name, skip=None):
    """Where a crystal called `name` is kept (its file is named after it): a free, valid file name."""
    look_alike = {':': '\ua789', '"': '\uff02', '/': '\u2215', '\\': '\uff3c', '*': '\uff0a', '?': '\uff1f',
                  '<': '\uff1c', '>': '\uff1e', '|': '\uff5c'}    # Windows won't have these in a file name
    clean = ''.join(look_alike.get(ch, ch) for ch in name).strip(' .') or 'Crystal'
    path, n = os.path.join(CRYSTALS_DIR, clean + '.sky'), 2
    while os.path.exists(path) and os.path.normcase(path) != os.path.normcase(skip or ''):
        path = os.path.join(CRYSTALS_DIR, '%s (%d).sky' % (clean, n)); n += 1
    return path


def rename_crystal(path, name):
    """Give a crystal a new name (renames its file). Returns the new file."""
    new = _crystal_path(name, skip=path)
    if os.path.normcase(new) != os.path.normcase(path):
        os.replace(path, new)
    return new


def make_crystal(element, name=None):
    """A new, empty Creation Crystal: the game's Creator makes an Imaginator in it the first time it goes on."""
    os.makedirs(CRYSTALS_DIR, exist_ok=True)
    tid, var = next((t, v) for el, t, v in roster.CRYSTALS if el == element)
    path = _crystal_path(name or default_crystal_name(element))
    with open(path, 'wb') as f:
        f.write(toys.make_blank(tid, var))
    return path


def crystal_details(path):
    """dict(path, name, element, id, variant, made, imaginator, battle_class) for a crystal file, or None."""
    try:
        raw = open(path, 'rb').read()
    except OSError:
        return None
    tid = int.from_bytes(raw[0x10:0x12], 'little')
    if tid not in _CRYSTAL_IDS:
        return None
    info = toys.crystal_info(raw)
    cls = roster.CLASSES[info['battle_class'] - 1] if info['battle_class'] else ''
    element = _CRYSTAL_IDS[tid][0]
    # an Imaginator nobody named is called by its element and class in the game ("Fire Smasher")
    who = info['name'] or ('%s %s' % (element, cls) if info['made'] else '')
    return dict(path=path, name=os.path.splitext(os.path.basename(path))[0].replace(' crystal ', ' Crystal '),
                element=element, id=tid, variant=int.from_bytes(raw[0x1C:0x1E], 'little'),
                made=info['made'], imaginator=who, battle_class=cls)


def list_crystals():
    try:
        names = sorted(os.listdir(CRYSTALS_DIR), key=lambda n: os.path.getctime(os.path.join(CRYSTALS_DIR, n)))
    except OSError:
        return []
    return [c for c in (crystal_details(os.path.join(CRYSTALS_DIR, n)) for n in names if n.endswith('.sky')) if c]


def _area_summary(raw):
    try:
        d = toys.crypt(raw, False); a0, a1 = toys.area(d, 0), toys.area(d, 1)
        return 'gold %d/%d, saves %d/%d, part 2 saves %d/%d' % (int.from_bytes(a0[3:5], 'little'), int.from_bytes(a1[3:5], 'little'),
                                                                a0[9], a1[9], a0[0x72], a1[0x72])
    except Exception as e:
        return '(%s)' % e


def _same_giants_data(a, b):
    return all(a[k*16:k*16+16] == b[k*16:k*16+16] for k in GIANTS_BLOCKS)


def _plain_name(name):
    return name.replace(' (Top)', '').replace(' (Bottom)', '')


class Figure:
    def __init__(self, kind, name, toy_id, variant, file=None, entry=None):
        self.kind = kind                    # 'added' (from the list), 'real' (a real toy), 'cemu' (loaded by hand in Cemu)
        self.name, self.id, self.variant, self.file, self.entry = name, toy_id, variant, file, entry
        self.element = entry.element if entry else roster.element_of(toy_id)
        self.level = None
        self.row = None                     # Cemu slot (memory) or row (Cemu's window) it is loaded in
        self.mem = False                    # True: put straight into Cemu's memory, no window involved
        self.last_mem = None                # what Cemu's memory held last time we looked
        self.serial = None
        self.slot = None                    # real portal slot
        self.on_toy = None                  # real toys: what is on the toy right now (confirmed)
        self.batches = []                   # real toys: block writes sent to the portal, waiting for an answer
        self.mtime = None
        self.next_write = 0                 # real toys: not written again before this time
        self.state = 'loading'              # loading | on | waiting | error
        self.note = ''
        self.is_character = roster.is_character(toy_id)
        self.small = roster.small_kind(toy_id)      # 'trap' / 'vehicle': goes on the small portal
        swapper, self.half = roster.half_of(toy_id)   # Swap Force: 'top' or 'bottom'
        self.partner = None                 # Swap Force: the other half, loaded alongside this one
        self.top_entry = self.bottom_entry = None
        if self.half:
            setattr(self, self.half + '_entry', swapper)
            self.entry = self.entry or swapper
            self.element = self.element or (swapper.element if swapper else None)
        self.villain = None                 # traps: what is in it
        self.crystal = roster.is_crystal(toy_id)    # Imaginators: a Creation Crystal (and its Imaginator)
        self.imaginator = None

    def refresh_level(self):
        try:
            raw = open(self.file, 'rb').read()
        except OSError:
            return
        if self.crystal:
            c = toys.crystal_info(raw)
            cls = roster.CLASSES[c['battle_class'] - 1] if c['battle_class'] else ''
            self.imaginator = dict(c, battle_class=cls, name=c['name'] or ('%s %s' % (self.element, cls) if c['made'] else ''))
            return
        if self.small == 'trap':
            d = trap_details(self.file) if self.file.startswith(TRAPS_DIR) else None
            info = toys.trap_info(raw)
            self.villain = dict(id=info['villain'], name=d['villain_name'] if d else roster.villain_name(info['villain']))
            return
        info = toys.read_figure(raw)
        if info.get('valid') and not self.small:
            self.level = info['level']

    def pair(self, other):
        """Join two halves of a swapper into one player (this one stays the player's figure)."""
        self.partner = other
        top, bottom = (self, other) if self.half == 'top' else (other, self)
        self.top_entry, self.bottom_entry = top.top_entry, bottom.bottom_entry
        if self.top_entry and self.bottom_entry:
            self.name = roster.swap_name(self.top_entry, self.bottom_entry)
            self.element = self.top_entry.element

    def unpair(self):
        self.partner = None
        if self.half == 'top':
            self.bottom_entry = None
        else:
            self.top_entry = None
        e = self.top_entry or self.bottom_entry
        self.name = e.name if e else _plain_name(self.name)


class Hub:
    def __init__(self, real_portal_factory=None):
        for d in (FIGURES_DIR, TRAPS_DIR, REAL_DIR, BACKUP_DIR):
            os.makedirs(d, exist_ok=True)
        self._join_path_saves()
        self.cemu = Cemu()
        self.memp = MemPortal()
        self.mem_pid = None
        self._serial_files = None
        self.lock = threading.RLock()
        self.players = [None, None]
        self.small = {'trap': None, 'vehicle': None}   # what is on the small portal (Trap Team / SuperChargers)
        self.running = None                 # the game Cemu is running: 'giants', 'sf', 'tt', 'sc' or None
        self.fast_saves = False             # the game saves right away instead of every 30 seconds
        self._fast_told = None
        self.items = []                     # magic items / adventure packs on the real portal
        self.waiting = []                   # real Skylanders placed while both players already had one
        self.unreadable = []
        self._partial_backups = {}
        self._want_full = set()             # real traps: wait for the whole toy (their villains go past the quick read)
        self.jobs = queue.Queue()
        self.portal_events = queue.Queue()
        self.messages = []                  # (time, text) shown in the app
        self.imported = False               # old saves were just brought in
        self.settled = True                 # False until last time's Skylanders are back on
        self.cemu_state = 'off'             # off | running | game
        self.normal_build = False           # True when the normal Cemu.exe runs instead of 'Cemu (Portal App).exe'
        self.portal_connected = False
        self.portal_enabled_in_cemu = None
        self.real = (real_portal_factory or self._make_real_portal)(self.portal_events)
        self.real_allowed = True
        self.worker = threading.Thread(target=self._run, daemon=True)

    @staticmethod
    def _make_real_portal(events):
        from real_portal import RealPortal
        return RealPortal(events)

    def start(self):
        self.real.start(); self.worker.start()

    # ---- what the window asks for (any thread) --------------------------------------------------
    # maxed: True for Fully Maxed figures, False for Individual Progression (fresh figures that keep their progress)
    def add(self, entry, player, game='giants', maxed=True, bottom_path=False):
        self.jobs.put(('add', entry, player, game, maxed, bottom_path))

    def add_swap(self, top, bottom, player, game, maxed=True, paths=(False, False)):
        self.jobs.put(('add_swap', top, bottom, player, game, maxed, paths))

    def add_item(self, entry):
        """A DLC pack or magic item: it goes on the portal next to the players."""
        self.jobs.put(('add_item', entry))

    def remove_item(self, fig):
        self.jobs.put(('remove_item', fig))

    def add_crystal(self, path, player):
        self.jobs.put(('add_crystal', path, player))

    def add_small(self, thing, game, maxed=True):
        """thing: a vehicle's list entry, or a trap's file."""
        self.jobs.put(('add_small', thing, game, maxed))

    def remove(self, player):
        self.jobs.put(('remove', player))

    def remove_small(self, kind):
        self.jobs.put(('remove_small', kind))

    def start_game(self, game='giants', fullscreen=False):
        self.jobs.put(('start_game', game, fullscreen))

    def import_saves(self, files):
        self.jobs.put(('import_saves', files))

    def put_back(self, kept):
        self.settled = False
        self.jobs.put(('put_back', kept))

    def take_all_off(self):
        self.jobs.put(('take_all_off',))

    def say(self, text):
        with self.lock:
            self.messages.append((time.time(), text))
            self.messages = self.messages[-6:]

    def snapshot(self):
        with self.lock:
            return dict(players=list(self.players), small=dict(self.small), running=self.running, items=list(self.items), waiting=list(self.waiting),
                        unreadable=list(self.unreadable), cemu=self.cemu_state, portal=self.portal_connected,
                        normal_build=self.normal_build,
                        emulated_on=self.portal_enabled_in_cemu, messages=list(self.messages))

    def _figs(self):
        """Everything of ours on Cemu's portal: players, their other halves, the small portal and items."""
        with self.lock:
            out = []
            for p in self.players:
                if p:
                    out.append(p)
                    if p.partner:
                        out.append(p.partner)
            out += [f for f in self.small.values() if f]
            return out + list(self.items)

    def _drop(self, fig):
        """Forget a figure wherever it is (its other half goes with it when it was added from the list)."""
        with self.lock:
            for i, p in enumerate(self.players):
                if p is fig:
                    self.players[i] = None
                elif p and p.partner is fig:
                    p.unpair()
            for k, f in self.small.items():
                if f is fig:
                    self.small[k] = None
            self.items = [f for f in self.items if f is not fig]
            self.waiting = [f for f in self.waiting if f is not fig]

    # ---- the worker thread: everything that touches Cemu or the real portal ----------------------
    def _run(self):
        last_check = 0
        while True:
            try:
                job = self.jobs.get(timeout=0.15)
            except queue.Empty:
                job = None
            try:
                if job:
                    getattr(self, '_job_' + job[0])(*job[1:])
                while True:
                    try:
                        ev = self.portal_events.get_nowait()
                    except queue.Empty:
                        break
                    getattr(self, '_ev_' + ev[0])(*ev[1:])
                self._sync_real_toys()
                if time.time() - last_check > 1.0:
                    last_check = time.time()
                    self._check_cemu()
            except Exception as e:              # keep the app alive whatever happens
                self.say('Something went wrong: %s' % e)

    # adding / removing from the list -----------------------------------------------------------------
    @staticmethod
    def _join_path_saves():
        """The bottom path used to have its own save. Now there's one for both: the one that was played the longest.
        The other isn't thrown away, it goes in the "Old path saves" folder."""
        for name in os.listdir(FIGURES_DIR):
            if '_bottom_path' not in name or not name.endswith('.sky'):
                continue
            other = os.path.join(FIGURES_DIR, name); main = os.path.join(FIGURES_DIR, name.replace('_bottom_path', ''))
            try:
                if not os.path.exists(main):
                    os.rename(other, main)
                    continue
                a, b = open(main, 'rb').read(), open(other, 'rb').read()
                keep_other = a[0x10:0x1E] == b[0x10:0x1E] and toys.time_played(b) > toys.time_played(a)
                old = os.path.join(FIGURES_DIR, 'Old path saves'); os.makedirs(old, exist_ok=True)
                stamp = datetime.datetime.now().strftime(' %Y-%m-%d %H-%M-%S.sky')
                if keep_other:
                    os.rename(main, os.path.join(old, name.replace('_bottom_path', '_top_path')[:-4] + stamp))
                    os.rename(other, main)
                else:
                    os.rename(other, os.path.join(old, name[:-4] + stamp))
                log('one save for both paths: %s (kept the %s one)' % (os.path.basename(main), 'bottom' if keep_other else 'top'))
            except OSError as e:
                log("couldn't join the saves of %s: %s" % (name, e))

    def _figure_file(self, key, toy_id, variant, make, maxed=True):
        """The figure file for a list entry, made on first use. Two of the same at once get their own files,
        and a file that holds a different toy (another edition of the character) is never reused."""
        others = {os.path.normcase(f.file) for f in self._figs() if f.file}
        folder = FIGURES_DIR if maxed else PROGRESS_DIR
        if not maxed:                                  # a brand-new toy, straight out of the box: the game sets it up
            make = lambda: toys.make_blank(toy_id, variant)
        os.makedirs(folder, exist_ok=True)
        n = 1
        while True:
            path = os.path.join(folder, key + ('_%d' % n if n > 1 else '') + '.sky'); n += 1
            if os.path.normcase(path) in others:
                continue
            if not os.path.exists(path):
                with open(path, 'wb') as f:
                    f.write(make())
                return path
            head = open(path, 'rb').read(0x20)
            edition = (places._cfg().get('imported') or {}).get(os.path.relpath(path, FIGURES_DIR), int.from_bytes(head[0x1C:0x1E], 'little'))
            if int.from_bytes(head[0x10:0x12], 'little') == toy_id and edition == variant:
                return path

    @staticmethod
    def _maker_game(entry):
        """Spyro's Adventure and Giants characters are made exactly as Giants likes them (and raised to level 20
        when a later game runs); later characters are made for the later games straight away."""
        return entry.game if entry.game in ('sf', 'tt', 'sc', 'si') else 'giants'

    def _seat(self, player, name):
        """Which player a new Skylander really becomes (the game always fills Player 1 first)."""
        with self.lock:
            if self.players[player] is not None:
                self.say('Player %d already has a Skylander.' % (player + 1))
                return None
            if player == 1 and self.players[0] is None:
                self.say('Player 1 always gets the first Skylander, so %s went to Player 1.' % name)
                return 0
            return player

    def _job_add(self, entry, player, game='giants', maxed=True, bottom_path=False):
        player = self._seat(player, entry.name)
        if player is None:
            return
        bottom = maxed and bottom_path                 # Fully Maxed: its upgrades on the top or the bottom path
        path = self._figure_file(entry.file_key, entry.id, entry.variant,
                                 lambda: toys.make_figure(entry.id, entry.variant, wow_pow=entry.wow_pow, path_bottom=bottom,
                                                          game=self._maker_game(entry)), maxed)
        if maxed:
            self._put_on_path(path, bottom)
        fig = Figure('added', entry.name, entry.id, entry.variant, path, entry)
        fig.bottom_path = bottom
        fig.refresh_level()
        with self.lock:
            self.players[player] = fig
        self._load(fig)

    @staticmethod
    def _put_on_path(path, bottom):
        """One save for both paths: only the path itself is switched."""
        new = toys.set_path(open(path, 'rb').read(), bottom)
        if new:
            with open(path, 'wb') as f:
                f.write(new)

    def _job_add_swap(self, top, bottom, player, game, maxed=True, paths=(False, False)):
        """paths: Fully Maxed, is the top half on its bottom path, and is the bottom half?"""
        bottom = bottom or top
        name = roster.swap_name(top, bottom)
        player = self._seat(player, name)
        if player is None:
            return
        tv, bv = top.top_variant, bottom.bottom_variant
        tpath = self._figure_file(top.file_key + '_top', top.top_id, tv, lambda: toys.make_figure(top.top_id, tv, path_bottom=maxed and paths[0], game='sf'), maxed)
        bpath = self._figure_file(bottom.file_key + '_bottom', bottom.bottom_id, bv, lambda: toys.make_figure(bottom.bottom_id, bv, path_bottom=maxed and paths[1], game='sf'), maxed)
        if maxed:
            self._put_on_path(tpath, paths[0]); self._put_on_path(bpath, paths[1])
        fig = Figure('added', name, top.top_id, tv, tpath, top)
        part = Figure('added', name, bottom.bottom_id, bv, bpath, bottom)
        fig.pair(part)
        fig.refresh_level(); part.refresh_level()
        with self.lock:
            self.players[player] = fig
        self._load(fig); self._load(part)

    def _job_add_item(self, entry):
        os.makedirs(PACKS_DIR, exist_ok=True)
        path = os.path.join(PACKS_DIR, entry.file_key + '.sky')   # one each: like the real toy, it keeps what the game saves
        with self.lock:
            if any(f.file and os.path.normcase(f.file) == os.path.normcase(path) for f in self.items):
                return self.say('%s is already on the portal.' % entry.name)
        if not os.path.exists(path):
            with open(path, 'wb') as f:
                f.write(toys.make_blank(entry.id, entry.variant))
        fig = Figure('added', entry.name, entry.id, entry.variant, path, entry)
        with self.lock:
            self.items.append(fig)
        self._load(fig)

    def _job_remove_item(self, fig):
        if fig.kind == 'real':
            return self.say('That is a real toy: lift it off your portal to take it out.')
        self._take_off(fig)
        with self.lock:
            self.items = [f for f in self.items if f is not fig]

    def _job_add_crystal(self, path, player):
        c = crystal_details(path)
        if not c:
            return self.say("That crystal's file is missing.")
        player = self._seat(player, c['name'])
        if player is None:
            return
        fig = Figure('added', c['name'], c['id'], c['variant'], path)
        fig.refresh_level()
        with self.lock:
            self.players[player] = fig
        self._load(fig)

    def _job_add_small(self, thing, game, maxed=True):
        kind = 'trap' if isinstance(thing, str) else 'vehicle'
        with self.lock:
            if self.small[kind] is not None:
                return self.say('Take %s off the small portal first.' % self.small[kind].name)
        if kind == 'trap':                                           # a trap file
            t = trap_details(thing)
            if not t:
                return self.say("That trap's file is missing.")
            fig = Figure('added', t['name'], t['id'], t['variant'], thing)
        else:                                                        # a vehicle
            path = self._figure_file(thing.file_key, thing.id, thing.variant, lambda: toys.make_vehicle(thing.id, thing.variant), maxed)
            fig = Figure('added', thing.name, thing.id, thing.variant, path, thing)
        fig.refresh_level()
        with self.lock:
            self.small[kind] = fig
        self._load(fig)

    def _job_remove(self, player):
        with self.lock:
            fig = self.players[player]
        if not fig:
            return
        if fig.kind == 'real':
            return self.say('That is a real toy: lift it off your portal to take it out.')
        for f in (fig, fig.partner):
            if f:
                self._take_off(f)
        with self.lock:
            self.players[player] = None
        self._fill_from_waiting()

    def _job_remove_small(self, kind):
        with self.lock:
            fig = self.small[kind]
        if not fig:
            return
        if fig.kind == 'real':
            return self.say('That is a real toy: lift it off your portal to take it out.')
        self._take_off(fig)
        with self.lock:
            self.small[kind] = None

    def _job_start_game(self, game='giants', fullscreen=False):
        name = 'Skylanders ' + roster.GAME[game].name
        if self.cemu.find():
            return self.say('Cemu is already running.')
        path = self._game_path(game)
        if not path:
            return self.say("Couldn't find %s. Use Game folder to show EveryLander where it is" % name)
        if not os.path.exists(places.cemu_exe()):
            return self.say("Couldn't find %s next to EveryLander" % places.PORTAL_APP_EXE)
        import subprocess
        subprocess.Popen([places.cemu_exe(), '-g', path] + ['-f'] * fullscreen, cwd=places.cemu_dir())
        self.say('Starting %s...' % name)

    def _job_take_all_off(self):
        for p in (0, 1):
            if self.players[p] and self.players[p].kind != 'real':
                self._job_remove(p)
        for kind, fig in list(self.small.items()):
            if fig and fig.kind != 'real':
                self._job_remove_small(kind)
        for fig in [f for f in self.items if f.kind != 'real']:
            self._job_remove_item(fig)

    def _job_import_saves(self, files):
        import saves
        done, failed, self.imported = saves.bring_in(files, [f.file for f in self._figs() if f.file])
        self._serial_files = None
        for name, why in failed[:3]:
            self.say('%s %s' % (name, why))
        if done:
            self.say('Imported %s' % (done[0] if len(done) == 1 else '%d of them' % len(done)) + (' into Individual Progression' if self.imported else '') +
                     (', %d couldn\'t be (see everylander.log)' % len(failed) if failed else ''))

    # remembering who was on the portal ---------------------------------------------------------------
    def on_portal(self):
        """Everything that was put on from the list, in a form that can be kept until the next time."""
        def kept(fig, place):
            e = fig.entry
            return dict(place=place, file=os.path.relpath(fig.file, APP_DIR), name=fig.name, entry=e and [e.game, e.file_key, e.kind],
                        bottom_path=getattr(fig, 'bottom_path', False), partner=kept(fig.partner, place) if fig.partner else None)
        with self.lock:
            figs = [(f, i) for i, f in enumerate(self.players)] + [(f, 'small') for f in self.small.values()] + [(f, 'item') for f in self.items]
            return [kept(f, place) for f, place in figs if f and f.kind == 'added' and f.file]

    def _job_put_back(self, kept):
        try:
            self._check_cemu()                         # Cemu may still have them: then they're picked up from there
            if not self._figs():
                self._put_back(kept)
        finally:
            self.settled = True

    def _put_back(self, kept):
        def make(k):
            path = os.path.normpath(os.path.join(APP_DIR, k['file']))
            head = open(path, 'rb').read(0x20)
            entry = next((e for e in roster.entries_for(k['entry'][0]) if [e.file_key, e.kind] == k['entry'][1:]), None) if k['entry'] else None
            fig = Figure('added', k['name'], int.from_bytes(head[0x10:0x12], 'little'), int.from_bytes(head[0x1C:0x1E], 'little'), path, entry)
            if k['entry']:
                fig.bottom_path = k['bottom_path']
            fig.refresh_level()
            return fig
        for k in kept:
            try:
                fig = make(k); part = make(k['partner']) if k.get('partner') else None
            except (OSError, KeyError, TypeError, IndexError):
                continue                               # its file is gone
            if part:
                fig.pair(part)
            with self.lock:
                if k['place'] == 'item':
                    self.items.append(fig)
                elif k['place'] == 'small' and fig.small:
                    self.small[fig.small] = fig
                elif k['place'] in (0, 1) and self.players[k['place']] is None:
                    self.players[k['place']] = fig
                else:
                    continue
            for f in (fig, part):
                if f:
                    self._load(f)

    @staticmethod
    def _game_path(game='giants'):
        found = places.find_game(game=game)            # the chosen game folder, normally EveryLander's own folder
        if found or game != 'giants':
            return found
        try:                                           # otherwise whatever Cemu last ran Giants from
            root = ET.parse(os.path.join(places.cemu_dir(), 'portable', 'settings.xml')).getroot()
            for e in root.iter('Entry'):
                tid = e.findtext('title_id')
                if tid and '%016x' % int(tid) == GIANTS_TITLE.lower() and os.path.exists(e.findtext('path') or ''):
                    return e.findtext('path')
        except Exception:
            pass
        return None

    # real portal events ------------------------------------------------------------------------------
    def _ev_portal(self, connected):
        with self.lock:
            self.portal_connected = connected
        self.say('Real portal connected.' if connected else 'Real portal disconnected.')

    def _ev_added(self, slot, raw, whole=False):
        info = toys.read_figure(raw)
        if (roster.small_kind(info['id']) == 'trap' or roster.is_crystal(info['id'])) and not whole:
            self._want_full.add(slot)                                    # handed over once the whole toy is read
            return
        name = _plain_name(roster.figure_name(info['id'], info['variant']))
        serial = info['serial']
        backup = os.path.join(BACKUP_DIR, '%s %s.sky' % (name, serial))
        if not os.path.exists(backup):                                   # first time we see this toy: keep a copy
            with open(backup, 'wb') as f:
                f.write(raw)
            if not whole:
                self._partial_backups[slot] = backup                     # completed when the full read arrives
        path = os.path.join(REAL_DIR, '%s %s.sky' % (name, serial))
        # icon and element go by character, whatever edition the toy is (LightCore, Legendary, Series 2...)
        fig = Figure('real', name, info['id'], info['variant'], path, roster.BY_ID.get(info['id']))
        fig.slot = slot; fig.on_toy = bytes(raw); fig.level = info.get('level') if info.get('valid') else None
        log('placed: %s %s in slot %d: %s' % (name, serial, slot, _area_summary(raw)))
        # if the app was restarted while this toy was already in the game, take over its Cemu row
        # instead of putting the same toy on twice
        self._check_cemu()
        same = self._already_in_cemu(serial, name)
        give, catch_up = raw, {}
        if not same:
            # progress the game saved last time that never reached the toy (lifted off too soon, or a write
            # failed): if the toy is exactly as we last left it, hand the game the newer copy and finish writing it
            last_path = os.path.join(REAL_DIR, '%s.ontoy' % serial)
            try:
                saved, last = open(path, 'rb').read(), open(last_path, 'rb').read()
            except OSError:
                saved = last = None
            if saved and last and saved[:0x20] == raw[:0x20] and _same_giants_data(raw, last) and not _same_giants_data(saved, last):
                give = saved
                catch_up = {b: saved[b*16:b*16+16] for b in toys.changed_data_blocks(raw, saved) if b in GIANTS_BLOCKS}
                log('  the toy is behind the game\'s last save (%s): finishing %d block(s)' % (_area_summary(saved), len(catch_up)))
            elif saved and last and not _same_giants_data(raw, last):
                log('  the toy changed since EveryLander last saw it (another console?): using the toy as it is')
            with open(path, 'wb') as f:
                f.write(give)
            self._remember_on_toy(fig)
        fig.refresh_level()
        with self.lock:
            self.unreadable = [s for s in self.unreadable if s != slot]
            if same:
                fig.row, fig.state, fig.mtime, fig.mem, fig.last_mem = same.row, 'on', None, same.mem, same.last_mem
                if same.mem and same.last_mem:                           # the game's latest copy of this toy
                    with open(path, 'wb') as f:
                        f.write(same.last_mem)
                    self._remember_on_toy(fig)
                self._replace(same, fig)
                return
            if not self._place_new(fig):
                return
        self._load(fig)
        if catch_up and fig.state == 'on':
            self._write(fig, catch_up)

    def _replace(self, old, new):
        """Put a figure in another's place (players, other halves, small portal, items)."""
        for i, p in enumerate(self.players):
            if p is old:
                self.players[i] = new
                if old.partner:
                    new.pair(old.partner)
            elif p and p.partner is old:
                p.pair(new)
        for k, f in self.small.items():
            if f is old:
                self.small[k] = new
        self.items = [new if i is old else i for i in self.items]

    def _place_new(self, fig):
        """Where a toy just placed on the real portal goes. False if it has to wait for a free player."""
        if fig.small and self.small[fig.small] is None:
            self.small[fig.small] = fig
        elif not fig.is_character:
            self.items.append(fig)
        elif fig.half and self._pair_with_lone_half(fig):
            pass
        elif None in self.players:
            self.players[self.players.index(None)] = fig
        else:
            fig.state = 'waiting'; self.waiting.append(fig)
            self.say('%s is waiting: both players already have a Skylander.' % fig.name)
            return False
        return True

    def _pair_with_lone_half(self, fig):
        """A swapper half next to a lone half of the other kind makes one Skylander with it."""
        for p in self.players:
            if p and p.half and not p.partner and p.half != fig.half and p.kind == fig.kind:
                p.pair(fig)
                return True
        return False

    def _remember_on_toy(self, fig):
        serial = fig.on_toy[:4].hex()
        try:
            with open(os.path.join(REAL_DIR, '%s.ontoy' % serial), 'wb') as f:
                f.write(fig.on_toy)
        except OSError:
            pass

    def _write(self, fig, blocks):
        fig.batches.append(dict(blocks))
        self.real.write_blocks(fig.slot, blocks)
        log('  writing %d block(s) to %s: %s' % (len(blocks), fig.name, ' '.join('%02x' % b for b in sorted(blocks))))

    def _already_in_cemu(self, serial, name):
        key = lambda s: ''.join(ch for ch in s.lower() if ch.isalnum())
        for f in self._figs():
            if f.kind == 'cemu' and f.row is not None and (f.serial == serial if f.mem else key(f.name) == key(name)):
                return f
        return None

    def _ev_full(self, slot, raw):
        """The whole toy, read after the quick read. Completes a new backup (the copy Cemu has keeps zeros in
        blocks Giants never reads, and nothing is ever written there), and hands over traps."""
        backup = self._partial_backups.pop(slot, None)
        if backup and os.path.exists(backup):
            with open(backup, 'wb') as f:
                f.write(raw)
        if slot in self._want_full:
            self._want_full.discard(slot)
            self._ev_added(slot, raw, whole=True)

    def _ev_unreadable(self, slot):
        with self.lock:
            self.unreadable.append(slot)
        self.say("Couldn't read the toy you just placed. Try lifting it off and placing it again.")

    def _ev_removed(self, slot):
        self._want_full.discard(slot)
        with self.lock:
            figs = [f for f in self._figs() + self.waiting if f.kind == 'real' and f.slot == slot]
            self.unreadable = [s for s in self.unreadable if s != slot]
        for fig in figs:
            self._pump(fig)                             # the game's last save, from Cemu's memory
            self._sync_one(fig)                         # last chance (usually nothing left)
            try:
                behind = toys.changed_data_blocks(fig.on_toy, open(fig.file, 'rb').read())
            except OSError:
                behind = []
            log('lifted: %s%s' % (fig.name, ' with %d block(s) not on the toy yet: they\'ll be written next time it\'s placed' % len(behind) if behind else ', toy is up to date'))
            self._take_off(fig)
            with self.lock:
                for i, p in enumerate(self.players):
                    if p is fig:                        # a swapper's other half stays on as the player
                        other = fig.partner
                        if other:
                            fig.unpair(); other.unpair()
                        self.players[i] = other
                    elif p and p.partner is fig:
                        p.unpair()
                for k, f in self.small.items():
                    if f is fig:
                        self.small[k] = None
                self.items = [f for f in self.items if f is not fig]
                self.waiting = [f for f in self.waiting if f is not fig]
        self._fill_from_waiting()

    def _ev_written(self, slot, ok, failed, detail=''):
        figs = [f for f in self._figs() + self.waiting if f.kind == 'real' and f.slot == slot and f.batches]
        for fig in figs[:1]:
            batch = fig.batches.pop(0)
            on = bytearray(fig.on_toy)
            for b, data in batch.items():
                if b not in failed:
                    on[b*16:b*16+16] = data
            fig.on_toy = bytes(on)
            self._remember_on_toy(fig)
            if failed:
                fig.mtime = None                        # look again next round and retry what didn't make it
        log('  write %s%s' % ('ok' if ok else 'FAILED for %s' % ' '.join('%02x' % b for b in failed), (': ' + detail) if detail else ''))
        if not ok:
            self.say("Some progress didn't save onto the real toy yet. It will be saved next time you place it")

    def _fill_from_waiting(self):
        with self.lock:
            if not self.waiting or None not in self.players:
                return
            fig = self.waiting.pop(0); fig.state = 'loading'
            self.players[self.players.index(None)] = fig
        self._load(fig)

    # Cemu ----------------------------------------------------------------------------------------------
    def _free_row(self, names):
        used = {f.row for f in self._figs() if f.row is not None and not f.mem}
        for r in range(ROWS):
            if r not in used and names[r] == 'None':
                return r
        return None

    def _mem_ok(self):
        return self.memp.table is not None and self.memp.pid == self.mem_pid

    @staticmethod
    def _toy_year(fig):
        """Which game a toy came out with (0 Spyro's Adventure ... 5 Imaginators)."""
        if fig.small == 'trap':
            return 3
        if fig.small == 'vehicle':
            return 4
        if fig.crystal:
            return 5
        y = fig.variant >> 12
        e = fig.entry
        if e and getattr(e, 'game', None) in roster.GAME:
            y = max(y, roster.GAME[e.game].year)
        return y

    def _fits(self, fig):
        """Can the running game use this toy? Older games can't use newer toys: they'd say "This toy can't be used"."""
        return not self.running or self._toy_year(fig) <= roster.GAME[self.running].year

    def _load(self, fig):
        if self.cemu_state not in ('running', 'game'):
            fig.state = 'waiting'; fig.note = 'Waiting for Cemu'
            return
        if not self._fits(fig):
            fig.state = 'waiting'; fig.note = "Not used in %s" % roster.GAME[self.running].name
            return
        try:
            self._top_up(fig)
            data = open(fig.file, 'rb').read()
            if self._mem_ok():                     # straight into Cemu's memory: instant, no window
                used = {f.row for f in self._figs() if f.mem and f.row is not None}
                slot = self.memp.free_slot(avoid=used)
                if slot is None:
                    raise RuntimeError("all 16 of Cemu's portal slots are full")
                self.memp.place(slot, data)
                fig.row, fig.mem, fig.last_mem = slot, True, data
            else:                                  # fallback: Cemu's Emulated USB Devices window
                row = self._free_row(self.cemu.row_names())
                if row is None:
                    raise RuntimeError("all 16 of Cemu's portal rows are full")
                self.cemu.load(row, fig.file)
                fig.row, fig.mem = row, False
            fig.state = 'on'; fig.note = ''
            try: fig.mtime = os.path.getmtime(fig.file)
            except OSError: pass
            log('in the game: %s (%s %d)' % (fig.name, 'memory slot' if fig.mem else 'Cemu row', fig.row))
        except Exception as e:
            if not self.cemu.find():                   # Cemu was just closed: it goes on again when Cemu is back
                fig.state = 'waiting'; fig.note = 'Waiting for Cemu'
                return
            fig.state = 'error'; fig.note = str(e)
            self.say("Couldn't put %s on Cemu's portal: %s" % (fig.name, e))

    def _top_up(self, fig):
        """A Skylander added from the list was made for Giants: in Swap Force and later it gets the rest of the
        way to level 20 (only ever on its own file, never on a real toy)."""
        if fig.kind != 'added' or fig.small or fig.crystal or not self.running or roster.GAME[self.running].level_cap < 20:
            return False
        if os.path.normcase(fig.file).startswith(os.path.normcase(PROGRESS_DIR)):
            return False                               # Individual Progression: it earns its levels
        try:
            new = toys.top_up(open(fig.file, 'rb').read())
        except OSError:
            return False
        if not new:
            return False
        with open(fig.file, 'wb') as f:
            f.write(new)
        fig.refresh_level()
        log('raised %s to level 20 for %s' % (fig.name, roster.GAME[self.running].name))
        return True

    def _take_off(self, fig):
        if fig.row is None:
            return
        try:
            if fig.mem:
                if self._mem_ok():
                    self._last_save(fig)
                    self._pump(fig)                # keep the game's last save
                    self.memp.take(fig.row)
            elif self.cemu.find():
                self.cemu.clear(fig.row)
        except OSError:
            pass
        fig.row = None

    def _last_save(self, fig):
        """Before a Skylander comes off, give the game a moment to save what was just collected."""
        paused = self.memp.paused_since                # the compact version is open: nothing new to save after a moment
        began, ended = self.memp.last_pause
        if not paused and time.time() - ended < .6:     # (it closes by itself when something is put on)
            paused = began
        if not self.fast_saves or fig.kind == 'real' or (paused and time.time() - paused > SAVE_WAIT):
            return
        last = self.memp.data(fig.row); end = time.time() + SAVE_WAIT
        while time.time() < end:
            time.sleep(0.05)
            self.memp.quick_saves(self.running)
            data = self.memp.data(fig.row)
            if data != last:                           # it's saving: done when it has been quiet for a bit
                last = data; end = time.time() + 0.35

    def _pump(self, fig):
        """Copy what the game saved into Cemu's memory into the figure's file (which the rest of the app watches)."""
        if not (fig.mem and fig.row is not None and self._mem_ok()):
            return
        try:
            data = self.memp.data(fig.row)
        except OSError:
            return
        if data != fig.last_mem and data[:0x20] == (fig.last_mem or data)[:0x20]:
            fig.last_mem = data
            if fig.file:
                with open(fig.file, 'wb') as f:
                    f.write(data)

    def _portal_setting(self):
        try:
            root = ET.parse(os.path.join(places.cemu_dir(), 'portable', 'settings.xml')).getroot()
            v = root.find('.//EmulatedUsbDevices/EmulateSkylanderPortal')
            return None if v is None else v.text.strip().lower() == 'true'
        except Exception:
            return None

    def _figure_file_for(self, serial):
        if self._serial_files is None:
            self._serial_files = {}
            for folder, _, names in os.walk(FIGURES_DIR):
                for n in names:
                    try:
                        self._serial_files[open(os.path.join(folder, n), 'rb').read(4).hex()] = os.path.join(folder, n)
                    except OSError:
                        pass
        return self._serial_files.get(serial)

    def _check_cemu(self):
        normal = False
        if not self.cemu.find():
            state = 'off'
        else:
            state = 'game' if self.cemu.game_running() else 'running'
            normal = not self.cemu.is_portal_app_build()
            if state == 'game':
                self.cemu.share_screen()
        running = places.game_in(self.cemu.title().split(']', 1)[-1]) if state == 'game' else None
        with self.lock:
            changed = state != self.cemu_state
            self.cemu_state = state
            self.normal_build = normal
            game_changed = running != self.running
            self.running = running
        if game_changed and running:                # figures put on before the game started: level them up now,
            for f in self._figs():                  # and take off what this game can't use (it would refuse to go on)
                if f.row is not None and ((f.kind == 'added' and self._top_up(f)) or not self._fits(f)):
                    self._take_off(f)
        # the real portal belongs to the app unless the normal Cemu.exe is running: that one takes a real
        # portal for itself (and then has no pretend portal), so the app leaves the real portal alone
        allow = not normal
        if allow != self.real_allowed:
            self.real_allowed = allow
            if hasattr(self.real, 'enabled'):
                self.real.enabled = allow
        figs = self._figs()
        if state == 'off':
            self.memp.detach(); self.mem_pid = None; self.fast_saves = False
            for f in figs:
                f.row = None; f.state = 'waiting'; f.note = 'Waiting for Cemu'
            return
        pid = self.cemu._pid()
        if self.memp.attach(pid, self.cemu.exe):
            if self.mem_pid != pid:                # a new Cemu: nothing of ours is on its portal yet
                self.mem_pid = pid
                for f in figs:
                    if f.mem:
                        f.row = None
                self._serial_files = None
            self.portal_enabled_in_cemu = self._portal_setting()
            self.fast_saves = self.running in QUICK_SAVES and self.memp.quick_saves(self.running)
            if self.fast_saves and self._fast_told != pid:
                self._fast_told = pid
                log('the game now saves every second instead of every 30')
            self._check_memory(figs)
        else:
            self._check_rows(figs, changed)

    def _order(self, figs):
        """Players first (Player 1, then Player 2, each with its other half), then the rest."""
        rank = {}
        for i, p in enumerate(self.players):
            if p:
                rank[id(p)] = (0, i, 0)
                if p.partner:
                    rank[id(p.partner)] = (0, i, 1)
        return sorted(figs, key=lambda f: rank.get(id(f), (1, 0, 0)))

    def _check_memory(self, figs):
        try:
            slots = [self.memp.slot(i) for i in range(16)]
        except OSError:
            return
        for f in figs:                             # gone from Cemu's portal behind our back
            if f.mem and f.row is not None and slots[f.row]['status'] != PRESENT:
                if f.kind in ('added', 'cemu'):
                    self._drop(f)
                    continue
                f.row = None
        ours = {f.row for f in self._figs() if f.mem and f.row is not None}
        # figures the app put on before it was restarted: pick them up again instead of adding them twice
        for i, s in sorted(enumerate(slots), reverse=True):     # slots are handed out from the top: oldest first
            if s['status'] == PRESENT and s['file'] == 0 and i not in ours and s['data'][:4] != bytes(4):
                info = toys.read_figure(s['data']); serial = s['data'][:4].hex()
                path = self._figure_file_for(serial)
                entry = roster.BY_ID.get(info['id'])
                name = _plain_name(roster.figure_name(info['id'], info['variant']))
                if path and path.startswith(TRAPS_DIR):
                    name = os.path.splitext(os.path.basename(path))[0].replace(' trap ', ' Trap ')
                elif path and path.startswith(CRYSTALS_DIR):
                    c = crystal_details(path) or {}
                    name = c.get('name') or name
                elif path and entry and entry.kind != 'swap':
                    name = entry.name
                fig = Figure('added' if path else 'cemu', name, info['id'], info['variant'], path, entry)
                fig.row, fig.mem, fig.last_mem, fig.serial, fig.state = i, True, s['data'], serial, 'on'
                if path:
                    fig.refresh_level()
                elif info.get('valid'):
                    fig.level = info['level']
                if not path:
                    fig.note = 'A toy that was already in the game'
                log('picked up again: %s (memory slot %d)' % (fig.name, i))
                with self.lock:
                    if fig.small and self.small[fig.small] is None:
                        self.small[fig.small] = fig
                    elif fig.is_character and fig.half and self._pair_with_lone_half(fig):
                        pass
                    elif fig.is_character and None in self.players:
                        self.players[self.players.index(None)] = fig
                    else:
                        self.items.append(fig)
        for f in self._order([f for f in self._figs()]):
            if f.row is None and f.kind != 'cemu':
                self._load(f)

    def _check_rows(self, figs, changed):
        """Fallback for a Cemu build EveryLander doesn't know: work Cemu's Emulated USB Devices window."""
        try:
            self.cemu.ensure_usb_window()
            self.portal_enabled_in_cemu = self.cemu.portal_enabled()
            names = self.cemu.row_names()
        except Exception as e:
            if changed:
                self.say("Can't reach Cemu's portal window yet: %s" % e)
            return
        for f in self._order(figs):
            if f.row is not None and names[f.row] == 'None':
                if f.kind in ('added', 'cemu') and f.state == 'on':
                    self._drop(f)                       # cleared by hand in Cemu: take it off here too
                    continue
                f.row = None
            if f.row is None and f.kind != 'cemu':
                self._load(f); names = self.cemu.row_names()
        ours = {f.row for f in self._figs() if f.row is not None}
        for r, n in enumerate(names):
            if n != 'None' and r not in ours:
                fig = Figure('cemu', _plain_name(n.replace('Eye Brawl', 'Eye-Brawl').replace('Jet Vac', 'Jet-Vac')), -1, 0)
                fig.row = r; fig.state = 'on'; fig.note = "Loaded in Cemu's own window"; fig.is_character = True
                key = lambda s: ''.join(ch for ch in s.lower() if ch.isalnum())
                fig.entry = next((e for e in roster.ALL.values() if key(e.base) == key(fig.name.replace('Series 2 ', ''))), None)
                fig.element = fig.entry.element if fig.entry else None
                with self.lock:
                    if None in self.players:
                        self.players[self.players.index(None)] = fig
                    else:
                        self.items.append(fig)

    # copying game saves back onto real toys --------------------------------------------------------
    def _sync_real_toys(self):
        figs = self._figs()
        for fig in figs:
            if fig.mem:
                self._pump(fig)
        for fig in figs:
            if fig.kind == 'real' and fig.state == 'on':
                self._sync_one(fig)
            elif fig.kind == 'added':
                try:
                    m = os.path.getmtime(fig.file)
                    if m != fig.mtime:
                        fig.mtime = m; fig.refresh_level()
                except OSError:
                    pass

    def _sync_one(self, fig):
        try:
            m = os.path.getmtime(fig.file)
        except OSError:
            return
        if m == fig.mtime or time.time() < fig.next_write:
            return
        fig.mtime = m
        try:
            new = open(fig.file, 'rb').read()
        except OSError:
            return
        if len(new) != toys.SIZE or new[:0x20] != fig.on_toy[:0x20]:
            return                                                       # never write a different toy's data
        sending = {}
        for batch in fig.batches:
            sending.update(batch)
        blocks = [b for b in toys.changed_data_blocks(fig.on_toy, new) if sending.get(b) != new[b*16:b*16+16]]
        fig.refresh_level()
        if blocks:
            log('game saved %s: %s' % (fig.name, _area_summary(new)))
            if self.real and getattr(self.real, 'present', [False] * 16)[fig.slot]:
                self._write(fig, {b: new[b*16:b*16+16] for b in blocks})
                if self.fast_saves:                    # the game saves every second now: don't wear out a real toy
                    fig.next_write = time.time() + 30
