"""The options menu (the gear at the top right) and what it remembers. The choices are kept in everylander.json."""
import os, threading, tkinter as tk
import art, gamepad, mouse, padnav, places, saves, tray, update

DEFAULTS = {'tray_close': False, 'start_min': False, 'on_top': False, 'with_cemu': False,
            'r3': True, 'menu_closes': True, 'menu_dark': True, 'menu_solid': 95, 'fullscreen': False,
            'menu_key': 0x50, 'mouse': False, 'mouse_keys': mouse.DEFAULT,        # 0x50: P
            'remember': False, 'backup': True, 'updates': True, 'tray_told': False}
SEE_THROUGH = [(100, 'Solid'), (95, 'A little'), (80, 'More')]

# what the menu shows: two columns of (heading, [(option, name, what it does)])
LEFT = [('Window', [('tray_close', 'Keep running when closed', 'The X puts EveryLander in the tray, next to the clock'),
                    ('start_min', 'Start minimised', 'Opens in the tray instead of on your screen'),
                    ('autostart', 'Start with Windows', 'Opens by itself when you turn on your PC'),
                    ('on_top', 'Always on top', 'Stays in front of your other windows'),
                    ('with_cemu', 'Close with Cemu', 'EveryLander closes a few seconds after Cemu does')]),
        ('Keyboard and mouse', [('menu_key', 'Key that opens the in-game menu', 'Click it, then press any key'),
                                ('mouse', 'Mouse controls', 'Play with your mouse in Cemu')]),
        ('Updates', [('updates', 'Look for updates', "Checks GitHub when EveryLander opens")])]
RIGHT = [('In the game', [('r3', 'Right stick opens the menu', 'Turn it off if you keep clicking it by accident'),
                          ('menu_closes', 'Close the menu after a swap', 'Off: it stays open so you can change more'),
                          ('menu_dark', 'Darken game while menu is open', 'Makes the menu easier to see'),
                          ('menu_solid', 'See-through menu', 'How much of the game shows through it'),
                          ('fullscreen', 'Start games in fullscreen', 'For the Start button')]),
         ('Skylanders', [('remember', "Remember who's on the portal", 'Puts them back on when you open EveryLander'),
                         ('backup', 'Back up every day', 'Keeps your last 10 days in the Backups folder')])]


class Options:
    def __init__(self, app):
        self.app = app
        kept = places._cfg().get('options') or {}
        self.values = {k: kept[k] if type(kept.get(k)) is type(v) else v for k, v in DEFAULTS.items()}
        theirs = self.values['mouse_keys']               # (with everything in it, whatever was kept)
        self.values['mouse_keys'] = {k: theirs[k] if isinstance(theirs.get(k), str) else v for k, v in mouse.DEFAULT.items()}
        self.asking = False                              # waiting for the key that should open the menu

    def __getitem__(self, name):
        return tray.starts_with_windows() if name == 'autostart' else self.values[name]

    def set(self, name, value):
        app = self.app
        if name == 'autostart':
            if not tray.start_with_windows(value):
                app.hub.say("Windows didn't let EveryLander change that")
            return
        self.values[name] = value
        places.save(options=self.values)
        if name in ('tray_close', 'start_min'):
            app.sync_tray()
        elif name == 'on_top':
            app.root.attributes('-topmost', value)
        elif name == 'updates' and value and update.state is None:
            update.start()
        elif name == 'backup' and value:
            saves.daily_backup()

    def press(self, name):
        self.asking = name == 'menu_key' and not self.asking
        if name == 'menu_key':
            pass
        elif name == 'menu_solid':
            steps = [v for v, _ in SEE_THROUGH]
            at = steps.index(self[name]) if self[name] in steps else 0
            self.set(name, steps[(at + 1) % len(steps)])
        else:
            self.set(name, not self[name])
        self.draw()

    def key(self, e):
        """A key was pressed in the options: the new one for the menu, if that's being asked."""
        if self.asking and e.keycode not in (0x1B, 0x5B, 0x5C):       # Esc leaves it as it was
            self.set('menu_key', e.keycode)
        elif not self.asking:
            if e.keycode == 0x1B:
                self.app.close_popup()
            return
        self.asking = False
        self.draw()
        return 'break'

    # ---- the menu -----------------------------------------------------------------------------------
    def open(self):
        """A panel in the middle of the window, with the rest darkened behind it."""
        app, px = self.app, self.app.px
        self.pad, self.col, self.row_h, self.top = px(24), px(356), px(46), px(48)
        side = lambda groups: sum(px(30) + len(rows) * self.row_h for _, rows in groups) + px(12) * (len(groups) - 1)
        self.w = self.pad * 2 + self.col * 2 + px(28)
        self.h = self.top + self.pad * 2 + max(side(LEFT) + px(28), side(RIGHT) + px(44))
        self.c = app.cover()
        self.asking = False
        self.c.redraw = self.draw
        self.c.bind('<Button-1>', self.click_beside)
        self.c.bind('<Escape>', self.key); self.c.bind('<KeyPress>', self.key)
        self.draw()
        if app.nav.on:                                     # opened with a controller: start at the first option
            app.nav.at = (self.c, ('option', 'tray_close')); app.nav.show()

    def click_beside(self, e):
        if not (0 <= e.x - self.x <= self.w and 0 <= e.y - self.y <= self.h):
            self.app.root.after_idle(self.app.close_popup)

    def panel(self, title, shut):
        """An empty panel with its title and x. False if it's gone already."""
        app, c, px = self.app, self.c, self.app.px
        if not c.winfo_exists():
            return False
        compact = padnav.compact
        app.wipe(c)
        self.x, self.y = max(0, (c.area[0] - self.w) // 2), max(0, (c.area[1] - self.h) // 2)
        c.create_image(0, 0, image=c.back, anchor='nw')
        c.create_image(self.x, self.y, image=app.photo(('options', self.w, self.h), lambda: art.rounded_rect(self.w, self.h, px(16), compact.CARD, '#2a3040')), anchor='nw')
        mid = self.y + self.pad + px(8)
        c.create_text(self.x + self.pad, mid, text=title, font=app.f(16, 'semi'), fill=padnav.TEXT, anchor='w')
        self.close_button(self.x + self.w - self.pad - px(16), mid, shut)
        return True

    def draw(self):
        app, c, px = self.app, self.c, self.app.px
        if not self.panel('Options', app.close_popup):
            return
        for x, groups in ((self.x + self.pad, LEFT), (self.x + self.pad + self.col + px(28), RIGHT)):
            y = self.y + self.top + self.pad
            for heading, rows in groups:
                c.create_text(x, y + px(8), text=heading, font=app.f(12, 'semi'), fill=padnav.TEXT, anchor='w')
                y += px(30)
                for name, title, note in rows:
                    self.row(x, y, name, title, note)
                    y += self.row_h
                y += px(12)
            if groups is LEFT:
                c.create_text(x + px(28), y - px(2), text='You have version ' + update.VERSION, font=app.f(9), fill=padnav.compact.MUTED, anchor='w')
            else:
                y += px(6)
                for text, do in (('Import saves', self.import_saves), ('Back up now', self.back_up), ('Open folder', self.open_folder)):
                    x += app.button(c, x, y, text, False, lambda do=do: app.root.after(1, do), anchor='w') + px(8)

    def close_button(self, x, y, close):
        app, c, px = self.app, self.c, self.app.px
        k, s = px(5), px(32)
        face = lambda fill: app.photo(('optclose', s, fill), lambda: art.rounded_rect(s, s, px(8), fill))
        back = c.create_image(x, y, image=face(padnav.compact.CARD))
        lines = [c.create_line(x - k, y + a * k, x + k, y - a * k, fill=padnav.SECOND, width=px(2), capstyle='round') for a in (1, -1)]
        shut = lambda: app.root.after_idle(close)
        app.nav.add(c, 'close', (x - s // 2, y - s // 2, x + s // 2, y + s // 2), shut)
        for p in [back] + lines:
            c.tag_bind(p, '<Button-1>', lambda e: shut())
            c.tag_bind(p, '<Enter>', lambda e: (c.itemconfig(back, image=face('#232836')), [c.itemconfig(l, fill=padnav.TEXT) for l in lines], c.config(cursor='hand2')))
            c.tag_bind(p, '<Leave>', lambda e: (c.itemconfig(back, image=face(padnav.compact.CARD)), [c.itemconfig(l, fill=padnav.SECOND) for l in lines], c.config(cursor='')))

    def row(self, x, y, name, title, note):
        """One option: a box to tick (or its setting, for the see-through one), its name and what it does."""
        app, c, px = self.app, self.c, self.app.px
        compact, on, b, mid = padnav.compact, self[name], px(18), y + px(12)
        parts = []
        if name == 'menu_solid':
            parts += self.pill(x, mid, dict(SEE_THROUGH).get(on, '%d%%' % on))[0]
        elif name == 'menu_key':
            parts += self.pill(x, mid, 'Press a key' if self.asking else gamepad.key_name(on), self.asking)[0]
            if self.asking:
                note = 'Esc keeps %s' % gamepad.key_name(on)
            elif on in gamepad.cemu_keys().values():
                note = 'The game uses this key too, so pick another one'
        else:
            box = app.photo(('chk', on, b), lambda: art.rounded_rect(b, b, px(4), compact.ACCENT if on else compact.RAISED, None if on else '#3a4152'))
            parts.append(c.create_image(x, mid, image=box, anchor='w'))
            if on:
                parts.append(c.create_line(x + px(4), mid, x + px(8), mid + px(4), x + px(14), mid - px(4), fill=compact.PAGE,
                                           width=px(2), capstyle='round', joinstyle='round'))
        parts += [c.create_text(x + px(28), mid, text=title, font=app.f(10, 'semi'), fill=padnav.TEXT, anchor='w'),
                  c.create_text(x + px(28), mid + px(17), text=note, font=app.f(9), fill=compact.MUTED, anchor='w')]
        area = (x - px(8), y - px(2), x + self.col + px(4), y + self.row_h - px(4))
        parts.append(c.create_rectangle(*area, outline='', fill=''))
        app.nav.add(c, ('option', name), area, lambda: self.press(name))
        for p in parts:
            c.tag_bind(p, '<Button-1>', lambda e: self.press(name))
            c.tag_bind(p, '<Enter>', lambda e: c.config(cursor='hand2'))
            c.tag_bind(p, '<Leave>', lambda e: c.config(cursor=''))
        if name == 'mouse':                                # its own button, on top of the rest of the row
            items, box = self.pill(x, mid, 'Set up')
            go = lambda: app.root.after_idle(self.open_mouse)
            app.nav.add(c, 'mouse setup', box, go)
            for p in items:
                c.tag_bind(p, '<Button-1>', lambda e: go())
                c.tag_bind(p, '<Enter>', lambda e: c.config(cursor='hand2'))
                c.tag_bind(p, '<Leave>', lambda e: c.config(cursor=''))

    def pill(self, x, mid, text, lit=False):
        """A small setting at the right end of a row. Returns what was drawn and where."""
        app, c, px, compact = self.app, self.c, self.app.px, padnav.compact
        fnt = app.f(9, 'semi'); w = fnt.measure(text) + px(20); y = mid + px(8)
        img = app.photo(('optpill', w, lit), lambda: art.rounded_rect(w, px(24), px(6), compact.RAISED, compact.ACCENT if lit else '#3a4152'))
        return [c.create_image(x + self.col, y, image=img, anchor='e'),
                c.create_text(x + self.col - w // 2, y, text=text, font=fnt, fill=padnav.TEXT)], (x + self.col - w, y - px(12), x + self.col, y + px(12))

    # ---- what the mouse does ------------------------------------------------------------------------
    def open_mouse(self):
        """Which button in the game each part of the mouse is."""
        app, px = self.app, self.app.px
        self.w, self.h = px(24) * 2 + px(130) + len(mouse.TARGETS) * px(50), px(48) + px(24) * 2 + (len(mouse.BUTTONS) + 1) * px(42) + px(64)
        self.c = app.cover()
        self.c.redraw = self.draw_mouse
        self.c.bind('<Button-1>', self.click_beside)
        self.draw_mouse()
        if app.nav.on:
            app.nav.at = (self.c, ('left', self['mouse_keys']['left'])); app.nav.show()

    def draw_mouse(self):
        app, c, px, compact = self.app, self.c, self.app.px, padnav.compact
        if not self.panel('Mouse controls', self.open):
            return
        now, keys = self['mouse_keys'], gamepad.cemu_keys()
        x, y = self.x + self.pad, self.y + self.top + self.pad
        for what, name in mouse.BUTTONS + [('move', 'Moving the mouse')]:
            c.create_text(x, y + px(16), text=name, font=app.f(10, 'semi'), fill=padnav.TEXT, anchor='w')
            at = x + px(130)
            for to, text in mouse.MOVES if what == 'move' else mouse.TARGETS:
                w = px(100) if what == 'move' else px(46)
                self.chip(at, y, w, text, (what, to), now[what] == to, not to or (to + '_up' if what == 'move' else to) in keys)
                at += w + px(4)
            y += px(42)
        if not keys:
            lines = ['Cemu has no keyboard set up yet. In Cemu, go to Options, Input settings and add your keyboard first.',
                     'Mouse controls press the keys you pick there.']
        else:
            lines = ['Grey ones have no key in Cemu yet: set one in Options, Input settings.',
                     'With a stick on, the pointer stays inside the game. Open the menu or press Alt+Tab to get it back.']
        for i, line in enumerate(lines):
            c.create_text(x, y + px(12) + i * px(20), text=line, font=app.f(9), fill=compact.MUTED if keys else padnav.TEXT, anchor='w')

    def chip(self, x, y, w, text, name, on, works):
        app, c, px, compact = self.app, self.c, self.app.px, padnav.compact
        h = px(32)
        img = app.photo(('mchip', w, on), lambda: art.rounded_rect(w, h, px(8), compact.ACCENT if on else compact.RAISED, None if on else compact.HAIRLINE))
        def pick(e=None):
            self.set('mouse_keys', dict(self['mouse_keys'], **{name[0]: name[1]}))
            self.draw_mouse()
        app.nav.add(c, name, (x, y, x + w, y + h), pick)
        for p in (c.create_image(x, y, image=img, anchor='nw'),
                  c.create_text(x + w // 2, y + h // 2, text=text, font=app.f(10, 'semi'), fill=compact.PAGE if on else padnav.TEXT if works else '#5b6274')):
            c.tag_bind(p, '<Button-1>', pick)
            c.tag_bind(p, '<Enter>', lambda e: c.config(cursor='hand2'))
            c.tag_bind(p, '<Leave>', lambda e: c.config(cursor=''))

    # ---- its buttons --------------------------------------------------------------------------------
    def import_saves(self):
        from tkinter import filedialog
        self.app.close_popup()
        files = filedialog.askopenfilenames(parent=self.app.root, title='Choose your old Skylander files',
                                            filetypes=[('Skylander files', '*.sky *.dump *.dmp *.bin'), ('All files', '*.*')])
        if files:
            self.app.hub.import_saves(list(files))

    def back_up(self):
        def work():
            try:
                saves.backup()
                self.app.hub.say('Your Skylanders are backed up in the Backups folder')
            except Exception as e:
                self.app.hub.say("Couldn't make a backup: %s" % e)
        self.app.close_popup()
        threading.Thread(target=work, daemon=True).start()

    def open_folder(self):
        self.app.close_popup()
        os.startfile(places.APP_DIR)
