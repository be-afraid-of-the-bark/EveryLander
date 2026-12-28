"""EveryLander's place outside its window: the icon next to the clock, starting with Windows, and making sure
only one EveryLander is open (opening it again shows the one that's already there)."""
import ctypes, hashlib, os, queue, sys, threading, winreg
import win32api, win32con, win32event, win32gui
import places

RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'
NAME = 'EveryLander'
_CLICKED = win32con.WM_USER + 20


# ---- the icon next to the clock ------------------------------------------------------------------------
class Tray(threading.Thread):
    """Lives in its own thread. What's clicked lands in `events`: 'open', 'off' (take everything off) or 'quit'."""
    MENU = [(1, 'Open EveryLander', 'open'), (2, 'Take everything off the portal', 'off'), (0, None, None), (3, 'Quit', 'quit')]

    def __init__(self, icon):
        super().__init__(daemon=True)
        self.icon, self.events, self.hwnd = icon, queue.Queue(), None
        self.ready = threading.Event()

    def run(self):
        back = win32gui.RegisterWindowMessage('TaskbarCreated')        # Explorer (re)started: the icon has to go in again
        wc = win32gui.WNDCLASS()
        wc.hInstance, wc.lpszClassName = win32api.GetModuleHandle(None), 'EveryLanderTray%d' % threading.get_ident()
        wc.lpfnWndProc = {back: lambda *a: self.add(), _CLICKED: self.clicked, win32con.WM_CLOSE: self.gone}
        try:
            cls = win32gui.RegisterClass(wc)
            self.hwnd = win32gui.CreateWindow(cls, NAME, 0, 0, 0, 0, 0, 0, 0, wc.hInstance, None)
            self.picture = win32gui.LoadImage(0, self.icon, win32con.IMAGE_ICON, win32api.GetSystemMetrics(win32con.SM_CXSMICON),
                                              win32api.GetSystemMetrics(win32con.SM_CYSMICON), win32con.LR_LOADFROMFILE)
            self.add()
        finally:
            self.ready.set()
        win32gui.PumpMessages()

    def add(self):
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_ADD, (self.hwnd, 0, win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP,
                                                         _CLICKED, self.picture, NAME))
        except win32gui.error:                          # the taskbar isn't there yet: it says so when it is
            pass
        return 0

    def tell(self, title, text):
        """A small Windows message coming from the icon."""
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, (self.hwnd, 0, win32gui.NIF_INFO, _CLICKED, self.picture, NAME, text, 200, title))
        except win32gui.error:
            pass

    def clicked(self, hwnd, msg, wparam, lparam):
        if lparam == win32con.WM_LBUTTONUP:
            self.events.put('open')
        elif lparam == win32con.WM_RBUTTONUP:
            menu = win32gui.CreatePopupMenu()
            for number, text, _ in self.MENU:
                win32gui.AppendMenu(menu, win32con.MF_STRING if text else win32con.MF_SEPARATOR, number, text or '')
            win32gui.SetMenuDefaultItem(menu, 1, 0)
            try:
                win32gui.SetForegroundWindow(hwnd)      # otherwise the menu stays when you click next to it
            except win32gui.error:
                pass
            picked = win32gui.TrackPopupMenu(menu, win32con.TPM_RETURNCMD | win32con.TPM_NONOTIFY, *win32gui.GetCursorPos(), 0, hwnd, None)
            win32gui.PostMessage(hwnd, win32con.WM_NULL, 0, 0)
            win32gui.DestroyMenu(menu)
            for number, _, event in self.MENU:
                if picked and number == picked:
                    self.events.put(event)
        return 0

    def gone(self, *_):
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (self.hwnd, 0))
        except win32gui.error:
            pass
        win32gui.DestroyWindow(self.hwnd)
        win32gui.PostQuitMessage(0)
        return 0

    def stop(self):
        """Take the icon away (Windows would leave it there until the mouse goes over it)."""
        self.ready.wait(2)
        if self.hwnd and self.is_alive():
            try:
                win32gui.PostMessage(self.hwnd, win32con.WM_CLOSE, 0, 0)
            except win32gui.error:
                pass
            self.join(2)


# ---- starting with Windows -----------------------------------------------------------------------------
def _start_line():
    return '"%s" "%s"' % (sys.executable, os.path.join(places.CODE_DIR, 'app.pyw'))


def _started_line():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return winreg.QueryValueEx(k, NAME)[0]
    except OSError:
        return None


def starts_with_windows():
    """Is it this EveryLander that Windows starts (and not one in another folder)?"""
    return _started_line() == _start_line()


def forget_exe():
    """Before 1.4 Windows started EveryLander.exe, which isn't there anymore."""
    if _started_line() == '"%s"' % os.path.join(places.APP_DIR, 'EveryLander.exe'):
        start_with_windows(True)


def start_with_windows(on):
    """Returns True if it worked."""
    try:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            if on:
                winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, _start_line())
            elif _started_line() is not None:
                winreg.DeleteValue(k, NAME)
        return True
    except OSError:
        return False


# ---- only one at a time --------------------------------------------------------------------------------
class OnlyOne:
    """The first EveryLander from this folder keeps this. A second one asks the first to show itself, and stops."""

    def __init__(self):
        name = 'EveryLander ' + hashlib.md5(os.path.normcase(places.APP_DIR).encode()).hexdigest()
        self.event = win32event.CreateEvent(None, False, False, name)
        self.first = win32api.GetLastError() != 183     # ERROR_ALREADY_EXISTS
        if not self.first:
            ctypes.windll.user32.AllowSetForegroundWindow(-1)
            win32event.SetEvent(self.event)
            self.let_go()

    def asked(self):
        """Did someone open EveryLander again?"""
        return bool(self.event) and win32event.WaitForSingleObject(self.event, 0) == win32event.WAIT_OBJECT_0

    def let_go(self):
        if self.event:
            win32api.CloseHandle(self.event); self.event = None
