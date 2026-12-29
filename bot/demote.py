"""📉 O'yinchini foizga pasaytirish: xato orqali katta foyda olganlar uchun (admin kartasidan)."""
from . import bank, db, game, progress
from .data import *  # noqa: F401,F403
from .ui import grid

PERCENTS = (10, 20, 30, 50)
PARTS = {"p": "👥 Odamlar", "x": "✨ Obro'", "y": "💴 Pul", "f": "🍙 Oziq", "b": "🏍 Mototsikl", "r": "🥊 Arena"}
FREE = "('home','guard','hospital','jail')"      # jang, ish va chegaradagilarga tegilmaydi
_done: dict[int, int] = {}       # {uid: necha marta pasaytirilgan} — tugma ikki marta bosilsa, ikki marta ayrilmaydi


def stamp(uid) -> int:
    return _done.get(uid, 0)


def done(uid) -> None:
    _done[uid] = stamp(uid) + 1


def part(n, pct) -> int:
    """n ning pct foizi, eng yaqin butun songa."""
    return int((n * pct + 50) // 100)


async def _people(uid, pct) -> dict:
    """{tur: nechta ketadi} — har turdan teng ulushda, to'dada kamida START_MEMBERS kishi qoladi."""
    rows = await db.all(f"SELECT type, COUNT(*) c, SUM(status IN {FREE}) f FROM members WHERE owner_id=? AND secret=0 GROUP BY type", uid)
    total = sum(r["c"] for r in rows)
    k = min(max(1, part(total, pct)), total - START_MEMBERS)
    if k <= 0:
        return {}
    out = {r["type"]: min(r["f"], r["c"] * pct // 100) for r in rows}
    # yaxlitlashdan qolgani: ulushi eng ko'p kesilgan turdan (teng bo'lsa — kuchlisidan)
    while sum(out.values()) < k:
        more = [r for r in rows if out[r["type"]] < r["f"]]
        if not more:
            break
        t = max(more, key=lambda r: (r["c"] * pct / 100 - out[r["type"]], UNITS[r["type"]]["price"]))["type"]
        out[t] += 1
    while sum(out.values()) > k:        # kichik to'dada START_MEMBERS kishi qolsin
        out[max(out, key=lambda t: (out[t], -UNITS[t]["price"]))] -= 1
    return {t: n for t, n in out.items() if n}


async def plan(uid, pct) -> dict:
    """Nima qanchaga kamayadi. {qism: (hozir, ayriladi)} va tafsilotlar."""
    p = await game.get_player(uid)
    dep = await bank.get(uid, "dep")
    people, free = await _people(uid, pct), await game.free_bikes(p)
    bikes = {k: min(free[k], part(p["bikes_" + k], pct)) for k in BIKES}
    food = {k: part(max(0, p[k]), pct) for k in ("food", "stock")}
    yuan = {k: part(max(0, p[k]), pct) for k in ("yuan", "safe")}
    cut = {"dep": part(dep["amount"], pct) if dep else 0, "due": part(dep["due"], pct) if dep else 0}
    return {"people": people, "bikes": bikes, "food": food, "yuan": yuan, "dep": cut, "sum": {
        "p": (await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=0", uid), sum(people.values())),
        "x": (p["xp"], part(p["xp"], pct)),
        "y": (p["yuan"] + p["safe"] + (dep["amount"] if dep else 0), sum(yuan.values()) + cut["dep"]),
        "f": (int(max(0, p["food"])) + p["stock"], sum(food.values())),
        "b": (sum(p["bikes_" + k] for k in BIKES), sum(bikes.values())),
        "r": (p["arena"], part(max(0, p["arena"] - 1000), pct))}}


@db.whole
async def apply(uid, pct, parts) -> dict:
    """Pasaytiradi. {qism: (oldin, keyin)} — faqat o'zgarganlari."""
    await game.consume_food(uid)         # shu paytgacha yeyilgan oziq eski odam soni bilan hisoblansin
    d = await plan(uid, pct)
    if "p" in parts:
        for t, n in d["people"].items():
            await db.run(f"DELETE FROM members WHERE id IN (SELECT id FROM members WHERE owner_id=? AND type=? AND secret=0 AND status IN {FREE} "
                         "ORDER BY status='guard', id LIMIT ?)", uid, t, n)
    if "x" in parts:
        await db.run("UPDATE players SET xp=MAX(0, xp-?), week_xp=MAX(0, week_xp-?) WHERE user_id=?", d["sum"]["x"][1],
                     part((await game.get_player(uid))["week_xp"], pct), uid)
    if "y" in parts:
        await db.run("UPDATE players SET yuan=MAX(0, yuan-?), safe=MAX(0, safe-?) WHERE user_id=?", d["yuan"]["yuan"], d["yuan"]["safe"], uid)
        await db.run("UPDATE bank SET amount=amount-?, due=due-? WHERE user_id=? AND kind='dep'", d["dep"]["dep"], d["dep"]["due"], uid)
    if "f" in parts:
        await db.run("UPDATE players SET food=MAX(0, food-?), stock=MAX(0, stock-?) WHERE user_id=?", d["food"]["food"], d["food"]["stock"], uid)
    if "b" in parts:
        for k, n in d["bikes"].items():
            await db.run(f"UPDATE players SET bikes_{k}=MAX(0, bikes_{k}-?) WHERE user_id=?", n, uid)
    if "r" in parts:
        await db.run("UPDATE players SET arena=arena-? WHERE user_id=?", d["sum"]["r"][1], uid)
    await db.after(done, uid)
    return {k: (a, a - n) for k, (a, n) in d["sum"].items() if k in parts and n}


def lines(changes) -> str:
    out = []
    for k, (a, b) in changes.items():
        s = f"{PARTS[k]}: {game.num(a)} → <b>{game.num(b)}</b>"
        if k == "x" and progress.level_of(a) != progress.level_of(b):
            s += f" ({progress.level_of(a)} → {progress.level_of(b)}-daraja)"
        out.append(s)
    return "\n".join(out)


async def view(uid, gang, pct):
    s = (await plan(uid, pct))["sum"]
    ch = {k: (a, a - n) for k, (a, n) in s.items() if n}
    cb = lambda what: f"ap:{uid}:dn-{pct}-{what}-{stamp(uid)}"
    text = (f"📉 <b>{gang}</b> — {pct}% pasaytirish\n\nHozir → keyin:\n" + (lines(ch) or "Pasaytiradigan narsa yo'q.")
            + "\n\n💴 Pulga safe va omonat, 🍙 oziqqa ombor ham kiradi.\n"
              "Ko'chalar, mashg'ulot, palatalar va VIP qoladi. Jang, ish yoki chegaradagi odamlarga tegilmaydi.\n"
              "⚠️ Ortga qaytarib bo'lmaydi.")
    one = [(f"{PARTS[k]}", cb(k)) for k in ch]
    return text, ([[(f"📉 Hammasini −{pct}%", cb("a"))]] if ch else []) + ([[("Faqat bittasini 👇", "noop")]] if len(ch) > 1 else []) \
        + (grid(one) if len(ch) > 1 else []) \
        + [[(f"{'• ' if n == pct else ''}{n}%", f"ap:{uid}:dn-{n}") for n in PERCENTS], [("⬅️ Kartaga qaytish", f"ap:{uid}:view")]]
