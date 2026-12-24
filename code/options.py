"""The options menu (the gear at the top right) and what it remembers. The choices are kept in everylander.json."""
import os, threading, tkinter as tk
import art, padnav, places, saves, tray, update

DEFAULTS = {'tray_close': False, 'start_min': False, 'on_top': False, 'with_cemu': False,
            'r3': True, 'menu_closes': True, 'menu_dark': True, 'menu_solid': 95, 'fullscreen': False,
            'remember': False, 'backup': True, 'updates': True, 'tray_told': False}
SEE_THROUGH = [(100, 'Solid'), (95, 'A little'), (80, 'More')]

# what the menu shows: two columns of (heading, [(option, name, what it does)])
LEFT = [('Window', [('tray_close', 'Keep running when closed', 'The X puts EveryLander in the tray, next to the clock'),
                    ('start_min', 'Start minimised', 'Opens in the tray instead of on your screen'),
                    ('autostart', 'Start with Windows', 'Opens by itself when you turn on your PC'),
                    ('on_top', 'Always on top', 'Stays in front of your other windows'),
                    ('with_cemu', 'Close with Cemu', 'EveryLander closes a few seconds after Cemu does')]),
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
        if name == 'menu_solid':
            steps = [v for v, _ in SEE_THROUGH]
            at = steps.index(self[name]) if self[name] in steps else 0
            self.set(name, steps[(at + 1) % len(steps)])
        else:
            self.set(name, not self[name])
        self.draw()

    # ---- the menu -----------------------------------------------------------------------------------
    def open(self):
        """A panel in the middle of the window, with the rest darkened behind it."""
        app, px = self.app, self.app.px
        self.pad, self.col, self.row_h, self.top = px(24), px(356), px(46), px(48)
        side = lambda groups: sum(px(30) + len(rows) * self.row_h for _, rows in groups) + px(12) * (len(groups) - 1)
        self.w = self.pad * 2 + self.col * 2 + px(28)
        self.h = self.top + self.pad * 2 + max(side(LEFT) + px(28), side(RIGHT) + px(44))
        self.c = app.cover()
        self.c.redraw = self.draw
        self.c.bind('<Button-1>', self.click_beside)
        self.draw()
        if app.nav.on:                                     # opened with a controller: start at the first option
            app.nav.at = (self.c, ('option', 'tray_close')); app.nav.show()

    def click_beside(self, e):
        if not (0 <= e.x - self.x <= self.w and 0 <= e.y - self.y <= self.h):
            self.app.root.after_idle(self.app.close_popup)

    def draw(self):
        app, c, px = self.app, self.c, self.app.px
        if not c.winfo_exists():
            return
        compact = padnav.compact
        app.wipe(c)
        self.x, self.y = max(0, (c.area[0] - self.w) // 2), max(0, (c.area[1] - self.h) // 2)
        c.create_image(0, 0, image=c.back, anchor='nw')
        c.create_image(self.x, self.y, image=app.photo(('options', self.w, self.h), lambda: art.rounded_rect(self.w, self.h, px(16), compact.CARD, '#2a3040')), anchor='nw')
        mid = self.y + self.pad + px(8)
        c.create_text(self.x + self.pad, mid, text='Options', font=app.f(16, 'semi'), fill=padnav.TEXT, anchor='w')
        self.close_button(self.x + self.w - self.pad - px(16), mid)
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

    def close_button(self, x, y):
        app, c, px = self.app, self.c, self.app.px
        k, s = px(5), px(32)
        face = lambda fill: app.photo(('optclose', s, fill), lambda: art.rounded_rect(s, s, px(8), fill))
        back = c.create_image(x, y, image=face(padnav.compact.CARD))
        lines = [c.create_line(x - k, y + a * k, x + k, y - a * k, fill=padnav.SECOND, width=px(2), capstyle='round') for a in (1, -1)]
        shut = lambda: app.root.after_idle(app.close_popup)
        app.nav.add(c, 'close', (x - s // 2, y - s // 2, x + s // 2, y + s // 2), app.close_popup)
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
            text = dict(SEE_THROUGH).get(on, '%d%%' % on); fnt = app.f(9, 'semi'); w = fnt.measure(text) + px(20)
            pill = app.photo(('optpill', w), lambda: art.rounded_rect(w, px(24), px(6), compact.RAISED, '#3a4152'))
            parts += [c.create_image(x + self.col, mid + px(8), image=pill, anchor='e'),
                      c.create_text(x + self.col - w // 2, mid + px(8), text=text, font=fnt, fill=padnav.TEXT)]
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
