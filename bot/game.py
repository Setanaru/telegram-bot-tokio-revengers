"""O'yin mantiqi: daromad, hududlar, a'zolar, janglar, ittifoqlar."""
import html
import json
import logging
import math
import random
import time
from contextvars import ContextVar

from . import db
from .battle import attack, death_rate, endurance, matchup, side_power, siege, simulate, strength, unit_strength  # noqa: F401
from .data import *  # noqa: F401,F403
from .msg import group_post, info, notify, war_post  # noqa: F401
from .progress import add_xp, day_key, track
from .tune import most

log = logging.getLogger(__name__)
esc = lambda s: html.escape(str(s), quote=False)


def now() -> int:
    return int(time.time())


def money(n) -> str:
    return f"{int(n):,}".replace(",", " ") + " ¥"


def num(n) -> str:
    return f"{int(n):,}".replace(",", " ")


def left(sec: int) -> str:
    sec = max(0, int(sec))
    h, m = divmod(sec // 60, 60)
    if h > 20 * 365 * 24:
        return "cheksiz muddat"
    if h >= 48:
        return f"{h // 24} kun"
    return (f"{h} soat" + (f" {m} daqiqa" if m else "")) if h else f"{m} daqiqa"


def mmss(sec) -> str:
    """Yangilanib turadigan sahifalar uchun qisqa yozuv."""
    sec = max(0, int(sec))
    return f"{sec // 60}:{sec % 60:02d}"


def spell(sec) -> str:
    """Bir marta yuboriladigan xabarlar uchun: «20:00» soat deb o'qilmasin, so'z bilan yoziladi."""
    m, s = divmod(max(0, int(sec)), 60)
    return " ".join(x for x in (f"{m} daqiqa" if m else "", f"{s} soniya" if s or not m else "") if x)


# ------------------------------------------------------------------ o'yinchilar
async def get_player(uid):
    return await db.one("SELECT * FROM players WHERE user_id=?", uid)


async def attacker(a):
    """Hujumchi jangda qanday ko'rinsa, shunday: soxta nom bilan kelgan bo'lsa, nomi ham, sardor ismi ham soxta.
    Niqoblilar (Kisaki sheriklari) o'z ittifoqdoshiga begona, bir-biri bilan esa bitta tomon: taxtga bir musht bo'lib kirishadi."""
    p = await get_player(a["attacker_id"])
    return p | {"gang": a["alias"], "name": a["alias"], "commander_id": -1} if p and a["alias"] else p


async def get_player_by_gang(gang):
    return await db.one("SELECT * FROM players WHERE gang=? COLLATE NOCASE", gang.strip())


def same_alliance(a, b) -> bool:
    return bool(a and b and a["commander_id"] and a["commander_id"] == b["commander_id"])


async def alliance_members(commander_id):
    return await db.all("SELECT * FROM players WHERE commander_id=? ORDER BY role DESC, user_id", commander_id)


async def add_yuan(uid, amount):
    await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", int(amount), uid)


async def war_enabled() -> bool:
    return (await db.val("SELECT value FROM settings WHERE key='war'")) == "1"


async def set_war(on: bool):
    await db.set_setting("war", "1" if on else "0")


# ------------------------------------------------------------------ hududlar
def rate(t) -> float:
    return (DON_INCOME if t["special"] else LEVEL_INCOME[t["level"]] * TIERS[t["tier"]]["mult"]) * (100 - t["damage"]) / 100


def food_rate(t) -> float:
    return FOOD_INCOME * (100 - t["damage"]) / 100


def food_str(n) -> str:
    return f"{int(n):,}".replace(",", " ") + " 🍙"


def tname(t) -> str:
    return f"🎩 {t['name']}" if t["special"] else f"{t['ward']}, {t['name']}"


def ticon(t) -> str:
    """Toifa belgisi ro'yxatlar uchun."""
    return "🎩" if t["special"] else TIERS[t["tier"]]["emoji"]


def tshort(t) -> str:
    return DON_STREET[0] if t["special"] else t["name"]


def tbtn(t) -> str:
    """Ko'chaning tugmadagi qisqa nomi."""
    return f"{ticon(t)} {tshort(t)}"


def tfull(t) -> str:
    return f"🎩 {t['name']} — Don hududi (Tokio markazi)" if t["special"] else f"Tokio, {t['ward']} tumani, {t['name']} ko'chasi"


def territory_value(t) -> int:
    return int(TERRITORY_BASE_VALUE * TIERS[t["tier"]]["mult"]) + sum(UPGRADE_COST[l] for l in range(2, t["level"] + 1))


def upgrade_cost(t):
    return UPGRADE_COST.get(t["level"] + 1)


def repair_cost(t) -> int:
    return int(t["damage"] * REPAIR_COST_PER_PCT * t["level"] * TIERS[t["tier"]]["mult"])


async def get_territory(tid):
    return await db.one("SELECT * FROM territories WHERE id=?", tid)


async def territories_of(uid):
    return await db.all("SELECT * FROM territories WHERE owner_id=? ORDER BY id", uid)


async def territory_count(uid) -> int:
    """Hududlar soni (Don hududi ham hisobga kiradi)."""
    return await db.val("SELECT COUNT(*) FROM territories WHERE owner_id=?", uid)


def is_vip(p) -> bool:
    return bool(p) and (p.get("vip_until") or 0) > now()


def motto(p) -> str:
    """Sardor shiori iqtibosda, qalin harfda. VIP tugasa ko'rinmaydi, qayta olinsa o'zi qaytadi."""
    return f"<blockquote><b>«{esc(p['motto'])}»</b></blockquote>" if is_vip(p) and p["motto"] else ""


async def pack_bought(uid, key) -> bool:
    """Bir martalik pack olinganmi yoki tasdiq kutyaptimi."""
    return bool(await db.val("SELECT 1 FROM orders WHERE user_id=? AND pack=? AND status IN ('approved','pending')",
                             uid, key))


async def pack_left(uid, key, skip=0) -> int:
    """Shu pack bergan muddat (VIP yoki profil rasmi) tugashiga necha soniya bor; muddatsiz yoki tugagan bo'lsa 0.
    Boshqa yo'l bilan kelgan VIP (mavsum sovrini) hisobga kirmaydi. skip — hisobga olinmaydigan buyurtma."""
    pk = ALL_PACKS[key]
    days = pk["vip_days"] or (pk["media_days"] if pk["media"] else 0)
    if not days:
        return 0
    last = await db.val("SELECT MAX(COALESCE(decided_at, created)) FROM orders WHERE user_id=? AND pack=? AND status='approved' AND extended=1 AND id!=?", uid, key, skip)
    until = (await get_player(uid))["vip_until" if pk["vip_days"] else "video_until" if pk["media"] == "video" else "photo_until"]
    return max(0, min(until, (last or 0) + days * 86400) - now())


def media_allowed(p) -> tuple:
    """Profilga nima qo'yishi mumkin: () | ('photo',) | ('photo', 'video')"""
    ts = now()
    return ("photo", "video") if p["video_until"] > ts else ("photo",) if p["photo_until"] > ts else ()


def media_kind(p):
    """Ko'rsatiladigan rasm/video turi (muddati tugagan bo'lsa — None)."""
    ok = p["media_id"] and ("photo" if p["media_type"] == "photo" else "video") in media_allowed(p)
    return p["media_type"] if ok else None


@db.whole
async def add_vip(uid, days, media="video", sub=True):
    """VIP kun qo'shadi. media: 'photo' | 'video' | None; sub — nomni bepul almashtirish ham."""
    from . import premium
    for t in await territories_of(uid):      # oldingi daromad eski stavkada hisoblanadi
        await settle(t)
    ts, sec = now(), days * 86400
    cols = ["vip_until"] + (["photo_until"] if media else []) + (["video_until"] if media == "video" else []) + (["sub_until"] if sub else [])
    await db.run(f"UPDATE players SET {', '.join(f'{c}=MAX({c}, {ts})+{sec}' for c in cols)} WHERE user_id=?", uid)
    premium.forget(uid)


async def add_media(uid, days, media):
    """Profil rasmi/videosi huquqi — VIP'siz (Kumush va Oltin pack)."""
    ts, sec = now(), days * 86400
    cols = ["photo_until"] + (["video_until"] if media == "video" else [])
    await db.run(f"UPDATE players SET {', '.join(f'{c}=MAX({c}, {ts})+{sec}' for c in cols)} WHERE user_id=?", uid)


@db.whole
async def remove_vip(uid):
    from . import premium
    for t in await territories_of(uid):
        await settle(t)
    await db.run("UPDATE players SET vip_until=0, photo_until=0, video_until=0, sub_until=0 WHERE user_id=?", uid)
    premium.forget(uid)


def less(p, cost):
    """Support girl chegirmasi bilan narx (narxsizga None qaytadi)."""
    return cost and math.ceil(cost * (100 - p["save"]) / 100)


def saved(p) -> str:
    """Narxlar sahifasiga chegirma haqida bir satr."""
    return f"🎀 Support girl: narxlar −{p['save']}%\n" if p["save"] else ""


async def pay(uid, cost, also="", *args) -> bool:
    """Pulni yechadi (also — shu so'rovning o'zida o'zgaradigan boshqa ustunlar). Pul yetmasa, hech narsa o'zgarmaydi."""
    return bool(await db.change(f"UPDATE players SET yuan=yuan-?{also} WHERE user_id=? AND yuan>=?", cost, *args, uid, cost))


@db.tagged("pack")
@db.whole
async def apply_pack(uid, key, again=False) -> str:
    """VIP pack tarkibini o'yinchiga beradi (to'lov tasdiqlangach yoki admin sovg'asida).
    again — muddati tugamagan pack qayta olindi: mukofotlari beriladi, muddatlar uzaytirilmaydi."""
    pk = ALL_PACKS[key]
    p = await get_player(uid)
    lines = [f"🎉 <b>{pk['title']}</b> faollashtirildi!\n"]
    extra_yuan = 0
    for u, n in pk["units"].items():
        await add_members(uid, u, n)
        lines.append(f"{UNITS[u]['emoji']} +{n} {UNITS[u]['name']}")
    for b, n in pk["bikes"].items():
        await db.run(f"UPDATE players SET bikes_{b}=bikes_{b}+? WHERE user_id=?", n, uid)
        lines.append(f"🏍 +{n} {BIKES[b]['name']}")
    if pk["beds"]:
        k = max(0, min(pk["beds"], MAX_BEDS - p["beds"]))
        if k:
            await db.run("UPDATE players SET beds=beds+? WHERE user_id=?", k, uid)
            lines.append(f"🛏 +{k} palata")
        extra_yuan += BED_REFUND * (pk["beds"] - k)
    yuan = pk["yuan"] + extra_yuan
    if yuan or pk["food"]:
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", yuan, pk["food"], uid)
        await db.run("UPDATE players SET paid_yuan=paid_yuan+? WHERE user_id=?", yuan, uid)
        if pk["food"]:
            lines.insert(1, f"🍙 +{food_str(pk['food'])}")
        if yuan:
            lines.insert(1, f"💴 +{money(yuan)}" + (f" (shundan {money(extra_yuan)} — palata chegarasidan oshgani uchun)" if extra_yuan else ""))
    if pk.get("streets"):
        await db.run("UPDATE players SET street_pass=street_pass+? WHERE user_id=?", pk["streets"], uid)
        for _ in range(pk["streets"]):
            t = await claim_street(uid)
            lines.append(f"💎 1-toifa hudud: <b>{esc(tfull(t))}</b> endi sizniki! Qo'riqchi qo'yishni unutmang." if t else
                         f"💎 1-toifa hudud sizni kutyapti: hozir {MAX_TERRITORIES} ta joyingiz to'la. Joy bo'shagach, 🗺 Hududlar → «💎 1-toifa hududni olish»ni bosing")
    if pk.get("shield_h") and again and pack_shield(p):
        lines.append(f"🛡 Himoyangiz hali yoniq, uzaytirilmadi: tugashiga {left(p['pack_shield'] - now())}")
    elif pk.get("shield_h"):
        until = await add_shield(uid, pk["shield_h"])
        lines.append(f"🛡 {pk['shield_h']} soatlik himoya: tugashiga {left(until - now())}. O'zingiz birovga yoki egasiz ko'chaga hujum qilsangiz, himoya yechiladi. "
                     "Yo'lga chiqib bo'lgan hujumlar va 🎩 Don hududiga ta'sir qilmaydi")
    if pk["vip_days"] and not again:
        await add_vip(uid, pk["vip_days"], pk["media"], bool(pk.get("sub")))
        until = (await get_player(uid))["vip_until"]
        lines.append(f"👑 VIP: +{pk['vip_days']} kun (tugashiga {left(until - now())})")
        lines.append("✨ Premium emojilar, 🎖 unvonlar va 🎭 belgi ochildi")
    if pk.get("spies"):
        await db.run("UPDATE players SET spy_pass=spy_pass+? WHERE user_id=?", pk["spies"], uid)
        lines.append(f"🥷 +{pk['spies']} ta maxsus ko'cha josusi (jami: {p['spy_pass'] + pk['spies']} ta)\n👉 🕵️ Razvedka bo'limida ishlating — yen olinmaydi")
    if pk.get("heroes"):
        await db.run("UPDATE players SET hero_rolls=hero_rolls+? WHERE user_id=?", pk["heroes"], uid)
        lines.append(f"🎴 +{pk['heroes']} ta premium personaj aylantirish\n👉 🦸 Personajlar bo'limida «🎴 Premium random»ni bosing")
    if pk.get("girls"):
        await db.run("UPDATE players SET girl_rolls=girl_rolls+? WHERE user_id=?", pk["girls"], uid)
        lines.append(f"🎀 +{pk['girls']} ta support girl aylantirish\n👉 🦸 Personajlar → «🎀 Support girl» bo'limida oching")
    if pk["media"] and not again:
        if not pk["vip_days"]:
            await add_media(uid, pk["media_days"], pk["media"])
        lines.append(f"🖼 Profilga {'rasm va video' if pk['media'] == 'video' else 'rasm'} qo'yish mumkin "
                     f"({pk['vip_days'] or pk['media_days']} kun): 👤 Profil → 🖼")
    if pk.get("sub") and not again:
        lines.append("✏️ Nomni bepul almashtirish (kuniga 1 marta)")
    if pk["renames"]:
        await db.run("UPDATE players SET renames=renames+? WHERE user_id=?", pk["renames"], uid)
        lines.append(f"✏️ Nomni {pk['renames']} marta bepul almashtirish")
    if again:
        lines.append("\n⏳ Bu pack sizda bor edi: faqat mukofotlari berildi, muddat uzaytirilmadi.")
    return "\n".join(lines)


async def x2_overlap(frm, to) -> float:
    """[frm, to] oralig'ining necha soati «x2 daromad» voqeasiga to'g'ri kelgan."""
    start, end = int(await db.get_setting("x2_from", 0)), int(await db.get_setting("x2_until", 0))
    return max(0, min(to, end) - max(frm, start)) / 3600


async def x2_left() -> int:
    """«x2 daromad» voqeasi yana necha soniya davom etadi (0 — yo'q)."""
    return max(0, int(await db.get_setting("x2_until", 0) or 0) - now())


@db.whole
async def settle(t):
    """Hudud daromadini hozirgi vaqtgacha hisoblab qo'yadi. Asosiy qismi ham, x2 qo'shimchasi ham alohida-alohida 12 soatgacha to'planadi:
    qo'shimcha asosiy qism chegarasini to'ldirib qo'ysa, x2 paytida daromad 1.5 barobarga tushib qolardi. pending yig'ilsa yoki yo'qolsa, qo'shimcha ham u bilan kamayadi."""
    from . import girls
    for _ in range(3):
        ts = now()
        if t["owner_id"] is None:
            await db.run("UPDATE territories SET pending=0, food_pending=0, last_tick=? WHERE id=? AND owner_id IS NULL",
                         ts, t["id"])
            return 0.0
        hours = max(0, ts - t["last_tick"]) / 3600
        vip = is_vip(await get_player(t["owner_id"]))
        mult = (1 + VIP_INCOME_BONUS if vip else 1) * (1 + await girls.boost(t["owner_id"]))
        cap = VIP_CAP_HOURS if vip else INCOME_CAP_HOURS
        r, fr = rate(t) * mult, food_rate(t) * mult
        extra = min(cap, await x2_overlap(t["last_tick"], ts)) if hours else 0
        grow = lambda have, per, h: max(have, min(have + per * h, per * cap))
        by, bf = min(t["x2_yuan"], t["pending"]), min(t["x2_food"], t["food_pending"])
        py, pf = t["pending"] - by, t["food_pending"] - bf
        by, bf = grow(by, r, extra), grow(bf, fr, extra)
        pending, food = grow(py, r, hours) + by, grow(pf, fr, hours) + bf
        # faqat biz o'qigandan beri hech kim o'zgartirmagan bo'lsa yozamiz
        ok = await db.change("UPDATE territories SET pending=?, food_pending=?, x2_yuan=?, x2_food=?, last_tick=? "
                             "WHERE id=? AND owner_id=? AND last_tick=? AND pending=? AND food_pending=?",
                             pending, food, by, bf, ts, t["id"], t["owner_id"], t["last_tick"], t["pending"], t["food_pending"])
        if ok:
            t["pending"], t["food_pending"], t["x2_yuan"], t["x2_food"], t["last_tick"] = pending, food, by, bf, ts
            return pending
        t.update(await get_territory(t["id"]))
    return t["pending"]


@db.whole
async def grab_income(t):
    """Hududda to'plangan daromadni bir martada oladi (ikki marta olib bo'lmaydi). (yuan, oziq)"""
    await settle(t)
    y, f = int(t["pending"]), int(t["food_pending"])
    if (y or f) and await db.change(
            "UPDATE territories SET pending=pending-?, food_pending=food_pending-? "
            "WHERE id=? AND owner_id=? AND pending>=? AND food_pending>=?", y, f, t["id"], t["owner_id"], y, f):
        t["pending"] -= y
        t["food_pending"] -= f
        return y, f
    return 0, 0


@db.tagged("income")
@db.whole
async def collect(uid):
    """Yuan va oziqni yig'adi. (yuan, yuan_soliq, oziq, oziq_soliq) qaytaradi."""
    gross = food = 0
    for t in await territories_of(uid):
        y, f = await grab_income(t)
        gross += y
        food += f
    if gross <= 0 and food <= 0:
        return 0, 0, 0, 0
    p = await get_player(uid)
    tax = ftax = 0
    if p["role"] == "kapitan" and p["commander_id"] and not await db.val("SELECT banned FROM players WHERE user_id=?", p["commander_id"]):
        tax, ftax = int(gross * ALLIANCE_TAX), int(food * ALLIANCE_TAX)
        with db.source("tax"):
            await db.run("UPDATE players SET yuan=yuan+?, food=food+?, tax_earned=tax_earned+? WHERE user_id=?",
                         tax, ftax, tax, p["commander_id"])
    await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", gross - tax, food - ftax, uid)
    await track(uid, "earn", gross)
    if gross >= 15:          # har daqiqada 1 ¥ yig'ib vazifa bajarib bo'lmaydi
        await track(uid, "collect")
    return gross, tax, food, ftax


@db.whole
async def take_territory(tid, uid, level=1, shield_min=0):
    await db.run("UPDATE territories SET owner_id=?, level=?, pending=0, food_pending=0, last_tick=?, open=0, garrison='', weak_until=0, "
                 "shield_until=? WHERE id=?", uid, level, now(), now() + shield_min * 60 if shield_min else 0, tid)
    await db.run("DELETE FROM market WHERE territory_id=?", tid)       # egasi almashgan ko'cha sotuvdan tushadi


async def release_guards(tid):
    await db.run("UPDATE heroes SET status='home', territory_id=NULL WHERE status='guard' AND territory_id=?", tid)
    await db.run("UPDATE members SET status='home', territory_id=NULL, until=NULL "
                 "WHERE status='guard' AND territory_id=?", tid)


@db.whole
async def free_territory(tid):
    await release_guards(tid)
    await db.run("DELETE FROM market WHERE territory_id=?", tid)
    open_ = 1 if await open_count() < await free_pool() else 0
    await db.run("UPDATE territories SET owner_id=NULL, level=1, damage=0, pending=0, food_pending=0, barricade_level=0, "
                 "barricade_hp=0, shield_until=0, weak_until=0, npc=100, garrison='', open=? WHERE id=?", open_, tid)


async def open_count() -> int:
    return await db.val("SELECT COUNT(*) FROM territories WHERE owner_id IS NULL AND open=1 AND special=0")


async def free_pool() -> int:
    """Admin oxirgi marta belgilagan egasiz ko'chalar soni (o'z-o'zidan to'ldirilmaydi)."""
    return int(await db.get_setting("free_pool", FREE_POOL))


@db.whole
async def set_free_pool(n) -> int:
    """Egasiz ko'chalar sonini o'zgartiradi: ortiqchasi yopiladi, kami ochiladi."""
    n = max(0, min(FREE_POOL_MAX, n))
    await db.set_setting("free_pool", n)
    extra = await open_count() - n
    if extra > 0:           # hujum ketayotgan ko'cha yopilmaydi
        await db.run("UPDATE territories SET open=0, garrison='' WHERE id IN (SELECT id FROM territories t WHERE owner_id IS NULL AND open=1 "
                     "AND special=0 AND NOT EXISTS (SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) "
                     "ORDER BY RANDOM() LIMIT ?)", extra)
    await refill_pool()
    return n


async def grow_streets(n=40):
    """Zaxira ko'chalar tugasa, mavjud mahallalarga yangi «chome» (kvartal)lar qo'shadi."""
    have = {(r["ward"], r["name"]) for r in await db.all("SELECT ward, name FROM territories")}
    base = list(STREETS)
    random.shuffle(base)
    new, k = [], 2
    while len(new) < n:
        new += [(w, f"{s} {k}-chome") for w, s in base if (w, f"{s} {k}-chome") not in have][:n - len(new)]
        k += 1
    async with db.hold():
        await db.many("INSERT OR IGNORE INTO territories(ward, name) VALUES(?,?)", new)
        await db.fill_tiers()


async def grow_tier(tier, n):
    """Aniq bir toifada n ta yangi yopiq ko'cha qo'shadi (1-toifa — mashhur joylarning yangi kvartallari)."""
    have = {(r["ward"], r["name"]) for r in await db.all("SELECT ward, name FROM territories")}
    base, new, k = list(FAMOUS if tier == 1 else STREETS), [], 2
    random.shuffle(base)
    while len(new) < n:
        new += [(w, f"{s} {k}-chome", tier) for w, s in base if (w, f"{s} {k}-chome") not in have][:n - len(new)]
        k += 1
    await db.many("INSERT OR IGNORE INTO territories(ward, name, tier) VALUES(?,?,?)", new)


@db.whole
async def change_tier_pool(tier, n) -> int:
    """Shu toifadagi egasiz ochiq ko'chalarni n taga ko'paytiradi yoki kamaytiradi. Haqiqatda nechta o'zgarganini qaytaradi."""
    if n > 0:
        n = min(n, FREE_POOL_MAX - await open_count())
        short = n - await db.val("SELECT COUNT(*) FROM territories WHERE owner_id IS NULL AND open=0 AND special=0 AND tier=?", tier)
        if short > 0:
            await grow_tier(tier, short)
        done = 0 if n <= 0 else await db.change(
            "UPDATE territories SET open=1, npc=100 WHERE id IN (SELECT id FROM territories WHERE owner_id IS NULL AND open=0 AND special=0 "
            "AND tier=? ORDER BY RANDOM() LIMIT ?)", tier, n)
    else:                   # hujum ketayotgan ko'cha yopilmaydi
        done = -await db.change(
            "UPDATE territories SET open=0, garrison='' WHERE id IN (SELECT id FROM territories t WHERE owner_id IS NULL AND open=1 AND special=0 AND tier=? "
            "AND NOT EXISTS (SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) ORDER BY RANDOM() LIMIT ?)", tier, -n)
    if done:
        await db.set_setting("free_pool", await open_count())
    return done


@db.whole
async def refill_pool() -> int:
    """Egasiz ochiq ko'chalarni belgilangan songa to'ldiradi (15% i — 1-toifa). Nechta qo'shilganini qaytaradi."""
    size = await free_pool()
    need = size - await open_count()
    if need <= 0:
        return 0
    famous = round(size * TIER1_POOL) - await db.val("SELECT COUNT(*) FROM territories WHERE owner_id IS NULL AND open=1 "
                                                     "AND special=0 AND tier=1")
    pick = lambda cond, n: db.change("UPDATE territories SET open=1, npc=100 WHERE id IN (SELECT id FROM territories "
                                     f"WHERE owner_id IS NULL AND open=0 AND special=0 AND {cond} ORDER BY RANDOM() LIMIT ?)", n)
    done = await pick("tier=1", min(need, famous)) if famous > 0 else 0
    if await db.val("SELECT COUNT(*) FROM territories WHERE owner_id IS NULL AND open=0 AND special=0 AND tier>1") < need - done:
        await grow_streets(need + 20)
    return done + (await pick("tier>1", need - done) if need > done else 0)


def pack_shield(p) -> bool:
    """Hozirgi himoya Oltin packdanmi (yangilarnikidan farqi: egasiz ko'chaga hujum ham uni tugatadi)."""
    return p["shield_until"] > now() and p["pack_shield"] == p["shield_until"]


@db.whole
async def add_shield(uid, hours) -> int:
    """Oltin pack himoyasi: bori ustiga qo'shiladi. Qachongacha ekanini qaytaradi."""
    p = await get_player(uid)
    old = max(now(), p["shield_until"])
    new = old + hours * 3600
    await db.run("UPDATE players SET shield_until=?, pack_shield=?, shield_base=? WHERE user_id=?", new, new,
                 p["shield_base"] if pack_shield(p) else p["shield_until"], uid)
    return new


@db.whole
async def claim_street(uid):
    """Packdan kelgan 1-toifa ko'chani beradi. Hududlari to'la bo'lsa — None, huquqi saqlanib qoladi."""
    if await slots_used(uid) >= MAX_TERRITORIES or not await db.change("UPDATE players SET street_pass=street_pass-1 WHERE user_id=? AND street_pass>0", uid):
        return None
    t = await grant_top(uid)
    if not t:
        await db.run("UPDATE players SET street_pass=street_pass+1 WHERE user_id=?", uid)
    return t


@db.whole
async def grant_top(uid):
    """1-toifa ko'cha: avval zaxiradan, keyin urushdagi egasizlardan (hech kim yo'lda bo'lmasa), ular ham tugasa — yangi kvartal ochiladi."""
    for _ in range(5):
        t = await db.one("SELECT * FROM territories t WHERE owner_id IS NULL AND special=0 AND tier=1 "
                         "AND NOT EXISTS (SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) ORDER BY open, RANDOM() LIMIT 1")
        if not t:
            await grow_tier(1, 1)
            continue
        if await db.change("UPDATE territories SET owner_id=?, level=1, damage=0, pending=0, food_pending=0, barricade_level=0, barricade_hp=0, "
                           "open=0, npc=100, garrison='', weak_until=0, last_tick=?, shield_until=0 WHERE id=? AND owner_id IS NULL", uid, now(), t["id"]):
            await db.run("UPDATE players SET homeless_since=0 WHERE user_id=?", uid)
            return await get_territory(t["id"])
    return None


@db.whole
async def grant_street(uid):
    """Zaxiradan 2-, 3- yoki 4-toifadagi tasodifiy ko'cha beradi — urushdagi egasiz ko'chalarga tegmaydi, zaxira hech qachon tugamaydi."""
    for _ in range(20):
        t = await db.one("SELECT * FROM territories WHERE owner_id IS NULL AND open=0 AND special=0 AND tier>1 "
                         "ORDER BY tier=? DESC, RANDOM() LIMIT 1", random.choice((2, 3, 4)))
        if not t:
            await grow_streets()
            continue
        if await db.change("UPDATE territories SET owner_id=?, level=1, damage=0, pending=0, food_pending=0, "
                           "last_tick=?, shield_until=0, weak_until=0, garrison='' WHERE id=? AND owner_id IS NULL", uid, now(), t["id"]):
            await db.run("UPDATE players SET homeless_since=0 WHERE user_id=?", uid)
            return await get_territory(t["id"])
    return None


async def grant_all_homeless(bot, note) -> int:
    """Hududi yo'q har bir to'daga bittadan ko'cha beradi."""
    rows = await db.all("SELECT user_id FROM players p WHERE banned=0 AND NOT EXISTS "
                        "(SELECT 1 FROM territories t WHERE t.owner_id=p.user_id)")
    n = 0
    for r in rows:
        t = await grant_street(r["user_id"])
        if t:
            n += 1
            await notify(bot, r["user_id"], f"{note}\n📍 <b>{esc(tfull(t))}</b> endi sizniki! Qo'riqchi qo'yishni unutmang.")
    return n


async def has_loan(uid) -> bool:
    return bool(await db.val("SELECT 1 FROM bank WHERE user_id=? AND kind='loan'", uid))


async def traded(uid, side) -> bool:
    """Sardor bugungi savdo limitini tugatdimi: side — "seller" (sotgan) yoki "buyer" (olgan)."""
    return await db.val(f"SELECT COUNT(*) FROM sales WHERE day=? AND {side}=?", day_key(), uid) >= MARKET_PER_DAY


@db.tagged("market")
@db.whole
async def buy_listing(bot, uid, tid, price):
    """Bozordagi ko'chani sotib oladi. Pul, e'lon va ko'cha har bosqichda tekshiriladi — ikki kishi bir vaqtda ololmaydi."""
    m = await db.one("SELECT * FROM market WHERE territory_id=?", tid)
    t = await get_territory(tid)
    if not m or not t or t["owner_id"] != m["seller"]:
        return False, "Kech qoldingiz — bu e'lon endi yo'q."
    if m["seller"] == uid:
        return False, "Bu o'zingizning ko'changiz."
    if m["price"] != price:
        return False, "Sotuvchi narxni o'zgartirdi. E'lonni qayta oching."
    if await slots_used(uid) >= MAX_TERRITORIES:
        return False, f"Sizda {MAX_TERRITORIES} ta ko'cha (yoki yo'ldagi hujumlar bilan) to'la."
    # qarz pulini do'stining hisobiga o'tkazib yoki mulkni tekinga berib, bankdan qochib bo'lmaydi
    if price > territory_value(t) and await has_loan(uid):
        return False, f"Bankdan qarzingiz bor: ko'chani faqat qiymatigacha ({money(territory_value(t))}) olishingiz mumkin."
    if price < territory_value(t) and await has_loan(m["seller"]):
        return False, "Sotuvchining bankdan qarzi bor — ko'chasini qiymatidan arzonga sota olmaydi."
    from . import raiders
    if await raiders.occupied(tid):
        return False, "Bu ko'chada bezorilar yuribdi — egasi ularni haydashini kuting."
    if await active_attack_on(tid):
        return False, "Bu ko'chaga hujum kelyapti — jang tugashini kuting." if await seen_attack_on(tid) else BUSY
    if await traded(uid, "buyer"):
        return False, f"Kuniga {MARKET_PER_DAY} ta ko'cha sotib olish mumkin. Bugungi limitingiz tugadi — 00:00 dan keyin oling."
    # limit o'rni pul yechilishidan oldin bitta so'rovda band qilinadi: ikki xaridor bir sotuvchidan bir vaqtda ololmaydi
    day, value = day_key(), territory_value(t)
    ok = await db.change("INSERT INTO sales(day, at, territory_id, seller, buyer, price, value) SELECT ?,?,?,?,?,?,? "
                         "WHERE (SELECT COUNT(*) FROM sales WHERE day=? AND seller=?)<? AND (SELECT COUNT(*) FROM sales WHERE day=? AND buyer=?)<?",
                         day, now(), tid, m["seller"], uid, price, value, day, m["seller"], MARKET_PER_DAY, day, uid, MARKET_PER_DAY)
    if not ok:
        if not await db.val("SELECT 1 FROM market WHERE territory_id=?", tid):
            return False, "Kech qoldingiz — bu e'lon endi yo'q."
        return False, f"Bu sardor bugun ko'cha sotib bo'lgan (kuniga {MARKET_PER_DAY} ta). E'lon 00:00 dan keyin ochiladi."
    sid = await db.val("SELECT MAX(id) FROM sales WHERE day=? AND buyer=? AND territory_id=?", day, uid, tid)
    if not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", price, uid, price):
        await db.run("DELETE FROM sales WHERE id=?", sid)
        return False, f"Pul yetmaydi: {money(price)} kerak."
    y, f = 0, 0
    if await db.change("DELETE FROM market WHERE territory_id=? AND seller=? AND price=?", tid, m["seller"], price):
        y, f = await grab_income(t)         # to'plangan daromad sotuvchiniki
        if await db.change("UPDATE territories SET owner_id=?, pending=0, food_pending=0, last_tick=?, weak_until=0, shield_until=? WHERE id=? AND owner_id=?",
                           uid, now(), now() + MARKET_SHIELD_H * 3600, tid, m["seller"]):
            await release_guards(tid)
            await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", price + y, f, m["seller"])
            db.note("sale", buyer=uid, seller=m["seller"], price=price, value=value, street=tname(t), tid=tid, sid=sid)
            buyer = await get_player(uid)
            await notify(bot, m["seller"], f"🤝 <b>{esc(tname(t))}</b> sotildi! Xaridor: <b>{esc(buyer['gang'])}</b>\n+{money(price)}"
                         + (f" va to'plangan {money(y)}" if y else ""))
            await group_post(bot, f"🤝 <b>{esc(buyer['gang'])}</b> {esc(tname(t))} ko'chasini {money(price)}ga sotib oldi!", minor=True, kind="market")
            return True, f"🎉 {tname(t)} endi sizniki!\n🕊 Bu ko'cha {MARKET_SHIELD_H} soat himoyada. Shu vaqtda qo'riqchi qo'yib oling."
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", y, f, m["seller"])
    await db.run("DELETE FROM sales WHERE id=?", sid)
    await add_yuan(uid, price)
    return False, "Kech qoldingiz — ko'cha hozirgina qo'ldan ketdi. Pulingiz qaytarildi."


async def active_attack_on(tid):
    return await db.one("SELECT * FROM attacks WHERE territory_id=? AND done=0 ORDER BY arrive_at LIMIT 1", tid)


async def fight_end(tid, seen=False) -> int:
    """Ko'chada ketayotgan jang qachon tugaydi (0 — jang yo'q). seen — Kisakining sukutdagi hujumlari hisobga olinmaydi."""
    return await db.val("SELECT COALESCE(MAX(fight),0) FROM attacks WHERE territory_id=? AND done=0" + (" AND kis!=2" if seen else ""), tid)


BUSY = "⏳ Hozir bo'lmadi. Birozdan keyin yana urinib ko'ring."         # sukutdagi hujum sabab bo'lsa: egasi hujumni shundan bilib qolmasin


async def seen_attack_on(tid):
    """Egasi biladigan hujum bormi."""
    return await db.val("SELECT 1 FROM attacks WHERE territory_id=? AND done=0 AND kis!=2 LIMIT 1", tid)


def bluff(a, n) -> int:
    """Egasiga aytiladigan hujumchilar soni: Kisakining aldoq hujumida oshirilgan."""
    return n * KIS_BLUFF if a["kis"] == 3 else n


def attack_state(a, t) -> str:
    """Hujum hozir qaysi bosqichda va qancha qoldi."""
    ts = now()
    if a["fight"]:
        return f"⚔️ jang ketyapti, tugashiga {mmss(a['fight'] - ts)}"
    if t["owner_id"] and t["shield_until"] > max(ts, a["arrive_at"] - 1):
        return f"🕊 himoya tugashiga {mmss(t['shield_until'] - ts)}, keyin jang"
    return f"⏱ yetib kelishiga {mmss(a['arrive_at'] - ts)}"


def defence_rows(owner, tid, aid) -> list:
    """Hujum xabari ostidagi tugmalar."""
    row = [("🛡 Qo'riqchi yuborish", f"g:{tid}")]
    if owner["role"] == "kapitan":
        row.append(("📣 Yordam so'rash", f"hr:{aid}"))
    elif owner["role"] == "qomondon":
        row.append(("📣 Yordam chaqirish", f"ho:{aid}"))
    return [row]


async def slots_used(uid) -> int:
    """Egallangan hududlar + yo'ldagi hujumlar (taxtga hujum hisobga kirmaydi: yutsa, unga joy bo'shatiladi)."""
    act = await db.val("SELECT COUNT(*) FROM attacks a JOIN territories t ON t.id=a.territory_id "
                       "WHERE a.attacker_id=? AND a.done=0 AND t.special=0", uid)
    return await territory_count(uid) + act


# ------------------------------------------------------------------ a'zolar
async def member_stats(uid):
    """{type: {status: n}}"""
    res = {u: {"home": 0, "guard": 0, "attack": 0, "hospital": 0, "jail": 0, "mission": 0, "border": 0} for u in UNIT_ORDER}
    for r in await db.all("SELECT type, status, COUNT(*) c FROM members WHERE owner_id=? GROUP BY type, status", uid):
        res[r["type"]][r["status"]] = r["c"]
    return res


async def member_total(uid) -> int:
    return await db.val("SELECT COUNT(*) FROM members WHERE owner_id=?", uid)


async def home_counts(uid):
    res = {u: 0 for u in UNIT_ORDER}
    for r in await db.all("SELECT type, COUNT(*) c FROM members WHERE owner_id=? AND status='home' GROUP BY type", uid):
        res[r["type"]] = r["c"]
    return res


async def guards_at(tid, owner=None):
    q = "SELECT * FROM members WHERE status='guard' AND territory_id=?"
    args = [tid]
    if owner is not None:
        q += " AND owner_id=?"
        args.append(owner)
    return await db.all(q, *args)


def count_str(counts: dict) -> str:
    parts = [f"{UNITS[u]['emoji']}×{counts[u]}" for u in UNIT_ORDER if counts.get(u)]
    return " ".join(parts) if parts else "—"


def count_members(rows) -> dict:
    c = {u: 0 for u in UNIT_ORDER}
    for m in rows:
        c[m["type"]] += 1
    return c


async def add_members(uid, utype, n, status="home", territory_id=None, until=None, secret=0):
    await db.many("INSERT INTO members(id, owner_id, type, status, territory_id, until, secret) VALUES((SELECT MAX(last, (SELECT COALESCE(MAX(id), 0) FROM members))+1 "
                  "FROM member_seq),?,?,?,?,?,?)",
                  [(uid, utype, status, territory_id, until, secret)] * n)


# ------------------------------------------------------------------ oziq sarfi
async def daily_food(uid) -> int:
    """Butun to'da bir kunda yeydigan oziq: qo'riqdagilar to'liq, qolganlar HOME_FOOD qismini yeydi. Oshpaz qizlar kamaytiradi."""
    from . import girls
    rows = await db.all("SELECT type, status='guard' g, COUNT(*) c FROM members WHERE owner_id=? AND secret=0 "
                        "AND status NOT IN ('hospital','jail') GROUP BY type, g", uid)
    return int(sum(UNITS[r["type"]]["food"] * r["c"] * (1 if r["g"] else HOME_FOOD) for r in rows) * (100 - await girls.diet(uid)) / 100)


async def hunger(bot, ts):
    """Oziqi tugagan to'dalardan har kuni uydagi odam ketadi (kuniga bir marta)."""
    for p in await db.all("SELECT user_id FROM players WHERE banned=0 AND food_tick<?", ts - 3600):
        await consume_food(p["user_id"])
    await db.each("ochlik", await db.all("SELECT p.user_id, p.stock, (SELECT COUNT(*) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0) c, "
                          "(SELECT COUNT(*) FROM members m WHERE m.owner_id=p.user_id AND m.status='home' AND m.secret=0) home FROM players p "
                          "WHERE p.food<=0 AND p.banned=0"), lambda p: leave_hungry(bot, p, ts), key="user_id")


async def leave_hungry(bot, p, ts):
    from .progress import claim, day_key
    extra = p["c"] - STARVE_KEEP
    if extra <= 0 or not p["home"] or not await claim(p["user_id"], f"d:{day_key(ts)}:starve"):
        return
    n = max(1, int(extra * STARVE_LEAVE))
    gone = await db.change("DELETE FROM members WHERE id IN (SELECT id FROM members WHERE owner_id=? AND status='home' AND secret=0 "
                           "ORDER BY RANDOM() LIMIT ?)", p["user_id"], n)
    await notify(bot, p["user_id"], f"🍙 <b>Oziq tugadi!</b> Och qolgan {gone} kishi to'dani tashlab ketdi.\n"
                                    + (f"📦 Omborda {food_str(p['stock'])} turibdi: 🏦 Bank → 📦 Oziq omboridan oling!" if p["stock"] else
                                       "Daromadni yig'ing yoki oziq bozoridan oling — bo'lmasa har kuni kamayaveradi."))


@db.tagged("hunger")
@db.whole
async def consume_food(uid):
    """Oxirgi hisobdan beri to'da yegan oziqni ayiradi. Oziq tugasa — True."""
    p = await get_player(uid)
    ts = now()
    eaten = await daily_food(uid) * max(0, ts - (p["food_tick"] or ts)) / 86400
    if not await db.change("UPDATE players SET food=MAX(0.0, food-?), food_tick=? WHERE user_id=? AND food_tick IS ?",
                           eaten, ts, uid, p["food_tick"]):
        return False
    # shu orada daromad yig'ilgan bo'lishi mumkin — qolganini bazadan qaraymiz
    return eaten > 0 and await db.val("SELECT food FROM players WHERE user_id=?", uid) <= 0


@db.whole
async def send_guards(uid, tid, utype, n):
    """Uydagi a'zolarni hududga qo'riqchi qilib yuboradi (n=0 — hammasini). Nechta yuborilganini qaytaradi."""
    await consume_food(uid)
    sent = await db.change("UPDATE members SET status='guard', territory_id=?, until=? WHERE id IN "
                           "(SELECT id FROM members WHERE owner_id=? AND status='home' AND type=? LIMIT ?)",
                           tid, now() + GUARD_HOURS * 3600, uid, utype, n or -1)
    await track(uid, "guard", sent)
    return sent


async def helps(uid, tid) -> bool:
    """uid ning bu ko'chadagi odamlari ittifoqdoshga yordamdami. Yordamchilarga majburiy qo'riq yo'q: jang bo'lmasa, istalgan payt qaytadi."""
    return bool(await db.val("SELECT 1 FROM territories WHERE id=? AND owner_id IS NOT NULL AND owner_id!=?", tid, uid))


def guard_locked(m) -> int:
    """Qo'riqchining majburiy muddati tugashiga necha soniya qoldi (0 — chaqirsa bo'ladi)."""
    return max(0, m["until"] - (GUARD_HOURS - GUARD_LOCK_HOURS) * 3600 - now())


@db.whole
async def recall_guards(uid, tid, utype=None, n=0):
    """Qo'riqchilarni chaqirib oladi (utype=None — hammasini; n=0 — shu turdagilarning hammasini). Tinch paytda majburiy muddati tugaganlar, ittifoqdoshga yordamga borganlar esa hammasi qaytadi."""
    await consume_food(uid)
    war = await war_enabled() or await helps(uid, tid)
    rows = [m for m in await guards_at(tid, uid) if (utype is None or m["type"] == utype) and (war or not guard_locked(m))]
    rows.sort(key=lambda m: m["until"])
    if n:
        rows = rows[:n]
    return await db.change("UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE owner_id=? AND status='guard' "
                           "AND id IN (SELECT value FROM json_each(?))", uid, json.dumps([m["id"] for m in rows]))


async def helping(uid) -> list:
    """Ittifoqdoshlar hududida turgan o'z odamlari: hudud, egasining to'dasi, soni va birinchisi qachon qaytishi."""
    return await db.all("SELECT t.*, p.gang, COUNT(*) n, MIN(m.until) until FROM members m JOIN territories t ON t.id=m.territory_id "
                        "JOIN players p ON p.user_id=t.owner_id WHERE m.owner_id=? AND m.status='guard' AND t.owner_id!=m.owner_id GROUP BY t.id", uid)


def weakness(t) -> float:
    """Razvedka zaiflashtirgan himoya ulushi (0.0–0.8). Muddat tugagach — 0."""
    return t["weak_pct"] / 100 if t["weak_until"] > now() else 0.0


def unit_power(utype) -> int:
    """Jangdagi haqiqiy qiymati: zarba × chidam (himoya va chaqqonlik bilan). Talaba ≈ 70."""
    u = UNITS[utype]
    return round(strength(u["atk"], u["hp"], u["def"], u["agi"]))


# SQL ichida bitta a'zoning kuchi (m — members jadvali)
POWER_SQL = "CASE m.type " + " ".join(f"WHEN '{u}' THEN {unit_power(u)}" for u in UNITS) + " END"


def power_of(rows) -> int:
    return int(sum(unit_power(m["type"]) for m in rows))


async def power(uid) -> int:
    """To'daning umumiy kuchi: odamlari va uyda turgan personajlari."""
    from . import heroes
    return power_of(await db.all("SELECT type FROM members WHERE owner_id=? AND status!='hospital' AND secret=0", uid)) + (await heroes.home_power(uid)).get(uid, (0, 0))[1]


# ------------------------------------------------------------------ mototsikllar
async def free_bikes(p):
    busy = await db.one("SELECT COALESCE(SUM(b_eski),0) e, COALESCE(SUM(b_kocha),0) k, COALESCE(SUM(b_kuchli),0) s "
                        "FROM attacks WHERE attacker_id=? AND done=0", p["user_id"])
    return {"eski": max(0, p["bikes_eski"] - busy["e"]), "kocha": max(0, p["bikes_kocha"] - busy["k"]),
            "kuchli": max(0, p["bikes_kuchli"] - busy["s"])}


# ------------------------------------------------------------------ ro'yxatdan o'tish
@db.tagged("reg")
@db.whole
async def create_player(uid, username, name, gang):
    """Yangi o'yinchi: 4 ta talaba va zaxiradan 1 ta ko'cha — har doim beriladi."""
    ts = now()
    await db.run("INSERT INTO players(user_id, username, name, gang, yuan, food, food_tick, beds, created, last_seen, "
                 "shield_until) VALUES(?,?,?,?,?,?,?,?,?,?,?)", uid, username, name, gang, START_YUAN, START_FOOD, ts,
                 START_BEDS, ts, ts, ts + NEWBIE_SHIELD_H * 3600)
    t = await grant_street(uid)
    await add_members(uid, "talaba", START_MEMBERS, "guard", t["id"], ts + GUARD_HOURS * 3600)
    if await db.val("SELECT 1 FROM referrals WHERE user_id=?", uid):
        await add_yuan(uid, REF_WELCOME)
    return t


# ------------------------------------------------------------------ jang
async def run_battle(att, dfn):
    """Ikki tomonlama jang. G'olib: 'att' yoki 'def'."""
    return simulate_battle(att, dfn)


def simulate_battle(att, dfn, luck=BATTLE_LUCK):
    win, st = simulate([att, dfn], luck=luck)
    return ("def" if win else "att"), st


def battle_damage(fighters) -> int:
    return int(min(DAMAGE_BATTLE_MAX, DAMAGE_BASE + fighters * DAMAGE_PER_FIGHTER))


def make_unit(m, mult=1.0, owner=None):
    """owner berilsa, uning mashg'ulot darajalari qo'shiladi."""
    u = UNITS[m["type"]]
    hp = u["hp"]
    if owner:
        mult *= 1 + TRAIN_BONUS.get(owner["tr_atk"], max(TRAIN_BONUS.values())) / 100
        hp *= 1 + TRAIN_BONUS.get(owner["tr_def"], max(TRAIN_BONUS.values())) / 100
        if owner.get("nerf") == "flu" and owner["nerf_until"] > now():         # kulfat (trouble.py)
            mult, hp = mult * (1 - TROUBLE_WEAK), hp * (1 - TROUBLE_WEAK)
    return {"id": m["id"], "owner": m["owner_id"], "type": m["type"], "hp": hp, "max": hp,
            "atk": u["atk"], "def": u["def"], "agi": u["agi"], "mult": mult}


def force(p, counts) -> float:
    """Tanlangan yigitlarning mashg'ulot bilan birga haqiqiy kuchi."""
    return sum(n * unit_strength(make_unit({"id": 0, "owner_id": 0, "type": u}, 1.0, p)) for u, n in counts.items() if n)


def arm(a) -> None:
    """Hujumchilar safi hamma bufflari bilan: a["m"] odamlar, a["p"] sardor, a["h"] personajlar -> a["u"]."""
    from . import heroes, twist
    riders = sorted([m for m in a["m"] if m["type"] != "mopedchi"], key=lambda m: -UNITS[m["type"]]["atk"])
    bikes = ["kuchli"] * a["b_kuchli"] + ["kocha"] * a["b_kocha"] + ["eski"] * a["b_eski"]
    k = TROUBLE_BIKES if a["p"].get("nerf") == "bikes" and a["p"]["nerf_until"] > now() else 1
    bonus = {} if twist.on("rain") else {m["id"]: 1 + (BIKES[b]["bonus"] - 1) * k for m, b in zip(riders, bikes)}         # jala: mototsikl zarbaga qo'shmaydi
    a["u"] = [make_unit(m, bonus.get(m["id"], 1.0), a["p"]) for m in a["m"]]
    for h in a["h"]:
        heroes.join(h, a["u"])


async def defenders(t, weak=True):
    """Ko'cha himoyasi hamma bufflari bilan: (jangchilar, qo'riqchilar qatorlari, {id: egasi}, yetakchi personajlar)."""
    from . import heroes
    if not t["owner_id"]:
        units = npc_units(t)
        if units and (garrison(t) or {}).get("kis"):
            heroes.join(heroes.kisaki(), units)
        return units, [], {}, []
    guards = await guards_at(t["id"])
    owners = {o: await get_player(o) for o in {m["owner_id"] for m in guards}}
    mult = 1 + DEFENSE_BONUS_PER_LEVEL * (t["level"] - 1)
    units = [make_unit(m, mult, owners[m["owner_id"]]) for m in guards]
    leads = await heroes.guards_of(t)
    for h in leads:
        heroes.join(h, units)
    k = 1 - weakness(t) if weak else 1
    if k < 1:               # razvedka: zarba ham, jon ham kamayadi — kuch aynan aytilgan foizga tushadi
        for u in units:
            u["mult"] *= k
            u["hp"] *= k
            u["max"] *= k
            u["gain"] = u.get("gain", 0) * k
    return units, guards, owners, leads


def reckon(name, units, edge) -> str:
    """Hammaga ko'rinadigan hisob: hujum, chidam, umumiy kuch. Bufflar foizi bu yerda yo'q — raqib bilmasin."""
    if any(u.get("hero") and u["hero"]["key"] == "kisaki" for u in units):
        return f"{name}: 💪 <b>noma'lum</b>"
    return f"{name}: ⚔️ {num(attack(units))} · ❤️ {num(endurance(units))} · 💪 <b>{num(side_power(units) * edge)}</b>"


def buffs(units, edge, weak=0.0) -> str:
    """Kuch nimadan yig'ilgani, foizlarda. Faqat o'z egasiga yuboriladi."""
    from . import heroes
    total, hero = side_power(units), sum(u.get("gain", 0) for u in units)
    base = sum(unit_power(u["type"]) for u in units if not u.get("hero"))
    gear = (total - hero) / (1 - weak) / base - 1 if base else 0
    pct = lambda x: f"{x * 100:+.0f}%".replace("-", "−")
    why = [f"{label} {pct(x)}" for label, x in (("⚙️ mashg'ulot, jihoz, daraja", gear), (next((heroes.name(u["hero"]) for u in units if u.get("hero")), ""), hero / (total - hero) if base else 0),
                                               ("🎯 tur ustunligi", edge - 1), ("🕵️ razvedka", -weak)) if abs(x) >= 0.005]
    return "📐 Kuchingizga ta'sir: " + ", ".join(why) if why else ""


# ------------------------------------------------------------------ egasiz ko'chadagi mahalliy to'da
def garrison(t):
    """Don hududini egallab turgan bosqinchi (None — yo'q)."""
    return json.loads(t["garrison"]) if t["special"] and not t["owner_id"] and t["garrison"] else None


def npc_name(t) -> str:
    """Egasiz hududni kim qo'riqlayapti."""
    g = garrison(t)
    return "Kisaki to'dasi" if g and g.get("kis") else f"Bosqinchi {g['don']} ({g['city']})" if g else "Mahalliy to'da"


def npc_counts(t) -> dict:
    """Egasiz ko'chani qo'riqlayotgan mahalliy to'da (1- va 2-toifa) yoki Don hududidagi bosqinchilar."""
    g = garrison(t)
    if g:
        return {u: n for u, n in g["units"].items() if n > 0}
    if t["owner_id"] or t["special"]:
        return {}
    if t["garrison"]:           # bu ko'chaga alohida qo'yilgan mahalliy bezorilar (pawns.py)
        return {u: n for u, n in json.loads(t["garrison"])["units"].items() if n > 0}
    return {u: n for u, k in TIERS[t["tier"]]["npc"].items() if (n := round(k * t["npc"] / 100))}


def npc_units(t) -> list:
    return [make_unit({"id": 0, "owner_id": 0, "type": u}) for u, n in npc_counts(t).items() for _ in range(n)]


async def attack_block(p, t, owner):
    """Nega bu hududga hujum qilib bo'lmasligini aytadi (None — mumkin)."""
    uid, ts = p["user_id"], now()
    if t["owner_id"] == uid:
        return "Bu o'zingizning hududingiz."
    if owner is None:
        if t["special"] and npc_counts(t):
            return None
        if t["special"]:
            return "Taxt hozir bo'sh — yangi Don tez orada aniqlanadi."
        if not t["open"]:
            return "Bu ko'cha hozircha yopiq."
        return None
    if same_alliance(p, owner):
        return "Ittifoqdoshingizga hujum qila olmaysiz."
    if owner["shield_until"] > ts and not t["special"]:
        return f"🛡 Bu to'da {left(owner['shield_until'] - ts)} himoyada." if pack_shield(owner) else f"🐣 Bu to'da yangi — {left(owner['shield_until'] - ts)} himoyada."
    if t["shield_until"] > ts:
        return f"🕊 Bu ko'chada tinchlik: yana {left(t['shield_until'] - ts + 59)} hujum qilib bo'lmaydi."
    return None


async def attacks_out(uid) -> int:
    """Hali qaytmagan hujumlar: yo'ldagilar, jangdagilar va jangdan keyin politsiya ushlab turganlar."""
    return await db.val("SELECT (SELECT COUNT(*) FROM attacks WHERE attacker_id=? AND done=0) + (SELECT COUNT(DISTINCT m.attack_id) FROM members m "
                        "JOIN attacks a ON a.id=m.attack_id WHERE m.owner_id=? AND m.status='attack' AND a.done=1)", uid, uid)


def attacks_full() -> str:
    return f"Birdaniga ko'pi bilan {ATTACKS_MAX} ta hujum yuborsa bo'ladi. Yuborgan odamlaringizdan biri qaytishini kuting."


@db.whole
async def launch_attack(p, tid, counts, hero=0, force=False, extra=0):
    """Hujumni boshlaydi. (ok, xabar, attack_id). force — Kisaki buyrug'i: hujumlar soni va mototsikl cheklamaydi. extra — yetakchi yoniga qo'shimcha boradigan legendar."""
    uid = p["user_id"]
    if not await war_enabled():
        return False, "Urush hozir yopiq.", None
    t = await get_territory(tid)
    if not t:
        return False, "Hudud topilmadi.", None
    owner = await get_player(t["owner_id"]) if t["owner_id"] else None
    reason = await attack_block(p, t, owner)
    if reason:
        return False, reason, None
    from . import twist
    if not force and await attacks_out(uid) >= twist.attacks_max():
        return False, attacks_full(), None
    from . import kisaki, pawns
    if not t["special"] and await slots_used(uid) >= MAX_TERRITORIES and not await kisaki.ordered(uid, tid) and not await pawns.ordered(uid, tid):
        return False, (f"Sizda {MAX_TERRITORIES} ta hudud (yoki yo'ldagi hujumlar bilan) to'la. "
                       "Avval bittasidan voz keching yoki soting."), None
    if await db.val("SELECT COUNT(*) FROM attacks WHERE attacker_id=? AND territory_id=? AND done=0", uid, tid):
        return False, "Bu hududga hujumingiz allaqachon yo'lda.", None
    home = await home_counts(uid)
    if sum(counts.values()) <= 0:
        return False, "Hujumga hech kim tanlanmadi.", None
    for u, n in counts.items():
        if n > home[u]:
            return False, f"Uyda {UNITS[u]['name']} yetarli emas.", None
    from . import heroes
    fit = {h["id"]: h for h in await heroes.ready(uid)}
    if hero and hero not in fit or extra and extra not in fit:
        return False, "Bu personaj hozir band, dam olyapti yoki och.", None
    if extra and (extra == hero or not heroes.legend(fit[extra])):
        return False, "Har hujumga bitta personaj boradi.", None
    need = sum(n for u, n in counts.items() if u != "mopedchi")
    fb = await free_bikes(p)
    if need > sum(fb.values()) and not force:
        return False, f"Mototsikl yetarli emas: {need} ta kerak, bo'shi {sum(fb.values())} ta.", None
    used = {}
    for k in BIKE_BEST_FIRST:
        used[k] = min(fb[k], need)
        need -= used[k]
    ts = now()
    aid = await db.run("INSERT INTO attacks(attacker_id, defender_id, territory_id, arrive_at, b_eski, b_kocha, b_kuchli, created, alias) "
                       "VALUES(?,?,?,?,?,?,?,?,?)", uid, t["owner_id"], tid, ts + WAR_TRAVEL_MIN * 60,
                       used["eski"], used["kocha"], used["kuchli"], ts, await kisaki.mask(uid, t))
    for u, n in counts.items():
        if n:
            await db.run("UPDATE members SET status='attack', attack_id=? WHERE id IN "
                         "(SELECT id FROM members WHERE owner_id=? AND status='home' AND type=? ORDER BY secret DESC, id LIMIT ?)", aid, uid, u, n)
    for h in filter(None, (hero, extra)):
        await db.run("UPDATE heroes SET status='attack', attack_id=? WHERE id=? AND user_id=? AND status='home'", aid, h, uid)
    if owner:       # birovga hujum qilgan to'da himoyadan chiqadi
        await db.run("UPDATE players SET shield_until=0 WHERE user_id=?", uid)
    elif pack_shield(p := await get_player(uid)):       # pack himoyasini egasiz ko'chaga hujum ham yechadi, yangilarniki qoladi
        await db.run("UPDATE players SET shield_until=? WHERE user_id=?", p["shield_base"], uid)
    await track(uid, "attack")
    return True, "ok", aid


async def alarm(bot, p, t, aid):
    """Hudud egasiga: unga hujum yo'lga chiqdi."""
    from .ui import kb
    defender = await get_player(t["owner_id"]) if t["owner_id"] else None
    if not defender:
        return
    a = await db.one("SELECT alias, kis, arrive_at, (SELECT COUNT(*) FROM members m WHERE m.attack_id=attacks.id) c FROM attacks WHERE id=?", aid)
    await notify(bot, defender["user_id"],
                 f"🚨 <b>HUJUM!</b>\n\n<b>{esc(a['alias'] or p['gang'])}</b> to'dasi bikelarini minib "
                 f"<b>{esc(tname(t))}</b> hududingizga yo'lga chiqdi!\n"
                 f"👥 Hujumchilar: {bluff(a, a['c'])} kishi\n"
                 f"⏱ {max(WAR_TRAVEL_MIN, round((a['arrive_at'] - now()) / 60))} daqiqadan keyin yetib keladi, jang {FIGHT_SEC // 60} daqiqa davom etadi.\n"
                 f"🛡 Hozir hududda: {len(await guards_at(t['id']))} qo'riqchi", kb(defence_rows(defender, t["id"], aid)))


def bed_price(beds) -> int:
    return BED_PRICE_BASE + BED_PRICE_STEP * (beds - START_BEDS)


async def hospital_used(uid) -> int:
    return await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND status='hospital'", uid)


LOST = ContextVar("lost", default=None)       # bosqin yozuvi: kim halok bo'ldi va kim palataga yotdi (bekor qilish uchun)


@db.whole
async def handle_wounded(units_down, fatal, rate):
    """Yiqilganlar taqdiri: rate qismi joyida halok bo'ladi, qolgani palataga yotadi,
    palata yetmasa o'ladi (fatal) yoki to'dadan ketadi. {owner: (halok, kasalxonaga, ketdi)}"""
    by_owner = {}
    for u in units_down:
        if u["owner"]:              # mahalliy to'da a'zolari bazada yo'q
            by_owner.setdefault(u["owner"], []).append(u["id"])
    until = now() + HOSPITAL_HOURS * 3600
    res = {}
    for owner, ids in by_owner.items():
        p = await get_player(owner)
        random.shuffle(ids)                 # nechta halok bo'lishi hisob bilan, kim ekani — tasodifan
        k = len(ids) * rate
        k = int(k) + (random.random() < k % 1)
        dead, hurt = ids[:k], ids[k:]
        free = max(0, p["beds"] - await hospital_used(owner))
        to_bed, lost = hurt[:free], hurt[free:]
        rec = LOST.get()
        if rec is not None:
            was = {r["id"]: r for r in await db.all("SELECT id, type, status, territory_id, until, secret FROM members WHERE id IN (SELECT value FROM json_each(?))", json.dumps(ids))}
            post = lambda r: [r["territory_id"], r["until"]] if r["status"] == "guard" or r["status"] == "border" and r["territory_id"] else [None, None]      # qo'riqdagi o'rni (chegaraga o'sha yerdan borgan bo'lsa ham)
            rec["hurt"] += [[i, *post(was[i])] for i in to_bed if i in was]
            rec["dead"] += [[owner, was[i]["type"], *post(was[i]), was[i]["secret"]] for i in dead + lost if i in was]
        await db.many("UPDATE members SET status='hospital', territory_id=NULL, attack_id=NULL, invasion_id=NULL, until=? WHERE id=? AND owner_id=?",
                      [(until, i, owner) for i in to_bed])
        await db.many("DELETE FROM members WHERE id=? AND owner_id=?", [(i, owner) for i in dead + lost])
        res[owner] = (len(dead) + (len(lost) if fatal else 0), len(to_bed), 0 if fatal else len(lost))
        await track(owner, "dead", len(dead) + len(lost))
    return res


def loss_text(r, healthy=None) -> str:
    dead, hosp, gone = r
    return (f"☠️ halok {dead}, 🏥 jarohatlandi {hosp}" + (f", 🚶 palata yetmay ketdi {gone}" if gone else "")
            + (f", 💪 sog' {healthy}" if healthy is not None else ""))


def police_chance(fighters: int) -> float:
    return min(POLICE_MAX, POLICE_BASE + POLICE_PER_FIGHTER * fighters)


# ------------------------------------------------------------------ Tokio Doni
async def get_hq():
    return await db.one("SELECT * FROM territories WHERE special=1")


async def season_no() -> int:
    return int(await db.get_setting("season_no", 1))


@db.tagged("income")
@db.whole
async def make_room(bot, uid, keep=0):
    """Don hududi ham 5 talik chegaraga kiradi: joy bo'lmasa, eng kam daromadli ko'cha egasiz qoladi."""
    ts = [t for t in await territories_of(uid) if not t["special"] and t["id"] != keep]
    have = await db.val("SELECT COUNT(*) FROM territories WHERE owner_id=? AND id!=?", uid, keep)
    if have < MAX_TERRITORIES:
        return []
    extra = max(1, have - most("MAX_TERRITORIES") + 1)          # chegara kamaytirilgan bo'lsa, eskidan ko'pi borning faqat bittasi ketadi
    ts.sort(key=lambda t: LEVEL_INCOME[t["level"]] * TIERS[t["tier"]]["mult"])
    for t in ts[:extra]:
        y, f = await grab_income(t)
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", y, f, uid)
        await free_territory(t["id"])
        await db.run("UPDATE territories SET open=1 WHERE id=?", t["id"])
        await notify(bot, uid, f"🗺 Hududlar chegarasi {MAX_TERRITORIES} ta: Don hududi uchun joy bo'shatildi — "
                               f"<b>{esc(tname(t))}</b> egasiz qoldi.")
    return ts[:extra]


@db.whole
async def enthrone(bot, uid, how, quiet=False):
    """Don hududini beradi va yangi Donni e'lon qiladi."""
    hq = await get_hq()
    await make_room(bot, uid, hq["id"])
    await release_guards(hq["id"])
    await take_territory(hq["id"], uid, 5, CAPTURE_SHIELD_MIN)
    await crown(bot, uid, how, quiet)


@db.whole
async def dethrone():
    """Taxtni bo'shatadi: yangi Don DON_START_DELAY_H soatdan keyin aniqlanadi."""
    hq, ts = await get_hq(), now()
    await release_guards(hq["id"])
    await db.run("UPDATE territories SET owner_id=NULL, pending=0, food_pending=0, shield_until=0, weak_until=0, garrison='' WHERE id=?", hq["id"])
    await db.run("UPDATE don_log SET until=? WHERE until IS NULL", ts)
    await db.set_setting("don_decree", "")
    await db.set_setting("don_from", ts + DON_START_DELAY_H * 3600)


@db.whole
async def crown(bot, uid, how, quiet=False):
    """Yangi Donni tarixga yozadi va shaharga e'lon qiladi (Don hududi allaqachon uniki)."""
    p, ts = await get_player(uid), now()
    old = await db.one("SELECT * FROM don_log WHERE until IS NULL ORDER BY id DESC LIMIT 1")
    await db.run("UPDATE don_log SET until=? WHERE until IS NULL", ts)
    await db.run("INSERT INTO don_log(user_id, gang, season, since) VALUES(?,?,?,?)", uid, p["gang"], await season_no(), ts)
    from . import book
    await book.add("don", gang=p["gang"], name=p["name"])
    await db.set_setting("don_decree", "")
    await add_xp(uid, 100)
    from .handlers.alliance import free_don
    await free_don(bot, uid)
    if old and old["user_id"] != uid:
        if old["real_at"]:
            how += f". 👑 Haqiqiy Don {esc(old['gang'])} taxtdan qulatildi" + (", darbarlik to'xtadi" if TRIBUTE else "")
        await notify(bot, old["user_id"], f"🎩 Siz endi Don emassiz. Taxtda {left(ts - old['since'])} o'tirdingiz. Qaytarib oling!")
    await notify(bot, uid, "🎩 <b>SIZ — TOKIO DONISIZ!</b>\n\n"
                           f"Tokioning eng mashhur joyi — <b>{DON_STREET[1]}</b> sizniki: soatiga {DON_INCOME} ¥ "
                           f"({MAX_TERRITORIES} ta hudud chegarasiga kiradi).\n"
                           "⚠️ Endi hamma shu taxtni xohlaydi. Don hududiga qo'riqchi va to'siq qo'ying!\n"
                           f"👑 Uni ketma-ket {REAL_DON_WARS} urush kuni ({REAL_DON_DAYS} sutka) boy bermasangiz, haqiqiy Don bo'lasiz" + (" va shahar har kuni darbarlik to'laydi." if TRIBUTE else "."))
    text = (f"🎩 <b>TOKIODA YANGI DON!</b>\n\n<b>{esc(p['name'])}</b> ({esc(p['gang'])}) {how}.\n"
            f"Endi {DON_STREET[1]} uniki. Taxtni tortib olmoqchi bo'lgan — urush paytida Don hududiga hujum qilsin!")
    if not quiet:
        await group_post(bot, text)
        for r in await db.all("SELECT user_id FROM players WHERE banned=0 AND user_id!=?", uid):
            await info(bot, r["user_id"], text)


# ------------------------------------------------------------------ jang hikoyasi
INTROS = [
    "🌙 Yarim tunda {n} ta motor ovozi {street}ni titratdi. {gangs} keldi.",
    "🌆 Shom qorong'isida {gangs} {street}ga bostirib kirdi!",
    "🏮 Ko'cha chiroqlari ostida {n} kishi saf tortdi. Havoda benzin hidi, oldinda — {gangs}.",
    "💨 {street}da chang-to'zon ko'tarildi: {gangs} bikelarda yetib keldi!",
    "🌧 Yomg'irli kechada {street}da faralar chaqnadi. {gangs} bir og'iz gapirmay pastga tushdi.",
]
HERO_NAMES = ["Akira", "Ren", "Daichi", "Kaito", "Sota", "Haruki", "Tatsuo", "Shin", "Yuji", "Goro", "Masaru", "Hiro", "Nobu", "Jiro", "Takumi"]
PHASES = {
    "crush": ["Bu jang emas, qirg'in edi: <b>{win}</b> raqibni har tomondan o'rab oldi va bir necha daqiqada ezib tashladi.",
              "Kuch ustunligi o'z ishini qildi — <b>{win}</b> to'lqindek bosib keldi, <b>{lose}</b>ning safi bir zarbdayoq buzildi."],
    "good": ["<b>{lose}</b> mardona turdi, lekin <b>{win}</b>ning kuchi ko'proq edi — saf asta-sekin orqaga surildi.",
             "Boshida kuchlar tengdek ko'rindi, ammo <b>{win}</b> qanotdan aylanib o'tib, raqibni qisib qo'ydi."],
    "even": ["Hech kim bir qadam ham chekinmadi. Asfalt qonga belandi, taqdirni oxirgi zarbalar hal qildi — <b>{win}</b> oyoqda qoldi.",
             "Uzoq va shafqatsiz jang bo'ldi: goh u, goh bu tomon ustun keldi. Oxirida <b>{win}</b> bardosh berdi."],
    "upset": ["Hech kim buni kutmagandi: kamchilik bo'lsa ham, <b>{win}</b> to'g'ri tanlangan yigitlari bilan jang taqdirini o'zgartirdi!",
              "<b>{lose}</b> ko'pchilik edi, lekin <b>{win}</b> aql bilan urishdi va mo''jiza ko'rsatdi!"],
}


def phase_text(pw, w, names) -> str:
    """Jang qanday kechgani — kuchlar nisbatiga qarab."""
    others = [i for i in range(len(pw)) if i != w]
    ratio = pw[w] / max(1, max(pw[i] for i in others))
    key = "crush" if ratio >= 2.5 else "good" if ratio >= 1.25 else "even" if ratio >= 0.85 else "upset"
    return random.choice(PHASES[key]).format(win=names[w], lose=" va ".join(names[i] for i in others))


async def bounce(bot, a, t, def_p):
    """Hujum manziliga yetdi-yu, jang bo'lmaydigan holatlar. Sababini qaytaradi (None — jang)."""
    p = a["p"]
    if def_p and (def_p["user_id"] == p["user_id"] or same_alliance(p, def_p)):
        return "hudud endi sizniki" + (" yoki ittifoqdoshingizniki." if ALLIANCE_ON else ".")
    if def_p and def_p["user_id"] != a["defender_id"] and not t["special"] and def_p["shield_until"] > now():
        return "ko'chani hali himoyada turgan yangi to'da egallab oldi."
    if def_p is None and not t["special"] and await territory_count(p["user_id"]) >= MAX_TERRITORIES:
        return "ko'cha egasiz edi, lekin hududlaringiz soni to'la."
    return None


@db.whole
async def go_back(bot, a, t, why):
    from . import heroes
    await db.run("UPDATE attacks SET done=1, result='back' WHERE id=?", a["id"])
    await db.run("UPDATE members SET status='home', attack_id=NULL WHERE attack_id=? AND status='attack'", a["id"])
    await heroes.send_home("attack_id=? AND status='attack'", a["id"])
    await notify(bot, a["attacker_id"], "↩️ Odamlaringiz jangsiz uyga qaytdi." if a["kis"] else f"↩️ {esc(tfull(t))}: {why} To'dangiz uyga qaytdi.")


@db.whole
async def arrive(bot, a, ts):
    """To'da yetib keldi: himoya yonib turgan bo'lsa kutadi, jang ketayotgan bo'lsa qo'shiladi, aks holda jang boshlanadi."""
    from .ui import kb
    a = await db.one("SELECT * FROM attacks WHERE id=? AND done=0 AND fight=0", a["id"])
    if not a:
        return
    tid = a["territory_id"]
    t = await get_territory(tid)
    owner = await get_player(t["owner_id"]) if t["owner_id"] else None
    a["p"] = me = await attacker(a)
    crew = await db.val("SELECT COUNT(*) FROM members WHERE attack_id=? AND status='attack'", a["id"])
    why = await bounce(bot, a, t, owner) if crew else "yo'lda hech kim qolmadi."
    if why:
        await go_back(bot, a, t, why)
        return
    street, end = esc(tname(t)), await fight_end(tid)
    if end and a["arrive_at"] >= end:       # bu jang tugab bo'ldi, natijasi hozir chiqadi
        return
    if not end and owner and t["shield_until"] > ts:
        await db.run("UPDATE attacks SET arrive_at=? WHERE id=?", t["shield_until"], a["id"])
        if not a["kis"]:
            await notify(bot, me["user_id"], f"🕊 To'dangiz <b>{street}</b>ga yetib keldi, lekin u yerda hozirgina jang bo'lgan va himoya yonib turibdi.\n"
                                             f"⏱ {spell(t['shield_until'] - ts)}dan keyin <b>{esc(owner['gang'])}</b> bilan jang boshlanadi.")
        return
    fresh, end = not end, end or a["arrive_at"] + FIGHT_SEC
    await db.run("UPDATE attacks SET fight=? WHERE id=?", end, a["id"])
    if end <= ts:       # bot o'chib turgan: natija shu zahoti chiqadi
        return
    others = [await attacker(x) | {"kis": x["kis"]} for x in await db.all("SELECT * FROM attacks WHERE territory_id=? AND done=0 AND fight>0 AND id!=?", tid, a["id"])]
    mates = [x for x in others if same_alliance(x, me)]
    foes = [esc(x["gang"]) for x in others if x not in mates] + ([esc(owner["gang"])] if owner else [esc(npc_name(t))] if npc_counts(t) else [])
    clock = f"⏱ Jang tugashiga: {spell(end - ts)}"
    title = "Jang boshlandi!" if fresh else "Davom etayotgan jangga qo'shildingiz!"
    if not a["kis"]:            # Kisaki sherigi qayerda urishayotganini jang tugaguncha bilmaydi
        await notify(bot, me["user_id"],
                 f"⚔️ <b>{title}</b>\n📍 {esc(tfull(t))}\n\n"
                 + (f"🔥 Raqib: <b>{', '.join(foes)}</b>\n" if foes else "🏙 Ko'cha bo'sh. Boshqa to'da yetib kelmasa, jangsiz sizniki bo'ladi.\n")
                 + (f"🤝 Siz bilan bir tomonda: <b>{', '.join(esc(x['gang']) for x in mates)}</b>\n" if mates else "")
                 + f"{clock}\nShu vaqt ichida yetib kelgan to'dalar ham jangga qo'shiladi.")
    for x in [x for x in others if not x["kis"]]:
        await notify(bot, x["user_id"], f"🔥 {street}dagi jangga <b>{esc(me['gang'])}</b> ham qo'shildi: {crew} kishi!"
                                        + (" 🤝 U siz bilan bir tomonda." if x in mates else "") + f"\n{clock}")
    if owner and a["kis"] != 2:
        fresh = fresh or not any(x["kis"] != 2 for x in others)          # sukutdagi jangni egasi bilmaydi
        await notify(bot, owner["user_id"],
                     (f"⚔️ <b>{street}da JANG BOSHLANDI!</b>\n\n" if fresh else f"🔥 <b>{street}dagi jangga yana bir to'da qo'shildi!</b>\n\n")
                     + f"👥 <b>{esc(me['gang'])}</b>: {bluff(a, crew)} kishi\n🛡 Hududda: {len(await guards_at(tid))} qo'riqchi\n{clock}\n\n"
                     "Jang tugaguncha yana odam yuborishingiz mumkin.", kb(defence_rows(owner, tid, a["id"])))


@db.whole
async def warn_next(bot, tid, was):
    """Jang tugadi, lekin yo'lda yana to'dalar bor: ular himoya tugagach ko'chaning hozirgi egasi bilan jang qiladi."""
    from .ui import kb
    t = await get_territory(tid)
    owner = await get_player(t["owner_id"]) if t["owner_id"] else None
    if not owner:
        return
    if owner["user_id"] != was:         # oldingi egasi so'ragan yordam yangisiga o'tmaydi
        await db.run("UPDATE attacks SET help_requested=0, help_ordered=0 WHERE territory_id=? AND done=0", tid)
    lines, first = [], None
    for a in await db.all("SELECT a.*, (SELECT COUNT(*) FROM members m WHERE m.attack_id=a.id AND m.status='attack') crew "
                          "FROM attacks a WHERE territory_id=? AND done=0 ORDER BY arrive_at, id", tid):
        a["p"] = p = await attacker(a)
        why = await bounce(bot, a, t, owner)
        if why:             # ko'chani ittifoqdoshi yoki himoyadagi yangi to'da oldi — behuda yurmaydi
            await go_back(bot, a, t, why)
            continue
        seen = a["kis"] != 2
        first = first or seen and a["id"]
        wait = spell(max(a["arrive_at"], t["shield_until"]) - now())
        if seen:
            lines.append(f"• <b>{esc(p['gang'])}</b>: {bluff(a, a['crew'])} kishi, ⏱ {wait}dan keyin")
        if owner["user_id"] != was and not a["kis"]:
            await notify(bot, p["user_id"], f"📣 Siz borayotgan <b>{esc(tname(t))}</b>ni <b>{esc(owner['gang'])}</b> egallab oldi.\n"
                                            f"⏱ {wait}dan keyin u bilan jang qilasiz.")
    if lines:
        await notify(bot, owner["user_id"], f"🚨 <b>{esc(tname(t))}ga yana hujum bo'ladi!</b>\n\n" + "\n".join(lines)
                     + "\n\n🛡 Himoya tugaguncha qo'riqchi qo'yib oling!", kb(defence_rows(owner, tid, first)))


@db.tagged("war")
@db.whole
async def resolve_attack(bot, aid):
    """Jang yakuni. FIGHT_SEC ichida yetib kelgan hamma to'da bitta jangda to'qnashadi: hamma hammaga qarshi,
    bir ittifoqdagilar esa birga."""
    from . import heroes, pawns
    first = await db.one("SELECT * FROM attacks WHERE id=?", aid)
    if not first or first["done"]:
        return
    tid = first["territory_id"]
    t = await get_territory(tid)
    def_p = await get_player(t["owner_id"]) if t["owner_id"] else None
    live = []
    for a in await db.all("SELECT * FROM attacks WHERE territory_id=? AND done=0 AND arrive_at<? ORDER BY arrive_at, id",
                          tid, first["fight"] or first["arrive_at"] + FIGHT_SEC):
        a["h"] = await heroes.crew_of(a["id"])
        await db.run("UPDATE attacks SET done=1 WHERE id=?", a["id"])
        a["p"] = await attacker(a)
        a["m"] = await db.all("SELECT * FROM members WHERE attack_id=? AND status='attack'", a["id"])
        why = await bounce(bot, a, t, def_p) if a["m"] else "yo'lda hech kim qolmadi."
        if why:
            await go_back(bot, a, t, why)
        else:
            live.append(a)
    if not live:
        return
    aid = live[0]["id"]
    if def_p:           # yo'lga chiqqanda ko'cha egasiz yoki boshqaniki bo'lgan bo'lishi mumkin
        for a in live:
            await db.run("UPDATE attacks SET defender_id=? WHERE id=?", def_p["user_id"], a["id"])
            await db.run("UPDATE players SET shield_until=0 WHERE user_id=?", a["attacker_id"])

    # --- tomonlar: bir ittifoqdagi hujumchilar birga jang qiladi, himoya (yoki mahalliy to'da) — oxirgi tomon
    teams = {}
    for a in live:
        arm(a)
        teams.setdefault(a["p"]["commander_id"] or a["p"]["user_id"], []).append(a)
    teams = list(teams.values())
    def_u, guards, owners, leads = await defenders(t)
    helpers = {o for o in owners if def_p and o != def_p["user_id"]}
    npc = None if def_p else garrison(t)
    att_u = [u for a in live for u in a["u"]]
    sides = [[u for a in team for u in a["u"]] for team in teams] + [def_u]
    D = len(teams)          # himoya tomonining raqami
    names = [" + ".join(esc(a["p"]["gang"]) for a in team) for team in teams] \
        + [esc(def_p["gang"]) if def_p else esc(npc_name(t))]
    edge = matchup(sides)                                    # tur ustunligi
    power0 = [side_power(s) for s in sides]
    real = [p * e for p, e in zip(power0, edge)]             # shu jangdagi haqiqiy kuch
    folk = [[u for u in s if not u.get("hero")] for s in sides]        # personaj odam soniga kirmaydi
    size0 = [len(s) for s in folk]
    kinds = [count_str(count_members(s)) for s in folk]

    tier = TIERS[t["tier"]]
    head = "🎩 <b>TAXT UCHUN JANG</b>" if t["special"] else \
        "⚔️ <b>UCH TOMONLAMA JANG!</b>" if D + bool(def_u) == 3 else "⚔️ <b>KATTA TO'QNASHUV!</b>" if D + bool(def_u) > 3 else "⚔️ <b>TO'DALAR JANGI</b>"
    lines = [head, f"📍 {esc(tfull(t))} — {tier['emoji']} {tier['name']}, ⭐{t['level']}", ""]
    for i in range(D):
        lines.append(f"🔥 Hujumchi: <b>{names[i]}</b> — {size0[i]} kishi ({kinds[i]})")
    if def_p:
        lines.append(f"🛡 Himoyachi: <b>{names[D]}</b> — " + (f"{size0[D]} kishi ({kinds[D]})" if guards else "faqat yetakchi qo'riqlayapti" if leads else "qo'riqchi yo'q!")
                     + (f", shundan {sum(1 for m in guards if m['owner_id'] in helpers)} tasi ittifoqdoshlardan" if helpers else ""))
    elif def_u:
        lines.append(f"🥷 Ko'chani {names[D]} qo'riqlayotgan edi — {size0[D]} kishi ({kinds[D]})")
    else:
        lines.append("🏙 Ko'cha egasiz edi" if not t["special"] else "🎩 Taxt bo'sh edi")
    for i, h in [(i, h) for i, team in enumerate(teams) for a in team for h in a["h"]] + [(D, h) for h in leads]:
        lines.append(f"{names[i]} yetakchisi: <b>{heroes.name(h)}</b> ({heroes.level(h)}-daraja)")
    if sum(bool(s) for s in sides) > 1:
        lines += ["", "📐 <b>Kuchlar hisobi</b> (hujum · chidam · kuch)"] + [
            reckon(f"{'🔥' if i < D else '🛡' if def_p else '🥷'} {names[i]}", s, edge[i])
            for i, s in enumerate(sides) if s]
    lines += ["", random.choice(INTROS).format(n=sum(size0[:D]), street=esc(t["name"]),
                                              gangs=" va ".join(f"<b>{names[i]}</b>" for i in range(D)))]
    if def_p and D == 1:
        lines.append(f"<b>{names[0]}</b> to'dasi <b>{names[D]}</b>ning hududiga hujum boshladi.")
    if D > 1:
        lines.append("Kutilmagan voqea: jang ustiga <b>yana to'dalar</b> yetib keldi. Endi hamma hammaga qarshi!")

    # --- 1) To'siq
    fatal = random.random() < DEATH_CHANCE
    repelled, sieged = False, False
    if def_p and t["barricade_hp"] > 0:
        sieged = True
        broken, dealt, k = siege(att_u, t["barricade_hp"])
        men = [u for u in att_u if not u.get("hero")]
        k = min(k, len(men))
        for u in random.sample(men, k):
            u["hp"] = 0
        repelled = not broken
        await db.run("UPDATE territories SET barricade_hp=? WHERE id=?", 0 if broken else t["barricade_hp"] - dealt, tid)
        lines.append(f"🚧 Yo'lni {t['barricade_level']}-darajali to'siq to'sib turardi. " + (
            "Hujumchilar uni <b>ag'darib tashladi</b>" + (f", lekin to'siq ustida {k} kishi yiqildi." if k else " — hech kim to'xtata olmadi!") if broken else
            f"Hujumchilar {int(dealt)} zarba berdi, {k} kishisini yo'qotdi, ammo <b>to'siqni buza olmadi</b> "
            f"(qoldi: {int(t['barricade_hp'] - dealt)}/{BARRICADE[t['barricade_level']]['hp']} HP)."))

    # --- 2) Jang
    st = None
    active = [i for i, s in enumerate(sides) if any(u["hp"] > 0 for u in s)]
    if repelled:
        w = D
    elif len(active) == 1:
        w = active[0]
        lines.append("Qo'riqchi yo'q edi — hudud <b>jangsiz</b> qo'ldan ketdi!" if def_p else "Hech kim qarshilik ko'rsatmadi.")
    else:
        w, st = simulate(sides)
        if w == D and npc and not any(u["hp"] > 0 for u in folk[D]):       # Kisakining bir o'zi qolmaydi: oxirgi odami ham oyoqda
            folk[D][-1]["hp"] = 1
        lines.append(phase_text([power0[i] for i in active], active.index(w), [names[i] for i in active]))
        lines.append(f"🥊 {st['rounds']} raund, {st['hits']} zarba, {st['dodges']} marta chap berildi, {st['adv']} ta ustun zarba.")
        lines += heroes.fired(st, names)
        best = max((u for s in sides for u in s), key=lambda u: u.get("kills", 0))
        if best.get("kills", 0) >= 2:
            i = next(i for i, s in enumerate(sides) if any(u is best for u in s))
            lines.append(f"🏅 Jang qahramoni: {heroes.name(best['hero']) if best.get('hero') else UNITS[best['type']]['emoji'] + ' ' + random.choice(HERO_NAMES)} ({names[i]}) — {best['kills']} raqibni yiqitdi!")

    from . import clash
    await db.after(clash.finish, tid, names, w, st and st["trace"])

    # --- 3) Yo'qotishlar
    foe = lambda i: sum(real) - real[i]
    losses, dead_total = {}, 0
    lines += ["", "📊 <b>Yo'qotishlar</b>"]
    for i, s in enumerate(folk):
        if not s:
            continue
        down = [u for u in s if u["hp"] <= 0]
        r = await handle_wounded(down, fatal, DEATH_BASE if repelled else death_rate(real[i], foe(i), i == w))
        losses.update(r)
        tot = tuple(sum(x[k] for x in r.values()) for k in range(3))
        dead_total += tot[0] + tot[2]
        icon = "🔥" if i < D else "🛡"
        lines.append(f"{icon} {names[i]} ({size0[i]}): " + (loss_text(tot, size0[i] - len(down)) if r or not down else
                                                           f"💥 yiqildi {len(down)}, 💪 oyoqda {size0[i] - len(down)}"))
    if def_p and not def_u:
        lines.append(f"🛡 {names[D]}: yo'qotish yo'q (qo'riqchi qo'yilmagan)")
    kills = {}
    for s in sides:
        for u in s:
            o = u["hero"]["user_id"] if u.get("hero") else u["owner"]
            if u.get("kills") and o:
                kills[o] = kills.get(o, 0) + u["kills"]
    if repelled:
        kills = {def_p["user_id"]: sum(1 for u in att_u if u["hp"] <= 0 and u["owner"])}
    for o, n in kills.items():
        await track(o, "kill", n)
    await db.run("UPDATE attacks SET dead=? WHERE id=?", dead_total, aid)

    # --- 4) Oqibat
    for a in live:
        await db.run("UPDATE attacks SET result=? WHERE id=?", "def" if w == D else "lost", a["id"])
    extra = {}              # shaxsiy qo'shimcha: {uid: [satr]}
    note = lambda uid, text: extra.setdefault(uid, []).append(text)
    for a in live:
        if a["alias"]:
            note(a["attacker_id"], f"🎭 Bu jangda hamma sizni «{esc(a['alias'])}» deb bildi")
    if sum(bool(s) for s in sides) > 1:             # bufflar foizini har kim faqat o'zinikini ko'radi
        own = [(a["attacker_id"], buffs(a["u"], edge[i])) for i, team in enumerate(teams) for a in team]
        if def_p and def_u:
            own.append((def_p["user_id"], buffs(def_u, edge[D], weakness(t))))
        for uid, text in own:
            if text:
                note(uid, text)
    for uid, text in (await heroes.after_battle([u for s in sides for u in s])).items():
        note(uid, text)
    fighters = sum(size0)
    dmg_new = min(MAX_DAMAGE, t["damage"] + battle_damage(fighters)) if st and (def_p or w != D) else t["damage"]
    standing = [sum(1 for u in s if u["hp"] > 0) for s in sides]
    crowned = None
    lines.append("")
    if w == D:
        lines.append("🏁 Hujumchilar <b>chekindi</b> — hujum besamar ketdi!" if any(standing[:D]) else
                     "🏁 Hujumchilardan <b>birortasi ham oyoqda qolmadi</b> — hujum besamar ketdi!")
        if def_p:
            lines.append(f"🏆 <b>{names[D]}</b> hududini himoya qilib qoldi.")
            await settle(t)
            await db.run("UPDATE territories SET damage=?, shield_until=? WHERE id=?", dmg_new, now() + DEFENDED_SHIELD_MIN * 60, tid)
            # 1-2 kishilik soxta hujum bilan do'stiga obro' sovg'a qilib bo'lmaydi
            if sum(power0[:D]) >= SERIOUS_ATTACK * (power0[D] + t["barricade_hp"] * 1.5):
                await track(def_p["user_id"], "defend")
                await track(def_p["user_id"], "battle_win")
                await add_xp(def_p["user_id"], 40)
                note(def_p["user_id"], "✨ +40 obro' — hududni saqlab qoldingiz!")
                for h in helpers:
                    await track(h, "help")
                    await add_xp(h, 30)
                    note(h, "🤝 +30 obro' — ittifoqdoshga yordam uchun rahmat!")
                for a in live:
                    await add_xp(a["attacker_id"], 10)
        else:
            left_npc = sum(1 for u in folk[D] if u["hp"] > 0)
            g = garrison(t)
            if g:               # yiqilganlar o'rni to'lmaydi: shahar ularni to'lqin-to'lqin charchatishi mumkin
                g["units"] = count_members([u for u in folk[D] if u["hp"] > 0])
                await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps(g) if left_npc else "", tid)
                lines.append(f"🥷 {names[D]} chorrahani bermadi: <b>{num(left_npc)} kishi</b> qoldi. Yiqilganlari safdan chiqdi — yana hujum qiling!")
            elif t["garrison"]:
                await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps({"units": count_members([u for u in def_u if u["hp"] > 0])}) if left_npc else "", tid)
                lines.append(f"🥷 Mahalliy bezorilar ko'chani bermadi: <b>{left_npc} kishi</b> qoldi.")
            else:
                full = sum(tier["npc"].values())
                await db.run("UPDATE territories SET npc=? WHERE id=?", max(1, round(100 * left_npc / full)), tid)
                lines.append(f"🥷 Mahalliy to'da ko'chani bermadi (ulardan {left_npc} kishi oyoqda qoldi — ertaga yana to'planadi).")
            for a in live:
                await add_xp(a["attacker_id"], 10)
    else:
        winners = sorted(teams[w], key=lambda a: -side_power(a["u"]))
        beaten = [names[i] for i in active if i != w] if st else []
        if def_p:
            lines.append(f"🏁 Qo'riqchilar " + ("hududni <b>tashlab qochdi</b>" if standing[D] else "oxirigacha turdi, lekin <b>hech biri oyoqda qolmadi</b>")
                         + f" — {names[D]} mag'lubiyatga uchradi!" if def_u else
                         f"🏁 {names[D]} hududini boy berdi!")
            if D > 1 and beaten:
                lines.append("🏃 " + ", ".join(n for i, n in enumerate(names[:D]) if i != w) + " ham quruq qo'l bilan chekindi.")
        elif def_u:
            lines.append(f"🏁 {names[D]} taslim bo'ldi va ko'chani tashlab qochdi!")
        elif beaten:
            lines.append(f"🏁 {', '.join(beaten)} chekindi — ko'cha g'olibga qoldi!")
        loot = floot = 0
        if def_p:
            loot, floot = await grab_income(t)
            await release_guards(tid)
        elif def_u and not t["special"]:
            loot = NPC_LOOT * len(def_u)
        taker = next((a for a in winners if t["special"]), None)
        for a in winners:
            if taker is None and await territory_count(a["attacker_id"]) < MAX_TERRITORIES:
                taker = a
        chief = taker or winners[0]
        cu, gang = chief["attacker_id"], esc(chief["p"]["gang"])
        await db.run("UPDATE attacks SET result=? WHERE id=?", "att" if st or def_p else "free", chief["id"])
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", loot, floot, cu)
        xp = 50 if st else 25 if def_p else 20
        for a in winners:
            if st or def_p:
                await track(a["attacker_id"], "battle_win")
            await add_xp(a["attacker_id"], xp)
            note(a["attacker_id"], f"✨ +{xp} obro'")
        for u in {a["attacker_id"] for a in live} - {a["attacker_id"] for a in winners} | ({def_p["user_id"], *helpers} if def_p and st else set()):
            await add_xp(u, 10)
        if loot or floot:
            note(cu, f"💰 O'lja: {money(loot)} va {food_str(floot)}")
        if t["special"]:
            crowned = chief
            await db.run("UPDATE territories SET damage=? WHERE id=?", dmg_new, tid)
            if chief["alias"]:          # taxtda soxta nom bilan o'tirib bo'lmaydi
                boss_p = await get_player(cu)
                lines.append(f"🎭 Niqob yechildi: <b>{gang}</b> aslida <b>{esc(boss_p['gang'])}</b> ekan!")
                chief["p"], gang = boss_p, esc(boss_p["gang"])
            lines.append(f"🎩 <b>{esc(chief['p']['name'])}</b> ({gang}) taxtni tortib oldi — endi u <b>TOKIO DONI!</b>")
        elif await pawns.planned(chief["id"]):         # Kisaki buyrug'i bilan olingan ko'cha g'olibga qolmaydi
            taker = None
            await free_territory(tid)
            await db.run("UPDATE territories SET open=1, garrison=? WHERE id=?", json.dumps({"units": PAWN_LOCALS}), tid)
            lines.append(f"🏆 <b>{gang}</b> yutdi, lekin ko'cha unga qolmadi: jang tugashi bilan uni <b>{sum(PAWN_LOCALS.values())} ta mahalliy bezori</b> egallab oldi. Endi u egasiz.")
        elif taker:
            lvl = max(1, t["level"] - 1) if dmg_new >= RUIN_DAMAGE else t["level"]
            await db.run("UPDATE territories SET damage=? WHERE id=?", dmg_new, tid)
            await take_territory(tid, cu, lvl, CAPTURE_SHIELD_MIN)
            lines.append(f"🏆 <b>{gang}</b> hududni egalladi!" + (f" Vayronalik sabab daraja ⭐{lvl} ga tushdi." if lvl < t["level"] else ""))
            note(cu, f"🕊 {CAPTURE_SHIELD_MIN} daqiqa tinchlik — qo'riqchi qo'yib oling.")
            if not def_p and def_u:
                from . import raiders
                if await raiders.scatter(t, len(def_u), cu):
                    lines.append("😡 Qochgan bezorilar qasos olishga qasam ichdi: ertaga ular guruh-guruh bo'lib to'dalar ko'chalariga bosqin qiladi!")
        else:
            await db.run("UPDATE territories SET damage=?, shield_until=? WHERE id=?", dmg_new, now() + DEFENDED_SHIELD_MIN * 60, tid)
            from . import kisaki
            if def_p and await kisaki.ordered(cu, tid):       # Kisaki rejasi: Don ko'chani baribir yo'qotadi
                await free_territory(tid)
                await db.run("UPDATE territories SET open=1 WHERE id=?", tid)
                lines.append(f"🏆 <b>{gang}</b> yutdi! Hududlari to'la bo'lgani uchun ko'chani olmadi, u <b>egasiz</b> qoldi.")
            else:
                lines.append(f"🏆 <b>{gang}</b> yutdi, lekin hududlari soni to'la — ko'chani talab, tashlab ketdi.")
        if taker:
            await track(cu, "capture")
        if loot or floot:
            lines.append(f"💰 O'lja: {money(loot)} va {food_str(floot)}")
    if dmg_new > t["damage"]:
        lines.append(f"🏚 Jangda ko'cha zarar ko'rdi: {dmg_new}% vayron. Tuzatilmaguncha daromad kam bo'ladi.")

    hero = def_p if w == D else None if chief["alias"] and not crowned else chief["p"]      # niqobdagi sardorni shiori fosh qilmasin
    if (st or repelled) and hero and (cry := motto(hero)):
        lines += ["", f"🗣 <b>{esc(hero['gang'])}</b> bir ovozdan hayqirdi:", cry]

    from . import book
    leaders = [(i, h) for i, team in enumerate(teams) for a in team for h in a["h"]] + [(D, h) for h in leads]
    kind = "kis" if npc and npc.get("kis") else "inv" if npc else "local" if def_u else "empty"
    await book.fight(t, teams, def_p, kind, size0, leaders, w, dead_total, real, st, crowned["p"]["gang"] if crowned and crowned["alias"] else "")

    # --- 5) Xabarlar: shaxsiy va guruhga
    story = "\n".join(lines)
    for a in live:
        if a["kis"]:
            from . import kisaki
            await kisaki.reveal(bot, a["attacker_id"], t, def_p)
    people = [a["attacker_id"] for a in live] + ([def_p["user_id"], *helpers] if def_p else [])
    for uid in dict.fromkeys(people):
        mine = []
        if uid in losses and (len(teams) < len(live) or helpers):
            mine.append("🩸 Sizdan: " + loss_text(losses[uid]))
        mine += extra.get(uid, [])
        await notify(bot, uid, story + ("\n\n👤 <b>Siz uchun</b>\n" + "\n".join(mine) if mine else ""))
    quiet = not st and not def_p and not t["special"]       # egasiz, bo'sh ko'chani olish — oddiy voqea
    short = (f"🏴 <b>{names[w]}</b> egasiz {esc(tname(t))}ni egalladi!" if quiet else
             f"⚔️ {esc(tname(t))}: <b>{names[w]}</b> g'olib" + (f", ☠️ {dead_total} yo'qotish" if dead_total else ""))
    if quiet:
        await group_post(bot, short, minor=True, kind="war")
    else:
        await war_post(bot, story)
    if crowned:
        await enthrone(bot, crowned["attacker_id"], (f"«{esc(crowned['alias'])}» nomi ostida kelib, " if crowned["alias"] else "") + (f"<b>{names[D]}</b>ni jangda yengdi" if def_p else f"<b>{names[D]}</b>ni yengib, {DON_STREET[1]}ni ozod qildi" if def_u else "taxt bo'sh qolganda uni egalladi"))
    if def_p and w != D and await territory_count(def_p["user_id"]) == 0:
        await notify(bot, def_p["user_id"],
                     "😔 To'dangiz barcha hududlaridan ajraldi.\n"
                     "🔨 Bosh menyudagi «Ishga borish», 💼 ishlar va 🌃 sarguzashtlar orqali pul topib to'dani tiklang.\n"
                     f"🏠 {COMEBACK_WAIT_H} soat ichida ko'cha ololmasangiz, sizga yangi ko'cha beriladi.")

    # --- 6) Politsiya — jang shovqini qancha katta bo'lsa, ehtimol shuncha yuqori
    ids = [a["id"] for a in live]
    await db.run(f"UPDATE members SET attack_id=? WHERE status='attack' AND attack_id IN ({','.join('?' * len(ids))})", aid, *ids)
    if st or sieged:
        await maybe_police(bot, await get_territory(tid), aid, fighters, [u["id"] for s in sides for u in s if u["hp"] > 0 and u["owner"]])
    else:
        await db.run("UPDATE members SET status='home', attack_id=NULL WHERE attack_id=? AND status='attack'", aid)


# ------------------------------------------------------------------ politsiya
@db.whole
async def maybe_police(bot, t, aid, fighters, at_risk):
    """Politsiya kelishi mumkin. Kelmasa — hujumchilar uyga qaytadi."""
    import json
    from .ui import kb
    chance = police_chance(fighters)
    if not at_risk or random.random() >= chance:
        await db.run("UPDATE members SET status='home', attack_id=NULL WHERE attack_id=? AND status='attack'", aid)
        return
    pid = await db.run("INSERT INTO police(attack_id, territory_id, deadline, members) VALUES(?,?,?,?)",
                       aid, t["id"], now() + POLICE_FLEE_MINUTES * 60, json.dumps(at_risk))
    owners = {r["owner_id"] for r in await db.all(
        "SELECT DISTINCT owner_id FROM members WHERE id IN (SELECT value FROM json_each(?))", json.dumps(at_risk))}
    text = (f"🚔 <b>POLITSIYA!</b>\n\n{esc(tname(t))}dagi jang shovqiniga politsiya yetib kelmoqda "
            f"(ehtimol {int(chance * 100)}% edi)!\n"
            f"⏱ {POLICE_FLEE_MINUTES} daqiqa ichida «Qochish»ni bosing — aks holda yigitlaringizning "
            f"taxminan {int(POLICE_CATCH * 100)}% qo'lga olinadi.\n"
            f"Qochsangiz ham har biri {int(POLICE_CATCH_FLED * 100)}% ehtimol bilan ushlanishi mumkin. "
            "Qochgan qo'riqchilar postni tashlab uyga ketadi.")
    for uid in owners:
        await notify(bot, uid, text, kb([[("🏃 QOCHISH!", f"pf:{pid}")]]))
    from . import book
    await book.add("police", street=t["name"])
    await group_post(bot, f"🚔 Politsiya sirenalari! {esc(tfull(t))}da to'dalar jangi — politsiya yo'lda!", minor=True, kind=None)


async def police_members(pol, owner=None):
    import json
    ids = json.loads(pol["members"])
    if not ids:
        return []
    rows = await db.all("SELECT * FROM members WHERE id IN (SELECT value FROM json_each(?))", pol["members"])
    out = []
    for m in rows:
        on_scene = (m["status"] == "attack" and m["attack_id"] == pol["attack_id"]) or \
                   (m["status"] == "guard" and m["territory_id"] == pol["territory_id"])
        if on_scene and (owner is None or m["owner_id"] == owner):
            out.append(m)
    return out


@db.whole
async def police_catch(members, prob):
    """Ushlanganlarni qamoqqa, qolganlarni uyga jo'natadi. {owner: (ushlandi, qochdi)}"""
    until = now() + JAIL_HOURS * 3600
    res = {}
    for m in members:
        caught = random.random() < prob
        if caught:
            await db.run("UPDATE members SET status='jail', territory_id=NULL, attack_id=NULL, until=? WHERE id=?", until, m["id"])
        elif m["status"] == "attack":
            await db.run("UPDATE members SET status='home', attack_id=NULL WHERE id=?", m["id"])
        c, e = res.get(m["owner_id"], (0, 0))
        res[m["owner_id"]] = (c + caught, e + (not caught))
    return res


@db.whole
async def police_flee(bot, pid, uid):
    """Sardor «Qochish»ni bosdi. Natija matni yoki xato matnini qaytaradi."""
    import json
    pol = await db.one("SELECT * FROM police WHERE id=?", pid)
    if not pol or pol["done"]:
        return "Kech qoldingiz — politsiya allaqachon ishini tugatdi."
    fled = json.loads(pol["fled"])
    if uid in fled:
        return "Siz allaqachon qochgansiz."
    members = await police_members(pol, uid)
    if not members:
        return "Voqea joyida odamingiz qolmagan."
    for m in members:  # qochgan qo'riqchilar postni tashlaydi
        if m["status"] == "guard":
            await db.run("UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE id=?", m["id"])
    res = await police_catch([dict(m, status="attack" if m["status"] == "attack" else "home") for m in members],
                             POLICE_CATCH_FLED)
    fled.append(uid)
    await db.run("UPDATE police SET fled=? WHERE id=?", json.dumps(fled), pid)
    caught, escaped = res.get(uid, (0, 0))
    return (f"🏃 To'dangiz qochib qoldi! {escaped} kishi uyga yetib keldi"
            + (f", ⛓ {caught} kishi qo'lga tushdi ({JAIL_HOURS} soatga qamoqqa)." if caught else ", hech kim ushlanmadi!"))


async def police_gone(pol):
    """Politsiya hisobi xato beraversa, ushlanib turganlar uyga qaytadi."""
    await db.run("UPDATE police SET done=1 WHERE id=?", pol["id"])
    await db.run("UPDATE members SET status='home', attack_id=NULL WHERE status='attack' AND attack_id=?", pol["attack_id"])


@db.whole
async def resolve_police(bot, pol):
    pol = await db.one("SELECT * FROM police WHERE id=? AND done=0", pol["id"])
    if not pol:
        return
    await db.run("UPDATE police SET done=1 WHERE id=?", pol["id"])
    members = await police_members(pol)
    res = await police_catch(members, POLICE_CATCH)
    t = await get_territory(pol["territory_id"])
    for uid, (caught, escaped) in res.items():
        await notify(bot, uid, f"🚔 Politsiya {esc(tname(t))}ga yetib keldi! Siz qochishga ulgurmadingiz.\n"
                               f"⛓ Qo'lga olindi: {caught} kishi ({JAIL_HOURS} soatga qamoqqa)\n"
                               f"🏃 Qochib qutuldi: {escaped} kishi\n"
                               f"💸 Qamoqdagilarni «👥 To'dam» bo'limidan garov to'lab chiqarish mumkin.")


# ------------------------------------------------------------------ fon vazifalari
_food_check = 0


async def starve(bot, p, ts):
    """Oziqi tugagan qo'riqchilar uyga ketadi. Jang ketayotgan ko'chadagilar jang oxirigacha turadi."""
    uid = p["owner_id"]
    if not await consume_food(uid):
        return
    n = await db.change(f"UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE owner_id=? AND status='guard' AND {CALM}", uid)
    if n:
        await notify(bot, uid, f"🍙 Oziq tugadi! {n} ta qo'riqchingiz och qolib, hududlarni tashlab uyiga ketdi.\n"
                               "Oziq yig'ing yoki 🛒 Do'kon → 🍙 Oziq bozoridan sotib oling.")


async def shift_over(bot, r, ts):
    """Navbati tugagan qo'riqchilar uyga qaytadi."""
    n = await db.change(f"UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE owner_id=? AND territory_id=? AND status='guard' AND until<=? AND {CALM}",
                        r["owner_id"], r["territory_id"], ts)
    if n:
        await notify(bot, r["owner_id"], f"🏠 {n} ta qo'riqchingiz {GUARD_HOURS} soatlik navbatdan so'ng <b>{esc(tname(await get_territory(r['territory_id'])))}</b> hududidan "
                                         "uyiga dam olishga ketdi.\nHudud himoyasiz qolmasin — yangi qo'riqchilar yuboring!")


async def let_out(bot, r, ts):
    """Qamoq yoki kasalxona muddati tugaganlar uyga qaytadi."""
    n = await db.change("UPDATE members SET status='home', until=NULL WHERE owner_id=? AND status=? AND until<=?", r["owner_id"], r["status"], ts)
    if n:
        await info(bot, r["owner_id"], f"🔓 {n} ta a'zongiz qamoqdan chiqib uyga qaytdi." if r["status"] == "jail" else f"🏥 {n} ta a'zongiz kasalxonadan chiqib uyga qaytdi.")


async def fight_over(bot, x):
    """Ko'chadagi jang vaqti tugadi: yakuni, keyin yo'ldagi navbatdagilarga ogohlantirish."""
    a, t = await active_attack_on(x["tid"]), await get_territory(x["tid"])
    if a:
        await resolve_attack(bot, a["id"])
        await db.release()          # natija saqlandi: ogohlantirishdagi xato jangni bekor qilmaydi
        await warn_next(bot, x["tid"], t["owner_id"])


async def fight_off(bot, x):
    """Jang hisobi qayta-qayta xato berdi: hamma omon-eson uyiga qaytadi, ko'cha egasida qoladi."""
    t = await get_territory(x["tid"])
    for a in await db.all("SELECT * FROM attacks WHERE territory_id=? AND done=0 AND fight>0", x["tid"]):
        await go_back(bot, a, t, "texnik xato tufayli jang bo'lmadi.")


CALM = "territory_id NOT IN (SELECT territory_id FROM attacks WHERE done=0 AND fight>0)"         # ko'chada hozir jang yo'q


async def tick(bot):
    """Har ish alohida: birida xato chiqsa, qolganlari baribir bajariladi."""
    global _food_check
    ts = now()
    if ts - _food_check >= 60:      # ovqat hisobi minutiga bir marta yetarli
        _food_check = ts
        try:
            await hunger(bot, ts)
        except Exception:
            log.exception("hunger")
        await db.each("och qo'riqchilar", await db.all("SELECT DISTINCT owner_id FROM members WHERE status='guard'"), lambda r: starve(bot, r, ts), key="owner_id")
    back = lambda a: _give_up(bot, a)
    await db.each("arrive", await db.all("SELECT * FROM attacks WHERE done=0 AND fight=0 AND arrive_at<=? ORDER BY arrive_at, id", ts), lambda a: arrive(bot, a, ts), back)
    await db.each("resolve_attack", await db.all("SELECT DISTINCT territory_id tid FROM attacks WHERE done=0 AND fight>0 AND fight<=?", ts),
                  lambda x: fight_over(bot, x), lambda x: fight_off(bot, x), key="tid")
    await db.each("navbat", await db.all(f"SELECT DISTINCT owner_id, territory_id FROM members WHERE status='guard' AND until<=? AND {CALM}", ts),
                  lambda r: shift_over(bot, r, ts), key="territory_id")
    await db.each("resolve_police", await db.all("SELECT * FROM police WHERE done=0 AND deadline<=?", ts), lambda pol: resolve_police(bot, pol), police_gone)
    await db.each("qaytish", await db.all("SELECT DISTINCT owner_id, status FROM members WHERE status IN ('jail','hospital') AND until<=?", ts),
                  lambda r: let_out(bot, r, ts), key="owner_id")


async def _give_up(bot, a):
    await go_back(bot, a, await get_territory(a["territory_id"]), "texnik xato tufayli yetib borolmadi.")
