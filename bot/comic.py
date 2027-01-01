"""🎨 Komiks rassomi: mavsum kitobining rasmlari, kataklari va sahifalari. Hammasi chizma (vektor), tayyor rasm ishlatilmaydi.

Sahna chizuvchi har bir funksiya (p, x, y, w, h, r, s) oladi: katak to'rtburchagi, tasodif manbai va sahna ma'lumoti (dict)."""
import math
import random

from .pdf import PDF, jpeg_size, mix, width

INK, PAPER, CREAM, YELLOW, RED = "#0d0b14", "#f6f0e2", "#fffaf0", "#ffd23f", "#e63946"
# kecha turlari: (osmon tepasi, osmon pasti, uzoq binolar, yaqin binolar, yorug'lik)
MOODS = {
    "night": ("#0b1033", "#3b2a78", "#1d1c4e", "#0c0b22", "#ffd97a"), "red": ("#1a0512", "#d8352f", "#5b1026", "#1b0711", "#ffe08a"),
    "neon": ("#12063a", "#e0368c", "#43146b", "#150727", "#5ef0ff"), "dawn": ("#2d3a7c", "#ffb27a", "#6b4a86", "#241a3a", "#fff1c4"),
    "storm": ("#0a141d", "#3d6b7d", "#1c3a49", "#081218", "#d7f6ff"), "gold": ("#2a1204", "#f3a019", "#7a3a0c", "#1f0d04", "#fff3b0"),
    "toxic": ("#06130f", "#1f8f6b", "#0f4a3b", "#041410", "#c9ff7a"), "steel": ("#14161f", "#8b93a8", "#434a60", "#12141d", "#ffffff"),
}
COATS = ["#c1121f", "#1d3557", "#2a9d8f", "#6a0dad", "#e76f51", "#14213d", "#9d0208", "#3a5a40", "#d68c45", "#5f0f40", "#0f4c5c", "#7f5539", "#b5179e", "#22577a", "#495057"]
HAIRS = ["#17131f", "#e9c46a", "#f4f1de", "#7b2d26", "#c0c6d4", "#e07a9b", "#3d405b", "#a44a1f", "#5e548e", "#f28c28", "#2b2d42", "#d9ae61"]
SKINS = ["#f3d2b3", "#eec39a", "#e0ac7e", "#f7dcc4", "#d39d6d"]
BOOMS = ["QARS!", "GUM!", "TARS!", "SHAQ!", "GURS!", "DUM!", "PAQ!", "QASIR!", "TAQ!", "BOOM!"]


# ------------------------------------------------------------------ matn
def wrap(s, face, size, w) -> list:
    """Satrlarga bo'ladi; sig'magan uzun so'z kesib tushiriladi."""
    out, cur = [], ""
    for word in s.split():
        while width(word, face, size) > w and len(word) > 1:
            k = len(word)
            while k > 1 and width(word[:k], face, size) > w:
                k -= 1
            if cur:
                out.append(cur)
                cur = ""
            out.append(word[:k])
            word = word[k:]
        if cur and width(f"{cur} {word}", face, size) > w:
            out.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    return out + [cur] if cur else out


def fit(s, face, size, w, least=6.0) -> float:
    """Bir satrga sig'adigan eng katta o'lcham."""
    full = width(s, face, size)
    return max(least, min(size, size * w / full if full else size))


def para(p, x, y, w, s, face="body", size=10.0, color=INK, lead=1.38, align="l") -> float:
    """Oddiy xatboshi; keyingi satr boshlanadigan y ni qaytaradi."""
    for ln in wrap(s, face, size, w):
        y += size * lead
        p.text({"l": x, "c": x + w / 2, "r": x + w}[align], y - size * (lead - 1), ln, face, size, color, align)
    return y


def boom(p, x, y, size, s, r, fill=YELLOW, ink=RED, turn=None):
    """Portlash ichidagi tovush so'zi."""
    n, w = 15, width(s, "head", size) / 2 + size * 0.75
    k = r.random() * 6
    ring = lambda q: [(x + math.cos(k + math.pi * i / n) * w * q * (1.0 if i % 2 else 1.42 + r.random() * 0.3), y + math.sin(k + math.pi * i / n) * size * q * (0.85 if i % 2 else 1.3 + r.random() * 0.35))
                      for i in range(2 * n)]
    p.poly(ring(1.12), INK)
    p.poly(ring(1.0), fill, INK, 1.6)
    turn = r.uniform(-9, 9) if turn is None else turn
    p.text(x + size * .05, y + size * 0.4, s, "head", size, INK, "c", turn)
    p.text(x, y + size * 0.36, s, "head", size, ink, "c", turn, INK, size * 0.045)
    p.text(x, y + size * 0.36, s, "head", size, ink, "c", turn)


def note(p, x, y, w, s, size=8.6, fill="#ffe9a8", face="talk", color=INK) -> float:
    """Hikoyachi qutisi; balandligini qaytaradi."""
    lines = wrap(s, face, size, w - 14)
    h = len(lines) * size * 1.26 + 10
    p.rect(x + 2.2, y + 2.2, w, h, INK)
    p.rect(x, y, w, h, fill, INK, 1.2)
    for i, ln in enumerate(lines):
        p.text(x + 7, y + 6 + size * (0.82 + i * 1.26), ln, face, size, color)
    return h


def note_h(s, w, size=8.6, face="talk") -> float:
    return len(wrap(s, face, size, w - 14)) * size * 1.26 + 10


def bubble_size(s, w, size=8.4) -> tuple:
    lines = wrap(s, "talk", size, w - 22)
    return lines, max(width(x, "talk", size) for x in lines) + 24, len(lines) * size * 1.24 + 15


def bubble(p, x, y, w, s, tail, size=8.4, shout=False, fill="#ffffff") -> tuple:
    """Dialog pufagi: (x, y) — markazi, tail — gapiruvchi og'zi. (eni, bo'yi) qaytadi."""
    lines, bw, bh = bubble_size(s, w, size)
    a = math.atan2(tail[1] - y, tail[0] - x)
    far = math.hypot(tail[0] - x, tail[1] - y)
    reach = min(far, math.hypot(math.cos(a) * bw, math.sin(a) * bh) / 2 + 24)
    end = (x + math.cos(a) * reach, y + math.sin(a) * reach)
    wing = [(x + math.cos(a + k) * bw * 0.36, y + math.sin(a + k) * bh * 0.36) for k in (0.42, -0.42)]
    if shout:
        n = 13
        shape = [(x + math.cos(math.pi * i / n) * bw * (0.56 if i % 2 else 0.68), y + math.sin(math.pi * i / n) * bh * (0.62 if i % 2 else 0.82)) for i in range(2 * n)]
        draw = lambda f, ln, lw: p.poly(shape, f, ln, lw)
    else:
        q = 0.36
        shape = [(x + sx * bw / 2 * a1, y + sy * bh / 2 * a2) for sx, sy, a1, a2 in
                 ((-1, -1, 1, q), (-1, -1, .84, .93), (-1, -1, q, 1), (1, -1, q, 1), (1, -1, .84, .93), (1, -1, 1, q), (1, 1, 1, q), (1, 1, .84, .93), (1, 1, q, 1), (-1, 1, q, 1), (-1, 1, .84, .93), (-1, 1, 1, q))]
        draw = lambda f, ln, lw: p.blob(shape, f, ln, lw)
    p.poly([wing[0], end, wing[1]], fill, INK, 2.4)
    draw(fill, INK, 2.4)
    p.poly([wing[0], end, wing[1]], fill)
    draw(fill, None, 0)
    for i, ln in enumerate(lines):
        p.text(x, y - bh / 2 + 8 + size * (0.8 + i * 1.24), ln, "talk", size, INK, "c")
    return bw, bh


# ------------------------------------------------------------------ muhit
def halftone(p, x, y, w, h, color, a=0.25, up=True, step=7.0):
    """Komiks nuqtalari: bir chetidan ikkinchisiga kichrayib boradi."""
    out, rows = [], int(h / step) + 1
    for j in range(rows):
        k = j / rows
        q = step * 0.48 * (k if up else 1 - k)
        if q > 0.35:
            out += [(x + i * step + (step / 2 if j % 2 else 0), y + j * step, q) for i in range(int(w / step) + 2)]
    p.dots(out, color, a)


def speed(p, x, y, w, h, cx, cy, r, color="#ffffff", a=0.5, n=46):
    """Markazga qarab uchayotgan chiziqlar."""
    far = math.hypot(w, h)
    for i in range(n):
        t, q, d = math.tau * (i + r.random() * 0.8) / n, r.uniform(0.004, 0.022), far * r.uniform(0.27, 0.45)
        p.poly([(cx + math.cos(t) * d, cy + math.sin(t) * d), (cx + math.cos(t - q) * far, cy + math.sin(t - q) * far), (cx + math.cos(t + q) * far, cy + math.sin(t + q) * far)], color, a=a)


def dash(p, x, y, w, h, r, color="#ffffff", a=0.35, n=26):
    """Yonlama harakat chiziqlari."""
    for _ in range(n):
        q, u = y + r.random() * h, x + r.random() * w * 0.8
        p.poly([(u, q), (u + w * r.uniform(0.2, 0.7), q - r.uniform(0.3, 1.5)), (u + w * r.uniform(0.2, 0.7), q + 1)], color, a=a)


def rain(p, x, y, w, h, r, a=0.35, n=90):
    p.rays([(u, v, u - 5, v + 19) for u, v in ((x + r.random() * (w + 20), y - 15 + r.random() * h) for _ in range(n))], "#dff3ff", 0.7, a)


def sky(p, x, y, w, h, r, mood):
    m = MOODS[mood]
    p.fade(x, y, w, h, m[0], m[1], 44)
    if mood in ("night", "neon", "toxic", "red"):
        p.dots([(x + r.random() * w, y + r.random() * h * 0.45, r.uniform(0.3, 0.9)) for _ in range(34)], "#ffffff", 0.7)
    k, mx, my = min(w, h) * r.uniform(0.13, 0.2), x + w * r.uniform(0.2, 0.8), y + h * r.uniform(0.2, 0.32)
    if mood != "storm":
        for q in (1.9, 1.45):
            p.oval(mx, my, k * q, fill=m[4], a=0.1)
        p.oval(mx, my, k, fill=mix(m[4], "#ffffff", 0.35))
        if mood != "dawn":
            p.dots([(mx - k * .3, my - k * .2, k * .17), (mx + k * .25, my + k * .3, k * .23), (mx + k * .35, my - k * .35, k * .1)], m[1], 0.25)
    else:
        for i in range(6):
            p.oval(x + w * i / 5, y + h * r.uniform(0.02, 0.13), w * 0.17, h * 0.1, fill="#04090d", a=0.45)


def town(p, x, y, w, h, r, mood, base=0.8, tower=False):
    """Ikki qator binolar, deraza chiroqlari. base — yer chizig'i (balandlik ulushi)."""
    m, ground = MOODS[mood], y + h * base
    for row, (color, low, high) in enumerate(((m[2], 0.28, 0.52), (m[3], 0.14, 0.4))):
        u, wins = x - 6, []
        if tower and not row:
            tx, th = x + w * r.uniform(0.25, 0.75), h * 0.68
            c, q = mix(m[1], "#ff5533", 0.55), th * 0.17
            p.poly([(tx - q, ground), (tx - q * .3, ground - th * .5), (tx - q * .07, ground - th), (tx + q * .07, ground - th), (tx + q * .3, ground - th * .5), (tx + q, ground)], c)
            p.rays([(tx - q * (1 - k), ground - th * k * .92, tx + q * (1 - k), ground - th * k * .92) for k in (0.2, 0.36, 0.52, 0.66)], m[2], 1.2)
            p.poly([(tx - q * .55, ground), (tx, ground - th * .2), (tx + q * .55, ground)], m[2])
        while u < x + w + 6:
            bw, bh = w * r.uniform(0.07, 0.15), h * r.uniform(low, high)
            p.rect(u, ground - bh, bw + 0.6, bh, color)
            if r.random() < 0.35:
                p.rays([(u + bw / 2, ground - bh, u + bw / 2, ground - bh - h * .06)], color, 1.4)
            st = max(4.5, w * 0.017)
            for i in range(int((bw - 3) / st)):
                for j in range(int((bh - 5) / (st * 1.35))):
                    if r.random() < (0.22 if row else 0.3):
                        wins.append((u + 3 + i * st, ground - bh + 5 + j * st * 1.35, st))
            u += bw + (0 if row else r.choice((0, 0, w * .02)))
        if wins:
            p._paint(" ".join(f"{a:.1f} {b:.1f} {q * .5:.1f} {q * .72:.1f} re" for a, b, q in wins), m[4], None, 1, 0.45 if not row else 0.85)
    p.rect(x, ground, w, h * (1 - base) + 1, mix(m[3], "#000000", 0.25))


def road(p, x, y, w, h, base, mood, cross=False):
    """Yo'l: ko'z balandligidagi istiqbol chiziqlari yoki piyodalar o'tish joyi."""
    g, cx, c = y + h * base, x + w / 2, mix(MOODS[mood][4], "#ffffff", 0.4)
    if cross:
        for i in range(-6, 7):
            a, b = w * 0.055 * i, w * 0.13 * i
            p.poly([(cx + a - w * .012, g + h * .03), (cx + a + w * .012, g + h * .03), (cx + b + w * .036, y + h), (cx + b - w * .036, y + h)], c, a=0.6)
    else:
        for i in range(4):
            t0, t1 = (i / 4) ** 1.7, ((i + 0.55) / 4) ** 1.7
            d = h * (1 - base)
            p.poly([(cx - 1 - 5 * t0, g + d * t0), (cx + 1 + 5 * t0, g + d * t0), (cx + 1 + 5 * t1, g + d * t1), (cx - 1 - 5 * t1, g + d * t1)], c, a=0.55)


def sign(p, x, y, w, h, r, color):
    """Tik neon yozuv taxtasi."""
    p.rect(x - 2, y - 2, w + 4, h + 4, color, a=0.25)
    p.rect(x, y, w, h, mix(color, "#000000", 0.72), color, 1.4)
    n = max(2, int(h / (w * 1.05)))
    for i in range(n):
        q, cy, s = w * 0.27, y + h * (i + 0.5) / n, []
        for _ in range(4):
            a, b = r.choice(((-1, 1), (0, 0))), r.choice((-1, 0, 1))
            s.append((x + w / 2 + q * (a[0] or b), cy + q * (b if a[0] else -1), x + w / 2 + q * (a[1] or b), cy + q * (b if a[0] else 1)))
        p.rays(s, mix(color, "#ffffff", 0.45), 1.3)


# ------------------------------------------------------------------ odamlar
def look(name) -> dict:
    """To'da sardorining ko'rinishi: nomi bir xil bo'lsa, kitob bo'yi bir xil chiqadi."""
    r = random.Random("yuz:" + str(name))
    return {"coat": r.choice(COATS), "hair": r.choice(HAIRS), "skin": r.choice(SKINS), "cut": r.randrange(7), "mark": r.choice(["", "", "scar", "tape", "ring", "band", "eye", "star", "glass"]), "kind": r.randrange(4),
            "eye": r.choice(["#3a2418", "#1d3557", "#5b2a86", "#7a4b00", "#0b6e4f", "#8d0801"])}


def shot(p, L):
    """Sardorning o'zi yuborgan rasmi (JPEG) yoki None — unda chizilgan yuz chiqadi."""
    d = p.photos.get(L.get("pic"))
    return d if d and jpeg_size(d) else None


def frame(p, q, data, tone, lw=4.0, top=.25):
    """Ramkadagi rasm: q — to'rt burchagi, tone — ustiga yengil tushadigan kecha rangi."""
    x, y = min(a for a, _ in q), min(b for _, b in q)
    w, h = max(a for a, _ in q) - x, max(b for _, b in q) - y
    p.poly([(a + lw * 1.3, b + lw * 1.3) for a, b in q], INK, a=0.5)
    p.poly(q, INK, INK, lw * 2.1)
    p.save()
    p.clip(q)
    p.jpeg(data, x, y, w, h, top)
    p.rect(x, y, w, h, tone, a=0.1)
    halftone(p, x, y + h * .6, w, h * .4, INK, 0.34, True, 6)
    p.restore()
    p.poly(q, None, "#ffffff", lw * 1.15)


def medal(p, x, y, k, data, ring):
    """Dumaloq ramkadagi rasm: (x, y) — markazi, k — radiusi."""
    p.oval(x, y, k, fill=INK, line=INK, lw=k * .42)
    p.save()
    p.clip(oval=(x, y, k, k))
    p.jpeg(data, x - k, y - k, 2 * k, 2 * k)
    p.restore()
    p.oval(x, y, k, line=ring, lw=k * .2)


HAIR_TOP = [  # old sochning uchlari (yuz markazidan, birlik — yuzning yarim eni)
    [(-1.2, .25), (-1.35, -.6), (-.9, -1.5), (0, -1.85), (.9, -1.5), (1.35, -.6), (1.2, .25), (.95, -.35), (.72, .02), (.45, -.5), (.12, -.02), (-.2, -.5), (-.5, .03), (-.72, -.42), (-.95, -.2)],
    [(-1.15, .1), (-1.5, -.5), (-1.25, -.9), (-1.55, -1.5), (-.9, -1.45), (-.75, -2.1), (-.2, -1.65), (.2, -2.25), (.5, -1.65), (1.05, -2.0), (1.0, -1.4), (1.6, -1.35), (1.25, -.75), (1.5, -.35), (1.12, .1), (.85, -.45), (.4, -.2), (.1, -.6), (-.35, -.18), (-.7, -.6)],
    [(-1.2, 1.3), (-1.42, .2), (-1.3, -.9), (-.7, -1.6), (0, -1.75), (.7, -1.6), (1.3, -.9), (1.42, .2), (1.2, 1.3), (.98, .4), (.92, -.45), (.3, -.8), (.02, -.95), (-.3, -.75), (-.92, -.4), (-.98, .4)],
    [(-1.08, -.1), (-1.16, -.75), (-.8, -1.35), (0, -1.55), (.8, -1.35), (1.16, -.75), (1.08, -.1), (.92, -.62), (.4, -.82), (-.4, -.82), (-.92, -.62)],
    [(-1.12, .1), (-1.25, -.7), (-1.0, -1.3), (-.35, -1.6), (.55, -1.95), (1.35, -1.75), (1.62, -1.1), (1.2, -.75), (1.15, .1), (.95, -.55), (.3, -.68), (-.45, -.55), (-.95, -.45)],
    [(-1.25, .7), (-1.4, -.4), (-1.1, -1.25), (-.4, -1.7), (.5, -1.7), (1.15, -1.2), (1.38, -.4), (1.2, .6), (1.0, -.1), (.9, .3), (.35, -.15), (-.15, .42), (-.55, -.1), (-.78, .3), (-1.0, .1)],
    [(-1.05, .05), (-1.2, -.6), (-.95, -1.15), (-.42, -1.38), (-.3, -2.05), (.05, -2.4), (.38, -2.05), (.42, -1.38), (.95, -1.15), (1.2, -.6), (1.05, .05), (.88, -.6), (.4, -.78), (-.4, -.78), (-.88, -.6)],
]


def face(p, x, y, u, L, mode="calm", flip=1, light="#ffffff"):
    """Yelkagacha portret. (x, y) — yuz markazi, u — yuzning yarim eni. mode: calm | rage | grin | hurt | mask | cold. Sardor rasm yuborgan bo'lsa, boshi o'rnida shu rasm."""
    pic = shot(p, L)
    p.save()
    p.move(x, y, u * flip, u)
    lw, skin, hair, coat = 0.075, L["skin"], L["hair"], L["coat"]
    dark = mix(skin, "#7a2f3a", 0.36)
    if L["cut"] in (2, 5) and not pic:
        p.blob([(-1.2, -.6), (-1.55, .6), (-1.45, 1.9), (-.6, 2.1), (.6, 2.1), (1.45, 1.9), (1.55, .6), (1.2, -.6)], mix(hair, "#000000", 0.3), INK, lw)
    # yelka, palto
    p.poly([(-2.9, 4.6), (-2.65, 2.75), (-1.9, 2.1), (-.62, 1.65), (.62, 1.65), (1.9, 2.1), (2.65, 2.75), (2.9, 4.6)], coat, INK, lw * 1.4)
    p.poly([(.62, 1.65), (1.9, 2.1), (2.65, 2.75), (2.9, 4.6), (1.2, 4.6)], mix(coat, "#000000", 0.38))
    p.poly([(-.5, 1.0), (-.56, 1.95), (0, 2.75), (.56, 1.95), (.5, 1.0)], dark, INK, lw)
    p.poly([(-.62, 1.5), (-1.05, 1.85), (-.55, 3.3), (0, 2.6)], mix(coat, "#ffffff", 0.18), INK, lw)
    p.poly([(.62, 1.5), (1.05, 1.85), (.55, 3.3), (0, 2.6)], mix(coat, "#000000", 0.2), INK, lw)
    p.rays([(0, 2.7, 0, 4.6)], INK, lw)
    p.dots([(-.22, 3.4, .09), (-.22, 4.1, .09)], "#ffd97a")
    if pic:
        p.restore()
        medal(p, x, y - u * .05, u * 1.6, pic, "#ffffff")
        return
    # quloq va yuz
    for s in (-1, 1):
        p.oval(s * 1.02, .22, .2, .32, skin if s < 0 else dark, INK, lw)
    chin = [(-1.0, -.7), (-1.0, .35), (-.78, .95), (-.28, 1.42), (0, 1.5), (.28, 1.42), (.78, .95), (1.0, .35), (1.0, -.7), (0, -1.3)]
    p.poly(chin, skin, INK, lw)
    p.save()
    p.clip(chin)
    p.poly([(.18, -1.4), (.42, -.2), (.3, .55), (.62, .95), (.1, 1.6), (1.3, 1.6), (1.3, -1.4)], dark, a=0.75)
    p.poly([(-1.1, -1.4), (1.1, -1.4), (1.1, -.4), (-1.1, -.28)], dark, a=0.6)
    p.restore()
    # ko'z, qosh
    tilt = {"rage": .2, "grin": .1, "cold": .06, "mask": .12}.get(mode, .02)
    for s in (-1, 1):
        cx, oy = s * .46, .16
        if mode == "hurt" and s > 0 or L["mark"] == "eye" and s < 0:
            if mode == "hurt" and s > 0:
                p.rays([(cx - .24, oy, cx + .24, oy + .05)], INK, .1)
            continue
        inn, out = (cx - s * .27, oy + tilt * .7), (cx + s * .29, oy - .07 - tilt * .4)
        eye = [inn, (cx - s * .05, oy - .16 + tilt * .4), (cx + s * .18, oy - .18), out, (cx + s * .1, oy + .13), (cx - s * .12, oy + .15)]
        p.poly(eye, "#ffffff")
        p.save()
        p.clip(eye)
        p.oval(cx + .02, oy, .135, .19, L["eye"])
        p.oval(cx + .02, oy, .06, .09, INK)
        p.oval(cx - .04, oy - .06, .045, .05, "#ffffff")
        p.restore()
        p.poly([inn, (cx - s * .05, oy - .17 + tilt * .4), (cx + s * .18, oy - .19), out], None, INK, .1, close=False)
        lift = -.36 - (.1 if mode == "hurt" else 0)
        p.poly([(cx - s * .3, oy + lift + tilt * 1.1), (cx + s * .1, oy + lift - .1), (cx + s * .38, oy + lift + .02 - tilt * .3), (cx + s * .1, oy + lift + .03), (cx - s * .28, oy + lift + .12 + tilt * 1.1)], mix(hair, "#000000", 0.45), INK, .03)
    p.poly([(.04, .3), (.12, .62), (-.03, .66)], None, INK, .06, close=False)
    if mode == "rage":
        p.poly([(-.36, .88), (.36, .86), (.28, 1.16), (-.28, 1.16)], "#5a0a12", INK, .06)
        p.poly([(-.31, .9), (.31, .88), (.29, .98), (-.29, .99)], "#ffffff")
    elif mode == "grin":
        p.poly([(-.3, .92), (.1, 1.0), (.42, .8)], None, INK, .08, close=False)
        p.poly([(-.12, .95), (.1, 1.0), (.33, .88), (.2, 1.06), (.02, 1.08)], "#ffffff", INK, .04)
    elif mode == "hurt":
        p.poly([(-.26, 1.04), (-.05, .96), (.2, 1.0), (.3, 1.06)], None, INK, .08, close=False)
        p.poly([(.3, 1.05), (.36, 1.35), (.28, 1.4), (.24, 1.1)], "#c1121f")
        p.poly([(-.6, .55), (-.4, .62), (-.45, .7), (-.62, .66)], "#c1121f", a=0.8)
    elif mode != "mask":
        p.poly([(-.24, .97), (.05, .98), (.26, .94)], None, INK, .075, close=False)
    # belgisi
    if mode == "mask":
        p.poly([(-1.02, .32), (0, .5), (1.02, .32), (.8, 1.0), (.3, 1.48), (0, 1.56), (-.3, 1.48), (-.8, 1.0)], "#1c1a26", INK, lw)
        p.rays([(-.8, .62, -.3, .72), (.8, .62, .3, .72), (0, .55, 0, 1.4)], "#4a4760", .05)
    m = L["mark"]
    if m == "scar" and mode != "mask":
        p.rays([(-.78, .4, -.38, .98), (-.74, .7, -.55, .58), (-.6, .88, -.42, .76)], "#a3202c", .065)
    elif m == "tape" and mode != "mask":
        p.poly([(-.32, .42), (.34, .34), (.36, .52), (-.3, .6)], "#fff7e6", INK, .04)
    elif m == "ring":
        p.oval(-1.08, .62, .09, .13, None, "#ffd23f", .06)
    elif m == "eye":
        p.poly([(-.88, -.1), (-.12, -.02), (-.2, .4), (-.76, .42)], INK)
        p.rays([(-1.0, -.35, -.5, .1), (-.3, .05, .6, -.75)], INK, .08)
    elif m == "star" and mode != "mask":
        p.poly([(-.62 + math.cos(math.pi * i / 5 - 1.57) * (.17 if i % 2 == 0 else .07), .72 + math.sin(math.pi * i / 5 - 1.57) * (.17 if i % 2 == 0 else .07)) for i in range(10)], INK)
    # soch
    top = HAIR_TOP[L["cut"]]
    p.poly(top, hair, INK, lw * 1.25)
    p.save()
    p.clip(top)
    p.poly([(.2, -2.6), (.5, -.9), (.75, .3), (2, 1.5), (2, -2.6)], mix(hair, "#000000", 0.4), a=0.8)
    p.poly([(-.95, -1.0), (-.5, -1.35), (-.2, -1.38), (-.6, -1.05), (-.9, -.7)], mix(hair, "#ffffff", 0.6), a=0.85)
    p.restore()
    if m == "band":
        p.poly([(-1.1, -.62), (0, -.78), (1.1, -.62), (1.1, -.32), (0, -.48), (-1.1, -.32)], "#f8f4e6", INK, .06)
        p.oval(0, -.62, .14, fill=RED)
    if m == "glass":          # ko'zoynak yaltirashi
        for s in (-1, 1):
            p.oval(s * .46, .17, .36, .28, "#dff6ff", INK, .08)
            p.poly([(s * .46 - .2, .33), (s * .46 + .02, -.03), (s * .46 + .16, -.01), (s * .46 - .08, .38)], "#ffffff")
        p.rays([(-.1, .13, .1, .13), (-.82, .1, -1.05, .05), (.82, .1, 1.05, .05)], INK, .08)
    p.restore()


POSES = {   # (tanasi og'ishi, chap qo'l 2 nuqta, o'ng qo'l 2 nuqta, chap oyoq 2 nuqta, o'ng oyoq 2 nuqta)
    "stand": (0, [(-.55, -1.15), (-.5, -.5)], [(.55, -1.15), (.5, -.5)], [(-.25, .75), (-.32, 1.6)], [(.25, .75), (.32, 1.6)]),
    "arms": (0, [(-.7, -1.15), (.15, -1.05)], [(.7, -1.15), (-.15, -.95)], [(-.3, .75), (-.42, 1.6)], [(.3, .75), (.42, 1.6)]),
    "punch": (.35, [(-.35, -1.0), (-.05, -1.45)], [(.95, -1.6), (1.65, -1.65)], [(-.55, .7), (-1.15, 1.55)], [(.6, .55), (.62, 1.6)]),
    "guard": (-.12, [(.35, -1.05), (.5, -1.75)], [(.65, -1.1), (.75, -1.7)], [(-.5, .65), (-.85, 1.6)], [(.45, .65), (.55, 1.6)]),
    "run": (.42, [(-.35, -.8), (-.75, -1.15)], [(.8, -1.0), (1.1, -1.5)], [(-.55, .5), (-1.3, .75)], [(.75, .35), (.6, 1.3)]),
    "kick": (-.35, [(-.8, -1.35), (-1.0, -.75)], [(.35, -1.05), (.55, -1.6)], [(-.15, .75), (-.25, 1.6)], [(.85, -.1), (1.75, -.45)]),
    "bat": (.12, [(-.2, -1.75), (.1, -2.2)], [(.6, -1.75), (.2, -2.25)], [(-.45, .7), (-.75, 1.6)], [(.45, .65), (.7, 1.6)]),
    "cheer": (0, [(-.7, -1.85), (-.75, -2.55)], [(.7, -1.85), (.75, -2.55)], [(-.28, .75), (-.4, 1.6)], [(.28, .75), (.4, 1.6)]),
    "hit": (-.55, [(-.6, -1.5), (-.95, -2.0)], [(.4, -1.5), (.65, -2.05)], [(-.05, .7), (.25, 1.55)], [(.6, .45), (1.1, 1.1)]),
}


def man(p, x, y, u, pose="stand", color=INK, rim=None, flip=1, coat=None, hair=0, bat=False, back=False, pic=None):
    """Jangchi silueti: (x, y) — oyog'i tagidagi yer, u — taxminan kallaning ikki barobari. rim — chetiga tushgan yorug'lik, pic — boshi o'rnidagi rasm."""
    lean, la, ra, ll, rl = POSES[pose]
    p.save()
    p.move(x, y - 1.6 * u, u * flip, u)
    neck, hd = (lean, -1.55), (lean * 1.18, -2.02)
    for dx, c, k in ([(-.07, rim, 1.06)] if rim else []) + [(0, color, 1)]:
        g = lambda pts: [(a + dx, b) for a, b in pts]
        p.poly(g([(-.05, .05), ll[0], ll[1]]), None, c, .4 * k, close=False)
        p.poly(g([(.05, .05), rl[0], rl[1]]), None, c, .4 * k, close=False)
        for f in (ll, rl):
            p.poly(g([f[1], (f[1][0] + .22, f[1][1] + .02)]), None, c, .24 * k, close=False)
        p.poly(g([(-.34 + lean, -1.4), (.36 + lean, -1.4), (.27, .12), (-.27, .12)]), c, c, .22 * k)
        if coat:
            side = -1 if lean >= 0 else 1
            p.poly(g([(-.5 + lean, -1.5), (-.15 + lean, -1.62), (.15 + lean, -1.62), (.5 + lean, -1.5), (.42, -.3), (.5 + .45 * (side > 0), .82), (.12, .7), (.02, .1), (-.1, .72), (-.5 - .45 * (side < 0), .86), (-.42, -.3)]), c if dx else coat, None if dx else color, .06)
            if not dx:
                p.poly([(.08 + lean, -1.6), (.5 + lean, -1.5), (.42, -.3), (.5 + .45 * (side > 0), .82), (.12, .7), (.03, .1)], mix(coat, "#000000", .35))
                p.poly([(lean * .3 - .43, -.42), (.43, -.42)], None, color, .1, close=False)
                if back and not pic:
                    p.oval(lean * .7, -1.0, .2, fill="#ffffff", a=0.9)
                    p.poly([(lean * .7, -1.14), (lean * .7 + .12, -.9), (lean * .7 - .12, -.9)], coat)
        sh = [(-.32 + lean, -1.36), (.32 + lean, -1.36)]
        for q, arm in zip(sh, (la, ra)):
            p.poly(g([q, *arm]), None, c if dx or not coat else mix(coat, "#000000", .28), .3 * k, close=False)
            p.oval(arm[1][0] + dx, arm[1][1], .15 * k, fill=c)
        p.poly(g([neck, hd]), None, c, .22 * k, close=False)
        if not pic:
            p.oval(hd[0] + dx, hd[1], .27 * k, .32 * k, c)
        t = [[(-.33, .1), (-.42, -.25), (-.2, -.42), (-.1, -.62), (.08, -.45), (.28, -.55), (.36, -.2), (.3, .05)], [(-.34, .3), (-.38, -.25), (0, -.46), (.36, -.22), (.32, .1)],
             [(-.3, 0), (-.25, -.36), (.12, -.62), (.5, -.5), (.34, -.1)], [(-.42, .55), (-.38, -.2), (0, -.45), (.34, -.2), (.3, 0), (-.1, .1)]][hair % 4]
        if not pic:
            p.poly(g([(hd[0] + a, hd[1] + b) for a, b in t]), c)
        if bat:
            h0 = ra[1]
            p.poly(g([h0, (h0[0] + (.35 if pose == "bat" else .5), h0[1] - 1.15)]), None, c, .15 * k, close=False)
    p.restore()
    if pic:
        medal(p, x + u * flip * hd[0], y - 1.6 * u + u * (hd[1] - .22), u * .62, pic, rim or "#ffffff")


def fallen(p, x, y, u, color=INK, rim=None):
    """Yerda yotgan odam."""
    for dy, c in ([(-.09 * u, rim)] if rim else []) + [(0, color)]:
        p.poly([(x - u * 1.1, y + dy), (x, y - .12 * u + dy), (x + u * .9, y + dy), (x + u * 1.6, y - .02 * u + dy)], None, c, .4 * u, close=False)
        p.oval(x - u * 1.5, y - .05 * u + dy, .3 * u, .27 * u, c)
        p.poly([(x - u * .8, y + dy), (x - u * .3, y + .3 * u + dy)], None, c, .24 * u, close=False)


def bike(p, x, y, u, color=INK, tone=RED, rim="#ffffff", flip=1, beam=None, rider=True, hair=0, pic=None):
    """Motosikl va haydovchi: (x, y) — yer chizig'i o'rtasi, u — g'ildirak radiusi."""
    p.save()
    p.move(x, y, u * flip, u)
    if beam:
        p.poly([(2.35, -2.05), (9.5, -3.6), (9.5, -.2)], beam, a=0.22)
        p.poly([(2.35, -2.05), (7.5, -2.7), (7.5, -1.0)], beam, a=0.3)
    for wx in (-1.75, 1.95):
        p.oval(wx, -1, 1, fill=color)
        p.oval(wx, -1, .72, line=rim, lw=.07, a=0.6)
        p.oval(wx, -1, .42, line=rim, lw=.09)
        p.rays([(wx + math.cos(k) * .42, -1 + math.sin(k) * .42, wx + math.cos(k) * .72, -1 + math.sin(k) * .72) for k in (0, 1.05, 2.1, 3.15, 4.2, 5.25)], rim, .06, 0.6)
    p.poly([(1.95, -1), (1.45, -2.6), (1.1, -2.95)], None, color, .24, close=False)
    p.poly([(-1.75, -1), (-.3, -1.05), (.9, -1.2)], None, color, .34, close=False)
    p.blob([(-.75, -1.65), (.55, -1.75), (.8, -1.1), (.3, -.62), (-.6, -.65)], mix(color, "#8a8fa3", .35), color, .1)
    p.rays([(-.45, -1.35, .4, -1.4), (-.45, -1.15, .45, -1.18), (-.4, -.95, .4, -.96)], rim, .06, 0.6)
    p.poly([(-.3, -.7), (-1.4, -.55), (-3.0, -.95)], None, "#b9bfd0", .24, close=False)
    p.blob([(-.4, -2.05), (.3, -2.6), (1.15, -2.5), (1.3, -2.05), (.6, -1.75), (-.3, -1.8)], tone, color, .1)
    p.blob([(-2.7, -2.75), (-1.6, -2.2), (-.3, -2.1), (-.4, -1.85), (-1.9, -1.8), (-2.6, -2.2)], color)
    p.blob([(1.5, -2.65), (2.1, -2.6), (2.45, -2.1), (2.0, -1.75), (1.55, -1.9)], tone, color, .1)
    p.oval(2.3, -2.08, .22, .3, "#fffbe0", color, .06)
    if rider:
        for dx, c in ((-.1, rim), (0, color)):
            p.poly([(-.95 + dx, -2.35), (.35 + dx, -1.75), (.1 + dx, -.75)], None, c, .5, close=False)
            p.poly([(-1.0 + dx, -2.4), (-.25 + dx, -4.15)], None, c, .95, close=False)
            p.poly([(-.2 + dx, -3.95), (.65 + dx, -3.2), (1.15 + dx, -3.0)], None, c, .36, close=False)
            p.oval(.12 + dx, -4.95, .5, .56, c)
            p.poly([(.12 + a * 1.55 + dx, -4.95 + b * 1.55) for a, b in ([(-.33, .1), (-.55, -.1), (-.3, -.42), (.1, -.5), (.36, -.2), (.3, .05)], [(-.7, .2), (-.62, -.15), (-.2, -.44), (.36, -.22), (.32, .1)])[hair % 2]], c)
            p.blob([(-.75 + dx, -4.1), (-1.9 + dx, -3.5), (-2.6 + dx, -2.75), (-1.5 + dx, -2.6), (-.9 + dx, -2.5)], c)
    p.restore()
    if pic:
        medal(p, x + u * flip * .1, y - u * 5.2, u * 1.25, pic, rim)


def crowd(p, x, y, w, u, r, n, color=INK, rim=None, flip=1, poses=("stand", "arms", "run", "bat", "guard"), coats=None):
    """Bir saf odam, uzoqdagilari kichikroq."""
    spots = sorted((r.random(), r.random()) for _ in range(n))
    for q, s in sorted(spots, key=lambda t: t[1]):
        pose = r.choice(poses)
        man(p, x + w * q, y - (1 - s) * u * .8, u * (.75 + s * .3), pose, color, rim, flip, r.choice(coats) if coats else None, r.randrange(4), pose == "bat" or r.random() < .15)


# ------------------------------------------------------------------ sahnalar
# Har biri [(og'iz, pufak joyi)] ro'yxatini qaytaradi: nuqtalar, pufak joyi katak ulushida
def at(x, y, w, h, *pts):
    return [((x + w * a, y + h * b), (x + w * c, y + h * d)) for a, b, c, d in pts]


def ride(p, x, y, w, h, r, s):
    """Motosikllar kelyapti."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    town(p, x, y, w, h, r, m, 0.74, r.random() < .4)
    road(p, x, y, w, h, 0.74, m)
    dash(p, x, y + h * .72, w, h * .28, r, MOODS[m][4], 0.3)
    f, u = s.get("flip", 1), min(h * .085, w * .05)
    for i, (q, k) in enumerate(((.2, .72), (.62, .8), (.38, 1.12)) if w > h * .9 else ((.3, .7), (.52, 1.1))):
        bike(p, x + w * (q if f > 0 else 1 - q), y + h * (.84 + i * .055), u * k, INK, s["a"]["coat"], MOODS[m][4], f, MOODS[m][4], True, i, shot(p, s["a"]) if k > 1 else None)
    return at(x, y, w, h, (.45, .55, .5, .2))


def face_off(p, x, y, w, h, r, s):
    """Ikki saf yuzma-yuz."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    town(p, x, y, w, h, r, m, 0.7)
    road(p, x, y, w, h, 0.7, m, r.random() < .4)
    u, l = h * .105, MOODS[m][4]
    n1, n2 = s.get("n", (4, 4))
    crowd(p, x + w * .02, y + h * .93, w * .3, u, r, n1, INK, l, 1)
    crowd(p, x + w * .68, y + h * .93, w * .3, u, r, n2, INK, l, -1)
    man(p, x + w * .37, y + h * .97, u * 1.25, "arms", INK, l, 1, s["a"]["coat"], s["a"]["cut"], pic=shot(p, s["a"]))
    man(p, x + w * .64, y + h * .97, u * 1.25, "guard", INK, l, -1, s["b"]["coat"], s["b"]["cut"], pic=shot(p, s["b"]))
    return at(x, y, w, h, (.38, .58, .27, .22), (.63, .58, .74, .4))


def brawl(p, x, y, w, h, r, s):
    """Jangning qizg'in payti."""
    m = s["mood"]
    p.fade(x, y, w, h, MOODS[m][1], MOODS[m][0], 40)
    cx, cy = x + w * r.uniform(.44, .56), y + h * .52
    speed(p, x, y, w, h, cx, cy, r, MOODS[m][4], 0.42)
    halftone(p, x, y + h * .5, w, h * .5, INK, 0.3)
    u = min(h * .118, w * .125)
    crowd(p, x, y + h * .84, w * .3, u * .72, r, 3, mix(INK, MOODS[m][0], .5), None, 1, ("run", "bat", "punch"))
    crowd(p, x + w * .7, y + h * .84, w * .3, u * .72, r, 3, mix(INK, MOODS[m][0], .5), None, -1, ("run", "bat", "guard"))
    a, b = r.choice((("punch", "hit"), ("kick", "hit"), ("punch", "guard"), ("bat", "guard"), ("kick", "guard")))
    man(p, cx - u * 1.15, y + h * .95, u * 1.35, a, INK, MOODS[m][4], 1, s["a"]["coat"], s["a"]["cut"], a == "bat", pic=shot(p, s["a"]))
    man(p, cx + u * 1.75, y + h * .95, u * 1.35, b, INK, MOODS[m][4], -1, s["b"]["coat"], s["b"]["cut"], pic=shot(p, s["b"]))
    k = (cx + u * .9, y + h * .42)
    p.poly([(k[0] + math.cos(math.pi * i / 8) * u * (.32 if i % 2 else .8), k[1] + math.sin(math.pi * i / 8) * u * (.32 if i % 2 else .8)) for i in range(16)], "#ffffff", INK, 1)
    return at(x, y, w, h, (.36, .42, .22, .16), (.68, .42, .8, .2))


def close(p, x, y, w, h, r, s):
    """Bitta yuz, katta planda."""
    m, L = s["mood"], s["a"]
    p.fade(x, y, w, h, mix(MOODS[m][1], "#ffffff", .1), MOODS[m][0], 40)
    f, thin = s.get("flip", 1), w < max(h * .95, 220)       # tor yoki yarim kenglikdagi katakda pufak yuzning yonida emas, tepasida
    cx = x + w * (.5 if thin else .66 if f > 0 else .34)
    if s.get("mode") in ("rage", "hurt"):
        speed(p, x, y, w, h, cx, y + h * .5, r, "#ffffff", 0.4, 38)
    else:
        halftone(p, x, y, w, h, MOODS[m][4], 0.28, False, 8)
    u = min(h * (.155 if thin and s.get("say") else .185), w * .2)
    if pic := shot(p, L):           # kadrga kirib kelgan rasm: gapirsa, pufakka joy qoladi
        k, t, c = (w * .41, y + h * (.24 if s.get("say") else .07), w * .03) if thin else (min(w * .29, h * .58), y - 6, h * .09 * f)
        frame(p, [(cx - k + c, t), (cx + k + c, t - (h * .03 if thin else 0)), (cx + k - c, y + h + 8), (cx - k - c, y + h + 8)], pic, MOODS[m][0])
    else:
        face(p, cx, y + h - u * (2.3 if thin else 2.75), u, L, s.get("mode", "calm"), f)
    far = (.5, .16) if thin else (.27, .36) if f > 0 else (.73, .36)
    return at(x, y, w, h, ((cx - x) / w - (.0 if thin else .13 * f), 1 - u * (3.6 if thin else 1.9) / h, *far))


def versus(p, x, y, w, h, r, s):
    """Ikki sardor: katak qiya bo'lingan."""
    a, b, k = s["a"], s["b"], w * .09
    if h > w * 1.02:            # baland katak: biri tepada, biri pastda
        return _versus_tall(p, x, y, w, h, r, s)
    for i, (L, side) in enumerate(((a, 1), (b, -1))):
        edge = [(x, y), (x + w / 2 + k, y), (x + w / 2 - k, y + h), (x, y + h)] if not i else [(x + w / 2 + k, y), (x + w, y), (x + w, y + h), (x + w / 2 - k, y + h)]
        p.save()
        p.clip(edge)
        base = mix(L["coat"], "#ffffff", .28) if L["coat"] != (a if i else b)["coat"] else mix(L["coat"], "#000000" if i else "#ffffff", .4)
        p.fade(x, y, w, h, base, mix(L["coat"], "#000000", .55), 40)
        halftone(p, x, y + h * .3, w, h * .7, INK, 0.25)
        u = min(h * .17, w * .105)
        if pic := shot(p, L):           # pufaklar tepada: rasm ulardan pastroqdan boshlanadi
            t, mid = h * (.24 if s.get("say") else .1), lambda d: x + w / 2 + k - 2 * k * d / h
            frame(p, [(x - 8, y + t + h * .03), (mid(t) - 7, y + t), (mid(h) - 7, y + h + 8), (x - 8, y + h + 8)] if not i else
                  [(mid(t) + 7, y + t), (x + w + 8, y + t + h * .03), (x + w + 8, y + h + 8), (mid(h) + 7, y + h + 8)], pic, L["coat"])
        else:
            face(p, x + w * (.24 if not i else .77), y + h - u * 2.7, u, L, s.get("modes", ("rage", "calm"))[i] if not L.get("mask") else "mask", side)
        p.restore()
    p.poly([(x + w / 2 + k, y), (x + w / 2 - k, y + h)], None, "#ffffff", 5, close=False)
    p.poly([(x + w / 2 + k, y), (x + w / 2 - k, y + h)], None, INK, 1.4, close=False)
    boom(p, x + w / 2, y + h * .5, min(24, h * .15), "VS", r, "#ffffff", RED, 0)
    return at(x, y, w, h, (.3, .6, .24, .16), (.7, .6, .76, .16))


def _versus_tall(p, x, y, w, h, r, s):
    a, b, l1, l2, u = s["a"], s["b"], y + h * .58, y + h * .44, min(w * .155, h * .11)
    for i, (L, side) in enumerate(((a, 1), (b, -1))):
        p.save()
        p.clip([(x, y), (x + w, y), (x + w, l2), (x, l1)] if not i else [(x, l1), (x + w, l2), (x + w, y + h), (x, y + h)])
        c = L["coat"] if not i or L["coat"] != a["coat"] else mix(L["coat"], "#000000", .5)
        p.fade(x, y + h * .4 * i, w, h * .6, mix(c, "#ffffff", .35), mix(c, "#000000", .5), 40)
        speed(p, x, y, w, h, x + w * (.3 if not i else .7), y + h * (.3 if not i else .78), r, "#ffffff", .22, 34)
        halftone(p, x, y + h * .4 * i, w, h * .6, INK, .22)
        if pic := shot(p, L):
            frame(p, [(x - 8, y - 8), (x + w * .63, y - 8), (x + w * .5, l1 + 8), (x - 8, l1 + 8)] if not i else [(x + w * .5, l2 - 8), (x + w + 8, l2 - 8), (x + w + 8, y + h + 8), (x + w * .37, y + h + 8)], pic, L["coat"], top=.25 if not i else 0)
        else:
            face(p, x + w * (.3 if not i else .69), y + h * (.31 if not i else .76), u, L, "mask" if L.get("mask") else s.get("modes", ("rage", "calm"))[i], side)
        p.restore()
    p.poly([(x, l1), (x + w, l2)], None, "#ffffff", 6, close=False)
    p.poly([(x, l1), (x + w, l2)], None, INK, 1.6, close=False)
    boom(p, x + w * .5, y + h * .51, 25, "VS", r, "#ffffff", RED, 0)
    return at(x, y, w, h, (.42, .36, .72, .13), (.55, .8, .27, .67))


def glory(p, x, y, w, h, r, s):
    """G'alaba: sardor saf oldida."""
    m = s["mood"]
    p.fade(x, y, w, h, MOODS[m][1], mix(MOODS[m][4], MOODS[m][1], .3), 40)
    cx = x + w * .5
    for i in range(0, 18, 2):
        t = math.tau * i / 18
        p.poly([(cx, y + h * .55), (cx + math.cos(t) * w * 2, y + h * .55 + math.sin(t) * w * 2), (cx + math.cos(t + .17) * w * 2, y + h * .55 + math.sin(t + .17) * w * 2)], "#ffffff", a=0.22)
    town(p, x, y + h * .12, w, h, r, m, 0.68)
    u = h * .11
    crowd(p, x + w * .03, y + h * .96, w * .94, u * .95, r, 7, INK, None, 1, ("cheer", "cheer", "stand", "arms"))
    man(p, cx, y + h * .99, u * 1.65, r.choice(("arms", "cheer", "stand")), INK, "#ffffff", 1, s["a"]["coat"], s["a"]["cut"], back=True, pic=shot(p, s["a"]))
    return at(x, y, w, h, (.5, .5, .3, .18))


def ruin(p, x, y, w, h, r, s):
    """Mag'lubiyat: yomg'ir ostida yiqilganlar."""
    m = "storm"
    sky(p, x, y, w, h, r, m)
    town(p, x, y, w, h, r, m, 0.66)
    road(p, x, y, w, h, 0.66, m)
    u = h * .1
    for i in range(3):
        fallen(p, x + w * (.2 + .3 * i + r.uniform(-.05, .05)), y + h * (.8 + .07 * (i % 2)), u * .8, INK, MOODS[m][4])
    man(p, x + w * .5, y + h * .97, u * 1.35, "stand", INK, MOODS[m][4], 1, s["a"]["coat"], s["a"]["cut"], pic=shot(p, s["a"]))
    rain(p, x, y, w, h, r)
    return at(x, y, w, h, (.5, .56, .3, .2))


def roof(p, x, y, w, h, r, s):
    """Tomda yolg'iz qomat, pastda shahar."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    town(p, x, y, w, h, r, m, 0.84, True)
    f = s.get("flip", 1)
    e = [(0, 1), (0, .74), (.46, .74), (.46, .78), (.5, .78), (.5, 1)]
    p.poly([(x + w * (a if f > 0 else 1 - a), y + h * b) for a, b in e], INK)
    man(p, x + w * (.3 if f > 0 else .7), y + h * .745, h * .115, "stand", INK, MOODS[m][4], f, s["a"]["coat"], s["a"]["cut"], back=True, pic=shot(p, s["a"]))
    return at(x, y, w, h, (.33 if f > 0 else .67, .34, .66 if f > 0 else .34, .2))


def alley(p, x, y, w, h, r, s):
    """Neon yozuvli tor ko'cha."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    town(p, x + w * .25, y, w * .5, h, r, m, 0.72)
    d = MOODS[m][3]
    p.rect(x, y + h * .72, w, h * .28, mix(d, "#000000", .2))
    p.poly([(x + w * .3, y + h), (x + w * .46, y + h * .72), (x + w * .54, y + h * .72), (x + w * .7, y + h)], MOODS[m][4], a=0.16)
    for f in (0, 1):
        q = lambda a: x + w * (a if not f else 1 - a)
        p.poly([(q(-.02), y), (q(.3), y + h * .12), (q(.36), y + h * .74), (q(-.02), y + h)], d)
        for i in range(2):
            c = r.choice(("#ff4d8d", "#5ef0ff", "#ffd23f", "#8dff6a", "#ff7b39"))
            sw = w * r.uniform(.055, .08)
            sign(p, q(.08 + .13 * i) - (sw if f else 0), y + h * r.uniform(.16, .26), sw, h * r.uniform(.24, .36), r, c)
    for i in range(s.get("k", 1)):
        man(p, x + w * (.5 + (0, .1, -.1, .19, -.19)[i % 5]), y + h * (.95 - .03 * i), h * .12 * (1 - .1 * i), "stand" if i else r.choice(("stand", "arms")), INK, MOODS[m][4], 1, s["a"]["coat"] if not i else None, s["a"]["cut"] + i, pic=None if i else shot(p, s["a"]))
    return at(x, y, w, h, (.5, .5, .5, .17))


def throne(p, x, y, w, h, r, s):
    """Shibuya chorrahasi va Tokio Doni."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    town(p, x, y, w, h, r, m, 0.64, True)
    road(p, x, y, w, h, 0.64, m, True)
    cx, u = x + w / 2, h * .125
    crowd(p, x + w * .0, y + h * .8, w * .3, u * .62, r, 4, mix(INK, MOODS[m][0], .3), None, 1, ("stand", "arms"))
    crowd(p, x + w * .7, y + h * .8, w * .3, u * .62, r, 4, mix(INK, MOODS[m][0], .3), None, -1, ("stand", "arms"))
    p.poly([(cx, y - 4), (cx - u * 2.1, y + h * .99), (cx + u * 2.1, y + h * .99)], MOODS[m][4], a=0.25)
    pic = shot(p, s["a"])
    man(p, cx, y + h * .97, u * 1.4, "arms", INK, MOODS[m][4], 1, s["a"]["coat"], s["a"]["cut"], pic=pic)
    ky, k = y + h * .97 - u * 1.4 * (4.36 if pic else 4.32), u * (.62 if pic else .36)
    p.poly([(cx - k, ky), (cx - k * 1.25, ky - k * 1.2), (cx - k * .5, ky - k * .6), (cx, ky - k * 1.5), (cx + k * .5, ky - k * .6), (cx + k * 1.25, ky - k * 1.2), (cx + k, ky)], YELLOW, INK, 1.2)
    return at(x, y, w, h, (.46, .5, .24, .14))


def sirens(p, x, y, w, h, r, s):
    """Politsiya."""
    sky(p, x, y, w, h, r, "night")
    town(p, x, y, w, h, r, "night", 0.7)
    cx, g, u = x + w * .6, y + h * .9, min(h * .1, w * .07)
    for sx, c in ((-1, "#ff2b3d"), (1, "#2b7bff")):
        for q in (.9, 1.7, 2.8):
            p.oval(cx + sx * u * .5, g - u * 3.1, u * q * 1.7, u * q * 1.3, fill=c, a=0.16)
    p.poly([(cx - u * 3.6, g), (cx - u * 3.6, g - u * 1.4), (cx - u * 2.2, g - u * 1.6), (cx - u * 1.3, g - u * 2.7), (cx + u * 1.3, g - u * 2.7), (cx + u * 2.2, g - u * 1.6), (cx + u * 3.6, g - u * 1.4), (cx + u * 3.6, g)], "#eef1f8", INK, 1.6)
    p.rect(cx - u * 3.6, g - u * .75, u * 7.2, u * .75, INK)
    p.poly([(cx - u * 1.8, g - u * 1.6), (cx - u * 1.1, g - u * 2.4), (cx + u * 1.1, g - u * 2.4), (cx + u * 1.8, g - u * 1.6)], "#27405e")
    p.rect(cx - u * .9, g - u * 3.05, u * .9, u * .38, "#ff2b3d", INK, 1)
    p.rect(cx, g - u * 3.05, u * .9, u * .38, "#2b7bff", INK, 1)
    for d in (-2.7, 2.7):
        p.oval(cx + u * d, g - u * 1.05, u * .36, fill="#fffbe0", line=INK, lw=1)
        p.oval(cx + u * d, g, u * .62, fill=INK)
    for i in range(3):
        man(p, x + w * (.06 + .09 * i), y + h * .97, h * .085, "run", INK, "#6fa8ff", -1, None, i)
    return at(x, y, w, h, (.6, .6, .4, .2))


def army(p, x, y, w, h, r, s):
    """Chegaradagi qo'shin: ufqda yuzlab fara."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    l, g = MOODS[m][4], y + h * .6
    p.rect(x, g, w, h * .4 + 1, mix(MOODS[m][3], "#000000", .2))
    p.poly([(x + w * .42, g), (x + w * .58, g), (x + w * 1.1, y + h), (x - w * .1, y + h)], mix(MOODS[m][3], "#ffffff", .1))
    for sx in (.2, .8):
        p.rays([(x + w * sx, g + h * .04, x + w * sx, g - h * .4)], MOODS[m][3], 5)
        p.rays([(x + w * sx, g - h * .38, x + w * (sx + k), g) for k in (-.2, -.13, -.06, .06, .13, .2)], MOODS[m][3], 1)
    spots = []
    for i in range(70):
        t = r.random() ** 1.6
        spots.append((x + w * .5 + (r.random() - .5) * w * (.17 + t * .95), g + h * .015 + t * h * .23, .9 + t * 3.1))
    p.dots([(a, b, c * 2.4) for a, b, c in spots], l, 0.14)
    crowd(p, x + w * .06, y + h * .84, w * .88, h * .06, r, 13, INK, l, 1, ("stand", "arms", "bat"))
    p.dots(spots[::2], "#fffef2", 0.95)
    man(p, x + w * .5, y + h * .98, h * .125, "arms", INK, l, 1, s["a"]["coat"], s["a"]["cut"], pic=shot(p, s["a"]))
    return at(x, y, w, h, (.5, .56, .5, .18))


def shade(p, x, y, w, h, r, s):
    """Soyadagi odam: bitta chiroq, yaltiragan ko'zoynak."""
    p.rect(x, y, w, h, "#07060d")
    cx = x + w * (.5 if w < h * .95 else .64)
    p.poly([(cx - w * .04, y - 2), (cx + w * .04, y - 2), (cx + w * .36, y + h), (cx - w * .36, y + h)], "#7f8cff", a=0.16)
    p.poly([(cx - w * .02, y - 2), (cx + w * .02, y - 2), (cx + w * .22, y + h), (cx - w * .22, y + h)], "#aab4ff", a=0.16)
    halftone(p, x, y, w, h, "#5b4bff", 0.22, True, 9)
    u = min(h * .185, w * .2)
    face(p, cx, y + h - u * 2.75, u, KISAKI, "cold", 1)
    p.poly([(cx - u * 3, y + h), (cx - u * 3, y + h * .3), (cx - u * .4, y + h * .3), (cx - u * .6, y + h)], "#07060d", a=0.45)
    return at(x, y, w, h, ((cx - x) / w - .1, 1 - u * 1.9 / h, *((.5, .16) if w < h * .95 else (.26, .36))))


KISAKI = {"coat": "#1b1b2a", "hair": "#d9ae61", "skin": "#e0ac7e", "cut": 3, "mark": "glass", "eye": "#3a2418", "kind": 0}


def gate(p, x, y, w, h, r, s):
    """Yangi to'da: chiroq ostida to'rt yigit va bitta motor."""
    m = s["mood"]
    sky(p, x, y, w, h, r, m)
    town(p, x, y, w, h, r, m, 0.74)
    lx, g = x + w * .5, y + h * .93
    p.poly([(lx, y + h * .2), (lx - w * .3, g), (lx + w * .3, g)], MOODS[m][4], a=0.3)
    p.rays([(lx, g, lx, y + h * .2), (lx, y + h * .2, lx + w * .05, y + h * .19)], INK, 3)
    bike(p, x + w * .2, g + h * .02, h * .06, INK, s["a"]["coat"], MOODS[m][4], 1, None, False)
    for i in range(4):
        man(p, x + w * (.42 + .13 * i), g + h * .02 * (i % 2), h * (.115 if i == 1 else .1), ("arms", "stand", "arms", "stand")[i], INK, MOODS[m][4], 1, s["a"]["coat"] if i == 1 else None, s["a"]["cut"] + i, pic=shot(p, s["a"]) if i == 1 else None)
    return at(x, y, w, h, (.55, .5, .4, .17))


def photo(p, x, y, w, h, r, s):
    """Admin qo'ygan personaj rasmi (bo'lmasa — chizilgan yuz)."""
    if s.get("jpeg") and p.jpeg(s["jpeg"], x, y, w, h):
        return at(x, y, w, h, (.5, .5, .5, .14))
    return close(p, x, y, w, h, r, s)


ARTS = {"ride": ride, "face_off": face_off, "brawl": brawl, "close": close, "versus": versus, "glory": glory, "ruin": ruin, "roof": roof, "alley": alley, "throne": throne,
        "sirens": sirens, "army": army, "shade": shade, "gate": gate, "photo": photo}


# ------------------------------------------------------------------ sahifalar
W, H, M = 360, 600, 13        # telefon ekraniga mos bo'y
BODY, TALK = 12.4, 10.2
FULL = W - 2 * M


def panel(p, x, y, w, h, s, r, cutl=0.0, cutr=0.0):
    """Bitta katak. cutl/cutr — chap va o'ng chetining qiyaligi (pastga qarab siljishi)."""
    q = [(x + cutl, y), (x + w + cutr, y), (x + w - cutr, y + h), (x - cutl, y + h)]
    p.save()
    p.clip(q)
    g = abs(cutl) + abs(cutr)
    slots = ARTS[s["art"]](p, x - g, y, w + 2 * g, h, r, {"mood": "night", "a": look("?"), "b": look("!")} | s)
    p.restore()
    p.poly(q, None, INK, 3)
    top = y + 6
    lx, lw = x + max(0, cutl) + 6, w - g - 12
    if s.get("cap"):
        cw = min(lw, max(width(s["cap"], "talk", TALK) + 16, 60))
        if s["art"] in LOW:
            note(p, lx, y + h - note_h(s["cap"], cw, TALK) - 7, cw, s["cap"], TALK)
        else:
            top += note(p, lx, top, cw, s["cap"], TALK) + 3
    if s.get("boom"):
        bx, by = {"brawl": (.5, .13), "ride": (.72, .3)}.get(s["art"], (.75, .25))
        boom(p, x + w * bx, max(top + 24, y + h * by), min(25, w * .1), s["boom"], r)
    side = s["art"] == "versus" and h <= w * 1.02           # yonma-yon ikki yuz: pufaklari ham yonma-yon
    for i, (who, line, shout) in enumerate(s.get("say", ())):
        mouth, spot = slots[min(who, len(slots) - 1)]
        mw = min(lw, w * .46 if side else 190 if w > 220 else w - 16, (w - 10) / 1.36 if shout else w)
        top = y + 6 if side else top
        _, bw, bh = bubble_size(line, mw, TALK)
        k = 1.36 if shout else 1
        bx = min(max(spot[0], x + bw * k / 2 + 5), x + w - bw * k / 2 - 5)
        by = max(spot[1], top + bh * k / 2 + 2)
        bubble(p, bx, by, mw, line, mouth, TALK, shout)
        top = by + bh * k / 2 + 2
    return top


LOW = {"brawl", "versus", "ruin", "glory", "close", "shade", "photo", "roof"}      # yozuvi pastda turadigan sahnalar


def strips(p, y, h, rows, r):
    """Kataklar qatorlari: rows = [(balandlik ulushi, [katak, ...])]."""
    gap, total = 7, sum(k for k, _ in rows)
    free = h - gap * (len(rows) - 1)
    for k, cells in rows:
        ph, n = free * k / total, len(cells)
        if n == 1:
            panel(p, M, y, FULL, ph, cells[0], r)
        else:
            cut, share = r.choice((-9, 9)), r.choice((.46, .5, .54))
            a = (FULL - gap) * share
            panel(p, M, y, a, ph, cells[0], r, 0, cut)
            panel(p, M + a + gap, y, FULL - gap - a, ph, cells[1], r, cut, 0)
        y += ph + gap


class Book:
    def __init__(self, title):
        self.p, self.no, self.title = PDF(W, H, title), 0, title

    def leaf(self, bg=PAPER, number=True, right=""):
        self.p.page()
        self.no += 1
        self.p.rect(0, 0, W, H, bg)
        if number:
            dark = bg != PAPER
            self.p.text(W / 2, H - 6.5, str(self.no), "head", 11, "#8d879c" if dark else "#7c7263", "c")
            self.p.text(M, H - 6.5, right, "head", 8.5, "#6d677c" if dark else "#a4977f")
        return self.p

    def prose_h(self, parts, size=BODY) -> float:
        return sum(len(wrap(t, "body", size, FULL - 4)) * size * 1.36 + 6 for t in parts)

    def prose(self, y, parts, size=BODY, color=INK, drop=False) -> float:
        for i, t in enumerate(parts):
            if drop and not i and len(t) > 120 and t[0].isalpha():
                y = self._drop(y, t, size, color) + 6
            else:
                y = para(self.p, M + 2, y, FULL - 4, t, "ital" if t.startswith("— ") else "body", size, color, 1.36) + 6
        return y

    def _drop(self, y, t, size, color) -> float:
        """Birinchi harfi katta xatboshi."""
        big, t = t[0], t[1:]
        fw, lead = width(big, "head", size * 4.1) + 6, size * 1.36
        self.p.text(M + 2, y + lead * 2.74, big, "head", size * 4.1, RED)
        head, rest, words = [], [], t.split(" ")
        while words and len(head) < 3:
            ln = ""
            while words and width(f"{ln} {words[0]}".strip(), "body", size) <= FULL - 4 - fw:
                ln = f"{ln} {words.pop(0)}".strip() if ln else words.pop(0)
            if not ln:
                break
            head.append(ln)
        for i, ln in enumerate(head):
            self.p.text(M + 2 + fw, y + lead * (i + 1) - size * .36, ln, "body", size, color)
        return para(self.p, M + 2, y + lead * 3, FULL - 4, " ".join(words), "body", size, color, 1.36) if words else y + lead * 3

    # -------------------------------------------------------------- sahifa turlari
    def story(self, s, r, right=""):
        """Asosiy sahifa: sarlavha (bo'lsa), kataklar, ostida hikoya. Matn sig'masa, keyingi betga o'tadi."""
        parts, size = [t for t in s.get("prose", ()) if t], BODY
        p = self.leaf(right=right)
        y, low = M, H - 22
        if s.get("head"):
            y = self.title_bar(y, s["head"], s.get("sub"), s.get("tone", RED))
        # katta bosh harf birinchi uch satrni toraytiradi: matn bir satrga uzayishi mumkin
        tall = lambda z: self.prose_h(parts, z) + 4 + (z * 1.36 if s.get("drop") and len(parts[0]) > 120 else 0)
        need = tall(size) if parts else 0
        least = 165 * len(s["rows"]) - (25 if len(s["rows"]) > 1 else 0)
        rest = []
        if parts and len(s["rows"]) == 1 and need > low - y - least and tall(11.2) <= low - y - 125:         # ozgina sig'mayapti: bir satr uchun yangi bet ochilmaydi
            size, least = 11.2, 125
            need = tall(size)
        while need > low - y - least and len(parts) > 1:
            rest.insert(0, parts.pop())
            need = tall(size)
        if need > low - y - least and parts:
            size = 11.2
            need = tall(size)
        strips(p, y, low - y - need - (6 if parts else 0), s["rows"], r)
        if parts:
            self.prose(low - need + 2, parts, size, drop=s.get("drop", False))
        if rest:
            self.text(rest, r, right, s.get("more"))

    def title_bar(self, y, head, sub, tone) -> float:
        p, size = self.p, fit(head, "head", 23, FULL - 20)
        h = size * 1.12 + 10
        p.poly([(M - 4, y + 3), (W - M + 1, y), (W - M - 5, y + h), (M + 2, y + h + 2)], INK)
        p.poly([(M - 6, y), (W - M - 3, y - 2), (W - M - 9, y + h - 4), (M, y + h - 1)], tone)
        p.text(M + 7, y + size * .98 + 2, head, "head", size, "#ffffff")
        y += h + 5
        if sub:
            p.text(M + 3, y + 9, sub, "talk", fit(sub, "talk", 9.4, FULL - 6), "#6b5d49")
            y += 16
        return y

    def full(self, cell, r, right=""):
        """Bir butun betlik rasm."""
        self.leaf(right=right)
        panel(self.p, M, M, FULL, H - M - 24, cell, r)

    def text(self, parts, r, right="", cell=None, head=None):
        """Faqat matnli betlar; oxirida bo'sh joy qolsa, rasm bilan to'ladi."""
        parts = list(parts)
        while parts:
            self.leaf(right=right)
            y, low = M + 4, H - 24
            if head:
                y, head = self.title_bar(M, head, None, "#3d405b") + 6, None
            while parts:
                need = self.prose_h(parts[:1])
                if y + need > low:
                    if y > M + 60 or need < low - y:
                        break
                    words = parts[0].split(" ")         # bir betdan uzun xatboshi: gap o'rtasidan bo'linadi
                    k = len(words)
                    while self.prose_h([" ".join(words[:k])]) > low - y:
                        k -= 5
                    parts[0:1] = [" ".join(words[:k]), " ".join(words[k:])]
                y = self.prose(y, [parts.pop(0)])
            if low - y > 130 and cell:
                strips(self.p, y + 4, low - y - 4, [(1, [cell])], r)
            elif low - y > 40:
                self.divider(y + (low - y) / 2)

    def divider(self, y):
        self.p.rays([(W / 2 - 60, y, W / 2 - 12, y), (W / 2 + 12, y, W / 2 + 60, y)], "#b7a88b", 1)
        self.p.poly([(W / 2, y - 6), (W / 2 + 6, y), (W / 2, y + 6), (W / 2 - 6, y)], RED)

    def splash(self, s, r, big, small="", over="", text="", right=""):
        """Butun betli rasm: bob muqovasi."""
        p = self.leaf(INK)
        ARTS[s["art"]](p, 0, 0, W, H * .63, r, {"mood": "night", "a": look("?"), "b": look("!")} | s)
        p.poly([(0, H * .62), (W, H * .55), (W, H), (0, H)], INK)
        p.poly([(0, H * .62), (W, H * .55), (W, H * .562), (0, H * .632)], RED)
        y = H * .665
        if over:
            p.text(M + 8, y, over, "head", 17, YELLOW, space=2)
        y += 9
        size = 42
        lines = wrap(big, "head", size, W - 2 * M - 16)
        while (len(lines) > 2 or any(width(x, "head", size) > W - 2 * M - 16 for x in lines)) and size > 18:
            size -= 2
            lines = wrap(big, "head", size, W - 2 * M - 16)
        for ln in lines:
            y += size * 1.02
            p.text(M + 8, y, ln, "head", size, "#ffffff")
        if small:
            y += 19
            p.text(M + 8, y, small, "talk", fit(small, "talk", 10.4, W - 2 * M - 16), "#a9a2bd")
        if text:
            para(p, M + 8, y + 9, W - 2 * M - 16, text, "ital", 12, "#e9e3f5", 1.36)
        return p
