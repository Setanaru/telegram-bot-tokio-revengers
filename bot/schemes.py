"""🗺 Kisakining rejalari (faqat bosh admin ko'radi). Sheriklar tayyor bo'lgach, har urushga boshqa reja tuziladi.

Reja — vaqtli qadamlar: razvedka, pora, yolg'on xat, aldamchi bezorilar, zarba, ikkinchi zarba. Admin istagan qadamni oldinga surishi, o'chirishi yoki darhol bajarishi mumkin.
Kisaki holatida turadi: s["scheme"] = {"key", "war", "end", "steps": [{"k", "b", "at", "till", "st": wait|done|skip|off, "say"}], "feint": xatda aytilgan ko'cha, "base": razvedkadagi taxt himoyasi}.
Pora alohida: settings.kis_bribes = {"don", "war", "end", "men": {uid: {"st": offer|in|no|tell|late|broke|paid, "half"}}}, chunki Don almashsa ham hisob-kitob urush tugagach qilinadi."""
import json
import logging
import math
import random
from typing import NamedTuple

from . import db, game, heroes, msg, qamal, warplan
from .config import ATTACK_TRAVEL_MINUTES
from .data import *  # noqa: F401,F403
from .kisaki_text import AGAIN, ANON, BRIBE_BTN, BRIBE_SAY, BRIBES, CALMS, LETTERS, LOYAL
from .progress import add_xp, local

log = logging.getLogger(__name__)
now, esc, money, num = game.now, game.esc, game.money, game.num
MIN = 60


class Plan(NamedTuple):
    name: str
    about: str
    way: str                # zarba tartibi (kisaki_text.WAYS)
    steps: tuple            # (qadam, "s" — urush boshidan yoki "e" — oxiridan, necha daqiqa, [qulay paytni oxiridan shuncha daqiqagacha kutadi])
    pay: bool = False       # kuchi ortib qolsa, avval rad etganlardan qasos


PLANS = {
    "tuzoq": Plan("🪤 Tuzoq", "Donga yolg'on xat boradi va bir ko'chasiga bezorilar chiqadi. U odamini o'sha yoqqa yig'ganda hamma sherik birga taxtga bostirib kiradi.", "tuzoq",
                  (("scout", "s", -60), ("letter", "s", -20), ("bait", "s", 5), ("strike", "s", 10), ("again", "", 0))),
    "yolgiz": Plan("🏝 Yolg'iz Don", "Ittifoqdoshlarining biriga pul taklif qiladi, qolganini o'z ko'chasida band qiladi. Don yordamsiz qolganda uradi.", "birdan",
                   (("bribe", "s", -240), ("scout", "s", -60), ("tie", "s", 8), ("strike", "s", 12), ("again", "", 0)), True),
    "soya": Plan("🌑 Soya", "Urush ochilgach ham jim turadi. Taxt himoyasi siyraklashsa, Donning odami tarqalsa yoki u botdan chiqsa, o'sha zahoti uradi.", "taxt",
                 (("scout", "s", -60), ("strike", "s", 20, 60), ("again", "", 0))),
    "tun": Plan("🕯 So'nggi soat", "Donga «bugun hech kim kelmaydi» deb yozadi. Hamma charchab, tinchlangan oxirgi soatda butun kuchi bilan taxtga boradi.", "taxt",
                (("scout", "s", -60), ("calm", "s", 25), ("strike", "e", -65))),
    "tolqin": Plan("🌊 To'lqin", "Urush ochilishi bilan uradi. Qaytarilsa, himoya tiklanmasdan, yangi odam qo'shib yana uradi.", "aldov",
                   (("scout", "s", -60), ("strike", "s", 1), ("again", "", 0)), True),
}
STEPS = {
    "scout": ("🔎 Razvedka", "Taxt, ko'chalar va ittifoq kuchini sanab, hisobotini sizga yozadi."),
    "bribe": ("💴 Pora", f"Donning eng kuchli {KIS_BRIBES} ta ittifoqdoshiga notanish raqamdan pul taklif qiladi: urushda Donga yordam bermasa, yarmi hozir, yarmi keyin. U Donga aytib qo'yishi ham mumkin."),
    "letter": ("✉️ Yolg'on xat", "Donga bitta ko'chasiga hujum bo'lishini yozadi. Shovqinli aldamchi zarba aynan o'sha yerga boradi."),
    "calm": ("🕊 Tinchlantirish", "Donga bugun hujum bo'lmasligini yozadi."),
    "bait": ("🥷 Aldamchi bezorilar", f"Donning {KIS_BAITS} tagacha ko'chasiga oddiy bezorilardek ko'rinadigan guruh chiqadi: odamini taxtdan chalg'itadi."),
    "tie": ("⛓ Ittifoqni band qilish", f"Pora olmagan {KIS_TIES} tagacha kuchli ittifoqdoshining ko'chasiga bezorilar chiqadi: Donga yordamga qo'li tegmaydi."),
    "strike": ("⚔️ Asosiy zarba", f"Sheriklarga tayyorgarlik xabari boradi, {KIS_PREP_MIN} daqiqadan keyin nishoni aytilmagan tugma. Taxtga hamma birga, bitta tomon bo'lib kiradi."),
    "again": ("🔁 Ikkinchi zarba", f"Birinchisi qaytarilsa va urush tugashiga kamida {KIS_AGAIN_MIN} daqiqa bo'lsa, sheriklarga odam qo'shib, yana taxtga yuboradi."),
}


def plan_of(s):
    return PLANS.get(((s or {}).get("scheme") or {}).get("key"))


def lead() -> int:
    """Zarba urush tugashidan kamida necha soniya oldin boshlanadi: tayyorgarlik, yo'l va jangga yetadigan vaqt."""
    return (KIS_STRIKE_MIN + max(0, WAR_TRAVEL_MIN - 5)) * MIN


# ------------------------------------------------------------------ kuchlar hisobi
def men(p, counts) -> list:
    return [game.make_unit({"id": 0, "owner_id": 0, "type": u}, 1.0, p) for u, n in counts.items() for _ in range(n)]


async def walls(t) -> tuple:
    """Ko'cha himoyasi: (jangchilari, to'sig'ining taxminiy kuchi)."""
    return (await game.defenders(t))[0], t["barricade_hp"] * KIS_WALL


def odds(att, wall) -> float:
    """Hujumchilar himoyadan necha barobar kuchli (tur ustunligi bilan). 1.05 dan yuqorisi — deyarli aniq g'alaba."""
    units, hp = wall
    a, d = game.matchup([att, units]) if att and units else (1, 1)
    return game.side_power(att) * a / max(1, game.side_power(units) * d + hp)


def times(x) -> str:
    """Necha barobar: himoyasi yo'q taxtda son ma'nosiz katta chiqmasin."""
    return f"{x:.1f}" if x < 10 else "10+"


async def crew(don) -> list:
    """Donga hujum qila oladigan sheriklar: o'zi ham, kapitanlari ham emas."""
    from . import kisaki
    return [d for d in await kisaki.partners() if d["user_id"] != don and d["commander_id"] != don]


async def fist(don, plus=None) -> float:
    """Sheriklarning uydagi hamma odami birga taxt himoyasidan necha barobar kuchli. plus — har biriga qo'shiladigan odam."""
    all_ = []
    for d in await crew(don):
        home = await game.home_counts(d["user_id"])
        all_ += men(await game.get_player(d["user_id"]), {u: home[u] + (plus or {}).get(u, 0) for u in UNITS})
    return odds(all_, await walls(await game.get_hq()))


async def main_type(guards=None) -> str:
    """Taxt (yoki berilgan) qo'riqchilarining eng ko'p turiga qarshi ustun tur. Qo'riqchi bo'lmasa — Donning hamma odamiga qarab, u ham bo'lmasa ''."""
    hq = await game.get_hq()
    if guards is None:
        guards = await game.guards_at(hq["id"]) or await db.all("SELECT type FROM members WHERE owner_id IS ? AND secret=0", hq["owner_id"])
    have = game.count_members(guards)
    top = max(have, key=have.get)
    return next(u for u, v in BEATS.items() if v == top) if have[top] else ""


async def squad(n) -> dict:
    """Taxt himoyasiga qarshi tanlangan n kishi: to'rtdan uch qismi ustun tur."""
    from .raiders import compose
    main = await main_type()
    if not main or n < 4:
        return compose(n)
    k = round(n * 0.75)
    return {main: k, "mopedchi" if main == "kaltakchi" else "kaltakchi": n - k}


async def assign(don, way="birdan", feint=0) -> tuple:
    """Kim qayerga, qachon va nechta odam bilan: ([(uid, tid, necha soniyadan keyin, {tur: soni} yoki None — uydagi hamma)], taxtdagi ustunlik).
    Taxtga hamma sherik bir vaqtda boradi va bitta tomon bo'lib urishadi. Ko'chalarga taxtga yetganidan ortgani yuboriladi, har biriga bitta sherik. way — kisaki_text.WAYS."""
    who = {d["user_id"]: await game.get_player(d["user_id"]) for d in await crew(don)}
    if not who:
        return [], 0.0
    home = {u: await game.home_counts(u) for u in who}
    left, hq, soon = {u: dict(c) for u, c in home.items()}, await game.get_hq(), now() + KIS_PREP_MIN * MIN
    throne = await walls(hq)
    edge = lambda: odds([x for u in who for x in men(who[u], left[u])], throne)
    strong = edge()
    shield = (await game.get_player(don))["shield_until"] > soon            # bunday himoya faqat chorrahaga tegishli emas
    streets = [] if shield else [(t, await walls(t)) for t in await game.territories_of(don) if not t["special"] and t["shield_until"] <= soon]
    streets.sort(key=lambda x: (x[0]["id"] != feint, game.side_power(x[1][0]) + x[1][1]))
    jobs = []           # (kim, ko'cha, odami)
    part = lambda u, k: {x: min(left[u][x], math.ceil(n * k)) for x, n in home[u].items()}

    def send(u, t, units):
        jobs.append((u, t["id"], units))
        for x, n in units.items():
            left[u][x] -= n
    if streets and streets[0][0]["id"] == feint:        # xatda aytilgan ko'cha: maqsad yutish emas, Donning ko'zini o'sha yerga burish
        send(u := max(who, key=lambda u: sum(left[u].values())), streets.pop(0)[0], part(u, KIS_FEINT))
    for t, wall in streets:
        best = None
        for u in who:
            busy = sum(j[0] == u for j in jobs)
            if busy >= ATTACKS_MAX - 1:
                continue
            for k in KIS_SHARES:
                units = part(u, k)
                if sum(units.values()) >= min(5, sum(left[u].values())) and odds(men(who[u], units), wall) >= KIS_STREET_EDGE:
                    best = min(best or (9, 0, 0), (busy, game.force(who[u], units), u))
                    pick = units if best[2] == u else pick
                    break
        if not best:
            continue
        u, was = best[2], dict(left[best[2]])
        send(u, t, pick)
        if strong >= KIS_HOPE and edge() < KIS_EDGE:          # taxtga yetmay qoladi: bu ko'chaga tegmaydi
            jobs.pop()
            left[u] = was
    if streets and not jobs:            # hech bo'lmasa bitta aldamchi zarba
        send(u := max(who, key=lambda u: sum(left[u].values())), streets[0][0], part(u, KIS_FEINT))
    n = len(jobs)
    late = n // 2 if way == "aldov" else 0
    first = 0 if way == "taxt" else KIS_FEINT_MIN if way == "tuzoq" and n else KIS_HQ_MIN + (KIS_WAVE_MIN if late else 0)
    wave = lambda i, tid: KIS_WAVE_MIN if late and i >= n - late else first if way == "tuzoq" and i else 0
    out = [(u, tid, wave(i, tid) * MIN, units) for i, (u, tid, units) in enumerate(jobs)]
    if strong >= KIS_HOPE or not out:
        out += [(u, hq["id"], first * MIN, None) for u in who]
    return out, strong


async def top_up(s, don) -> dict:
    """Taxt himoyasiga kuch yetmasa, har sherikka qo'shiladigan odam ({} — kerak emas). Chegarasi har urinishda oshadi."""
    from . import kisaki
    who = await crew(don)
    main = await main_type()
    if not who or not main:
        return {}
    return await enough(don, round(kisaki.gift(s) * KIS_EXTRA * (s["tries"] + 1)))


async def enough(don, most, least=0) -> dict:
    """Taxtga ustunlik (KIS_EDGE) beradigan eng oz qo'shimcha; yetmasa — most."""
    for n in range(least, most + 1, max(1, most // 8)):
        plus = await squad(n) if n else {}
        if await fist(don, plus) >= KIS_EDGE:
            return plus
    return await squad(most) if most else {}


# ------------------------------------------------------------------ ittifoq
async def allies(don) -> list:
    """Donning faol ittifoqdoshlari, kuchlisidan boshlab. Kisakining sheriklari kirmaydi."""
    p = await game.get_player(don)
    return await db.all(f"SELECT p.*, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0 AND m.status IN ('home','guard')) pw FROM players p "
                        "WHERE p.commander_id=? AND p.user_id!=? AND p.banned=0 AND p.last_seen>? AND NOT EXISTS(SELECT 1 FROM kisaki_deals d WHERE d.user_id=p.user_id AND d.state='in') "
                        "ORDER BY pw DESC, p.user_id", p["commander_id"], don, now() - KIS_ACTIVE_DAYS * 86400) if p and p["commander_id"] else []


async def bribes() -> dict:
    return json.loads(await db.get_setting("kis_bribes") or "{}")


async def keep_bribes(b) -> None:
    await db.set_setting("kis_bribes", json.dumps(b) if b else "")


async def helping(uid, don) -> int:
    """Shu sardorning Don hududlarida turgan yigitlari."""
    return await db.val("SELECT COUNT(*) FROM members m JOIN territories t ON t.id=m.territory_id WHERE m.owner_id=? AND m.status='guard' AND t.owner_id=?", uid, don)


@db.tagged("kisaki")
@db.whole
async def bribed(bot, uid, act) -> str:
    """Ittifoqdoshning javobi: yes, no yoki tell — Donga aytib qo'yadi."""
    from . import kisaki
    b = await bribes()
    m = b.get("men", {}).get(str(uid))
    if not m or m["st"] != "offer" or now() >= b["war"]:
        return BRIBE_SAY["gone"]
    p, don = await game.get_player(uid), await game.get_player(b["don"])
    m["st"] = {"yes": "in", "tell": "tell"}.get(act, "no")
    await keep_bribes(b)
    if act == "yes":
        await game.add_yuan(uid, m["half"])
    elif act == "tell":
        await add_xp(uid, KIS_LOYAL_XP)
        await msg.notify(bot, b["don"], LOYAL.format(gang=esc(p["gang"]), street=DON_STREET[1]))
    await kisaki.tell_admins(bot, {"yes": f"💴 <b>{esc(p['gang'])}</b> porani oldi: {money(m['half'])}. Urushda {esc(don['gang'])}ga yordam bermasligi kerak.",
                                   "tell": f"📣 <b>{esc(p['gang'])}</b> porani rad etib, hammasini Donga aytdi. Don endi ehtiyot bo'ladi."}.get(act, f"✋ <b>{esc(p['gang'])}</b> porani rad etdi."))
    return f"{ANON}\n\n" + BRIBE_SAY[act if act in ("yes", "tell") else "no"].format(half=money(m["half"]), min=KIS_BRIBE_MIN, xp=KIS_LOYAL_XP)


@db.tagged("kisaki")
@db.whole
async def debts(bot) -> None:
    """Pora hisob-kitobi: urushda Donga yordam bergan ikkinchi yarmini olmaydi, va'dasida turganga urush tugagach to'lanadi."""
    from . import kisaki
    b, ts = await bribes(), now()
    if not b or ts < b["war"]:
        return
    fought = int(await db.get_setting("war_start", 0) or 0) >= b["war"] - 30 * MIN
    on, before = await game.war_enabled() and fought, json.dumps(b)
    for u, m in b["men"].items():
        uid = int(u)
        if m["st"] == "offer":
            m["st"] = "late"
            await db.run("UPDATE kisaki_msgs SET del_at=MIN(del_at, ?) WHERE user_id=? AND offer=1", ts, uid)
        elif m["st"] == "in" and on and ts >= b["war"] + KIS_BRIBE_MIN * MIN and await helping(uid, b["don"]):
            m["st"] = "broke"
            await kisaki.whisper(bot, uid, f"{ANON}\n\n{BRIBE_SAY['broke']}")
            if s := await kisaki.state():           # keyingi zarbada uning ko'chasiga ham boradi
                await kisaki.save(s | {"foes": sorted({*s.get("foes", ()), uid})})
            await kisaki.tell_admins(bot, f"💢 <b>{esc((await game.get_player(uid))['gang'])}</b> pulni olib, Donga baribir yordam beryapti. Ikkinchi yarmi berilmaydi.")
    if not on and ts >= b["war"] + 10 * MIN:          # urush tugadi yoki umuman bo'lmadi
        for u, m in b["men"].items():
            if m["st"] == "in" and fought:
                await game.add_yuan(int(u), m["half"])
                await kisaki.whisper(bot, int(u), f"{ANON}\n\n" + BRIBE_SAY["paid"].format(half=money(m["half"])))
        b = {}
    if json.dumps(b) != before:
        await keep_bribes(b)


@db.whole
async def call_off() -> None:
    """Admin hamma rejani to'xtatdi: ko'chadagi guruhlar tarqaladi, pora kelishuvi yopiladi."""
    await db.run("UPDATE raids SET done=1, result='gone' WHERE kind='kis' AND done=0")
    for u, m in (await bribes()).get("men", {}).items():
        if m["st"] == "offer":
            await db.run("UPDATE kisaki_msgs SET del_at=MIN(del_at, ?) WHERE user_id=? AND offer=1", now(), int(u))
    await keep_bribes({})


# ------------------------------------------------------------------ bezorilar
async def spot(uid, skip=(), many=False):
    """Bezorilar chiqadigan tinch ko'cha (yagona ko'chasi borlarga tegilmaydi). many — eng ko'p qo'riqlangani, aks holda eng bo'shi."""
    rows = await db.all("SELECT t.*, (SELECT COUNT(*) FROM members m WHERE m.territory_id=t.id AND m.status='guard') g FROM territories t WHERE t.owner_id=? AND t.special=0 AND t.shield_until<=? "
                        "AND NOT EXISTS(SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) AND NOT EXISTS(SELECT 1 FROM raids r WHERE r.territory_id=t.id AND r.done=0) ORDER BY RANDOM()", uid, now())
    rows = [t for t in rows if t["id"] not in skip]
    return None if not rows or (await game.get_player(uid))["shield_until"] > now() or await game.territory_count(uid) < 2 else (max if many else min)(rows, key=lambda t: t["g"])


@db.whole
async def raid(bot, uid, t, power=0, home="") -> int:
    """Ko'chaga guruh chiqaradi (raids, kind='kis', jangi raiders.roam_step da). home='Kisaki' — qasos, '' — oddiy bezorilardek ko'rinadi. Necha kishi."""
    from .raiders import who
    from .ui import kb
    units, hp = await walls(t)
    guards = await game.guards_at(t["id"])
    main = await main_type(guards) if guards else random.choice(list(UNITS))
    squad_ = qamal.compose(max(power, (game.side_power(units) + hp) * KIS_RAID_EDGE), main, KIS_RAID)
    n, ts = sum(squad_.values()), now()
    r = {"kind": "kis", "home": home}
    await db.run("INSERT INTO raids(units, home, by_uid, at, target, territory_id, arrive_at, created, kind, stage) VALUES(?,?,0,?,?,?,?,?,'kis','go')",
                 json.dumps(squad_), home, ts, uid, t["id"], ts + ATTACK_TRAVEL_MINUTES * MIN, ts)
    icon, name, _ = who(r)
    await msg.notify(bot, uid, (f"{icon} <b>KISAKI QASOS OLMOQCHI!</b>\n\n— Taxtimga qo'l cho'zdingmi? Unda orqangga ham qarab qo'y.\n\n" if home else f"{icon} <b>BEZORILAR KELYAPTI!</b>\n\n")
                     + f"📍 {esc(game.tfull(t))}\n👥 {name}: <b>{n} kishi</b> ({game.count_str(squad_)})\n⏱ {ATTACK_TRAVEL_MINUTES} daqiqadan keyin yetib keladi.\n🛡 Hozir qo'riqda: {len(guards)} kishi\n\n"
                     f"Qo'riqchi yengilsa, ko'chani egallashadi: {ROAM_HOLD_H} soat ichida haydamasangiz, u egasiz qoladi.",
                     kb([[("🛡 Qo'riqchi yuborish", f"g:{t['id']}"), ("🗺 Ko'chani ko'rish", f"t:{t['id']}")]]))
    return n


# ------------------------------------------------------------------ qadamlar: (bajarildimi — None hali emas, adminga matni)
async def don_() -> dict:
    hq = await game.get_hq()
    return await game.get_player(hq["owner_id"]) if hq["owner_id"] else {}


async def balance(don, strong=None) -> str:
    """Kuchlar nisbati satri (admin uchun)."""
    strong = await fist(don) if strong is None else strong
    n = sum([sum((await game.home_counts(d["user_id"])).values()) for d in await crew(don)])
    return f"🥷 Sheriklarning uyida: {num(n)} kishi, taxt himoyasidan <b>{times(strong)} barobar</b> kuchli" + (" ✅" if strong >= KIS_EDGE else " ⚠️ (kamida {:g} kerak)".format(KIS_EDGE))


async def scout(bot, s):
    from . import kisaki
    don = await don_()
    if not don:
        return None, "taxt bo'sh, yangi Don kutilyapti"
    hq, x, uid = await game.get_hq(), s["scheme"], don["user_id"]
    units, guards, _, leads = await game.defenders(hq)
    plan, strong = await assign(uid, PLANS[x["key"]].way, x.get("feint"))
    x["base"] = game.side_power(units) + hq["barricade_hp"] * KIS_WALL
    await kisaki.save(s)
    plus, friends = await top_up(s, uid), await allies(uid)
    streets = [t for t in await game.territories_of(uid) if not t["special"]]
    home = sum((await game.home_counts(uid)).values())
    await kisaki.tell_admins(bot, f"🔎 <b>Razvedka: {esc(don['gang'])}</b>\n\n🎩 Taxtda: {len(guards)} qo'riqchi" + (f" va {', '.join(heroes.name(h) for h in leads)}" if leads else "")
                             + f", 🚧 to'siq {int(hq['barricade_hp'])} HP\n🏠 Uyida yana {num(home)} kishi\n🗺 Boshqa ko'chalari: {len(streets)} ta, qo'riqda {sum([len(await game.guards_at(t['id'])) for t in streets])} kishi\n"
                             f"🤝 Faol ittifoqdoshlari: {len(friends)} ta" + (f" ({', '.join(esc(a['gang']) for a in friends[:4])})" if friends else "")
                             + f"\n\n{await balance(uid, strong)}"
                             + (f"\n➕ Zarba oldidan har biriga yana {sum(plus.values())} kishi beradi: {game.count_str(plus)}" if plus else "")
                             + f"\n🎯 Nishonlar: {len({t for _, t, _, _ in plan})} ta hudud", [[("🗺 Reja", "adm_kis:plan")]])
    return True, f"taxtda {len(guards)} qo'riqchi, sheriklar {times(strong)} barobar kuchli"


async def bribe(bot, s):
    from . import kisaki
    don, x = await don_(), s["scheme"]
    if not don:
        return None, "taxt bo'sh, yangi Don kutilyapti"
    if now() >= x["war"] - 30 * MIN:
        return False, "urushga oz qoldi, javob kutishga vaqt yo'q"
    if await bribes():
        return False, "oldingi pora hisob-kitobi tugamagan"
    got = (await allies(don["user_id"]))[:KIS_BRIBES]
    if not got:
        return False, "Donning faol ittifoqdoshi yo'q"
    b = {"don": don["user_id"], "war": x["war"], "end": x["end"], "men": {}}
    for a in got:
        inc = sum(game.rate(t) for t in await game.territories_of(a["user_id"]))
        half = round(max(KIS_BRIBE[0], min(KIS_BRIBE[1], inc * KIS_BRIBE_H)) / 100) * 100
        b["men"][str(a["user_id"])] = {"st": "offer", "half": half}
        await kisaki.whisper(bot, a["user_id"], f"{ANON}\n\n" + random.choice(BRIBES).format(gang=esc(a["gang"]), half=money(half)), [[x] for x in BRIBE_BTN], x["war"] - now(), 1)
    await keep_bribes(b)
    return True, "taklif yuborildi: " + ", ".join(esc(a["gang"]) for a in got)


async def letter(bot, s, calm=False):
    from . import kisaki
    don, x = await don_(), s["scheme"]
    if not don:
        return None, "taxt bo'sh, yangi Don kutilyapti"
    streets = [] if calm else [t for t in await game.territories_of(don["user_id"]) if not t["special"]]
    if streets:
        t = max(streets, key=lambda t: (game.rate(t), t["id"]))           # eng daromadlisi: unga albatta odam yuboradi
        x["feint"] = t["id"]
        await kisaki.save(s)
    await kisaki.whisper(bot, don["user_id"], f"{ANON}\n\n" + (random.choice(LETTERS).format(street=esc(game.tname(t))) if streets else random.choice(CALMS)), keep=90 * MIN)
    return True, f"Donga «{esc(game.tname(t))}ga hujum bo'ladi» deb yozildi" if streets else "Donga «bugun hech kim kelmaydi» deb yozildi"


async def calm(bot, s):
    return await letter(bot, s, True)


async def bait(bot, s):
    don = await don_()
    if not don:
        return None, "taxt bo'sh, yangi Don kutilyapti"
    got, skip = [], {s["scheme"].get("feint")}
    while len(got) < KIS_BAITS and (t := await spot(don["user_id"], skip, True)):
        skip.add(t["id"])
        got.append(f"{esc(game.tname(t))} ({await raid(bot, don['user_id'], t)} kishi)")
    return (True, "yo'lga chiqdi: " + ", ".join(got)) if got else (False, "Donning bo'sh turgan boshqa ko'chasi yo'q")


async def tie(bot, s):
    don = await don_()
    if not don:
        return None, "taxt bo'sh, yangi Don kutilyapti"
    got, sold = [], {u for u, m in (await bribes()).get("men", {}).items() if m["st"] == "in"}
    busy = 0
    for a in await allies(don["user_id"]):
        if len(got) >= KIS_TIES:
            break
        if str(a["user_id"]) in sold:
            continue
        if await db.val("SELECT 1 FROM raids WHERE target=? AND done=0", a["user_id"]):
            busy += 1
            continue
        if t := await spot(a["user_id"]):
            got.append(f"{esc(a['gang'])} ({await raid(bot, a['user_id'], t)} kishi)")
    return (True, "yo'lga chiqdi: " + ", ".join(got)) if got else (False, f"{busy} ta ittifoqdoshi allaqachon o'z ko'chasini himoya qilyapti" if busy else "band qiladigan ittifoqdosh yo'q")


async def strike(bot, s):
    from . import kisaki
    err = await kisaki.strike(bot, s)
    return (None, err) if err else (True, "sheriklarga tayyorgarlik xabari bordi")


DO = {"scout": scout, "bribe": bribe, "letter": letter, "calm": calm, "bait": bait, "tie": tie, "strike": strike}


# ------------------------------------------------------------------ reja tuzish
async def window(s):
    """Reja qaysi urushga: (boshlanishi, oxiri). Ochiq turgan, hali zarba berilmagan va vaqti yetadigani, bo'lmasa jadvaldagi keyingisi. Yo'q bo'lsa — None."""
    ts = now()
    if await game.war_enabled():
        start, end = [int(await db.get_setting(k, 0) or 0) for k in ("war_start", "war_until")]
        if start != s["war"] and (not end or end - ts >= lead()):
            return start, end or max(start, ts) + 120 * MIN          # muddatsiz urush: ikki soatga mo'ljallanadi
    n = await warplan.coming()
    return (n[0], n[0] + n[1] * MIN) if n else None


def build(key, start, end) -> list:
    """Qadamlar vaqti. Urush allaqachon ketayotgan bo'lsa, o'tib ketganlari bir daqiqadan oralatib bajariladi."""
    out, ts = [], now()
    for i, (k, base, m, *till) in enumerate(PLANS[key].steps):
        if k == "again":
            out.append({"k": k, "b": "", "at": 0, "st": "wait"})
            continue
        at = (start if base == "s" else end) + m * MIN
        if m > 0 or base == "e":            # urush ichidagi qadam: qisqa urushda ham zarbaga ulguradi
            at = max(start + MIN, min(at, end - lead()))
        if ts > start:
            at = max(at, ts + i * MIN)
        out.append({"k": k, "b": base, "at": at, "st": "wait"} | ({"till": max(at, end - till[0] * MIN)} if till else {}))
    return out


async def choose() -> str:
    """Navbatdagi reja: admin tanlagan bo'lsa — o'sha, aks holda yaqinda ishlatilmagani. Ittifoqi yo'q Donga «Yolg'iz Don» yaramaydi."""
    if (want := await db.get_setting("kisaki_plan")) in PLANS:
        return want
    used, don = json.loads(await db.get_setting("kisaki_plans") or "[]"), await don_()
    fit = [k for k in PLANS if k != "yolgiz" or don and await allies(don["user_id"])]
    return random.choice([k for k in fit if k not in used] or [k for k in fit if k != used[-1]])


async def spent(key) -> None:
    """Reja ishlatildi: hamma boshqasi navbatdan o'tguncha takrorlanmaydi."""
    used = [k for k in json.loads(await db.get_setting("kisaki_plans") or "[]") if k != key and k in PLANS] + [key]
    await db.set_setting("kisaki_plans", json.dumps(used[1 - len(PLANS):]))
    if await db.get_setting("kisaki_plan") == key:
        await db.set_setting("kisaki_plan", "")


@db.whole
async def draft(bot, s, key="", quiet=False) -> bool:
    """Keyingi urushga reja tuzadi. Urush rejalashtirilmagan bo'lsa — False. Bajarib bo'lingan razvedka va xatlar qolmaydi: reja boshidan boshlanadi."""
    from . import kisaki
    w = await window(s)
    if not w:
        return False
    key = key or await choose()
    s["scheme"] = {"key": key, "war": w[0], "end": w[1], "steps": build(key, *w)}
    await kisaki.save(s)
    if not quiet:
        p = PLANS[key]
        await kisaki.tell_admins(bot, f"🗺 Urush uchun reja tuzildi: <b>{p.name}</b>\n\n{p.about}\n\n{lines(s)}", [[("🗺 Reja", "adm_kis:plan")]])
    return True


def clock(ts) -> str:
    return f"{local(ts):%H:%M}"


def lines(s) -> str:
    """Qadamlar ro'yxati: vaqti va holati."""
    mark, out = {"wait": "⏳", "done": "✅", "skip": "➖", "off": "🚫"}, []
    for y in s["scheme"]["steps"]:
        at = "zarbadan keyin" if not y["at"] else clock(y["at"]) + (f"–{clock(y['till'])}" if y.get("till") else "")
        out.append(f"{mark[y['st']]} {at} · {STEPS[y['k']][0]}" + (f"\n      <i>{y['say']}</i>" if y.get("say") else ""))
    return f"⚔️ Urush: {warplan.when(s['scheme']['war'])}–{clock(s['scheme']['end'])}\n\n" + "\n".join(out)


# ------------------------------------------------------------------ bajarish
async def chance(s) -> str:
    """Zarbaga qulay payt keldimi: sababi yoki ''."""
    don, hq = await don_(), await game.get_hq()
    if not don:
        return ""
    uid, ts = don["user_id"], now()
    units, hp = await walls(hq)
    if s["scheme"].get("base", 0) and game.side_power(units) + hp <= s["scheme"]["base"] * KIS_WEAK:
        return "taxt himoyasi siyraklashdi"
    all_, near = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=?", uid), await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND (status='home' OR status='guard' AND territory_id=?)", uid, hq["id"])
    if all_ and (all_ - near) / all_ >= KIS_AWAY:
        return "Donning odami tarqalib ketdi"
    return "Don botdan chiqib ketdi" if don["last_seen"] < ts - KIS_ASLEEP_MIN * MIN else ""


@db.whole
async def close(i, st, say="") -> None:
    from . import kisaki
    s = await kisaki.state()
    s["scheme"]["steps"][i] |= {"st": st, "say": say}
    await kisaki.save(s)


@db.whole
async def run(bot, i, why="") -> str:
    """Bitta qadamni bajaradi. Natijasi (admin uchun)."""
    from . import kisaki
    s = await kisaki.state()
    k, key = s["scheme"]["steps"][i]["k"], s["scheme"]["key"]
    ok, say = await DO[k](bot, s)
    if ok is None:
        return say
    await close(i, "done" if ok else "skip", say + (f" ({why})" if why else ""))
    if k == "strike":
        await spent(key)
    if k not in ("scout", "strike"):
        await kisaki.tell_admins(bot, f"{STEPS[k][0]}: {say}.")
    return say


async def step(bot, s) -> None:
    """Har tikda: reja bo'lmasa tuzadi, urush vaqti surilsa moslaydi, vaqti kelgan qadamni bajaradi (bir tikda bittasini)."""
    from . import kisaki
    x = s.get("scheme")
    if s["stage"] == "ready":
        w = await window(s)
        if x and (not w or abs(w[0] - x["war"]) > 2 * MIN or abs(w[1] - x["end"]) > 2 * MIN):
            if w and x["war"] > now() and any(y["st"] == "done" for y in x["steps"]):         # urush surildi: bajarilgan qadamlar qoladi, kutayotganlari ham shuncha suriladi
                new = {y["k"]: y for y in build(x["key"], *w)}
                if (b := await bribes()) and b["war"] == x["war"]:
                    await keep_bribes(b | {"war": w[0], "end": w[1]})
                x |= {"war": w[0], "end": w[1], "steps": [new[y["k"]] if y["st"] == "wait" else y for y in x["steps"]]}
                await kisaki.save(s)
            else:
                key = "" if any(y["k"] == "strike" and y["st"] == "done" for y in x["steps"]) else x["key"]           # zarbasi berilgan reja takrorlanmaydi
                s.pop("scheme")
                await kisaki.save(s)
                if w:
                    await draft(bot, s, key, abs(w[0] - x["war"]) < 12 * 3600)
            return
        if not x:
            if w:
                await draft(bot, s)
            return
    if not x:
        return
    for i, y in enumerate(x["steps"]):
        if y["st"] != "wait" or not y["at"] or now() < y["at"]:
            continue
        why = ""
        if y["k"] == "strike":
            if s["stage"] != "ready" or not await game.war_enabled():
                continue
            if y.get("till", 0) > now() and not (why := await chance(s)):
                continue
        await db.each("kisaki.reja", [{"id": f"{x['war']}.{i}"}], lambda _: run(bot, i, why), lambda _: close(i, "skip", "xato chiqdi, o'tkazib yuborildi"))
        return


# ------------------------------------------------------------------ admin boshqaruvi
@db.whole
async def hit(bot) -> str:
    """Admin zarbani hozir boshladi: rejadagi zarba qadami bajariladi. Bo'lmasa — sababi."""
    from . import kisaki
    s = await kisaki.state()
    i = next((i for i, y in enumerate((s.get("scheme") or {}).get("steps", ())) if y["k"] == "strike" and y["st"] != "done"), None)
    if i is None:
        return await kisaki.strike(bot, s)
    say = await run(bot, i, "admin boshladi")
    return "" if (await kisaki.state())["stage"] == "strike" else say


@db.whole
async def shift(i, minutes) -> None:
    """Kutayotgan qadamni suradi. Zarba urush ichida va tugashiga yetarli vaqt qolganda turadi."""
    from . import kisaki
    s = await kisaki.state()
    x, y = s["scheme"], s["scheme"]["steps"][i]
    if y["st"] != "wait" or not y["at"]:
        return
    lo, hi = (x["war"] + MIN, x["end"] - lead()) if y["k"] == "strike" else (0, x["war"] - 30 * MIN) if y["k"] == "bribe" else (0, x["end"])
    at = max(lo, now(), min(hi, y["at"] + minutes * MIN))
    y |= {"at": at} | ({"till": max(at, y["till"] + at - y["at"])} if y.get("till") else {})
    await kisaki.save(s)


@db.whole
async def flip(i) -> None:
    """Qadamni o'chiradi yoki qaytaradi (vaqti o'tib ketgan bo'lsa, darhol bajariladi)."""
    from . import kisaki
    s = await kisaki.state()
    y = s["scheme"]["steps"][i]
    y |= {"st": "off"} if y["st"] == "wait" else {"st": "wait", "at": y["at"] and max(y["at"], now()), "say": ""} if y["st"] in ("off", "skip") else {}
    await kisaki.save(s)


@db.whole
async def switch(bot, key) -> bool:
    """Admin rejani tanladi: turgani almashadi, bo'lmasa navbatdagi urushga olib qo'yiladi. True — darhol tuzildi."""
    from . import kisaki
    s = await kisaki.state()
    if s and s["stage"] == "ready" and key and await draft(bot, s, key, True):
        return True
    await db.set_setting("kisaki_plan", key)
    return False


@db.tagged("kisaki")
@db.whole
async def again(bot, s) -> bool:
    """Birinchi zarba qaytarildi: shu urushning o'zida omon qolganlar va yangi odamlar bilan yana taxtga. Bo'lmasa — False."""
    from . import kisaki
    x = s.get("scheme") or {}
    i = next((i for i, y in enumerate(x.get("steps", ())) if y["k"] == "again" and y["st"] == "wait"), None)
    if i is None or not await game.war_enabled():
        return False
    until, who = int(await db.get_setting("war_until", 0) or 0) or x["end"], await crew(s["don"])
    n = round(kisaki.gift(s) * KIS_AGAIN)
    plus = await enough(s["don"], n, n // 4)
    power = await fist(s["don"], plus) if who else 0
    bad = "sherik qolmadi" if not who else "urush tugashiga oz qoldi" if until - now() < KIS_AGAIN_MIN * MIN else f"kuch yetmaydi ({times(power)} barobar)" if power < KIS_HOPE else ""
    if bad:
        s["scheme"]["steps"][i] |= {"st": "skip", "say": bad}
        await kisaki.save(s)
        return False
    at, hq = now() + KIS_AGAIN_PREP * MIN, await game.get_hq()
    await db.run("DELETE FROM kisaki_jobs")
    for d in who:
        uid = d["user_id"]
        ride = await kisaki.lend(uid, plus)
        await db.run("INSERT INTO kisaki_jobs(user_id, territory_id, at) VALUES(?,?,?)", uid, hq["id"], at)
        await kisaki.whisper(bot, uid, f"{kisaki.label(s)}\n\n{AGAIN[kisaki.face(s)['siz']]}{kisaki.came(plus, ride)}")
    s["scheme"]["steps"][i] |= {"st": "done", "say": f"{len(who)} sherik, har biriga +{sum(plus.values())} kishi, {times(power)} barobar kuchli"}
    await kisaki.save(s | {"h": at, "since": now(), "loud": 1, "round": 2})
    await kisaki.tell_admins(bot, f"🔁 Birinchi zarba qaytarildi. Kisaki {len(who)} ta sherikka yana {sum(plus.values())} tadan odam berdi: {KIS_AGAIN_PREP} daqiqadan keyin hammasi birga taxtga qaytadi. Ustunlik: {times(power)} barobar.")
    return True


# ------------------------------------------------------------------ taxtda
TRICKS = {"pawn": "♟ Yolg'on va'da", "back": "🔥 Qasos"}


async def tricky(k) -> bool:
    """Taxtdagi Kisakining shu hiylasi yoniqmi (admin o'chirib qo'yishi mumkin)."""
    return k not in json.loads(await db.get_setting("kisaki_off") or "[]")


@db.whole
async def revenge(bot, s) -> None:
    """Taxtga hujum qilgan to'daning ko'chasiga Kisaki yigitlari chiqadi: bir urushda har kimga bir marta."""
    from . import kisaki, pawns
    if not await game.war_enabled() or not await tricky("back"):
        return
    war, hq = int(await db.get_setting("war_start", 0) or 0), await game.get_hq()
    b = s.get("back") if (s.get("back") or {}).get("war") == war else {"war": war, "who": []}
    mine = set(await pawns.active())
    for a in await db.all("SELECT * FROM attacks WHERE territory_id=? AND created>=? AND done=0 ORDER BY id", hq["id"], max(war, s["at"])):
        uid = a["attacker_id"]
        if uid in b["who"] or uid in mine or len(b["who"]) >= KIS_BACK_MAX:
            continue
        b["who"].append(uid)
        p, sent = await game.get_player(uid), await db.all("SELECT type FROM members WHERE attack_id=? AND status='attack'", a["id"])
        if t := await spot(uid):
            n = await raid(bot, uid, t, game.force(p, game.count_members(sent)) * KIS_BACK, "Kisaki")
            await kisaki.tell_admins(bot, f"🔥 Qasos: <b>{esc(p['gang'])}</b> taxtga hujum qildi, {esc(game.tname(t))}ga {n} kishi yuborildi.")
        await kisaki.save(s | {"back": b})
