"""EveryLander: a window beside Cemu that shows each player's Skylander on the Portal of Power and lets
you drag a maxed-out one onto an empty portal. One tab per Wii U Skylanders game."""
import ctypes, os, sys, time, tkinter as tk
from tkinter import ttk, font as tkfont
from PIL import ImageTk

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)        # sharp text on scaled screens
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import roster, art, places, hub as hubmod, gamepad, compact, mouse, padnav, update, options, saves, tray
from hub import Hub

# Ink ramp, kept near grey: the colour lives in the portals and the character pictures
PAGE = '#0b0d14'; CARD = '#11141c'; RAISED = '#1a1e28'; HAIRLINE = '#1d2029'
TEXT = '#eef0f5'; SECOND = '#a3a9b8'; MUTED = '#7a8296'
ACCENT = '#3cc9b4'                                         # the teal of the game's portal swirl
POSITIVE = '#4cc38a'; NEGATIVE = '#e5484d'; WARN = '#d9a34a'
FAMILY, SEMI = 'Segoe UI', 'Segoe UI Semibold'
try:                                                       # Rubik (Google Fonts, OFL), loaded just for this app
    if ctypes.windll.gdi32.AddFontResourceExW(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'art', 'fonts', 'Rubik.ttf'), 0x10, 0):
        FAMILY, SEMI = 'Rubik', 'Rubik Medium'
except Exception:
    pass
PORTAL_HUE = (0, -135)                                     # Player 1 keeps the game's teal, Player 2 turns amber
SMALL_HUE = 70                                             # the small portal: violet, like Trap Team's traptanium


def recycle(path):
    """Send a file to the Recycle Bin (so a deleted trap can still be got back)."""
    from ctypes import wintypes
    class SHFILEOPSTRUCTW(ctypes.Structure):
        _fields_ = [('hwnd', wintypes.HWND), ('wFunc', wintypes.UINT), ('pFrom', wintypes.LPCWSTR), ('pTo', wintypes.LPCWSTR),
                    ('fFlags', ctypes.c_ushort), ('fAnyOperationsAborted', wintypes.BOOL), ('hNameMappings', ctypes.c_void_p),
                    ('lpszProgressTitle', wintypes.LPCWSTR)]
    op = SHFILEOPSTRUCTW(None, 3, os.path.abspath(path) + '\0', None, 0x40 | 0x10 | 0x4 | 0x400, False, None, None)
    ok = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not os.path.exists(path)
    return ok                                      # FO_DELETE, allow undo, no confirm, silent, no error UI


class CrystalCard:
    """A Creation Crystal made in the app (Imaginators), as it shows in the list."""
    kind = 'crystalfile'

    def __init__(self, c):
        self.path, self.crystal_name, self.element = c['path'], c['name'], c['element']
        self.made, self.imaginator, self.battle_class = c['made'], c['imaginator'], c['battle_class']
        self.name = c['name']                           # the crystal's own name (you choose it)
        self.key = self.path

    @staticmethod
    def matches(group):
        return group in (None, 'Crystals')

    def label(self):
        return (self.crystal_name + ' creation crystal ' + self.imaginator + ' ' + self.battle_class).lower()


class TrapCard:
    """A trap made in the app, as it shows in the list."""
    kind = 'trapfile'

    def __init__(self, t):
        self.path, self.name, self.element = t['path'], t['name'], t['element']
        self.villain, self.villain_name = t['villain'], t['villain_name']
        self.key = self.path

    @staticmethod
    def matches(group):
        return group in (None, 'Traps')

    def label(self):
        return (self.name + ' trap ' + self.villain_name).lower()


class App:
    def __init__(self, root):
        self.root = root
        self.opt = options.Options(self)
        self.tray = self.only = None             # the icon next to the clock; the guard against a second EveryLander
        self.hidden = self.opt['start_min'] and '--show' not in sys.argv      # in the tray, no window on the screen
        if self.hidden:
            root.withdraw()
        self.s = root.winfo_fpixels('1i') / 96.0
        root.title('EveryLander')
        root.configure(bg=PAGE)
        root.geometry('%dx%d' % (self.px(1240), self.px(820)))
        root.minsize(self.px(1040), self.px(700))
        self.fonts = {}
        self.images = {}
        self.hub = Hub(); self.hub.start()
        self.drag = None
        self.last_sig = None
        self.group = None
        self.query = ''
        self.build_state = [None, None]          # Swap Force: {'top': entry, 'bottom': entry} being put together
        self.game = places._cfg().get('game') if places._cfg().get('game') in roster.GAME else 'giants'
        self.trap_sig = None
        self.popup = None
        self.sort = places._cfg().get('sort') if places._cfg().get('sort') in dict(roster.SORTS) else 'type'    # how the list is sorted
        self.maxed = places._cfg().get('maxed', True)    # Fully Maxed (default) or Individual Progression
        self.paths = dict(places._cfg().get('bottom_paths', {}))   # Fully Maxed Skylanders switched to the bottom path
        self.pads = gamepad.Pads(); self.pads.start()
        self.nav = padnav.PadNav(self)           # using this window with a controller
        self.build()
        self.compact = compact.Compact(self, self.pads)   # the small version that slides in over the game
        self.pads.menu_key = lambda: self.opt['menu_key']
        self.pads.game_in_front = lambda: self.compact.listening()
        self.pads.menu_open = lambda: self.compact.busy()
        self.mouse = mouse.Mouse(lambda: None if self.compact.busy() else self.compact.listening(),
                                 lambda: self.opt['mouse_keys'] if self.opt['mouse'] else None)
        self.mouse.start()
        root.protocol('WM_DELETE_WINDOW', self.close_window)
        self.update_told = False
        if self.opt['updates']:
            update.start()                       # is there a newer EveryLander?
        if self.opt['backup']:
            saves.daily_backup()
        self.kept = places._cfg().get('on_portal') or []
        if self.opt['remember']:
            self.hub.put_back(self.kept)
        self.cemu_seen = None                    # when Cemu was last open
        self.sync_tray()
        if self.hidden:
            self.tray_hint()
        self.poll(); self.pad_poll()

    @property
    def g(self):
        return roster.GAME[self.game]

    # ---- the window and the tray ----------------------------------------------------------------------
    def close_window(self):
        """The X: really closes, or goes to the tray when that's on in the options."""
        if self.opt['tray_close']:
            self.hide()
        else:
            self.quit()

    def hide(self):
        self.close_popup(); self.nav.cancel()
        self.hidden = True
        self.sync_tray()
        if self.hidden:
            self.root.withdraw(); self.tray_hint()

    def show(self):
        self.hidden = False
        self.root.deiconify(); self.dark_title(self.root)
        self.root.lift(); self.root.attributes('-topmost', True); self.root.focus_force()
        self.root.after(400, self.settle)
        self.redraw(force=True)

    def settle(self):
        """Back to a normal window after coming to the front."""
        self.root.attributes('-topmost', self.opt['on_top'])

    def sync_tray(self):
        """The icon is there when an option needs it, or while the window is hidden."""
        want = self.hidden or self.opt['tray_close'] or self.opt['start_min']
        if want and not self.tray:
            self.tray = tray.Tray(os.path.join(art.ART_DIR, 'app.ico')); self.tray.start()
            self.tray.ready.wait(2)
            if not self.tray.hwnd:               # no icon to come back with: keep the window
                self.tray = None
                if self.hidden:
                    self.show()
        elif self.tray and not want:
            self.tray.stop(); self.tray = None

    def tray_hint(self):
        if self.tray and not self.opt['tray_told']:
            self.opt.set('tray_told', True)
            self.tray.tell('EveryLander is still running', 'Click its icon here to open it. Right-click to quit.')

    def tray_poll(self):
        if self.only and self.only.asked():      # EveryLander was opened again: show this one
            self.show()
        while self.tray and not self.tray.events.empty():
            event = self.tray.events.get_nowait()
            if event == 'open':
                self.show(); self.sync_tray()
            elif event == 'off':
                self.hub.take_all_off()
            elif event == 'quit':
                self.quit()
                return False
        return True

    def follow_cemu(self):
        """Close with Cemu, once it has been gone for a few seconds."""
        if self.hub.cemu_state != 'off':
            self.cemu_seen = time.time()
        elif self.cemu_seen and time.time() - self.cemu_seen > 4:
            self.cemu_seen = None
            if self.opt['with_cemu']:
                self.root.after(10, self.quit)

    def remember(self):
        if self.opt['remember'] and self.hub.settled:
            now = self.hub.on_portal()
            if now != self.kept:
                self.kept = now; places.save(on_portal=now)

    def window(self):
        """A small window without a frame that belongs to this one."""
        w = tk.Toplevel(self.root); w.overrideredirect(True); w.configure(bg=HAIRLINE)
        w.attributes('-topmost', self.opt['on_top'])
        return w

    @staticmethod
    def dark_title(win):
        """A dark title bar, to match what's under it."""
        win.update_idletasks()
        try:
            on = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.windll.user32.GetParent(win.winfo_id()), 20, ctypes.byref(on), ctypes.sizeof(on))
        except Exception:
            pass

    def cover(self):
        """Something to draw on over this whole window, with a darkened picture of the window on it."""
        ready = getattr(self.popup, 'back', None), getattr(self.popup, 'area', None)     # from one panel to another: the same picture
        self.close_popup()
        if self.nav.lit and self.nav.lit.winfo_exists():
            self.nav.lit.delete('pad')                   # (the controller's highlight shouldn't be in the picture)
        self.tabs.delete('padtabs')
        c = tk.Canvas(self.root, bg=PAGE, highlightthickness=0)
        c.back = c.redraw = c.later = None
        def look():
            """(Again after the window changed size: out of the way for a moment, to see what's under it.)"""
            c.later = None
            c.place_forget(); self.root.update_idletasks()
            size = self.root.winfo_width(), self.root.winfo_height()
            c.back = ready[0] if ready[0] and ready[1] == size and not c.redraw else ImageTk.PhotoImage(art.darker(self.root.winfo_id(), self.root.winfo_width(), self.root.winfo_height()))
            c.place(x=0, y=0, relwidth=1, relheight=1); tk.Misc.lift(c)
            self.root.update_idletasks()
            c.area = (c.winfo_width(), c.winfo_height())
            if c.redraw:
                c.redraw()
        def resized(e):
            if (e.width, e.height) != c.area:
                if c.later:
                    c.after_cancel(c.later)
                c.later = c.after(120, look)
        look()
        c.bind('<Configure>', resized)
        c.bind('<Escape>', lambda e: self.close_popup())
        self.popup = c
        c.focus_set()
        return c

    def quit(self):
        self.remember()
        self.compact.quit()                      # never leave the game without its controllers
        self.mouse.quit()
        if self.tray:
            self.tray.stop(); self.tray = None
        if self.only:
            self.only.let_go()                   # (an update opens the new version right after this)
        if update.state == 'ready' and not update.install():
            hubmod.log('update: ' + update.problem)
        self.root.destroy()

    def press_update(self):
        if update.state == 'available':
            update.begin()
        elif update.state == 'ready':
            self.root.after(10, self.restart)    # (not from inside a timer of the window that's closing)
        elif update.state == 'failed':
            update.open_page()

    def restart(self):
        """Put the update in and open the new version. What's on the portal stays there."""
        if update.install():
            update.state = None
            self.quit(); update.open_app()

    def check_update(self):
        """Once it's downloaded: straight into the new version, but never in the middle of a game."""
        if update.state == 'ready' and not self.update_told and not self.popup and not self.drag:
            self.update_told = True
            if self.hub.snapshot()['cemu'] == 'game':
                self.hub.say('Update ready. It goes in when you close EveryLander')
            else:
                self.root.after(10, self.restart)
        if update.state == 'failed' and update.problem:
            hubmod.log('update: ' + update.problem); update.problem = ''
            self.hub.say("The update didn't work, nothing was changed. Click the button to get it yourself")

    def pad_poll(self):
        """Controller presses go to the compact version while it's open, otherwise to this window if it's in front.
        Clicking the right stick in the game, or its key on the keyboard, opens the compact version."""
        going = True
        try:
            going = self.tray_poll()
            while going and not self.pads.events.empty():
                pad, name = self.pads.events.get_nowait()
                if self.compact.is_open:
                    self.compact.press(pad, name)
                elif (name == 'menu' or name == 'r3' and self.opt['r3']) and self.compact.game_window():
                    self.compact.open(pad)
                elif pad != 'keys':
                    self.nav.press(pad, name)
            if going:
                self.compact.tick()
        finally:
            if going:
                self.root.after(12, self.pad_poll)

    # ---- helpers ------------------------------------------------------------------------------------
    def wipe(self, c):
        c.delete('all'); self.nav.clear(c)

    def px(self, v):
        return int(round(v * self.s))

    def f(self, size, weight='normal'):
        k = (size, weight)
        if k not in self.fonts:
            self.fonts[k] = tkfont.Font(family=SEMI if weight == 'semi' else FAMILY, size=size)
        return self.fonts[k]

    def photo(self, key, make):
        if key not in self.images:
            im = make()
            self.images[key] = ImageTk.PhotoImage(im) if im is not None else None
        return self.images[key]

    def portrait(self, entry_key, name, element, size):
        return self.photo(('face', entry_key, name, size), lambda: art.portrait(entry_key, name, element, size))

    def stone(self, element, size):
        return self.photo(('stone', element, size), lambda: art.element_icon(element, size) if element else None)

    def picture(self, item, size):
        """What a list item looks like: a portrait, or a photo of the trap / vehicle."""
        if item.kind == 'vehicle':
            return self.photo(('veh', item.key, size), lambda: art.toy_photo('vehicles', item.key, size))
        if item.kind == 'trapfile':
            return self.trap_photo(item.element, size)
        if item.kind == 'crystalfile':
            return self.crystal_photo(item.element, size)
        if item.kind == 'pack':
            return self.photo(('pack', item.key, size), lambda: art.toy_photo('packs', item.key, size))
        return self.portrait(item.key, item.name, item.element, size)

    def crystal_photo(self, element, size):
        return self.photo(('crystal', element, size), lambda: art.toy_photo('crystals', element, size))

    def trap_photo(self, element, size):
        return self.photo(('trap', element, size), lambda: art.toy_photo('traps', element, size))

    def villain(self, n, size):
        return self.photo(('villain', n, size), lambda: art.villain_icon(n, size))

    def figure_picture(self, fig, size):
        if fig.crystal:
            return self.crystal_photo(fig.element, size)
        if fig.small == 'trap':
            return self.trap_photo(fig.element, size)
        if fig.small == 'vehicle':
            key = fig.entry.key if fig.entry else ''
            return self.photo(('veh', key, size), lambda: art.toy_photo('vehicles', key, size)) or \
                self.portrait('', fig.name, fig.element, size)
        if fig.half:
            top, bottom = fig.top_entry, fig.bottom_entry
            tk_, bk = (top.key if top else None), (bottom.key if bottom else None)
            return self.photo(('swap', tk_, bk, size), lambda: art.swap_portrait(tk_ or bk, bk or tk_, size))
        return self.portrait(fig.entry.key if fig.entry else '', fig.name, fig.element, size)

    def button(self, canvas, x, y, text, primary, command, anchor='center', border=None):
        """A rounded button drawn on a canvas: primary = teal fill with dark text, otherwise raised + hairline."""
        fnt = self.f(10, 'semi')
        w = fnt.measure(text) + self.px(32); h = self.px(32)
        fill, line, fg = (ACCENT, None, PAGE) if primary else (RAISED, border or HAIRLINE, TEXT)
        hover = '#55d6c3' if primary else '#232836'
        img = self.photo(('btn', text, primary, w, h), lambda: art.rounded_rect(w, h, self.px(8), fill, line))
        img_h = self.photo(('btn-h', text, primary, w, h), lambda: art.rounded_rect(w, h, self.px(8), hover, line))
        dx = {'center': 0, 'e': -w // 2, 'w': w // 2}[anchor]
        bg = canvas.create_image(x + dx, y, image=img)
        tx = canvas.create_text(x + dx, y, text=text, font=fnt, fill=fg)
        for item in (bg, tx):
            canvas.tag_bind(item, '<Enter>', lambda e: (canvas.itemconfig(bg, image=img_h), canvas.config(cursor='hand2')))
            canvas.tag_bind(item, '<Leave>', lambda e: (canvas.itemconfig(bg, image=img), canvas.config(cursor='')))
            canvas.tag_bind(item, '<Button-1>', lambda e: command())
        self.nav.add(canvas, text, (x + dx - w // 2, y - h // 2, x + dx + w // 2, y + h // 2), command, TEXT if primary else ACCENT)
        return w

    # ---- layout -------------------------------------------------------------------------------------
    def build(self):
        pad = self.px(24)
        self.tabs = tk.Canvas(self.root, bg=PAGE, highlightthickness=0, height=self.px(44))
        self.tabs.pack(fill='x', padx=pad, pady=(self.px(8), 0))
        self.tabs.bind('<Configure>', lambda e: self.draw_tabs())
        self.header = tk.Canvas(self.root, bg=PAGE, highlightthickness=0, height=self.px(56))
        self.header.pack(fill='x', padx=pad, pady=(self.px(4), 0))
        self.header.bind('<Configure>', lambda e: self.redraw(force=True))

        body = tk.Frame(self.root, bg=PAGE); body.pack(fill='both', expand=True, padx=pad, pady=(self.px(8), pad))
        right = tk.Frame(body, bg=CARD, width=self.px(456), highlightthickness=1, highlightbackground=HAIRLINE)
        right.pack(side='right', fill='y', padx=(self.px(16), 0)); right.pack_propagate(False)
        left = tk.Frame(body, bg=PAGE); left.pack(side='left', fill='both', expand=True)

        # the small portal (traps, vehicles) sits under the two players, in the middle
        self.small_row = tk.Frame(left, bg=PAGE, height=self.px(156))
        self.small_c = tk.Canvas(self.small_row, bg=PAGE, highlightthickness=0, width=self.px(440), height=self.px(156))
        self.small_c.pack(anchor='center')
        self.small_c.bind('<Configure>', lambda e: self.redraw(force=True))
        # what else is on the portal (DLC packs, magic items): a bar at the bottom, only when there is something
        self.items_c = tk.Canvas(left, bg=PAGE, highlightthickness=0, height=self.px(48))
        self.items_c.bind('<Configure>', lambda e: self.redraw(force=True))
        self.items_shown = False
        left.grid_rowconfigure(0, weight=1); left.grid_columnconfigure(0, weight=1)
        portals = tk.Frame(left, bg=PAGE); portals.grid(row=0, column=0, sticky='nsew')
        self.portals_frame = portals
        self.portals = []
        for p in range(2):
            c = tk.Canvas(portals, bg=PAGE, highlightthickness=0, width=self.px(100))     # (they share the room there is)
            c.pack(side='left', fill='both', expand=True, padx=(0, self.px(16)) if p == 0 else 0)
            c.bind('<Configure>', lambda e: self.redraw(force=True))
            self.portals.append(c)
        self.show_small_row()

        # the list of Skylanders
        inner = self.px(16)
        top = tk.Canvas(right, bg=CARD, highlightthickness=0, height=self.px(148))
        top.pack(fill='x', padx=inner, pady=(inner, 0))
        self.list_top = top
        self.search = tk.StringVar()
        self.search_box = tk.Entry(top, textvariable=self.search, font=self.f(11), bg=RAISED, fg=TEXT,
                                   insertbackground=TEXT, relief='flat', highlightthickness=0, bd=0)
        self.search.trace_add('write', lambda *_: self.on_search())
        self.ph = False
        self.search_box.bind('<FocusIn>', lambda e: self.hide_hint())
        self.search_box.bind('<FocusOut>', lambda e: self.show_hint())
        self.show_hint()
        top.bind('<Configure>', lambda e: self.draw_list_top())

        wrap = tk.Frame(right, bg=CARD); wrap.pack(fill='both', expand=True, padx=(inner, self.px(4)), pady=(0, self.px(8)))
        self.list_canvas = tk.Canvas(wrap, bg=CARD, highlightthickness=0)
        st = ttk.Style(); st.theme_use('clam')
        st.configure('Portal.Vertical.TScrollbar', background=RAISED, troughcolor=CARD, bordercolor=CARD,
                     arrowcolor=MUTED, lightcolor=RAISED, darkcolor=RAISED, gripcount=0, arrowsize=self.px(12))
        st.map('Portal.Vertical.TScrollbar', background=[('active', '#262b38')])
        bar = ttk.Scrollbar(wrap, orient='vertical', command=self.list_canvas.yview, style='Portal.Vertical.TScrollbar')
        self.list_canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y'); self.list_canvas.pack(side='left', fill='both', expand=True)
        self.grid = tk.Frame(self.list_canvas, bg=CARD)
        self.list_canvas.create_window((0, 0), window=self.grid, anchor='nw')
        self.grid.bind('<Configure>', lambda e: self.list_canvas.configure(scrollregion=self.list_canvas.bbox('all')))
        self.root.bind_all('<MouseWheel>', self.wheel)
        self.root.bind_all('<Button-1>', self.click_outside_popup, add='+')
        self.build_list()

    def click_outside_popup(self, e):
        if self.popup and not str(e.widget).startswith(str(self.popup)):
            self.close_popup()
            self.popup_closed_at = time.time()

    def show_small_row(self):
        if self.g.small:
            self.small_row.grid(row=1, column=0, sticky='ew', pady=(self.px(12), 0))
        else:
            self.small_row.grid_remove()

    def show_items_bar(self, show):
        if show != self.items_shown:
            self.items_shown = show
            if show:
                self.items_c.grid(row=2, column=0, sticky='ew', pady=(self.px(12), 0))
            else:
                self.items_c.grid_remove()

    def draw_items(self, snap):
        """The bar under the portals: each DLC pack or magic item that is on, with an x to take it off."""
        c = self.items_c; self.wipe(c)
        W, H = max(c.winfo_width(), self.px(300)), int(c.cget('height'))
        bar = self.photo(('itembar', W, H), lambda: art.rounded_rect(W, H, self.px(12), CARD, HAIRLINE))
        c.create_image(0, 0, image=bar, anchor='nw')
        x, y = self.px(16), H // 2
        lab = 'Also on the portal'
        c.create_text(x, y, text=lab, font=self.f(10), fill=MUTED, anchor='w')
        x += self.f(10).measure(lab) + self.px(16)
        figs = snap['items']
        for i, fig in enumerate(figs):
            fnt = self.f(10, 'semi'); ic = self.px(28)
            w = ic + self.px(8) + fnt.measure(fig.name) + (self.px(32) if fig.kind != 'real' else self.px(12))
            if x + w > W - self.px(12):
                c.create_text(x, y, text='+%d more' % (len(figs) - i), font=self.f(10), fill=SECOND, anchor='w')
                break
            chip = self.photo(('chip', w), lambda w=w: art.rounded_rect(w, self.px(36), self.px(8), RAISED, HAIRLINE))
            c.create_image(x, y, image=chip, anchor='w')
            key = fig.entry.key if fig.entry else ''
            pic = self.photo(('pack', key, ic), lambda: art.toy_photo('packs', key, ic)) if fig.entry and fig.entry.kind == 'pack' else None
            if pic:
                c.create_image(x + self.px(6) + ic // 2, y, image=pic)
            c.create_text(x + self.px(8) + ic, y, text=fig.name if fig.state == 'on' else '%s (%s)' % (fig.name, fig.note.lower() or 'waiting'),
                          font=fnt, fill=TEXT if fig.state == 'on' else MUTED, anchor='w')
            if fig.kind != 'real':
                xc = x + w - self.px(16); k = self.px(4)
                hit = c.create_rectangle(xc - self.px(10), y - self.px(10), xc + self.px(10), y + self.px(10), outline='', fill='')
                lines = [c.create_line(xc - k, y - k, xc + k, y + k, fill=SECOND, width=self.px(2), capstyle='round'),
                         c.create_line(xc - k, y + k, xc + k, y - k, fill=SECOND, width=self.px(2), capstyle='round')]
                self.nav.add(c, ('item', fig.name), (x, y - self.px(18), x + w, y + self.px(18)), lambda f=fig: self.hub.remove_item(f))
                for it in [hit] + lines:
                    c.tag_bind(it, '<Button-1>', lambda e, f=fig: self.hub.remove_item(f))
                    c.tag_bind(it, '<Enter>', lambda e, ls=lines: (c.config(cursor='hand2'), [c.itemconfig(l, fill=TEXT) for l in ls]))
                    c.tag_bind(it, '<Leave>', lambda e, ls=lines: (c.config(cursor=''), [c.itemconfig(l, fill=SECOND) for l in ls]))
            x += w + self.px(8)

    # ---- game tabs ----------------------------------------------------------------------------------
    def draw_tabs(self):
        c = self.tabs; self.wipe(c)
        W, H = c.winfo_width(), int(c.cget('height'))
        c.create_line(0, H - 1, W, H - 1, fill=HAIRLINE)
        x = 0
        for g in roster.GAMES:
            on = g.key == self.game
            fnt = self.f(12, 'semi' if on else 'normal')
            w = fnt.measure(g.name) + self.px(24)
            t = c.create_text(x + w // 2, H // 2 - self.px(2), text=g.name, font=fnt, fill=TEXT if on else SECOND)
            if on:
                c.create_line(x + self.px(12), H - self.px(2), x + w - self.px(12), H - self.px(2), fill=ACCENT, width=self.px(2))
            hit = c.create_rectangle(x, 0, x + w, H, outline='', fill='')
            for item in (t, hit):
                c.tag_bind(item, '<Button-1>', lambda e, k=g.key: self.set_game(k))
                c.tag_bind(item, '<Enter>', lambda e: c.config(cursor='hand2'))
                c.tag_bind(item, '<Leave>', lambda e: c.config(cursor=''))
            self.nav.add(c, ('tab', g.key), (x, 0, x + w, H - self.px(4)), lambda k=g.key: self.set_game(k))
            x += w + self.px(8)

    def set_game(self, key):
        if key == self.game:
            return
        self.game = key; places.save(game=key)
        self.group = None                      # (what's on the portals stays: it doesn't depend on the tab)
        self.close_popup()
        self.show_small_row()
        self.draw_tabs(); self.draw_list_top(); self.build_list(); self.redraw(force=True)

    # ---- the list header ----------------------------------------------------------------------------
    def draw_list_top(self):
        c = self.list_top; self.wipe(c)
        W = c.winfo_width()
        c.create_text(0, self.px(12), text='Skylanders', font=self.f(15, 'semi'), fill=TEXT, anchor='w')
        count = len(self.items())
        c.create_text(self.px(8) + self.f(15, 'semi').measure('Skylanders'), self.px(13), text='%d' % count,
                      font=self.f(10), fill=MUTED, anchor='w')
        if self.g.small == 'trap':
            # opened once this click is over: the same click would otherwise count as a click outside it and shut it
            self.button(c, W, self.px(16), 'Add trap', False, lambda: self.root.after_idle(self.open_trap_picker), anchor='e')
        if self.g.crystals:
            self.button(c, W, self.px(16), 'Add crystal', False, lambda: self.root.after_idle(lambda: self.open_trap_picker('crystal')), anchor='e')
        hint = {'trap': 'Drag one onto an empty portal, traps onto the small one',
                'vehicle': 'Drag one onto an empty portal, vehicles onto the small one'}.get(self.g.small, 'Drag one onto an empty portal')
        if not self.g.wii_u:
            hint = 'Drag one onto an empty portal'
        c.create_text(0, self.px(40), text=hint, font=self.f(10), fill=SECOND, anchor='w')
        self.draw_maxed_box(c, self.px(68))
        # search field: raised, rounded, 36 tall
        y0, h, full = self.px(88), self.px(36), W
        W -= self.sort_button(c, W, y0 + h // 2, h) + self.px(8)     # next to the search field
        field = self.photo(('field', W, h), lambda: art.rounded_rect(W, h, self.px(8), RAISED, HAIRLINE))
        c.create_image(0, y0, image=field, anchor='nw')
        c.create_window(self.px(12), y0 + h // 2, window=self.search_box, anchor='w', width=W - self.px(24), height=h - self.px(12))
        W = full
        # filter tabs, wrapping onto a second line when they don't fit: the selected one gets a raised step and the accent underline
        x, y, row_h = 0, self.px(144), self.px(32)
        for label, grp in roster.filters_for(self.game):
            on = grp == self.group
            fnt = self.f(10, 'semi' if on else 'normal')
            w = fnt.measure(label) + self.px(20)
            if x + w > W and x > 0:
                x, y = 0, y + row_h
            if on:
                pill = self.photo(('tab', w), lambda w=w: art.rounded_rect(w, self.px(28), self.px(6), RAISED))
                c.create_image(x, y, image=pill, anchor='w')
                c.create_line(x + self.px(10), y + self.px(14), x + w - self.px(10), y + self.px(14), fill=ACCENT, width=self.px(2))
            t = c.create_text(x + w // 2, y, text=label, font=fnt, fill=TEXT if on else SECOND)
            hit = c.create_rectangle(x, y - self.px(14), x + w, y + self.px(14), outline='', fill='')
            for item in (t, hit):
                c.tag_bind(item, '<Button-1>', lambda e, g=grp: self.set_group(g))
                c.tag_bind(item, '<Enter>', lambda e: c.config(cursor='hand2'))
                c.tag_bind(item, '<Leave>', lambda e: c.config(cursor=''))
            self.nav.add(c, ('filter', label), (x, y - self.px(14), x + w, y + self.px(14)), lambda g=grp: self.set_group(g))
            x += w + self.px(4)
        want = y + self.px(22)
        if int(c.cget('height')) != want:
            c.config(height=want)

    def sort_button(self, c, x, y, h):
        """Shows how the list is sorted; opens the choices. Returns its width."""
        fnt, how = self.f(10, 'semi'), 'Sort: ' + dict(roster.SORTS)[self.sort]
        w = max(fnt.measure('Sort: ' + name) for _, name in roster.SORTS) + self.px(44)      # the same for every choice
        face = lambda fill: self.photo(('sortbtn', w, h, fill), lambda: art.rounded_rect(w, h, self.px(8), fill, HAIRLINE))
        bg = c.create_image(x, y, image=face(RAISED), anchor='e')
        k, ax = self.px(4), x - self.px(18)
        parts = [bg, c.create_text(x - w + self.px(12), y, text=how, font=fnt, fill=TEXT, anchor='w'),
                 c.create_line(ax - k, y - k // 2, ax, y + k // 2, ax + k, y - k // 2, fill=SECOND, width=self.px(2), capstyle='round', joinstyle='round')]
        press = lambda: self.root.after_idle(self.open_sort)     # (after this click: it would count as one outside the panel)
        for p in parts:
            c.tag_bind(p, '<Button-1>', lambda e: press())
            c.tag_bind(p, '<Enter>', lambda e: (c.itemconfig(bg, image=face('#232836')), c.config(cursor='hand2')))
            c.tag_bind(p, '<Leave>', lambda e: (c.itemconfig(bg, image=face(RAISED)), c.config(cursor='')))
        self.nav.add(c, 'sort', (x - w, y - h // 2, x, y + h // 2), press)
        self.sort_box = (x, y + h // 2, w)
        return w

    def open_sort(self):
        """The choices, right under the button."""
        if self.close_popup() or time.time() - getattr(self, 'popup_closed_at', 0) < .3:
            return                                         # a second click on the button closes them
        x, y, w = self.sort_box; row, edge = self.px(34), self.px(4)
        h = row * len(roster.SORTS) + edge * 2
        c = tk.Canvas(self.root, bg=CARD, width=w - 2, height=h - 2, highlightthickness=1, highlightbackground=HAIRLINE, highlightcolor=HAIRLINE)
        for i, (key, name) in enumerate(roster.SORTS):
            top, on = edge + i * row, key == self.sort
            back = c.create_rectangle(edge, top, w - edge - 2, top + row, outline='', fill=RAISED if on else CARD)
            parts = [back, c.create_text(self.px(12), top + row // 2, text=name, font=self.f(10, 'semi' if on else 'normal'), fill=TEXT if on else SECOND, anchor='w')]
            if on:
                tx, ty = w - self.px(26), top + row // 2
                parts.append(c.create_line(tx, ty, tx + self.px(4), ty + self.px(4), tx + self.px(10), ty - self.px(4), fill=ACCENT,
                                           width=self.px(2), capstyle='round', joinstyle='round'))
            self.nav.add(c, ('sort', key), (edge, top, w - edge - 2, top + row), lambda key=key: self.set_sort(key))
            for p in parts:
                c.tag_bind(p, '<Button-1>', lambda e, key=key: self.set_sort(key))
                c.tag_bind(p, '<Enter>', lambda e, back=back: (c.itemconfig(back, fill='#232836'), c.config(cursor='hand2')))
                c.tag_bind(p, '<Leave>', lambda e, back=back, on=on: (c.itemconfig(back, fill=RAISED if on else CARD), c.config(cursor='')))
        c.place(x=self.list_top.winfo_rootx() - self.root.winfo_rootx() + x - w, y=self.list_top.winfo_rooty() - self.root.winfo_rooty() + y + self.px(4))
        c.bind('<Escape>', lambda e: self.close_popup())
        self.popup = c
        c.focus_set()
        if self.nav.on:                                    # opened with a controller: start at the one that's on
            self.nav.at = (c, ('sort', self.sort))
            c.after(30, lambda: c.winfo_exists() and self.nav.show())

    def set_sort(self, how):
        self.close_popup()
        self.sort = how; places.save(sort=how)
        self.draw_list_top(); self.build_list()
        self.list_canvas.yview_moveto(0)
        if self.nav.on:
            self.nav.at = (self.list_top, 'sort')

    def draw_maxed_box(self, c, y):
        """The Fully Maxed checkbox: on, new Skylanders come at their top level; off (Individual Progression),
        they start from scratch and keep what they earn."""
        b = self.px(18)
        box = self.photo(('chk', self.maxed, b), lambda: art.rounded_rect(b, b, self.px(4), ACCENT if self.maxed else RAISED,
                                                                           None if self.maxed else '#3a4152'))
        items = [c.create_image(0, y, image=box, anchor='w')]
        if self.maxed:
            items.append(c.create_line(self.px(4), y, self.px(8), y + self.px(4), self.px(14), y - self.px(4),
                                       fill=PAGE, width=self.px(2), capstyle='round', joinstyle='round'))
        items.append(c.create_text(b + self.px(8), y, text='Fully Maxed', font=self.f(10, 'semi'), fill=TEXT, anchor='w'))
        note = ('every Skylander at its top level' if self.maxed else
                'off: Individual Progression, new ones start from scratch')
        x = b + self.px(16) + self.f(10, 'semi').measure('Fully Maxed')
        items.append(c.create_text(x, y, text=note, font=self.f(9), fill=MUTED, anchor='w'))
        items.append(c.create_rectangle(0, y - self.px(12), c.winfo_width(), y + self.px(12), outline='', fill=''))
        self.nav.add(c, 'maxed', (0, y - self.px(12), b + self.px(24) + self.f(10, 'semi').measure('Fully Maxed'), y + self.px(12)), self.toggle_maxed)
        for it in items:
            c.tag_bind(it, '<Button-1>', lambda e: self.toggle_maxed())
            c.tag_bind(it, '<Enter>', lambda e: c.config(cursor='hand2'))
            c.tag_bind(it, '<Leave>', lambda e: c.config(cursor=''))

    def toggle_maxed(self):
        self.maxed = not self.maxed
        places.save(maxed=self.maxed)
        self.build_list()                              # the path switches only show with Fully Maxed
        self.hub.say('Fully Maxed: new Skylanders come at their top level with every upgrade' if self.maxed else
                     'Individual Progression: new Skylanders start from scratch and keep their progress')
        self.draw_list_top()

    def wheel(self, e):
        w = self.root.winfo_containing(e.x_root, e.y_root)
        while w is not None:
            if w in (self.list_canvas, self.grid):
                self.list_canvas.yview_scroll(int(-e.delta / 120), 'units'); return
            w = w.master

    def set_group(self, g):
        self.group = g
        self.draw_list_top(); self.build_list()

    def show_hint(self):
        if not self.search_box.get():
            self.ph = True; self.search_box.insert(0, 'Search'); self.search_box.config(fg=MUTED)

    def hide_hint(self):
        if self.ph:
            self.ph = False; self.search_box.delete(0, 'end'); self.search_box.config(fg=TEXT)

    def on_search(self):
        if self.ph:
            return
        self.query = self.search.get().strip().lower()
        self.build_list()

    # ---- traps --------------------------------------------------------------------------------------
    def open_trap_picker(self, kind='trap'):
        """A small panel under Add trap / Add crystal: pick the element, get a new empty trap or Creation Crystal."""
        if self.close_popup() or time.time() - getattr(self, 'popup_closed_at', 0) < .3:
            return                                         # a second click on the button closes the panel
        els = [el for el, _, _ in (roster.TRAPS if kind == 'trap' else roster.CRYSTALS)]
        photo = self.trap_photo if kind == 'trap' else self.crystal_photo
        cols, cell, gap, padding = 4, self.px(84), self.px(4), self.px(12)
        rows = (len(els) + cols - 1) // cols
        w = padding * 2 + cols * cell + (cols - 1) * gap
        h = padding * 2 + self.px(28) + rows * (cell + self.px(8)) + (rows - 1) * gap
        pop = self.window()
        c = tk.Canvas(pop, bg=CARD, width=w - 2, height=h - 2, highlightthickness=0); c.pack(padx=1, pady=1)
        c.create_text(padding, padding + self.px(8), text='New %s: choose its element' % ('trap' if kind == 'trap' else 'Creation Crystal'),
                      font=self.f(10, 'semi'), fill=TEXT, anchor='w')
        for i, el in enumerate(els):
            x = padding + (i % cols) * (cell + gap); y = padding + self.px(28) + (i // cols) * (cell + self.px(8) + gap)
            bg = c.create_image(x, y, image=self.photo(('cell', cell), lambda: art.rounded_rect(cell, cell + self.px(8), self.px(10), RAISED)), anchor='nw')
            pic = c.create_image(x + cell // 2, y + self.px(34), image=photo(el, self.px(52)))
            tx = c.create_text(x + cell // 2, y + cell - self.px(8), text=el, font=self.f(9), fill=SECOND)
            make = lambda el=el: self.new_trap(el) if kind == 'trap' else self.root.after_idle(
                lambda: self.ask_name('Name your %s crystal' % el, hubmod.default_crystal_name(el), 'Make crystal', lambda n: self.new_crystal(el, n)))
            self.nav.add(c, ('element', el), (x, y, x + cell, y + cell + self.px(8)), make)
            for item in (bg, pic, tx):
                c.tag_bind(item, '<Button-1>', lambda e, make=make: make())
                c.tag_bind(item, '<Enter>', lambda e: c.config(cursor='hand2'))
                c.tag_bind(item, '<Leave>', lambda e: c.config(cursor=''))
        lx = self.list_top.winfo_rootx() + self.list_top.winfo_width() - w
        ly = self.list_top.winfo_rooty() + self.px(36)
        pop.geometry('%dx%d+%d+%d' % (w, h, lx, ly))
        pop.bind('<Escape>', lambda e: self.close_popup())
        self.popup = pop

    def close_popup(self):
        if self.popup:
            self.popup.destroy(); self.popup = None
            return True
        return False

    def new_trap(self, element):
        self.close_popup()
        path = hubmod.make_trap(element)
        self.hub.say('Made %s. Drag it onto the small portal and catch a villain with it' % os.path.splitext(os.path.basename(path))[0].replace(' trap ', ' Trap '))
        self.group = 'Traps'; self.query = ''
        self.draw_list_top(); self.build_list()

    def ask_name(self, title, default, ok_text, done):
        """A small panel under the list's button with a name box: Enter or the button to accept, Esc to cancel."""
        self.close_popup()
        pad, w = self.px(12), self.px(300)
        h = pad * 2 + self.px(28) + self.px(36) + self.px(12) + self.px(32)
        pop = self.window()
        c = tk.Canvas(pop, bg=CARD, width=w - 2, height=h - 2, highlightthickness=0); c.pack(padx=1, pady=1)
        c.create_text(pad, pad + self.px(8), text=title, font=self.f(10, 'semi'), fill=TEXT, anchor='w')
        fy = pad + self.px(28)
        field = self.photo(('field', w - 2 * pad, self.px(36)), lambda: art.rounded_rect(w - 2 * pad, self.px(36), self.px(8), RAISED, HAIRLINE))
        c.create_image(pad, fy, image=field, anchor='nw')
        var = tk.StringVar(value=default)
        box = tk.Entry(c, textvariable=var, font=self.f(11), bg=RAISED, fg=TEXT, insertbackground=TEXT, relief='flat',
                       highlightthickness=0, bd=0)
        c.create_window(pad + self.px(10), fy + self.px(18), window=box, anchor='w', width=w - 2 * pad - self.px(20), height=self.px(24))
        def ok(*_):
            name = var.get().strip()
            if name:
                self.close_popup(); done(name[:40])
        by = h - pad - self.px(16)
        self.button(c, w - pad, by, ok_text, True, ok, anchor='e')
        self.button(c, w - pad - self.f(10, 'semi').measure(ok_text) - self.px(40), by, 'Cancel', False, self.close_popup, anchor='e')
        box.bind('<Return>', ok); box.bind('<Escape>', lambda e: self.close_popup())
        lx = self.list_top.winfo_rootx() + self.list_top.winfo_width() - w
        pop.geometry('%dx%d+%d+%d' % (w, h, lx, self.list_top.winfo_rooty() + self.px(36)))
        self.popup = pop
        pop.after(50, lambda: (pop.focus_force(), box.focus_set(), box.select_range(0, 'end'), box.icursor('end')))

    def rename_crystal(self, item):
        if self.trap_in_use(item.path, self.hub.snapshot()):
            return self.hub.say('Take %s off the portal first' % item.name)
        def done(name):
            hubmod.rename_crystal(item.path, name)
            self.draw_list_top(); self.build_list()
        self.ask_name('Rename %s' % item.name, item.name, 'Rename', done)

    def new_crystal(self, element, name=None):
        self.close_popup()
        path = hubmod.make_crystal(element, name)
        self.hub.say('Made %s. Put it on a portal and the game lets you make an Imaginator in it'
                     % os.path.splitext(os.path.basename(path))[0])
        self.group = 'Crystals'; self.query = ''
        self.draw_list_top(); self.build_list()

    def trap_cards(self, game=None):
        g = roster.GAME[game or self.game]
        cards = [TrapCard(t) for t in hubmod.list_traps()] if g.small == 'trap' else []
        return cards + ([CrystalCard(c) for c in hubmod.list_crystals()] if g.crystals else [])

    # ---- the list -----------------------------------------------------------------------------------
    def items(self, game=None):
        return roster.entries_for(game or self.game) + self.trap_cards(game)

    def build_list(self):
        if not hasattr(self, 'grid'):
            return
        for w in self.grid.winfo_children():
            w.destroy()
        items = roster.in_order([e for e in self.items() if e.matches(self.group) and self.query in e.label()], self.sort)
        self.trap_sig = self.file_cards_sig()
        cols, cw, ch, gap = 3, self.px(136), self.px(172), self.px(8)
        card_img = self.photo(('card', cw, ch), lambda: art.rounded_rect(cw, ch, self.px(12), RAISED))
        card_hover = self.photo(('card-h', cw, ch), lambda: art.rounded_rect(cw, ch, self.px(12), '#202533', '#2a3040'))
        face = self.px(88)
        for i, e in enumerate(items):
            card = tk.Canvas(self.grid, width=cw, height=ch, bg=CARD, highlightthickness=0, cursor='hand2')
            card.grid(row=i // cols, column=i % cols, padx=(0, gap if i % cols < cols - 1 else 0), pady=(0, gap))
            card._item = e
            self.nav.add(card, 'card', (0, 0, cw, ch), lambda e=e: self.nav.choose(e))
            bg = card.create_image(0, 0, image=card_img, anchor='nw')
            cy = self.px(14) + face // 2
            card.create_image(cw // 2, cy, image=self.picture(e, face))
            stone = self.stone(e.element, self.px(24))
            if stone:                                   # on the ring, at the lower right, the same on every card
                off = int(face / 2 * .7071)
                card.create_image(cw // 2 + off, cy + off, image=stone)
            # the name: centred, at most two lines, starting just under the picture; the small line sits at the bottom
            fnt = self.f(11, 'semi')
            lines = self.wrap(e.name, fnt, cw - self.px(16))
            if len(lines) > 2:
                fnt = self.f(10, 'semi'); lines = self.wrap(e.name, fnt, cw - self.px(12))
            lh = min(fnt.metrics('linespace'), self.px(17))     # Rubik's own line gap is too roomy for a card
            for k, line in enumerate(lines):
                card.create_text(cw // 2, self.px(106) + k * lh, text=line, font=fnt, fill=TEXT, anchor='n')
            sy = ch - self.px(15)
            if e.kind == 'crystalfile':                 # the Imaginator in it, once the game has made one
                line = 'Empty'
                if e.made:                              # its Imaginator: name and Battle Class, as much as fits
                    parts = [x for x in (e.imaginator if e.imaginator != e.name else '', e.battle_class) if x] or ['Imaginator']
                    line = ' · '.join(parts)
                    if self.f(9).measure(line) > cw - self.px(14):
                        line = parts[0]
                card.create_text(cw // 2, sy, text=line, font=self.f(9), fill=SECOND if e.made else MUTED)
                # rename: a pencil in the top left corner
                xc, yc, r = self.px(16), self.px(16), self.px(10)
                ring2 = card.create_oval(xc - r, yc - r, xc + r, yc + r, fill=CARD, outline=HAIRLINE)
                k = self.px(4)
                pen = [card.create_line(xc - k, yc + k, xc + k, yc - k, fill=SECOND, width=self.px(2), capstyle='round'),
                       card.create_line(xc - k - 1, yc + k + 1, xc - k + self.px(2), yc + k + 1, fill=SECOND, width=self.px(1))]
                for it in [ring2] + pen:
                    card.tag_bind(it, '<Enter>', lambda ev, c=card, ring=ring2, pen=pen: (
                        c.itemconfig(ring, fill=RAISED, outline=ACCENT), [c.itemconfig(x, fill=TEXT) for x in pen]))
                    card.tag_bind(it, '<Leave>', lambda ev, c=card, ring=ring2, pen=pen: (
                        c.itemconfig(ring, fill=CARD, outline=HAIRLINE), [c.itemconfig(x, fill=SECOND) for x in pen]))
            if e.kind == 'trapfile':                    # what this trap is holding
                if e.villain:
                    fnt = self.f(9); ic = self.px(16); tw = fnt.measure(e.villain_name)
                    x0 = cw // 2 - (ic + self.px(4) + tw) // 2
                    card.create_image(x0 + ic // 2, sy, image=self.villain(e.villain, ic))
                    card.create_text(x0 + ic + self.px(4), sy, text=e.villain_name, font=fnt, fill=SECOND, anchor='w')
                else:
                    card.create_text(cw // 2, sy, text='Empty', font=self.f(9), fill=MUTED)
            elif e.kind != 'crystalfile':
                card.create_text(cw // 2, sy, text=e.sub(), font=self.f(9), fill=MUTED)
            card._paths = []
            if self.maxed:                             # upgrade path switch, top left: the lit row is the path it gets
                for k, (key, half) in enumerate(roster.path_keys(e)):      # (a swapper's bottom half has its own, lower down)
                    self.draw_path_switch(card, key, half, self.px(80 if k else 6))
            if e.kind in ('trapfile', 'crystalfile'):
                # delete: an x in the top right corner
                xc, yc, r = cw - self.px(16), self.px(16), self.px(10)
                ring = card.create_oval(xc - r, yc - r, xc + r, yc + r, fill=CARD, outline=HAIRLINE)
                k = self.px(4)
                cross = [card.create_line(xc - k, yc - k, xc + k, yc + k, fill=SECOND, width=self.px(2), capstyle='round'),
                         card.create_line(xc - k, yc + k, xc + k, yc - k, fill=SECOND, width=self.px(2), capstyle='round')]
                for it in [ring] + cross:
                    card.tag_bind(it, '<Enter>', lambda ev, c=card, ring=ring, cross=cross: (
                        c.itemconfig(ring, fill='#3a1d22', outline=NEGATIVE), [c.itemconfig(x, fill=TEXT) for x in cross]))
                    card.tag_bind(it, '<Leave>', lambda ev, c=card, ring=ring, cross=cross: (
                        c.itemconfig(ring, fill=CARD, outline=HAIRLINE), [c.itemconfig(x, fill=SECOND) for x in cross]))

            card.bind('<Enter>', lambda ev, c=card, b=bg: c.itemconfig(b, image=card_hover), add='+')
            card.bind('<Leave>', lambda ev, c=card, b=bg: c.itemconfig(b, image=card_img), add='+')
            card.bind('<ButtonPress-1>', lambda ev, e=e: self.drag_start(ev, e))
            card.bind('<B1-Motion>', self.drag_move)
            card.bind('<ButtonRelease-1>', self.drag_end)
        self.root.after_idle(self.nav.show)
        if not items:
            text = 'No traps yet: use Add trap' if self.group == 'Traps' and not self.query else 'Nothing called that'
            tk.Label(self.grid, text=text, font=self.f(10), fg=SECOND, bg=CARD).grid(row=0, column=0, pady=self.px(24))
        self.list_canvas.yview_moveto(0)

    # ---- drag and drop ------------------------------------------------------------------------------
    @staticmethod
    def wrap(text, font, width):
        """Split a name into lines that fit (Tk's own wrapping leaves lines lopsided)."""
        lines, cur = [], ''
        for w in text.split():
            t = (cur + ' ' + w).strip()
            if cur and font.measure(t) > width:
                lines.append(cur); cur = w
            else:
                cur = t
        return lines + [cur]

    PATH_LOOKS = {'normal': ('#262b38', '#4a5266'), 'hover': ('#2f3647', ACCENT), 'pressed': ('#161a23', ACCENT)}

    def draw_path_switch(self, card, key, half, y0):
        """The upgrade path button, on the left: a filled, bordered button whose lit row is the path it gets."""
        x0, s = self.px(6), self.px(26)
        imgs = {k: self.photo(('pathsw', k, s), lambda f=f, o=o: art.rounded_rect(s, s, self.px(6), f, o))
                for k, (f, o) in self.PATH_LOOKS.items()}
        bg = card.create_image(x0, y0, image=imgs['normal'], anchor='nw')
        bw, bh, g = self.px(5), self.px(4), self.px(2)
        left = x0 + (s - (3 * bw + 2 * g)) // 2
        rows = []
        for row in (0, 1):
            y = y0 + self.px(7) + row * (bh + self.px(4))
            rows.append([card.create_rectangle(left + k * (bw + g), y, left + k * (bw + g) + bw, y + bh, width=1)
                         for k in range(3)])
        p = dict(card=card, bg=bg, imgs=imgs, rows=rows, items=[bg] + rows[0] + rows[1], key=key, half=half, y=y0, hover=False, tip=[])
        card._paths.append(p)
        self.paint_path_switch(p)
        def enter(ev):
            p['hover'] = True; card.itemconfig(bg, image=imgs['hover']); self.path_tip(p)
        def leave(ev):
            p['hover'] = False; card.itemconfig(bg, image=imgs['normal']); self.path_tip(p, False)
        for it in p['items']:
            card.tag_bind(it, '<Enter>', enter)
            card.tag_bind(it, '<Leave>', leave)
        # only there while the pointer is on this Skylander's card
        show = lambda state: [card.itemconfig(it, state=state) for it in p['items']]
        show('hidden')
        card.bind('<Enter>', lambda ev: show('normal'), add='+')
        card.bind('<Leave>', lambda ev: (show('hidden'), self.path_tip(p, False)), add='+')

    def path_tip(self, p, on=True):
        """A small label next to the button: which path this Skylander (or this half of it) gets."""
        card = p['card']
        for it in p['tip']:
            card.delete(it)
        p['tip'] = []
        if not on:
            return
        text = 'Bottom path' if self.paths.get(p['key'], False) else 'Top path'
        if p['half']:
            text = p['half'] + '\n' + text
        fnt = self.f(9, 'semi'); w, h = max(map(fnt.measure, text.split('\n'))) + self.px(16), self.px(36 if p['half'] else 22)
        x, y = self.px(36), p['y'] + self.px(13) - h // 2
        img = self.photo(('tip', text, w), lambda: art.rounded_rect(w, h, self.px(6), '#0b0d14', '#4a5266'))
        p['tip'] = [card.create_image(x, y, image=img, anchor='nw'),
                    card.create_text(x + w // 2, y + h // 2, text=text, font=fnt, fill=TEXT, justify='center')]

    def paint_path_switch(self, p):
        bottom = self.paths.get(p['key'], False)
        for row, rects in enumerate(p['rows']):
            on = (row == 1) == bottom
            for r in rects:
                p['card'].itemconfig(r, fill=ACCENT if on else '#3a4152', outline=ACCENT if on else '#56607a')

    def press_path_switch(self, p):
        """Click: the button sinks a pixel and darkens, the path flips, then it comes back up."""
        card = p['card']
        card.itemconfig(p['bg'], image=p['imgs']['pressed'])
        for it in p['items']:
            card.move(it, 1, 1)
        self.toggle_path(p['key'])
        if p['hover']:
            self.path_tip(p)                            # the label follows the new path
        def release():
            if card.winfo_exists():
                for it in p['items']:
                    card.move(it, -1, -1)
                card.itemconfig(p['bg'], image=p['imgs']['hover' if p['hover'] else 'normal'])
        self.root.after(140, release)

    def toggle_path(self, key):
        if not self.paths.pop(key, False):
            self.paths[key] = True
        places.save(bottom_paths=self.paths)
        for card in self.grid.winfo_children():        # (also when it was switched in the compact version)
            for p in getattr(card, '_paths', []):
                if p['key'] == key:
                    self.paint_path_switch(p)

    def drag_start(self, ev, item):
        self.close_popup(); self.nav.cancel()
        for p in ev.widget._paths:
            if ev.x < self.px(34) and -self.px(6) <= ev.y - p['y'] < self.px(28):
                self.drag = None
                return self.press_path_switch(p)                             # a path switch
        if item.kind in ('trapfile', 'crystalfile') and ev.x > ev.widget.winfo_width() - self.px(30) and ev.y < self.px(30):
            self.drag = None
            return self.root.after_idle(lambda: self.delete_trap(item))     # the x in the corner
        if item.kind == 'crystalfile' and ev.x < self.px(30) and ev.y < self.px(30):
            self.drag = None
            return self.root.after_idle(lambda: self.rename_crystal(item))  # the pencil in the other corner
        self.drag = {'item': item, 'x': ev.x_root, 'y': ev.y_root, 'ghost': None, 'over': None}

    def delete_trap(self, item):
        """Delete a trap made in the app (to the Recycle Bin); asks first if a villain is in it."""
        from tkinter import messagebox
        if self.trap_in_use(item.path, self.hub.snapshot()):
            return self.hub.say('Take %s off the portal first' % item.name)
        if item.kind == 'crystalfile':
            who = item.imaginator or 'an Imaginator'
            if item.made and not messagebox.askyesno(
                    'Delete %s?' % item.name,
                    '%s holds %s.\n\nDeleting the crystal deletes %s too.\n\nDelete %s anyway?'
                    % (item.name, who, who, item.name), icon='warning', default='no', parent=self.root):
                return
        elif item.villain and not messagebox.askyesno(
                'Delete %s?' % item.name,
                '%s has %s in it.\n\nDeleting the trap lets %s go: the villain goes with it.\n\nDelete %s anyway?'
                % (item.name, item.villain_name, item.villain_name, item.name), icon='warning', default='no', parent=self.root):
            return
        if recycle(item.path):
            self.hub.say('Deleted %s (it is in the Recycle Bin)' % item.name)
        else:
            self.hub.say("Couldn't delete %s" % item.name)
        self.draw_list_top(); self.build_list()

    def drag_move(self, ev):
        d = self.drag
        if not d:
            return
        size = self.px(112)
        if not d['ghost'] and abs(ev.x_root - d['x']) + abs(ev.y_root - d['y']) > self.px(6):
            g = tk.Toplevel(self.root); g.overrideredirect(True); g.attributes('-topmost', True)
            g.attributes('-transparentcolor', '#010203'); g.configure(bg='#010203')
            tk.Label(g, image=self.picture(d['item'], size), bg='#010203', bd=0).pack()
            d['ghost'] = g
            self.redraw(force=True)                     # swappers: show the top and bottom circles
        if d['ghost']:
            d['ghost'].geometry('+%d+%d' % (ev.x_root - size // 2, ev.y_root - size // 2))
            over = self.target_at(ev.x_root, ev.y_root, d['item'])
            if over != d['over']:
                d['over'] = over; self.redraw(force=True)

    def drag_end(self, ev):
        d = self.drag; self.drag = None
        if not d:
            return
        if d['ghost']:
            d['ghost'].destroy()
        target = self.target_at(ev.x_root, ev.y_root, d['item'])
        if target and d['ghost']:
            self.drop(d['item'], target)
        self.redraw(force=True)

    def drop(self, item, target):
        snap = self.hub.snapshot()
        if item.kind == 'pack':
            return self.hub.add_item(item)
        if item.kind == 'crystalfile':                   # a Creation Crystal goes on a player's portal
            if target[0] != 'player':
                return
            if self.trap_in_use(item.path, snap):
                return self.hub.say('%s is already on the portal' % item.name)
            if not self.make_room(target[1], snap):
                return
            return self.hub.add_crystal(item.path, target[1])
        if item.kind in ('vehicle', 'trapfile'):
            kind = 'trap' if item.kind == 'trapfile' else 'vehicle'
            on = snap['small'][kind]
            if item.kind == 'trapfile' and self.trap_in_use(item.path, snap):
                return self.hub.say('%s is already on the portal' % item.name)
            if on is not None:                           # swap: the one on the small portal comes off first
                if on.kind == 'real':
                    return self.hub.say('%s is a real toy: lift it off your portal first' % on.name)
                if item.kind == 'vehicle' and getattr(on, 'entry', None) is item:
                    return
                self.hub.remove_small(kind)
            return self.hub.add_small(item.path if item.kind == 'trapfile' else item, self.game, self.maxed)
        if target[0] != 'player':
            return
        p = target[1]
        on = snap['players'][p]
        if item.kind != 'swap' and on is not None and on.kind != 'real' and getattr(on, 'entry', None) is item and not on.partner \
                and (not self.maxed or getattr(on, 'bottom_path', False) == self.paths.get(item.file_key, False)):
            return                                       # it's already the one on there (and on the same path)
        if not self.make_room(p, snap):
            return
        if item.kind == 'swap':
            b = self.build_state[p] or {'top': None, 'bottom': None}
            b[target[2] or 'top'] = item
            self.build_state[p] = b
            return
        self.build_state[p] = None
        self.hub.add(item, p, self.game, self.maxed, self.paths.get(item.file_key, False))

    def on_target(self, target):
        """What is on the portal a target means, or None."""
        snap = self.hub.snapshot()
        return snap['small'][self.g.small] if target[0] == 'small' else snap['players'][target[1]]

    def make_room(self, p, snap):
        """Take whatever is on player p's portal off so a new one can go on (no need to press Take off).
        False if a real toy is there: that one only comes off by lifting it off the real portal."""
        on = snap['players'][p]
        if on is None:
            return True
        if on.kind == 'real':
            self.hub.say('%s is a real toy: lift it off your portal first' % on.name)
            return False
        self.hub.remove(p)
        return True

    @staticmethod
    def trap_in_use(path, snap):
        return any(f and f.file and os.path.normcase(f.file) == os.path.normcase(path) for f in list(snap['small'].values()) + snap['players'])

    def target_at(self, x, y, item):
        """('player', p, 'top'/'bottom'/None) or ('small',) under the pointer."""
        w = self.root.winfo_containing(x, y)
        if item.kind == 'pack':                          # goes on the portal next to the players: drop it anywhere on one
            return ('items',) if w is self.small_c or w is self.items_c or w in self.portals else None
        small = item.kind in ('vehicle', 'trapfile')
        if small:
            return ('small',) if w is self.small_c or w in self.portals else None
        for i, c in enumerate(self.portals):
            if w is c:
                half = None
                if item.kind == 'swap':
                    cx, ty, by, r = self.circles(c)
                    half = 'top' if y - c.winfo_rooty() < (ty + by) / 2 else 'bottom'
                return ('player', i, half)
        return None

    def circles(self, c):
        """Where the Swap Force top and bottom circles sit on a portal: (centre x, top y, bottom y, radius)."""
        W, H = max(c.winfo_width(), self.px(200)), max(c.winfo_height(), self.px(320))
        r = int(min(W * .2, H * .14))
        ty = int(H * .17) + r
        return W // 2, ty, ty + 2 * r + self.px(12), r

    def file_cards_sig(self, game=None):
        return tuple((t.path, getattr(t, 'villain', None), getattr(t, 'imaginator', None), getattr(t, 'made', None))
                     for t in self.trap_cards(game))

    # ---- drawing ------------------------------------------------------------------------------------
    def poll(self):
        try:
            if self.g.small == 'trap' or self.g.crystals:   # a trap caught something / a crystal got an Imaginator
                sig = self.file_cards_sig()
                if sig != self.trap_sig:
                    self.draw_list_top(); self.build_list()
            self.check_update(); self.follow_cemu(); self.remember()
            if self.hub.imported:                        # old saves are in: they're in the Individual Progression list
                self.hub.imported = False
                self.maxed = False; places.save(maxed=False)
                self.build_list(); self.draw_list_top()
            if not self.hidden:
                self.redraw()
        finally:
            self.root.after(250, self.poll)

    def redraw(self, force=False):
        snap = self.hub.snapshot()
        figsig = lambda f: (id(f), f.state, f.level, f.note, f.name, id(f.partner), str(f.villain)) if f else None
        sig = (tuple(figsig(f) for f in snap['players']), tuple(figsig(f) for f in snap['small'].values()), snap['running'],
               tuple(id(f) for f in snap['items']), tuple(id(f) for f in snap['waiting']), tuple(snap['unreadable']),
               snap['cemu'], snap['portal'], snap['emulated_on'], snap.get('normal_build'), self.game, update.label(),
               tuple(m[1] for m in snap['messages'] if time.time() - m[0] < 12),
               self.drag and self.drag.get('over'), bool(self.drag and self.drag.get('ghost')),
               tuple(c.winfo_width() for c in self.portals), self.small_c.winfo_width(),
               tuple((b['top'] and b['top'].name, b['bottom'] and b['bottom'].name) if b else None for b in self.build_state))
        if sig == self.last_sig and not force:
            return
        self.last_sig = sig
        self.draw_header(snap)
        for p in range(2):
            self.draw_portal(p, snap['players'][p], snap)
        if self.g.small:
            self.draw_small(snap)
        self.show_items_bar(bool(snap['items']))
        if snap['items']:
            self.draw_items(snap)
        self.nav.show()

    def status_item(self, c, x, y, text, colour):
        """A quiet status: a small dot and a line of secondary text, laid out from the right edge."""
        fnt = self.f(10)
        w = fnt.measure(text)
        c.create_text(x, y, text=text, font=fnt, fill=SECOND, anchor='e')
        r = self.px(4)
        c.create_oval(x - w - self.px(8) - 2 * r, y - r, x - w - self.px(8), y + r, fill=colour, outline='')
        return w + self.px(8) + 2 * r

    def draw_header(self, snap):
        c = self.header; self.wipe(c)
        W, H = c.winfo_width(), int(c.cget('height'))
        y = H // 2
        mark = self.photo(('mark', self.px(28)), lambda: art._game_image('app.png').resize((self.px(28), self.px(28))))
        c.create_image(0, y, image=mark, anchor='w')
        c.create_text(self.px(40), y, text='EveryLander', font=self.f(13, 'semi'), fill=TEXT, anchor='w')
        x = W - self.gear_button(c, W, y) - self.px(12)
        if snap['cemu'] == 'off' and self.g.wii_u:
            x -= self.button(c, x, y, 'Start ' + self.g.name, True, lambda: self.hub.start_game(self.game, self.opt['fullscreen']), anchor='e') + self.px(12)
            x -= self.button(c, x, y, 'Game folder', False, self.choose_game_folder, anchor='e') + self.px(24)
        state = snap['cemu']
        if state == 'off':
            cemu = ('Cemu is closed', MUTED)
        elif snap['emulated_on'] is False:
            cemu = ("Cemu's pretend portal is off", NEGATIVE)
        elif snap.get('normal_build'):
            cemu = ('Normal Cemu.exe: real toys stay off', WARN)
        else:
            playing = roster.GAME[snap['running']].name + ' is running' if snap.get('running') else 'A game is running'
            cemu = (playing if state == 'game' else 'Cemu is open, no game yet', POSITIVE if state == 'game' else WARN)
        portal = ('Real portal connected', POSITIVE) if snap['portal'] else ('No real portal plugged in', MUTED)
        x -= self.status_item(c, x, y, *portal) + self.px(24)
        x -= self.status_item(c, x, y, *cemu) + self.px(32)
        # the latest message, or what else is on the real portal, between the name and the status
        left = self.px(40) + self.f(13, 'semi').measure('EveryLander') + self.px(32)
        if update.label():
            left += self.button(c, left - self.px(12), y, update.label(), False, self.press_update, anchor='w', border=ACCENT) + self.px(12)
        recent = [m for t, m in snap['messages'] if time.time() - t < 12]
        text, col = (recent[-1].rstrip('.'), TEXT) if recent else (self.portal_extras(snap), SECOND)
        if text and x - left > self.px(80):
            fnt = self.f(10)
            while fnt.measure(text) > x - left and len(text) > 4:
                text = text[:-2].rstrip() + '…' if not text.endswith('…') else text[:-2] + '…'
            c.create_text(left, y, text=text, font=fnt, fill=col, anchor='w')

    def gear_button(self, c, x, y):
        """Opens the options. (After this click is over: it would count as a click outside the menu and shut it.)"""
        s = self.px(32); press = lambda: self.root.after_idle(self.opt.open)
        face = lambda fill: self.photo(('gearbtn', s, fill), lambda: art.rounded_rect(s, s, self.px(8), fill, HAIRLINE))
        bg = c.create_image(x - s, y, image=face(RAISED), anchor='w')
        mark = c.create_image(x - s // 2, y, image=self.photo(('gear', s), lambda: art.gear(self.px(18), TEXT)))
        for it in (bg, mark):
            c.tag_bind(it, '<Enter>', lambda e: (c.itemconfig(bg, image=face('#232836')), c.config(cursor='hand2')))
            c.tag_bind(it, '<Leave>', lambda e: (c.itemconfig(bg, image=face(RAISED)), c.config(cursor='')))
            c.tag_bind(it, '<Button-1>', lambda e: press())
        self.nav.add(c, 'Options', (x - s, y - s // 2, x, y + s // 2), press)
        return s

    def choose_game_folder(self):
        from tkinter import filedialog
        name = 'Skylanders ' + self.g.name
        d = filedialog.askdirectory(parent=self.root, initialdir=places.game_folder(self.game), mustexist=True,
                                    title='Choose the folder %s is in' % name)
        if not d:
            return
        game = places.find_game(d, self.game)
        if not game:
            self.hub.say("There's no %s game file in that folder (.wux, .wud, .wua or an extracted game with its name)" % name)
            return
        places.set_game_folder(self.game, os.path.normpath(d))
        self.hub.say('%s will start from %s' % (self.g.name, os.path.basename(game)))

    def portal_extras(self, snap):
        extra = []
        if snap['waiting']:
            extra.append('Waiting for a free player: ' + ', '.join(f.name for f in snap['waiting']))
        if snap['unreadable']:
            extra.append("A toy on your real portal couldn't be read. Lift it off and put it back")
        return '   ·   '.join(extra)

    def level_line(self, fig, snap):
        """The level as the running game sees it (Giants stops at 15, later games at 20)."""
        if not fig.level:
            return ''
        cap = roster.GAME[snap['running']].level_cap if snap.get('running') else 20
        return 'Level %d' % min(fig.level, cap) + (' · max' if fig.level >= cap else '')

    def draw_portal(self, p, fig, snap):
        c = self.portals[p]; self.wipe(c)
        W, H = max(c.winfo_width(), self.px(200)), max(c.winfo_height(), self.px(320))
        d = self.drag if self.drag and self.drag.get('ghost') else None
        over = d and d.get('over') and d['over'][0] == 'player' and d['over'][1] == p
        swap_drag = d and d['item'].kind == 'swap'
        building = fig is None and (self.build_state[p] or swap_drag)
        if over:
            glow = NEGATIVE if fig is not None and fig.kind == 'real' else ACCENT
        else:
            glow = roster.ELEMENTS[fig.element][0] if fig and fig.element in roster.ELEMENTS else None
        bg = art.portal_background(W, H, hue=PORTAL_HUE[p], glow=glow, brightness=1.0 if (fig or over or building) else .6,
                                   radius=self.px(16), hairline=HAIRLINE)
        img = ImageTk.PhotoImage(bg); self.images[('portal', p)] = img
        c.create_image(0, 0, image=img, anchor='nw')
        pad = self.px(20)
        c.create_text(pad, self.px(28), text='Player %d' % (p + 1), font=self.f(14, 'semi'), fill=TEXT, anchor='w')
        if building:
            return self.draw_builder(c, p, W, H, d)
        swirl = int(H * .7)
        if fig is None:
            mid = int(H * .44)
            c.create_text(W // 2, mid, text=('Put it here' if d.get('pad') else 'Drop to add') if over else 'Drag a Skylander here', font=self.f(15, 'semi'), fill=TEXT)
            c.create_text(W // 2, mid + self.px(28), text='or put a toy on your real portal', font=self.f(10), fill=SECOND)
            return
        tag = {'real': 'Real toy', 'added': 'Fully maxed', 'cemu': "Loaded in Cemu's window"}[fig.kind]
        if fig.crystal:
            tag = 'Creation Crystal' if fig.kind != 'real' else 'Real Creation Crystal'
        if fig.kind == 'added' and fig.file and os.path.normcase(fig.file).startswith(os.path.normcase(hubmod.PROGRESS_DIR)):
            tag = 'Individual progression'
        c.create_text(W - pad, self.px(28), text=tag, font=self.f(9), fill=SECOND, anchor='e')
        size = max(self.px(96), min(self.px(208), int(W * .6), swirl - self.px(84)))
        c.create_image(W // 2, swirl - size // 2 - self.px(8), image=self.figure_picture(fig, size))
        # name and level sit on the calm band under the swirl
        ny = min(int(H * .82), H - self.px(98))
        c.create_text(W // 2, ny, text=fig.name, font=self.f(19, 'semi'), fill=TEXT, width=W - 2 * pad)
        line = self.level_line(fig, snap)
        if fig.crystal:
            im = fig.imaginator or {}
            if im.get('made'):
                line = ' · '.join(x for x in (im.get('name') if im.get('name') != fig.name else '',
                                              (im.get('battle_class') or 'An') + ' Imaginator') if x)
            else:
                line = 'Make your Imaginator in the game'
        if fig.half and not fig.partner:
            line = 'Put the other half on too'
        if fig.state == 'loading':
            line = 'Putting it on the portal'
        elif fig.state == 'waiting':
            line = fig.note or 'Waiting'
        elif fig.state == 'error':
            line = 'Problem: ' + fig.note
        fnt = self.f(11)
        stone = self.stone(fig.element, self.px(20)) if fig.element else None
        sw = self.px(28) if stone else 0
        tw = fnt.measure(line)
        x0 = W // 2 - (sw + tw) // 2
        ly = ny + self.px(30)
        if stone:
            c.create_image(x0 + self.px(10), ly, image=stone)
        c.create_text(x0 + sw, ly, text=line, font=fnt, fill=NEGATIVE if fig.state == 'error' else SECOND, anchor='w')
        by = H - self.px(32)
        if fig.kind != 'real':
            self.button(c, W // 2, by, 'Take off', False, lambda p=p: self.hub.remove(p))
        else:
            c.create_text(W // 2, by, text='Lift the toy off your portal to take it off', font=self.f(9), fill=MUTED)

    def draw_builder(self, c, p, W, H, d):
        """Swap Force: a circle for the top half and one for the bottom, then Put on portal."""
        b = self.build_state[p] or {'top': None, 'bottom': None}
        cx, ty, by, r = self.circles(c)
        over_half = d['over'][2] if d and d.get('over') and d['over'][0] == 'player' and d['over'][1] == p else None
        for half, cy in (('top', ty), ('bottom', by)):
            e = b[half]
            hot = over_half == half
            ring = self.photo(('ring', r, hot, bool(e)), lambda: self.ring_image(r, hot, bool(e)))
            c.create_image(cx, cy, image=ring)
            if e:
                c.create_image(cx, cy, image=self.portrait(e.key, e.name, e.element, 2 * r - self.px(8)))
            else:
                c.create_text(cx, cy - self.px(8), text='Top half' if half == 'top' else 'Bottom half', font=self.f(11, 'semi'),
                              fill=TEXT if hot else SECOND)
                c.create_text(cx, cy + self.px(12), text='Drop a swapper here', font=self.f(9), fill=MUTED)
        chosen = b['top'] or b['bottom']
        ny = min(int(H * .82), H - self.px(98))
        if not chosen:
            c.create_text(W // 2, ny, text='Pick the top and bottom', font=self.f(15, 'semi'), fill=TEXT)
            c.create_text(W // 2, ny + self.px(30), text='or drop one swapper for both halves', font=self.f(10), fill=SECOND)
            return
        top, bottom = b['top'] or chosen, b['bottom'] or chosen
        c.create_text(W // 2, ny, text=roster.swap_name(top, bottom), font=self.f(19, 'semi'), fill=TEXT, width=W - self.px(40))
        sub = ('%s on top, %s on the bottom' % (top.name, bottom.name)) if top is not bottom else 'Both halves of %s' % top.name
        c.create_text(W // 2, ny + self.px(30), text=sub, font=self.f(10), fill=SECOND, width=W - self.px(40))
        by_ = H - self.px(32)
        fnt = self.f(10, 'semi')
        wa, wb = fnt.measure('Put on portal') + self.px(32), fnt.measure('Cancel') + self.px(32)
        x0 = W // 2 - (wa + wb + self.px(8)) // 2
        self.button(c, x0, by_, 'Put on portal', True, lambda p=p: self.confirm_swap(p), anchor='w')
        self.button(c, x0 + wa + self.px(8), by_, 'Cancel', False, lambda p=p: self.cancel_swap(p), anchor='w')

    def ring_image(self, r, hot, filled):
        from PIL import Image, ImageDraw
        big = 4; s = 2 * r * big
        im = Image.new('RGBA', (s, s), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        fill = (11, 13, 20, 150) if not filled else (0, 0, 0, 0)
        col = art._hex(ACCENT) + (255,) if hot else (238, 240, 245, 110)
        dr.ellipse([big, big, s - big - 1, s - big - 1], fill=fill, outline=col, width=big * (3 if hot else 2))
        return im.resize((2 * r, 2 * r), Image.LANCZOS)

    def confirm_swap(self, p):
        b = self.build_state[p]
        if not b:
            return
        chosen = b['top'] or b['bottom']
        self.build_state[p] = None
        self.add_swap(b['top'] or chosen, b['bottom'] or chosen, p, self.game)
        self.redraw(force=True)

    def add_swap(self, top, bottom, p, game):
        paths = self.paths.get(top.file_key + '_top', False), self.paths.get(bottom.file_key + '_bottom', False)
        self.hub.add_swap(top, bottom, p, game, self.maxed, paths)

    def cancel_swap(self, p):
        self.build_state[p] = None
        self.redraw(force=True)

    def draw_small(self, snap):
        """The small portal under the players: Trap Team's trap, or a SuperChargers vehicle."""
        c = self.small_c; self.wipe(c)
        W, H = max(c.winfo_width(), self.px(300)), max(c.winfo_height(), self.px(120))
        what = 'trap' if self.g.small == 'trap' else 'vehicle'
        fig = snap['small'][what]
        d = self.drag if self.drag and self.drag.get('ghost') else None
        over = d and d.get('over') == ('small',)
        glow = (NEGATIVE if fig is not None and fig.kind == 'real' else ACCENT) if over else (roster.ELEMENTS[fig.element][0] if fig and fig.element in roster.ELEMENTS else None)
        bg = art.portal_background(W, H, hue=SMALL_HUE, glow=glow, brightness=.5 if fig else (.8 if over else .45),
                                   radius=self.px(14), hairline=HAIRLINE)
        img = ImageTk.PhotoImage(bg); self.images[('portal', 'small')] = img
        c.create_image(0, 0, image=img, anchor='nw')
        pad = self.px(16)
        c.create_text(pad, self.px(22), text=what.capitalize(), font=self.f(11, 'semi'), fill=TEXT, anchor='w')
        if fig is None:
            c.create_text(W // 2, H // 2, text=('Put it here' if d.get('pad') else 'Drop to add') if over else 'Drag a %s here' % what, font=self.f(13, 'semi'), fill=TEXT)
            c.create_text(W // 2, H // 2 + self.px(24), text='or put one on your real portal', font=self.f(9), fill=SECOND)
            return
        size = H - self.px(36)
        c.create_image(pad + size // 2, H // 2 + self.px(8), image=self.figure_picture(fig, size))
        x = pad + size + self.px(16)
        c.create_text(x, H // 2 - self.px(18), text=fig.name, font=self.f(14, 'semi'), fill=TEXT, anchor='w')
        if fig.state != 'on':
            line, col = ({'loading': 'Putting it on the portal', 'waiting': fig.note or 'Waiting'}.get(fig.state, 'Problem: ' + fig.note),
                         NEGATIVE if fig.state == 'error' else SECOND)
            c.create_text(x, H // 2 + self.px(10), text=line, font=self.f(10), fill=col, anchor='w')
        elif fig.small == 'trap':
            v = fig.villain or {}
            if v.get('id'):
                ic = self.px(24)
                c.create_image(x + ic // 2, H // 2 + self.px(12), image=self.villain(v['id'], ic))
                c.create_text(x + ic + self.px(8), H // 2 + self.px(12), text=v['name'], font=self.f(11), fill=TEXT, anchor='w')
            else:
                c.create_text(x, H // 2 + self.px(12), text='Empty: catch a villain with it', font=self.f(11), fill=TEXT, anchor='w')
        else:
            sub = (fig.entry.sub() + ' · every upgrade') if fig.entry else 'Vehicle'
            c.create_text(x, H // 2 + self.px(12), text=sub, font=self.f(11), fill=TEXT, anchor='w')
        if fig.kind != 'real':
            self.button(c, W - pad, H - self.px(28), 'Take off', False, lambda: self.hub.remove_small(what), anchor='e')
        else:
            c.create_text(W - pad, H - self.px(28), text='Lift it off your portal', font=self.f(9), fill=MUTED, anchor='e')


def main():
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('EveryLander.App')   # own taskbar icon
    except Exception:
        pass
    only = tray.OnlyOne()
    if not only.first:                                     # it's already open (maybe in the tray): that one comes up
        return
    tray.forget_exe()
    root = tk.Tk()
    try:
        root.iconbitmap(default=os.path.join(art.ART_DIR, 'app.ico'))
        # every size drawn separately, so the taskbar and Task Manager don't shrink a big one into a blur
        root._icons = [tk.PhotoImage(file=os.path.join(art.ART_DIR, 'icon_%d.png' % s)) for s in (256, 64, 48, 32, 24, 16)]
        root.iconphoto(True, *root._icons)
    except Exception:
        pass
    app = App(root)
    app.only = only
    if not app.hidden:
        app.show()
    root.mainloop()


if __name__ == '__main__':
    main()
