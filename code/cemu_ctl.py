"""Drives Cemu's Tools > Emulated USB Devices window (the pretend Skylanders portal) with window messages,
so the app can put figures on and take them off without anyone clicking in Cemu."""
import os, time, ctypes, ctypes.wintypes, threading, win32gui, win32process, win32con, win32api

_U = ctypes.windll.user32


def _text(hwnd):
    """Reads a control's text in another program (GetWindowText only sees a stale copy)."""
    buf = ctypes.create_unicode_buffer(512); res = ctypes.c_size_t()
    _U.SendMessageTimeoutW(hwnd, win32con.WM_GETTEXT, 512, buf, 0x2, 2000, ctypes.byref(res))   # SMTO_ABORTIFHUNG
    return buf.value


def _set_text(hwnd, s):
    return _U.SendMessageW(hwnd, win32con.WM_SETTEXT, 0, ctypes.c_wchar_p(s))

MENU_EMULATED_USB = 20603      # MAINFRAME_MENU_ID_TOOLS_EMULATED_USB_DEVICES in Cemu 2.6
ROWS = 16
import places


def _exe_of(hwnd):
    try:
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
        h = win32api.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        try: return win32process.GetModuleFileNameEx(h, 0) if False else _query_name(h)
        finally: win32api.CloseHandle(h)
    except Exception:
        return ''


def _query_name(h):
    import ctypes
    buf = ctypes.create_unicode_buffer(1024); n = ctypes.c_ulong(1024)
    ctypes.windll.kernel32.QueryFullProcessImageNameW(int(h), 0, buf, ctypes.byref(n))
    return buf.value


DIALOG_TITLE = 'Open Skylander dump'
_WinEventProc = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_long,
                                   ctypes.c_long, ctypes.c_uint32, ctypes.c_uint32)


def _hide(hwnd):
    """Fully transparent, off-screen and out of the taskbar: the window still works, nobody sees it."""
    ex = _U.GetWindowLongW(hwnd, -20)
    _U.SetWindowLongW(hwnd, -20, ex | 0x80000 | 0x80)              # WS_EX_LAYERED | WS_EX_TOOLWINDOW
    _U.SetLayeredWindowAttributes(hwnd, 0, 0, 2)                   # LWA_ALPHA, alpha 0
    _U.SetWindowPos(hwnd, 0, -32000, -32000, 0, 0, 0x1 | 0x4 | 0x10)   # NOSIZE | NOZORDER | NOACTIVATE


class _DialogHider(threading.Thread):
    """Watches for Cemu's "Open Skylander dump" window and hides it before it is drawn."""

    def __init__(self):
        super().__init__(daemon=True)
        self.ready = threading.Event()

    def run(self):
        buf = ctypes.create_unicode_buffer(64)

        def on_event(hook, event, hwnd, id_object, id_child, thread, ms):
            if id_object != 0 or not hwnd:                           # OBJID_WINDOW only
                return
            if _U.GetWindowTextW(hwnd, buf, 64) and buf.value == DIALOG_TITLE:
                _U.GetClassNameW(hwnd, buf, 64)
                if buf.value == '#32770':
                    _hide(hwnd)
        self._proc = _WinEventProc(on_event)                             # keep a reference
        # EVENT_OBJECT_CREATE .. EVENT_OBJECT_SHOW, and name changes (the title is set just after creation)
        self._hooks = [_U.SetWinEventHook(0x8000, 0x8002, None, self._proc, 0, 0, 0),
                       _U.SetWinEventHook(0x800C, 0x800C, None, self._proc, 0, 0, 0)]
        self.ready.set()
        msg = ctypes.wintypes.MSG()
        while _U.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            _U.TranslateMessage(ctypes.byref(msg)); _U.DispatchMessageW(ctypes.byref(msg))


_hider = None


def _start_hider():
    global _hider
    if _hider is None:
        _hider = _DialogHider(); _hider.start(); _hider.ready.wait(2)


def _top_windows():
    out = []
    win32gui.EnumWindows(lambda h, _: out.append(h), None)
    return out


def screen_of(hwnd):
    """The screen a window is on: (left, top, right, bottom)."""
    return win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd, 2))['Monitor']


def screen_taken():
    """Has a program got a whole screen to itself, so that nothing can be shown over it?"""
    return bool(ctypes.windll.gdi32.D3DKMTCheckExclusiveOwnership() & 0xff)


class Cemu:
    def __init__(self):
        self.main = None; self.usb = None; self.rows = []   # rows: (edit, load, clear)

    # ---- finding Cemu -------------------------------------------------------------------------
    def find(self):
        """Returns True if a Cemu 2.6 from the cemu_2.6 folder is running."""
        if self.main and win32gui.IsWindow(self.main):
            return True
        self.main = None; self.usb = None; self.rows = []
        for h in _top_windows():
            if win32gui.GetClassName(h) == 'wxWindowNR' and win32gui.GetWindowText(h).startswith('Cemu 2'):
                exe = _exe_of(h)
                if os.path.normcase(os.path.dirname(exe)) == os.path.normcase(places.cemu_dir()):
                    self.main = h; self.exe = exe
                    return True
        return False

    def is_portal_app_build(self):
        return self.find() and os.path.basename(self.exe).lower() == 'cemu (portal app).exe'

    def game_running(self):
        return self.find() and 'TitleId:' in win32gui.GetWindowText(self.main)

    def title(self):
        """Cemu's window title: it names the game once one is running."""
        return win32gui.GetWindowText(self.main) if self.find() else ''

    def share_screen(self):
        """Fullscreen Cemu covers the screen exactly, and then the graphics driver gives it the whole screen: Windows
        can't show anything on top, not even the compact EveryLander. One extra row of pixels, below the bottom edge
        where nobody sees it, and the driver leaves the screen shared."""
        if not self.main or win32gui.IsIconic(self.main) or win32gui.GetWindowLong(self.main, -16) & 0xC00000 == 0xC00000:
            return                                       # (it has a title bar: not fullscreen)
        x, y, r, b = screen_of(self.main)
        if win32gui.GetWindowRect(self.main) == (x, y, r, b):
            _U.SetWindowPos(self.main, 0, x, y, r - x, b - y + 1, 0x4 | 0x10 | 0x4000)     # keep order, no focus, don't wait

    def _pid(self):
        return win32process.GetWindowThreadProcessId(self.main)[1]

    def _own_top(self, title):
        pid = self._pid()
        for h in _top_windows():
            if win32gui.GetWindowText(h) == title and win32process.GetWindowThreadProcessId(h)[1] == pid:
                return h

    # ---- the Emulated USB Devices window ------------------------------------------------------
    def ensure_usb_window(self, timeout=5.0):
        if not self.find():
            raise RuntimeError('Cemu is not running')
        if self.usb and win32gui.IsWindow(self.usb) and self.rows:
            return
        self.usb = self._own_top('Emulated USB Devices')
        if not self.usb:
            win32gui.PostMessage(self.main, win32con.WM_COMMAND, MENU_EMULATED_USB, 0)
            end = time.time() + timeout
            while not self.usb and time.time() < end:
                time.sleep(0.1); self.usb = self._own_top('Emulated USB Devices')
            if not self.usb:
                raise RuntimeError("Couldn't open Cemu's Emulated USB Devices window")
            # tuck it out of the way; it still works while minimised
            win32gui.ShowWindow(self.usb, win32con.SW_SHOWMINNOACTIVE)
        kids = []
        win32gui.EnumChildWindows(self.usb, lambda h, _: kids.append(h), None)
        box = next(h for h in kids if win32gui.GetWindowText(h) == 'Skylanders Manager')
        row_kids = [h for h in kids if win32gui.GetParent(h) == box]
        self.portal_checkbox = next(h for h in row_kids if win32gui.GetWindowText(h) == 'Emulate Skylander Portal')
        edits = [h for h in row_kids if win32gui.GetClassName(h) == 'Edit']
        loads = [h for h in row_kids if win32gui.GetWindowText(h) == 'Load']
        clears = [h for h in row_kids if win32gui.GetWindowText(h) == 'Clear']
        assert len(edits) == len(loads) == len(clears) == ROWS, (len(edits), len(loads), len(clears))
        self.rows = list(zip(edits, loads, clears))

    def portal_enabled(self):
        self.ensure_usb_window()
        return win32gui.SendMessage(self.portal_checkbox, win32con.BM_GETCHECK, 0, 0) == 1

    def row_names(self):
        """What Cemu shows in each of its 16 rows ('None' when empty)."""
        self.ensure_usb_window()
        return [_text(e) for e, _, _ in self.rows]

    # ---- putting figures on / taking them off --------------------------------------------------
    def load(self, row, path, timeout=8.0):
        """Loads a .sky file into one of Cemu's rows (0-15) through its own Load button."""
        self.ensure_usb_window()
        path = os.path.abspath(path)
        assert os.path.isfile(path), path
        edit, load_btn, _ = self.rows[row]
        if _text(edit) != "None":
            raise RuntimeError("Cemu row %d already has a figure" % (row + 1))
        _start_hider()
        win32gui.PostMessage(load_btn, win32con.BM_CLICK, 0, 0)
        dlg = None; end = time.time() + timeout
        while not dlg and time.time() < end:
            time.sleep(0.01); dlg = self._own_top(DIALOG_TITLE)
        if not dlg:
            raise RuntimeError("Cemu's file window didn't open")
        _hide(dlg)                                                       # in case the watcher missed it
        # wait until Windows' file window has finished setting itself up before touching it;
        # typing into it too early crashes it (and Cemu with it)
        ok = name_box = None
        while time.time() < end:
            time.sleep(0.02)
            try:
                if win32gui.IsWindowVisible(dlg) and win32gui.IsWindowEnabled(dlg):
                    ok = win32gui.GetDlgItem(dlg, 1); name_box = self._dialog_filename_edit(dlg)
                    if ok and name_box and win32gui.IsWindowVisible(name_box): break
            except Exception:
                pass
        time.sleep(0.08)
        _set_text(name_box, path)
        if _text(name_box) != path:
            win32gui.PostMessage(dlg, win32con.WM_COMMAND, win32con.IDCANCEL, 0)
            raise RuntimeError("Couldn't fill in Cemu's file window")
        # press Open: the dialog isn't the active window, so send it the OK command itself
        win32gui.PostMessage(dlg, win32con.WM_COMMAND, win32con.IDOK | (win32con.BN_CLICKED << 16), ok)
        while time.time() < end:
            time.sleep(0.01)
            if not win32gui.IsWindow(dlg) and _text(edit) != 'None':
                return _text(edit)
        if win32gui.IsWindow(dlg):        # don't leave a dialog hanging over the game
            win32gui.PostMessage(dlg, win32con.WM_COMMAND, win32con.IDCANCEL, 0)
        raise RuntimeError('Cemu did not take the figure (row %d)' % (row + 1))

    @staticmethod
    def _dialog_filename_edit(dlg):
        combo = win32gui.GetDlgItem(dlg, 1148)            # the "File name" box
        if combo:
            inner = []
            win32gui.EnumChildWindows(combo, lambda h, _: inner.append(h), None)
            for h in inner:
                if win32gui.GetClassName(h) == 'Edit':
                    return h
        kids = []
        win32gui.EnumChildWindows(dlg, lambda h, _: kids.append(h), None)
        return next(h for h in kids if win32gui.GetClassName(h) == 'Edit')

    def clear(self, row, timeout=3.0):
        self.ensure_usb_window()
        edit, _, clear_btn = self.rows[row]
        win32gui.PostMessage(clear_btn, win32con.BM_CLICK, 0, 0)
        end = time.time() + timeout
        while time.time() < end:
            time.sleep(0.05)
            if _text(edit) == 'None':
                return True
        return False


# ---- placing figures straight into Cemu's pretend portal (no file window, no focus change) -----------------
import hashlib, re, struct

# Where Cemu 2.6 keeps its 16 pretend-portal figure slots (nsyshid::g_skyportal.m_skylanders), found by
# loading a marker figure and searching memory. Only trusted for this exact build of Cemu (Portal App).exe.
KNOWN_BUILDS = {'b7ded652c42a0106': 0x15eeec0,   # portal whitelist patch
                '5b4ec63c99bfd005': 0x15eeec0}   # + upgrade-card picture fix (texture check samples 592 points)
# Cemu ignores every controller while its own Input Settings window is open. This is the switch it uses for that
# (g_inputConfigWindowHasFocus): the game then sees controllers that are plugged in with nothing pressed.
INPUT_PAUSED = 0x170050c
SLOT_SIZE, ST_STATUS, ST_QUEUE_SIZE, ST_DATA, ST_FILE = 1088, 8, 48, 56, 0
EMPTY, PRESENT, LEAVING, ARRIVING = 0, 1, 2, 3
SAVE_DELAY, QUICK_DELAY = struct.pack('>I', 30), struct.pack('>I', 1)     # seconds, see quick_saves
STOPWATCH_GAMES = ('sf', 'sc', 'si')                                        # see _reset_stopwatches
_k32 = ctypes.WinDLL('kernel32', use_last_error=True)
_k32.OpenProcess.restype = ctypes.wintypes.HANDLE
_psapi = ctypes.WinDLL('psapi')


class MemPortal:
    """Cemu's pretend portal, worked directly in its memory."""

    def __init__(self):
        self.pid = None; self.h = None; self.table = None; self.base = None
        self.quick = None; self.watches = {}; self.looked = [set(), 0, 0]; self.paused_since = None
        self.last_pause = (0, 0)                        # when the previous pause began and ended
        self.next_search = self.misses = 0

    def attach(self, pid, exe):
        if self.pid == pid and self.table:
            return True
        self.detach()
        try:
            build = hashlib.sha256(open(exe, 'rb').read()).hexdigest()[:16]
        except OSError:
            return False
        rva = KNOWN_BUILDS.get(build)
        if rva is None:
            return False
        h = _k32.OpenProcess(0x0400 | 0x0010 | 0x0020 | 0x0008, False, pid)   # query, read, write, operate
        if not h:
            return False
        mods = (ctypes.wintypes.HMODULE * 1)(); need = ctypes.wintypes.DWORD()
        if not _psapi.EnumProcessModulesEx(h, mods, ctypes.sizeof(mods), ctypes.byref(need), 3):
            _k32.CloseHandle(h); return False
        self.h, self.pid, self.table, self.base = h, pid, mods[0] + rva, mods[0]
        if not self.looks_right():
            self.detach(); return False
        self.pause_input(False)                        # in case EveryLander was closed while it had them paused
        return True

    def detach(self):
        if self.h:
            _k32.CloseHandle(self.h)
        self.h = self.pid = self.table = self.quick = None; self.watches = {}
        self.next_search = self.misses = 0

    def _rd(self, addr, n):
        b = ctypes.create_string_buffer(n); got = ctypes.c_size_t()
        if not _k32.ReadProcessMemory(self.h, ctypes.c_void_p(addr), b, n, ctypes.byref(got)) or got.value != n:
            raise OSError('Cemu memory read failed')
        return b.raw

    def _wr(self, addr, data):
        got = ctypes.c_size_t()
        if not _k32.WriteProcessMemory(self.h, ctypes.c_void_p(addr), data, len(data), ctypes.byref(got)) or got.value != len(data):
            raise OSError('Cemu memory write failed')

    def pause_input(self, on):
        """Stop the game from hearing any controller (or let it again). False if that didn't work."""
        if not self.table:
            return False
        try:
            self._wr(self.base + INPUT_PAUSED, bytes([1 if on else 0]))
            if self.paused_since and not on:
                self.last_pause = (self.paused_since, time.time())
            self.paused_since = time.time() if on else None
            return True
        except OSError:
            return False

    def quick_saves(self, game):
        """The game only saves a Skylander onto its toy every 30 seconds, so the money from the last few seconds was
        lost when it came off. That wait is a number in the game's own scripts (SAVE_DELAY_TIME): make it 1 second.
        True once that's done. It's found again by itself if the game puts its scripts somewhere else."""
        if game in STOPWATCH_GAMES:
            return self._reset_stopwatches()
        try:
            if self.quick:
                name, value = self.quick
                if self._rd(value - 24, 4) == name:
                    if self._rd(value, 4) == SAVE_DELAY:
                        self._wr(value, QUICK_DELAY)
                    return True
                self.quick = None
            if time.time() < self.next_search:
                return False
            self.misses += 1                           # a search is heavy and makes the app stutter: rarely repeat it
            self.next_search = time.time() + (5 if self.misses < 12 else 60)
            wiiu = self._wiiu()
            for at in self._search(wiiu, b'SAVE_DELAY_TIME\0'):
                name = b'(%s|%s)' % tuple(re.escape(struct.pack('>I', a)) for a in (at, at + 1))     # Trap Team on: + 1
                for spot in self._search(wiiu, b'[\4\x08]\0\0\1' + name + b'.{12}\0{4}.{4}\0\0\0[\x1e\x01]'):     # 30, or 1 from last time
                    self.quick = self._rd(wiiu + spot + 4, 4), wiiu + spot + 28
                    self.misses = self.next_search = 0
                    if self._rd(self.quick[1], 4) == SAVE_DELAY:
                        self._wr(self.quick[1], QUICK_DELAY)
                    return True
        except (OSError, IndexError):
            pass
        return False

    def _wiiu(self):
        """Where the Wii U's memory starts inside Cemu's."""
        with open(os.path.join(places.cemu_dir(), 'portable', 'log.txt'), errors='replace') as f:
            return int(re.findall(r'memory space \(base: 0x([0-9a-f]+)', f.read())[-1], 16)

    def _reset_stopwatches(self):
        """The later games don't have that number. They keep a stopwatch for each toy on the portal and
        save the next change once it's past 30 seconds. Put back to 0 it always is, so every change is saved at once."""
        try:
            toys_on = set()
            for i in range(16):
                s = self.slot(i)
                if s['status'] == PRESENT:             # serial number and character, the way the game writes them
                    toys_on.add((s['data'][3::-1], s['data'][17:15:-1]))
            self.watches = {toy: w for toy, w in self.watches.items() if toy in toys_on and self._rd(w[0], len(w[1])) == w[1]}
            for toy in self.watches:
                start = self.watches[toy][2]
                if self._rd(start, 8) != bytes(8):
                    self._wr(start, bytes(8))
            new = toys_on - set(self.watches)
            if new != self.looked[0]:
                self.looked = [new, 0, 0]              # (toys to find, times looked, when to look again)
            if new and time.time() > self.looked[2]:
                wiiu = self._wiiu()
                for toy in new:
                    w = self._stopwatch(wiiu, *toy)
                    if w:
                        self.watches[toy] = w
                        self._wr(w[2], bytes(8))
                self.looked[1] += 1                    # not there yet (in a menu, or not a Skylander): look less often
                self.looked[2] = time.time() + (1.5 if self.looked[1] < 10 else 15)
        except (OSError, IndexError):
            pass
        return bool(self.watches)

    def _stopwatch(self, wiiu, serial, character):
        """The game's own record of a toy: (address, what's there, where its save stopwatch's start time is). The record
        begins with the serial number and character, and has two stopwatches (how long it's been on the portal, and since
        the last save) right before the date and time it was put on."""
        for at in self._search(wiiu, re.escape(serial) + b'(?:\0{4})?\0\0' + re.escape(character), 0x12000000):
            try:
                rec = struct.unpack('>768I', self._rd(wiiu + at, 3072))
                for k in range(2, len(rec) - 5):
                    y, mon, day, hour, minute = rec[k:k + 5]
                    if not (2000 <= y < 2200 and 1 <= mon <= 12 and 1 <= day <= 31 and hour < 24 and minute < 60):
                        continue
                    if not all(0x10000000 <= p < 0x50000000 for p in rec[k - 2:k]):
                        continue
                    on, save = (struct.unpack('>6I', self._rd(wiiu + p, 24)) for p in rec[k - 2:k])
                    if on[0] == save[0] and 0x10000000 <= on[0] < 0x11000000:
                        clock = 0x10000000 <= save[2] < 0x50000000 and save[2] == on[2]      # Swap Force: + a pointer
                        head = wiiu + at + (k - 2) * 4                                       # moved or gone: look again
                        return head, self._rd(head, 28), wiiu + rec[k - 1] + (12 if clock else 8)
            except OSError:
                pass
        return None

    def _search(self, wiiu, pattern, start=0x10000000, end=0x20000000, step=1 << 24):
        """Where a pattern is in the Wii U's memory."""
        for a in range(start, end, step):
            try:
                part = self._rd(wiiu + a, min(step + 64, end - a))
            except OSError:
                continue
            for m in re.finditer(pattern, part, re.S):
                yield a + m.start()

    def slot(self, i):
        raw = self._rd(self.table + i * SLOT_SIZE, SLOT_SIZE)
        return dict(status=raw[ST_STATUS], queue=struct.unpack_from('<Q', raw, ST_QUEUE_SIZE)[0],
                    file=struct.unpack_from('<Q', raw, ST_FILE)[0], data=raw[ST_DATA:ST_DATA + 1024])

    def looks_right(self):
        try:
            return all(s['status'] <= 3 and s['queue'] < 64 for s in (self.slot(i) for i in range(16)))
        except OSError:
            return False

    def free_slot(self, avoid=()):
        """A slot nobody uses: empty, nothing queued, and not one Cemu's own window loaded a file into."""
        for i in range(15, -1, -1):                   # from the top, away from where Cemu's own Load starts
            s = self.slot(i)
            if i not in avoid and s['status'] == EMPTY and s['queue'] == 0 and s['file'] == 0:
                return i
        return None

    def place(self, i, data):
        assert len(data) == 1024
        base = self.table + i * SLOT_SIZE
        self._wr(base + ST_DATA, bytes(data))
        self._wr(base + ST_STATUS, bytes([ARRIVING]))
        time.sleep(0.06)                               # the game sees "just placed", then "present"
        self._wr(base + ST_STATUS, bytes([PRESENT]))

    def take(self, i):
        base = self.table + i * SLOT_SIZE
        self._wr(base + ST_STATUS, bytes([LEAVING]))
        time.sleep(0.06)
        self._wr(base + ST_STATUS, bytes([EMPTY]))

    def data(self, i):
        return self.slot(i)['data']
