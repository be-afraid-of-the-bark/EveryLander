"""Using the main window with a controller: the stick moves a highlight from button to button (each shows the button
to press), and picking a Skylander darkens everything except the portals to ask where it should go."""
import os
import win32api, win32gui, win32process
import art, compact, roster

TEXT, SECOND, ACCENT, NEGATIVE = compact.TEXT, compact.SECOND, compact.ACCENT, compact.NEGATIVE
KEYS = {'a': 0x0D, 'b': 0x1B, 'left': 0x25, 'up': 0x26, 'right': 0x27, 'down': 0x28}


class _Held:
    """Stands in for the picture that follows the mouse when dragging: with a controller there is none."""
    @staticmethod
    def destroy():
        pass


def ours_in_front():
    fg = win32gui.GetForegroundWindow()
    return fg if fg and win32process.GetWindowThreadProcessId(fg)[1] == os.getpid() else 0


class PadNav:
    def __init__(self, app):
        self.app = app
        self.spots = {}                                   # canvas -> {name: (box, what pressing it does, highlight colour)}
        self.at = None                                    # (canvas, name) of the highlighted one
        self.box = (0, 0, 0, 0)                           # where that was on the screen
        self.on = False                                   # only highlighted while a controller is being used
        self.pad = 0
        self.lit = None
        self.pick = None                                  # dict(item, targets, i, error) while choosing a portal
        self.shaded = []                                  # what is darkened while choosing
        self.dark = 0
        app.root.bind_all('<Motion>', self.mouse, add='+')

    # ---- what can be pressed --------------------------------------------------------------------------
    def clear(self, canvas):
        self.spots[canvas] = {}

    def add(self, canvas, name, box, press, colour=ACCENT):
        self.spots.setdefault(canvas, {})[name] = (box, press, colour)

    def places(self):
        """Every spot on the screen right now: (canvas, name, box on the screen)."""
        app = self.app
        self.spots = {c: s for c, s in self.spots.items() if c.winfo_exists()}
        top, bottom = app.list_canvas.winfo_rooty(), app.list_canvas.winfo_rooty() + app.list_canvas.winfo_height()
        for c, spots in self.spots.items():
            if not c.winfo_ismapped() or (app.popup and not str(c).startswith(str(app.popup))):
                continue
            x, y = c.winfo_rootx(), c.winfo_rooty()
            for name, (b, _, _) in spots.items():
                box = (x + b[0], y + b[1], x + b[2], y + b[3])
                if c.master is app.grid and (box[3] < top + 20 or box[1] > bottom - 20):
                    continue                              # a card that's scrolled out of view
                yield c, name, box

    def find(self):
        """The highlighted spot; if it's gone, the nearest one to where it was."""
        if self.at and self.at[0].winfo_exists() and self.at[1] in self.spots.get(self.at[0], {}) and \
                (not self.app.popup or str(self.at[0]).startswith(str(self.app.popup))):
            return self.at
        best = min(self.places(), key=lambda s: abs(s[2][0] - self.box[0]) + abs(s[2][1] - self.box[1]), default=None)
        self.at = best[:2] if best else None
        return self.at

    def start(self):
        """Where the highlight begins: the first Skylander in the list."""
        cards = [w for w in self.app.grid.winfo_children() if self.spots.get(w)]
        if self.at is None and cards:
            self.at = (cards[0], 'card')

    # ---- the highlight --------------------------------------------------------------------------------
    def mouse(self, e):
        if (e.x_root, e.y_root) != getattr(self, 'mouse_at', None):
            moved, self.mouse_at = hasattr(self, 'mouse_at'), (e.x_root, e.y_root)
            if moved and self.on and not self.pick:
                self.on = False; self.show()

    def icon(self, c, name, x, y, size=20, anchor='center'):
        label = self.app.pads.label(self.pad, name); s = self.app.px(size)
        img = self.app.photo(('padbtn', label, s), lambda: art.pad_button(label, s))
        c.create_image(x, y, image=img, anchor=anchor, tags='pad')
        return img.width()

    def show(self):
        """Draw the highlight and its button icon where the controller is pointing."""
        app, px = self.app, self.app.px
        if self.lit and self.lit.winfo_exists():
            self.lit.delete('pad')
            if self.lit.master is app.grid and not (self.on and self.at and self.at[0] is self.lit):
                self.lit.event_generate('<Leave>')
        self.lit = None
        for c in self.shaded:
            if c.winfo_exists():
                c.delete('pad')
        self.shaded = []
        app.tabs.delete('padtabs')
        if not self.on:
            return
        if self.pick:
            return self.show_pick()
        if not self.find():
            return
        c, name = self.at
        x0, y0, x1, y1 = (int(v) for v in self.spots[c][name][0]); colour = self.spots[c][name][2]
        W, H = c.winfo_width(), c.winfo_height()
        if c.master is app.grid:
            self.scroll_to(c)
            c.event_generate('<Enter>', x=W // 2, y=H - 4)
        self.box = (c.winfo_rootx() + x0, c.winfo_rooty() + y0, c.winfo_rootx() + x1, c.winfo_rooty() + y1)
        self.lit = c
        w, h = x1 - x0, y1 - y0
        r = px(12) if c.master is app.grid else px(8)
        c.create_image(x0, y0, image=app.photo(('ring', w, h, r, colour), lambda: art.ring(w, h, r, colour, px(2))), anchor='nw', tags='pad')
        if c.master is app.grid:
            item = c._item
            self.icon(c, 'a', W - px(16), H - px(38), 22)
            if c._paths:
                self.icon(c, 'x', px(19), px(43 if len(c._paths) > 1 else 46), 18)     # under the path button
                if len(c._paths) > 1:
                    self.icon(c, 'y', px(19), px(69), 18)     # above the bottom half's
            elif item.kind in ('trapfile', 'crystalfile'):
                self.icon(c, 'y', W - px(16), px(38), 18)
                if item.kind == 'crystalfile':
                    self.icon(c, 'x', px(16), px(38), 18)
        else:
            s = px(18)
            self.icon(c, 'a', max(s // 2, min(W - s // 2, x1 - px(2))), max(s // 2, min(H - s // 2, y0 + px(3))), 18)
        if not app.popup:                                 # which buttons change the game tab
            t = app.tabs; y = int(t.cget('height')) // 2 - px(2)
            for name, x, anchor in (('l', t.winfo_width() - px(44), 'e'), ('r', t.winfo_width(), 'e')):
                label = app.pads.label(self.pad, name)
                t.create_image(x, y, image=app.photo(('padbtn', label, px(20)), lambda: art.pad_button(label, px(20))), anchor=anchor, tags='padtabs')

    def scroll_to(self, card):
        lc, y, h = self.app.list_canvas, card.winfo_y(), card.winfo_height()
        total, seen, top = max(1, self.app.grid.winfo_height()), lc.winfo_height(), lc.canvasy(0)
        if y < top:
            lc.yview_moveto(y / total)
        elif y + h > top + seen:
            lc.yview_moveto((y + h - seen) / total)
        lc.update_idletasks()

    # ---- moving ---------------------------------------------------------------------------------------
    def move(self, way):
        app = self.app
        if not self.find():
            return
        c, name = self.at
        if c.master is app.grid:                          # inside the list: card by card, also ones out of view
            cards = [w for w in app.grid.winfo_children() if self.spots.get(w)]
            i, cols = cards.index(c), 3
            j = i + {'up': -cols, 'down': cols, 'left': -1, 'right': 1}[way]
            if way == 'down' and j >= len(cards) and i // cols < (len(cards) - 1) // cols:
                j = len(cards) - 1
            if 0 <= j < len(cards) and (way in ('up', 'down') or j // cols == i // cols):
                self.at = (cards[j], 'card')
                return
            if way in ('down', 'right'):
                return
        a = self.box; best = None
        top_row = way in ('up', 'down') and not app.popup and c is not app.header and self.spots.get(app.header)
        for c2, n2, b in self.places():
            if top_row and (c is app.tabs) != (c2 is app.tabs) and c2 is not app.header:
                continue                                  # Start and Game folder are on the way: never skip past them
            if (c2, n2) == self.at or (c.master is app.grid and c2.master is app.grid):
                continue
            if way in ('left', 'right') and c2 is not c and (c2.winfo_rooty() + c2.winfo_height() <= c.winfo_rooty() or
                                                             c.winfo_rooty() + c.winfo_height() <= c2.winfo_rooty()):
                continue                                  # sideways stays level: never up into the tabs
            along = {'up': a[1] - b[3], 'down': b[1] - a[3], 'left': a[0] - b[2], 'right': b[0] - a[2]}[way]
            if along < -app.px(8):                        # (a few pixels of overlap is still "next to")
                continue
            lo, hi = (0, 2) if way in ('up', 'down') else (1, 3)
            aside = max(0, b[lo] - a[hi], a[lo] - b[hi])
            off = abs((a[lo] + a[hi]) - (b[lo] + b[hi])) / 2
            score = max(0, along) + 2.5 * aside + .15 * off
            if best is None or score < best[0]:
                best = (score, c2, n2)
        if best:
            self.at = best[1:]

    def press(self, pad, name):
        app, front = self.app, ours_in_front()
        if not front or name == 'r3':
            return
        self.pad = pad
        if win32gui.GetClassName(front) == '#32770':      # one of Windows' own windows (a question, a folder choice)
            if name in KEYS:
                win32api.keybd_event(KEYS[name], 0, 0, 0); win32api.keybd_event(KEYS[name], 0, 2, 0)
            return
        first = not self.on
        self.on = True; self.start()
        if self.pick:
            self.press_pick(name)
        elif first and name not in ('l', 'r', 'zl', 'zr'):
            pass                                          # the first press only brings the highlight up
        elif app.popup and name == 'b':
            app.close_popup()
        elif app.popup and name not in KEYS:
            pass
        elif name in ('l', 'r'):
            keys = [g.key for g in roster.GAMES]
            app.set_game(keys[(keys.index(app.game) + (1 if name == 'r' else -1)) % len(keys)])
            self.at = None; self.start()
        elif name in ('zl', 'zr'):
            groups = [g for _, g in roster.filters_for(app.game)]
            app.set_group(groups[(groups.index(app.group) + (1 if name == 'zr' else -1)) % len(groups)])
            self.at = None; self.start()
        elif name in ('up', 'down', 'left', 'right'):
            self.move(name)
        elif self.find():
            c, spot = self.at
            item = getattr(c, '_item', None) if c.winfo_exists() else None
            if name == 'a':
                act = self.spots[c][spot][1]
                if c is app.header:                       # may open a window: the controller has to keep working in it
                    app.root.after(1, act)
                else:
                    act()
            elif item and name in ('x', 'y') and len(c._paths) > 'xy'.index(name):       # (Y: a swapper's bottom half)
                app.press_path_switch(c._paths['xy'.index(name)])
            elif item and name == 'x' and item.kind == 'crystalfile':
                app.rename_crystal(item)
            elif item and name == 'y' and item.kind in ('trapfile', 'crystalfile'):
                app.root.after(1, lambda: app.delete_trap(item))     # (asks first, in a window of its own)
        app.root.update_idletasks()
        self.show()

    # ---- choosing a portal ----------------------------------------------------------------------------
    def choose(self, item):
        """A on a Skylander: darken everything but the portals and ask which one it should go on."""
        app = self.app
        if item.kind == 'pack':
            return app.drop(item, ('items',))
        players = app.hub.snapshot()['players']
        free = players.index(None) if None in players else 0
        if item.kind in ('vehicle', 'trapfile'):
            targets, i = [('small',)], 0
        elif item.kind == 'swap':
            targets, i = [('player', p, h) for p in (0, 1) for h in ('top', 'bottom')], free * 2
        else:
            targets, i = [('player', p, None) for p in (0, 1)], free
        self.pick = dict(item=item, targets=targets, i=i, error='')
        self.dark = 80; app.root.after(25, self.darker)
        self.aim()

    def darker(self):
        """The rest of the window fades to dark in a few steps."""
        if self.pick and self.dark < 215:
            self.dark = min(215, self.dark + 45)
            self.show()
            self.app.root.after(25, self.darker)

    def aim(self):
        p = self.pick
        self.app.drag = dict(item=p['item'], x=0, y=0, ghost=_Held, over=p['targets'][p['i']], pad=True)
        self.app.redraw(force=True)

    def cancel(self):
        if self.pick:
            self.pick = None; self.app.drag = None
            self.app.search_box.config(bg=compact.RAISED, fg=compact.MUTED if self.app.ph else TEXT)
            self.app.redraw(force=True)

    def press_pick(self, name):
        p, app = self.pick, self.app
        if name == 'b':
            return self.cancel()
        if name in ('left', 'right', 'up', 'down'):
            n = len(p['targets']); p['error'] = ''
            if name in ('left', 'right') and n > 1:
                half = p['i'] % 2 if n == 4 else 0
                p['i'] = (0 if name == 'left' else n // 2) + half
            elif n == 4:
                p['i'] = p['i'] // 2 * 2 + (name == 'down')
            return self.aim()
        if name != 'a':
            return
        target, item = p['targets'][p['i']], p['item']
        fig = app.on_target(target)
        if fig is not None and fig.kind == 'real':
            p['error'] = compact.Compact.real_toy(fig)
            return
        self.cancel()
        app.drop(item, target)
        app.redraw(force=True)
        if item.kind == 'swap':                           # its other half, or Put on portal
            self.at = (app.portals[target[1]], 'Put on portal')

    def show_pick(self):
        app, px, c, p = self.app, self.app.px, self.app.header, self.pick
        target = p['targets'][p['i']]
        small = target[0] == 'small'
        lit = [app.small_c] if small else app.portals
        top, bottom = app.list_canvas.winfo_rooty(), app.list_canvas.winfo_rooty() + app.list_canvas.winfo_height()
        cards = [k for k in app.grid.winfo_children() if k.winfo_rooty() < bottom and k.winfo_rooty() + k.winfo_height() > top]
        for k in [app.tabs, app.header, app.list_top, app.items_c, app.small_c] + app.portals + cards:
            if k not in lit and k.winfo_ismapped():
                w, h = k.winfo_width(), k.winfo_height()
                k.create_image(0, 0, image=app.photo(('dark', w, h, self.dark), lambda: art.shade(w, h, self.dark)), anchor='nw', tags='pad')
                self.shaded.append(k)
        app.search_box.config(bg='#0b0c11', fg='#23262f')
        W, H = c.winfo_width(), int(c.cget('height'))
        c.create_image(0, 0, image=app.photo(('dark', W, H, 200), lambda: art.shade(W, H, 200)), anchor='nw', tags='pad')
        fig = app.on_target(target)
        if p['error'] and (fig is None or fig.kind != 'real'):
            p['error'] = ''                               # it has been lifted off
        q = p['error'] or ('Put %s on the small portal?' if small else 'Which half should %s be?' if item_is_swap(p['item'])
                           else 'Which portal should %s go on?') % p['item'].name
        y = int(c.cget('height')) // 2
        fnt = app.f(15, 'semi')
        c.create_text(0, y, text=q, font=fnt, fill='#ff8a84' if p['error'] else TEXT, anchor='w', tags='pad')
        x = fnt.measure(q) + px(32)
        verb = 'Try again' if p['error'] else 'Swap' if fig and not item_is_swap(p['item']) else 'Put it here'
        for name, text in (('a', verb), ('b', 'Back')):
            x += self.icon(c, name, x, y, 24, 'w') + px(8)
            c.create_text(x, y, text=text, font=app.f(11, 'semi'), fill=TEXT, anchor='w', tags='pad')
            x += app.f(11, 'semi').measure(text) + px(24)
        k = app.small_c if small else app.portals[target[1]]
        w, h, r = k.winfo_width(), k.winfo_height(), px(14 if small else 16)
        colour = NEGATIVE if p['error'] else ACCENT
        k.create_image(0, 0, image=app.photo(('ring3', w, h, r, colour), lambda: art.ring(w, h, r, colour, px(3))), anchor='nw', tags='pad')
        self.icon(k, 'a', w // 2, px(28), 28)
        self.lit = k


def item_is_swap(item):
    return item.kind == 'swap'
