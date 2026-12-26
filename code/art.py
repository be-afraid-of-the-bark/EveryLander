"""Pictures for the app: a Skylander's portrait if one was captured (art/<key>.png), otherwise a badge in its
element's colours. Also draws the portal itself."""
import os, math
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import roster

APP_DIR = os.path.dirname(os.path.abspath(__file__))
ART_DIR = os.path.join(APP_DIR, 'art')
FONT_DIR = r'C:\Windows\Fonts'


def font(size, bold=True):
    try:                                               # the app's font, Rubik (a variable font: pick the weight)
        f = ImageFont.truetype(os.path.join(ART_DIR, 'fonts', 'Rubik.ttf'), size)
        f.set_variation_by_name('Bold' if bold else 'Regular')
        return f
    except (OSError, ValueError):
        pass
    for name in (('segoeuib.ttf', 'arialbd.ttf') if bold else ('segoeui.ttf', 'arial.ttf')):
        try:
            return ImageFont.truetype(os.path.join(FONT_DIR, name), size)
        except OSError:
            pass
    return ImageFont.load_default()


def _hex(c):
    c = c.lstrip('#'); return tuple(int(c[i:i+2], 16) for i in (0, 2, 4))


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def element_symbol(draw, element, cx, cy, r, fill):
    """Simple element symbols."""
    if element == 'Earth':
        draw.polygon([(cx - r, cy + r*.7), (cx - r*.2, cy - r*.8), (cx + r*.25, cy), (cx + r*.5, cy - r*.4), (cx + r, cy + r*.7)], fill=fill)
    elif element == 'Water':
        pts = [(cx + r*.75*math.sin(a), cy + r*.25 + r*.75*math.cos(a)) for a in [i * math.pi / 20 for i in range(-15, 16)]]
        draw.polygon([(cx, cy - r)] + pts, fill=fill)
    elif element == 'Fire':
        pts = [(cx + r*.7*math.sin(a), cy + r*.3 + r*.7*math.cos(a)) for a in [i * math.pi / 20 for i in range(-15, 16)]]
        draw.polygon([(cx + r*.3, cy - r)] + pts + [(cx - r*.5, cy - r*.2), (cx - r*.1, cy - r*.4)], fill=fill)
    elif element == 'Magic':
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5; rr = r if i % 2 == 0 else r * .42
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
        draw.polygon(pts, fill=fill)
    elif element == 'Tech':
        for i in range(8):
            a = i * math.pi / 4
            draw.line([(cx, cy), (cx + r * math.cos(a), cy + r * math.sin(a))], fill=fill, width=max(2, int(r * .35)))
        draw.ellipse([cx - r*.72, cy - r*.72, cx + r*.72, cy + r*.72], fill=fill)
        draw.ellipse([cx - r*.3, cy - r*.3, cx + r*.3, cy + r*.3], fill=(0, 0, 0, 0))
    elif element == 'Life':
        draw.ellipse([cx - r*.55, cy - r, cx + r*.55, cy + r*.8], fill=fill)
        draw.line([(cx, cy - r*.6), (cx, cy + r)], fill=(0, 0, 0, 90), width=max(2, int(r * .12)))
    elif element == 'Air':
        for k, (dy, w) in enumerate(((-.45, 1.0), (0, .8), (.45, .6))):
            y = cy + dy * r
            draw.arc([cx - r*w, y - r*.35, cx + r*w*.4, y + r*.35], 200, 360, fill=fill, width=max(2, int(r * .2)))
    elif element == 'Undead':
        draw.ellipse([cx - r*.8, cy - r, cx + r*.8, cy + r*.45], fill=fill)
        draw.rectangle([cx - r*.45, cy + r*.2, cx + r*.45, cy + r*.85], fill=fill)
        for ex in (-.35, .35):
            draw.ellipse([cx + (ex - .2) * r, cy - r*.4, cx + (ex + .2) * r, cy], fill=(0, 0, 0, 0))
    else:
        draw.ellipse([cx - r*.5, cy - r*.5, cx + r*.5, cy + r*.5], fill=fill)


def badge(name, element, size=256):
    """Round badge: element colours, a faint element symbol and the Skylander's initials."""
    light, dark = (_hex(c) for c in roster.ELEMENTS.get(element, ('#9aa3b5', '#2b3040')))
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    grad = Image.new('RGBA', (size, size))
    gd = ImageDraw.Draw(grad)
    for i in range(size // 2, 0, -1):
        t = i / (size / 2)
        c = _mix(_mix(light, (255, 255, 255), .25), dark, t ** 1.4)
        gd.ellipse([size/2 - i, size/2 - i, size/2 + i, size/2 + i], fill=c + (255,))
    sym = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    element_symbol(ImageDraw.Draw(sym), element, size * .5, size * .47, size * .36, (255, 255, 255, 70))
    grad.alpha_composite(sym)
    mask = Image.new('L', (size, size), 0)
    ImageDraw.Draw(mask).ellipse([2, 2, size - 3, size - 3], fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.ellipse([3, 3, size - 4, size - 4], outline=_mix(light, (255, 255, 255), .5) + (255,), width=max(2, size // 40))
    words = [w for w in name.replace('-', ' ').split() if w[0].isalnum()]
    initials = ''.join(w[0] for w in words[:2]).upper() or '?'
    f = font(int(size * (.36 if len(initials) == 2 else .44)))
    box = d.textbbox((0, 0), initials, font=f)
    w, h = box[2] - box[0], box[3] - box[1]
    x, y = (size - w) / 2 - box[0], (size - h) / 2 - box[1] + size * .02
    d.text((x + size * .012, y + size * .015), initials, font=f, fill=(0, 0, 0, 110))
    d.text((x, y), initials, font=f, fill=(255, 255, 255, 255))
    return img


def portrait(key, name, element, size):
    """The captured portrait if there is one, otherwise the badge; always a round RGBA image."""
    path = os.path.join(ART_DIR, 'portraits', key + '.png')
    if key and os.path.exists(path):
        img = Image.open(path).convert('RGBA')
        s = min(img.size)
        img = img.crop(((img.width - s) // 2, (img.height - s) // 2, (img.width + s) // 2, (img.height + s) // 2))
        img = img.resize((size, size), Image.LANCZOS)
        mask = Image.new('L', (size * 4, size * 4), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, size * 4 - 1, size * 4 - 1], fill=255)
        img.putalpha(Image.composite(img.getchannel('A'), Image.new('L', img.size, 0), mask.resize(img.size, Image.LANCZOS)))
        return img                                     # the game's own ring is the border
    return badge(name, element, 256).resize((size, size), Image.LANCZOS)


def portal_image(width, height, colour, active, glow_alpha=1.0):
    """The Portal of Power, seen from slightly above. `colour` is the glow."""
    img = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    cx, cy = width / 2, height * .62
    rx, ry = width * .44, height * .2
    glow_col = _hex(colour)
    # glow under everything
    glow = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    a = int((150 if active else 70) * glow_alpha)
    gd.ellipse([cx - rx * 1.05, cy - ry * 1.3, cx + rx * 1.05, cy + ry * 1.3], fill=glow_col + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(width * .05))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    depth = height * .09
    # body (sides)
    d.rectangle([cx - rx, cy, cx + rx, cy + depth], fill=(32, 36, 52, 255))
    d.ellipse([cx - rx, cy + depth - ry, cx + rx, cy + depth + ry], fill=(24, 27, 40, 255))
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(58, 64, 88, 255))
    # gold rim and inner light
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=(214, 170, 76, 255), width=max(3, int(width * .012)))
    for k in range(14, 0, -1):
        t = k / 14
        c = _mix(glow_col, (255, 255, 255), (1 - t) * (.55 if active else .2))
        al = int((230 if active else 120) * (1 - t * .6) * glow_alpha)
        d.ellipse([cx - rx * .82 * t, cy - ry * .82 * t, cx + rx * .82 * t, cy + ry * .82 * t], fill=c + (al,))
    # light beam when occupied
    if active:
        beam = Image.new('RGBA', (width, height), (0, 0, 0, 0))
        bd = ImageDraw.Draw(beam)
        bd.polygon([(cx - rx * .7, cy), (cx + rx * .7, cy), (cx + rx * .45, height * .05), (cx - rx * .45, height * .05)], fill=glow_col + (int(55 * glow_alpha),))
        beam = beam.filter(ImageFilter.GaussianBlur(width * .04))
        img.alpha_composite(beam)
    return img


# ---- the game's own art ----------------------------------------------------------------------------------
_cache = {}


def _game_image(name):
    if name not in _cache:
        p = os.path.join(ART_DIR, name)
        _cache[name] = Image.open(p).convert('RGBA') if os.path.exists(p) else None
    return _cache[name]


GAME_STONES = ('Air', 'Earth', 'Fire', 'Water', 'Magic', 'Tech', 'Life', 'Undead')


def element_icon(element, size):
    """The element's stone from the game's title screen, tinted in the element's colour."""
    img = _game_image(os.path.join('elements', '%s.png' % element))
    if img is None:
        return None
    if element not in GAME_STONES:                     # Trap Team's own Light / Dark / Kaos symbols: already coloured
        return img.resize((size, size), Image.LANCZOS)
    from PIL import ImageOps
    light, dark = (_hex(c) for c in roster.ELEMENTS[element])
    g = ImageOps.grayscale(img.convert('RGB'))
    col = ImageOps.colorize(g, black=_mix(dark, (0, 0, 0), .35), white=_mix(light, (255, 255, 255), .55), mid=light)
    col = col.convert('RGBA'); col.putalpha(img.getchannel('A'))
    return col.resize((size, size), Image.LANCZOS)


def _hue_shift(img, degrees):
    if not degrees:
        return img
    h, s, v = img.convert('RGB').convert('HSV').split()
    h = h.point(lambda x: (x + int(degrees / 360 * 256)) % 256)
    return Image.merge('HSV', (h, s, v)).convert('RGBA')


def portal_background(width, height, hue=0, glow=None, brightness=1.0, radius=0, hairline=None, swirl=.7):
    """The Portal of Power swirl from the game's "put a Skylander on the portal" screen, filling width x height.
    The swirl itself sits at about 70% of the height (`swirl`), with a calm band under it for writing."""
    src = _game_image('portal_bg.png')
    if src is None:
        return Image.new('RGBA', (width, height), (13, 18, 38, 255))
    key = ('bg', width, height, hue, glow, brightness, radius, hairline, swirl)
    if key in _cache:
        return _cache[key]
    sw, sh = src.size
    scale = max(width / sw, height / sh, height * (1 - swirl) / (sh * .3))
    img = src.resize((int(sw * scale + 1), int(sh * scale + 1)), Image.LANCZOS)
    x = (img.width - width) // 2
    y = max(0, int(img.height * .7 - height * swirl))
    img = img.crop((x, y, x + width, y + height))
    img = _hue_shift(img, hue)
    if brightness != 1.0:
        from PIL import ImageEnhance
        img = ImageEnhance.Brightness(img).enhance(brightness)
    if glow:
        over = Image.new('RGBA', img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        cx, cy = width / 2, height * swirl
        d.ellipse([cx - width * .45, cy - height * .12, cx + width * .45, cy + height * .12], fill=_hex(glow) + (120,))
        img.alpha_composite(over.filter(ImageFilter.GaussianBlur(width * .06)))
    # calm bands for writing: a short one at the top for the player name, a deeper one under the swirl
    shade = Image.new('RGBA', img.size, (0, 0, 0, 0)); sd = ImageDraw.Draw(shade)
    for yy in range(height):
        t = yy / height
        a = 150 * max(0, 1 - t / .16) + 235 * min(1, max(0, (t - swirl - .06) / .12))
        sd.line([(0, yy), (width, yy)], fill=(11, 13, 20, int(min(255, a))))
    img.alpha_composite(shade)
    if radius:
        big = 4
        mask = Image.new('L', (width * big, height * big), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, width * big - 1, height * big - 1], radius * big, fill=255)
        img.putalpha(mask.resize((width, height), Image.LANCZOS))
        if hairline:
            line = Image.new('RGBA', (width * big, height * big), (0, 0, 0, 0))
            ImageDraw.Draw(line).rounded_rectangle([0, 0, width * big - 1, height * big - 1], radius * big,
                                                    outline=_hex(hairline) + (255,), width=big)
            img.alpha_composite(line.resize((width, height), Image.LANCZOS))
    _cache[key] = img
    return img


def rounded_rect(width, height, radius, fill, outline=None):
    """A smooth rounded rectangle (Tk can't draw one), as an RGBA image."""
    big = 4
    im = Image.new('RGBA', (width * big, height * big), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, width * big - 1, height * big - 1], radius * big, fill=_hex(fill) + (255,),
                                         outline=(_hex(outline) + (255,)) if outline else None, width=big if outline else 0)
    return im.resize((width, height), Image.LANCZOS)


def swap_portrait(top_key, bottom_key, size):
    """A swapped Skylander: the top half of one portrait over the bottom half of the other."""
    top = portrait(top_key, '', None, size)
    if not bottom_key or bottom_key == top_key:
        return top
    bottom = portrait(bottom_key, '', None, size)
    out = top.copy()
    out.paste(bottom.crop((0, size // 2, size, size)), (0, size // 2))
    d = ImageDraw.Draw(out)
    w = max(2, size // 60)
    d.line([(size * .06, size // 2), (size * .94, size // 2)], fill=(11, 13, 20, 255), width=w)
    return out


def toy_photo(folder, key, size):
    """A photo of a toy (art/<folder>/<key>.png), fitted inside size x size."""
    img = _game_image(os.path.join(folder, key + '.png'))
    if img is None:
        return None
    im = img.copy(); im.thumbnail((size, size), Image.LANCZOS)
    out = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    out.paste(im, ((size - im.width) // 2, (size - im.height) // 2), im)
    return out


def villain_icon(n, size):
    img = _game_image(os.path.join('villains', '%d.png' % n))
    if img is None:
        return None
    im = img.resize((size * 2, size * 2), Image.LANCZOS)
    mask = Image.new('L', im.size, 0); ImageDraw.Draw(mask).ellipse([0, 0, im.width - 1, im.height - 1], fill=255)
    im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', im.size, 0), mask))
    return im.resize((size, size), Image.LANCZOS)


# ---- controller buttons ------------------------------------------------------------------------------------
PAD_COLOURS = {'A': '#7ad35a', 'B': '#ff6b61', 'X': '#5cb3ff', 'Y': '#ffd34d'}


def pad_button(label, size, key=False):
    """A controller button by its name in the game: a round A / B / X / Y, or a wider L, R, ZL, ZR. key: a keyboard key instead."""
    big = 4; h = size * big
    f = font(int(h * (.62 if len(label) == 1 else .5)))
    w = h if key and len(label) == 1 or label in ('A', 'B', 'X', 'Y', 'RS') else int(max(h * 1.45, f.getlength(label) + h * .7))
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], h * .3 if key or w != h else h / 2, fill=(24, 27, 36, 255), outline=(238, 240, 245, 255), width=max(big, h // 14))
    box = d.textbbox((0, 0), label, font=f)
    d.text(((w - box[0] - box[2]) / 2, (h - box[1] - box[3]) / 2), label, font=f, fill=_hex('#eef0f5' if key else PAD_COLOURS.get(label, '#eef0f5')) + (255,))
    return im.resize((w // big, size), Image.LANCZOS)


def ring(width, height, radius, colour, line):
    """Just the outline of a rounded rectangle: what a controller is pointing at."""
    big = 4
    im = Image.new('RGBA', (width * big, height * big), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([0, 0, width * big - 1, height * big - 1], radius * big, outline=_hex(colour) + (255,), width=line * big)
    return im.resize((width, height), Image.LANCZOS)


def darker(window, width, height):
    """A picture of a window (its number) as it looks now, darkened: to put behind a panel."""
    import ctypes
    from ctypes import wintypes as w
    user, gdi = ctypes.WinDLL('user32'), ctypes.WinDLL('gdi32')          # (own copies, so these types stay in here)
    user.GetDC.restype = gdi.CreateCompatibleDC.restype = gdi.CreateCompatibleBitmap.restype = gdi.SelectObject.restype = ctypes.c_void_p
    user.GetDC.argtypes = [w.HWND]; user.ReleaseDC.argtypes = [w.HWND, ctypes.c_void_p]; user.PrintWindow.argtypes = [w.HWND, ctypes.c_void_p, w.UINT]
    gdi.CreateCompatibleDC.argtypes = gdi.DeleteDC.argtypes = gdi.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    gdi.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
    im = Image.new('RGB', (width, height), (11, 13, 20))
    screen = user.GetDC(None); dc = gdi.CreateCompatibleDC(screen); bmp = gdi.CreateCompatibleBitmap(screen, width, height)
    old = gdi.SelectObject(dc, bmp)
    ok = user.PrintWindow(window, dc, 2)
    gdi.SelectObject(dc, old)
    head = (ctypes.c_int32 * 10)(40, width, -height, 1 | 32 << 16)       # 32 bits a pixel, top row first
    data = ctypes.create_string_buffer(width * height * 4)
    if ok and gdi.GetDIBits(dc, bmp, 0, height, data, head, 0) == height:
        im = Image.frombuffer('RGB', (width, height), data, 'raw', 'BGRX', 0, 1)
    gdi.DeleteObject(bmp); gdi.DeleteDC(dc); user.ReleaseDC(None, screen)
    return Image.blend(im, Image.new('RGB', im.size, (4, 5, 9)), .72)


def gear(size, colour):
    """The options button's picture."""
    big = 4; s = size * big; m = s / 2
    im = Image.new('RGBA', (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(im); fill = _hex(colour) + (255,)
    for i in range(8):
        a, w = i * math.pi / 4, .17
        d.polygon([(m + r * s * math.cos(a + t), m + r * s * math.sin(a + t)) for r, t in ((.32, -w * 1.7), (.49, -w), (.49, w), (.32, w * 1.7))], fill=fill)
    d.ellipse([m - .36 * s, m - .36 * s, m + .36 * s, m + .36 * s], fill=fill)
    d.ellipse([m - .16 * s, m - .16 * s, m + .16 * s, m + .16 * s], fill=(0, 0, 0, 0))
    return im.resize((size, size), Image.LANCZOS)


def shade(width, height, alpha):
    """See-through black, for darkening what's behind it."""
    return Image.new('RGBA', (width, height), (4, 5, 9, alpha))
