"""✍️ Mavsum kitobi yozuvchisi: voqealardan boblar tuzadi va sahifa rejalarini chiqaradi (chizishni comic.py bajaradi).

Bir xil voqealardan doim bir xil matn chiqadi: admin ertaga yuklasa ham, oldingi boblar o'zgarmaydi."""
import random
import re
import time
import unicodedata
from collections import Counter, defaultdict

from . import tale_text as T
from .comic import BOOMS, KISAKI, Book, look, medal, shot, wrap
from .pdf import clean, width

DAYS = ["dushanba", "seshanba", "chorshanba", "payshanba", "juma", "shanba", "yakshanba"]
MONTHS = ["yanvar", "fevral", "mart", "aprel", "may", "iyun", "iyul", "avgust", "sentabr", "oktabr", "noyabr", "dekabr"]
DAY_FROM = 5            # kitobdagi kun ertalab shu soatda almashadi: tungi urush bo'linib ketmaydi
SCENES = 7              # bir bobda ko'pi bilan shuncha jang to'liq hikoya qilinadi, qolgani qisqa satrda
NOTES = 16              # "boshqa ko'chalarda" ro'yxatining eng ko'p satri
RED, INK_BLUE, GOLD, VIOLET = "#e63946", "#1d3557", "#b7791f", "#5b2a86"


def plain(s) -> str:
    """HTML va emojisiz matn."""
    s = re.sub(r"<[^>]+>", "", str(s)).replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&amp;", "&")
    s = "".join(c for c in s if c == "\n" or unicodedata.category(c) not in ("So", "Sk", "Cf", "Cs", "Co", "Cn", "Mn", "Me", "Cc"))
    return "\n".join(clean(x) for x in s.split("\n"))


def short(s, n=26) -> str:
    s = plain(s).replace("\n", " ").strip(" .,-—«»\"'") or "Nomsiz to'da"
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def date(t) -> str:
    return f"{t.day}-{MONTHS[t.month - 1]}, {DAYS[t.weekday()]}"


def listed(items, most=8) -> str:
    more = len(items) - most
    return ", ".join(items[:most]) + (f" va yana {more} ta" if more > 0 else "")


def photos_in(x):
    """Sahifa rejasidagi sardor rasmlarining egalari (takrori bilan)."""
    if isinstance(x, dict):
        if "pic" in x:
            yield x["pic"]
        x = list(x.values())
    if isinstance(x, (list, tuple)):
        for v in x:
            yield from photos_in(v)


class Deck:
    """Gaplar to'plami: hammasi ishlatilmaguncha takrorlanmaydi."""

    def __init__(self, seed):
        self.r, self.left = random.Random(seed), {}

    def __call__(self, key, pool, **kw) -> str:
        if not self.left.get(key):
            self.left[key] = self.r.sample(list(pool), len(pool))
        return self.left[key].pop().format(**kw)


class Fight:
    """Jang voqeasi hikoya uchun qulay ko'rinishda."""

    def __init__(self, e):
        self.e, self.t = e, e["lt"]
        self.sides = [{"gang": short(s[0]), "raw": s[0], "n": s[2], "heroes": s[3]} for s in e["sides"]]        # oxirgisi — himoya
        self.D, self.w, self.special, self.dead = len(self.sides) - 1, e["w"], bool(e.get("sp")), e.get("dead") or 0
        self.kind = e.get("def", "gang")          # gang | local | empty (egasiz bo'sh ko'cha) | inv | kis
        self.a = self.sides[self.w if self.w < self.D else 0]
        self.b = self.sides[self.D]
        self.win_att = self.w < self.D
        self.win, self.lose = (self.a, self.b) if self.win_att else (self.b, self.a)
        self.others = [s for s in self.sides[:self.D] if s is not self.a]
        self.ko = "Shibuya chorrahasi" if self.special else f"{plain(e['street'])} ko'chasi"

    def score(self) -> float:
        return self.dead + 60 * self.special + 12 * len(self.others) + 8 * sum(bool(s["heroes"]) for s in self.sides) + 25 * bool(self.e.get("tricks")) + 15 * bool(self.e.get("mask")) + 6 * (self.kind == "gang")

    def real(self) -> bool:
        return self.kind != "empty"


class Tale:
    def __init__(self, season, events, info):
        """events — vaqt bo'yicha, har birida lt (mahalliy vaqt), kind va who ({to'da nomi: o'yinchi}); info — {results, over, pics, link, faces (rasm yuborgan o'yinchilar)}."""
        self.season, self.info, self.who = season, info, {}
        self.deck, self.mem, self.wins, self.run, self.last = Deck(f"kitob:{season}"), defaultdict(list), Counter(), defaultdict(int), None
        self.titles, self.first_war, self.riku, self.boss = set(), True, 0, None
        self.undone = {e["iid"] for e in events if e["kind"] == "undo"}         # eski versiyada qaytarilgan bosqin kitobda qolgan (endi bekor qilingani o'chadi)
        events = [e for e in events if e["kind"] != "undo"]
        self.chapters = [c for c in (self.chapter(i, part) for i, part in enumerate(self.split(events), 1)) if c]

    # -------------------------------------------------------------- sardorlar
    def look(self, name, who=None, other="") -> dict:
        """To'daning ko'rinishi. Sardori rasm yuborgan bo'lsa, pic — kimniki ekani. who — aynan shu voqeadagi egalari (niqobdagilar u yerda yo'q), other — nom bo'lmasa."""
        uid = (self.who if who is None else who).get(name)
        return look(name or other) | ({"pic": uid} if uid in self.info.get("faces", ()) else {})

    def faces(self, only=None) -> list:
        """Kitobga (only — bitta bobga) chiziladigan sardorlar: eng ko'p ko'rinadigani birinchi."""
        n = Counter(photos_in([c["pages"] for c in self.chapters if only in (None, c["no"])]))
        if only is None:
            n.update(photos_in([self.look(self.boss)] + [self.look(g) for g in self.stars()] + [self.look(x["gang"], {x["gang"]: x["user_id"]}) for x in self.info["results"] if x["kind"] == "top"]))
        return [u for u, _ in n.most_common()]

    def stars(self) -> list:
        """Muqovadagilar: eng ko'p yutgan to'dalar."""
        return [g for g, _ in self.wins.most_common(6)]

    # -------------------------------------------------------------- boblarga bo'lish
    @staticmethod
    def split(events) -> list:
        """Kunma-kun: jang yoki katta voqea bo'lmagan kunlar keyingisiga qo'shiladi."""
        days, out, hold = defaultdict(list), [], []
        for e in events:
            days[(e["lt"].timestamp() - DAY_FROM * 3600 + e["lt"].utcoffset().total_seconds()) // 86400].append(e)
        for _, part in sorted(days.items()):
            hold += part
            loud = any(e["kind"] in ("inv", "saga", "kis") or e.get("big") or e["kind"] == "fight" and e.get("def") != "empty" for e in part)
            if loud or len(hold) > 60 and any(e["kind"] == "fight" for e in hold):
                out.append(hold)
                hold = []
        return out + [hold] if hold else out

    # -------------------------------------------------------------- bob
    def chapter(self, no, evs) -> dict:
        by = defaultdict(list)
        for e in evs:
            by[e["kind"]].append(e)
            self.who.update(e.get("who") or {})
        fights = [Fight(e) for e in by["fight"]]
        real = [f for f in fights if f.real()]
        self.r = random.Random(f"{self.season}:{no}")
        throne = [f for f in real if f.special and f.win_att] or by["don"]
        kind = "inv" if by["saga"] or by["inv"] else "kis" if by["kis"] else "don" if throne else "first" if real and self.first_war else "war" if real else "night" if any(e.get("big") for e in by["night"]) else "calm"
        city = plain((by["inv"] or by["saga"] or [{}])[-1].get("city", ""))
        title = next(e["head"] for e in by["night"] if e.get("big")) if kind == "night" else self.deck("t:" + kind, T.TITLES[kind], city=city)
        if title in self.titles:            # to'plam tugadi: takrorlamaslik uchun umumiy nomlardan olinadi
            title = next((x for x in (self.deck("t:war", T.TITLES["war"]) for _ in T.TITLES["war"]) if x not in self.titles), title)
        self.titles.add(title)
        a, b = evs[0]["lt"], evs[-1]["lt"]
        when = date(a) if a.date() == b.date() or (b - a).days < 1 else f"{date(a)} — {date(b)}"
        art = {"inv": "army", "kis": "shade", "night": "roof", "don": self.r.choice(["throne", "throne", "ride", "face_off"]), "calm": "roof"}.get(kind) or self.r.choice(["ride", "face_off", "alley", "ride"])
        star = Counter(f.win["raw"] for f in real).most_common(1)
        head = max(throne, key=lambda x: x.t) if throne and isinstance(throne[0], Fight) else None
        lead = head.win["raw"] if head else by["don"][-1]["gang"] if by["don"] else star[0][0] if star else evs[-1].get("gang", "?")
        c = {"no": no, "title": title, "when": when, "kind": kind, "pages": []}
        self.pages, self.framed = c["pages"], False
        text = self.deck("o:" + (o := kind if kind in T.OPEN else "war"), T.OPEN[o])
        self.add("splash", {"art": art, "mood": self.mood(), "a": self.look(lead)}, over=f"{no}-BOB", big=title, small=when, text=text)
        if real:
            self.first_war = False

        big = sorted(sorted(real, key=lambda f: -f.score())[:SCENES], key=lambda f: f.t)
        told = {id(f.e) for f in big}
        self.news(by["gang"])
        if not real and not by["saga"] and not by["inv"]:
            self.digest(fights, [], by)
        shown = set()
        for e in evs:                       # voqealar o'z tartibida
            k = e["kind"]
            if k == "fight" and id(e) in told:
                self.fight(next(f for f in big if f.e is e))
            elif k == "war" and sum(p.get("war", 0) for p in self.pages) < 2:
                self.war_on(e)
            elif k == "don" and not any(f.special and f.win_att and f.win["raw"] == e["gang"] for f in big):
                self.don(e)
            elif k == "don":
                self.boss = e["gang"]
            elif k == "decree":
                self.decree(e)
            elif k in ("saga", "inv") and e["iid"] not in shown:
                shown.add(e["iid"])
                self.invasion([x for x in by["saga"] if x["iid"] == e["iid"]], next((x for x in by["inv"] if x["iid"] == e["iid"]), None))
            elif k == "kis":
                self.kisaki(e)
            elif k == "night":
                self.night(e)
        if real or by["saga"] or by["inv"]:
            self.digest(fights, [f for f in real if id(f.e) not in told], by)
        self.close(c, real, by)
        return c

    def add(self, t, cell=None, **kw):
        self.pages.append(kw | {"t": t, "cell": cell, "seed": self.r.random()})

    def mood(self, *ok) -> str:
        m = self.deck("mood", ok or ["night", "red", "neon", "dawn", "storm", "gold", "toxic", "steel"])
        return m

    def small(self) -> str:
        return self.deck("mood2", ["night", "red", "neon", "gold", "toxic", "steel", "red", "night"])

    def tight(self, s, w=150, lines=3) -> bool:
        return len(wrap(s, "talk", 10.2, w - 22)) <= lines

    # -------------------------------------------------------------- jang
    def story_so_far(self, f) -> str:
        """Bu ikki to'daning oldingi hisobi yoki g'alabalar seriyasi."""
        key, x = frozenset((f.a["raw"], f.b["raw"])), None
        old = self.mem[key] if f.kind == "gang" else []
        if old:
            return self.deck("again", T.AGAIN, k=len(old) + 1, x=short(old[-1]))
        for s in (f.a, f.b) if f.kind == "gang" else (f.a,):
            if self.run[s["raw"]] >= 3:
                x = self.deck("streak", T.STREAK, x=s["gang"], k=self.run[s["raw"]])
            elif self.run[s["raw"]] <= -2:
                x = self.deck("slump", T.SLUMP, x=s["gang"], k=-self.run[s["raw"]])
        return x or ""

    def remember(self, f):
        if f.kind == "gang":
            self.mem[frozenset((f.a["raw"], f.b["raw"]))].append(f.win["raw"])
        for s in f.sides:
            if s is f.b and f.kind != "gang":
                continue
            up, k = s is f.win, self.run[s["raw"]]
            self.run[s["raw"]] = (max(k, 0) + 1) if up else (min(k, 0) - 1)
            self.wins[s["raw"]] += up

    def fight(self, f):
        d, e = self.deck, f.e
        kw = {"a": f.a["gang"], "b": f.b["gang"], "ko": f.ko, "w": f.win["gang"], "l": f.lose["gang"], "t": f"{f.t:%H:%M}"}
        full = f.a["n"] and f.b["n"]
        # 1) kelish
        come = []
        if e.get("mask") and f.a is f.sides[e["mask"] - 1]:
            come.append(d("mask", T.MASK, **kw))
        if f.kind in ("inv", "kis"):
            come.append(d("garr", T.GARR, **kw))
        elif f.kind == "local":
            come.append(d("local", T.LOCAL, **kw))
        if f.special and f.kind == "gang":
            come.append(d("arr_don", T.ARRIVE_DON, **kw))
        elif full and self.r.random() < .45:
            come.append(d("arr_n", T.ARRIVE_N, n=f.a["n"], m=f.b["n"], **kw))
        elif f.kind == "gang":
            come.append(d("arr", T.ARRIVE, **kw))
        if self.r.random() < .6:
            come.insert(0 if self.r.random() < .5 else 1, d("detail", T.DETAIL))
        old = self.story_so_far(f)
        if old:
            come.append(old)
        if f.others:
            come.append(d("many", T.MANY, c=listed([s["gang"] for s in f.others], 3)))
        # 2) jang
        go, bare = [], f.kind == "gang" and f.win_att and f.b["n"] == 0
        heroes = [(s, h) for s in f.sides for h in s["heroes"]]
        if bare:
            go.append(d("bare", T.EMPTY_WIN, **kw))
        else:
            if heroes:
                s, h = self.r.choice(heroes)
                go.append(d("hero", T.HERO, h=h[1], g=s["gang"]))
            k = e.get("ratio")
            shape = "good" if k is None else "crush" if k > 2.1 else "even" if k < 1.25 else "good"
            if k is None and f.dead:
                shape = self.r.choice(["good", "even", "good", "crush"])
            go.append(d("f:" + shape, T.FIGHT[shape], **kw))
            for i, h, *_ in e.get("tricks", ())[:1]:
                go.append(d("trick", T.TRICK, g=f.sides[i]["gang"], h=h))
            for i, h, s in e.get("skills", ())[:1]:
                go.append(d("skill", T.SKILL, h=h, s=s))
        # 3) oqibat
        res = T.RESULT_DON if f.special and f.win_att else T.RESULT_DON_DEF if f.special else T.RESULT_ATT if f.win_att else T.RESULT_DEF
        end = [d("r:" + str(res is T.RESULT_ATT) + str(f.special) + str(f.win_att), res, **kw)]
        if f.dead >= 5:
            end.append(d("dead", T.DEAD, d=f.dead))
        if self.r.random() < .55 and not bare:
            end.append(d("after", T.AFTER, **kw))
        if e.get("bare_face"):
            end.append(f"Niqob ostidan tanish yuz chiqdi: bu {short(e['bare_face'])} sardori ekan.")

        # rasmlar
        who = e.get("who") or {}
        A = look(f.a["raw"]) | {"mask": 1} if come and e.get("mask") and f.a is f.sides[e["mask"] - 1] else self.look(f.a["raw"], who)
        B = KISAKI if f.kind == "kis" else self.look(f.b["raw"], who)
        win, lose = (A, B) if f.win_att else (B, A)
        m1, m2 = self.small(), self.small()
        n = tuple(min(6, max(2, round((s["n"] or 40) / 14) + 1)) for s in (f.a, f.b))
        cap = d("cap", T.CAP, **kw)
        sa = d("s:mask", T.SAY["mask"]) if A.get("mask") else d("s:don_a", T.SAY["don_att"]) if f.special else d("s:att", T.SAY["att"])
        sb = d("s:don_d", T.SAY["don_def"]) if f.special else d("s:def", T.SAY["def"])
        a_mode = "mask" if A.get("mask") else self.r.choice(["rage", "grin", "calm"])
        head, sub = d("h:don", T.HEADS_DON) if f.special else d("h", T.HEADS), f"{f.t:%H:%M} · {f.ko} · {f.a['gang']} — {f.b['gang']}"
        tone = GOLD if f.special else self.r.choice([RED, INK_BLUE, VIOLET, "#0f4c5c", RED])
        after = {"art": "glory", "mood": "dawn", "a": win, "cap": d("cap3", T.CAP_END)} if self.r.random() < .55 else \
            {"art": "close", "mood": m1, "a": lose, "mode": "hurt", "say": [(0, d("s:lose", T.SAY["lose"]), False)]} if self.r.random() < .6 and f.kind not in ("local", "kis") else \
            {"art": "ruin", "a": lose, "cap": d("cap3", T.CAP_END)}
        star = next(((s, h) for s, h in heroes if h[0] in self.info["pics"]), None) or (heroes[0] if heroes else None)
        epic = f.score() >= 55 and not bare
        if bare:
            rows = [(1, [{"art": self.r.choice(["alley", "ride"]), "mood": m1, "a": A, "cap": cap, "k": 3, "say": [(0, d("s:win", T.SAY["win"]), False)]}])]
            self.add("story", rows=rows, prose=[" ".join(come), " ".join(go + end)], head=head, sub=sub, tone=tone)
        elif epic:
            top = {"art": "versus", "mood": m1, "a": A, "b": B, "cap": cap, "say": [(0, sa, False), (1, sb, False)]} if f.kind != "local" else {"art": "face_off", "mood": m1, "a": A, "b": B, "n": n, "cap": cap}
            self.add("story", rows=[(1, [top])], prose=[*come, "— " + (sb[:-1] + "," if sb[-1] == "." else sb) + f" — dedi {f.b['gang']} sardori." if f.kind == "gang" and self.r.random() < .4 else ""], head=head, sub=sub, tone=tone, drop=True)
            brawl = {"art": "brawl", "mood": m2, "a": A, "b": B, "boom": d("boom", BOOMS), "cap": d("cap2", T.CAP2)}
            pair = [after, {"art": "close", "mood": m1, "a": win, "mode": self.r.choice(["grin", "calm"]), "say": [(0, d("s:win", T.SAY["win"]), False)]}]
            if star:
                pair[0] = {"art": "photo", "key": star[1][0], "mood": m1, "a": look("qahramon:" + star[1][0]), "mode": "rage", "cap": star[1][1]}
            self.add("story", rows=[(1.1, [brawl]), (1, pair)], prose=[" ".join(go), " ".join(end)])
            if (star or f.special) and not self.framed:
                self.framed = True
                self.add("full", after | ({"art": "throne", "a": win, "mood": "gold", "say": []} if f.special else {}))
        else:
            first = {"art": self.r.choice(["ride", "face_off", "alley", "face_off"]), "mood": m1, "a": A, "b": B, "n": n, "k": 4, "cap": cap}
            brawl = {"art": "brawl", "mood": m2, "a": A, "b": B, "boom": d("boom", BOOMS)}
            face = {"art": "close", "mood": m1, "a": A, "mode": a_mode, "say": [(0, sa, a_mode == "rage")]} if self.r.random() < .55 or f.kind in ("local", "kis", "inv") else \
                {"art": "close", "mood": m1, "a": B, "mode": "rage", "say": [(0, sb, True)]}
            pair = [brawl, face]
            self.r.shuffle(pair)
            rows = [(1, [first]), (1, pair)]
            if self.r.random() < .4:
                rows.reverse()
            self.add("story", rows=rows, prose=[" ".join(come), " ".join(go), " ".join(end)], head=head, sub=sub, tone=tone, more=after)
        self.remember(f)
        if f.special and f.win_att:
            self.boss = f.win["raw"]

    # -------------------------------------------------------------- boshqa voqealar
    def war_on(self, e):
        text = self.deck("on", T.WAR_ON, t=f"{e['lt']:%H:%M}")
        self.add("story", rows=[(1, [{"art": self.r.choice(["ride", "alley"]), "mood": self.small(), "a": self.look(self.boss, other="urush"), "boom": "VRRUM!", "k": 5}])], prose=[text], head="Urush ochildi", sub=date(e["lt"]), tone=RED, war=1)

    def news(self, gangs):
        if not gangs:
            return
        names = [short(g["gang"], 22) for g in gangs]
        self.r.shuffle(names)
        text = self.deck("news+", T.NEWS_BIG, x=listed(names, 28)) if len(names) > 12 else self.deck("news", T.NEWS, x=listed(names, 12))
        g = self.r.choice(gangs)
        parts = [text]
        if g.get("name"):
            parts.append(f"Ulardan birining sardori — {short(g['name'], 22)}, to'dasi {short(g['gang'])}. Birinchi kuni uning to'rtta yigiti va bitta ko'chasi bor edi.")
        self.add("story", rows=[(1, [{"art": "gate", "mood": self.small(), "a": self.look(g["gang"], g.get("who")), "cap": short(g["gang"]), "say": [(0, self.deck("s:new", T.SAY["new"]), False)]}])],
                 prose=parts, head="Yangi nomlar", sub=f"{len(gangs)} ta to'da ko'chaga chiqdi", tone="#2a7f62")

    def don(self, e):
        old, kw = self.boss, {"a": short(e["gang"]), "l": short(self.boss or "Eski Don")}
        if old == e["gang"]:
            return
        text = self.deck("don", T.DON_NEW, **kw) if old else self.deck("don1", T.DON_FIRST, **kw)
        self.boss = e["gang"]
        self.add("story", rows=[(1, [{"art": "throne", "mood": self.small(), "a": self.look(e["gang"], e.get("who")), "cap": "Tokio Doni"}])], prose=[text], head=f"Yangi Don: {kw['a']}", sub=f"{date(e['lt'])}, soat {e['lt']:%H:%M}", tone=GOLD)

    def decree(self, e):
        text = plain(e["text"]).replace("\n", " ")
        cell = {"art": "close", "mood": "gold", "a": self.look(e["gang"], e.get("who")), "mode": "calm"} | ({"say": [(0, text, False)]} if self.tight(text, 190, 5) else {})
        self.add("story", rows=[(1, [cell])], prose=[self.deck("dec", T.DECREE), f"«{text}» — {short(e['gang'])} sardori, Tokio Doni."], head="Farmon", sub=date(e["lt"]), tone=GOLD)

    def digest(self, fights, rest, by):
        """Qolgan janglar, egasiz ko'chalar, bezorilar — bittadan satr."""
        parts = []
        if rest:
            parts.append(self.deck("rest", T.REST))
            rest = sorted(sorted(rest, key=lambda f: -f.score())[:NOTES], key=lambda f: f.t)
            for f in rest:
                line = self.deck("sm" + str(f.win_att), T.SMALL if f.win_att else T.SMALL_DEF, a=f.a["gang"], b=f.b["gang"], ko=f.ko)
                parts.append(f"{f.t:%H:%M}. {line}" + (f" Yo'qotish: {f.dead}." if f.dead >= 10 else ""))
                self.remember(f)
        free = [f for f in fights if not f.real()]
        if free:
            parts.append(self.deck("free", T.FREE, x=listed([f"{f.win['gang']} {plain(f.e['street'])}ni" for f in free], 9) + " egalladi"))
        if by["raid"]:
            x = [f"{short(e['gang'])} {e['size']} bezorini {plain(e['street'])}dan haydadi" if e["win"] else f"{plain(e['street'])}da {short(e['gang'])} {e['size']} bezoriga yo'l berdi" for e in by["raid"]]
            parts.append(self.deck("raid", T.RAID, x=listed(x, 5)))
        if not parts:
            return
        cell = {"art": "sirens"} if by["police"] or self.r.random() < .4 else {"art": self.r.choice(["alley", "roof", "ride"]), "mood": self.small(), "a": self.look(self.boss, other="tun"), "k": 3}
        self.add("text", cell, parts=parts, head="Boshqa ko'chalarda" if rest else "Shahar hayoti")

    def invasion(self, saga, res):
        city, don = (plain((res or saga[0]).get(k, "")) for k in ("city", "don"))
        boss, gangs, who = look("bosqin:" + don), [g for g, _ in (res or {}).get("top", [])], (res or {}).get("who")
        arts = ["army", "roof", "alley", "versus", "army", "face_off", "ride", "brawl", "brawl", "ruin", "brawl", "shade", "glory"]
        for i, e in enumerate(saga):
            art = arts[(e["no"] - 1) % len(arts)]
            ours = self.look(gangs[i % len(gangs)], who) if gangs else self.look(self.boss, other="Tokio")
            cell = {"art": "close" if art == "shade" else art, "mood": self.deck("mood3", ["storm", "red", "steel", "night", "storm", "red"]), "a": boss if art in ("army", "roof", "close") else ours, "b": boss, "mode": "rage", "n": (6, 6), "k": 4}
            if art == "brawl":
                cell["boom"] = self.deck("boom", BOOMS)
            paras = [x for x in plain(e["text"]).split("\n") if x and not x.startswith("Shu paytgacha yo'qotilgan")]
            self.add("story", rows=[(1, [cell])], prose=paras, head=plain(e["title"]), sub=f"Bosqin: {city} · {i + 1}-lavha", tone="#7a1420", drop=True)
        if res:
            win, kw = res["win"], " ".join(filter(None, [res["ours"] and f"Tokio: {res['ours']} kishi.", f"{city}: {res['foe']} kishi.", (lost := ", ".join(f"{who} {n}" for who, n in (("bizdan", res["dead"]), ("ulardan", res["foe_dead"])) if n is not None)) and f"Yo'qotish: {lost}."]))
            parts = [x for x in plain(res.get("end", "")).split("\n") if x] + [kw]
            if gangs:
                more = res.get("gangs", 0) - len(res["top"])
                parts.append("Chegarada turgan to'dalar: " + ", ".join(short(g) for g, _ in res["top"]) + (f" va yana {more} ta to'da." if more > 0 else ".") if "gangs" in res else "Chegarada eng ko'p kuch bilan turganlar: " + ", ".join(f"{short(g)} ({n} kishi)" for g, n in res["top"][:5]) + ".")
            parts += [x for x in plain(res.get("epilog", "")).split("\n") if x]
            if res["iid"] in self.undone:
                parts.append("Keyin shahar yaralarini bitta-bitta yopdi. Ko'chalar egasiga, yigitlar uyiga qaytdi. Lekin bu kechani hech kim unutmadi, shuning uchun u daftarda qoladi.")
            a = ({"art": "glory", "mood": "dawn"} if win else {"art": "ruin"}) | {"a": self.look(gangs[0], who) if gangs else look("Tokio")}
            self.add("story", rows=[(1, [a | {"cap": "Tong otdi."}])], prose=parts, head="Tokio turib berdi" if win else "Chegara quladi", sub=f"{don}, {city}", tone=GOLD if win else "#7a1420", more={"art": "roof", "mood": "dawn", "a": a["a"]})

    def kisaki(self, e):
        g, k = short(e.get("gang", "")), e["stage"]
        if k == "betray":
            parts = [f"{g} chorrahada g'alabani nishonlayotgan edi. Shunda ko'chalardan birin-ketin odamlar chiqib keldi. Hech biri baqirmadi. Shunchaki kelib, turishdi.",
                     f"Orasidan ko'zoynakli yigit chiqdi. Oshxonamda choy ichgan o'sha yigit. Unga {e['crew']} ta sardor ishlagan ekan, har biri «faqat menga yordam beryapti» deb o'ylagan." + (f" Ular uni «{e['face']}» deb bilishardi." if e.get("face") else ""), "Tokio bir kechada Donsiz qoldi. Chorrahada esa Kisaki turardi."]
            say, head = "Eng kuchli — hammani ishlatgan odam.", "Xiyonat"
        elif k == "exposed":
            parts = [f"{g} taxtni yana himoya qildi. Va ertalab hamma bir narsani tushundi: bu hujumlar tasodif emas ekan. Ortida bitta odam turgan. " + (f"Ba'zilar uni «{e['face']}» deb bilardi. " if e.get("face") else "") + "Ismi Kisaki.", f"U {e['crew']} ta sardorga yashirincha odam bergan. Endi hammasini yig'ib, tun qorong'isida g'oyib bo'ldi. Oshxonamdagi piyolasi yarim qolgan edi."]
            say, head = "Men yutqazadigan odam bilan ishlamayman.", "Fitna fosh bo'ldi"
        elif k == "held":
            parts = [f"{g} chorrahaga {e['n']} kishi bilan yetib keldi. U bo'sh taxtni kutgan edi. Taxtda esa Kisaki o'tirardi va o'rnidan turmadi ham.",
                     "«Siz ko'prikda charchagansiz, — dedi u. — Men esa butun kecha kutib o'tirdim». Keyin qo'lini ko'tardi va ko'chalarning hammasidan birdan odam chiqdi.",
                     "Tong otganda chorrahada yana o'sha ko'zoynak yaltirardi. Birinchi marta shahar kimdan qo'rqishni bilmay qoldi: kelgandanmi yoki qolgandanmi."]
            say, head = "Bu taxtning navbati bor. Siz unda yo'qsiz.", "Begona va Kisaki"
        elif k == "beaten":
            parts = [f"{g} chorrahaga bostirib kirdi. Kisaki har doim birovning orqasida turardi, bu safar oldida hech kim qolmadi. U ko'zoynagini to'g'riladi va o'zi chiqdi.",
                     "Jang uzoq davom etmadi. Hisob-kitob mushtga qarshi hamma vaqt ham yetavermaydi.",
                     "Ertalab Riku chorrahadan singan ko'zoynak topib keldi. Men uni tortmaga solib qo'ydim: egasi bir kun kelib so'raydi."]
            say, head = "Begona shaharni hisobga olmabman...", "Singan ko'zoynak"
        else:
            parts = [f"{g} chorrahaga kirganda, Kisakining yonida bittayam sherigi qolmagan edi.", "«Men hammasini hisoblagandim, — dedi u ko'zoynagini yerdan olib. — Faqat bitta narsani hisoblamabman: siz bir-biringizni kechirishingizni».", "U tor ko'chaga burildi va yo'qoldi. Politsiya u yerdan faqat singan ko'zoynak topdi."]
            say, head = "Bitta narsani hisoblamabman...", "Kisaki quladi"
        self.add("story", rows=[(1, [{"art": "shade", "a": KISAKI, "say": [(0, say, False)]}])], prose=parts, head=head, sub=date(e["lt"]), tone=INK_BLUE)

    def night(self, e):
        """Urushsiz kecha yoki urush ichidagi burilish (nights.py, twist.py, stroll.py)."""
        if not e.get("big"):
            if tuple(e["parts"]) in self.titles:            # shu lavha oldingi urushda aytilgan
                return
            self.titles.add(tuple(e["parts"]))
        a, b = self.look(e["gang"], e.get("who")) if e.get("gang") else self.look(self.boss, other="Tokio"), self.look(e.get("foe"), e.get("who") or {}, "kecha:" + e["head"])
        cell = {"art": e["art"], "mood": self.small(), "a": a, "b": b, "k": 4, "n": (5, 5)}
        more = {"more": {"art": "roof", "mood": "dawn", "a": a}} if e.get("big") else {}
        self.add("story", rows=[(1, [cell])], prose=[x for p in e["parts"] for x in plain(p).split("\n") if x], head=plain(e["head"]), sub=f"{plain(e['sub'])}, {date(e['lt'])}", tone=INK_BLUE, drop=True, **more)

    def close(self, c, real, by):
        """Bob oxiri: urush hisobi, kecha qahramoni va Riku lavhasi."""
        parts = []
        for e in by["peace"]:
            if e["n"]:
                parts.append(self.deck("off", T.WAR_OFF, n=e["n"], c=e["caps"], d=e["dead"]))
        top = Counter(f.win["raw"] for f in real if f.kind == "gang" or f.win_att).most_common(1)
        if top and top[0][1] >= 3:
            parts.append(self.deck("star", T.NIGHT_HERO, w=short(top[0][0]), k=top[0][1]))
        if self.riku < len(T.RIKU):
            art, head, text, say = T.RIKU[self.riku]
            self.riku += 1
            cell = RIKU_CELL | {"art": art, "mood": self.mood(), "mode": "hurt" if "ko'kar" in head.lower() else "rage" if head == "Jahl" else "grin" if head == "Tabassum" else "calm", "say": [(0, say, head == "Jahl")]}
            if parts:
                self.add("text", {"art": "roof", "mood": "dawn", "a": self.look(self.boss, other="tong"), "cap": "Tong otdi."}, parts=parts, head="Tong")
            self.add("story", rows=[(1, [cell])], prose=text, head=head, sub="Oshxona", tone="#a4591c")
        elif parts:
            self.add("text", {"art": "roof", "mood": "dawn", "a": self.look(self.boss, other="tong"), "cap": "Tong otdi."}, parts=parts, head="Tong")


RIKU_CELL = {"a": {"coat": "#f1efe6", "hair": "#2b2d42", "skin": "#f3d2b3", "cut": 5, "mark": "tape", "eye": "#0b6e4f", "kind": 0}, "b": look("Yelkasiga qo'l"), "n": (2, 3), "k": 1}
CHEF = {"coat": "#f8f4e6", "hair": "#c0c6d4", "skin": "#e0ac7e", "cut": 3, "mark": "band", "eye": "#3a2418", "kind": 0}
RESULTS = {"don": "Eng uzoq o'tirgan Don", "ally": "Eng kuchli ittifoq", "kill": "Eng ko'p raqib yiqitgan", "capture": "Eng ko'p ko'cha olgan", "arena": "Arena chempioni"}


# ------------------------------------------------------------------ kitobni chizish
def draw(tale, only=None, photos=None) -> bytes:
    """PDF. only — bitta bob raqami (None — butun kitob: muqova, muqaddima, mundarija, yakun bilan). photos — sardorlarning rasmlari {o'yinchi: JPEG}, yo'g'i o'rniga yuzi chiziladi."""
    n, info = tale.season, tale.info
    b = Book(f"Tokyo Revengers: {n}-mavsum kitobi")
    b.p.photos = photos or {}
    pics = info["pics"]
    chosen = [c for c in tale.chapters if only in (None, c["no"])]
    starts, at = {}, 0
    if only is None:
        cover(b, tale)
        prolog(b, tale)
        at = b.no
        b.no += contents_pages(tale)        # mundarija oxirida chiziladi, lekin o'rni shu yerda
    for c in chosen:
        starts[c["no"]] = b.no + 1
        chapter(b, c, pics)
    if only is None:
        ending(b, tale)
        b.p.page()                          # oxirgi bet yopiladi
        b.p.buf, last, b.no = None, len(b.p.pages), at
        contents(b, tale, starts)
        b.p.page()
        b.p.buf = None
        b.p.pages[at:at] = [b.p.pages.pop() for _ in range(len(b.p.pages) - last)][::-1]
    return b.p.output()


def chapter(b, c, pics):
    right = f"{c['no']}-bob. {c['title']}"
    for s in c["pages"]:
        r = random.Random(s["seed"])
        time.sleep(0.002)           # bot shu paytda ham javob berib turadi
        s = s | {"rows": [(k, [cell | ({"jpeg": pics.get(cell.get("key"))} if cell["art"] == "photo" else {}) for cell in cells]) for k, cells in s.get("rows", ())]}
        if s["t"] == "splash":
            b.splash(s["cell"], r, s["big"], s["small"], s["over"], s["text"])
        elif s["t"] == "story":
            b.story(s, r, right)
        elif s["t"] == "full":
            b.full(s["cell"], r, right)
        else:
            b.text(s["parts"], r, right, s["cell"], s.get("head"))


ROWS = 12           # mundarijaning bir betidagi boblar


def contents_pages(tale) -> int:
    return max(1, -(-len(tale.chapters) // ROWS))


def contents(b, tale, starts):
    for i in range(contents_pages(tale)):
        p = b.leaf()
        y = b.title_bar(13, "Mundarija", None, INK_BLUE) + 12
        for c in tale.chapters[i * ROWS:(i + 1) * ROWS]:
            p.text(17, y + 14, str(c["no"]), "head", 22, RED)
            t = c["title"]
            p.text(50, y + 9, t, "bold", min(13, 13 * 250 / max(1, width(t, "bold", 13))), "#0d0b14")
            p.text(50, y + 22, c["when"], "talk", 8.6, "#7c7263")
            p.text(343, y + 12, str(starts[c["no"]]), "head", 15, "#0d0b14", "r")
            p.rays([(17, y + 31, 343, y + 31)], "#d6cbb2", .8)
            y += 41


def cover(b, tale):
    from .comic import ARTS, H, INK, MOODS, W, YELLOW, face, fit
    r, p, n = random.Random(f"muqova:{tale.season}"), b.leaf(INK, False), tale.season
    mood = ["red", "neon", "gold", "night", "toxic", "storm"][(n - 1) % 6]
    top = tale.stars()
    ARTS["ride"](p, 0, H * .3, W, H * .72, r, {"mood": mood, "a": tale.look(tale.boss, other="muqova")})
    p.fade(0, 0, W, H * .3 + 1, MOODS[mood][0], MOODS[mood][0], 2)
    p.dots([(r.random() * W, r.random() * H * .3, r.uniform(.4, 1)) for _ in range(40)], "#ffffff", .7)
    for (x, y, u), g in reversed(list(zip(((180, 250, 50), (74, 288, 38), (290, 288, 38), (124, 236, 27), (236, 236, 27)), top + ["a1", "a2", "a3", "a4", "a5"]))):
        face(p, x, y, u, tale.look(g), "rage" if g == (top or [0])[0] else r.choice(["calm", "grin", "rage"]), 1 if x < 200 else -1)
    p.poly([(0, 398), (W, 372), (W, 470), (0, 492)], INK, a=.82)
    for dy, c in ((3, INK), (0, YELLOW)):
        p.text(W / 2 + dy, 72 + dy, "TOKYO", "head", 66, c, "c", -3, INK, 3)
        p.text(W / 2 + dy, 122 + dy, "REVENGERS", "head", fit("REVENGERS", "head", 60, 320), "#ffffff" if not dy else INK, "c", -3, INK, 3)
    p.text(W / 2, 122, "REVENGERS", "head", fit("REVENGERS", "head", 60, 320), "#ffffff", "c", -3)
    p.text(W / 2, 72, "TOKYO", "head", 66, YELLOW, "c", -3)
    name = ["Birinchi", "Ikkinchi", "Uchinchi", "To'rtinchi", "Beshinchi", "Oltinchi", "Yettinchi", "Sakkizinchi", "To'qqizinchi", "O'ninchi"][n - 1] if n <= 10 else f"{n}-"
    p.text(W / 2, 428, f"{name} mavsum", "head", 38, "#ffffff", "c", -3.5)
    p.text(W / 2, 455, "Shibuya burchagidagi oshxona daftaridan", "ital", 12.5, YELLOW, "c", -3.5)
    ch = tale.chapters
    p.rect(0, H - 36, W, 36, INK, a=.75)
    p.text(W / 2, H - 14, (f"{len(ch)} bob · " if ch else "") + ("to'liq kitob" if tale.info["over"] else "davomi yozilmoqda"), "talk", 10.5, "#ffffff", "c", 0)


def prolog(b, tale):
    r = random.Random(f"prolog:{tale.season}")
    b.story({"head": "Muqaddima", "tone": "#a4591c", "sub": "Daftarning birinchi beti", "drop": True, "prose": T.PROLOG,
             "rows": [(1, [{"art": "photo", "a": CHEF, "mode": "calm", "mood": "gold", "say": [(0, "Choy sovimasin. Hikoya uzun.", False)]}])], "more": {"art": "alley", "mood": "neon", "a": CHEF, "k": 1}}, r)


def ending(b, tale):
    """Yakun: natijalar, Rikuning oxirgi lavhasi yoki «davomi bor»."""
    from .comic import YELLOW
    info, r = tale.info, random.Random(f"yakun:{tale.season}")
    res = info["results"]
    if not info["over"]:
        b.splash({"art": "roof", "mood": "dawn", "a": tale.look(tale.boss, other="davomi")}, r, "Davomi bor...", "Mavsum hali tugamadi", "SHU YERGACHA", "Daftarda bo'sh betlar ko'p. Keyingi bobda kimning nomi bo'lishini ko'cha hal qiladi.")
        return
    top = [x for x in res if x["kind"] == "top"]
    if top:
        g, own = top[0]["gang"], lambda x: tale.look(x["gang"], {x["gang"]: x["user_id"]})
        b.splash({"art": "throne", "mood": "gold", "a": own(top[0])}, r, short(g), f"{top[0]['val']}", f"{tale.season}-MAVSUM CHEMPIONI", f"Bir oylik shovqin, yuzlab jang va bitta nom. Daftarimning oxirgi betida u katta harf bilan yozilgan: {short(g)}.")
        p = b.leaf()
        y = b.title_bar(13, "Shon-shuhrat zali", None, GOLD) + 8
        for x in top[:10]:
            k = x["place"]
            p.text(34, y + 17, str(k), "head", 24 if k < 4 else 17, RED if k < 4 else "#7c7263", "c")
            p.text(62, y + 11, short(x["gang"]), "bold", 14 if k < 4 else 12, "#0d0b14")
            p.text(62, y + 23, short(x["val"], 40), "talk", 8.8, "#7c7263")
            if pic := shot(p, own(x)):
                medal(p, 327, y + 12, 12, pic, YELLOW if k == 1 else "#ffffff")
            p.rays([(17, y + 30, 343, y + 30)], "#d6cbb2", .8)
            y += 36
        for x in res:
            if x["kind"] in RESULTS and y < 560:
                y += 17
                p.text(17, y, RESULTS[x["kind"]] + ":", "talk", 9.4, "#7c7263")
                p.text(343, y, f"{short(x['gang'], 20)} · {short(x['val'], 16)}", "bold", 10.6, "#0d0b14", "r")
    art, head, text, say = T.FINAL
    b.story({"head": head, "sub": "Oshxona", "tone": "#a4591c", "prose": text, "rows": [(1, [RIKU_CELL | {"art": art, "mood": "dawn", "say": [(0, say, False)]}])], "more": {"art": "alley", "mood": "dawn"} | RIKU_CELL}, r)
    b.splash({"art": "roof", "mood": "night", "a": RIKU_CELL["a"]}, r, "Tamom", "Bu kitobdagi janglar rostdan ham o'yinda bo'lgan", f"{tale.season}-MAVSUM", "Ko'chalar yana bo'sh. Daftar yana yangi. Keyingi kitobda sening noming ham bo'lsin. " + info.get("link", ""))


def sample(gang, uid, photos) -> bytes:
    """Sardorning rasmi komiksda qanday chiqishi: ikki betlik namuna."""
    b, r, name = Book(f"Komiksdan namuna: {short(gang)}"), random.Random(uid), short(gang)
    b.p.photos = photos
    me, foe = look(gang) | {"pic": uid}, look("raqib")
    b.story({"head": "Chorrahada", "sub": f"Namuna · {name}", "tone": RED, "drop": True,
             "rows": [(1.25, [{"art": "versus", "mood": "red", "a": me, "b": foe, "say": [(0, r.choice(T.SAY["don_att"]), False), (1, r.choice(T.SAY["don_def"]), False)]}]),
                      (1, [{"art": "brawl", "mood": "neon", "a": me, "b": foe, "boom": "QARS!"}, {"art": "close", "mood": "gold", "a": me, "mode": "calm", "say": [(0, r.choice(T.SAY["win"]), False)]}])],
             "prose": [f"Bu hali bo'lgani yo'q. Lekin daftarimda bo'sh bet ko'p, {name} sardorining yuzini esa endi taniyman."]}, r)
    b.splash({"art": "throne", "mood": "gold", "a": me}, r, name, "Namuna", "TOKIO DONI?", "Taxtga o'tirsangiz, mavsum kitobida shunday betingiz bo'ladi.")
    return b.p.output()
