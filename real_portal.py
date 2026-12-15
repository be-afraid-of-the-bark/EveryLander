"""Talks to a real USB Portal of Power (the Wii / Wii U / PlayStation one, USB id 1430:0150) through Windows' HID driver.

It reads every figure placed on it (all 64 blocks), reports when figures are lifted off, and writes
changed blocks back onto a figure. Commands follow "The Skylanders Portal Demystified" and the way Cemu's
emulated portal answers the game: R (reset), A (activate), S (status), Q (read block), W (write block), C (colour).
"""
import ctypes, ctypes.wintypes as W, threading, time, queue

VID, PID = 0x1430, 0x0150
REPORT = 32
# what Giants reads from a Skylander: the ID blocks and its two data areas (lock blocks skipped)
GIANTS_BLOCKS = [0, 1, 2] + [b for s in (0x08, 0x24) for b in range(s, s + 14) if b % 4 != 3]

_setupapi = ctypes.WinDLL('setupapi', use_last_error=True)
_hid = ctypes.WinDLL('hid', use_last_error=True)
_k32 = ctypes.WinDLL('kernel32', use_last_error=True)


class GUID(ctypes.Structure):
    _fields_ = [('Data1', W.DWORD), ('Data2', W.WORD), ('Data3', W.WORD), ('Data4', ctypes.c_ubyte * 8)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [('cbSize', W.DWORD), ('InterfaceClassGuid', GUID), ('Flags', W.DWORD), ('Reserved', ctypes.c_size_t)]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [('Size', W.ULONG), ('VendorID', W.USHORT), ('ProductID', W.USHORT), ('VersionNumber', W.USHORT)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [('Usage', W.USHORT), ('UsagePage', W.USHORT), ('InputReportByteLength', W.USHORT),
                ('OutputReportByteLength', W.USHORT), ('FeatureReportByteLength', W.USHORT),
                ('Reserved', W.USHORT * 17), ('Rest', W.USHORT * 10)]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [('Internal', ctypes.c_size_t), ('InternalHigh', ctypes.c_size_t), ('Offset', W.DWORD),
                ('OffsetHigh', W.DWORD), ('hEvent', W.HANDLE)]


_k32.CreateFileW.restype = W.HANDLE
_k32.CreateEventW.restype = W.HANDLE
_setupapi.SetupDiGetClassDevsW.restype = W.HANDLE
INVALID = W.HANDLE(-1).value


def find_portal_paths():
    """Device paths of every plugged-in Wii/Wii U/PS USB portal."""
    guid = GUID(); _hid.HidD_GetHidGuid(ctypes.byref(guid))
    devs = _setupapi.SetupDiGetClassDevsW(ctypes.byref(guid), None, None, 0x12)   # PRESENT | DEVICEINTERFACE
    out = []
    if devs in (None, INVALID):
        return out
    try:
        i = 0
        while True:
            ifd = SP_DEVICE_INTERFACE_DATA(); ifd.cbSize = ctypes.sizeof(ifd)
            if not _setupapi.SetupDiEnumDeviceInterfaces(W.HANDLE(devs), None, ctypes.byref(guid), i, ctypes.byref(ifd)):
                break
            i += 1
            need = W.DWORD()
            _setupapi.SetupDiGetDeviceInterfaceDetailW(W.HANDLE(devs), ctypes.byref(ifd), None, 0, ctypes.byref(need), None)
            buf = ctypes.create_string_buffer(need.value + 8)
            ctypes.cast(buf, ctypes.POINTER(W.DWORD))[0] = 8              # sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W) on 64-bit
            if not _setupapi.SetupDiGetDeviceInterfaceDetailW(W.HANDLE(devs), ctypes.byref(ifd), buf, need, None, None):
                continue
            path = ctypes.wstring_at(ctypes.addressof(buf) + 4)
            if ('vid_%04x&pid_%04x' % (VID, PID)) in path.lower():
                out.append(path)
    finally:
        _setupapi.SetupDiDestroyDeviceInfoList(W.HANDLE(devs))
    return out


class HidPortal:
    """The raw USB device. read() returns 32-byte reports, write() sends a 32-byte command."""

    def __init__(self, path):
        self.h = _k32.CreateFileW(path, 0xC0000000, 3, None, 3, 0x40000000, None)   # read/write, shared, overlapped
        if self.h in (None, INVALID):
            raise OSError(ctypes.get_last_error(), "Couldn't open the portal")
        attrs = HIDD_ATTRIBUTES(); attrs.Size = ctypes.sizeof(attrs)
        _hid.HidD_GetAttributes(W.HANDLE(self.h), ctypes.byref(attrs))
        if (attrs.VendorID, attrs.ProductID) != (VID, PID):
            self.close(); raise OSError('Not a Skylanders portal')
        pp = ctypes.c_void_p(); caps = HIDP_CAPS()
        if _hid.HidD_GetPreparsedData(W.HANDLE(self.h), ctypes.byref(pp)):
            _hid.HidP_GetCaps(pp, ctypes.byref(caps)); _hid.HidD_FreePreparsedData(pp)
        self.in_len = caps.InputReportByteLength or REPORT + 1
        self.out_len = caps.OutputReportByteLength or REPORT + 1
        self.ev = _k32.CreateEventW(None, True, False, None)
        self.ov = OVERLAPPED(); self.ov.hEvent = self.ev
        self.rbuf = ctypes.create_string_buffer(self.in_len)
        self.pending = False

    def read(self, timeout):
        if not self.pending:
            _k32.ResetEvent(W.HANDLE(self.ev))
            got = W.DWORD()
            ok = _k32.ReadFile(W.HANDLE(self.h), self.rbuf, self.in_len, ctypes.byref(got), ctypes.byref(self.ov))
            if not ok and ctypes.get_last_error() != 997:                      # ERROR_IO_PENDING
                raise OSError(ctypes.get_last_error(), 'Portal unplugged')
            self.pending = True
        if _k32.WaitForSingleObject(W.HANDLE(self.ev), int(timeout * 1000)) != 0:
            return None
        got = W.DWORD()
        self.pending = False
        if not _k32.GetOverlappedResult(W.HANDLE(self.h), ctypes.byref(self.ov), ctypes.byref(got), False):
            raise OSError(ctypes.get_last_error(), 'Portal unplugged')
        data = self.rbuf.raw[:got.value]
        return data[1:] if len(data) > REPORT else data                       # drop the report id byte

    def write(self, cmd):
        buf = ctypes.create_string_buffer(bytes([0]) + bytes(cmd).ljust(self.out_len - 1, b'\0')[:self.out_len - 1], self.out_len)
        if _hid.HidD_SetOutputReport(W.HANDLE(self.h), buf, self.out_len):    # control transfer, as the game does
            return True
        ov = OVERLAPPED(); ov.hEvent = _k32.CreateEventW(None, True, False, None); n = W.DWORD()
        try:
            ok = _k32.WriteFile(W.HANDLE(self.h), buf, self.out_len, ctypes.byref(n), ctypes.byref(ov))
            if not ok and ctypes.get_last_error() == 997:
                ok = _k32.WaitForSingleObject(W.HANDLE(ov.hEvent), 1000) == 0
            return bool(ok)
        finally:
            _k32.CloseHandle(W.HANDLE(ov.hEvent))

    def close(self):
        if self.h not in (None, INVALID):
            _k32.CancelIo(W.HANDLE(self.h)); _k32.CloseHandle(W.HANDLE(self.h)); self.h = None


class RealPortal(threading.Thread):
    """Background thread that keeps a real portal connected and reports figures.

    Events put on `events` (a queue.Queue):
      ('portal', connected: bool)
      ('added', slot, raw_1024_bytes)       a figure was placed and fully read
      ('unreadable', slot)                  a figure was placed but couldn't be read
      ('removed', slot)
      ('written', slot, ok: bool, failed_blocks)
    """

    def __init__(self, events, device_factory=None, finder=None, colour=(0, 90, 255)):
        super().__init__(daemon=True)
        self.events = events
        self.device_factory = device_factory or HidPortal
        self.finder = finder or find_portal_paths
        self.colour = colour
        self.jobs = queue.Queue()
        self.dev = None
        self.present = [False] * 16
        self.stop_flag = False
        self.status_seen = time.time()
        self._pending_reads = []
        self._reading = False
        self.enabled = True          # off while the normal Cemu.exe runs, which takes the real portal itself

    # ---- called from other threads -------------------------------------------------------------
    def write_blocks(self, slot, blocks):
        """blocks: {block_number: 16 bytes}. Writes data blocks first and the area headers last."""
        self.jobs.put(('write', slot, dict(blocks)))

    def set_colour(self, rgb):
        self.jobs.put(('colour', tuple(rgb)))

    def stop(self):
        self.stop_flag = True

    # ---- the thread --------------------------------------------------------------------------------
    def run(self):
        while not self.stop_flag:
            if not self.enabled:
                if self.dev:
                    self._disconnect()
                time.sleep(0.5); continue
            if not self.dev:
                if not self._connect():
                    time.sleep(2.0); continue
            try:
                self._serve()
            except OSError:
                self._disconnect()

    def _connect(self):
        for path in self.finder():
            try:
                dev = self.device_factory(path)
            except OSError:
                continue
            self.dev = dev
            try:
                self._send(b'R'); self._wait_for(b'R', 0.5)
                self._send(b'A\x01'); self._wait_for(b'A', 0.5)
                self._send(b'C' + bytes(self.colour))
            except OSError:
                self._disconnect(); continue
            self.present = [False] * 16
            self.status_seen = time.time()
            self.events.put(('portal', True))
            return True
        return False

    def _disconnect(self):
        if self.dev:
            try: self.dev.close()
            except Exception: pass
        self.dev = None
        for slot in range(16):
            if self.present[slot]:
                self.present[slot] = False
                self.events.put(('removed', slot))
        self.events.put(('portal', False))

    def _send(self, cmd):
        if not self.dev.write(cmd):
            raise OSError('write failed')

    def _wait_for(self, letter, timeout, match=None):
        """Reads reports until one starting with `letter` (and passing `match`) arrives; status reports seen
        on the way are handled so placing/lifting figures is never missed."""
        end = time.time() + timeout
        while time.time() < end:
            r = self.dev.read(max(0.01, end - time.time()))
            if not r:
                continue
            if r[:1] == b'S':
                self._status(r)
            if r[:1] == letter and (match is None or match(r)):
                return r
        return None

    def _serve(self):
        try:
            job = self.jobs.get_nowait()
        except queue.Empty:
            job = None
        if job:
            if job[0] == 'write':
                self._do_write(job[1], job[2])
            elif job[0] == 'colour':
                self._send(b'C' + bytes(job[1]))
            return
        r = self.dev.read(0.1)
        if r and r[:1] == b'S':
            self._status(r)
        if time.time() - self.status_seen > 3:          # the portal went quiet: wake it up again
            self._send(b'A\x01'); self.status_seen = time.time()

    def _status(self, r):
        self.status_seen = time.time()
        bits = int.from_bytes(r[1:5], 'little')
        for slot in range(16):
            here = bool((bits >> (slot * 2)) & 1)
            if here and not self.present[slot]:
                self.present[slot] = True
                self._pending_reads.append(slot)
            elif not here and self.present[slot]:
                self.present[slot] = False
                if slot in self._pending_reads:
                    self._pending_reads.remove(slot)
                self.events.put(('removed', slot))
        # read newly placed figures (not from inside another read)
        if not self._reading:
            while self._pending_reads:
                slot = self._pending_reads.pop(0)
                self._reading = True
                try:
                    data = self._read_figure(slot, GIANTS_BLOCKS)       # just what the game needs: hand it over fast
                    if data and self.present[slot]:
                        self.events.put(('added', slot, data))
                        rest = [b for b in range(64) if b not in GIANTS_BLOCKS and b % 4 != 3]
                        full = self._read_figure(slot, rest, base=data)   # then the rest, only for the backup
                        if full and self.present[slot]:
                            self.events.put(('full', slot, full))
                    elif self.present[slot]:
                        self.events.put(('unreadable', slot))
                finally:
                    self._reading = False

    def _query(self, slot, block, tries=8):
        for _ in range(tries):
            self._send(bytes([ord('Q'), 0x10 | slot, block]))
            r = self._wait_for(b'Q', 0.12, lambda r: len(r) >= 19 and r[2] == block and r[1] & 0x0F == slot and r[1] & 0xF0)
            if r:
                return bytes(r[3:19])
            if not self.present[slot]:
                return None
        return None

    def _read_figure(self, slot, blocks=None, base=None):
        """Reads the given blocks (all by default). Lock blocks are the same on every Skylander, so they are
        filled in rather than asked for; blocks not read keep `base` (or zeros)."""
        data = bytearray(base or bytes(1024))
        for block in range(3, 64, 4):
            data[block*16:block*16+16] = bytes(6) + (b'\x0f\x0f\x0f\x69' if block == 3 else b'\x7f\x0f\x08\x69') + bytes(6)
        for block in (blocks if blocks is not None else [b for b in range(64) if b % 4 != 3]):
            b = self._query(slot, block)
            if b is None:
                return None
            data[block*16:block*16+16] = b
        return bytes(data)

    def _do_write(self, slot, blocks):
        headers = {0x08, 0x24, 0x11, 0x2D}
        order = sorted(b for b in blocks if b not in headers) + sorted(b for b in blocks if b in headers)
        failed, notes = [], []
        for block in order:
            if not self.present[slot]:
                failed.append(block); notes.append('%02x: toy gone' % block); continue
            data = bytes(blocks[block])
            assert block >= 8 and block % 4 != 3 and len(data) == 16
            done = False
            for attempt in range(3):
                self._send(bytes([ord('W'), 0x10 | slot, block]) + data)
                reply = self._wait_for(b'W', 0.15)
                back = self._query(slot, block, tries=3)
                if back == data:
                    done = True; break
                notes.append('%02x try %d: reply %s, read back %s' % (block, attempt + 1, reply[:4].hex() if reply else 'none',
                                                                      'nothing' if back is None else 'different data'))
            if not done:
                failed.append(block)
        self.events.put(('written', slot, not failed, failed, '; '.join(notes[-6:])))


class FakePortalDevice:
    """A stand-in portal for testing without hardware: behaves like Cemu's emulated portal."""

    def __init__(self, figures=None):
        self.figures = {}            # slot -> bytearray(1024)
        self.out = []
        self.active = False
        self.counter = 0
        self.next_status = 0
        for slot, raw in (figures or {}).items():
            self.figures[slot] = bytearray(raw)

    def place(self, slot, raw):
        self.figures[slot] = bytearray(raw)

    def lift(self, slot):
        self.figures.pop(slot, None)

    def write(self, cmd):
        c = chr(cmd[0])
        if c == 'R': self.out.append(b'R\x02\x1b')
        elif c == 'A': self.active = True; self.out.append(b'A\x01\xff\x77')
        elif c == 'Q':
            s, b = cmd[1] & 0xF, cmd[2]
            if s in self.figures: self.out.append(bytes([ord('Q'), 0x10 | s, b]) + bytes(self.figures[s][b*16:b*16+16]))
            else: self.out.append(bytes([ord('Q'), 0x01, b]))
        elif c == 'W':
            s, b = cmd[1] & 0xF, cmd[2]
            if s in self.figures: self.figures[s][b*16:b*16+16] = cmd[3:19]
            self.out.append(bytes([ord('W'), 0x10 | s, b]))
        return True

    def read(self, timeout):
        if self.out:
            return self.out.pop(0).ljust(REPORT, b'\0')
        if self.active and time.time() >= self.next_status:
            self.next_status = time.time() + 0.02
            bits = sum(1 << (s * 2) for s in self.figures)
            self.counter = (self.counter + 1) & 0xFF
            return (b'S' + bits.to_bytes(4, 'little') + bytes([self.counter, 1])).ljust(REPORT, b'\0')
        time.sleep(min(timeout, 0.005))
        return None

    def close(self):
        pass
