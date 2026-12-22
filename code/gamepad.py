"""Controllers: reads every Xbox-style (XInput) controller and turns it into simple presses ('a', 'up', 'r3'...).

A and B follow each player's own button setup in Cemu, so the button that means A in the game is A here too.
"""
import ctypes, glob, os, queue, threading, time, xml.etree.ElementTree as ET
import places

# XInput's button numbers, which are the ones Cemu writes in its controller profiles
UP, DOWN, LEFT, RIGHT, R3, LT, RT = 0, 1, 2, 3, 7, 42, 43
NAMES = {4: 'Menu', 5: 'View', 6: 'LS', 7: 'RS', 8: 'LB', 9: 'RB', 12: 'A', 13: 'B', 14: 'X', 15: 'Y', 42: 'LT', 43: 'RT'}
DEFAULT = {'a': 13, 'b': 12, 'x': 15, 'y': 14, 'l': 8, 'r': 9, 'zl': 42, 'zr': 43}      # Cemu's own default for Xbox pads
_CEMU_IDS = {'1': 'a', '2': 'b', '3': 'x', '4': 'y', '5': 'l', '6': 'r', '7': 'zl', '8': 'zr'}   # same on GamePad and Pro
STICK, TRIGGER = .5, .5
FIRST_REPEAT, NEXT_REPEAT = .36, .11


class _State(ctypes.Structure):
    _fields_ = [('packet', ctypes.c_uint32), ('buttons', ctypes.c_uint16), ('lt', ctypes.c_uint8), ('rt', ctypes.c_uint8),
                ('lx', ctypes.c_int16), ('ly', ctypes.c_int16), ('rx', ctypes.c_int16), ('ry', ctypes.c_int16)]


def _read_xinput():
    for dll in ('xinput1_4', 'xinput1_3', 'xinput9_1_0'):
        try:
            get = ctypes.WinDLL(dll).XInputGetState
            break
        except (OSError, AttributeError):
            continue
    else:
        return lambda i: None

    def read(i):
        s = _State()
        return s if get(i, ctypes.byref(s)) == 0 else None
    return read


def cemu_buttons():
    """{controller number: {'a': button, 'b': button...}} from Cemu's controller setup."""
    out = {}
    for path in sorted(glob.glob(os.path.join(places.cemu_dir(), 'portable', 'controllerProfiles', 'controller[0-7].xml'))):
        try:
            for c in ET.parse(path).getroot().iter('controller'):
                if c.findtext('api') != 'XInput':
                    continue
                m = dict(DEFAULT)
                for e in c.iter('entry'):
                    name, button = _CEMU_IDS.get(e.findtext('mapping')), int(e.findtext('button'))
                    if name and button in NAMES:
                        m[name] = button
                out.setdefault(int(c.findtext('uuid')), m)
        except (ET.ParseError, OSError, TypeError, ValueError):
            pass
    return out


class Pads(threading.Thread):
    """Watches the controllers. Presses land in `events` as (controller, name); held directions repeat."""

    def __init__(self, read=None):
        super().__init__(daemon=True)
        self.read = read or _read_xinput()
        self.events = queue.Queue()
        self.down = [set() for _ in range(4)]           # button numbers held right now
        self.maps = {}
        self.reload()

    def reload(self):
        self.maps = cemu_buttons()

    def button(self, pad, name):
        return self.maps.get(pad, DEFAULT).get(name)

    def label(self, pad, name):
        """The button's name in the game (A, X, ZL...), whatever is printed on this controller."""
        return 'RS' if name == 'r3' else name.upper()

    def busy(self, pad):
        """Is any button on it still held (the stick doesn't count)?"""
        return bool(self.down[pad] - {UP, DOWN, LEFT, RIGHT})

    def run(self):
        ask_again = [0.0] * 4                           # an empty place is slow to ask: only look now and then
        look = 0                                        # Cemu's button setup may change while the app is open
        turn = [(None, 0.0)] * 4                        # the direction being held, and when it repeats
        while True:
            now = time.time()
            if now > look:
                look = now + 2; self.reload()
            for i in range(4):
                if now < ask_again[i]:
                    continue
                s = self.read(i)
                if s is None:
                    ask_again[i] = now + 2; self.down[i] = set(); turn[i] = (None, 0.0)
                    continue
                held = {b for b in range(16) if s.buttons >> b & 1}
                held |= {n for n, v in ((LT, s.lt), (RT, s.rt)) if v / 255 > TRIGGER}
                x, y = s.lx / 32768, s.ly / 32768
                way = 'up' if UP in held else 'down' if DOWN in held else 'left' if LEFT in held else 'right' if RIGHT in held else None
                if way is None and max(abs(x), abs(y)) > STICK:
                    way = ('right' if x > 0 else 'left') if abs(x) > abs(y) else ('up' if y > 0 else 'down')
                new = held - self.down[i]
                self.down[i] = held
                if way != turn[i][0]:
                    turn[i] = (way, now + FIRST_REPEAT)
                    if way:
                        self.events.put((i, way))
                elif way and now >= turn[i][1]:
                    turn[i] = (way, now + NEXT_REPEAT)
                    self.events.put((i, way))
                m = self.maps.get(i, DEFAULT)
                for name, b in m.items():
                    if b in new:
                        self.events.put((i, name))
                if R3 in new:
                    self.events.put((i, 'r3'))
            time.sleep(.008)
