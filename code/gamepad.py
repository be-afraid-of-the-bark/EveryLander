"""Controllers: reads every controller and turns it into simple presses ('a', 'up', 'r3'...). Xbox ones are read with
XInput, which is part of Windows. PlayStation, Switch and other ones are read with SDL (SDL2.dll), which Cemu uses too.

A and B follow each player's own button setup in Cemu, so the button that means A in the game is A here too.
"""
import ctypes, glob, os, queue, threading, time, xml.etree.ElementTree as ET
import places

# XInput's button numbers, which are the ones Cemu writes in its controller profiles
UP, DOWN, LEFT, RIGHT, R3, LT, RT = 0, 1, 2, 3, 7, 42, 43
BUTTONS = {4, 5, 6, 7, 8, 9, 12, 13, 14, 15, LT, RT}
DEFAULT = {'a': 13, 'b': 12, 'x': 15, 'y': 14, 'l': 8, 'r': 9, 'zl': 42, 'zr': 43}      # Cemu's own default for Xbox pads
# SDL has its own numbers for the same buttons. Changed into XInput's here, so everything else only knows one kind
_SDL = {0: 12, 1: 13, 2: 14, 3: 15, 4: 5, 6: 4, 7: 6, 8: R3, 9: 8, 10: 9, 11: UP, 12: DOWN, 13: LEFT, 14: RIGHT, 42: LT, 43: RT}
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


class _Guid(ctypes.Structure):
    _fields_ = [('data', ctypes.c_uint8 * 16)]


def _model(guid):
    """The maker and model inside SDL's long controller number: the same with a cable and with Bluetooth."""
    return (guid[8:12], guid[16:20]) if guid[8:12] != '0000' and guid[2:4] == '00' else guid


class Sdl:
    """The controllers SDL can see. Everything here has to be called from the same thread."""

    def __init__(self):
        lib = self.lib = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'SDL2.dll'))
        lib.SDL_JoystickGetDeviceGUID.restype = _Guid
        lib.SDL_GameControllerOpen.restype = ctypes.c_void_p
        for name in ('Close', 'GetAttached', 'GetButton', 'GetAxis'):
            getattr(lib, 'SDL_GameController' + name).argtypes = [ctypes.c_void_p] + [ctypes.c_int] * (name in ('GetButton', 'GetAxis'))
        lib.SDL_GameControllerGetAxis.restype = ctypes.c_int16
        lib.SDL_GameControllerGetButton.restype = ctypes.c_uint8
        for hint in (b'SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS', b'SDL_JOYSTICK_THREAD', b'SDL_NO_SIGNAL_HANDLERS'):
            lib.SDL_SetHint(hint, b'1')
        lib.SDL_SetMainReady()
        if lib.SDL_Init(0x2000) < 0:                    # only its controller part
            raise OSError('SDL did not start')
        lib.SDL_GameControllerEventState(0)             # no queue of events: the buttons are looked at directly
        lib.SDL_JoystickEventState(0)
        self.open = {}                                  # the controllers being read: number -> SDL's handle

    def update(self):
        self.lib.SDL_GameControllerUpdate()

    def connected(self):
        """[(number, guid)] of every controller that's plugged in or paired, in Cemu's order."""
        self.lib.SDL_FlushEvents(0, 0xFFFF)
        return [(self.lib.SDL_JoystickGetDeviceInstanceID(i), bytes(self.lib.SDL_JoystickGetDeviceGUID(i).data).hex())
                for i in range(self.lib.SDL_NumJoysticks()) if self.lib.SDL_IsGameController(i)]

    def use(self, numbers):
        """Read these controllers and leave the other ones alone."""
        for n in [n for n in self.open if n not in numbers]:
            self.lib.SDL_GameControllerClose(self.open.pop(n))
        for i in range(self.lib.SDL_NumJoysticks()):
            n = self.lib.SDL_JoystickGetDeviceInstanceID(i)
            if n in numbers and n not in self.open:
                handle = self.lib.SDL_GameControllerOpen(i)
                if handle:
                    self.open[n] = handle

    def read(self, n):
        pad = self.open.get(n)
        if not pad or not self.lib.SDL_GameControllerGetAttached(pad):
            return None
        s = _State()
        for theirs, ours in _SDL.items():
            if ours < 16 and self.lib.SDL_GameControllerGetButton(pad, theirs):
                s.buttons |= 1 << ours
        x, y, lt, rt = (self.lib.SDL_GameControllerGetAxis(pad, a) for a in (0, 1, 4, 5))
        s.lx, s.ly, s.lt, s.rt = x, max(-32768, min(32767, -y)), max(0, lt) >> 7, max(0, rt) >> 7
        return s


def _read_sdl():
    try:
        return Sdl()
    except (OSError, AttributeError):                   # no SDL2.dll, or not for this kind of Python: Xbox ones still work
        return None


def cemu_buttons():
    """Cemu's controller setup: {XInput number: {'a': button, 'b': button...}} and [(SDL guid, which one of those, buttons)]."""
    out, sdl = {}, []
    for path in sorted(glob.glob(os.path.join(places.cemu_dir(), 'portable', 'controllerProfiles', 'controller[0-7].xml'))):
        try:
            for c in ET.parse(path).getroot().iter('controller'):
                api = c.findtext('api')
                if api not in ('XInput', 'SDLController'):
                    continue
                m = dict(DEFAULT)
                for e in c.iter('entry'):
                    name, button = _CEMU_IDS.get(e.findtext('mapping')), int(e.findtext('button'))
                    if api == 'SDLController':
                        button = _SDL.get(button)
                    if name and button in BUTTONS:
                        m[name] = button
                if api == 'XInput':
                    out.setdefault(int(c.findtext('uuid')), m)
                else:
                    nth, guid = c.findtext('uuid').split('_')
                    sdl.append((guid.lower(), int(nth), m))
        except (ET.ParseError, OSError, TypeError, ValueError, AttributeError):
            pass
    return out, sdl


def match(connected, profiles):
    """Which connected SDL controller is which one in Cemu's setup: {number: buttons}."""
    out, left = {}, []
    for guid, nth, m in profiles:
        same = [n for n, g in connected if g == guid]
        if nth < len(same) and same[nth] not in out:
            out[same[nth]] = m
        else:
            left.append((guid, nth, m))
    for guid, nth, m in sorted(left, key=lambda p: p[1]):      # another SDL version, or a cable instead of Bluetooth
        n = next((n for n, g in connected if n not in out and _model(g) == _model(guid)), None)
        if n is not None:
            out[n] = m
    return out


class Pads(threading.Thread):
    """Watches the controllers. Presses land in `events` as (controller, name); held directions repeat."""

    def __init__(self, read=None):
        super().__init__(daemon=True)
        self.read = read or _read_xinput()
        self.sdl = None                                 # started by the thread that uses it
        self.events = queue.Queue()
        self.down = {}                                  # controller -> button numbers held right now
        self.turn = {}                                  # controller -> the direction being held, and when it repeats
        self.xbox, self.others, self.maps = {}, [], {}
        self.reload()

    def reload(self):
        self.xbox, self.others = cemu_buttons()

    def label(self, pad, name):
        """The button's name in the game (A, X, ZL...), whatever is printed on this controller."""
        return 'RS' if name == 'r3' else name.upper()

    def busy(self, pad):
        """Is any button on it still held (the stick doesn't count)?"""
        return bool(self.down.get(pad, set()) - {UP, DOWN, LEFT, RIGHT})

    def choose(self, xbox):
        """Which controllers to listen to: {controller: buttons}. Xbox ones are 0 to 3, SDL's are ('sdl', number).
        Windows can show one controller twice (as itself and as an Xbox one, with DS4Windows, Steam or just an Xbox
        one). The one that's set up in Cemu counts then, so no press is heard twice."""
        connected = self.sdl.connected() if self.sdl else []
        known = match(connected, self.others)
        use = {i: self.xbox.get(i, DEFAULT) for i in xbox if i in self.xbox or not known}
        numbers = set(known) if known or xbox else {n for n, _ in connected}
        if self.sdl:
            self.sdl.use(numbers)
        use.update({('sdl', n): known.get(n, DEFAULT) for n in numbers})
        return use

    def run(self):
        self.sdl = _read_sdl()
        xbox, ask_again = set(), [0.0] * 4              # an empty place is slow to ask: only look now and then
        look = pick = 0                                 # Cemu's button setup may change while the app is open
        while True:
            now = time.time()
            if now > look:
                look = now + 2; self.reload(); pick = 0
            states = {}
            for i in range(4):
                if now >= ask_again[i]:
                    states[i] = self.read(i)
                    if states[i] is None:
                        ask_again[i] = now + 2
                    if (states[i] is not None) != (i in xbox):
                        xbox ^= {i}; pick = 0
            if self.sdl and (self.sdl.open or now > pick):
                self.sdl.update()
            if now > pick:
                pick = now + .5; self.maps = self.choose(xbox)
            for pad in set(self.down) - set(self.maps):
                del self.down[pad]; self.turn.pop(pad, None)
            for pad, m in self.maps.items():
                s = self.sdl.read(pad[1]) if isinstance(pad, tuple) else states.get(pad)
                if s is None:
                    self.down.pop(pad, None); self.turn.pop(pad, None)
                else:
                    self.hear(pad, m, s, now)
            time.sleep(.008)

    def hear(self, pad, m, s, now):
        """Turn what's held on a controller into presses."""
        held = {b for b in range(16) if s.buttons >> b & 1}
        held |= {n for n, v in ((LT, s.lt), (RT, s.rt)) if v / 255 > TRIGGER}
        x, y = s.lx / 32768, s.ly / 32768
        way = 'up' if UP in held else 'down' if DOWN in held else 'left' if LEFT in held else 'right' if RIGHT in held else None
        if way is None and max(abs(x), abs(y)) > STICK:
            way = ('right' if x > 0 else 'left') if abs(x) > abs(y) else ('up' if y > 0 else 'down')
        new = held - self.down.get(pad, set())
        self.down[pad] = held
        before, repeat = self.turn.get(pad, (None, 0.0))
        if way != before:
            self.turn[pad] = (way, now + FIRST_REPEAT)
            if way:
                self.events.put((pad, way))
        elif way and now >= repeat:
            self.turn[pad] = (way, now + NEXT_REPEAT)
            self.events.put((pad, way))
        for name, b in m.items():
            if b in new:
                self.events.put((pad, name))
        if R3 in new:
            self.events.put((pad, 'r3'))
