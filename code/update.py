"""Looks on GitHub for a newer EveryLander when the app opens. It only asks for the newest version's number:
nothing about you, your Skylanders or your saves is sent."""
import json, re, threading, urllib.request, webbrowser

VERSION = '1.1'                                            # change this with every release
PAGE = 'https://github.com/be-afraid-of-the-bark/EveryLander/releases/latest'
API = 'https://api.github.com/repos/be-afraid-of-the-bark/EveryLander/releases/latest'
newer = None                                               # the newest version, once it's found to be newer than this one


def number(version):
    """'1.10' as [1, 10], so it comes after '1.9'. '1.1' and '1.1.0' are the same."""
    parts = [int(n) for n in re.findall(r'\d+', version)]
    while parts and not parts[-1]:
        parts.pop()
    return parts


def look():
    global newer
    try:
        ask = urllib.request.Request(API, headers={'User-Agent': 'EveryLander'})
        with urllib.request.urlopen(ask, timeout=10) as answer:
            tag = json.load(answer)['tag_name']
        if number(tag) > number(VERSION):
            newer = tag
    except Exception:                                      # offline, or GitHub is busy: it looks again next time
        pass


def start():
    threading.Thread(target=look, daemon=True).start()     # on its own, so the window never waits for it


def open_page():
    webbrowser.open(PAGE)
