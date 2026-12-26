"""Controllers: reads every controller and turns it into simple presses ('a', 'up', 'r3'...). Xbox ones are read with
XInput, which is part of Windows (and the keyboard is asked for the few keys the compact version uses). PlayStation, Switch and other ones are read with SDL (SDL2.dll), which Cemu uses too.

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
# what Cemu's numbers mean for a keyboard. The Pro Controller has its Home button in between, so the rest is one further
_ALL_IDS = ['a', 'b', 'x', 'y', 'l', 'r', 'zl', 'zr', 'plus', 'minus', 'up', 'down', 'left', 'right', 'lclick', 'rclick',
            'ls_up', 'ls_down', 'ls_left', 'ls_right', 'rs_up', 'rs_down', 'rs_left', 'rs_right']
# keys that always work in the compact version, next to the ones that are set up in Cemu
MENU_KEYS = {'up': 0x26, 'down': 0x28, 'left': 0x25, 'right': 0x27, 'a': 0x0D, 'b': 0x08, 'x': 0x58, 'y': 0x59,
             'l': 0x51, 'r': 0x45, 'zl': 0x5A, 'zr': 0x43}                      # arrows, Enter, Backspace, X, Y, Q, E, Z, C
_SHORT = {0x08: 'Bksp', 0x10: 'Shift', 0x11: 'Ctrl', 0x12: 'Alt', 0x14: 'Caps', 0x0D: 'Enter', 0x20: 'Space'}
_EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x6F, 0x90, 0xA3, 0xA5}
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


def _scan(vk):
    return ctypes.windll.user32.MapVirtualKeyW(vk, 0) | (0x100 if vk in _EXTENDED else 0)


def key_name(vk):
    """What's printed on a key, for this keyboard's language."""
    if vk in _SHORT:
        return _SHORT[vk]
    b = ctypes.create_unicode_buffer(40)
    n = ctypes.windll.user32.GetKeyNameTextW(_scan(vk) << 16, b, 40)
    return b.value.capitalize() if n > 1 and b.value.isupper() and not b.value[1:].isdigit() else b.value if n else 'Key %d' % vk


def key_message(vk, down):
    """The two numbers Windows sends along with a key press. Left and right Shift, Ctrl and Alt share one number there."""
    both = {0xA0: 0x10, 0xA1: 0x10, 0xA2: 0x11, 0xA3: 0x11, 0xA4: 0x12, 0xA5: 0x12}.get(vk, vk)
    return both, _scan(vk) << 16 | (1 if down else 0xC0000001)


def cemu_keys():
    """The keyboard keys set up in Cemu: {'a': key, 'ls_up': key...}, of the first player who uses a keyboard."""
    for path in sorted(glob.glob(os.path.join(places.cemu_dir(), 'portable', 'controllerProfiles', 'controller[0-7].xml'))):
        try:
            root = ET.parse(path).getroot()
            kind = root.findtext('type') or ''
            if kind not in ('Wii U GamePad', 'Wii U Pro Controller'):
                continue
            ids = _ALL_IDS if 'Pro' not in kind else _ALL_IDS[:10] + ['home'] + _ALL_IDS[10:]
            for c in root.iter('controller'):
                if c.findtext('api') == 'Keyboard':
                    found = {ids[int(e.findtext('mapping')) - 1]: int(e.findtext('button')) for e in c.iter('entry')
                             if 0 < int(e.findtext('mapping')) <= len(ids)}
                    if found:
                        return found
        except (ET.ParseError, OSError, TypeError, ValueError):
            pass
    return {}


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
        self.cemu_keys = {}                             # the keyboard's, for the compact version
        self.menu_key = lambda: 0                       # the key that opens it (set by the app)
        self.game_in_front = lambda: False              # keys only count while the game is in front...
        self.menu_open = lambda: False                  # ...and all but that one only while the menu is open
        self.key_down = lambda vk: ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000
        self.keys_heard = False
        self.reload()

    def reload(self):
        self.xbox, self.others = cemu_buttons()
        self.cemu_keys = cemu_keys()

    def label(self, pad, name):
        """The button's name in the game (A, X, ZL...), whatever is printed on this controller."""
        if pad == 'keys':
            return key_name(self.menu_keys()[name][0])
        return 'RS' if name == 'r3' else name.upper()

    def menu_keys(self):
        """The keys the compact version listens to: {'a': [keys]}. The ones from Cemu come first: a key that's set up
        there for one button is never used for another one."""
        out, theirs = {}, self.cemu_keys
        taken = {v for k, v in theirs.items() if k in MENU_KEYS or k.startswith('ls_')} | {self.menu_key()}
        spare = [k for k in range(0x31, 0x3A) if k not in taken]              # 1 to 9, for when a key is taken
        for name, vk in MENU_KEYS.items():
            keys = [theirs[k] for k in (name, 'ls_' + name) if theirs.get(k)]
            out[name] = [k for k in keys if k != self.menu_key()] + [vk] * (vk not in taken) or [spare.pop(0)]
        return out

    def hear_keys(self, now):
        if not self.game_in_front():
            self.keys_heard = False; self.down['keys'] = set(); self.turn.pop('keys', None)
            return
        key, is_open = self.menu_key(), self.menu_open()
        names = self.menu_keys() if is_open else {}
        down = {vk for vk in {k for ks in names.values() for k in ks} | {key} - {0} if self.key_down(vk)}
        fresh = down - self.down.get('keys', set()) if self.keys_heard == (is_open,) else set()
        if self.keys_heard and key in down - self.down.get('keys', set()):
            fresh = {key}                               # (keys that were already held when it opened don't count)
        self.keys_heard = (is_open,)
        self.down['keys'] = down
        if key in fresh and not any(self.key_down(m) for m in (0x11, 0x12)):      # not Ctrl+P or Alt+P
            self.events.put(('keys', 'menu'))
            return
        self.turned('keys', next((w for w in ('up', 'down', 'left', 'right') if down & set(names.get(w, ()))), None), now, fresh)
        for name, keys in names.items():
            if name not in ('up', 'down', 'left', 'right') and fresh & set(keys):
                self.events.put(('keys', name))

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
            self.hear_keys(now)
            for pad in set(self.down) - set(self.maps) - {'keys'}:
                del self.down[pad]; self.turn.pop(pad, None)
            for pad, m in self.maps.items():
                s = self.sdl.read(pad[1]) if isinstance(pad, tuple) else states.get(pad)
                if s is None:
                    self.down.pop(pad, None); self.turn.pop(pad, None)
                else:
                    self.hear(pad, m, s, now)
            time.sleep(.008)

    def turned(self, pad, way, now, fresh=True):
        """A direction is held: once right away, then again and again."""
        before, repeat = self.turn.get(pad, (None, 0.0))
        if way != before:
            self.turn[pad] = (way, now + FIRST_REPEAT)
            if way and fresh:
                self.events.put((pad, way))
        elif way and now >= repeat:
            self.turn[pad] = (way, now + NEXT_REPEAT)
            self.events.put((pad, way))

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
        self.turned(pad, way, now)
        for name, b in m.items():
            if b in new:
                self.events.put((pad, name))
        if R3 in new:
            self.events.put((pad, 'r3'))
