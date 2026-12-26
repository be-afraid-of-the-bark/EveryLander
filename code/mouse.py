"""Mouse controls: Cemu only uses the mouse as the GamePad's touch screen. This turns clicks, the wheel and moving the
mouse into the keyboard keys that are set up in Cemu, and sends those to the game's window. It only listens while mouse
controls are on, and only does something while the game is the window in front."""
import ctypes, struct, threading, time
from ctypes import wintypes
import win32api, win32con, win32gui
import gamepad

BUTTONS = [('left', 'Left click'), ('right', 'Right click'), ('middle', 'Middle click'), ('side1', 'Back button'),
           ('side2', 'Forward button'), ('wheel_up', 'Scroll up'), ('wheel_down', 'Scroll down')]
TARGETS = [('a', 'A'), ('b', 'B'), ('x', 'X'), ('y', 'Y'), ('l', 'L'), ('r', 'R'), ('zl', 'ZL'), ('zr', 'ZR'),
           ('plus', '+'), ('minus', '-'), ('', 'None')]
MOVES = [('', 'Off'), ('ls', 'Left stick'), ('rs', 'Right stick')]
DEFAULT = {'left': 'a', 'right': 'b', 'middle': 'x', 'side1': 'y', 'side2': 'r', 'wheel_up': '', 'wheel_down': '', 'move': ''}
_BITS = {'left': (1, 2), 'right': (4, 8), 'middle': (16, 32), 'side1': (64, 128), 'side2': (256, 512)}     # Windows' down and up
_WHEEL = 1024
SHORTEST = .06                                          # a press is at least this long, so the game can't miss it
STILL = .09                                             # the mouse stopped: let go of the stick
SLOW = 60                                               # slower than this (dots a second) doesn't count as moving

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
        self.held = {}                                  # what's doing it ('left', 'move right'...) -> (key, since when)
        self.ending = {}                                # let go, but not long enough down yet: -> when it may come up
        self.speed = [0.0, 0.0]; self.moved = [0, 0]; self.last_move = self.last = 0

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
        self.speed, self.moved = [0.0, 0.0], [0, 0]

    def move(self, dx, dy):
        self.moved[0] += dx; self.moved[1] += dy

    def tick(self, now, stick):
        """stick: the keys of the stick that follows the mouse, {'up': key...}, or None."""
        for what, when in list(self.ending.items()):
            if now >= when:
                self.release(what)
        step = max(.001, min(.05, now - self.last)); self.last = now
        if any(self.moved):
            self.last_move = now
        for i in (0, 1):
            self.speed[i] += (self.moved[i] / step - self.speed[i]) * min(1, step / .04)       # evened out a little
        self.moved = [0, 0]
        x, y = self.speed; most = max(abs(x), abs(y))
        going = stick and now - self.last_move < STILL and most > SLOW
        for way, on in (('left', x < 0), ('right', x > 0), ('up', y < 0), ('down', y > 0)):
            strong = abs(x if way in ('left', 'right') else y) > most * .4      # both of them: diagonal
            if going and on and strong:
                self.press('move ' + way, stick.get(way), now)
            elif 'move ' + way in self.held and 'move ' + way not in self.ending:
                self.let_go('move ' + way, now)


class Mouse(threading.Thread):
    """game(): the game's window while it's in front and listening, otherwise None. setup(): the choices, or None when off."""

    def __init__(self, game, setup):
        super().__init__(daemon=True)
        self.game, self.setup = game, setup
        self.hands = Hands(self.send)
        self.hwnd = self.listening = None; self.window = None; self.fenced = False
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

    def fence(self, game):
        """While a stick follows the mouse, keep the pointer on the game: a click next to it would leave the game."""
        if game:
            l, t, r, b = win32gui.GetClientRect(game); x, y = win32gui.ClientToScreen(game, (0, 0))
            box = wintypes.RECT(x + 2, y + 2, x + r - 2, y + b - 2); _U.ClipCursor(ctypes.byref(box)); self.fenced = True
        elif self.fenced:
            _U.ClipCursor(None); self.fenced = False

    def heard(self, hwnd, msg, wp, lp):
        b = ctypes.create_string_buffer(64); n = wintypes.UINT(64)
        if _U.GetRawInputData(lp & 0xFFFFFFFFFFFFFFFF, 0x10000003, b, ctypes.byref(n), 24) >= 48 and n.value <= 64:
            kind = struct.unpack_from('<I', b.raw)[0]
            flags, buttons, data, _, dx, dy = struct.unpack_from('<HxxHHIii', b.raw, 24)
            if kind == 0:
                self.act(flags, buttons, struct.unpack('<h', struct.pack('<H', data))[0], dx, dy, time.time())
        return win32gui.DefWindowProc(hwnd, msg, wp, lp)

    def act(self, flags, buttons, wheel, dx, dy, now):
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
        if not flags & 1 and self.window:               # (remote desktops send places, not movement)
            self.hands.move(dx, dy)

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
        stick = None
        if window and setup.get('move'):
            stick = {way: self.keys.get(setup['move'] + '_' + way) for way in ('up', 'down', 'left', 'right')}
        self.fence(game if stick else None)
        if window:
            self.hands.tick(now, stick)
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
        self.hands.release_all(); self.fence(None)

