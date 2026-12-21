"""The compact EveryLander: slides in over the game from the right when someone clicks the right stick, so a
Skylander can be changed without leaving Cemu. Worked entirely with the controller; while it's open the game
doesn't hear any controller."""
import ctypes, time, tkinter as tk
from ctypes import wintypes
import win32gui, win32process
import art, roster

_U = ctypes.windll.user32
PAGE = '#0b0d14'; CARD = '#11141c'; RAISED = '#1a1e28'; HAIRLINE = '#1d2029'
TEXT = '#eef0f5'; SECOND = '#a3a9b8'; MUTED = '#7a8296'; ACCENT = '#3cc9b4'; NEGATIVE = '#e5484d'
COLS = 3
OPEN_TIME, CLOSE_TIME, DARK = .22, .16, .66


def _float(win):
    """Keep a window over the game without ever taking the game's focus. Returns its window handle."""
    win.update_idletasks()
    h = _U.GetParent(win.winfo_id()) or win.winfo_id()
    _U.SetWindowLongW(h, -20, _U.GetWindowLongW(h, -20) | 0x08000000 | 0x80 | 0x80000)   # NOACTIVATE | TOOLWINDOW | LAYERED
    return h


class Compact:
    TOPMOST = -1

    def __init__(self, app, pads):
        self.app, self.pads = app, pads
        self.px, self.f, self.photo = app.px, app.f, app.photo
        self.pad = None                                 # the controller that opened it
        self.is_open = False
        self.waiting_release = None                     # closed, but its button is still held: the game waits too
        self.mode = 'list'                              # list | pick (which portal) | half (Swap Force: which half)
        self.group = None; self.focus = ('card', 0); self.top_row = 0
        self.target = 0; self.half = 0; self.error = ''
        self.item = None; self.list = []; self.game = 'giants'
        self.sig = None; self.anim = 0; self.looked = 0
        # both windows exist from the start and stay hidden, so opening never makes a window grab the focus
        self.dark = self._window('#04050a'); self.win = self._window(PAGE)
        self.c = tk.Canvas(self.win, bg=PAGE, highlightthickness=0); self.c.pack(fill='both', expand=True)
        self.dark_h, self.win_h = _float(self.dark), _float(self.win)
        for h in (self.dark_h, self.win_h):
            _U.ShowWindow(h, 0)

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
        return (x, y, r, b) if r > 200 and b > 200 else None

    @staticmethod
    def in_front(cemu):
        fg = win32gui.GetForegroundWindow()
        return bool(fg) and win32process.GetWindowThreadProcessId(fg)[1] == win32process.GetWindowThreadProcessId(cemu)[1]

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
        self.W, self.H = min(self.px(440), int(w * .6)), h
        self.fill()
        self.dark.geometry('%dx%d+%d+%d' % (w, h, x, y))
        self.dark_h, self.win_h = _float(self.dark), _float(self.win)
        self.c.config(width=self.W, height=self.H)
        self.draw(force=True)
        self.place(0.0)
        self.win.update_idletasks()
        for win in (self.dark_h, self.win_h):
            _U.SetWindowPos(win, self.TOPMOST, 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40)     # no size, move or activate; show
        self.animate(0.0, 1.0, OPEN_TIME)

    def close(self):
        if not self.is_open:
            return
        self.is_open = False
        self.waiting_release = self.pad                 # B closed it: the game mustn't see that same press
        self.darken(False)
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
        self.win.geometry('%dx%d+%d+%d' % (self.W, self.H, x + w - self.W + int((1 - t) * self.px(120)), y))
        self.win.attributes('-alpha', t)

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

    def darken(self, on):
        """Fade the game behind to dark (choosing a portal) or back."""
        self.dark_to = DARK if on else 0.0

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
            if time.time() - self.looked > .15:
                self.looked = time.time(); self.draw()

    # ---- the controller -----------------------------------------------------------------------------
    def press(self, pad, name):
        if pad != self.pad:
            return
        if name == 'r3':
            return self.close()
        getattr(self, '_press_' + self.mode)(name)
        if self.is_open:
            self.draw(force=True)

    def _press_list(self, name):
        kind, i = self.focus
        if name == 'b':
            return self.close()
        if name in ('l', 'r', 'zl', 'zr'):
            groups = [g for _, g in roster.filters_for(self.game)]
            self.group = groups[(groups.index(self.group) + (1 if name in ('r', 'zr') else -1)) % len(groups)]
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
        if not self.list:
            return
        item = self.list[i]
        if name == 'x' and item.kind == 'char' and self.app.maxed:
            self.app.toggle_path(item)
        elif name == 'a':
            self.item, self.error = item, ''
            if item.kind == 'pack':                      # goes next to the players: nothing to choose
                return self.app.drop(item, ('items',))
            if item.kind in ('vehicle', 'trapfile'):
                self.target = 'small'
            else:                                        # a free portal if there is one
                players = self.app.hub.snapshot()['players']
                self.target = players.index(None) if None in players else 0
            self.mode = 'pick'; self.darken(True)

    def move(self, way):
        self.error = ''
        kind, i = self.focus
        small = roster.GAME[self.game].small
        if kind == 'portal':
            if way == 'left' and i == 1: i = 0
            elif way == 'right' and i == 0: i = 1
            elif way == 'down':
                if i != 'small' and small: i = 'small'
                elif self.list:
                    self.focus = ('card', self.top_row * COLS + (COLS - 1 if i == 1 else 0))
                    return self.keep()
            elif way == 'up' and i == 'small': i = 0
            self.focus = ('portal', i)
            return
        if way == 'up' and i < COLS:
            self.focus = ('portal', 'small' if small else 0 if i == 0 else 1)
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
        """Put the chosen toy on the chosen portal; a digital one already there comes off by itself."""
        app, item, t = self.app, self.item, self.target
        if item.kind == 'swap':
            fig = self.on(t)
            top, bottom = item, item
            if self.mode == 'half' and fig is not None and self.half:
                top, bottom = (item, fig.bottom_entry) if self.half == 1 else (fig.top_entry, item)
            if app.make_room(t, app.hub.snapshot()):
                app.build_state[t] = None
                app.hub.add_swap(top, bottom, t, self.game, app.maxed)
        else:
            app.drop(item, ('small',) if t == 'small' else ('player', t, None))
        self.back()

    def back(self):
        self.mode, self.error = 'list', ''
        self.darken(False)

    @staticmethod
    def real_toy(fig):
        return '%s is a real toy. Take it off your portal first' % fig.name

    def on(self, where):
        snap = self.app.hub.snapshot()
        return snap['small'][roster.GAME[self.game].small] if where == 'small' else snap['players'][where]

    # ---- drawing ------------------------------------------------------------------------------------
    def fill(self):
        self.list = [e for e in self.app.items(self.game) if e.matches(self.group)]
        if self.focus[0] == 'card':
            self.keep()

    def sizes(self):
        """Heights that fit the game window: (portal height, small portal height, where the cards start)."""
        ph = max(self.px(150), min(self.px(236), int(self.H * .24)))
        sh = self.px(76) if roster.GAME[self.game].small else 0
        return ph, sh, self.px(56) + ph + (sh + self.px(8) if sh else 0) + self.px(56)

    def rows(self):
        return max(1, (self.H - self.sizes()[2] - self.px(48)) // self.px(136))

    def draw(self, force=False):
        app, px, c = self.app, self.px, self.c
        snap = app.hub.snapshot()
        figs = snap['players'] + [snap['small'][roster.GAME[self.game].small]] if roster.GAME[self.game].small else snap['players']
        said = [m for t, m in snap['messages'] if time.time() - t < 5]
        cards = app.file_cards_sig(self.game)
        sig = (tuple((id(f), f.state, f.level, f.note, str(f.villain)) if f else None for f in figs), said[-1:], cards)
        if sig == self.sig and not force:
            return
        if self.sig and cards != self.sig[2]:
            self.fill()                                  # a trap caught something, a crystal got its Imaginator
        self.sig = sig
        if self.mode != 'list':                          # the toy that was in the way has been lifted off
            fig = self.on(self.target)
            if self.error and (fig is None or fig.kind != 'real'):
                self.error = ''
        c.delete('all')
        W, H, m = self.W, self.H, px(16)
        c.create_line(0, 0, 0, H, fill='#2a3040')
        mark = self.photo(('mark', px(24)), lambda: art._game_image('app.png').resize((px(24), px(24))))
        c.create_image(m, px(28), image=mark, anchor='w')
        c.create_text(m + px(34), px(28), text='EveryLander', font=self.f(13, 'semi'), fill=TEXT, anchor='w')
        c.create_text(W - m, px(28), text=roster.GAME[self.game].name, font=self.f(10), fill=SECOND, anchor='e')
        ph, sh, cards_y = self.sizes()
        if self.mode == 'list':                          # (the question goes there while choosing)
            self.draw_filters(cards_y - px(32))
        self.draw_cards(cards_y)
        self.draw_hints(said)
        if self.mode != 'list':                          # darken everything but the portals
            c.create_image(0, 0, image=self.photo(('dark', W, H), lambda: art.shade(W, H, 218)), anchor='nw')
        pw = (W - 2 * m - px(8)) // 2
        for p in (0, 1):
            self.draw_portal(p, snap['players'][p], m + p * (pw + px(8)), px(56), pw, ph, snap)
        if sh:
            self.draw_portal('small', figs[2], m, px(56) + ph + px(8), W - 2 * m, sh, snap)
        if self.mode != 'list':
            self.draw_question(px(56) + ph + (sh + px(8) if sh else 0) + px(24))
        elif self.error:
            self.draw_error(px(56) + ph + (sh + px(8) if sh else 0) + px(12))

    def button_icon(self, name, x, y, size=22, anchor='w'):
        """The button to press, as printed on this player's controller. Returns how wide it is."""
        label = self.pads.label(self.pad, name)
        s = self.px(size)
        img = self.photo(('padbtn', label, s), lambda: art.pad_button(label, s))
        self.c.create_image(x, y, image=img, anchor=anchor)
        return img.width()

    def draw_filters(self, y):
        c, px, m = self.c, self.px, self.px(16)
        fs = roster.filters_for(self.game)
        k = [g for _, g in fs].index(self.group)
        self.button_icon('l', m, y); self.button_icon('r', self.W - m, y, anchor='e')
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
                if e.kind == 'char' and app.maxed:       # the upgrade path, like the button in the main window
                    bottom = app.paths.get(e.file_key, False)
                    b = px(24)
                    pill = self.photo(('cpath', b), lambda: art.rounded_rect(b, b, px(6), '#262b38', '#4a5266'))
                    c.create_image(x + px(6), y + px(6), image=pill, anchor='nw')
                    self.button_icon('x', x + px(18), y + px(42), 18, anchor='center')
                    for row in (0, 1):
                        ry = y + px(13) + row * px(7)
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
        fnt = self.f(10, 'semi'); w = self.px(28) + fnt.measure(text)
        self.button_icon(button, x - w // 2, y, 20)
        self.c.create_text(x - w // 2 + self.px(28), y, text=text, font=fnt, fill=TEXT, anchor='w')

    def draw_question(self, y):
        c, px, W = self.c, self.px, self.W
        if self.error:
            return self.draw_error(y - px(8))
        if self.mode == 'half':
            c.create_text(W // 2, y, text='Which half of %s?' % self.item.name, font=self.f(14, 'semi'), fill=TEXT)
            w = (W - px(48)) // 3
            for i, text in enumerate(('Both halves', 'Just the top', 'Just the bottom')):
                on = i == self.half; x = px(16) + i * (w + px(8))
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
        w = self.f(10, 'semi').measure('Back to game') + px(28)
        self.hint(self.W - m - w // 2, y, 'b', 'Back to game')
        text = said[-1].rstrip('.') if said else 'Move with the stick'
        fnt = self.f(9); room = self.W - 2 * m - w - px(16)
        while fnt.measure(text) > room:
            text = text[:-2].rstrip() + '…'
        c.create_text(m, y, text=text, font=fnt, fill=TEXT if said else MUTED, anchor='w')
