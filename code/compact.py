"""The compact EveryLander: slides in over the game from the right when someone clicks the right stick, so a
Skylander can be changed without leaving Cemu. A key on the keyboard opens it too. Worked with the controller, the
keyboard or the mouse; while it's open the game doesn't hear any of them."""
import ctypes, os, time, tkinter as tk
from ctypes import wintypes
import win32gui, win32process
import art, cemu_ctl, hub as hub_mod, roster

_U = ctypes.windll.user32
PAGE = '#0b0d14'; CARD = '#11141c'; RAISED = '#1a1e28'; HAIRLINE = '#1d2029'
TEXT = '#eef0f5'; SECOND = '#a3a9b8'; MUTED = '#7a8296'; ACCENT = '#3cc9b4'; NEGATIVE = '#e5484d'
COLS = 3
TOP = 76                                                # where the portals start, under the games and the name
OPEN_TIME, CLOSE_TIME = .22, .16
DIM, DARK = .5, .72                                     # how dark the game gets: menu open, choosing a portal


def _float(win):
    """Keep a window over the game without ever taking the game's focus. Returns its window handle."""
    win.update_idletasks()
    h = _U.GetParent(win.winfo_id()) or win.winfo_id()
    _U.SetWindowLongW(h, -20, _U.GetWindowLongW(h, -20) | 0x08000000 | 0x80 | 0x80000)   # NOACTIVATE | TOOLWINDOW | LAYERED
    return h


class Compact:
    TOPMOST = wintypes.HWND(-1)                         # a plain -1 is refused by 64-bit Windows

    def __init__(self, app, pads):
        self.app, self.pads = app, pads
        self.photo = app.photo
        self.k = 1.0                                    # everything is drawn this much bigger, to fit the game window
        self.pad = None                                 # the controller that opened it
        self.is_open = False
        self.waiting_release = None                     # closed, but its button is still held: the game waits too
        self.mode = 'list'                              # list | pick (which portal) | half (Swap Force: which half)
        self.group = None; self.focus = ('card', 0); self.top_row = 0
        self.target = 0; self.half = 0; self.error = ''
        self.item = None; self.list = []; self.game = 'giants'
        self.spots = []                                 # what can be clicked: (x0, y0, x1, y1, what to do)
        self.extras = []                                # DLC packs and magic items next to the players
        self.sig = None; self.anim = 0; self.looked = 0
        # both windows exist from the start and stay hidden, so opening never makes a window grab the focus
        self.dark = self._window('#04050a'); self.win = self._window(PAGE)
        self.c = tk.Canvas(self.win, bg=PAGE, highlightthickness=0); self.c.pack(fill='both', expand=True)
        self.c.bind('<Button-1>', self.click)
        self.c.bind('<MouseWheel>', lambda e: self.wheel(-1 if e.delta > 0 else 1))
        self.dark_h, self.win_h = _float(self.dark), _float(self.win)
        for h in (self.dark_h, self.win_h):
            _U.ShowWindow(h, 0)

    def px(self, v):
        return self.app.px(v * self.k)

    def f(self, size, weight='normal'):
        return self.app.f(round(size * self.k), weight)

    def _window(self, bg):
        w = tk.Toplevel(self.app.root); w.overrideredirect(True); w.configure(bg=bg)
        w.attributes('-alpha', 0.0); w.geometry('10x10+-3000+-3000')
        return w

    # ---- opening and closing ------------------------------------------------------------------------
    def game_window(self):
        """Where the game's picture is on the screen (x, y, w, h), when Cemu is the window in front."""
        hub = self.app.hub
        if hub.cemu_state != 'game' or not hub.cemu.main or not self.in_front(hub.cemu.main):
            return None
        l, t, r, b = win32gui.GetClientRect(hub.cemu.main)
        x, y = win32gui.ClientToScreen(hub.cemu.main, (0, 0))
        sx, sy, sr, sb = cemu_ctl.screen_of(hub.cemu.main)      # only the part that's on its own screen
        r, b = min(x + r, sr), min(y + b, sb); x, y = max(x, sx), max(y, sy)
        return (x, y, r - x, b - y) if r - x > 200 and b - y > 200 else None

    @staticmethod
    def in_front(cemu):
        fg = win32gui.GetForegroundWindow()
        return bool(fg) and win32process.GetWindowThreadProcessId(fg)[1] == win32process.GetWindowThreadProcessId(cemu)[1]

    def listening(self):
        """Cemu's own window while a game runs and it's in front: not one of its settings windows, where people type."""
        hub = self.app.hub
        main = hub.cemu.main if hub.cemu_state == 'game' else None
        return main if main and win32gui.GetForegroundWindow() == main else None

    def busy(self):
        return self.is_open or self.waiting_release is not None

    def open(self, pad):
        area = self.game_window()
        if self.is_open or not area:
            return
        if not self.app.hub.memp.pause_input(True):      # never open with the game still listening
            return self.app.hub.say("Couldn't pause the game's controls, so the compact version stayed closed")
        self.pads.reload()
        self.waiting_release = None
        self.pad, self.is_open, self.mode, self.error = pad, True, 'list', ''
        running = self.app.hub.snapshot()['running'] or self.app.game
        if running != self.game:
            self.game, self.group, self.focus, self.top_row = running, None, ('card', 0), 0
        x, y, w, h = self.area = area
        base = self.app.px                               # about a third of the screen, everything in it bigger to match
        self.W, self.H = min(max(base(440), int(w * .31)), base(640), int(w * .6)), h
        self.k = max(1.0, min(self.W / base(440), h / base(864)))
        self.extras = self.app.hub.snapshot()['items']
        self.fill()
        self.dark.geometry('%dx%d+%d+%d' % (w, h, x, y))
        self.dark_h, self.win_h = _float(self.dark), _float(self.win)
        self.c.config(width=self.W, height=self.H)
        self.draw(force=True)
        self.place(0.0)
        self.win.update_idletasks()
        _U.SetWindowLongPtrW(wintypes.HWND(self.win_h), -8, wintypes.HWND(self.dark_h))     # Windows always keeps an owned window in front of its owner
        self.on_top()
        if not win32gui.IsWindowVisible(self.win_h):     # never leave the controls off with nothing to see
            self.is_open = False
            _U.ShowWindow(self.dark_h, 0)
            self.app.hub.memp.pause_input(False)
            return self.app.hub.say("Couldn't show the compact version over the game")
        self.darken(DIM)
        self.animate(0.0, 1.0, OPEN_TIME)
        self.opened = time.time(); self.checked = False

    def on_top(self):
        """Show both over the game. Each on its own (0x200): with the menu already on top, Windows says yes to raising
        the dark one but leaves it behind the game."""
        for win in (self.dark_h, self.win_h):
            _U.SetWindowPos(win, self.TOPMOST, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40 | 0x200)     # no size, move or activate; show

    def close(self):
        if not self.is_open:
            return
        self.is_open = False
        self.waiting_release = self.pad                 # B closed it: the game mustn't see that same press
        self.darken(0.0)
        self.animate(1.0, 0.0, CLOSE_TIME)

    def let_go(self):
        """Give the game its controllers back, once the button that closed this is up."""
        if self.waiting_release is not None and not self.pads.busy(self.waiting_release):
            self.waiting_release = None
            self.app.hub.memp.pause_input(False)

    def quit(self):
        if self.is_open or self.waiting_release is not None:
            self.app.hub.memp.pause_input(False)

    def place(self, t):
        """t = 0: gone, a little off to the right. t = 1: in place."""
        x, y, w, h = self.area
        self.shown = t
        off = int((1 - t) * self.px(120))                # cut off at the game's edge: never onto the screen next to it
        self.win.geometry('%dx%d+%d+%d' % (self.W - off, self.H, x + w - self.W + off, y))
        self.win.attributes('-alpha', t * self.app.opt['menu_solid'] / 100)

    def animate(self, a, b, length):
        self.anim += 1
        run, start, a = self.anim, time.perf_counter(), getattr(self, 'shown', a)

        def step():
            if run != self.anim:
                return
            k = min(1.0, (time.perf_counter() - start) / length)
            self.place(a + (b - a) * (1 - (1 - k) ** 3))
            if k < 1:
                self.app.root.after(8, step)
            elif b == 0:
                for win in (self.dark_h, self.win_h):
                    _U.ShowWindow(win, 0)
        step()

    def darken(self, to):
        """Fade the game behind the menu to this dark (0 = not at all)."""
        self.dark_to = to if self.app.opt['menu_dark'] else 0.0

        def step():
            now = float(self.dark.attributes('-alpha'))
            left = self.dark_to - now
            if abs(left) < .02:
                self.dark.attributes('-alpha', self.dark_to); self.fading = False
                return
            self.dark.attributes('-alpha', now + left * .3)
            self.app.root.after(12, step)
        if not getattr(self, 'fading', False):
            self.fading = True; step()

    def tick(self):
        """Called all the time by the app: follows what happens on the portals, and steps aside with the game."""
        self.let_go()
        if self.is_open:
            if not self.game_window():                   # the game was closed, or another window came to the front
                return self.close()
            if not self.checked and time.time() - self.opened > 1:
                self.checked = True
                if cemu_ctl.screen_taken():              # it can't be seen: don't keep the controls for nothing
                    hub_mod.log("compact version: Cemu has the screen to itself %s" % (self.area,))
                    self.app.hub.say("The compact version can't show over fullscreen here. Press Alt+Enter in Cemu to play in a window")
                    return self.close()
                hub_mod.log('compact version: open over the game %s' % (self.area,))
            if time.time() - self.looked > .15:
                self.looked = time.time(); self.draw()
                if not all(win32gui.GetWindowLong(h, -20) & 8 for h in (self.dark_h, self.win_h)):
                    self.on_top()                        # one of them slipped behind the game

    # ---- the controller -----------------------------------------------------------------------------
    def press(self, pad, name):
        if pad != self.pad:
            if 'keys' not in (pad, self.pad):
                return
            self.pad = pad                               # from the keyboard to a controller, or back
        if name in ('r3', 'menu'):
            return self.close()
        getattr(self, '_press_' + self.mode)(name)
        if self.is_open:
            self.draw(force=True)

    # ---- the mouse ----------------------------------------------------------------------------------
    def spot(self, x, y, w, h, do):
        self.spots.append((x, y, x + w, y + h, do))

    def click(self, e):
        for x0, y0, x1, y1, do in reversed(self.spots):  # what was drawn last is on top
            if self.is_open and x0 <= e.x < x1 and y0 <= e.y < y1:
                do()
                break
        self.app.root.after(1, self.give_back)

    def give_back(self):
        """The keyboard stays with the game, in case the click brought it here."""
        main, fg = self.app.hub.cemu.main, win32gui.GetForegroundWindow()
        if main and fg and win32process.GetWindowThreadProcessId(fg)[1] == os.getpid():
            try:
                win32gui.SetForegroundWindow(main)
            except win32gui.error:
                pass

    def choose(self, focus=None, **on):
        """Point at something and press A on it."""
        def do():
            if focus:
                self.focus = focus
            for name, value in on.items():
                setattr(self, name, value)
            self.press(self.pad, 'a')
        return do

    def go_to(self, game):
        self.game = game; self.turn(0); self.draw(force=True)

    def wheel(self, by):
        if self.is_open and self.mode == 'list' and self.list:
            last = (len(self.list) - 1) // COLS + 1 - self.rows()
            self.top_row = max(0, min(last, self.top_row + by))
            row = max(self.top_row, min(self.top_row + self.rows() - 1, self.focus[1] // COLS)) if self.focus[0] == 'card' else self.top_row
            self.focus = ('card', min(len(self.list) - 1, row * COLS + (self.focus[1] % COLS if self.focus[0] == 'card' else 0)))
            self.draw(force=True)

    # ---- choosing -----------------------------------------------------------------------------------
    def _press_list(self, name):
        kind, i = self.focus
        self.error = ''
        if name == 'b':
            return self.close()
        if name in ('l', 'r', 'zl', 'zr'):
            if name in ('l', 'r'):
                return self.turn(1 if name == 'r' else -1)
            groups = [g for _, g in roster.filters_for(self.game)]
            self.group = groups[(groups.index(self.group) + (1 if name == 'zr' else -1)) % len(groups)]
            self.focus, self.top_row = ('card', 0), 0
            return self.fill()
        if name in ('up', 'down', 'left', 'right'):
            return self.move(name)
        if kind == 'portal':
            if name == 'a':
                fig = self.on(i)
                if fig is None:
                    return
                if fig.kind == 'real':
                    self.error = self.real_toy(fig)
                elif i == 'small':
                    self.app.hub.remove_small(roster.GAME[self.game].small)
                else:
                    self.app.hub.remove(i)
            return
        if kind == 'item':
            if name == 'a' and i < len(self.extras):
                fig = self.extras[i]
                if fig.kind == 'real':
                    self.error = self.real_toy(fig)
                else:
                    self.app.hub.remove_item(fig)
            return
        if not self.list or kind == 'games':
            return
        item = self.list[i]
        if name in ('x', 'y'):                           # the upgrade path (Y: a swapper's bottom half)
            keys = roster.path_keys(item)
            if self.app.maxed and len(keys) > 'xy'.index(name):
                self.app.toggle_path(keys['xy'.index(name)][0])
        elif name == 'a':
            running = self.app.hub.snapshot()['running']
            if running and self.year(item) > roster.GAME[running].year:
                self.error = "%s doesn't work in %s" % (item.name, roster.GAME[running].name)
                return
            self.item = item
            if item.kind == 'pack':                      # goes next to the players: nothing to choose
                return self.app.drop(item, ('items',))
            if item.kind in ('vehicle', 'trapfile'):
                self.target = 'small'
            else:                                        # a free portal if there is one
                players = self.app.hub.snapshot()['players']
                self.target = players.index(None) if None in players else 0
            self.mode = 'pick'; self.darken(DARK)

    @staticmethod
    def year(item):
        """Which game a toy is from: older games can't use it."""
        return {'trapfile': 3, 'crystalfile': 5}.get(item.kind) or roster.first_year(item.id, item.variant)

    def turn(self, by):
        """The next or previous game's Skylanders. What's on the portals stays."""
        keys = [g.key for g in roster.GAMES]
        self.game = keys[(keys.index(self.game) + by) % len(keys)]
        self.group, self.top_row = None, 0
        if self.focus[0] != 'games':
            self.focus = ('card', 0)
        self.fill()

    def move(self, way):
        kind, i = self.focus
        small = roster.GAME[self.game].small
        if kind == 'games':                              # on the row of games: sideways changes the game
            if way in ('left', 'right'):
                self.turn(1 if way == 'right' else -1)
            elif way == 'down':
                self.focus = ('portal', 0)
            return
        if kind == 'item':
            if way in ('left', 'right'):
                self.focus = ('item', max(0, min(len(self.extras) - 1, i + (1 if way == 'right' else -1))))
            elif way == 'up':
                self.focus = ('portal', 'small' if small else 0)
            elif self.list:
                self.focus = ('card', self.top_row * COLS)
                self.keep()
            return
        if kind == 'portal':
            if way == 'up' and i != 'small':
                self.focus = ('games', 0)
                return
            if way == 'left' and i == 1: i = 0
            elif way == 'right' and i == 0: i = 1
            elif way == 'down':
                if i != 'small' and small: i = 'small'
                elif self.extras:
                    self.focus = ('item', 0)
                    return
                elif self.list:
                    self.focus = ('card', self.top_row * COLS + (COLS - 1 if i == 1 else 0))
                    return self.keep()
            elif way == 'up' and i == 'small': i = 0
            self.focus = ('portal', i)
            return
        if way == 'up' and i < COLS:
            self.focus = ('item', 0) if self.extras else ('portal', 'small' if small else 0 if i == 0 else 1)
            return
        j = i + {'up': -COLS, 'down': COLS, 'left': -1, 'right': 1}[way]
        if way in ('left', 'right') and j // COLS != i // COLS:
            return
        if way == 'down' and j >= len(self.list) and i // COLS < (len(self.list) - 1) // COLS:
            j = len(self.list) - 1                       # the last row is shorter
        if 0 <= j < len(self.list):
            self.focus = ('card', j)
        self.keep()

    def keep(self):
        """Scroll so the chosen card is in view."""
        i = min(self.focus[1], max(0, len(self.list) - 1)); self.focus = ('card', i)
        row = i // COLS
        self.top_row = max(min(self.top_row, row), row - self.rows() + 1, 0)

    def _press_pick(self, name):
        if name == 'b':
            return self.back()
        if name in ('left', 'right') and self.target != 'small':
            self.target = 0 if name == 'left' else 1
            self.error = ''
        elif name == 'a':
            fig = self.on(self.target)
            if fig is not None and fig.kind == 'real':
                self.error = self.real_toy(fig)
                return
            if self.item.kind == 'swap' and fig is not None and fig.top_entry and fig.bottom_entry:
                self.mode, self.half, self.error = 'half', 0, ''
                return
            self.put()

    def _press_half(self, name):
        if name == 'b':
            self.mode = 'pick'
        elif name in ('left', 'right', 'up', 'down'):
            self.half = max(0, min(2, self.half + (1 if name in ('right', 'down') else -1)))
        elif name == 'a':
            self.put()

    def put(self):
        """Put the chosen toy on the chosen portal (a digital one already there comes off by itself) and go back to the game."""
        app, item, t = self.app, self.item, self.target
        if item.kind in ('trapfile', 'crystalfile') and app.trap_in_use(item.path, app.hub.snapshot()):
            self.back()                                  # nothing to do: stay open and say why
            return app.hub.say('%s is already on the portal' % item.name)
        if item.kind == 'swap':
            fig = self.on(t)
            top, bottom = item, item
            if self.mode == 'half' and fig is not None and self.half:
                top, bottom = (item, fig.bottom_entry) if self.half == 1 else (fig.top_entry, item)
            if app.make_room(t, app.hub.snapshot()):
                app.build_state[t] = None
                app.add_swap(top, bottom, t, self.game)
        else:
            app.drop(item, ('small',) if t == 'small' else ('player', t, None))
        if app.opt['menu_closes']:
            self.close()
        else:
            self.back()

    def back(self):
        self.mode, self.error = 'list', ''
        self.darken(DIM)

    @staticmethod
    def real_toy(fig):
        return '%s is a real toy. Take it off your portal first' % fig.name

    def on(self, where):
        snap = self.app.hub.snapshot()
        return snap['small'][roster.GAME[self.game].small] if where == 'small' else snap['players'][where]

    # ---- drawing ------------------------------------------------------------------------------------
    def fill(self):
        self.list = roster.in_order([e for e in self.app.items(self.game) if e.matches(self.group)], self.app.sort)
        if self.focus[0] == 'card':
            self.keep()

    def sizes(self):
        """Heights that fit the game window: (portal height, small portal height, where the cards start)."""
        ph = max(self.px(150), min(self.px(236), int(self.H * .24)))
        sh = self.px(76) if roster.GAME[self.game].small else 0
        return ph, sh, self.px(TOP) + ph + (sh + self.px(8) if sh else 0) + (self.px(72) if self.extras else 0) + self.px(56)

    def rows(self):
        return max(1, (self.H - self.sizes()[2] - self.px(48)) // self.px(130))

    def draw(self, force=False):
        app, px, c = self.app, self.px, self.c
        snap = app.hub.snapshot()
        figs = snap['players'] + [snap['small'][roster.GAME[self.game].small]] if roster.GAME[self.game].small else snap['players']
        said = [m for t, m in snap['messages'] if time.time() - t < 5]
        cards = app.file_cards_sig(self.game)
        sig = (tuple((id(f), f.state, f.level, f.note, str(f.villain)) if f else None for f in figs), said[-1:], cards,
               tuple((id(f), f.name, f.state, f.note) for f in snap['items']))
        if sig == self.sig and not force:
            return
        if self.sig and cards != self.sig[2]:
            self.fill()                                  # a trap caught something, a crystal got its Imaginator
        self.sig = sig
        self.extras = snap['items']
        if self.focus[0] == 'item':                      # the one that was chosen may have come off
            n = len(self.extras)
            self.focus = ('item', min(self.focus[1], n - 1)) if n else ('portal', 0)
        elif self.focus[0] == 'card':
            self.keep()                                  # the row takes room from the cards
        if self.mode != 'list':                          # the toy that was in the way has been lifted off
            fig = self.on(self.target)
            if self.error and (fig is None or fig.kind != 'real'):
                self.error = ''
        c.delete('all'); self.spots = []
        W, H, m = self.W, self.H, px(16)
        c.create_line(0, 0, 0, H, fill='#2a3040')
        mark = self.photo(('mark', px(24)), lambda: art._game_image('app.png').resize((px(24), px(24))))
        self.draw_games()
        c.create_image(m, px(54), image=mark, anchor='w')
        c.create_text(m + px(34), px(54), text='EveryLander', font=self.f(13, 'semi'), fill=TEXT, anchor='w')
        wide = self.button_icon('r', W - m, px(54), anchor='e')
        self.button_icon('l', W - m - wide - px(8), px(54), anchor='e')
        ph, sh, cards_y = self.sizes()
        if self.mode == 'list':                          # (the question goes there while choosing)
            self.draw_filters(cards_y - px(32))
        self.draw_cards(cards_y)
        if self.extras:
            self.draw_extras(cards_y - px(114))
        self.draw_hints(said)
        if self.mode != 'list':                          # darken everything but the portals
            c.create_image(0, 0, image=self.photo(('dark', W, H), lambda: art.shade(W, H, 218)), anchor='nw')
            self.spots = []
        pw = (W - 2 * m - px(8)) // 2
        for p in (0, 1):
            self.draw_portal(p, snap['players'][p], m + p * (pw + px(8)), px(TOP), pw, ph, snap)
        if sh:
            self.draw_portal('small', figs[2], m, px(TOP) + ph + px(8), W - 2 * m, sh, snap)
        if self.mode != 'list':
            self.draw_question(px(TOP) + ph + (sh + px(8) if sh else 0) + px(24))
        elif self.error:
            self.draw_error(cards_y - px(44))

    def button_icon(self, name, x, y, size=22, anchor='w'):
        """The button to press, as printed on this player's controller. Returns how wide it is."""
        label = self.pads.label(self.pad, name)
        s = self.px(size); key = self.pad == 'keys'
        img = self.photo(('padbtn', label, s, key), lambda: art.pad_button(label, s, key))
        l, t, r, b = self.c.bbox(self.c.create_image(x, y, image=img, anchor=anchor))
        self.spot(l, t, r - l, b - t, lambda: self.press(self.pad, name))
        return img.width()

    def draw_games(self):
        """All the games along the top, the one being looked at underlined."""
        c, px, m = self.c, self.px, self.px(16)
        names = [(g.key, "Spyro's" if g.key == 'ssa' else g.name) for g in roster.GAMES]
        for size in (10, 9, 8):                          # as big as fits in one row
            wide = [self.f(size, 'semi').measure(n) for _, n in names]
            gap = (self.W - 2 * m - sum(wide)) / (len(names) - 1)
            if gap >= px(9):
                break
        x = m
        for (key, name), w in zip(names, wide):
            on = key == self.game
            self.spot(int(x) - px(4), 0, w + px(8), px(35), lambda key=key: self.go_to(key))
            c.create_text(int(x), px(18), text=name, font=self.f(size, 'semi'), fill=TEXT if on else SECOND, anchor='w')
            if on:
                c.create_line(int(x), px(33), int(x) + w, px(33), fill=ACCENT, width=px(2))
                if self.focus[0] == 'games':
                    self.outline(int(x) - px(6), px(5), w + px(12), px(26), px(8))
            x += w + gap
        c.create_line(0, px(35), self.W, px(35), fill=HAIRLINE)

    def draw_extras(self, y):
        """Also on the portal: each DLC pack or magic item. A on one takes it off."""
        c, px, m = self.c, self.px, self.px(16)
        c.create_text(m, y, text='Also on the portal', font=self.f(9), fill=SECOND, anchor='w')
        fnt, ic, h, gap = self.f(10, 'semi'), px(26), px(36), px(6)
        at = self.focus[1] if self.focus[0] == 'item' and self.mode == 'list' else -1
        room = self.W - 2 * m
        chips = []
        for i, fig in enumerate(self.extras):
            name = fig.name if fig.state == 'on' else '%s (%s)' % (fig.name, (fig.note or 'waiting').lower())
            end = px(26) if fig.kind != 'real' else 0    # room for the x
            most = room - ic - px(22) - end
            while fnt.measure(name) > most:
                name = name[:-2].rstrip() + '…'
            chips.append((name, ic + px(22) + fnt.measure(name) + end))
        first = 0                                        # start further along when the chosen one wouldn't fit
        while first < at and sum(w + gap for _, w in chips[first:at + 1]) - gap > room:
            first += 1
        x, left = m, len(chips) - first
        for i in range(first, len(chips)):
            name, w = chips[i]; fig = self.extras[i]; on = i == at
            if x + w > m + room:
                break
            c.create_image(x, y + px(10), image=self.photo(('extra', w, h, on), lambda: art.rounded_rect(w, h, px(8), '#232a38' if on else RAISED, HAIRLINE)), anchor='nw')
            key = fig.entry.key if fig.entry else ''
            pic = self.photo(('pack', key, ic), lambda: art.toy_photo('packs', key, ic)) if fig.entry and fig.entry.kind == 'pack' else None
            if pic:
                c.create_image(x + px(6) + ic // 2, y + px(10) + h // 2, image=pic)
            c.create_text(x + px(12) + ic, y + px(10) + h // 2, text=name, font=fnt, fill=TEXT if fig.state == 'on' else SECOND, anchor='w')
            if on:
                self.outline(x, y + px(10), w, h, px(8))
            self.spot(x, y + px(10), w, h, self.choose(('item', i)))
            if fig.kind != 'real':                       # the x from the main window; A in its place on the chosen one
                xc, yc, k = x + w - px(16), y + px(10) + h // 2, px(4)
                if on:
                    self.button_icon('a', x + w - px(6), yc, 20, anchor='e')
                else:
                    for s in (1, -1):
                        c.create_line(xc - k, yc - k * s, xc + k, yc + k * s, fill=SECOND, width=px(2), capstyle='round')
            x += w + gap; left -= 1
        hidden = first + left
        if hidden:
            c.create_text(self.W - m, y, text='%d more' % hidden, font=self.f(9), fill=SECOND, anchor='e')

    def draw_filters(self, y):
        c, px, m = self.c, self.px, self.px(16)
        fs = roster.filters_for(self.game)
        k = [g for _, g in fs].index(self.group)
        self.button_icon('zl', m, y); self.button_icon('zr', self.W - m, y, anchor='e')
        c.create_text(self.W // 2, y, text=fs[k][0], font=self.f(12, 'semi'), fill=TEXT)
        gap = px(10)
        for i in range(len(fs)):                         # which of the categories this is
            x = self.W // 2 + int((i - (len(fs) - 1) / 2) * gap); r = px(2)
            c.create_oval(x - r, y + px(15) - r, x + r, y + px(15) + r, fill=ACCENT if i == k else '#3a4152', outline='')

    def draw_cards(self, y0):
        c, px, app, m = self.c, self.px, self.app, self.px(16)
        if not self.list:
            text = {'Traps': 'No traps yet. Make one in the main window', 'Crystals': 'No crystals yet. Make one in the main window'}.get(self.group, 'Nothing here')
            return c.create_text(self.W // 2, y0 + px(40), text=text, font=self.f(10), fill=SECOND)
        gap = px(8); cw = (self.W - 2 * m - (COLS - 1) * gap) // COLS; face = px(76)
        ch = min(px(148), (self.H - y0 - px(48)) // self.rows() - gap)    # the rows share the height there is
        top = max(px(8), (ch - px(116)) // 2)            # picture, then the name under it
        first = self.top_row * COLS
        for i, e in enumerate(self.list[first:first + self.rows() * COLS], first):
            x = m + (i % COLS) * (cw + gap); y = y0 + (i // COLS - self.top_row) * (ch + gap)
            on = self.focus == ('card', i)
            img = self.photo(('ccard', cw, ch, on), lambda: art.rounded_rect(cw, ch, px(12), '#232a38' if on else RAISED))
            c.create_image(x, y, image=img, anchor='nw')
            self.spot(x, y, cw, ch, self.choose(('card', i)))
            c.create_image(x + cw // 2, y + top + face // 2, image=app.picture(e, face))
            stone = app.stone(e.element, px(20))
            if stone:
                off = int(face / 2 * .7071)
                c.create_image(x + cw // 2 + off, y + top + face // 2 + off, image=stone)
            fnt = self.f(10, 'semi'); lines = app.wrap(e.name, fnt, cw - px(12))[:2]
            for k, line in enumerate(lines):
                c.create_text(x + cw // 2, y + top + face + px(5) + k * px(15), text=line, font=fnt, fill=TEXT, anchor='n')
            if e.kind in ('trapfile', 'crystalfile') and len(lines) < 2:
                inside = getattr(e, 'villain_name', '') or getattr(e, 'imaginator', '') or 'Empty'
                c.create_text(x + cw // 2, y + top + face + px(30), text=inside, font=self.f(9), fill=SECOND)
            if on:
                self.outline(x, y, cw, ch, px(12))
                self.button_icon('a', x + cw - px(6), y + px(6), anchor='ne')
                keys = roster.path_keys(e) if app.maxed else []
                for k, (key, _) in enumerate(keys):      # the upgrade path, like the button in the main window
                    bottom = app.paths.get(key, False)
                    b, py = px(24), y + k * px(28)       # (a swapper's bottom half is under its top half)
                    pill = self.photo(('cpath', b), lambda: art.rounded_rect(b, b, px(6), '#262b38', '#4a5266'))
                    c.create_image(x + px(6), py + px(6), image=pill, anchor='nw')
                    self.button_icon('xy'[k], *((x + px(41), py + px(18)) if len(keys) > 1 else (x + px(18), y + px(42))), 18, anchor='center')
                    for row in (0, 1):
                        ry = py + px(13) + row * px(7)
                        for q in range(3):
                            rx = x + px(10) + q * px(6)
                            c.create_rectangle(rx, ry, rx + px(4), ry + px(4), outline='', fill=ACCENT if (row == 1) == bottom else '#4a5266')
        total = (len(self.list) - 1) // COLS + 1         # how far down the list this is
        if total > self.rows():
            h = self.rows() * (ch + gap) - gap; bar = max(px(24), h * self.rows() // total)
            by = y0 + (h - bar) * self.top_row // (total - self.rows())
            c.create_line(self.W - px(6), by, self.W - px(6), by + bar, fill='#3a4152', width=px(3), capstyle='round')

    def outline(self, x, y, w, h, r, colour=ACCENT):
        self.c.create_image(x, y, image=self.photo(('ring', w, h, r, colour), lambda: art.ring(w, h, r, colour, self.px(2))), anchor='nw')

    def draw_portal(self, p, fig, x, y, w, h, snap):
        c, px, app = self.c, self.px, self.app
        picking = self.mode != 'list'
        chosen = self.target == p if picking else self.focus == ('portal', p)
        if picking and (p == 'small') != (self.target == 'small'):
            dim = .25                                    # this toy can't go there
        else:
            dim = .42 if p == 'small' else 1.0 if fig or (picking and chosen) else .6
        bad = bool(self.error) and chosen
        colour = NEGATIVE if bad else ACCENT
        glow = colour if picking and chosen else roster.ELEMENTS[fig.element][0] if fig and fig.element in roster.ELEMENTS and dim > .3 else None
        hue = 70 if p == 'small' else (0, -135)[p]
        bg = self.photo(('cportal', p, w, h, glow, dim), lambda: art.portal_background(w, h, hue=hue, glow=glow, brightness=dim, radius=px(12), hairline=HAIRLINE, swirl=.7 if p == 'small' else .48))
        c.create_image(x, y, image=bg, anchor='nw')
        if not picking:
            self.spot(x, y, w, h, self.choose(('portal', p)))
        elif self.mode == 'pick' and (p == 'small') == (self.target == 'small'):
            self.spot(x, y, w, h, self.choose(target=p, error=''))
        if chosen:
            self.outline(x, y, w, h, px(12), colour)
        if p == 'small':
            return self.draw_small(fig, x, y, w, h, chosen, picking)
        c.create_text(x + px(12), y + px(18), text='Player %d' % (p + 1), font=self.f(10, 'semi'), fill=TEXT, anchor='w')
        if fig is None:
            c.create_text(x + w // 2, y + int(h * .72), text='Put it here' if picking and chosen else 'Empty', font=self.f(12, 'semi'), fill=TEXT if picking else SECOND)
        else:
            if fig.kind == 'real':
                c.create_text(x + w - px(12), y + px(18), text='Real toy', font=self.f(9), fill=SECOND, anchor='e')
            size = max(px(56), h - px(126))
            c.create_image(x + w // 2, y + px(32) + size // 2, image=app.figure_picture(fig, size))
            fnt = self.f(11, 'semi'); name = fig.name
            while fnt.measure(name) > w - px(16):
                name = name[:-2].rstrip() + '…'
            c.create_text(x + w // 2, y + h - px(66), text=name, font=fnt, fill=TEXT)
            line = {'loading': 'Putting it on', 'waiting': fig.note or 'Waiting', 'error': 'Problem'}.get(fig.state) or app.level_line(fig, snap)
            c.create_text(x + w // 2, y + h - px(47), text=line, font=self.f(9), fill=SECOND)
        if chosen and not bad and self.mode != 'half':
            text = ('Swap' if fig else 'Put on') if picking else 'Take off' if fig and fig.kind != 'real' else ''
            if picking and fig and fig.kind == 'real':
                text = ''
            if text:
                self.hint(x + w // 2, y + h - px(20), 'a', text)

    def draw_small(self, fig, x, y, w, h, chosen, picking):
        c, px = self.c, self.px
        what = roster.GAME[self.game].small
        tx = x + px(14)
        if fig:
            c.create_image(x + px(8) + (h - px(16)) // 2, y + h // 2, image=self.app.figure_picture(fig, h - px(16)))
            tx = x + h + px(4)
        c.create_text(tx, y + h // 2 - px(9), text=fig.name if fig else what.capitalize(), font=self.f(11, 'semi'), fill=TEXT, anchor='w')
        sub = ((fig.villain or {}).get('name') or 'No villain in it') if fig and what == 'trap' else ('Real toy' if fig.kind == 'real' else 'On the portal') if fig else 'Empty'
        c.create_text(tx, y + h // 2 + px(10), text=sub, font=self.f(9), fill=SECOND, anchor='w')
        if chosen and not self.error and (picking or fig) and not (fig and fig.kind == 'real'):
            self.hint(x + w - px(60), y + h // 2, 'a', ('Swap' if fig else 'Put on') if picking else 'Take off')

    def hint(self, x, y, button, text):
        """A button icon and what it does, centred on x."""
        fnt = self.f(10, 'semi'); w = self.hint_width(button, text)
        icon = self.button_icon(button, x - w // 2, y, 20)
        self.c.create_text(x - w // 2 + icon + self.px(8), y, text=text, font=fnt, fill=TEXT, anchor='w')
        self.spot(x - w // 2, y - self.px(14), w, self.px(28), lambda: self.press(self.pad, button))

    def hint_width(self, button, text):
        label, key, s = self.pads.label(self.pad, button), self.pad == 'keys', self.px(20)
        icon = self.photo(('padbtn', label, s, key), lambda: art.pad_button(label, s, key)).width()
        return icon + self.px(8) + self.f(10, 'semi').measure(text)

    def draw_question(self, y):
        c, px, W = self.c, self.px, self.W
        if self.error:
            return self.draw_error(y - px(8))
        if self.mode == 'half':
            c.create_text(W // 2, y, text='Which half of %s?' % self.item.name, font=self.f(14, 'semi'), fill=TEXT)
            w = (W - px(48)) // 3
            for i, text in enumerate(('Both halves', 'Just the top', 'Just the bottom')):
                on = i == self.half; x = px(16) + i * (w + px(8))
                self.spot(x, y + px(24), w, px(40), self.choose(half=i))
                img = self.photo(('half', w, on), lambda on=on: art.rounded_rect(w, px(40), px(8), '#232a38' if on else RAISED))
                c.create_image(x, y + px(24), image=img, anchor='nw')
                c.create_text(x + w // 2, y + px(44), text=text, font=self.f(10, 'semi'), fill=TEXT if on else SECOND)
                if on:
                    self.outline(x, y + px(24), w, px(40), px(8))
            y += px(68)
        else:
            q = 'Put %s on the small portal?' if self.target == 'small' else 'Which portal should %s go on?'
            c.create_text(W // 2, y + px(4), text=q % self.item.name, font=self.f(13, 'semi'), fill=TEXT, width=W - px(32), justify='center')
        c.create_image(W // 2, y + px(78), image=self.app.picture(self.item, px(84)))
        self.hint(W // 2 - px(60), y + px(144), 'a', 'Choose'); self.hint(W // 2 + px(60), y + px(144), 'b', 'Back')

    def draw_error(self, y):
        """A real toy is in the way: only the player can lift that one off."""
        c, px, W = self.c, self.px, self.W
        w = W - px(32); fnt = self.f(11, 'semi')
        lines = self.app.wrap(self.error, fnt, w - px(32)); h = px(24) + len(lines) * px(20)
        c.create_image(px(16), y, image=self.photo(('err', w, h), lambda: art.rounded_rect(w, h, px(10), '#3a1d22', NEGATIVE)), anchor='nw')
        for i, line in enumerate(lines):
            c.create_text(W // 2, y + px(22) + i * px(20), text=line, font=fnt, fill=TEXT)
        if self.mode != 'list':
            self.hint(W // 2 - px(60), y + h + px(28), 'a', 'Try again'); self.hint(W // 2 + px(60), y + h + px(28), 'b', 'Back')

    def draw_hints(self, said):
        c, px, m = self.c, self.px, self.px(16)
        y = self.H - px(24)
        c.create_rectangle(1, self.H - px(48), self.W, self.H, fill=CARD, outline='')
        w = self.hint_width('b', 'Back to game')
        self.hint(self.W - m - w // 2, y, 'b', 'Back to game')
        if not said:
            return
        text = said[-1].rstrip('.')
        fnt = self.f(9); room = self.W - 2 * m - w - px(16)
        while fnt.measure(text) > room:
            text = text[:-2].rstrip() + '…'
        c.create_text(m, y, text=text, font=fnt, fill=TEXT, anchor='w')
