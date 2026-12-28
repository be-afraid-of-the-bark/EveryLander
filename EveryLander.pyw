"""Double-click this to open EveryLander."""
import ctypes, os, subprocess, sys

CODE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'code')
try:
    import PIL, Crypto, win32gui                           # what requirements.txt installs
except ImportError:
    ctypes.windll.user32.MessageBoxW(None, 'EveryLander needs a few extra things for Python.\n\nOpen a terminal in the EveryLander '
                                     'folder and run:\n"%s" -m pip install -r requirements.txt'
                                     % sys.executable.replace('pythonw.exe', 'python.exe'), 'EveryLander', 0x30)
else:
    subprocess.Popen([sys.executable, os.path.join(CODE, 'app.pyw')], cwd=CODE)
