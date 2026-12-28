"""Keeps EveryLander up to date from its GitHub releases. When the app opens it asks for the newest version's number,
and it only downloads that version when you click the button. Nothing about you, your Skylanders or your saves is sent.

Only the scripts and pictures in the "code" folder are replaced. Your Skylanders (Figures), real toys, settings and Cemu
are never touched."""
import hashlib, json, os, re, shutil, ssl, subprocess, sys, tempfile, threading, time, urllib.request, webbrowser, zipfile, zlib

VERSION = '1.4.1'                                            # change this with every release
REPO = 'be-afraid-of-the-bark/EveryLander'
PAGE = 'https://github.com/%s/releases/latest' % REPO
API = 'https://api.github.com/repos/%s/releases/latest' % REPO
FILES = 'https://github.com/%s/releases/download/' % REPO  # the only place an update is ever downloaded from
INSIDE = 'EveryLander/code/'                               # where the scripts are in the zip
CODE = os.path.dirname(os.path.abspath(__file__))
TEMP = os.path.join(tempfile.gettempdir(), 'EveryLander update')
ZIP = os.path.join(TEMP, 'update.zip')

state = None                                               # None, 'available', 'downloading', 'ready' or 'failed'
percent = 0
problem = ''                                               # what went wrong, for the log
newest = {}                                                # GitHub's answer about the newest release


def number(version):
    """'1.10' as [1, 10], so it comes after '1.9'. '1.1' and '1.1.0' are the same."""
    parts = [int(n) for n in re.findall(r'\d+', version)]
    while parts and not parts[-1]:
        parts.pop()
    return parts


def label():
    """What the button says, or None when there's nothing to update."""
    return {'available': 'Update available', 'downloading': 'Downloading %d%%' % percent,
            'ready': 'Restart to update', 'failed': 'Get the update'}.get(state)


def secure():
    """Checks it's really GitHub, the same as always, but skips Windows' expired certificates. Python can pick an old one
    over the good one GitHub sends, and then the update check fails."""
    all_of_them = ssl.create_default_context()
    good = [raw for raw, c in zip(all_of_them.get_ca_certs(True), all_of_them.get_ca_certs())
            if ssl.cert_time_to_seconds(c['notAfter']) > time.time()]
    if not good:
        return all_of_them
    checks = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    checks.verify_flags = all_of_them.verify_flags
    checks.load_verify_locations(cadata=b''.join(good))
    return checks


def ask(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'EveryLander'}), timeout=20, context=secure())


def look():
    global state, newest
    try:
        with ask(API) as answer:
            newest = json.load(answer)
        if number(newest['tag_name']) > number(VERSION):
            state = 'available'
    except Exception:                                      # offline, or GitHub is busy: it looks again next time
        pass


def fail(why):
    global state, problem
    state, problem = 'failed', str(why)
    shutil.rmtree(TEMP, ignore_errors=True)


def download():
    """Get the newest zip and make sure it's whole before anything is replaced."""
    global state, percent
    try:
        a = next(a for a in newest['assets'] if a['name'].startswith('EveryLander') and a['name'].endswith('.zip'))
        if not a['browser_download_url'].startswith(FILES):
            raise ValueError('the download is not from EveryLander')
        shutil.rmtree(TEMP, ignore_errors=True); os.makedirs(TEMP)
        sha, got = hashlib.sha256(), 0
        with ask(a['browser_download_url']) as src, open(ZIP, 'wb') as out:
            while part := src.read(1 << 18):
                out.write(part); sha.update(part); got += len(part)
                percent = min(99, got * 100 // a['size'] // 10 * 10)      # in tens: every step redraws the window
        if 'sha256:' + sha.hexdigest() != a['digest']:
            raise ValueError("the download isn't what GitHub has")
        with zipfile.ZipFile(ZIP) as z:
            inside = re.search(r"^VERSION = '(.+?)'", z.read(INSIDE + 'update.py').decode(), re.M)[1]
            z.getinfo(INSIDE + 'app.pyw')
        if number(inside) != number(newest['tag_name']):   # it would offer the same update again and again
            raise ValueError('the zip is version ' + inside)
        state = 'ready'
    except Exception as e:
        fail('download: %r' % e)


def install():
    """Put the new files in the code folder. If anything goes wrong everything is put back. True if it worked."""
    new, old = [], []
    try:
        with zipfile.ZipFile(ZIP) as z:
            for i in z.infolist():
                name = i.filename[len(INSIDE):]
                if i.is_dir() or not name or not i.filename.startswith(INSIDE):
                    continue
                path = os.path.normpath(os.path.join(CODE, name))
                if not path.startswith(CODE + os.sep):
                    raise ValueError('a file outside the code folder: ' + name)
                if os.path.exists(path) and zlib.crc32(open(path, 'rb').read()) == i.CRC:
                    continue                               # already the same
                os.makedirs(os.path.dirname(path), exist_ok=True)
                new.append(path)
                with open(path + '.new', 'wb') as f:
                    f.write(z.read(i))
        new.sort(key=lambda p: p.endswith('update.py'))    # the version number last: until then it's still the old one
        for path in new:
            if os.path.exists(path):
                shutil.copy2(path, path + '.old')
            old.append(path)
            try:
                os.replace(path + '.new', path)
            except PermissionError:
                if not path.endswith(('.ttf', '.dll')):    # its font and SDL are in use: those can stay as they are
                    raise
        ok = True
    except Exception as e:
        for path in old:
            try:
                if os.path.exists(path + '.old'):
                    os.replace(path + '.old', path)
                elif not os.path.exists(path + '.new'):
                    os.remove(path)                        # it wasn't there before
            except OSError:
                pass
        fail('install: %r' % e); ok = False
    for path in new:
        for extra in ('.new', '.old'):
            if os.path.exists(path + extra):
                os.remove(path + extra)
    shutil.rmtree(TEMP, ignore_errors=True)
    return ok


def start():
    threading.Thread(target=look, daemon=True).start()     # on its own, so the window never waits for it


def begin():
    global state, percent
    state, percent = 'downloading', 0
    threading.Thread(target=download, daemon=True).start()


def open_page():
    webbrowser.open(PAGE)


def open_app():
    subprocess.Popen([sys.executable, os.path.join(CODE, 'app.pyw'), '--show'], cwd=CODE)
