"""⚔️ Jang hisob-kitobi. Bazaga tegmaydi: safni oladi, kim yutgani va kim yiqilganini hisoblaydi. Sonlari — data.py da.

Jangchi: {'type','atk','mult','hp','max','def','agi'}; personajda yana 'hero' va 'iq' bor.
  zarbasi  = atk × mult (mashg'ulot, mototsikl, ko'cha darajasi, personaj buffi shu yerda yig'iladi)
  chidami  = jon × (100 + himoya) / 100 ÷ (1 − chaqqonlik / 200)
  kuchi    = √(zarba × chidam)
Jang qisqa qadamlar bilan hisoblanadi. Har qadamda hamma tomon bir vaqtda uradi:
  zarar = urayotganlar soni × zarba × tur ustunligi ÷ nishonning himoyasi va chaqqonligi,
  zarar raqib safiga odam soniga qarab taqsimlanadi, yiqilganlar keyingi qadamda urmaydi.
Jang qizigach personajlarning skillari yonadi (ignite): safi qattiqroq uradi va kamroq zarar ko'radi.
IQ si raqibnikidan baland personaj kuchsizroq safda ham yutish yo'lini topishi mumkin (outwit).
Shuning uchun son ustunligi, to'g'ri tanlangan tur va har bir buff natijaga aynan o'z ulushicha ta'sir qiladi."""
import math
import random

from .data import (ADV_MULT, BATTLE_BREAK, BATTLE_CHASE, BATTLE_LUCK, BATTLE_REACH, BATTLE_STEP, BEATS, DEATH_BASE, DEATH_LOSER, DEATH_MAX,
                   DEATH_MIN, HERO_IQ_BOOST, HERO_IQ_CHANCE, HERO_IQ_MAX, HERO_IQ_PLAIN, HERO_IQ_REACH, HERO_IQ_WIN, HERO_SKILL_AT, HERO_WEIGHT, SIEGE_BONUS, SIEGE_DOWN_MAX, SIEGE_HP_PER_DOWN, SIEGE_ROUNDS)


# ------------------------------------------------------------------ kuch
def strength(atk, hp, df, agi) -> float:
    """Zarba va chidamning umumiy qiymati (talaba ≈ 70). N ta teng jangchining kuchi — shuning N barobari."""
    return (atk * hp * (100 + df) / (1 - agi / 200)) ** 0.5 / 6.87


def unit_strength(u) -> float:
    return strength(u["atk"] * u["mult"], u["max"], u["def"], u["agi"])


def side_power(units) -> float:
    return sum(map(unit_strength, units))


def attack(units) -> float:
    return sum(u["atk"] * u["mult"] for u in units)


def endurance(units) -> float:
    return sum(u["max"] * (100 + u["def"]) / 100 / (1 - u["agi"] / 200) for u in units)


# ------------------------------------------------------------------ saf: bir xil jangchilar bitta guruh
class Group:
    __slots__ = ("men", "type", "hero", "weight", "atk", "hp", "soft", "agi", "n", "dealt", "led", "hot", "cool", "aura")

    def __init__(self, men):
        u = men[0]
        self.men, self.type, self.hero = men, u["type"], u.get("hero")
        self.weight = HERO_WEIGHT if self.hero else 1       # personaj oldinda turadi: unga ko'proq odam tashlanadi
        self.atk, self.hp = u["atk"] * u["mult"], u["max"]
        self.agi = u["agi"] / 200
        self.soft = (1 - self.agi) * 100 / (100 + u["def"])     # zarbaning nishonga yetib boradigan qismi
        self.n = float(len(men))
        self.led = u.get("led", ())                          # safini boshqarayotgan, skilli ochiq personajlar
        self.hot = self.cool = 1.0                           # yongan skillar: zarbasi va ko'radigan zarari shuncha barobar
        self.aura = u.get("aura", (1.0, 1.0))                # jang o'rtasida ketadigan personajlar bergan (zarba, jon) buffi
        self.dealt = {}                                      # {raqib tomoni: unga yetkazilgan zarar}


def groups(units) -> list:
    out = {}
    for u in units:
        if u["hp"] > 0:
            out.setdefault((u["type"], u["mult"], u["max"], u["atk"], u["def"], u.get("led", ()), id(u) if u.get("hero") else 0), []).append(u)
    return [Group(m) for m in out.values()]


def size(gs) -> float:
    return sum(g.n * g.weight for g in gs)


def ignite(gs) -> None:
    """Oyoqda turgan personajlarning skillari safiga ta'sir qiladi. Personaj yiqilsa, skilli o'chadi."""
    on = {g.men[0]["tag"]: g.men[0]["skill"] for g in gs if g.hero and g.n >= 0.5 and "skill" in g.men[0]}
    for g in gs:
        g.hot = g.cool = 1.0
        for t in g.led:
            if t in on:
                g.hot += on[t][1] / 100
                g.cool *= 1 - on[t][2] / 100
        if g.hero and g.men[0].get("tag") in on:
            g.hot *= on[g.men[0]["tag"]][3]


def beats(a, b) -> bool:
    return a is not None and BEATS.get(a) == b


def matchup(sides) -> list:
    """Har tomon kuchining tur ustunligi hisobiga oshishi (1.0 — ustunlik yo'q)."""
    gs = [groups(s) for s in sides]
    out = []
    for i, mine in enumerate(gs):
        foes = [g for j, s in enumerate(gs) if j != i for g in s]
        a, f = sum(g.n * g.atk for g in mine), size(foes)
        out.append(math.sqrt(sum(g.n * g.atk * b.n * b.weight * (ADV_MULT if beats(g.type, b.type) else 1) for g in mine for b in foes) / (a * f))
                   if a and f else 1.0)
    return out


def iq_chance(iq, foe) -> float:
    """Yutish yo'lini topish ehtimoli (0–1)."""
    return max(0.0, min(HERO_IQ_MAX, (iq - foe) * HERO_IQ_CHANCE)) / 100


def outwit(sides, G, rng) -> list:
    """🧠 Kuchi kam, lekin IQ si baland tomonlar topgan yo'l: [(tomon, personaj, IQ, necha barobar kuchaydi)]."""
    best = [max(((g.men[0].get("iq", 0), g.hero) for g in gs if g.hero), key=lambda x: x[0], default=(HERO_IQ_PLAIN, None)) for gs in G]
    if not any(h for _, h in best):
        return []
    power, out = [_left(gs) * e for gs, e in zip(G, matchup(sides))], []
    for i, (iq, h) in enumerate(best):
        rest = [j for j, gs in enumerate(G) if j != i and gs]
        if not h or not rest:
            continue
        foe, smart = max(power[j] for j in rest), max(HERO_IQ_PLAIN, *(best[j][0] for j in rest))
        if HERO_IQ_REACH * foe <= power[i] < foe and (p := iq_chance(iq, smart)) and rng.random() < p:
            out.append((i, h, iq, min(HERO_IQ_BOOST, HERO_IQ_WIN * foe / power[i])))
    return out


# ------------------------------------------------------------------ jang
def leave(gs) -> tuple:
    """Vaqti cheklangan personajlar ketadi: (qolganlar, ketganlar). Ular bergan buff ham o'zi bilan ketadi."""
    gone = [g for g in gs if g.hero and g.men[0].get("till")]
    for g in gs if gone else ():
        g.atk, g.hp = g.atk / g.aura[0], g.hp / g.aura[1]
    return [g for g in gs if g not in gone], gone


def simulate(sides, rng=random, luck=BATTLE_LUCK):
    """sides: 2 yoki undan ko'p tomon. (g'olib raqami, statistika). Yiqilganlarning 'hp' si 0 bo'ladi.
    Uch va undan ko'p tomonda hamma hammaga qarshi. Safining BATTLE_BREAK qismi qolgan tomon qochadi."""
    G = [groups(s) for s in sides]
    start = [size(gs) for gs in G]
    mood = [rng.uniform(1 - luck, 1 + luck) for _ in G]
    tricks = outwit(sides, G, rng)
    wit = [next((k for i, _, _, k in tricks if i == n), 1.0) for n in range(len(G))]      # topilgan yo'l: qattiqroq uradi va kamroq zarar ko'radi
    alive = [i for i, gs in enumerate(G) if gs]
    fought = len(alive) > 1
    time = hits = dodges = adv = 0.0
    skilled = [[g for g in gs if "skill" in g.men[0]] for gs in G]        # skilli ochiq personajlar
    fire, skills = False, []
    timed = {i for i, s in enumerate(sides) if any(u.get("till") for u in s)}        # vaqti cheklanganlari bor tomonlar
    away, half = {}, None
    fled, trace = [], [[_left(gs) for gs in G]] if fought else []        # trace — har qadamda qolgan kuch (jonli jang uchun)
    while len(alive) > 1:
        W = {i: size(G[i]) for i in alive}
        if any(skilled) and (fire or any(W[i] <= start[i] * (1 - HERO_SKILL_AT) for i in alive)):
            if not fire:
                fire, skills = True, [(i, g.hero) for i in alive for g in skilled[i] if g.n >= 0.5]
            for i in alive:
                ignite(G[i])
        total = sum(W.values())
        blows = []                                 # (zarba beruvchi guruh, raqib tomoni, nishon guruh, zarar/raund)
        pain = dict.fromkeys(alive, 0.0)
        swing = dodge = good = 0.0
        for i in alive:
            foe = total - W[i]
            # bitta raqibni bir vaqtda ko'pi bilan BATTLE_REACH kishi ura oladi — orqadagilar navbat kutadi
            reach = min(1.0, BATTLE_REACH * foe / W[i])
            for a in G[i]:
                if a.n <= 0:
                    continue
                swing += a.n * reach
                for j in alive:
                    if j == i:
                        continue
                    for b in G[j]:
                        if b.n <= 0:
                            continue
                        men = a.n * reach * b.n * b.weight / foe
                        plus = beats(a.type, b.type)
                        dmg = men * a.atk * a.hot * mood[i] * wit[i] / wit[j] * b.soft * b.cool * (ADV_MULT if plus else 1)
                        blows.append((a, j, b, dmg))
                        pain[j] += dmg
                        dodge += men * b.agi
                        good += men if plus else 0
        dt = min(BATTLE_STEP * sum(g.n * g.hp for g in G[j]) / p for j, p in pain.items() if p > 0)
        for a, j, b, dmg in blows:
            b.n -= dmg * dt / b.hp
            a.dealt[j] = a.dealt.get(j, 0.0) + dmg * dt
        for i in alive:
            for g in G[i]:
                g.n = max(0.0, g.n)
        time, hits, dodges, adv = time + dt, hits + swing * dt, dodges + dodge * dt, adv + good * dt
        trace.append([_left(gs) if i in alive else 0.0 for i, gs in enumerate(G)])
        if timed and any(size(G[i]) <= start[i] * (1 + BATTLE_BREAK) / 2 for i in alive):         # jang yarmi: tomonlardan biri yengilishigacha bo'lgan yo'lning yarmini o'tdi
            for i in timed:
                G[i], away[i] = leave(G[i])
                start[i] -= sum(g.weight for g in away[i])           # ketgani talafot emas
            timed, half = set(), len(trace) - 1
        broken = [i for i in alive if size(G[i]) < start[i] * BATTLE_BREAK]
        if len(broken) == len(alive):              # bir vaqtda sindi — ko'proq kuchi qolgani maydonda qoladi
            broken.remove(max(broken, key=lambda i: _left(G[i])))
        fled += broken
        alive = [i for i in alive if i not in broken]
        for i in broken:                           # qochganlarni quvish: g'olib qancha ustun bo'lsa, shuncha kam odam qutuladi
            top = max(_left(G[j]) for j in alive)
            caught = BATTLE_CHASE * max(0.0, 1 - _left(G[i]) / top) if top else 0
            for g in G[i]:
                g.n *= 1 - caught
    w = alive[0] if alive else len(sides) - 1
    for i, gs in away.items():                     # ketguncha yiqitganlari hisobida qoladi
        G[i] += gs
    if fought:
        for j, gs in enumerate(G):
            _fall(gs, j == w, rng)
            _credit(G, j, rng)
    return w, {"rounds": max(1, math.ceil(time)), "hits": round(hits), "dodges": round(dodges), "adv": round(adv), "fled": fled, "trace": trace, "skills": skills, "tricks": tricks, "half": half}


def _left(gs) -> float:
    return math.sqrt(sum(g.n * g.atk for g in gs) * sum(g.n * g.hp / g.soft for g in gs))


def _fall(gs, won, rng) -> None:
    """Hisoblangan talofatni odamlarga bo'ladi: jami soni aniq, guruhlarga ulushiga qarab."""
    men = [g for g in gs if not g.hero]
    lost = {id(g): len(g.men) - g.n for g in men}
    total = math.floor(sum(lost.values()) + 0.5)
    heroes = [g for g in gs if g.hero]
    for g in heroes:                               # jonining yarmidan ko'pini yo'qotgan personaj yiqiladi
        g.men[0]["left"] = g.n                     # qolgan joni (0–1): keyingi jangga shu bilan boradi
        if g.n < 0.5 and not (won and not men and g is max(heroes, key=lambda x: x.n)):
            g.men[0]["hp"] = 0
    if won and not any(g.men[0]["hp"] > 0 and not g.men[0].get("till") for g in heroes):
        total = min(total, sum(len(g.men) for g in men) - 1)
    take = {k: math.floor(x) for k, x in lost.items()}
    rng.shuffle(men)
    men.sort(key=lambda g: take[id(g)] - lost[id(g)])          # kasr qismi kattasi birinchi
    for g in men:
        if sum(take.values()) >= total:
            break
        if take[id(g)] < len(g.men):
            take[id(g)] += 1
    for g in men[::-1]:
        while sum(take.values()) > total and take[id(g)]:
            take[id(g)] -= 1
        for u in rng.sample(g.men, take[id(g)]):
            u["hp"] = 0


def _credit(G, j, rng) -> None:
    """Yiqilganlar kimning hisobiga: yetkazilgan zararga qarab."""
    down = sum(1 for g in G[j] for u in g.men if u["hp"] <= 0)
    src = [(g, g.dealt[j]) for i, gs in enumerate(G) if i != j for g in gs if g.dealt.get(j)]
    if down and src:
        for g in rng.choices([g for g, _ in src], [d for _, d in src], k=down):
            u = rng.choice(g.men)
            u["kills"] = u.get("kills", 0) + 1


# ------------------------------------------------------------------ to'siq va talofat
def siege(att_u, hp):
    """To'siqni buzish. (buzildimi, berilgan zarar, to'siqda yiqilganlar soni)"""
    dealt = SIEGE_ROUNDS * sum(u["atk"] * u["mult"] * SIEGE_BONUS.get(u["type"], 1.0) for u in att_u)
    # katta olomon to'siqni tez ag'daradi — shuning uchun kam odam yo'qotadi
    effort = min(1.0, 0.25 + hp / max(1, dealt))
    down = min(int(len(att_u) * SIEGE_DOWN_MAX), int(hp / SIEGE_HP_PER_DOWN * effort))
    return dealt >= hp, min(dealt, hp), down


def death_rate(own, foe, won) -> float:
    """Yiqilganlarning halok bo'lish ulushi: raqib qancha kuchli bo'lsa, shuncha ko'p odam o'ladi."""
    return min(DEATH_MAX, max(DEATH_MIN, DEATH_BASE * (foe / max(1, own)) ** 0.5 + (0 if won else DEATH_LOSER)))
