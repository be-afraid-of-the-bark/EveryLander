"""Mouse controls: Cemu only uses the mouse as the GamePad's touch screen. This turns clicks and the wheel into the
keyboard keys that are set up in Cemu, and sends those to the game's window. It only listens while mouse controls are on,
and only does something while the game is the window in front."""
import ctypes, struct, threading, time
from ctypes import wintypes
import win32api, win32con, win32gui
import gamepad

BUTTONS = [('left', 'Left click'), ('right', 'Right click'), ('middle', 'Middle click'), ('side1', 'Back button'),
           ('side2', 'Forward button'), ('wheel_up', 'Scroll up'), ('wheel_down', 'Scroll down')]
TARGETS = [('a', 'A'), ('b', 'B'), ('x', 'X'), ('y', 'Y'), ('l', 'L'), ('r', 'R'), ('zl', 'ZL'), ('zr', 'ZR'),
           ('plus', '+'), ('minus', '-'), ('', 'None')]
DEFAULT = {'left': 'a', 'right': 'b', 'middle': 'x', 'side1': 'y', 'side2': 'r', 'wheel_up': '', 'wheel_down': ''}
_BITS = {'left': (1, 2), 'right': (4, 8), 'middle': (16, 32), 'side1': (64, 128), 'side2': (256, 512)}     # Windows' down and up
_WHEEL = 1024
SHORTEST = .06                                          # a press is at least this long, so the game can't miss it

_U = ctypes.WinDLL('user32')
_U.GetRawInputData.argtypes = [ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT]
_U.GetAncestor.restype = wintypes.HWND; _U.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_U.WindowFromPoint.restype = wintypes.HWND; _U.WindowFromPoint.argtypes = [wintypes.POINT]


class _Device(ctypes.Structure):
    _fields_ = [('page', ctypes.c_ushort), ('usage', ctypes.c_ushort), ('flags', wintypes.DWORD), ('target', wintypes.HWND)]


class Hands:
    """What's being pressed for the mouse. send(key, down) does the actual pressing."""

    def __init__(self, send):
        self.send = send
        self.held = {}                                  # what's doing it ('left', 'wheel_up'...) -> (key, since when)
        self.ending = {}                                # let go, but not long enough down yet: -> when it may come up

    def press(self, what, key, now):
        if not key or (what in self.held and self.held[what][0] == key):
            self.ending.pop(what, None)
            return
        self.release(what)
        if not any(k == key for k, _ in self.held.values()):
            self.send(key, True)
        self.held[what] = key, now

    def release(self, what):
        self.ending.pop(what, None)
        key, _ = self.held.pop(what, (None, 0))
        if key and not any(k == key for k, _ in self.held.values()):
            self.send(key, False)

    def let_go(self, what, now):
        if what in self.held:
            self.ending[what] = max(now, self.held[what][1] + SHORTEST)

    def release_all(self):
        for what in list(self.held):
            self.release(what)

    def tick(self, now):
        for what, when in list(self.ending.items()):
            if now >= when:
                self.release(what)


class Mouse(threading.Thread):
    """game(): the game's window while it's in front and listening, otherwise None. setup(): the choices, or None when off."""

    def __init__(self, game, setup):
        super().__init__(daemon=True)
        self.game, self.setup = game, setup
        self.hands = Hands(self.send)
        self.hwnd = self.listening = None; self.window = None
        self.keys = {}; self.looked = 0

    def send(self, key, down):
        if self.window:
            try:
                win32gui.PostMessage(self.window, win32con.WM_KEYDOWN if down else win32con.WM_KEYUP, *gamepad.key_message(key, down))
            except win32gui.error:
                pass                                    # the game was just closed

    @staticmethod
    def canvas(game):
        """The game's picture inside Cemu's window: keys sent to the window around it aren't heard."""
        inside = []
        win32gui.EnumChildWindows(game, lambda h, _: inside.append(h) or True, None)
        def size(h):
            l, t, r, b = win32gui.GetWindowRect(h)
            return (r - l) * (b - t)
        return max((h for h in inside if win32gui.IsWindowVisible(h)), key=size, default=None)

    def listen(self, on):
        if on != bool(self.listening):
            d = _Device(1, 2, 0x100 if on else 1, self.hwnd if on else None)        # the mouse, also when another window is in front
            _U.RegisterRawInputDevices(ctypes.byref(d), 1, ctypes.sizeof(d))
            self.listening = on

    def heard(self, hwnd, msg, wp, lp):
        b = ctypes.create_string_buffer(64); n = wintypes.UINT(64)
        if _U.GetRawInputData(lp & 0xFFFFFFFFFFFFFFFF, 0x10000003, b, ctypes.byref(n), 24) >= 48 and n.value <= 64:
            kind = struct.unpack_from('<I', b.raw)[0]
            buttons, data = struct.unpack_from('<HH', b.raw, 28)
            if kind == 0:
                self.act(buttons, struct.unpack('<h', struct.pack('<H', data))[0], time.time())
        return win32gui.DefWindowProc(hwnd, msg, wp, lp)

    def act(self, buttons, wheel, now):
        """One thing the mouse did."""
        setup = self.setup()
        if not setup:
            return
        for what, (down, up) in _BITS.items():
            if buttons & down and self.window and self.on_game():
                self.hands.press(what, self.keys.get(setup.get(what)), now)
            if buttons & up:
                self.hands.let_go(what, now)
        if buttons & _WHEEL and wheel and self.window and self.on_game():
            what = 'wheel_up' if wheel > 0 else 'wheel_down'
            self.hands.press(what, self.keys.get(setup.get(what)), now); self.hands.let_go(what, now)

    def on_game(self):
        """Is the pointer on the game's picture, not on Cemu's menus or another window?"""
        x, y = win32gui.GetCursorPos(); game = _U.GetAncestor(self.window, 2)
        if _U.GetAncestor(_U.WindowFromPoint(wintypes.POINT(x, y)), 2) != game:
            return False
        l, t, r, b = win32gui.GetClientRect(game); x, y = win32gui.ScreenToClient(game, (x, y))
        return l <= x < r and t <= y < b

    def tick(self, now):
        setup = self.setup()
        self.listen(bool(setup))
        game = self.game() if setup else None
        if now - self.looked > 2 and setup:
            self.looked = now; self.keys = gamepad.cemu_keys()
        window = self.canvas(game) if game else None
        if window != self.window:
            self.hands.release_all()
            self.window = window
        if window:
            self.hands.tick(now)
        return bool(setup)

    def run(self):
        wc = win32gui.WNDCLASS(); wc.lpszClassName = 'EveryLander mouse'; wc.lpfnWndProc = {0xFF: self.heard}
        wc.hInstance = win32api.GetModuleHandle(None)
        self.hwnd = win32gui.CreateWindow(win32gui.RegisterClass(wc), '', 0, 0, 0, 0, 0, -3, 0, wc.hInstance, None)     # only for messages
        while True:
            try:
                on = self.tick(time.time())
            except win32gui.error:
                on = True                               # the window went away in between
            time.sleep(.008 if on else .25)             # a fast mouse sends thousands a second: take them together
            win32gui.PumpWaitingMessages()

    def quit(self):
        self.hands.release_all()

