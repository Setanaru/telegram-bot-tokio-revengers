"""🐍 Kisaki: kuchli sardorlarga yashirincha yordam berib, ularni Donga qarshi qo'yadi, oxirida taxtni o'zi egallaydi.

Har hafta boshqa kuni, boshqa niqobda (kisaki_text.py) va boshqa odamlarga keladi: schedule(). Ismi faqat xiyonatda ochiladi.
Maxfiy xabarlari uzatilmaydi va qisqa vaqtdan keyin o'chadi: whisper(), sweep().

Bosqichlar (settings.kisaki → stage):
offer — kuchlilarga taklif, rozilarga uch marta odam va pul; ready — urush kutilyapti; strike — Don hududlariga bir vaqtda hujum;
crowned — Don yiqildi, xiyonatga oz qoldi; throne — Kisaki Shibuya chorrahasida. O'yinchilar uni jangda haydaguncha turadi.
Kisaki bergan odam — members.secret=1: jangda boshqalar qatori, lekin reyting, mavsum ochkosi va profildagi kuchda sanalmaydi, oziq yemaydi."""
import json
import logging
import math
import random
from contextlib import suppress
from datetime import timedelta

from aiogram.exceptions import TelegramNetworkError, TelegramRetryAfter, TelegramServerError

from . import book, db, game, heroes, msg
from .config import ADMIN_IDS
from .data import *  # noqa: F401,F403
from .kisaki_text import FACES, WAYS
from .progress import local

log = logging.getLogger(__name__)

now, esc, money, num = game.now, game.esc, game.money, game.num
WHO = "🐍 <b>Kisaki</b>"
NOT_DONE = ("— So'radim, bajarmading. <b>Bitimdan qaytish yo'q.</b> Odamlaringni o'zim olib chiqdim.", "So'radim, bajarmadingiz. <b>Bitimdan qaytish yo'q.</b> Odamlaringizni o'zim olib chiqdim.")
OPTS = {"most": (3, 5, 8), "men": (30, 60, 120), "yuan": (1500, 3000, 6000)}


async def state():
    return json.loads(await db.get_setting("kisaki") or "null")


async def save(s):
    await db.set_setting("kisaki", json.dumps(s) if s else "")


def face(s) -> dict:
    """Hozirgi niqob: nomi, gaplari va usuli."""
    return FACES[(s or {}).get("face", "kisaki")]


def label(s) -> str:
    f = face(s)
    return f"{f['icon']} <b>{f['name']}</b>"


def alias(s) -> str:
    """Soxta nomi (o'z ismi bilan kelgan bo'lsa — '')."""
    return "" if face(s) is FACES["kisaki"] else face(s)["name"]


@db.whole
async def next_face(new=False) -> str:
    """Keyingi hikoyaning niqobi. Oxirgilari takrorlanmaydi. new — boshqasini tanlash."""
    key = await db.get_setting("kisaki_face")
    if key not in FACES or new:
        used = json.loads(await db.get_setting("kisaki_used") or "[]")
        free = [k for k in FACES if k not in used and k != key] or [k for k in FACES if k != key]
        key = random.choice(free)
        await db.set_setting("kisaki_face", key)
    return key


# ------------------------------------------------------------------ maxfiy xabarlar
async def whisper(bot, uid, text, rows=None, keep=KIS_KEEP_MIN * 60, offer=0):
    """O'yinchiga maxfiy xabar: uzatib va nusxalab bo'lmaydi, keep soniyadan keyin o'chadi (None — qoladi)."""
    from .ui import kb
    await msg.notify(bot, uid, text, kb(rows) if rows else None, fade=(keep or 0, offer))


async def fade(uid, mid, sec, offer=0):
    """Xabar sec soniyadan keyin o'chsin."""
    await db.run("INSERT OR REPLACE INTO kisaki_msgs(user_id, msg_id, del_at, offer) VALUES(?,?,?,?)", uid, mid, now() + sec, offer)


async def sweep(bot):
    """Vaqti kelgan maxfiy xabarlarni o'chiradi. Hikoya tugagan bo'lsa ham ishlaydi."""
    for m in await db.all("SELECT * FROM kisaki_msgs WHERE del_at<=? ORDER BY del_at LIMIT 25", now()):
        try:
            await bot.delete_message(m["user_id"], m["msg_id"])
        except (TelegramRetryAfter, TelegramNetworkError, TelegramServerError):
            return          # keyingi safar davom etadi
        except Exception as e:      # o'yinchi o'zi o'chirgan yoki botni bloklagan
            log.info("maxfiy xabar o'chmadi: %s", e)
        await db.run("DELETE FROM kisaki_msgs WHERE user_id=? AND msg_id=?", m["user_id"], m["msg_id"])


@db.whole
async def expire(older=None):
    """Javobsiz takliflarni yopadi (older — shu vaqtdan oldingilarini) va xabarlarini o'chiradi."""
    q = "state='offer'" + (" AND at<?" if older else "")
    arg = [older] if older else []
    await db.run(f"UPDATE kisaki_msgs SET del_at=? WHERE offer=1 AND del_at>? AND user_id IN (SELECT user_id FROM kisaki_deals WHERE {q})", now(), now(), *arg)
    await db.run(f"UPDATE kisaki_deals SET state='late' WHERE {q}", *arg)


async def opts() -> dict:
    d = json.loads(await db.get_setting("kisaki_set") or "{}")
    return {k: d[k] if d.get(k) in v else v[1] for k, v in OPTS.items()}


async def deal(uid):
    return await db.one("SELECT * FROM kisaki_deals WHERE user_id=?", uid)


async def partners() -> list:
    """Bitim tuzganlar, uydagi kuchi bo'yicha (Kisaki odamlari ham kiradi)."""
    return await db.all(f"SELECT d.*, p.gang, p.name, p.username, p.commander_id, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=d.user_id AND m.status='home') pw "
                        "FROM kisaki_deals d JOIN players p ON p.user_id=d.user_id WHERE d.state='in' AND p.banned=0 ORDER BY pw DESC, d.user_id")


async def candidates(n) -> list:
    """Don va uning kapitanlaridan tashqari eng kuchli faol sardorlar. Yaqinda taklif olganlar navbat oxirida: har hafta boshqa odamlarga boradi."""
    rows = await db.all(f"SELECT p.user_id, p.gang, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0) pw FROM players p "
                        "WHERE p.banned=0 AND p.boss=0 AND p.last_seen>? AND p.user_id IS NOT ? AND p.commander_id IS NOT ? AND NOT EXISTS(SELECT 1 FROM kisaki_deals d WHERE d.user_id=p.user_id) "
                        "ORDER BY pw DESC, p.xp DESC, p.user_id", now() - KIS_ACTIVE_DAYS * 86400, don := (await game.get_hq())["owner_id"], don or 0)
    seen = json.loads(await db.get_setting("kisaki_seen") or "{}")
    recent = lambda t: t if t > now() - KIS_SEEN_DAYS * 86400 else 0
    return sorted(rows, key=lambda p: recent(seen.get(str(p["user_id"]), 0)))[:n]


async def ordered(uid, tid) -> bool:
    """Kisaki shu odamga shu ko'chani urishni buyurganmi (hududi to'la bo'lsa ham hujum qila oladi)."""
    return bool(await db.val("SELECT 1 FROM kisaki_jobs WHERE user_id=? AND territory_id=? AND sent>0", uid, tid))


async def mask(uid, t) -> str:
    """Kisaki rejasi bo'yicha Donga yoki rad etganga hujum qilayotgan sherikning soxta to'da nomi ('' — oddiy hujum)."""
    s = await state()
    if not s or s["stage"] != "strike" or t["owner_id"] != s["don"] and not await db.val("SELECT 1 FROM kisaki_jobs WHERE user_id=? AND territory_id=? AND foe!=0 AND foe IS ?", uid, t.get("id"), t["owner_id"]):
        return ""
    return await db.val("SELECT alias FROM kisaki_deals WHERE user_id=? AND state='in'", uid) or ""


@db.whole
async def new_masks():
    """Har zarbadan oldin sheriklarga yangi soxta nom: oldingisi ham, haqiqiy to'daniki ham takrorlanmaydi."""
    busy = {r["gang"].lower() for r in await db.all("SELECT gang FROM players")} | {r["alias"].lower() for r in await db.all("SELECT alias FROM kisaki_deals")}
    crew = await partners()
    names = random.sample(KIS_MASKS, len(KIS_MASKS))
    names.sort(key=lambda n: n.lower() in busy)
    for d, name in zip(crew, names):
        await db.run("UPDATE kisaki_deals SET alias=? WHERE user_id=?", name, d["user_id"])


async def tell_admins(bot, text):
    from .ui import kb
    for a in ADMIN_IDS:
        await game.notify(bot, a, f"🐍 <b>Kisaki</b> (faqat admin ko'radi)\n\n{text}", kb([[("🐍 Kisaki", "adm_kis"), ("🛠 Admin panel", "adm")]]))


# ------------------------------------------------------------------ taklif va bitim
@db.whole
async def start(bot, slow=False) -> str:
    """Hikoyani boshlaydi. Boshlab bo'lmasa — sababi. slow — haftalik: takliflar bir necha kunga cho'zilib, bittadan boradi."""
    hq = await game.get_hq()
    if await state():
        return "Kisaki hikoyasi allaqachon ketyapti."
    if not hq["owner_id"]:
        return "Avval Tokioda Don bo'lishi kerak: Kisaki aynan uni qulatadi."
    if not await candidates(1):
        return "Dondan tashqari faol sardor topilmadi."
    await wipe()
    key = await next_face()
    s = await opts() | {"stage": "offer", "at": now(), "tries": 0, "war": 0, "face": key} | ({"slow": 1, "next": 0} if slow else {})
    await save(s)
    await remember(s)
    used = [k for k in json.loads(await db.get_setting("kisaki_used") or "[]") if k != key] + [key]
    await db.set_setting("kisaki_used", json.dumps(used[1 - len(FACES):]))        # hamma niqob bir martadan chiqmaguncha takrorlanmaydi
    await db.set_setting("kisaki_face", "")
    await invite(bot, s)
    return ""


def week(ts=None) -> str:
    y, w, _ = local(ts).isocalendar()
    return f"{y}-{w}"


async def remember(s):
    """Shu haftada kelgani va qaysi kuni kelgani: keyingi hafta boshqa kun tanlanadi."""
    await db.set_setting("kisaki_last", json.dumps({"week": week(s["at"]), "day": local(s["at"]).weekday()}))


async def auto() -> bool:
    return await db.get_setting("kisaki_auto", "1") == "1"


async def coming() -> int:
    """Keyingi haftalik hikoya qachon boshlanadi (0 — bu hafta kelmaydi). Kun tasodifiy, o'tgan haftadagisi takrorlanmaydi."""
    last, plan, w = json.loads(await db.get_setting("kisaki_last") or "{}"), json.loads(await db.get_setting("kisaki_next") or "{}"), week()
    if last.get("week") == w:
        return 0
    if plan.get("week") != w:
        day0 = local().replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=local().weekday())
        when = [int((day0 + timedelta(days=d, hours=random.randrange(*KIS_HOURS), minutes=random.randrange(60))).timestamp()) for d in range(7) if d != last.get("day")]
        when = [t for t in when if t > now() + 3600]
        plan = {"week": w, "at": random.choice(when) if when else 0}
        await db.set_setting("kisaki_next", json.dumps(plan))
    return plan["at"]


@db.whole
async def schedule(bot):
    """Haftada bir marta o'zi keladi (admin o'chirib qo'yishi mumkin)."""
    if not await auto() or not (at := await coming()) or now() < at or not KIS_HOURS[0] <= local().hour < KIS_HOURS[1]:
        return
    err = await start(bot, slow=True)
    if err:         # Don yo'q: birozdan keyin yana urinadi
        await db.set_setting("kisaki_next", json.dumps({"week": week(), "at": now() + 3 * 3600}))
        return
    s = await state()
    await tell_admins(bot, f"Kisaki bu hafta yangi niqobda keldi: {label(s)}. Takliflar bittadan, bir necha kun davomida boradi.")


@db.whole
async def wipe():
    seen = {u: t for u, t in json.loads(await db.get_setting("kisaki_seen") or "{}").items() if t > now() - KIS_SEEN_DAYS * 86400}
    seen |= {str(d["user_id"]): d["at"] for d in await db.all("SELECT user_id, at FROM kisaki_deals")}
    await db.set_setting("kisaki_seen", json.dumps(seen))
    await expire()
    for t in ("kisaki_deals", "kisaki_jobs"):
        await db.run(f"DELETE FROM {t}")
    await save(None)


@db.whole
async def invite(bot, s) -> int:
    """Bo'sh joylar sonidan ikki barobar ko'p odamga taklif turadi. Kutilayotgan takliflar sonini qaytaradi."""
    have = {r["state"]: r["c"] for r in await db.all("SELECT state, COUNT(*) c FROM kisaki_deals GROUP BY state")}
    need, wait = 2 * (s["most"] - have.get("in", 0)), have.get("offer", 0)
    more = await candidates(need - wait) if need > wait else []
    if s.get("slow") and more:
        if now() < s["next"] or not KIS_HOURS[0] <= local().hour < KIS_HOURS[1]:
            return max(wait, 1)         # navbatdagi taklif keyinroq
        more = more[:1]
        s["next"] = now() + random.randint(KIS_SLOW_GAP_H[0] * 3600, KIS_SLOW_GAP_H[1] * 3600)
        await save(s)
    f = face(s)
    for c in more:
        await db.run("INSERT INTO kisaki_deals(user_id, state, at) VALUES(?,'offer',?)", c["user_id"], now())
        wait += 1
        await whisper(bot, c["user_id"], f"{label(s)}\n\n{f['offer'].format(gang=esc(c['gang']), no=random.randint(107, 989))}", buttons(s), KIS_OFFER_H * 3600, 1)
    return wait


def buttons(s, why=True) -> list:
    yes, ask, no = face(s)["btn"]
    return [[(yes, "kis:yes")], [(ask, "kis:why")], [(no, "kis:no")]] if why else [[(yes, "kis:yes")], [(no, "kis:no")]]


@db.whole
async def answer(bot, uid, yes) -> str:
    """O'yinchining javobi. Notanishning gapini qaytaradi."""
    s, d = await state(), await deal(uid)
    if not s or not d:
        return "📵 <i>Bu raqam endi mavjud emas.</i>"
    f = face(s)
    late = f"{label(s)}\n\n{f['late']}"
    if d["state"] == "in":
        return f"{label(s)}\n\nBiz allaqachon kelishganmiz. Kuting, o'zim yozaman."
    if s["stage"] != "offer" or d["state"] != "offer":
        return late
    if not yes:
        await db.run("UPDATE kisaki_deals SET state='no' WHERE user_id=? AND state='offer'", uid)
        return f"{label(s)}\n\n{f['no']}"
    if (await game.get_hq())["owner_id"] == uid:
        return late
    # joy cheklangan: ikki kishi bir vaqtda bossa ham ortiqchasi kirmaydi
    if not await db.change("UPDATE kisaki_deals SET state='in', at=? WHERE user_id=? AND state='offer' AND (SELECT COUNT(*) FROM kisaki_deals WHERE state='in')<?", now(), uid, s["most"]):
        return late
    await ship(bot, s, await deal(uid))
    p, n = await game.get_player(uid), await db.val("SELECT COUNT(*) FROM kisaki_deals WHERE state='in'")
    await tell_admins(bot, f"🤝 <b>{esc(p['gang'])}</b> ({esc(p['name'])}" + (f", @{esc(p['username'])}" if p["username"] else "") + f") bitimga rozi bo'ldi. Niqob: {label(s)}. Sheriklar: {n}/{s['most']}")
    if n >= s["most"]:
        await expire()
    return f"{label(s)}\n\n{f['yes']}"


@db.tagged("kisaki")
@db.whole
async def ship(bot, s, d):
    """Navbatdagi yuk: odam va pul (jami KIS_PARTS marta)."""
    from .raiders import compose
    i, uid = d["got"], d["user_id"]
    if not await db.change("UPDATE kisaki_deals SET got=got+1 WHERE user_id=? AND got=? AND got<?", uid, i, KIS_PARTS):
        return
    share = lambda total: total * (i + 1) // KIS_PARTS - total * i // KIS_PARTS
    f = face(s)
    units, yuan = compose(share(round(s["men"] * f["mul"][0]))), share(round(s["yuan"] * f["mul"][1]))
    for u, n in units.items():
        await game.add_members(uid, u, n, secret=1)
    ride = sum(n for u, n in units.items() if u != "mopedchi")
    await db.run(f"UPDATE players SET yuan=yuan+?, bikes_{KIS_BIKE}=bikes_{KIS_BIKE}+? WHERE user_id=?", yuan, ride, uid)
    await db.run("UPDATE kisaki_deals SET bikes=bikes+? WHERE user_id=?", ride, uid)
    await whisper(bot, uid, f"{label(s)} ({i + 1}/{KIS_PARTS})\n\n{f['ship'][min(i, 2)]}\n\n🥷 +{sum(units.values())} yigit: {game.count_str(units)}\n💴 +{money(yuan)}\n{present(s, ride)}\n\n"
                            "<i>Ular uyingizda, boshqa yigitlar qatorida. Oziq yemaydi va reytingda ko'rinmaydi.</i>")


def rode(bikes, uid) -> str:
    return f"\n🏍 Sovg'a qilgan mototsikllarini ham olib ketdi: {bikes[uid]} ta." if bikes.get(uid) else ""


def present(s, n) -> str:
    return f"🏍 +{n} {BIKES[KIS_BIKE]['name']}\n\n🎁 " + ("Mototsikllar sizga mendan sovg'a." if face(s)["siz"] else "— Nu, mototsikllar senga mendan sovg'a.") if n else ""


@db.tagged("kisaki")
@db.whole
async def gift_bikes(bot):
    """Mototsikl sovg'asi qo'shilguncha bergan odamlari uchun ham bir marta beriladi (avval ular hisobda ko'rinmaydigan mototsiklda yurardi)."""
    done = await db.get_setting("kisaki_bikes")         # "1" — berilgan, lekin nechta bergani yozilmagan edi
    if done == "2":
        return
    await db.set_setting("kisaki_bikes", "2")
    s = await state()
    if not s or s["stage"] == "throne":
        return
    for r in await db.all("SELECT owner_id u, COUNT(*) n FROM members WHERE secret=1 AND type!='mopedchi' AND owner_id IN (SELECT user_id FROM kisaki_deals WHERE state='in') GROUP BY owner_id"):
        await db.run("UPDATE kisaki_deals SET bikes=? WHERE user_id=?", r["n"], r["u"])
        if done != "1":
            await db.run(f"UPDATE players SET bikes_{KIS_BIKE}=bikes_{KIS_BIKE}+? WHERE user_id=?", r["n"], r["u"])
            await whisper(bot, r["u"], f"{label(s)}\n\n{present(s, r['n'])}")


@db.whole
async def reclaim() -> dict:
    """Kisaki ketayotganda bergan mototsikllarini olib ketadi, o'yinchining o'zinikiga tegmaydi: {uid: soni}."""
    out = {}
    for d in await db.all(f"SELECT d.user_id, MIN(d.bikes, p.bikes_{KIS_BIKE}) n FROM kisaki_deals d JOIN players p ON p.user_id=d.user_id WHERE d.bikes>0"):
        await db.run(f"UPDATE players SET bikes_{KIS_BIKE}=bikes_{KIS_BIKE}-? WHERE user_id=?", d["n"], d["user_id"])
        await db.run("UPDATE kisaki_deals SET bikes=0 WHERE user_id=?", d["user_id"])
        if d["n"]:
            out[d["user_id"]] = d["n"]
    return out


@db.whole
async def gather(bot, s, rush=False):
    """Takliflar va yuklar. Hammasi yetib borsa, urush kutiladi."""
    ts = now()
    if not rush:
        await expire(ts - KIS_OFFER_H * 3600)
    for d in await partners():
        for k in range(d["got"], KIS_PARTS):
            if rush or ts >= d["at"] + k * KIS_GAP_H * 3600:
                await ship(bot, s, d | {"got": k})
    crew = await partners()
    wait = 0 if rush or len(crew) >= s["most"] else await invite(bot, s)
    slow = s.get("slow")
    if wait and (ts < s["at"] + (KIS_SLOW_H if slow else KIS_GATHER_H) * 3600 or not crew and (not slow or ts < s["at"] + KIS_SLOW_MAX_H * 3600)):
        return
    if not crew:
        await wipe()
        await tell_admins(bot, "Hech kim bitimga rozi bo'lmadi, hikoya to'xtadi. Xohlasangiz, qayta boshlang.")
        return
    if any(d["got"] < KIS_PARTS for d in crew):
        return
    await expire()
    await save(s | {"stage": "ready"})
    for d in crew:
        await game.notify(bot, d["user_id"], f"{label(s)}\n\n{face(s)['ready']}")
    await tell_admins(bot, f"{len(crew)} ta sherik tayyor. Endi urush ochilsa, {KIS_PREP_MIN} daqiqadan keyin Don hududlariga zarba beriladi.")


# ------------------------------------------------------------------ Donga zarba
async def plan(don, way="birdan") -> list:
    """Kim qayerga va qachon: [(uid, tid, necha soniyadan keyin)]. Bir ko'chaga bitta odam: alohida kelganlar bir-biri bilan urishib qoladi. way — kisaki_text.py dagi usul."""
    crew = [d for d in await partners() if d["user_id"] != don and d["commander_id"] != don]       # Donning kapitani o'z qo'mondoniga hujum qila olmaydi
    guards = {t["id"]: len(await game.guards_at(t["id"])) for t in await game.territories_of(don)}
    shield = (await game.get_player(don))["shield_until"] > now() + KIS_PREP_MIN * 60       # himoya faqat chorrahaga tegishli emas
    streets = [] if shield else sorted((t for t in await game.territories_of(don) if not t["special"] and t["shield_until"] <= now() + KIS_PREP_MIN * 60), key=lambda t: -guards[t["id"]])
    hands = crew[1:] or crew            # eng kuchlisi Shibuya uchun saqlanadi
    streets = streets[:len(hands) * (ATTACKS_MAX - 1)]
    late = len(streets) // 2 if way == "aldov" else 0           # aldov: ko'chalarning yarmi ikkinchi to'lqinda
    wave = lambda i: KIS_WAVE_MIN * 60 if i >= len(streets) - late else 0
    jobs = [(hands[i % len(hands)]["user_id"], t["id"], wave(i)) for i, t in enumerate(streets)]
    first = 0 if way == "taxt" and len(crew) > 1 else KIS_HQ_MIN + (KIS_WAVE_MIN if late else 0)
    hq = await game.get_hq()
    return jobs + [(d["user_id"], hq["id"], (first + i * KIS_WAVE_MIN) * 60) for i, d in enumerate(crew)]


async def grudges(don) -> list:
    """Rad etganlarga qasos: [(sherik, ko'cha, egasi)]. Har sherikka bittadan. Yagona ko'chasi borlarga va himoyadagilarga tegilmaydi."""
    out, crew = [], [d["user_id"] for d in await partners() if d["user_id"] != don]
    for d in await db.all(f"SELECT d.user_id, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=d.user_id) pw FROM kisaki_deals d "
                          "JOIN players p ON p.user_id=d.user_id WHERE d.state='no' AND p.banned=0 AND d.user_id!=? ORDER BY pw DESC", don):
        if len(out) >= len(crew):
            break
        foe, all_ = await game.get_player(d["user_id"]), await game.territories_of(d["user_id"])
        by = await game.get_player(crew[len(out)])
        streets = [t for t in all_ if not t["special"] and not await game.attack_block(by, t, foe)]
        if len(all_) > 1 and streets:
            out.append((by["user_id"], random.choice(streets)["id"], foe["user_id"]))
    return out


@db.whole
async def strike(bot, s) -> str:
    """Zarba rejasini tuzadi. Sheriklar nishonni bilmaydi: faqat tayyor turish so'raladi. Bo'lmasa — sababi."""
    don = (await game.get_hq())["owner_id"]
    if not don:
        return "Hozir Don yo'q."
    if not await game.war_enabled():
        return "Urush yopiq. Avval urushni oching."
    pay = await grudges(don)
    shift = KIS_PAY_MIN * 60 if pay else 0
    until = int(await db.get_setting("war_until", 0) or 0)
    if until and until < now() + (KIS_PREP_MIN + KIS_HQ_MIN) * 60:
        return "Urush tugashiga oz qoldi, zarbaga vaqt yetmaydi."
    if until and until < now() + (KIS_PREP_MIN + KIS_HQ_MIN) * 60 + shift:
        pay, shift = [], 0          # vaqt kam: qasossiz
    jobs = await plan(don, face(s)["way"])
    if not jobs:
        return "Dondan boshqa sherik yo'q."
    at = now() + KIS_PREP_MIN * 60
    await new_masks()
    await db.run("DELETE FROM kisaki_jobs")
    await db.many("INSERT INTO kisaki_jobs(user_id, territory_id, at, foe) VALUES(?,?,?,?)", [(u, t, at, foe) for u, t, foe in pay] + [(u, t, at + shift + sec, 0) for u, t, sec in jobs])
    await save(s | {"stage": "strike", "h": at, "don": don, "tries": s["tries"] + 1, "loud": 0, "war": int(await db.get_setting("war_start", 0) or 0)})
    crew = list(dict.fromkeys(u for u, _, _ in jobs))
    for uid in crew:
        await whisper(bot, uid, f"{label(s)}\n\n{face(s)['prep']}")
    await tell_admins(bot, f"Zarba rejasi tayyor: {len(crew)} ta sherik, Donning {len({t for _, t, _ in jobs})} ta hududi" + (f", rad etganlarning {len(pay)} ta ko'chasi" if pay else "")
                      + f". Usul: {WAYS[face(s)['way']]}. {KIS_PREP_MIN} daqiqadan keyin boshlanadi.\n\nSheriklar nishonni jang tugaguncha bilmaydi, ularga bahona bilan tugma boradi.\n🤫 Donga faqat bitta hujum haqida xabar boradi, odam soni {KIS_BLUFF} barobar oshirib aytiladi. Qolganlari sukutda.")
    return ""


@db.whole
async def signals(bot, s):
    """Vaqti kelgan vazifalar: bahona va tugma. Qayerga hujum bo'lishi aytilmaydi."""
    f = face(s)
    for j in await db.all("SELECT * FROM kisaki_jobs WHERE sent=0 AND at<=? ORDER BY at, id", now()):
        t = await game.get_territory(j["territory_id"])
        await db.run("UPDATE kisaki_jobs SET sent=1, at=? WHERE id=?", now(), j["id"])
        if t["owner_id"] != (j["foe"] or s["don"]):
            continue
        n = await db.val("SELECT COUNT(*) FROM kisaki_jobs WHERE user_id=? AND id<?", j["user_id"], j["id"])
        ask, btn = f["ask"][(n + s["tries"] - 1) % len(f["ask"])]
        rush = ("" if j["foe"] else " Va'dangizni unutmang: o'zingiz bosmasangiz, odamlaringizni o'zim olib chiqaman." if f["siz"] else " Va'dangni unutma: o'zing bosmasang, odamlaringni o'zim olib chiqaman.")
        await whisper(bot, j["user_id"], f"{label(s)}\n\n{ask}\n\n⏳ <b>{KIS_FORCE_MIN} daqiqa</b> vaqt bor.{rush}", [[(btn, f"kis:do:{j['id']}")]], 15 * 60)


@db.tagged("kisaki")
@db.whole
async def obey(bot, uid, jid) -> tuple:
    """Sherik bahona ortidagi tugmani o'zi bosdi: odamlari hujumga ketadi, nishon esa jangdan keyin ochiladi (reveal). (matn, tugma qolsinmi)."""
    s, j = await state(), await db.one("SELECT * FROM kisaki_jobs WHERE id=? AND user_id=?", jid, uid)
    gone = "📵 <i>Kech qoldingiz, bu xabar endi ishlamaydi.</i>"
    if not s or s["stage"] != "strike" or not j or j["sent"] != 1:
        return gone, False
    f, t, p = face(s), await game.get_territory(j["territory_id"]), await game.get_player(uid)
    if p["banned"] or t["owner_id"] != (j["foe"] or s["don"]):
        return gone, False
    home = await game.home_counts(uid)
    if j["foe"]:
        units = {u: math.ceil(n * KIS_PAY_PART) for u, n in home.items()}
    else:           # hali bosilmagan boshqa vazifalariga ham odam qoladi
        k = await db.val("SELECT COUNT(*) FROM kisaki_jobs WHERE user_id=? AND foe=0 AND sent=1", uid)
        units = {u: math.ceil(n / k) for u, n in home.items()}
    if not sum(units.values()):
        return f"{label(s)}\n\n🏠 Uyda hech kim yo'q. Odamlarni uyga qaytarib, tugmani yana bosing.", True
    if not await db.change("UPDATE kisaki_jobs SET sent=4 WHERE id=? AND sent=1", jid):         # ikki marta bosilsa ham bitta hujum
        return gone, False
    ok, why, aid = await game.launch_attack(p, t["id"], units, force=True)
    if not ok:
        await db.run("UPDATE kisaki_jobs SET sent=1 WHERE id=?", jid)
        return f"{label(s)}\n\n{game.BUSY}", True          # asl sababi nishonni oshkor qiladi
    squad = [] if j["foe"] else sorted(await heroes.ready(uid), key=lambda h: -heroes.stats(h)["pw"])[:1]
    for h in squad:
        await db.run("UPDATE heroes SET status='attack', attack_id=? WHERE id=? AND status='home'", aid, h["id"])
    await veil(bot, p, t, aid, j["foe"])
    return f"{label(s)}\n\n{f['go']}\n\n👥 {game.count_str(units)}" + (f"\n🦸 {heroes.name(squad[0])}" if squad else ""), False


async def veil(bot, p, t, aid, foe) -> None:
    """Hujum yo'lga chiqdi: kimga nima aytiladi. Don faqat bitta ko'chasi haqida biladi (odam soni oshirilgan), qolganlariga sukutda boriladi.
    Ko'chaga hujum umuman bo'lmasa, aldoq — taxtga birinchi hujum. Rad etganlarga odatdagi xabar boradi."""
    kis = 1
    if not foe:
        s = await state()
        wait = t["special"] and await db.val("SELECT 1 FROM kisaki_jobs j JOIN territories t ON t.id=j.territory_id WHERE j.foe=0 AND j.sent IN (0,1) AND t.special=0 AND t.owner_id=? LIMIT 1", s["don"])
        kis = 2 if s.get("loud") or wait else 3
        if kis == 3:
            await save(s | {"loud": 1})
    await db.run("UPDATE attacks SET kis=? WHERE id=?", kis, aid)
    if kis != 2:
        await game.alarm(bot, p, t, aid)


async def reveal(bot, uid, t, foe) -> None:
    """Jang tugadi: sherik kimga hujum qilganini endi biladi."""
    s = await state()
    if s and s["stage"] in ("strike", "ready"):
        await whisper(bot, uid, f"{label(s)}\n\n{face(s)['done']}\n\n🎯 <b>{esc(game.tfull(t))}</b>" + (f"\n👤 Egasi: <b>{esc(foe['gang'])}</b>" + (", Tokio Doni" if foe["user_id"] == s["don"] else "") if foe else ""))


@db.tagged("kisaki")
@db.whole
async def force(bot, s):
    """Signalga KIS_FORCE_MIN daqiqada javob bermagan sherik o'rniga Kisaki o'zi hujum boshlaydi: uydagi va postdagi hamma odam, hamma tayyor personaj."""
    todo = {}
    await db.run("UPDATE kisaki_jobs SET sent=2 WHERE foe!=0 AND sent=1 AND at<=?", now() - KIS_FORCE_MIN * 60)        # rad etganga hujum majburiy emas
    for j in await db.all("SELECT * FROM kisaki_jobs WHERE foe=0 AND sent=1 AND at<=? ORDER BY id", now() - KIS_FORCE_MIN * 60):
        t, p = await game.get_territory(j["territory_id"]), await game.get_player(j["user_id"])
        obeyed = await db.val("SELECT 1 FROM attacks WHERE attacker_id=? AND territory_id=? AND created>=?", j["user_id"], t["id"], s["h"] - KIS_PREP_MIN * 60)
        if obeyed or p["banned"] or t["owner_id"] != s["don"] or j["at"] < now() - (KIS_FORCE_MIN + KIS_RETRY_MIN) * 60:
            await db.run("UPDATE kisaki_jobs SET sent=2 WHERE id=?", j["id"])
        elif not await game.attack_block(p, t, await game.get_player(s["don"])):
            todo.setdefault(j["user_id"], []).append((j["id"], t))
    await db.each("kisaki.force", [{"id": u, "jobs": x} for u, x in todo.items()], lambda r: march(bot, s, r["id"], r["jobs"]))


class Stay(Exception):
    """Hujum chiqmadi: chaqirilgan qo'riqchilar joyida qoladi."""


async def march(bot, s, uid, jobs):
    """Bitta sherikning uyidagi va postidagi hamma odami yo'lga chiqadi. Birorta ham hujum chiqmasa, qo'riqchilar joyida qoladi."""
    with suppress(Stay):
        async with db.part():
            # faqat hozir jang ketayotgan ko'chadagilar qoladi
            for x in ("members", "heroes"):
                await db.run(f"UPDATE {x} SET status='home', territory_id=NULL, until={'NULL' if x == 'members' else 0} WHERE {'owner_id' if x == 'members' else 'user_id'}=? AND status='guard' "
                             "AND territory_id NOT IN (SELECT territory_id FROM attacks WHERE done=0 AND fight>0)", uid)
            home, squad, gone = await game.home_counts(uid), sorted(await heroes.ready(uid), key=lambda h: -heroes.stats(h)["pw"]), 0
            for i, (jid, t) in enumerate(jobs):
                units = {u: n // len(jobs) + (i < n % len(jobs)) for u, n in home.items()}       # bir nechta ko'cha bo'lsa, teng bo'linadi
                p = await game.get_player(uid)
                ok, _, aid = await game.launch_attack(p, t["id"], units, force=True)
                if not ok:
                    continue
                gone += 1
                await db.run("UPDATE kisaki_jobs SET sent=3 WHERE id=?", jid)
                mine = squad[i::len(jobs)]
                for h in mine:
                    await db.run("UPDATE heroes SET status='attack', attack_id=? WHERE id=? AND status='home'", aid, h["id"])
                await veil(bot, p, t, aid, 0)
                who = f"👥 {game.count_str(units)}" + (f"\n🦸 {', '.join(heroes.name(h) for h in mine)}" if mine else "")
                await whisper(bot, uid, f"{label(s)}\n\n{NOT_DONE[face(s)['siz']]}\n\n{who}\n\n"
                                        f"🤫 Qayerga? Buni ish tugagach bilasiz. Omon qolganlar uyga qaytadi.")
                await tell_admins(bot, f"<b>{esc(p['gang'])}</b> buyruqni bajarmadi, Kisaki uning o'rniga hujum boshladi.\n🎯 {esc(game.tfull(t))}\n{who}")
            if not gone:
                raise Stay


@db.whole
async def follow(bot, s):
    """Zarba ketyapti: Don yiqildimi yoki urush tugadimi."""
    hq = await game.get_hq()
    if hq["owner_id"] and hq["owner_id"] != s["don"]:
        await save(s | {"stage": "crowned", "don": hq["owner_id"], "at": now() + KIS_BETRAY_MIN * 60})
        p = await game.get_player(hq["owner_id"])
        for d in await partners():
            await whisper(bot, d["user_id"], f"{label(s)}\n\n— " + ("<b>Tabriklayman, Tokio Doni.</b> Chorrahada mening odamlarim ham bor, xavotir olma. Dam ol." if d["user_id"] == p["user_id"]
                              else f"Don quladi. Taxtda endi {esc(p['gang'])}. Zo'r ish qildik... hozircha."))
        return
    if not hq["owner_id"]:          # admin Donni olib tashladi yoki bosqinchi keldi
        await db.run("DELETE FROM kisaki_jobs")
        await save(s | {"stage": "ready"})
        return
    if await game.war_enabled():        # Kisaki faqat urush paytida buyruq beradi
        await signals(bot, s)
        await force(bot, s)
    left = await db.val("SELECT COUNT(*) FROM kisaki_jobs WHERE sent=0")
    last = await db.val("SELECT MAX(at) FROM kisaki_jobs") or 0
    if (await game.war_enabled() and (left or now() < last + KIS_LAST_MIN * 60)) or await game.active_attack_on(hq["id"]):
        return
    await db.run("DELETE FROM kisaki_jobs")
    if s["tries"] < KIS_TRIES:
        await save(s | {"stage": "ready"})
        for d in await partners():
            if d["user_id"] != s["don"]:
                await whisper(bot, d["user_id"], f"{label(s)}\n\n— Don bu safar turib berdi. Mayli, men sabrliman. <b>Keyingi urushda</b> yana uramiz.")
        return
    don, crew = await game.get_player(s["don"]), await partners()
    n, bikes = await withdraw(), await reclaim()
    for d in crew:
        await whisper(bot, d["user_id"], f"{label(s)}\n\n— {KIS_TRIES} marta urinding, bo'lmadi. Men yutqazadigan odam bilan ishlamayman.\n\n🥷 Bergan odamlari to'dangizdan ketdi." + rode(bikes, d["user_id"]), keep=None)
    await wipe()
    await book.add("kis", stage="exposed", gang=don["gang"], crew=len(crew), face=alias(s))
    await msg.group_post(bot, f"🎭 <b>FITNA FOSH BO'LDI!</b>\n\n<b>{esc(don['gang'])}</b> taxtni {KIS_TRIES} urush himoya qildi. Endi ma'lum bo'ldi: hujumlar ortida bitta odam turgan ekan. " + (f"Ba'zilar uni «{alias(s)}» deb bilardi. " if alias(s) else "") + f"Uning asl ismi — {WHO}.\n\n"
                              f"U {len(crew)} ta sardorga yashirincha odam bergan edi. Bugun {num(n)} bezorisini yig'ib, tun qorong'isida g'oyib bo'ldi.", channel=False)


# ------------------------------------------------------------------ xiyonat
async def withdraw() -> int:
    """Kisaki odamlarini hamma to'dadan chaqirib oladi. Jang, ish va chegaradagilar qaytgach ketadi. Sonini qaytaradi."""
    from . import pawns         # taxtdagi Kisakining yangi sheriklari: ularniki o'z vaqtida qaytadi
    return await db.change("DELETE FROM members WHERE secret=1 AND status NOT IN ('attack','mission','border') AND owner_id NOT IN (SELECT value FROM json_each(?))", json.dumps(await pawns.active())) if await db.val("SELECT 1 FROM members WHERE secret=1 LIMIT 1") else 0


async def lure(uid, road=False) -> dict:
    """Xiyonat: sherikning o'z odamlaridan KIS_TURN qismi Kisakiga o'tadi. Avval uydagilar, yetmasa qo'riqdagilar ketadi; jang, ish, chegara, kasalxona va qamoqdagilarga tegilmaydi. road — taxtga ketayotganlardan ham. {tur: soni}"""
    n = round(await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=0", uid) * KIS_TURN)
    rows = await db.all("SELECT id, type FROM members WHERE owner_id=? AND secret=0 AND (status IN ('home','guard') OR ? AND status='attack' AND attack_id IN (SELECT a.id FROM attacks a JOIN territories t ON t.id=a.territory_id "
                        "WHERE t.special=1 AND a.done=0 AND a.fight=0)) ORDER BY status='guard', RANDOM() LIMIT ?", uid, road, n)
    await db.change("DELETE FROM members WHERE id IN (SELECT value FROM json_each(?))", json.dumps([r["id"] for r in rows]))
    return {u: n for u, n in game.count_members(rows).items() if n}


@db.whole
async def betray(bot, s) -> bool:
    """Kisaki odamlarini butun shahardan yig'ib, taxtni o'zi egallaydi."""
    hq = await game.get_hq()
    if not hq["owner_id"] or await game.fight_end(hq["id"]) > now():       # taxtda bosqinchi: yangi Don chiqishini kutadi
        return False
    from .raiders import compose
    old, crew = await game.get_player(hq["owner_id"]), await partners()
    units = game.count_members(await db.all("SELECT type FROM members WHERE secret=1"))
    turned = {d["user_id"]: await lure(d["user_id"]) for d in crew}
    for c in turned.values():
        for u, n in c.items():
            units[u] += n
    city = await db.val("SELECT COUNT(*) FROM members m JOIN players p ON p.user_id=m.owner_id WHERE p.banned=0 AND m.secret=0")
    left, own = sum(sum(c.values()) for c in turned.values()), sum(units.values())
    gone = lambda uid: f"💔 O'z odamlaringizdan <b>{sum(turned[uid].values())} kishi</b> ham Kisaki tomonga o'tib ketdi: {game.count_str(turned[uid])}" if turned.get(uid) else ""
    for u, n in compose(max(KIS_THRONE_MIN, round(city * KIS_THRONE_PART))).items():
        units[u] += n
    y, f = await income(hq)
    with db.source("income"):       # yig'ilgan daromad egasida qoladi (kuzatuv buni «notanish pul» deb o'ylamasin)
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", y, f, old["user_id"])
    await withdraw()
    bikes = await reclaim()
    await game.dethrone()
    await db.run("UPDATE territories SET barricade_hp=0, garrison=? WHERE id=?", json.dumps({"inv": 0, "kis": 1, "don": "Kisaki", "city": "Tokio", "units": units}), hq["id"])
    await db.run("DELETE FROM kisaki_jobs")
    await save(s | {"stage": "throne", "at": now()})
    await book.add("kis", stage="betray", gang=old["gang"], crew=len(crew), face=alias(s))
    total, mine = sum(units.values()), {d["user_id"] for d in crew}
    mask_off = f"Meni «{alias(s)}» deb bilarding, to'g'rimi? " if alias(s) else ""
    await whisper(bot, old["user_id"], f"{WHO}\n\n<i>Chorrahani birdan yuzlab bezorilar o'rab oldi. Orasida o'zingiznikilar ham bor.</i>\n\n— {mask_off}Rahmat, <b>{esc(old['gang'])}</b>. Eski Donni qulatib berding. "
                          "Eng kuchli bo'lmoqchimisan? <b>Eng kuchli — hammani ishlatgan odam.</b>\n\n"
                          f"🎩 Siz endi Don emassiz. {DON_STREET[1]} Kisakining qo'lida. " + (gone(old["user_id"]) + "\n🏠 Qolganlari uyga qaytdi." if gone(old["user_id"]) else "O'z odamlaringiz sog', uyga qaytdi.") + rode(bikes, old["user_id"]), keep=None)
    for uid in mine - {old["user_id"]}:
        await whisper(bot, uid, f"{WHO}\n\n— {mask_off}Sen ham «faqat senga yordam beryapman» deganimga ishondingmi? {len(crew)} kishi ishondi. Hammangiz bir-biringizdan yashirdingiz, shuning o'zi menga yetdi.\n\n"
                                    "🥷 Kisakining odamlari to'dangizdan ketdi." + rode(bikes, uid) + ("\n" + gone(uid) if gone(uid) else "") + "\n💴 Bergan puli sizda qoldi.", keep=None)
    text = (f"🎭 <b>XIYONAT! TAXTDA KISAKI!</b>\n\nEski Don quladi. <b>{esc(old['gang'])}</b> chorrahada g'alabani nishonlayotgan edi. Shunda ko'chalardan birin-ketin bezorilar chiqib keldi.\n\n"
            f"— Bu kechani men uzoq rejalashtirdim, — dedi ko'zoynakli yigit va taxtga o'tirdi. — {len(crew)} ta sardor men uchun urishdi. Har biri o'zi uchun deb o'yladi." + (f" Ular meni «{alias(s)}» deb bilishardi." if alias(s) else "") + "\n\n"
            f"Bu — {WHO}. " + (f"Sheriklarining {num(left)} ta odamini ham o'ziga og'dirib oldi. " if left else "") + f"Unga ishlagan {num(own)} kishi yoniga butun shahardan yana odam yig'di: {DON_STREET[1]}da <b>{num(total)} kishi</b> turibdi.\n\n"
            "⚔️ Tokio Donsiz qoldi! Urush paytida Kisakini yengib, chorrahani ozod qilgan sardor <b>yangi Don</b> bo'ladi. Yiqilgan odamlari o'rniga yangisi kelmaydi.")
    await msg.group_post(bot, text, channel=False)
    for r in await db.all("SELECT user_id FROM players WHERE banned=0"):
        if r["user_id"] not in mine | {old["user_id"]}:
            await game.info(bot, r["user_id"], text)
    return True


@db.tagged("income")
async def income(t) -> tuple:
    return await game.grab_income(t)


@db.whole
async def reinforce(hq) -> None:
    """Belgilangan kuni har soat boshida taxtdagi Kisakiga odam qo'shiladi, o'yinchilarga aytilmaydi. Bot o'chib turgan soatlarniki yonganda birdan keladi."""
    due, had = (now() - KIS_MORE_AT) // 3600 + 1, int(await db.get_setting("kis_more", 0) or 0)
    if await db.get_setting("kis_more_on") != "2":          # yig'ish to'xtatib turilgan edi: o'sha soatlarniki birdan kelmaydi, keyingi soatdan davom etadi
        await db.set_setting("kis_more_on", 2)
        await db.set_setting("kis_more", max(had, due))
        return
    if not had < due <= KIS_MORE_HOURS:
        return
    g = game.garrison(hq)
    units = g["units"] | {u: g["units"].get(u, 0) + n * (due - had) for u, n in KIS_MORE.items()}
    await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps(g | {"units": units}), hq["id"])
    await db.set_setting("kis_more", due)


@db.whole
async def rule(bot, s):
    """Kisaki taxtda: chorraha ozod bo'lsa, hikoya tugaydi."""
    await withdraw()
    hq = await game.get_hq()
    held = game.garrison(hq) or {}
    if held.get("kis"):
        await reinforce(hq)
        return
    p = await game.get_player(hq["owner_id"]) if hq["owner_id"] else None
    if p:
        await book.add("kis", stage="fall", gang=p["gang"])
        await msg.group_post(bot, f"🎭 <b>KISAKI QULADI!</b>\n\nU {game.left(now() - s['at'])} taxtda o'tirdi. <b>{esc(p['gang'])}</b> chorrahaga kirganda, yonida bittayam sherigi qolmagan edi.\n\n"
                                  "— Men hammasini hisoblagandim, — dedi Kisaki ko'zoynagini yerdan olib. — Faqat bitta narsani hisoblamabman: siz bir-biringizni kechirishingizni.\n\n"
                                  "U tor ko'chaga burildi va qorong'ilikda yo'qoldi. Politsiya u yerdan faqat singan ko'zoynak topdi.", channel=False)
    elif held:          # chorrahani bosqinchi jangda tortib oldi (invasion.seize_hq)
        with msg.about(held["inv"]):            # bosqin bekor qilinsa, bu xabar ham o'chadi
            await book.add("kis", stage="beaten", gang=held["don"], iid=held["inv"])
            await msg.group_post(bot, f"🎭 <b>KISAKI YENGILDI!</b>\n\n<b>{esc(held['don'])}</b> chorrahaga bostirib kirdi. Kisaki bu safar hech kimni oldinga qo'ya olmadi: o'zi chiqib urishdi.\n\n"
                                      f"U {game.left(now() - s['at'])} taxtda o'tirdi. Jang tugagach, yerda faqat singan ko'zoynak qolgan edi.\n\n— Begona shahar... — dedi u labidagi qonni artib. — Uni hisobga olmagan ekanman. Lekin men qaytaman.", channel=False)
    await wipe()
    await tell_admins(bot, "Hikoya tugadi: Kisaki taxtdan ketdi.")


@db.whole
async def stop(bot) -> int:
    """Admin to'xtatdi: odamlari ketadi, taxtda bo'lsa, u ham bo'shaydi."""
    from . import pawns
    await pawns.finish(bot, "stop")
    s, crew = await state(), await partners()
    n, bikes = await withdraw(), await reclaim()
    if (game.garrison(await game.get_hq()) or {}).get("kis"):
        from . import invasion
        await invasion.liberate(bot)
    if s and s["stage"] != "throne":
        for d in crew:
            await whisper(bot, d["user_id"], f"{label(s)}\n\n— Reja o'zgardi. Bitimimiz bekor. Odamlarimni olib ketdim, pul senda qolsin." + rode(bikes, d["user_id"]))
    await wipe()
    return n


async def tick(bot):
    from . import pawns
    await sweep(bot)
    await step(bot)
    await pawns.step(bot)


@db.whole
async def step(bot):
    s = await state()
    if s and "face" not in s:       # niqoblar qo'shilishidan oldin boshlangan hikoya
        s["face"] = "kisaki"
        await save(s)
        await remember(s | ({} if s["stage"] == "offer" else {"at": now()}))
    if not s:
        await schedule(bot)
        await withdraw()        # hikoya to'xtaganda jang yoki ishda bo'lganlar ham qaytgach ketadi
        return
    if s["stage"] == "offer":
        await gather(bot, s)
    elif s["stage"] == "ready":
        war = int(await db.get_setting("war_start", 0) or 0)
        if await game.war_enabled() and war != s["war"]:
            await strike(bot, s)
    elif s["stage"] == "strike":
        await follow(bot, s)
    elif s["stage"] == "crowned" and now() >= s["at"]:
        await betray(bot, s)
    elif s["stage"] == "throne":
        await rule(bot, s)


async def own_line(uid) -> str:
    """O'yinchining o'ziga: Kisaki odamlari qancha."""
    n = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=1", uid)
    if not n:
        return ""
    s = await state()
    return f"🤫 Shundan {n} tasi vaqtincha" + (" (Kisaki)" if s and s["stage"] == "throne" else f" ({face(s)['name']})" if s else "") + ": kuch va reytingda ko'rinmaydi, oziq yemaydi"
