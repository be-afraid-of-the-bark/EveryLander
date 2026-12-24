r"""Where things are. EveryLander works from whatever folder it sits in.

Normal layout (the shared package):
    <folder>\EveryLander\          this app
    <folder>\cemu_2.6\             Cemu, with "Cemu (Portal App).exe"
    <folder>\<the game>.wux        Skylanders Giants (or .wud / .wua / an extracted game with a code folder)

The game folder can be changed in the app; the choice is kept in everylander.json.
"""
import os, json, glob, threading

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
# the scripts live in EveryLander\code; your figures, real toys and settings stay in the EveryLander folder itself
APP_DIR = os.path.dirname(CODE_DIR) if os.path.basename(CODE_DIR).lower() == 'code' else CODE_DIR
ROOT = os.path.dirname(APP_DIR)
CONFIG = os.path.join(APP_DIR, 'everylander.json')
PORTAL_APP_EXE = 'Cemu (Portal App).exe'
GAME_EXTS = ('.wux', '.wud', '.wua', '.iso')


def _cfg():
    try:
        with open(CONFIG, encoding='utf8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_saving = threading.Lock()


def save(**values):
    with _saving:
        cfg = _cfg(); cfg.update(values)
        with open(CONFIG, 'w', encoding='utf8') as f:
            json.dump(cfg, f, indent=1)


def cemu_dir():
    chosen = _cfg().get('cemu_dir')
    if chosen and os.path.exists(os.path.join(chosen, PORTAL_APP_EXE)):
        return chosen
    places = [os.path.join(APP_DIR, 'cemu')] + [os.path.join(ROOT, n) for n in ('cemu_2.6', 'Cemu', 'cemu')]
    for p in places:
        if os.path.exists(os.path.join(p, PORTAL_APP_EXE)):
            return p
    return os.path.join(ROOT, 'cemu_2.6')


def cemu_exe():
    return os.path.join(cemu_dir(), PORTAL_APP_EXE)


def game_folder(game='giants'):
    """Where a game's file is: the folder chosen for it in the app, otherwise the package folder."""
    cfg = _cfg()
    chosen = (cfg.get('game_folders') or {}).get(game) or (cfg.get('game_folder') if game == 'giants' else None)
    return chosen if chosen and os.path.isdir(chosen) else ROOT


def set_game_folder(game, folder):
    folders = _cfg().get('game_folders') or {}
    folders[game] = folder
    save(game_folders=folders)


_WORDS = {'giants': ('giants',), 'sf': ('swapforce', 'swap'), 'tt': ('trapteam',), 'sc': ('supercharger',),
          'si': ('imaginators',), 'ssa': ('spyrosadventure',)}


def _squash(text):
    return ''.join(ch for ch in text.lower() if ch.isalnum())


def _names_game(text, game):
    t = _squash(text)
    return any(w in t for w in _WORDS[game])


def _names_other(text, game):
    return any(_names_game(text, g) for g in _WORDS if g != game)


def game_in(text):
    """The game a title or file name names ('giants', 'sf', 'tt', 'sc'), or None."""
    return next((g for g in _WORDS if _names_game(text, g)), None)


def _extracted_name(folder):
    """The title of an extracted game (a folder with code, content and meta), from its meta.xml."""
    try:
        import re
        xml = open(os.path.join(folder, 'meta', 'meta.xml'), encoding='utf8', errors='ignore').read()
        m = re.search(r'<longname_en[^>]*>(.*?)</longname_en>', xml, re.S)
        return m.group(1) if m else ''
    except OSError:
        return ''


def find_game(folder=None, game='giants'):
    """A game's file (.wux / .wud / .wua / .iso, or an extracted game's .rpx) in a folder, or None.
    Files are told apart by name ("Skylanders Swap Force.wux"); for Giants any unnamed game file will do."""
    folder = folder or game_folder(game)
    try:
        names = os.listdir(folder)
    except OSError:
        return None
    files = sorted(n for n in names if n.lower().endswith(GAME_EXTS) and os.path.isfile(os.path.join(folder, n)))
    mine = [n for n in files if _names_game(n, game)]
    if not mine and game == 'giants':
        mine = [n for n in files if not _names_other(n, game)]
    if mine:
        return os.path.join(folder, mine[0])
    subdirs = [os.path.join(folder, n) for n in names if os.path.isdir(os.path.join(folder, n))]
    for d in [folder] + subdirs + [s for d in subdirs for s in glob.glob(os.path.join(d, '*')) if os.path.isdir(s)]:
        tmd = os.path.join(d, 'title.tmd')                         # a game in WUP / NUS form (title.tmd and .app files)
        if os.path.exists(tmd) and (_names_game(d, game) or (game == 'giants' and not _names_other(d, game))):
            return tmd
    for d in [folder] + subdirs:
        rpx = glob.glob(os.path.join(d, 'code', '*.rpx'))           # an extracted game
        if rpx:
            title = _extracted_name(d) or os.path.basename(d)
            if _names_game(title, game) or (game == 'giants' and not _names_other(title, game)):
                return rpx[0]
    return None
