"""📄 Kichkina PDF yozuvchi: shakllar, shaffoflik, kesish, TrueType shriftlar va JPEG rasmlar. Qo'shimcha kutubxona kerak emas.

Koordinatalar: chap yuqori burchak (0, 0), y pastga o'sadi, birlik — punkt (1/72 dyuym)."""
import math
import struct
import zlib
from functools import lru_cache
from pathlib import Path

FONTS = Path(__file__).parent / "fonts"
FACES = {"body": "Lora-Regular", "bold": "Lora-Bold", "ital": "Lora-Italic", "head": "BigShoulders-Bold", "talk": "BricolageGrotesque-Bold", "alt": "DejaVuSans-Bold"}
K = 0.5523          # aylana uchun Bezye koeffitsiyenti


def rgb(c) -> tuple:
    """'#rrggbb' yoki (r, g, b) 0–1 -> uchlik."""
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)) if isinstance(c, str) else c


def mix(a, b, k) -> tuple:
    return tuple(x + (y - x) * k for x, y in zip(rgb(a), rgb(b)))


def g(x) -> str:
    """Songa eng qisqa yozuv: PDF darajali (1e-05) sonni tushunmaydi."""
    return "%.4g" % round(x, 3)


class Font:
    def __init__(self, face):
        self.face, self.data = face, (FONTS / f"{FACES[face]}.ttf").read_bytes()
        d = self.data
        self.tab = {d[12 + i * 16:16 + i * 16].decode("latin1"): struct.unpack(">II", d[20 + i * 16:28 + i * 16]) for i in range(struct.unpack(">H", d[4:6])[0])}
        head, hhea = self.tab["head"][0], self.tab["hhea"][0]
        self.upm = struct.unpack(">H", d[head + 18:head + 20])[0]
        self.box = [round(x * 1000 / self.upm) for x in struct.unpack(">4h", d[head + 36:head + 44])]
        self.up, self.down = (round(x * 1000 / self.upm) for x in struct.unpack(">2h", d[hhea + 4:hhea + 8]))
        n, hm = struct.unpack(">H", d[hhea + 34:hhea + 36])[0], self.tab["hmtx"][0]
        count = struct.unpack(">H", d[self.tab["maxp"][0] + 4:self.tab["maxp"][0] + 6])[0]
        adv = [struct.unpack(">H", d[hm + i * 4:hm + i * 4 + 2])[0] * 1000 / self.upm for i in range(n)]
        self.adv = adv + [adv[-1]] * (count - n)
        self.cmap = self._cmap()

    def _cmap(self) -> dict:
        d, at = self.data, self.tab["cmap"][0]
        subs = [struct.unpack(">HHI", d[at + 4 + i * 8:at + 12 + i * 8]) for i in range(struct.unpack(">H", d[at + 2:at + 4])[0])]
        out = {}
        for p, e, off in subs:
            o = at + off
            if struct.unpack(">H", d[o:o + 2])[0] != 4 or p not in (0, 3):
                continue
            k = struct.unpack(">H", d[o + 6:o + 8])[0] // 2
            col = lambda i, t="H": struct.unpack(f">{k}{t}", d[o + 14 + i * k * 2 + (2 if i else 0):o + 14 + i * k * 2 + (2 if i else 0) + k * 2])
            ends, starts, deltas, ranges = col(0), col(1), col(2), col(3)
            base = o + 16 + 6 * k
            for i in range(k):
                for c in range(starts[i], min(ends[i], 0xFFFE) + 1):
                    if ranges[i]:
                        q = base + i * 2 + ranges[i] + (c - starts[i]) * 2
                        g = struct.unpack(">H", d[q:q + 2])[0]
                        g = (g + deltas[i]) & 0xFFFF if g else 0
                    else:
                        g = (c + deltas[i]) & 0xFFFF
                    if g:
                        out[c] = g
        return out


font = lru_cache(None)(Font)
APOS = str.maketrans({"ʻ": "'", "ʼ": "'", "‘": "'", "’": "'", "`": "'", "\u00a0": " ", "\u3164": " "})


@lru_cache(4096)
def runs(s, face) -> tuple:
    """Matnni shriftlarga bo'ladi: asosiy shriftda yo'q belgi zaxira shriftdan olinadi, u yerda ham yo'g'i tushib qoladi."""
    out = []
    for ch in s.translate(APOS):
        f = face if ord(ch) in font(face).cmap else "alt" if ord(ch) in font("alt").cmap else None
        if f:
            if out and out[-1][0] == f:
                out[-1][1].append(ch)
            else:
                out.append((f, [ch]))
    return tuple((f, "".join(t)) for f, t in out)


@lru_cache(8192)
def width(s, face, size) -> float:
    return sum(font(f).adv[font(f).cmap[ord(c)]] for f, t in runs(s, face) for c in t) * size / 1000


def clean(s) -> str:
    """Shriftlarda bor belgilargina qoladi (emoji va iyerogliflar chizilmaydi)."""
    return " ".join("".join(t for _, t in runs(s, "body")).split())


class PDF:
    def __init__(self, w=420, h=595, title=""):
        self.w, self.h, self.title = w, h, title
        self.pages, self.buf, self.used, self.alphas, self.images = [], None, {}, {}, []
        self.photos = {}            # sardorlarning o'zi yuborgan rasmlari: kalit → JPEG (comic.shot)

    # -------------------------------------------------------------- sahifa va holat
    def page(self):
        self._close()
        self.buf = [f"1 0 0 -1 0 {self.h} cm 1 j 1 J"]

    def _close(self):
        if self.buf is not None:
            self.pages.append(zlib.compress("\n".join(self.buf).encode("latin1"), 9))
        self.buf = None

    def op(self, s):
        self.buf.append(s)

    def save(self):
        self.op("q")

    def restore(self):
        self.op("Q")

    def move(self, x, y, sx=1.0, sy=None, turn=0.0):
        """Keyingi shakllar (x, y) atrofida, sx/sy barobar va turn gradusga burilib chiziladi. save() dan keyin chaqiriladi."""
        sy, a = sx if sy is None else sy, math.radians(turn)
        self.op(f"{math.cos(a) * sx:.4f} {math.sin(a) * sx:.4f} {-math.sin(a) * sy:.4f} {math.cos(a) * sy:.4f} {x:.2f} {y:.2f} cm")

    def alpha(self, a):
        self.op(f"/A{self.alphas.setdefault(round(a, 2), len(self.alphas))} gs")

    def _paint(self, path, fill, line, lw, a):
        if a < 1:
            self.save()
            self.alpha(a)
        if fill is not None:
            self.op("%.3f %.3f %.3f rg" % rgb(fill))
        if line is not None:
            self.op("%.3f %.3f %.3f RG %.3f w" % (*rgb(line), lw))
        self.op(path + (" B" if fill is not None and line is not None else " f" if fill is not None else " S"))
        if a < 1:
            self.restore()

    # -------------------------------------------------------------- shakllar
    @staticmethod
    def _poly(pts, close=True) -> str:
        return " ".join(f"{g(x)} {g(y)} {'l' if i else 'm'}" for i, (x, y) in enumerate(pts)) + (" h" if close else "")

    @staticmethod
    def _curve(p, close=True) -> str:
        """Nuqtalardan silliq o'tuvchi egri chiziq."""
        n = len(p)
        at = (lambda i: p[i % n]) if close else (lambda i: p[max(0, min(n - 1, i))])
        out = [f"{g(p[0][0])} {g(p[0][1])} m"]
        for i in range(n if close else n - 1):
            a, b, c, d = at(i - 1), at(i), at(i + 1), at(i + 2)
            out.append(f"{g(b[0] + (c[0] - a[0]) / 6)} {g(b[1] + (c[1] - a[1]) / 6)} {g(c[0] - (d[0] - b[0]) / 6)} {g(c[1] - (d[1] - b[1]) / 6)} {g(c[0])} {g(c[1])} c")
        return " ".join(out) + (" h" if close else "")

    def poly(self, pts, fill=None, line=None, lw=1.0, a=1.0, close=True):
        self._paint(self._poly(pts, close), fill, line, lw, a)

    def blob(self, pts, fill=None, line=None, lw=1.0, a=1.0, close=True):
        self._paint(self._curve(pts, close), fill, line, lw, a)

    def rect(self, x, y, w, h, fill=None, line=None, lw=1.0, a=1.0):
        self._paint(f"{g(x)} {g(y)} {g(w)} {g(h)} re", fill, line, lw, a)

    @staticmethod
    def _oval(x, y, rx, ry) -> str:
        kx, ky = rx * K, ry * K
        return (f"{g(x + rx)} {g(y)} m {g(x + rx)} {g(y + ky)} {g(x + kx)} {g(y + ry)} {g(x)} {g(y + ry)} c {g(x - kx)} {g(y + ry)} {g(x - rx)} {g(y + ky)} {g(x - rx)} {g(y)} c "
                f"{g(x - rx)} {g(y - ky)} {g(x - kx)} {g(y - ry)} {g(x)} {g(y - ry)} c {g(x + kx)} {g(y - ry)} {g(x + rx)} {g(y - ky)} {g(x + rx)} {g(y)} c h")

    def oval(self, x, y, rx, ry=None, fill=None, line=None, lw=1.0, a=1.0):
        self._paint(self._oval(x, y, rx, rx if ry is None else ry), fill, line, lw, a)

    def dots(self, spots, fill, a=1.0):
        """Ko'p doirachalar bitta shakl bo'lib (halftone, yulduz): (x, y, r)."""
        by = {}
        for x, y, r in spots:           # doiracha — uchi yumaloq, juda qisqa chiziq: fayl bir necha barobar yengil bo'ladi
            by.setdefault(round(r, 1), []).append(f"{g(x)} {g(y)} m {g(x + .02)} {g(y)} l")
        for r, path in by.items():
            self._paint(" ".join(path), None, fill, r * 2, a)

    def rays(self, segs, line, lw=1.0, a=1.0):
        """Bir xil chiziqlar: (x1, y1, x2, y2)."""
        if segs:
            self._paint(" ".join(f"{g(x)} {g(y)} m {g(u)} {g(v)} l" for x, y, u, v in segs), None, line, lw, a)

    def clip(self, pts=None, oval=None, curve=False):
        """Shundan keyingi hamma narsa shu shakl ichida ko'rinadi (restore() gacha)."""
        self.op((self._oval(*oval) if oval else self._curve(pts) if curve else self._poly(pts)) + " W n")

    def fade(self, x, y, w, h, top, bottom, steps=28):
        """Tepadan pastga o'tuvchi rang."""
        for i in range(steps):
            self.rect(x, y + h * i / steps, w, h / steps + 0.6, mix(top, bottom, i / (steps - 1)))

    # -------------------------------------------------------------- matn va rasm
    def text(self, x, y, s, face="body", size=11.0, color="#000000", align="l", turn=0.0, line=None, lw=0.0, space=0.0):
        """y — satr chizig'i. line — harf cheti rangi."""
        full = width(s, face, size) + space * max(0, len(s) - 1)
        x0 = -full * {"l": 0, "c": 0.5, "r": 1}[align]
        self.save()
        self.move(x, y, 1, 1, turn)
        self.op("BT %.3f %.3f %.3f rg %.2f Tc" % (*rgb(color), space) + (" %.3f %.3f %.3f RG %.2f w 2 Tr" % (*rgb(line), lw) if line else " 0 Tr"))
        for f, t in runs(s, face):
            fo = font(f)
            self.used.setdefault(f, {}).update((fo.cmap[ord(c)], c) for c in t)
            self.op(f"/F{f} {g(size)} Tf 1 0 0 -1 {g(x0)} 0 Tm <" + "".join(f"{fo.cmap[ord(c)]:04X}" for c in t) + "> Tj")
            x0 += width(t, f, size) + space * len(t)
        self.op("ET")
        self.restore()

    def jpeg(self, data, x, y, w, h, top=0.25):
        """JPEG ni to'rtburchakni to'ldirib chizadi (ortiqchasini kesish — clip() bilan). top — ortiqcha bo'yining tepadan kesiladigan ulushi. O'lchamini o'qib bo'lmasa — False."""
        size = jpeg_size(data)
        if not size:
            return False
        k = max(w / size[0], h / size[1])
        W, H = size[0] * k, size[1] * k
        if data not in self.images:
            self.images.append(data)
        self.save()
        self.op(f"{g(W)} 0 0 {g(-H)} {g(x + (w - W) / 2)} {g(y + (h - H) * top + H)} cm /I{self.images.index(data)} Do")
        self.restore()
        return True

    # -------------------------------------------------------------- fayl
    def output(self) -> bytes:
        self._close()
        objs = [b"", b""]                      # 1 — katalog, 2 — sahifalar

        def add(body, stream=None) -> int:
            objs.append((body if stream is None else body.replace("<<", f"<< /Length {len(stream)}", 1)).encode("latin1") + (b"\nstream\n" + stream + b"\nendstream" if stream is not None else b""))
            return len(objs)
        fonts = []
        for f, used in self.used.items():
            fo = font(f)
            name, z = FACES[f], zlib.compress(fo.data, 6)
            file = add(f"<< /Length1 {len(fo.data)} /Filter /FlateDecode >>", z)
            desc = add(f"<< /Type /FontDescriptor /FontName /{name} /Flags 32 /FontBBox [{' '.join(map(str, fo.box))}] /ItalicAngle {-12 if f == 'ital' else 0} /Ascent {fo.up} /Descent {fo.down} "
                       f"/CapHeight {round(fo.up * 0.7)} /StemV 90 /FontFile2 {file} 0 R >>")
            wide = " ".join(f"{g} [{fo.adv[g]:.0f}]" for g in sorted(used))
            sub = add(f"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /{name} /CIDSystemInfo << /Registry (Adobe) /Ordering (Identity) /Supplement 0 >> /FontDescriptor {desc} 0 R /CIDToGIDMap /Identity /W [{wide}] >>")
            pairs = [f"<{g:04X}> <{ord(c):04X}>" for g, c in sorted(used.items())]
            cm = ("/CIDInit /ProcSet findresource begin 12 dict begin begincmap /CMapName /U def /CMapType 2 def 1 begincodespacerange <0000> <FFFF> endcodespacerange\n"
                  + "\n".join(f"{len(pairs[i:i + 90])} beginbfchar\n" + "\n".join(pairs[i:i + 90]) + "\nendbfchar" for i in range(0, len(pairs), 90)) + "\nendcmap end end")
            uni = add("<< /Filter /FlateDecode >>", zlib.compress(cm.encode()))
            no = add(f"<< /Type /Font /Subtype /Type0 /BaseFont /{name} /Encoding /Identity-H /DescendantFonts [{sub} 0 R] /ToUnicode {uni} 0 R >>")
            fonts.append(f"/F{f} {no} 0 R")
        imgs = []
        for i, data in enumerate(self.images):
            w, h, n = jpeg_size(data)
            space = "DeviceGray" if n == 1 else "DeviceRGB"
            no = add(f"<< /Type /XObject /Subtype /Image /Width {w} /Height {h} /ColorSpace /{space} /BitsPerComponent 8 /Filter /DCTDecode >>", data)
            imgs.append(f"/I{i} {no} 0 R")
        res = add(f"<< /Font << {' '.join(fonts)} >> /XObject << {' '.join(imgs)} >> /ExtGState << " + " ".join(f"/A{i} << /ca {a} /CA {a} >>" for a, i in self.alphas.items()) + " >> >>")
        kids = []
        for z in self.pages:
            body = add("<< /Filter /FlateDecode >>", z)
            kids.append(add(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {self.w} {self.h}] /Contents {body} 0 R /Resources {res} 0 R >>"))
        info = add("<< /Title <FEFF" + self.title.encode("utf-16-be").hex().upper() + "> >>")
        objs[0] = b"<< /Type /Catalog /Pages 2 0 R >>"
        objs[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(f'{k} 0 R' for k in kids)}] >>".encode()
        out, at = bytearray(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n"), []
        for i, o in enumerate(objs, 1):
            at.append(len(out))
            out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
        start = len(out)
        out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{x:010d} 00000 n \n".encode() for x in at)
        out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info {info} 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
        return bytes(out)


@lru_cache(64)
def jpeg_size(d):
    """(eni, bo'yi, ranglar soni) yoki None."""
    if d[:2] != b"\xff\xd8":
        return None
    i = 2
    while i + 9 < len(d):
        if d[i] != 0xFF:
            return None
        m = d[i + 1]
        if m == 0xFF:
            i += 1
        elif m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack(">HH", d[i + 5:i + 9])
            return (w, h, d[i + 9]) if w and h and d[i + 9] in (1, 3) else None
        else:
            i += 2 + struct.unpack(">H", d[i + 2:i + 4])[0]
    return None
