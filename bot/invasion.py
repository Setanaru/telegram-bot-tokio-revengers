"""🏴 Bosqin: boshqa shahar Doni Tokioga bostirib keladi, hamma to'dalar chegaraga odam yuboradi."""
import collections
import json
import logging
import math
import random

from . import book, db, front, game, girls, heroes, kisaki, msg, progress, saga
from .data import *  # noqa: F401,F403
from .progress import reward, track

log = logging.getLogger(__name__)
OPTS = {"bike": "", "home": 1, "streets": -1, "loot": 1, "hq": 1, "heroes": (), "zl": INV_HERO_STAT, "zm": "border", "kill": -1} | {k: v[1] for k, v in INV_TUNE.items()}      # streets: -1 — odatdagidek, 0 — tegilmaydi, N — ko'pi bilan N ta ko'chaga hujum
UNSURE = "🌫 Kim yutishini hech kim bilmaydi: buni faqat jang ko'rsatadi. Har bir odam hal qilishi mumkin!"
esc, money, now, num = game.esc, game.money, game.now, game.num


async def current():
    return await db.one("SELECT * FROM invasion WHERE done=0 ORDER BY id DESC LIMIT 1")


def units_of(inv) -> dict:
    return {u: json.loads(inv["units"]).get(u, 0) for u in UNIT_ORDER}


def opts_of(inv) -> dict:
    """Bosqin sozlamasi: mototsikl va chegara yorilsa nimalar bo'lishi."""
    return OPTS | json.loads(inv["opts"] or "{}")


def counts_power(c, bike="", might=(100, 100)) -> int:
    """might — dushmanning zarbasi va joni foizda (odatdagisi 100)."""
    a = (might[0] * might[1]) ** .5 / 100
    k = BIKES[bike]["bonus"] ** .5 if bike else 1       # mopedchining o'z mopedi bor, unga mototsikl qo'shilmaydi
    return int(sum(game.unit_power(u) * n * a * (1 if u == "mopedchi" else k) for u, n in c.items()))


def might_text(o) -> str:
    """Odatdagidan kuchli yoki kuchsiz dushman haqida ochiq ma'lumot."""
    return "".join(f"\n{name} odatdagidan {o[k] - 100:+d}%" for k, name in (("atk", "⚔️ Zarbasi"), ("hp", "❤️ Chidami")) if o[k] != 100)


def might(o) -> tuple:
    """Dushman odamlarining zarbasi va joni, foizda."""
    return o["atk"], o["hp"]


def foe_side(c, bike="", keys=(), zl=INV_HERO_STAT, power=(100, 100)) -> list:
    """Dushman safi: odamlari va personajlari."""
    k = BIKES[bike]["bonus"] if bike else 1.0
    units = [game.make_unit({"id": 0, "owner_id": 0, "type": u}, 1.0 if u == "mopedchi" else k) for u, n in c.items() for _ in range(n)]
    for u in units if power != (100, 100) else ():
        u["mult"] *= power[0] / 100
        u["hp"] = u["max"] = u["max"] * power[1] / 100
    for key in keys:
        heroes.join({"id": 0, "user_id": 0, "key": key, "status": "foe", "weapon": "", "armor": "", "charm": ""} | dict.fromkeys(HERO_STATS, zl if key in INV_LEADS else INV_HERO_STAT) | {"agi": 0, "iq": 0}, units)
        if key == INV_TRIO[0]:
            boss = units[-1]
            was = game.side_power([boss])
            for k in ("atk", "hp", "max"):
                boss[k] *= ZAN_MIGHT
            boss["gain"] += game.side_power([boss]) - was
    return units


def zan_level(zl) -> int:
    """Uchlik sardorining darajasi, o'yinchi personajlarining darajasi bilan bir xil hisobda."""
    return 1 + 4 * zl          # tezligi va IQ si HERO_SELF dagidek qoladi, faqat qolgan to'rttasi oshadi


async def rivals(inv) -> str:
    """Yengilmas sardorga qarshi juftlik: beat — ikkalasi ham undan baland (yengadi), hold — kuchi teng (vaqti tugaguncha ushlab turadi),
    weak — ikkalasi bor, lekin darajasi yetmaydi, "" — juftlik yo'q."""
    o, best = opts_of(inv), {}
    if INV_TRIO[0] not in o["heroes"]:
        return ""
    for h in (await heroes.at_border()).values():
        if h["key"] in ZAN_RIVALS:
            best[h["key"]] = max(best.get(h["key"], 0), heroes.level(h))
    if len(best) < len(ZAN_RIVALS):
        return ""
    low, need = min(best.values()), zan_level(o["zl"])
    return "beat" if low > need else "hold" if low == need else "weak"


def free_keys(inv, face) -> list:
    """Jangda erkin urishayotgan dushman personajlari: juftlik band qilgan sardor safiga yordam bera olmaydi."""
    return [k for k in opts_of(inv)["heroes"] if k != INV_TRIO[0] or face not in ("beat", "hold")]


def pact(inv) -> str:
    """Uchlik sharti: border — faqat chegara, time — jang yarmigacha, end — oxirigacha. Uchlik kelmagan bosqinda — bo'sh."""
    o = opts_of(inv)
    return deal(o) if INV_TRIO[0] in o["heroes"] else ""


def deal(o) -> str:
    """Sozlamadagi shart amalda nimani anglatadi: ko'chalarga ham, Don hududiga ham hujum o'chiq bo'lsa, uchlikning shaharda boradigan joyi yo'q."""
    return "border" if o["zm"] not in INV_PACTS or o["zm"] == "end" and not (o["hq"] or o["streets"]) else o["zm"]


def foe_units(inv, face="") -> list:
    o = opts_of(inv)
    units = foe_side(units_of(inv), o["bike"], free_keys(inv, face), o["zl"], might(o))
    if p := pact(inv):
        plain = {x["type"]: x for x in foe_side(dict.fromkeys(UNIT_ORDER, 1), o["bike"], power=might(o))}
        for u in men(units):                # uchlik bergan buff alohida yoziladi: ular ketsa, buff ham ketadi
            u["aura"] = (u["mult"] / plain[u["type"]]["mult"], u["max"] / plain[u["type"]]["max"])
        for u in units if p == "time" else ():
            if u.get("hero"):
                u["till"] = 1
    return units


def unled(foes) -> list:
    """Uchlik ketdi: Donning odamlari ular bergan buffsiz qoladi."""
    for u in foes:
        a, d = u.pop("aura", (1.0, 1.0))
        u["mult"], u["hp"], u["max"] = u["mult"] / a, u["hp"] / d, u["max"] / d
    return foes


def tire(trio) -> list:
    """Jangdan keyin uchlikdan kim oyoqda: jarohati keyingi jangga o'zi bilan ketadi."""
    up = [u for u in trio if u["hp"] > 0]
    for u in up:
        u["hp"] = u["max"] = u["max"] * u.pop("left", 1)
    return up


def zan_info(inv) -> str:
    """O'yinchiga: dushman personajlarining sardori kim. Darajasi, kuchi va uni nima to'xtatishi aytilmaydi: buni jang ko'rsatadi."""
    o = opts_of(inv)
    lead = next((k for k in o["heroes"] if k in INV_LEADS), "")
    if lead and lead != INV_TRIO[0]:
        return f"<b>{heroes.name({'key': lead})}</b> jamoasi bilan {esc(inv['city'])} sharafi uchun urishadi. Yollanma emas: oxirigacha ketmaydi."
    if not lead:
        return ""
    return f"Uchlik sardori <b>{heroes.name({'key': INV_TRIO[0]})}</b> haqida hech kim aniq gapirmaydi. Uni ko'rganlar esa jim yuradi."


def foe_power(c, bike="", keys=(), zl=INV_HERO_STAT, power=(100, 100)) -> int:
    """Dushman kuchi personajlari bilan."""
    return counts_power(c, bike, power) + int(sum(u.get("gain", 0) for u in foe_side(c, bike, keys, zl, power)) if keys else 0)


async def planned() -> dict | None:
    """Taqvimdagi va shanba avtomatik bosqini admin tuzgan tarkib bilan kelsinmi (yo'q bo'lsa — None: soni shahar kuchiga qarab)."""
    d = json.loads(await db.get_setting("inv_draft") or "{}")
    return d if d.get("cal") and sum(d.get("units", {}).values()) else None


async def next_zl() -> int:
    """Admin keyingi bosqinlar uchun tanlagan sardor kuchi."""
    return json.loads(await db.get_setting("inv_draft") or "{}").get("zl", INV_HERO_STAT)


async def next_zm() -> str:
    """Admin keyingi bosqinlar uchun tanlagan uchlik sharti (taqvimdagi va avtomatik bosqin ham shu shart bilan keladi)."""
    zm = json.loads(await db.get_setting("inv_draft") or "{}").get("zm")
    return zm if zm in INV_PACTS else "border"


async def next_kill() -> int:
    """Admin tanlagan: Zankuro nechta personajni o'ldirsin (-1 — odatdagi qoida)."""
    k = json.loads(await db.get_setting("inv_draft") or "{}").get("kill", -1)
    return k if k in ZAN_SLAY else -1


async def left(inv) -> bool:
    """Vaqti cheklangan uchlik jangni tashlab ketdimi (hikoyada aytilgan bo'lsa)."""
    if pact(inv) != "time" or not inv["fight"]:
        return False
    s = await saga.load(inv["id"])
    return s["n"] > saga.LEAVE and bool(s.get("who"))          # chegarada hech kim bo'lmasa, tashlab ketadigan jang ham yo'q


def hero_names(keys) -> str:
    return ", ".join(heroes.name({"key": k}) for k in keys)


def men(units) -> list:
    return [u for u in units if not u.get("hero")]


async def senders(inv) -> list:
    """Chegaraga odam yuborganlar, kuchi ko'pi birinchi: [{user_id, n, power, heroes}]. O'lja ham shu kuchga qarab bo'linadi."""
    units, lead, extra, out = {}, await heroes.at_border(), await heroes.at_border(True), []
    for r in await db.all("SELECT owner_id, type, COUNT(*) c FROM members WHERE status='border' AND invasion_id=? GROUP BY 1, 2", inv["id"]):
        units.setdefault(r["owner_id"], {})[r["type"]] = r["c"]
    for uid, c in units.items():
        p, hs = counts_power(c), [x[uid] for x in (lead, extra) if uid in x]
        if hs:
            side = [game.make_unit({"id": 0, "owner_id": 0, "type": u}) for u, n in c.items() for _ in range(n)]
            for h in hs:
                heroes.join(h, side, raid=True)
                p += int(side[-1]["gain"])
        out.append({"user_id": uid, "n": sum(c.values()), "power": p, "heroes": hs})
    return sorted(out, key=lambda r: (-r["power"], -r["n"], r["user_id"]))


async def our_power(inv) -> int:
    """Chegaradagi kuchimiz: odamlar va personajlar."""
    return sum(r["power"] for r in await senders(inv))


async def top_senders(inv, uid=None, most=10) -> str:
    """Eng ko'p kuch yuborganlar ro'yxati (uid — ro'yxatga kirmagan bo'lsa, o'z o'rni ham chiqadi)."""
    rows = [r for r in await senders(inv) if r["user_id"] not in db.BOSS]
    if not rows:
        return "🎖 <b>Eng ko'p yuborganlar</b>\nHozircha hech kim odam yubormadi. Birinchi bo'ling!"
    lines = [f"🎖 <b>Eng ko'p yuborganlar</b> ({len(rows)} ta to'da)"]
    for i, r in enumerate(rows, 1):
        if i <= most or r["user_id"] == uid:
            p = await game.get_player(r["user_id"])
            lines.append(("…\n" if i > most + 1 else "") + f"{'🥇🥈🥉'[i - 1] if i <= 3 else f'{i}.'} <b>{esc(p['gang'])}</b> — {num(r['n'])} kishi" + (f" {heroes.flock(r['heroes'])}" if r["heroes"] else "") + f", 💪 {num(r['power'])}" + (" (siz)" if r["user_id"] == uid else ""))
    return "\n".join(lines)


async def city_power() -> int:
    """Faol to'dalarning jang qila oladigan umumiy kuchi. Cheksiz admin hisobi kirmaydi: aks holda dushman soni unga qarab o'sib ketardi."""
    return await db.val(f"SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m JOIN players p ON p.user_id=m.owner_id "
                        "WHERE p.banned=0 AND p.boss=0 AND p.last_seen>? AND m.status NOT IN ('hospital','jail')", now() - 2 * 86400)


async def level_units(level) -> dict:
    """Tayyor qiyinlik: dushman soni shahar kuchiga qarab."""
    avg = sum(game.unit_power(u) * k for u, k in INV_MIX.items())
    n = max(INV_MIN, round(await city_power() * INV_LEVELS[level][1] / avg))
    return {u: min(INV_MAX, max(1, round(n * k))) for u, k in INV_MIX.items()}


async def defenders(iid, uid=None) -> dict:
    q, args = "SELECT type, COUNT(*) c FROM members WHERE status='border' AND invasion_id=?", [iid]
    if uid is not None:
        q += " AND owner_id=?"
        args.append(uid)
    res = {u: 0 for u in UNIT_ORDER}
    for r in await db.all(q + " GROUP BY type", *args):
        res[r["type"]] = r["c"]
    return res


async def summary(inv) -> str:
    """Chegaradagi holat. Kuchlar va kim ustunligi ataylab yozilmaydi: natija jangda ma'lum bo'ladi."""
    foe, our = units_of(inv), await defenders(inv["id"])
    gangs = await db.val("SELECT COUNT(DISTINCT owner_id) FROM members WHERE status='border' AND invasion_id=?", inv["id"])
    gone = await left(inv)
    keys, lead = [] if gone else opts_of(inv)["heroes"], [*(await heroes.at_border()).values(), *(await heroes.at_border(True)).values()]
    return (f"👥 Dushman: <b>{num(sum(foe.values()))} kishi</b>\n"
            + (f"Dushman personajlari: <b>{hero_names(keys)}</b>\n" if keys else "") + ("⏱ Uchlik vaqti tugab ketdi: Don endi faqat o'z odamlari bilan urishyapti.\n" if gone else f"{z}\n" if (z := zan_info(inv)) else "")
            + f"🛡 Bizda: <b>{num(sum(our.values()))} kishi</b>" + (f" va {len(lead)} ta personaj ({heroes.flock(lead)})" if lead else "") + f", {gangs} ta to'da\n{UNSURE}")


def threat(o) -> str:
    """Yengilsak nima bo'lishi — o'yinchilarga ogohlantirish."""
    o = OPTS | o
    x = ([f"qo'limizdagi pulning {o['cut']}% i talanadi"] if o["loot"] else []) + ([f"ko'chalar boy beriladi va {o['dmg']}% gacha zararlanadi"] if o["streets"] else []) + (["dushman uylarga bostirib kiradi: uyda berkinganlar ham omon qolmaydi"] if o["home"] else []) \
        + ([f"dushman {DON_STREET[1]}ga boradi: qo'riqchilari yengilsa, taxt bosqinchi Donniki bo'ladi"] if o["hq"] else [])
    return f"💀 Yengilsak, {', '.join(x)}!" if x else ""


@db.whole
async def spawn(bot, hours=3, level="2", plan=None):
    """Bosqinni boshlaydi: tayyor qiyinlikda yoki admin tuzgan tarkibda (plan)."""
    if await current():
        return None
    plan = plan or {}
    c = {u: int(plan["units"].get(u, 0)) for u in UNIT_ORDER} if plan else await level_units(level)
    if not sum(c.values()):
        return None
    crew = INV_CREWS.get(plan.get("crew"))
    who = crew["who"] if crew else plan.get("who", -1)
    city, don = INVADERS[who] if 0 <= who < len(INVADERS) else random.choice(INVADERS)
    o = {k: plan.get(k, v) for k, v in OPTS.items()} | {"heroes": list(crew["keys"] if crew else INV_TRIO) if plan.get("heroes", -1) else [], "zl": plan.get("zl") or await next_zl(), "zm": plan.get("zm") or await next_zm()}
    o["kill"] = plan["kill"] if "kill" in plan else await next_kill()
    if await next_kill() != -1:         # tanlov faqat bitta bosqinga: keyingisi odatdagi qoida bilan keladi
        await db.set_setting("inv_draft", json.dumps(json.loads(await db.get_setting("inv_draft")) | {"kill": -1}))
    ts = now()
    iid = await db.run("INSERT INTO invasion(city, don, units, power, created, arrive_at, warned, opts) VALUES(?,?,?,?,?,?,?,?)",
                       city, don, json.dumps(c), foe_power(c, o["bike"], o["heroes"], o["zl"], might(o)), ts, ts + int(hours * 3600), 2 if hours <= 0.25 else 0, json.dumps(o))
    inv = await db.one("SELECT * FROM invasion WHERE id=?", iid)
    boss = await game.get_hq()
    ours = await game.get_player(boss["owner_id"]) if boss["owner_id"] else None
    msg.GONE.discard(iid)           # yangi mavsumda raqamlar boshidan boshlanadi
    with msg.about(iid):
        await announce(bot, f"🚨🚨 <b>BOSQIN! {esc(city.upper())}DAN {esc(don.upper())} KELYAPTI!</b>\n\n"
                            f"U to'dalari bilan Tokioni egallash uchun yo'lga chiqdi.\n⏱ {game.left(hours * 3600)}dan keyin chegarada bo'ladi.\n\n"
                            + await summary(inv) + "\n\n"
                            + (f"🎩 Tokio Doni <b>{esc(ours['name'])}</b> hammani chegaraga chaqiradi!\n" if ours else "") + threat(o))
    return inv


@db.whole
async def change(bot, d):
    """Yo'ldagi bosqin tarkibi va oqibatlari o'zgaradi (shahri, Doni va personajlari o'sha-o'sha). Dushman chegaraga yetib kelgan bo'lsa — None."""
    inv = await current()
    c = {u: int(d["units"].get(u, 0)) for u in UNIT_ORDER}
    if not inv or inv["arrive_at"] <= now() or not sum(c.values()):
        return None
    was = opts_of(inv)
    o = was | {k: d[k] for k in OPTS if k in d and k != "heroes"}
    if o["kill"] < 0:           # tanlanmagan: avvalgisi qoladi
        o["kill"] = was["kill"]
    await db.run("UPDATE invasion SET units=?, opts=?, power=? WHERE id=?", json.dumps(c), json.dumps(o), foe_power(c, o["bike"], o["heroes"], o["zl"], might(o)), inv["id"])
    inv = await current()
    with msg.about(inv["id"]):
        await announce(bot, f"🔭 <b>RAZVEDKA XABARI!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) yo'lda safini o'zgartirdi.\n{clock(inv)}\n\n{await summary(inv)}\n\n{threat(o)}")
    return inv


async def back_to_post(cond, *args) -> int:
    """Chegaradan qaytish: ko'chadan borgan qo'riqchi postiga (navbati tugamagan, ko'cha o'ziniki yoki ittifoqdoshiniki bo'lsa), qolganlar uyga."""
    post = ("territory_id IS NOT NULL AND until>? AND EXISTS (SELECT 1 FROM territories t JOIN players o ON o.user_id=t.owner_id JOIN players p ON p.user_id=members.owner_id "
            "WHERE t.id=members.territory_id AND (o.user_id=p.user_id OR o.commander_id=p.commander_id))")
    n = await db.change(f"UPDATE members SET status='guard', invasion_id=NULL WHERE status='border' AND {cond} AND {post}", *args, now())
    return n + await db.change(f"UPDATE members SET status='home', invasion_id=NULL, territory_id=NULL, until=NULL WHERE status='border' AND {cond}", *args)


@db.whole
async def cancel(bot):
    """Yo'ldagi bosqin bekor bo'ladi: chegaradagilar uyga qaytadi, izi qolmaydi. Nechta odam qaytganini aytadi (None — bosqin yo'q)."""
    inv = await current()
    if not inv or not await db.change("UPDATE invasion SET done=1, result='off' WHERE id=? AND done=0", inv["id"]):
        return None
    n = await back_to_post("invasion_id=?", inv["id"])
    await heroes.back_to_post()
    await forget(bot, inv["id"])
    text = f"🕊 <b>Bosqin bekor qilindi!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) yo'ldan qaytib ketdi. Chegaradagi hamma odam joyiga qaytdi."
    await msg.group_post(bot, text)
    await msg.broadcast(bot, text)
    return n


async def forget(bot, iid):
    """Bekor qilingan bosqindan iz qolmaydi: hikoyasi, kitobdagi boblari, jonli jangi va hamma xabarlari o'chadi."""
    from . import clash
    await clash.drop(-iid)
    await saga.forget(iid)
    await msg.erase(bot, iid)


def fight_end(inv) -> int:
    """Chegaradagi jang qachon tugaydi: dushman yetib kelgach INV_FIGHT_SEC davom etadi."""
    return inv["fight"] or inv["arrive_at"] + INV_FIGHT_SEC


def shut_at(inv) -> int:
    """Chegara qachon yopiladi: shungacha yordam yuborsa bo'ladi, keyin hal qiluvchi jang ketadi."""
    return min(fight_end(inv), inv["arrive_at"] + INV_OPEN_SEC)


def clock(inv) -> str:
    """Bosqin hozir qaysi bosqichda."""
    ts = now()
    return f"⚔️ Chegarada jang ketyapti, tugashiga {game.mmss(fight_end(inv) - ts)}\n" + (
        f"🚧 Odam yuborish uchun {game.mmss(shut_at(inv) - ts)} qoldi" if shut_at(inv) > ts else "🔒 Chegara yopildi, hal qiluvchi jang ketyapti") if inv["arrive_at"] <= ts else f"⏱ {game.left(inv['arrive_at'] - ts)}dan keyin yetib keladi"


@db.whole
async def clash_start(bot, inv):
    """Dushman yetib keldi: jang boshlanadi."""
    if not await db.change("UPDATE invasion SET fight=? WHERE id=? AND done=0", fight_end(inv), inv["id"]):
        return
    await announce(bot, f"⚔️🔥 <b>CHEGARADA JANG BOSHLANDI!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) yetib keldi.\n"
                        f"⏱ Jang tugashiga: {game.spell(fight_end(inv) - now())}. 🚧 Yana {game.spell(shut_at(inv) - now())} odam yuborish mumkin, keyin chegara yopiladi!\n"
                        "📖 Jang qanday kechayotganini jonli xabarda va guruhda kuzating.\n\n" + await summary(inv) + "\n\n" + threat(opts_of(inv)), channel=False)


async def announce(bot, text, channel=True):
    from .ui import kb
    await msg.group_post(bot, text, channel=channel)
    await msg.broadcast(bot, text, kb([[("🛡 Chegaraga odam yuborish", "inv")]]))


@db.whole
async def send(uid, utype, n):
    """Uydagilarni chegaraga yuboradi (n=0 — hammasini)."""
    inv = await current()
    if not inv or shut_at(inv) <= now():
        return 0
    await game.consume_food(uid)
    return await db.change("UPDATE members SET status='border', invasion_id=? WHERE id IN (SELECT id FROM members "
                           "WHERE owner_id=? AND status='home' AND type=? LIMIT ?)", inv["id"], uid, utype, n or -1)


async def posts(uid) -> list:
    """To'da qo'riqchilari turgan ko'chalar: [(ko'cha, {tur: soni})]. Jang ketayotgan ko'chadan odam olib bo'lmaydi."""
    out = {}
    for r in await db.all("SELECT territory_id t, type, COUNT(*) c FROM members WHERE owner_id=? AND status='guard' GROUP BY 1, 2", uid):
        out.setdefault(r["t"], dict.fromkeys(UNIT_ORDER, 0))[r["type"]] = r["c"]
    return [(await game.get_territory(t), c) for t, c in sorted(out.items()) if not await game.fight_end(t)]


@db.whole
async def send_guards(uid, tid, utype, n) -> int:
    """Qo'riqchilarni ko'chadan to'g'ri chegaraga yuboradi (n=0 — shu turdagi hammasini). Ko'chasi esida turadi: omon qolgani postiga qaytadi."""
    inv = await current()
    if not inv or shut_at(inv) <= now() or await game.fight_end(tid):
        return 0
    await game.consume_food(uid)
    return await db.change("UPDATE members SET status='border', invasion_id=? WHERE id IN (SELECT id FROM members WHERE owner_id=? AND status='guard' "
                           "AND territory_id=? AND type=? ORDER BY until DESC LIMIT ?)", inv["id"], uid, tid, utype, n or -1)


async def hero_choice(uid) -> list:
    """Chegaraga bora oladigan personajlar: uydagilar va jang bo'lmayotgan ko'chani qo'riqlayotganlar, qorni to'q."""
    return [h for h in await heroes.mine(uid) if heroes.fit(h) and (h["status"] == "home" or h["status"] == "guard" and not await game.fight_end(h["territory_id"]))]


@db.whole
async def send_hero(uid, hid) -> tuple:
    """To'da yetakchisini chegaraga yuboradi: o'z yigitlarini kuchaytiradi. (ok, matn)"""
    inv = await current()
    if not inv or shut_at(inv) <= now():
        return False, "Chegara yopilgan yoki bosqin tugagan."
    h = next((x for x in await hero_choice(uid) if x["id"] == hid), None)
    if not h:
        return False, "Bu personaj hozir band yoki och."
    if not await heroes.border_free(uid, [h]):
        return False, "Chegarada personajingiz bor: har to'dadan bittadan."
    if not sum((await defenders(inv["id"], uid)).values()):
        return False, "Avval chegaraga odam yuboring, personaj ularga yetakchi bo'ladi."
    # ko'chasi esida turadi: jangdan keyin postiga qaytadi
    if not await db.change("UPDATE heroes SET status='border' WHERE id=? AND status=?", hid, h["status"]):
        return False, "Bu personaj hozir band."
    return True, f"{heroes.name(h)} chegaraga yo'l oldi!"


@db.whole
async def remind(bot, inv):
    """Yarim yo'lda va oxirgi 15 daqiqada holatni e'lon qiladi."""
    ts, stage = now(), 0
    half = inv["created"] + (inv["arrive_at"] - inv["created"]) // 2
    if ts >= inv["arrive_at"] - 15 * 60:
        stage = 2
    elif ts >= half:
        stage = 1
    if stage > inv["warned"] and await db.change("UPDATE invasion SET warned=? WHERE id=? AND done=0", stage, inv["id"]):
        head = "⏰ <b>OXIRGI DAQIQALAR!</b>" if stage == 2 else "📢 <b>Chegaradan xabar</b>"
        await announce(bot, f"{head}\n\n{esc(inv['don'])} ({esc(inv['city'])}) {game.left(inv['arrive_at'] - ts)}dan keyin yetib keladi!\n\n"
                       + await summary(inv) + "\n\n" + threat(opts_of(inv)), channel=False)


async def resolve(bot, inv):
    """Natija bitta yaxlit amal: o'rtada xato chiqsa yoki bot o'chib qolsa, hech narsa o'zgarmaydi va keyingi safar boshidan hisoblanadi.
    Uch marta ham chiqmasa, bosqin yakunsiz qoladi: hamma odam joyiga qaytadi."""
    await db.each("bosqin", [inv], lambda r: finish(bot, r), lambda r: unfinished(bot, r))


async def finish(bot, inv):
    if not await db.change("UPDATE invasion SET done=1 WHERE id=? AND done=0", inv["id"]):
        return
    rec = blank("live", now())
    token = game.LOST.set(rec)
    try:
        await battle(bot, inv, rec)
    finally:
        game.LOST.reset(token)


async def unfinished(bot, inv):
    """Zaxira yo'li: natija hisoblanmadi. Hech kim hech narsa yo'qotmaydi."""
    if not await db.change("UPDATE invasion SET done=1, result='off' WHERE id=? AND done=0", inv["id"]):
        return
    await back_to_post("invasion_id=?", inv["id"])
    await heroes.back_to_post()
    from . import clash
    await clash.drop(-inv["id"])
    await saga.forget(inv["id"])
    text = (f"🌫 <b>Bosqin yakunsiz qoldi!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) qo'shini tunda chekindi: texnik xato tufayli jang natijasi chiqmadi.\n"
            "Chegaradagi hamma odam joyiga qaytdi, hech kim hech narsa yo'qotmadi.")
    await msg.group_post(bot, text)
    await msg.broadcast(bot, text)


def border_dead(units, least=INV_DEATH_MIN) -> list:
    """Chegarada halok bo'ladiganlar: jangda yiqilganlar sonicha, lekin kamida least ulush.
    To'dalarga kuchiga qarab bo'linadi: ko'p yuborgan to'da odamlarining kattaroq foizini yo'qotadi."""
    side = {}
    for u in units:
        if u["owner"]:          # personajlar bu hisobga kirmaydi
            side.setdefault(u["owner"], []).append(u)
    total = sum(map(len, side.values()))
    if not total:
        return []
    dead = max(sum(u["hp"] <= 0 for us in side.values() for u in us), math.ceil(total * least))
    cap = max(INV_DEATH_CAP, min(1, dead / total * 1.2))
    weight = {o: sum(game.unit_power(u["type"]) for u in us) ** INV_DEATH_BIG for o, us in side.items()}
    want = lambda k: {o: len(us) * min(cap, k * weight[o]) for o, us in side.items()}
    lo, hi = 0, cap / min(weight.values())
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sum(want(mid).values()) < dead else (lo, mid)
    quota = want(hi)
    n = {o: int(q) for o, q in quota.items()}
    for o in sorted(quota, key=lambda o: (n[o] - quota[o], -weight[o]))[:max(0, dead - sum(n.values()))]:      # yaxlitlashdan qolgani
        n[o] += 1
    out = []
    for o, us in side.items():
        random.shuffle(us)
        out += sorted(us, key=lambda u: u["hp"] > 0)[:n[o]]        # avval jangda yiqilganlar
    return out


async def muster(inv, face) -> tuple:
    """Chegaradagi ikki saf: (odamlarimiz, egalari, bizning jangchilar, personajlarimiz, dushman). face — yengilmasga qarshi juftlik holati."""
    ours = await db.all("SELECT * FROM members WHERE status='border' AND invasion_id=?", inv["id"])
    owners = {u: await game.get_player(u) for u in {m["owner_id"] for m in ours}}
    our_u, leads, lead, extra = [], {}, await heroes.at_border(), await heroes.at_border(True)
    for uid in owners:
        side = [game.make_unit(m, 1.0, owners[uid]) for m in ours if m["owner_id"] == uid]
        for h in (x[uid] for x in (lead, extra) if uid in x):
            heroes.join(h, side, raid=True)
            leads.setdefault(uid, side[-1])
        our_u += side
    return ours, owners, our_u, leads, foe_units(inv, face)


def wound(foes):
    """Oyoqda qolgan dushman personajining qolgan joni: «oxirigacha» shartida u shu bilan davom etadi."""
    for u in foes:
        if u.get("hero") and u["hp"] > 0:
            u["hp"] = u["max"] * u.pop("left", 1)


def marked(inv, ours, foes, face="") -> list:
    """Zankuro o'ldiradigan personajlar: avval jangda yiqilganlar, yetmasa eng holdan toyganlari. Ko'pi bilan chegaradagi personajlarning yarmi.
    Juftlik uni band qilgan bo'lsa (face), boshqalarga yetolmaydi."""
    n = opts_of(inv)["kill"]
    here = [u for u in ours if u.get("hero") and u["hero"]["user_id"] not in db.BOSS]
    if n <= 0 or face in ("hold", "beat") or not any(u.get("hero") and u["hero"]["key"] == INV_TRIO[0] for u in foes):
        return []
    out = sorted(here, key=lambda u: max(0, u["hp"]) / u["max"] * u.get("left", 1))[:min(n, math.ceil(len(here) / 2))]
    for u in out:
        u["hp"] = 0
    return out


def faced(ours, foes, face="", zl=0, slain=()) -> list:
    """Personajlarimizdan qaysi biri Zankuro bilan urishgani belgilanadi: u erkin bo'lsa — hammasi, juftlik band qilgan bo'lsa — faqat juftlik.
    1 — yiqilsa yara oladi, 2 — Zankuro ZAN_MONSTER dan kuchli: yiqilsa halok bo'ladi. zl — juftlik band qilgan (safda ko'rinmaydigan) sardorning kuchi."""
    boss = next((u["hero"] for u in foes if u.get("hero") and u["hero"]["key"] == INV_TRIO[0]), None)
    mark = 2 if zan_level(boss["atk"] if boss else zl) > ZAN_MONSTER else 1
    for u in ours:
        if u.get("hero") and (boss or face == "hold" and u["hero"]["key"] in ZAN_RIVALS):
            u["zan"] = 2 if u["hero"].get("id") in slain else mark
    return ours


async def mourn(rows) -> str:
    """Zankuro qo'lida halok bo'lgan personajlar: umumiy xabar va mavsum kitobi uchun."""
    gangs = {r["user_id"]: (await game.get_player(r["user_id"]))["gang"] for r in rows}
    return "🕯 <b>Zankuro bilan jangdan qaytmadi:</b> " + ", ".join(f"{heroes.name(r)} ({esc(gangs[r['user_id']])})" for r in rows) if rows else ""


async def decide(inv):
    """Chegara yopildi: jang hisoblanadi va natijasi oxirigacha sir saqlanadi (chegarada hech kim bo'lmasa — None)."""
    face = await rivals(inv)
    _, _, our_u, _, foe_u = await muster(inv, face)
    if not our_u:
        return None
    side, st = await game.run_battle(foe_u, our_u)
    wound(foe_u)
    slain = marked(inv, our_u, foe_u, face)
    return await saga.keep(inv["id"], side == "def", st, our_u, foe_u, face, collections.Counter(u["owner"] for u in border_dead(our_u, opts_of(inv)["dead"] / 100)), slain)


@db.tagged("inv")
async def battle(bot, inv, rec):
    ready = await saga.outcome(inv["id"])
    face = (ready or {}).get("face")            # hisoblangan paytdagi juftlik: keyin darajasi oshsa ham natija o'zgarmaydi
    if face is None:
        face = await rivals(inv)
    ours, owners, our_u, leads, foe_u = await muster(inv, face)
    st, win = None, False
    slain = set()
    if our_u and ready:
        win, st = saga.replay(ready, our_u, foe_u)
        slain = {x[0] for x in ready.get("slay", ())}
    elif our_u:
        side, st = await game.run_battle(foe_u, our_u)
        wound(foe_u)
        slain = {u["hero"]["id"] for u in marked(inv, our_u, foe_u, face)}
        win = side == "def"
    await db.set_setting("saga_out", "")
    from . import clash
    await db.after(clash.finish, -inv["id"], [f"{esc(inv['don'])} ({esc(inv['city'])})", "Tokio"], int(win), st and st["trace"])
    losses = await game.handle_wounded(border_dead(our_u, opts_of(inv)["dead"] / 100), True, 1)       # chegarada kasalxona yo'q: yiqilgan halok bo'ladi
    mates = [u for u in our_u if u.get("hero")]
    for u in mates:                 # yiqilgani dam oladi: bosqin bekor qilinsa, darrov tuzaladi va postiga qaytadi
        if u["hp"] <= 0:
            rec["heroes"].append([u["hero"]["id"], u["hero"]["territory_id"], 0])
    hurt = await heroes.after_battle(faced(our_u, foe_u, face, opts_of(inv)["zl"], slain), rec)
    gone = len(rec["slain"])
    if win:
        await back_to_post("invasion_id=?", inv["id"])
        await heroes.back_to_post()
    await db.run("UPDATE invasion SET result=? WHERE id=?", "win" if win else "lose", inv["id"])
    foe_down = sum(1 for u in men(foe_u) if u["hp"] <= 0)
    bosses, way = opts_of(inv)["heroes"], pact(inv)
    trio = [u for u in foe_u if u.get("hero") and u["hp"] > 0] if way == "end" and not win else []          # shaharga kiradiganlari: juftlik ushlab qolgan sardor ular orasida yo'q
    for u in trio:
        u["max"] = u["hp"]
    from . import stroll
    if INV_TRIO[0] in bosses:
        await stroll.remember(inv["id"], leads)
    fell = [u["hero"]["key"] for u in foe_u if u.get("hero") and u["hp"] <= 0 and u["hero"]["key"] != INV_TRIO[0]] + ([INV_TRIO[0]] if face == "beat" else [])

    sent, power = {}, {}
    for m in ours:
        sent[m["owner_id"]] = sent.get(m["owner_id"], 0) + 1
        power[m["owner_id"]] = power.get(m["owner_id"], 0) + game.unit_power(m["type"])
    for u in mates:
        power[u["hero"]["user_id"]] += int(u["gain"])
    rank = sorted(power, key=lambda u: -power[u])
    shown = [u for u in rank if u not in db.BOSS]          # cheksiz hisob reytingga ham, o'lja ulushiga ham kirmaydi
    dead = sum(d + l for d, _, l in losses.values())
    head = (f"🏆 <b>TOKIO HIMOYA QILINDI!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) yengildi, qo'shini qochib ketdi!" if win else
            f"💀 <b>TOKIO MAG'LUB BO'LDI!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) chegarani yorib o'tdi!")
    end = saga.ending(inv, win, bool(our_u), fell, face, sum(d + l for d, _, l in losses.values()), (await saga.load(inv["id"])).get("who"),
                      felled=(ready or {}).get("boss") or saga.boss_kills(foe_u), go=any(u["hero"]["key"] == INV_TRIO[0] for u in trio))
    epilog = saga.epilog(inv, win, dead, (await saga.load(inv["id"])).get("who") or {}, face)
    if rec["slain"]:
        end += "\n\n" + await mourn(rec["slain"])
    head += "\n\n" + end
    await book.add("inv", iid=inv["id"], city=inv["city"], don=inv["don"], win=bool(win), ours=len(ours), foe=len(men(foe_u)), dead=dead, foe_dead=foe_down,
                   top=[[owners[u]["gang"], sent[u]] for u in shown[:5]], end=end, epilog=epilog.split("\n", 1)[-1])
    head += (f"\n\n⚔️ Biz: {num(len(ours))} kishi, dushman: {num(len(men(foe_u)))}\n"
             f"☠️ Talofat: bizdan {num(dead)}, dushmandan {num(foe_down)}")
    if bosses:
        head += f"\nDushman personajlari: {hero_names(bosses)}" + (f", yiqitildi: {hero_names(fell)}" if fell else ", hech biri yiqilmadi") + (f". Jang yarmida ketdi: {hero_names(k for k in bosses if k not in fell)}" if way == "time" and our_u and set(bosses) - set(fell) else "")
    if leads:
        head += f"\nBiz tomonda {len(mates)} ta personaj jang qildi: {heroes.flock(u['hero'] for u in mates)}"
        lost = {r["id"] for r in rec["slain"]}
        if out := [u["hero"] for u in mates if u["hp"] <= 0 and u["hero"]["id"] not in lost]:
            head += "\n🤕 Yaralandi: " + ", ".join(f"{heroes.name(h)} ({esc(owners[h['user_id']]['gang'])})" for h in out[:10]) + (f" va yana {len(out) - 10} ta" if len(out) > 10 else "")
    if st and (st["skills"] or st["tricks"]):
        head += "\n" + "\n".join(heroes.fired(st, ["Dushman", "Tokio"]))
    if shown:
        head += "\n\n🎖 <b>Eng ko'p kuch yuborganlar:</b>\n" + "\n".join(
            f"{i}. {esc(owners[u]['gang'])} — {num(sent[u])} kishi" for i, u in enumerate(shown[:5], 1))
    if hard := sorted((u for u in shown if u in losses and sum(losses[u][::2])), key=lambda u: -sum(losses[u][::2]))[:3]:
        head += "\n\n🩸 <b>Eng og'ir yo'qotish:</b>\n" + "\n".join(f"{i}. {esc(owners[u]['gang'])} — {num(sent[u])} kishidan {num(sum(losses[u][::2]))} tasi" for i, u in enumerate(hard, 1))

    pool, total = min(INV_POOL_MAX, inv["power"] * INV_POOL_PER_POWER), sum(power.values()) or 1
    hq = await game.get_hq()
    extra, own = dict.fromkeys(rank, "♾ Cheksiz hisob o'ljadan ulush olmaydi: u boshqalarga bo'lindi."), {}
    if win:
        for u in shown:
            gift = pool * .2 / len(shown) + pool * .8 * power[u] / (sum(power[x] for x in shown) or 1)
            if hq["owner_id"] == u:
                gift *= 1.1
            extra[u] = f"🎁 O'ljadan ulush: {money(gift)}, +{INV_XP[0]} obro'"
            rec["yuan"][u], rec["xp"][u] = int(gift), INV_XP[0]
            await reward(u, gift, 0, INV_XP[0])
    else:
        for u in rank:
            extra[u] = f"✨ +{INV_XP[1]} obro' — kurashganingiz uchun"
            rec["xp"][u] = INV_XP[1]
            await reward(u, 0, 0, INV_XP[1])
        rest = [u for u in foe_u if u["hp"] > 0 and not u.get("hero")]
        text, own = await sack(inv, rest if trio or not way else unled(rest), {m["id"] for m in ours}, set(rank), rec, trio)
        await back_to_post("invasion_id=?", inv["id"])          # ko'chasi talonda ketgan bo'lsa, uyga qaytadi (bosqin bekor qilinsa — postiga)
        await heroes.back_to_post()
        home = {x: {m["id"] for m in await db.all(f"SELECT id FROM {x} WHERE status='home'")} for x in ("members", "heroes")}
        rec["guards"] += [[m["id"], m["territory_id"], m["until"]] for m in ours if m["territory_id"] and m["id"] in home["members"]]
        rec["heroes"] += [[h["id"], h["territory_id"], 0] for h in (u["hero"] for u in mates) if h["territory_id"] and h["id"] in home["heroes"]]
        head += "\n\n" + text + ("\n" + await mourn(rec["slain"][gone:]) if rec["slain"][gone:] else "")
    for u in rank:
        for what, k in (("border", 1), ("kill", round(foe_down * power[u] / total))):
            rec["track"].append([u, what, k])
            await track(u, what, k)
    await save(inv["id"], rec)
    for u in rank:
        mine = f"☠️ Halok bo'ldi: {num(losses[u][0])} kishi, 💪 sog' qaytdi: {num(sent[u] - losses[u][0])}" if u in losses else "🩸 Hamma odamingiz sog' qaytdi"
        await msg.notify(bot, u, f"{head}\n\n<b>Sizdan {num(sent[u])} kishi qatnashdi</b>\n{mine}\n" + (f"{' va '.join(heroes.name(x['hero']) for x in mates if x['hero']['user_id'] == u)} ularga yetakchilik qildi\n" if u in leads else "")
                         + (hurt[u] + "\n" if u in hurt else "") + extra[u] + "".join(f"\n\n{x}" for x in own.get(u, [])))
    for r in await db.all("SELECT user_id FROM players WHERE banned=0"):
        u = r["user_id"]
        if u not in power:      # o'zi zarar ko'rgan bo'lsa, xabar albatta boradi
            await (msg.notify if u in own else msg.info)(bot, u, head + "\n\n😶 Siz chegaraga hech kimni yubormadingiz." + "".join(f"\n\n{x}" for x in own.get(u, [])))
    await msg.group_post(bot, head)
    await msg.group_post(bot, epilog, channel=False, quiet=True)


def share_out(units, weights) -> dict:
    """Dushmanni guruhlarga vaznga qarab bo'ladi: {kalit: [jangchilar]}."""
    total, out, i = sum(weights.values()), {}, 0
    if not total:
        return out
    units, acc = random.sample(units, len(units)), 0.0
    for k, w in weights.items():
        acc += len(units) * w / total
        out[k] = units[i:round(acc)]
        i = round(acc)
    return out


async def sack(inv, foes, border, helped, rec, trio=()) -> tuple:
    """Chegara yorildi: omon qolgan dushman ko'chalar va uylarga bo'linib hujum qiladi. Yangilarga va oxirgi ko'chaga tegilmaydi.
    trio — «oxirigacha» shartida shaharga kirgan uchlik a'zolari: yo'ldagi ko'chalarda va Don hududida urishadi.
    (umumiy xabar, {uid: [shaxsiy satrlar]})"""
    o, ts, text, own, trio = opts_of(inv), now(), [], {}, list(trio)
    came = [u["hero"]["key"] for u in trio]
    tell = lambda uid, line: own.setdefault(uid, []).append(line)
    if o["loot"]:
        for r in await db.all("SELECT user_id, CAST(yuan*? AS INTEGER) y FROM players WHERE banned=0 AND boss=0 AND shield_until<?", o["cut"] / 100, ts):
            if r["y"] > 0:
                rec["yuan"][r["user_id"]] = -r["y"]
                tell(r["user_id"], f"💸 Sizdan talangan naqd pul: {money(r['y'])}")
        await db.many("UPDATE players SET yuan=MAX(0, yuan+?) WHERE user_id=?", [(y, u) for u, y in rec["yuan"].items()])
        text.append(f"💸 Hammadan {o['cut']}% naqd pul talandi")
    foes = random.sample(foes, len(foes))
    n = await db.val("SELECT COUNT(*) FROM territories t JOIN players p ON p.user_id=t.owner_id WHERE t.special=0 AND p.shield_until<? AND t.shield_until<?", ts, ts) if o["streets"] else 0
    n = street_quota(o["streets"], n) if n else 0
    to_hq = 0
    if o["hq"] and foes:        # chorrahaga boradiganlar ko'chalar ulushini kamaytirib qo'ymasin
        to_hq = max(1, min(math.ceil(len(foes) * o["hqp"] / 100), len(foes) - n)) if o["home"] or o["streets"] else len(foes)
    hq_squad, foes = foes[:to_hq], foes[to_hq:]
    k = round(len(foes) * o["homep"] / 100) if o["home"] and o["streets"] else len(foes) if o["home"] else 0
    if k and o["streets"]:      # uylarga ketadiganlar ko'chalar ulushini kamaytirib qo'ymasin
        k = max(0, min(k, len(foes) - n))
    people = {r["type"]: r["c"] for r in await db.all("SELECT m.type, COUNT(*) c FROM members m JOIN players p ON p.user_id=m.owner_id WHERE p.banned=0 AND p.boss=0 GROUP BY m.type")}
    if o["streets"]:
        text.append(await sack_streets(o["streets"], foes[k:], helped, rec, tell, trio, hurt(o)))
    if came:
        text.append(saga.march(inv["id"], came, [u["hero"]["key"] for u in trio], o["hq"]))
    if o["hq"]:
        text.append(await seize_hq(inv, people, hq_squad, rec, tell, trio))
    if o["home"]:
        text.append(await sack_homes(foes[:k], border | {g[0] for g in rec["guards"]}, helped, tell))
    return "🔥 <b>Shahar talandi!</b>\n" + "\n".join(text) if text else "Dushman shaharga tegmay qaytib ketdi.", own


async def seize_hq(inv, people, squad, rec, tell, trio=()) -> str:
    """Dushman Don hududiga keladi: avval qo'riqchilari bilan urishadi, yengsagina egallaydi. G'olib bosqinchi Don hududini egallaydi va shahardagi hamma odamning «gar» foizicha o'z odamini qo'yadi.
    O'yinchilarning odami kamaymaydi: soni va turlari shunga qarab hisoblanadi, xolos."""
    units = {u: round(people.get(u, 0) * opts_of(inv)["gar"] / 100) for u in UNIT_ORDER}
    if not sum(units.values()):
        units[UNIT_ORDER[0]] = 1
    hq = await game.get_hq()
    await game.settle(hq)
    hq = await game.get_hq()
    posts = {x: await db.all(f"SELECT id, until FROM {x} WHERE status='guard' AND territory_id=?", hq["id"]) for x in ("members", "heroes")}
    blood, had, held = "", len(posts["members"]), game.garrison(hq)
    crowd = " va ".join(([f"{num(len(squad))} kishi"] if squad or not trio else []) + ([hero_names(u["hero"]["key"] for u in trio)] if trio else []))
    bye = f" {hero_names(u['hero']['key'] for u in trio)}: kuchi shu yerda tugadi." if trio else ""
    squad = squad + list(trio)
    if not squad:
        return f"🎩 <b>{DON_STREET[1]}</b>ga yetib borishga dushmanning kuchi qolmadi" + (": taxt o'z egasida" if hq["owner_id"] or held else "")
    if hq["owner_id"]:
        won, blood = await street_fight(hq, squad, tell, rec)
        if won:
            await moved(rec, hq["id"], posts)
            tell(hq["owner_id"], f"🎩 <b>Taxtni saqlab qoldingiz!</b> {esc(inv['don'])} {crowd} bilan {DON_STREET[1]}ga bostirib keldi, qo'riqchilaringiz uni qaytardi.{blood}{bye}")
            return f"🎩 {esc(inv['don'])} <b>{DON_STREET[1]}</b>ga {crowd} bilan bostirib keldi, lekin qo'riqchilar uni qaytardi!{bye} Taxt saqlanib qoldi"
        hq = await game.get_hq()
    elif held:          # taxtda Kisaki yoki oldingi bosqinchi: o'z odamlari bilan haqiqiy jang qiladi
        who = "Kisaki" if held.get("kis") else esc(held["don"])
        if await keep_throne(hq, held, squad, rec):
            if held.get("kis"):
                await book.add("kis", stage="held", gang=inv["don"], n=len(men(squad)), iid=inv["id"])
            return f"🎩 {esc(inv['don'])} <b>{DON_STREET[1]}</b>ga {crowd} bilan bostirib keldi, lekin {who} uni jangda yengdi!{bye} Taxtda hamon {who}"
    old = await db.one("SELECT id FROM don_log WHERE until IS NULL ORDER BY id DESC LIMIT 1")
    rec["hq"] = {"inv": inv["id"], "was": hq["garrison"], "log": old["id"] if old else 0, "decree": await db.get_setting("don_decree", "") or "",
                 "kis": await kisaki.state() if held and held.get("kis") else None}          # bekor qilinsa, uning hikoyasi ham qaytadi
    if hq["owner_id"]:
        rec["streets"].append({k: hq[k] for k in ("owner_id", "level", "barricade_level", "barricade_hp", "pending", "food_pending")}
                              | {"tid": hq["id"], "damage": hq["damage"] - rec["damage"].pop(hq["id"], [0])[0], "sure": 1})
        tell(hq["owner_id"], f"🎩 <b>Siz endi Don emassiz!</b> {esc(inv['don'])} {DON_STREET[1]}ni " + ("jang bilan" if had else "qo'riqchisi yo'qligi uchun jangsiz") + f" egalladi.{blood} Urushda taxtni qaytarib oling!")
    await game.release_guards(hq["id"])
    await moved(rec, hq["id"], posts)
    await db.run("UPDATE territories SET owner_id=NULL, pending=0, food_pending=0, shield_until=0, barricade_hp=0, weak_until=0, garrison=? WHERE id=?",
                 json.dumps({"inv": inv["id"], "don": inv["don"], "city": inv["city"], "units": units}), hq["id"])
    await db.run("UPDATE don_log SET until=? WHERE until IS NULL", now())
    await db.set_setting("don_decree", "")
    return (f"🎩 {esc(inv['don'])} <b>{DON_STREET[1]}</b>ni " + (f"{num(had)} qo'riqchini yengib " if hq["owner_id"] and had else "") + f"egalladi va himoyaga <b>{num(sum(units.values()))} kishi</b> qo'ydi: {game.count_str(units)}. "
            + (f"{hero_names(u['hero']['key'] for u in trio)} ishini tugatib, shahardan ketdi: taxtni ular qo'riqlamaydi. " if trio else "") + (f"U yerda turgan {who} jangda yengildi. " if held else "Tokio Donsiz qoldi! ") + "Urush paytida uni yengib ozod qilgan sardor yangi Don bo'ladi")


async def keep_throne(hq, held, squad, rec) -> bool:
    """Chorrahadagi begona xo'jayin (Kisaki yoki oldingi bosqinchi) yangi dushman bilan urishadi. Yutsa, yiqilganlari safdan chiqadi; yengilsa, o'rnini bosqinchi oladi."""
    mine = (await game.defenders(hq))[0]
    won = bool(mine) and game.simulate([squad, mine])[0] == 1
    alive = game.count_members([u for u in mine if u["hp"] > 0 and not u.get("hero")])
    if not won or not sum(alive.values()):
        return False
    rec["kept"] = {"inv": held["inv"], "fell": {u: n - alive.get(u, 0) for u, n in held["units"].items() if n > alive.get(u, 0)}}        # bekor qilinsa, qaytadi
    await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps(held | {"units": alive}), hq["id"])
    return True


@db.whole
async def liberate(bot):
    """Admin bosqinchilarni Don hududidan chiqaradi: taxtga eng kuchli sardor o'tiradi."""
    from . import season
    await db.run("UPDATE territories SET garrison='' WHERE special=1")
    await db.set_setting("don_from", 0)
    await season.ensure_don(bot)


async def return_throne(rec) -> None:
    """Bosqin bekor qilindi: bosqinchilar ketadi, eski Don hukmronligi uzilmagandek davom etadi."""
    h, k, hq = rec.get("hq"), rec.get("kept"), await game.get_hq()
    g = game.garrison(hq)
    if k and g and g["inv"] == k["inv"]:          # taxtni saqlab qolgan jangda yiqilganlari ham qaytadi
        await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps(g | {"units": {u: g["units"].get(u, 0) + k["fell"].get(u, 0) for u in UNIT_ORDER if g["units"].get(u, 0) + k["fell"].get(u, 0)}}), hq["id"])
    if not h:
        return
    if g and g["inv"] == h["inv"]:
        await db.run("UPDATE territories SET garrison=? WHERE id=?", h["was"], hq["id"])
        if h.get("kis") and not await kisaki.state():       # hikoyasi shu bosqin sabab uzilgan edi: davom etadi
            await kisaki.save(h["kis"])
    if h["log"] and hq["owner_id"] and hq["owner_id"] == await db.val("SELECT user_id FROM don_log WHERE id=?", h["log"]):
        await db.run("UPDATE don_log SET until=? WHERE until IS NULL AND id!=?", now(), h["log"])
        await db.run("UPDATE don_log SET until=NULL WHERE id=?", h["log"])
        await db.set_setting("don_decree", h["decree"])


def hurt(o) -> tuple:
    """Ko'chalar zarari, foizda: (yordam berganlarniki — ikki baravar kam, bermaganlarniki)."""
    return o["dmg"] // 2, o["dmg"]


def street_part(pick) -> float:
    """Manfiy tanlov — shahar ko'chalarining qancha ulushi."""
    return INV_STREETS if pick == -1 else -pick / 100


def street_quota(pick, n) -> int:
    """Nechta ko'chaga hujum bo'ladi: musbat son — aynan shuncha, manfiy — shahar ko'chalarining ulushi."""
    return pick if pick > 0 else math.ceil(n * street_part(pick))


async def sack_streets(limit, foes, helped, rec, tell, trio=(), harm=INV_DAMAGE) -> str:
    ts = now()
    single = {r["owner_id"] for r in await db.all("SELECT owner_id FROM territories WHERE owner_id IS NOT NULL GROUP BY owner_id HAVING COUNT(*)<2")}
    for t in await db.all("SELECT t.* FROM territories t JOIN players p ON p.user_id=t.owner_id WHERE p.shield_until<? AND t.shield_until<?", ts, ts):     # himoyadagi to'da va bozorda olingan ko'chaga tegilmaydi
        if t["owner_id"] in single:     # bitta ko'chasi borga umuman tegilmaydi
            continue
        await game.settle(t)        # zarar faqat bundan keyingi daromadni kamaytirsin
        dmg = min(MAX_DAMAGE, t["damage"] + harm[0 if t["owner_id"] in helped else 1])
        rec["damage"][t["id"]] = [dmg - t["damage"], t["owner_id"]]
        await db.run("UPDATE territories SET damage=? WHERE id=?", dmg, t["id"])
    owned = await db.all("SELECT t.*, EXISTS(SELECT 1 FROM members m WHERE m.territory_id=t.id AND m.status='guard') g "
                         "FROM territories t JOIN players p ON p.user_id=t.owner_id "
                         "WHERE t.special=0 AND p.shield_until<? AND t.shield_until<? AND NOT EXISTS (SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) "
                         "ORDER BY RANDOM()", ts, ts)
    owned.sort(key=lambda t: (t["owner_id"] in helped, t["g"]))     # avval yordam bermaganlarning qo'riqchisiz ko'chalari
    left_, picked = {}, []
    for t in owned:
        left_[t["owner_id"]] = left_.get(t["owner_id"], 0) + 1
    limit = min(len(foes), street_quota(limit, len(owned)))
    for t in owned:
        if len(picked) >= limit:
            break
        if left_[t["owner_id"]] >= 2:
            left_[t["owner_id"]] -= 1
            picked.append(t)
    lost = held = 0
    posted = {r["t"]: r["c"] for r in await db.all("SELECT territory_id t, COUNT(*) c FROM members WHERE status='guard' GROUP BY 1")} if trio else {}
    way = sorted((t["id"] for t in picked if posted.get(t["id"])), key=lambda i: -posted[i])[:INV_WAY]          # uchlikning chorrahagacha yo'li
    for t, squad in zip(picked, share_out(foes, {t["id"]: 1 for t in picked}).values()):
        posts = {x: await db.all(f"SELECT id, until FROM {x} WHERE status='guard' AND territory_id=?", t["id"]) for x in ("members", "heroes")}
        boss = list(trio) if t["id"] in way else []
        won, blood = await street_fight(t, squad + boss, tell, rec)
        if boss:
            trio[:] = tire(trio)
            blood += f" 👣 Ular orasida {hero_names(u['hero']['key'] for u in boss)} ham bor edi."
        name = esc(game.tname(t))
        if won:
            held += 1
            tell(t["owner_id"], f"🛡 <b>{name}</b>: qo'riqchilaringiz {len(squad)} bosqinchini qaytardi!{blood}")
            await moved(rec, t["id"], posts)
            continue
        lost += 1
        rec["streets"].append({k: t[k] for k in ("owner_id", "level", "barricade_level", "barricade_hp", "pending", "food_pending")}
                              | {"tid": t["id"], "damage": t["damage"] - rec["damage"].pop(t["id"], [0])[0], "sure": 1})
        rec["market"] += [list(m.values()) for m in await db.all("SELECT territory_id, seller, price, created FROM market WHERE territory_id=?", t["id"])]
        await game.free_territory(t["id"])
        await moved(rec, t["id"], posts)
        await db.run("UPDATE territories SET open=1 WHERE id=?", t["id"])
        tell(t["owner_id"], f"🔥 Bosqinchilar <b>{name}</b>ni sizdan tortib oldi va tashlab ketdi.{blood} Endi u egasiz — urushda qaytarib oling!")
    return f"🏚 Ko'chalar zararlandi, {len(picked)} tasiga hujum bo'ldi: {lost} ta ko'cha egasiz qoldi" + (f", {held} tasini qo'riqchilar saqlab qoldi" if held else "")


async def moved(rec, tid, posts):
    """Bosqin tufayli postidan ketgan sog' qo'riqchilar va personaj: bekor qilinsa, joyiga qaytadi."""
    for x, rows in posts.items():
        gone = {m["id"] for m in await db.all(f"SELECT id FROM {x} WHERE id IN (SELECT value FROM json_each(?)) AND status IN ('home','rest')", json.dumps([m["id"] for m in rows]))}
        rec["guards" if x == "members" else "heroes"] += [[m["id"], tid, m["until"]] for m in rows if m["id"] in gone]


async def street_fight(t, squad, tell, rec) -> tuple:
    """Bosqinchilar guruhi ko'cha qo'riqchilari bilan urishadi: (ko'cha saqlandimi, yo'qotish matni). Qo'riqchisiz ko'cha jangsiz ketadi."""
    mine, _, owners, _ = await game.defenders(t, weak=False)
    if not mine:
        return False, ""
    foe_pw, my_pw = game.side_power(squad), game.side_power(mine)
    won = False
    if t["barricade_hp"] > 0:
        broken, dealt, k = game.siege(squad, t["barricade_hp"])
        for u in random.sample(men(squad), min(k, len(men(squad)))):
            u["hp"] = 0
        rec["bars"][t["id"]] = dealt
        await db.run("UPDATE territories SET barricade_hp=MAX(0, barricade_hp-?) WHERE id=?", dealt, t["id"])
        won = not broken or not any(u["hp"] > 0 for u in squad)
    if not won:
        won = game.simulate([squad, mine])[0] == 1
    lost = await game.handle_wounded([u for u in mine if u["hp"] <= 0 and not u.get("hero")], False, game.death_rate(my_pw, foe_pw, won))
    for uid, line in (await heroes.after_battle(faced(mine, squad), rec)).items():
        tell(uid, line)
    for uid, r in lost.items():
        if uid != t["owner_id"]:
            tell(uid, f"🤝 {esc(game.tname(t))} ko'chasidagi yigitlaringiz bosqinchilar bilan urishdi: {game.loss_text(r)}")
    return won, f" 🩸 {game.loss_text(lost[t['owner_id']])}." if t["owner_id"] in lost else ""


async def sack_homes(foes, border, helped, tell) -> str:
    """Ommaviy qirg'in: qo'riqchisini ham uyiga yig'ib olib berkinganlar ham jang qiladi, lekin tayyor bo'lmagani uchun kuchining bir qismi bilan."""
    gangs = {}
    for m in await db.all("SELECT m.* FROM members m JOIN players p ON p.user_id=m.owner_id "
                          "WHERE m.status='home' AND p.banned=0 AND p.boss=0 AND p.shield_until<?", now()):
        if m["id"] not in border:       # chegarada yoki ko'chada jang qilib qaytganlarga ikkinchi marta tegilmaydi
            gangs.setdefault(m["owner_id"], []).append(m)
    squads = share_out(foes, {u: sum(game.unit_power(m["type"]) for m in ms) * (INV_HELPED if u in helped else 1) for u, ms in gangs.items()})
    hit = down_all = dead_all = 0
    for uid, squad in squads.items():
        if not squad:
            continue
        p = await game.get_player(uid)
        men = [game.make_unit(m, 1.0, p) for m in gangs[uid]]
        for u in men:
            u["mult"] *= INV_SURPRISE
            u["hp"] *= INV_SURPRISE
            u["max"] *= INV_SURPRISE
        foe_pw, my_pw = game.side_power(squad), game.side_power(men)
        won = game.simulate([squad, men])[0] == 1
        down = [u for u in men if u["hp"] <= 0]
        total = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=?", uid)
        down = down[:max(0, total - INV_KEEP)]
        r = (await game.handle_wounded(down, False, game.death_rate(my_pw, foe_pw, won))).get(uid, (0, 0, 0))
        hit += 1
        down_all += len(down)
        dead_all += r[0] + r[2]
        tell(uid, f"🏠 <b>Uyingizga {len(squad)} bosqinchi bostirib kirdi!</b> Uyda {num(len(men))} kishi edi, jangga tayyor emasdi. "
                  + ("Ularni quvib chiqardingiz." if won else "Ularni to'xtata olmadingiz.") + f"\n🩸 {game.loss_text(r, len(men) - len(down))}")
    return (f"🏠 {hit} ta to'daning uyiga bostirib kirildi: {num(down_all)} kishi yiqildi, {num(dead_all)} tasi qaytmaydi" if hit
            else "🏠 Uylarga yetib borishga dushmanning kuchi qolmadi")


@db.whole
async def add_foe_heroes(bot, inv):
    """Yengilmas uchlik qo'shilishidan oldin boshlangan bosqin: Don ularni yo'lda yollaydi (bir marta)."""
    raw, c = json.loads(inv["opts"] or "{}"), units_of(inv)
    if "zl" in raw:
        return
    raw.update(heroes=list(INV_TRIO), zl=await next_zl())
    inv["opts"], inv["power"] = json.dumps(raw), foe_power(c, raw.get("bike", ""), raw["heroes"], raw["zl"])
    await db.run("UPDATE invasion SET opts=?, power=? WHERE id=?", inv["opts"], inv["power"], inv["id"])
    await announce(bot, f"💼 <b>DON UCHLIKNI YOLLADI!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) katta pul to'lab, {hero_names(INV_TRIO)} uchligini yoniga oldi.\n\n"
                        + clock(inv) + "\n\n" + await summary(inv))


async def tick(bot):
    await msg.store()
    await step(bot)


@db.whole
async def step(bot):
    inv = await current()
    if not inv:
        return
    with msg.about(inv["id"]):
        if inv["arrive_at"] > now():
            await add_foe_heroes(bot, inv)
        if fight_end(inv) <= now():
            await resolve(bot, inv)
        elif inv["arrive_at"] <= now():
            if not inv["fight"]:
                await clash_start(bot, inv)
            else:
                await db.each("bosqin hikoyasi", [inv], lambda r: saga.tick(bot, r), saga.skip)
                await db.each("jang jurnali", [inv], lambda r: front.tick(bot, r), front.skip)
        else:
            await remind(bot, inv)


# ------------------------------------------------------------------ bosqinni bekor qilish: hammasi asliga qaytadi
def blank(src, at) -> dict:
    """Bosqin yozuvi: nima, kimdan, qancha ketgani."""
    return {"v": 2, "src": src, "at": at, "yuan": {}, "dead": [], "hurt": [], "guards": [], "heroes": [], "market": [], "damage": {}, "bars": {}, "streets": [], "slain": [], "zan": [], "hq": None, "xp": {}, "track": []}


async def save(iid, rec):
    await db.run("INSERT OR REPLACE INTO inv_undo(inv_id, data) VALUES(?,?)", iid, json.dumps(rec))


async def undoable(iid=None) -> list:
    """Oqibatini qaytarish mumkin bo'lgan bosqinlar, yangisi birinchi (iid — faqat shunisi)."""
    return await db.all("SELECT * FROM invasion i WHERE done=1 AND arrive_at>? AND id=COALESCE(?, id) AND (result='lose' OR result='win' "
                        "AND EXISTS(SELECT 1 FROM inv_undo u WHERE u.inv_id=i.id)) ORDER BY id DESC LIMIT 3", now() - INV_UNDO_DAYS * 86400, iid)


async def record(inv):
    """Bosqin yozuvi. Eski versiyadagi bosqin yozuvsiz qolgan — u kuzatuv, janglar tarixi va baza nusxasidan tiklanadi."""
    raw = await db.val("SELECT data FROM inv_undo WHERE inv_id=?", inv["id"])
    rec = json.loads(raw) if raw else None
    if inv["result"] == "lose" and (not rec or rec["src"] == "hist" or rec["src"] == "base" and rec.get("v") != 2):      # nusxa keyin qo'yilgan bo'lishi mumkin
        new = await rebuild(inv)
        if rec and rec["src"] == "base" and new["src"] != "base":       # nusxa ustidan yozilib ketgan, lekin undan o'qilgani saqlangan
            new.update(src="base", streets=rec["streets"], dead=rec["dead"])
        by_hand = {s["tid"]: s["owner_id"] for s in rec["streets"] if s.get("hand")} if rec else {}
        for s in new["streets"]:
            if s["tid"] in by_hand:
                s.update(owner_id=by_hand[s["tid"]], sure=1, hand=1)
            s["pending"], s["food_pending"] = await unpaid(s, inv["arrive_at"])
        if rec and not new["yuan"]:         # kuzatuv yozuvlari bir haftadan keyin o'chadi
            new["yuan"] = rec["yuan"]
            new["xp"], new["track"] = rec.get("xp") or new["xp"], rec.get("track") or new["track"]
        rec = new
        await save(inv["id"], rec)
    if rec:
        if "xp" not in rec:         # bu yangilanishdan oldingi yozuv: obro' va hisoblagichlar unda yo'q
            mine = list(rec["yuan"]) if inv["result"] == "win" else [r["user_id"] for r in await gains(inv) if r["x"] > 0]
            rec = rec | {"xp": dict.fromkeys(mine, INV_XP[inv["result"] != "win"]), "track": [[int(u), "border", 1] for u in mine]}
        rec = blank(rec["src"], rec["at"]) | rec
        for k in ("yuan", "damage", "bars", "xp"):
            rec[k] = {int(x): v for x, v in rec[k].items()}
        rec["damage"] = {t: v if isinstance(v, list) else [v, None] for t, v in rec["damage"].items()}
        hq = (await game.get_hq())["id"]
        for s in rec["streets"]:        # ketgan ko'chaning to'sig'i jangdan oldingi holicha yozilgan, Don hududiniki — jangdan keyingi
            hp = rec["bars"].pop(s["tid"], 0)
            if s["tid"] == hq:
                s["barricade_hp"] += hp
        rec["hurt"] = [m if isinstance(m, list) else [m, None, None] for m in rec["hurt"]]
        rec["dead"] = [(m + [None, None, 0][len(m) - 2:])[:5] for m in rec["dead"]]
    return rec


async def lenders() -> set:
    """Vaqtincha odam olganlar. Bitim tugagan bo'lsa, ular qaytmaydi."""
    s = json.loads(await db.get_setting("kisaki") or "null")
    return {r["user_id"] for r in await db.all("SELECT user_id FROM kisaki_deals WHERE state='in'")} if s and s["stage"] != "throne" else set()


@db.tagged("admin")
@db.whole
async def give_missed(bot):
    """Bir martalik: 2026-12-29 dagi bosqin bekor qilinganda vaqtincha berilgan odamlarning halok bo'lgani qaytmay qolgan edi."""
    if await db.get_setting("lent_back"):
        return
    await db.set_setting("lent_back", 1)
    inv = await db.one("SELECT arrive_at FROM invasion WHERE result='off' AND arrive_at BETWEEN 1798530000 AND 1798551000 ORDER BY id DESC LIMIT 1")
    s = json.loads(await db.get_setting("kisaki") or "null")
    if not inv:
        return
    from .kisaki import face
    from .raiders import compose
    for d in await db.all("SELECT user_id, got FROM kisaki_deals WHERE user_id IN (SELECT value FROM json_each(?))", json.dumps(list(await lenders()))):
        uid, all_ = d["user_id"], round(s["men"] * face(s)["mul"][0])
        gone = all_ * d["got"] // KIS_PARTS - await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=1", uid)
        n = min(gone, await db.val("SELECT n FROM counters WHERE user_id=? AND period=? AND event='dead'", uid, f"d:{progress.day_key(inv['arrive_at'])}") or 0)
        if n > 0:
            for u, k in compose(n).items():
                await game.add_members(uid, u, k, secret=1)
            await uncount(uid, "dead", n, inv["arrive_at"])
            await msg.notify(bot, uid, f"👥 Bekor qilingan bosqinda halok bo'lgan yana {num(n)} kishi safingizga qaytdi.")


async def startup(bot=None):
    await db.run("DELETE FROM inv_msgs WHERE at<?", now() - 2 * 86400)
    await db.run("DELETE FROM inv_undo WHERE inv_id IN (SELECT id FROM invasion WHERE arrive_at<?)", now() - INV_UNDO_DAYS * 86400)
    for r in await db.all("SELECT id FROM invasion WHERE result='off' AND id IN (SELECT inv_id FROM inv_msgs)"):
        await msg.erase(bot, r["id"])           # xabarlarini o'chirib ulgurmay bot to'xtagan edi
    for inv in await undoable():
        try:
            await record(inv)
        except Exception:
            log.exception("invasion.startup")


def old_base(inv, season):
    """Baza yonidagi nusxalar ichidan bosqindan oldingi eng yangisi: ko'chalar va odamlar (None — topilmadi)."""
    import glob
    import os
    import sqlite3
    from urllib.parse import quote
    from .config import DB_PATH
    best = None
    if DB_PATH == ":memory:":
        return None
    home = os.path.dirname(os.path.abspath(DB_PATH))
    for path in {*glob.glob(os.path.join(home, "*.db*")), *glob.glob(os.path.join(home, "*.backup*"))}:
        if os.path.abspath(path) == os.path.abspath(DB_PATH) or path.endswith(("-wal", "-shm", "-journal")):
            continue
        c = None
        try:
            c = sqlite3.connect(f"file:{quote(path)}?mode=ro&immutable=1", uri=True)
            c.row_factory = sqlite3.Row
            at = c.execute("SELECT MAX(last_seen) FROM players").fetchone()[0] or 0
            r = c.execute("SELECT done FROM invasion WHERE id=?", (inv["id"],)).fetchone()
            s = c.execute("SELECT value FROM settings WHERE key='season_no'").fetchone()
            if (r and r["done"]) or not 0 < at < inv["arrive_at"] or str(s["value"] if s else 1) != str(season) or (best and best["at"] >= at):
                continue
            best = {"at": at, "terr": {t["id"]: dict(t) for t in c.execute("SELECT * FROM territories")},
                    "men": [tuple(m) for m in c.execute("SELECT id, owner_id, type FROM members")]}
        except sqlite3.Error:
            continue
        finally:
            if c:
                c.close()
    return best


def guess(n, power) -> list:
    """Halok bo'lganlarning turi noma'lum: soni va umumiy kuchi to'g'ri keladigan tarkib."""
    if n <= 0:
        return []
    kinds = sorted(UNITS, key=game.unit_power)
    avg = power / n
    for a, b in zip(kinds, kinds[1:]):
        lo, hi = game.unit_power(a), game.unit_power(b)
        if avg <= hi or b == kinds[-1]:
            k = min(n, max(0, round(n * (avg - lo) / (hi - lo))))
            return [b] * k + [a] * (n - k)


async def worth(uid, s, hours) -> tuple:
    """Ko'cha shuncha soatda egasiga keltiradigan (yuan, oziq)."""
    p = await game.get_player(uid)
    t = await game.get_territory(s["tid"]) | {"level": s["level"], "damage": s["damage"]}
    k = hours * (1 + VIP_INCOME_BONUS if game.is_vip(p) else 1) * (1 + await girls.boost(uid))
    return game.rate(t) * k, game.food_rate(t) * k


async def unpaid(s, at) -> tuple:
    """Eski bosqinda ko'cha bilan birga ketgan yig'ilmagan daromad: oxirgi yig'ishdan bosqingacha."""
    if not s["owner_id"] or not await game.get_player(s["owner_id"]):
        return 0, 0
    cap = VIP_CAP_HOURS if game.is_vip(await game.get_player(s["owner_id"])) else INCOME_CAP_HOURS
    h = await db.val("SELECT MAX(hour) FROM flow WHERE user_id=? AND src='income' AND yin>0 AND hour<=?", s["owner_id"], at // 3600)
    got = await db.val("SELECT MAX(arrive_at) FROM attacks WHERE territory_id=? AND attacker_id=? AND result IN ('att','free') AND arrive_at<?", s["tid"], s["owner_id"], at)
    since = max(at - cap * 3600, min(at, (h + 1) * 3600) if h else 0, got or 0)
    return await worth(s["owner_id"], s, (at - since) / 3600)


async def gains(inv) -> list:
    """Kuzatuv yozuvidan: shu bosqinda kim qancha pul yo'qotgan va obro' olgan."""
    at = inv["arrive_at"]
    later = await db.val("SELECT MIN(arrive_at) FROM invasion WHERE id>? AND result IN ('win','lose')", inv["id"]) or now() + 7200      # keyingi bosqin talagani aralashmasin
    return await db.all("SELECT user_id, SUM(yout) y, SUM(xp) x FROM flow WHERE src='inv' AND hour>=? AND (hour=? OR hour<?) GROUP BY user_id",
                        at // 3600, at // 3600, later // 3600)


async def rebuild(inv) -> dict:
    """Yozuvsiz (eski) mag'lubiyat oqibatini tiklaydi."""
    at = inv["arrive_at"]
    base = old_base(inv, await game.season_no())
    flow = await gains(inv)
    helped = {r["user_id"] for r in flow if r["x"] > 0}
    rec = blank("base" if base else "hist", at) | {"yuan": {r["user_id"]: -r["y"] for r in flow if r["y"] > 0},
                                                   "xp": dict.fromkeys(helped, INV_XP[1]), "track": [[u, "border", 1] for u in helped]}
    # talon paytida hamma ko'chaning hisobi yangilangan: egasiz qolganlarida o'sha vaqt muhrlanib qolgan
    hit = await db.val("SELECT MIN(last_tick) FROM territories WHERE last_tick>=?", at) or at
    gone = {t["id"] for t in await db.all("SELECT id FROM territories WHERE owner_id IS NULL AND open=1 AND special=0 AND last_tick BETWEEN ? AND ?", hit, hit + 90)}
    again = {r["territory_id"] for r in await db.all("SELECT DISTINCT territory_id FROM attacks WHERE result='free' AND arrive_at>=?", at)} - gone
    # soatlik kuzatuv yozuvi soat ichida yangilanib boradi: bosqin aks etgan birinchi soatni topamiz, bo'lmasa — hozirgi holat
    from . import watch
    hours = {}
    for r in await db.all("SELECT user_id, hour, streets, people, power FROM snap WHERE hour>=? AND hour<=?", hit // 3600 - 24, hit // 3600 + 24):
        hours.setdefault(r["hour"], {})[r["user_id"]] = r
    before = hours.get(max((h for h in hours if h < hit // 3600), default=None), {})
    live = await watch.state()
    for after in [hours[h] for h in sorted(hours) if h >= hit // 3600] + [live]:
        if 2 * sum(max(0, b["streets"] - after[u]["streets"]) for u, b in before.items() if u in after) >= max(1, len(gone)):
            break
    drop = lambda uid, col: before[uid][col] - after[uid][col] if uid in before and uid in after else None
    # egasiz ko'cha sahifasini kimdir ochgan bo'lsa, muhr yangilanib ketadi — bundaylar soni to'g'ri kelsagina qo'shiladi
    maybe = {t["id"] for t in await db.all("SELECT id FROM territories WHERE owner_id IS NULL AND open=1 AND special=0 AND last_tick>?", hit)} - gone - again
    extra = []
    for tid in sorted(gone | again | maybe):
        old = base["terr"].get(tid) if base else None
        cap = await db.one("SELECT attacker_id, arrive_at FROM attacks WHERE territory_id=? AND result IN ('att','free') AND arrive_at<? "
                           "ORDER BY arrive_at DESC, id DESC LIMIT 1", tid, at)
        owner = cap["attacker_id"] if cap and (not base or cap["arrive_at"] > base["at"]) else old["owner_id"] if old else None
        if owner is None and tid not in gone:
            continue            # bosqingacha ham egasiz edi
        s = ({"tid": tid, "owner_id": owner, "pending": 0, "food_pending": 0, "sure": 0}
             | ({k: old[k] for k in ("level", "damage", "barricade_level", "barricade_hp")} if old and old["owner_id"] else
                {"level": 1, "damage": 0, "barricade_level": 0, "barricade_hp": 0}))
        (extra if tid in maybe else rec["streets"]).append(s)
    rec["drops"] = [[u, d] for u in before if (d := drop(u, "streets") or 0) > 0]       # egasi topilmaganlar uchun maslahat
    for uid in {s["owner_id"] for s in rec["streets"] + extra} - {None}:
        mine, more = ([s for s in x if s["owner_id"] == uid] for x in (rec["streets"], extra))
        d = drop(uid, "streets")
        for s in mine:
            s["sure"] = int(len(mine) == d or bool(base) and (d is None or len(mine) < d))
        if d is not None and len(mine) < d:
            for s in more:
                s["sure"] = int(len(mine) + len(more) == d and after is not live)     # hozirgi holatda keyin tashlab ketilgani ham sanaladi
            rec["streets"] += more
    # zarar hamma ko'chaga tushgan; keyin ta'mirlanganlari uchun pul qaytadi, shuning uchun ular ham yoziladi
    took = {r["territory_id"] for r in await db.all("SELECT DISTINCT territory_id FROM attacks WHERE result IN ('att','free') AND arrive_at>=?", at)}
    for t in await db.all("SELECT t.id, t.owner_id, t.damage FROM territories t JOIN players p ON p.user_id=t.owner_id WHERE p.shield_until<?", at):
        old = base["terr"].get(t["id"]) if base else None
        if t["id"] not in took and (t["damage"] or old and old["owner_id"] == t["owner_id"]):
            rec["damage"][t["id"]] = [hurt(opts_of(inv))[0 if t["owner_id"] in helped else 1], t["owner_id"]]
    rec["hurt"] = [[m["id"], None, None] for m in await db.all("SELECT id FROM members WHERE status='hospital' AND until BETWEEN ? AND ?",
                                                               hit + HOSPITAL_HOURS * 3600, hit + HOSPITAL_HOURS * 3600 + 90)]
    # chegarada halok bo'lganlar. Nusxa bor: undagi, hozir esa yo'q odamlar. Nusxa yo'q: o'sha soatda kamaygan odam va kuchga qarab
    day = progress.day_key(at)
    alive = {r["id"] for r in await db.all("SELECT id FROM members")} if base else set()
    for uid in helped:
        n = drop(uid, "people") or 0
        if not base:
            rec["dead"] += [[uid, t, None, None] for t in guess(n, drop(uid, "power") or 0)]
            continue
        miss = [t for i, o, t in base["men"] if o == uid and i not in alive]
        fought = await db.val("SELECT 1 FROM attacks WHERE ? IN (attacker_id, defender_id) AND done=1 AND arrive_at>=? LIMIT 1", uid, base["at"])
        if not fought and day in (progress.day_key(base["at"]), progress.day_key(base["at"] + 3600)):     # shu kuni boshqa jangi yo'q: hisoblagich aniq
            n = max(n, await db.val("SELECT n FROM counters WHERE user_id=? AND period=? AND event='dead'", uid, f"d:{day}") or 0)
        rec["dead"] += [[uid, t, None, None] for t in random.sample(miss, max(0, min(len(miss), n)))]
    return rec


def lost_value(s, t) -> int:
    """Qaytarib bo'lmagan ko'cha o'rniga beriladigan pul: joyi, darajasi va to'sig'i."""
    return game.territory_value(t | {"level": s["level"]}) + sum(BARRICADE[l]["cost"] for l in range(1, s["barricade_level"] + 1))


def rebuilt(s, t) -> float:
    """Ko'chasini o'zi qaytarib olib, qayta qurganga ketgan pul: eski darajasi va to'sig'i tiklangach, u behuda ketgan bo'lib qoladi."""
    if t["special"]:            # Don hududining faqat to'sig'i buziladi, darajasi qoladi
        return min(t["barricade_hp"], s["barricade_hp"]) * BARRICADE_REPAIR_PER_HP
    return (sum(UPGRADE_COST[l] for l in range(2, min(t["level"], s["level"]) + 1))
            + sum(BARRICADE[l]["cost"] for l in range(1, min(t["barricade_level"], s["barricade_level"]) + 1)))


async def plan(rec, take=False) -> dict:
    """Nimalar qaytishini oldindan hisoblaydi: ko'chalar va pul bilan qoplanadigan zararlar. {uid: [yuan, oziq]}"""
    at, ts, have = rec["at"], now(), {}
    out = {"streets": [], "income": {}, "fix": {}, "heal": {}, "value": {}}

    def add(box, uid, y, f=0):
        x = out[box].setdefault(uid, [0, 0])
        x[0] += y
        x[1] += f

    async def count(uid):
        if uid not in have:
            have[uid] = await game.territory_count(uid)
        return have[uid]

    for s in rec["streets"]:
        if s.get("hand") and not s["owner_id"]:
            continue            # admin «egasiz qolsin» degan
        t = await game.get_territory(s["tid"])
        uid, rival = s["owner_id"], t["owner_id"]
        p = await game.get_player(uid) if uid else None
        why = ("egasi noma'lum" if not uid else "egasi o'yinda yo'q" if not p or p["banned"] else
               "boshqa to'da olib qo'ygan" if rival not in (None, uid) and not take else
               "egasining hududlari to'la" if rival != uid and not t["special"] and await count(uid) >= MAX_TERRITORIES else "")
        out["streets"].append((s, t, p, why))
        if not p or p["banned"]:
            continue
        end = ts
        if rival == uid:        # o'zi qaytarib olgan: daromad faqat o'sha paytgacha to'xtagan
            end = await db.val("SELECT MIN(arrive_at) FROM attacks WHERE territory_id=? AND attacker_id=? AND result='free' AND arrive_at>=?", t["id"], uid, at) or at
            if end > at:
                add("fix", uid, rebuilt(s, t))
        y, f = await worth(uid, s, max(0, end - at) / 3600)
        if why or rival == uid:                 # ko'cha bilan ketgan, hali yig'ilmagan daromad
            y, f = y + s["pending"], f + s["food_pending"]
        add("income", uid, y, f)
        if why:
            if not t["special"]:        # taxt pul bilan qoplanmaydi
                add("value", uid, lost_value(s, t))
        elif rival != uid:
            have[uid] = await count(uid) + 1
            if rival:
                have[rival] = await count(rival) - 1
    fixed = {r["user_id"]: r["h"] for r in await db.all("SELECT user_id, MIN(hour) h FROM flow WHERE src='build' AND yout>0 AND hour>=? GROUP BY user_id", at // 3600)}
    for tid, (d, uid) in rec["damage"].items():
        t = await game.get_territory(tid)
        if not t["owner_id"] or uid not in (None, t["owner_id"]):
            continue
        left_ = min(d, t["damage"])
        until = min(t["last_tick"], fixed.get(t["owner_id"], 0) * 3600 + 1800)       # ta'mirlanguncha ham kam bergan
        k = (1 + VIP_INCOME_BONUS if game.is_vip(await game.get_player(t["owner_id"])) else 1) * (1 + await girls.boost(t["owner_id"])) / 100 * (
            left_ * max(0, t["last_tick"] - at) + (d - left_) * max(0, until - at)) / 3600
        full = t | {"damage": 0}                # hisoblab bo'lingan soatlar: zarar sabab kam tushgan qismi
        add("income", t["owner_id"], game.rate(full) * k, game.food_rate(full) * k)
        if uid and d > left_:                   # ta'mirlab qo'ygan: puli qaytadi
            add("fix", uid, game.repair_cost(t | {"damage": d - left_}))
    for tid, hp in rec["bars"].items():
        t = await game.get_territory(tid)
        if t["owner_id"] and t["barricade_level"]:
            add("fix", t["owner_id"], max(0, t["barricade_hp"] + hp - BARRICADE[t["barricade_level"]]["hp"]) * BARRICADE_REPAIR_PER_HP)
    paid = {(r["user_id"], r["src"]): r["y"] for r in await db.all("SELECT user_id, src, SUM(yout) y FROM flow WHERE src IN ('build','heal') AND hour>=? GROUP BY 1, 2", at // 3600)}
    for uid, x in out["fix"].items():
        x[0] = min(x[0], paid.get((uid, "build"), 0))      # haqiqatan to'lagan pulidan oshmaydi
    beds = {}
    for r in await db.all("SELECT owner_id, COUNT(*) c FROM members WHERE status!='hospital' AND id IN (SELECT value FROM json_each(?)) GROUP BY owner_id",
                          json.dumps([m[0] for m in rec["hurt"]])):
        beds[r["owner_id"]] = r["c"]
    for uid, n in beds.items():
        add("heal", uid, min(n * HEAL_COST, paid.get((uid, "heal"), 0)))
    for box in ("income", "fix", "heal", "value"):
        out[box] = {u: [int(y), int(f)] for u, (y, f) in out[box].items() if int(y) or int(f)}
    return out


async def undo(bot, iid, take=False) -> dict:
    """Bo'lib o'tgan bosqinni bekor qiladi: oqibati qaytadi, mukofoti olib qo'yiladi, izi o'chadi. take — boshqalar olib qo'ygan ko'chalar ham egasiga qaytadi."""
    if not await undoable(iid):
        return {}
    from .config import DB_PATH
    if DB_PATH != ":memory:":           # nimadir noto'g'ri chiqsa, shu nusxa bilan ortga qaytish mumkin
        await db.release()              # nusxa olinguncha o'yin kutib turmaydi
        await db.backup(DB_PATH + ".undo")
    return await take_back(bot, iid, take)


@db.whole
async def take_back(bot, iid, take) -> dict:
    inv = next(iter(await undoable(iid)), None)
    rec = await record(inv) if inv else None
    if not rec or not await db.change("UPDATE invasion SET result='off' WHERE id=? AND result IN ('win','lose')", inv["id"]):
        return {}
    with db.source("admin"):
        out = await give_back(bot, rec, take)
    await db.run("DELETE FROM inv_undo WHERE inv_id=?", inv["id"])
    await forget(bot, inv["id"])
    from .stroll import forget as unmeet
    await unmeet(inv["id"])
    for o in await undoable():          # keyingi bosqinda ketgan ko'cha bu bosqin zarari bilan yozilgan: u ham tuzatiladi
        other = await record(o) if o["id"] > inv["id"] else None
        for s in other["streets"] if other else []:
            s["damage"] = max(0, s["damage"] - rec["damage"].get(s["tid"], [0])[0])
            if s["tid"] in rec["bars"] and s["barricade_level"]:
                s["barricade_hp"] = min(BARRICADE[s["barricade_level"]]["hp"], s["barricade_hp"] + rec["bars"][s["tid"]])
        if other:
            await save(o["id"], other)
    await msg.group_post(bot, f"↩️ <b>Bosqin bekor qilindi!</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}) bosqinidan oldingi holat tiklandi:\n"
                              f"🏙 Egasiga qaytgan ko'chalar: {out['streets']}\n💴 Qaytarilgan pul: {money(out['yuan'])}\n👥 Safga qaytganlar: {num(out['men'])} kishi"
                              + (f"\n🎁 Qaytarib olingan mukofot: {money(out['took'])} va {num(out['xp'])} obro'" if out["took"] or out["xp"] else ""))
    return out


async def uncount(uid, event, n, at):
    """Bosqinda qo'shilgan hisoblagichni (vazifalar, rekordlar) orqaga suradi."""
    for period in (f"d:{progress.day_key(at)}", f"w:{progress.week_key(at)}", "all"):
        await db.run("UPDATE counters SET n=MAX(0, n-?) WHERE user_id=? AND period=? AND event=?", n, uid, period, event)


async def give_back(bot, rec, take) -> dict:
    own, skipped, streets, ts = {}, [], 0, now()
    tell = lambda uid, line: own.setdefault(uid, []).append(line)
    todo = await plan(rec, take)
    for s, t, p, why in todo["streets"]:
        name, rival = esc(game.tname(t)), t["owner_id"]
        if why:
            v = lost_value(s, t) if p and not p["banned"] and not t["special"] else 0
            skipped.append(f"{name} — {why}" + (f", {esc(p['gang'])}ga {money(v)} berildi" if v else ""))
            if v:
                tell(p["user_id"], f"🏙 <b>{name}</b> qaytmadi ({why}), o'rniga {money(v)}")
            continue
        if rival != s["owner_id"]:
            if t["special"]:
                await game.make_room(bot, s["owner_id"], t["id"])
            await game.release_guards(t["id"])
            await game.take_territory(t["id"], s["owner_id"], s["level"])
            await db.run("UPDATE territories SET pending=?, food_pending=? WHERE id=?", s["pending"], s["food_pending"], t["id"])
            if rival:
                tell(rival, f"🏙 <b>{name}</b> bosqindan oldingi egasiga — <b>{esc(p['gang'])}</b>ga qaytarildi.")
        await db.run("UPDATE territories SET level=MAX(level, ?), damage=?, barricade_level=MAX(barricade_level, ?), barricade_hp=MAX(barricade_hp, ?) WHERE id=?",
                     s["level"], min(t["damage"], s["damage"]) if rival == s["owner_id"] else s["damage"], s["barricade_level"], s["barricade_hp"], t["id"])
        streets += 1
        tell(s["owner_id"], f"🏙 <b>{name}</b> yana sizniki" + (" — taxtga qaytdingiz!" if t["special"] else ""))
    await return_throne(rec)
    for tid, (d, uid) in rec["damage"].items():
        await db.run("UPDATE territories SET damage=MAX(0, damage-?) WHERE id=? AND owner_id=COALESCE(?, owner_id)", d, tid, uid)
    for tid, hp in rec["bars"].items():
        t = await game.get_territory(tid)
        if t["owner_id"] and t["barricade_level"]:
            await db.run("UPDATE territories SET barricade_hp=? WHERE id=?", min(BARRICADE[t["barricade_level"]]["hp"], t["barricade_hp"] + hp), tid)
    await db.many("INSERT OR IGNORE INTO market(territory_id, seller, price, created) SELECT ?,?,?,? WHERE EXISTS(SELECT 1 FROM territories WHERE id=? AND owner_id=?)",
                  [(*m, m[0], m[1]) for m in rec["market"]])
    back = food = took = xp = 0
    short = []
    for uid, y in rec["yuan"].items():
        if y < 0 and await db.change("UPDATE players SET yuan=yuan+? WHERE user_id=?", -y, uid):
            back -= y
            tell(uid, f"💴 +{money(-y)}: talangan pul")
    for box, title in (("income", "ko'chalar bermay qolgan daromad"), ("fix", "ta'mirlash va qayta qurishga ketgan pul"), ("heal", "davolashga ketgan pul"), ("value", "")):
        for uid, (y, f) in todo[box].items():
            await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", y, f, uid)
            back, food = back + y, food + f
            if title:
                tell(uid, f"💴 +{money(y)}" + (f" va +{game.food_str(f)}" if f else "") + f": {title}")
    # mukofot qaytarib olinadi: yuqoridagi pullar qo'shilgandan keyin, sarflab yuborgan bo'lsa — borini
    for uid, y in rec["yuan"].items():
        p = await game.get_player(uid) if y > 0 else None
        if p:
            got = min(y, max(0, int(p["yuan"])))
            await db.run("UPDATE players SET yuan=MAX(0, yuan-?) WHERE user_id=?", got, uid)
            took += got
            tell(uid, f"🎁 −{money(got)}: bosqin o'ljasi qaytarib olindi")
            if got < y:
                short.append((p["gang"], y - got))
    this_week = progress.week_key(rec["at"]) == progress.week_key()
    for uid, n in rec["xp"].items():
        if not await db.change("UPDATE players SET xp=MAX(0, xp-?), week_xp=MAX(0, week_xp-?) WHERE user_id=?", n, n if this_week else 0, uid):
            continue
        xp += n
        tell(uid, f"✨ −{num(n)} obro': bosqin uchun berilgani")
        if gift := await progress.lower(uid, n):
            took += gift
            tell(uid, f"⬇️ −{money(gift)}: shu obro' bilan olingan daraja sovg'asi")
    for uid, what, n in rec["track"]:
        await uncount(uid, what, n, rec["at"])
    # odamlar: tiriklar kasalxonadan chiqadi, halok bo'lganlar qaytadi, qo'riqchilar smenasi tugamagan bo'lsa postiga turadi
    ruler = {t["id"]: t["owner_id"] for t in await db.all("SELECT id, owner_id FROM territories WHERE owner_id IS NOT NULL")}
    healed = await db.change("UPDATE members SET status='home', until=NULL WHERE status='hospital' AND id IN (SELECT value FROM json_each(?))",
                             json.dumps([m[0] for m in rec["hurt"]]))
    await db.many("UPDATE members SET status='guard', territory_id=?, until=? WHERE id=? AND status='home' AND owner_id=?",
                  [(tid, until, i, ruler[tid]) for i, tid, until in rec["hurt"] + rec["guards"] if tid in ruler and (until or 0) > ts])
    men, total = {}, {}
    lent = await lenders()
    for uid, u, tid, until, secret in rec["dead"]:
        if secret and uid not in lent:
            continue
        post = (tid, until) if tid and ruler.get(tid) == uid and (until or 0) > ts else (None, None)
        men[uid, u, post, secret] = men.get((uid, u, post, secret), 0) + 1
    for (uid, u, (tid, until), secret), n in men.items():
        if await game.get_player(uid):
            await game.add_members(uid, u, n, "guard" if tid else "home", tid, until, secret)
            total[uid] = total.get(uid, 0) + n
    for uid, n in total.items():
        tell(uid, f"👥 Halok bo'lgan {num(n)} kishi safga qaytdi")
        await uncount(uid, "dead", n, rec["at"])
    await db.many("UPDATE heroes SET zan=MAX(0, zan-1) WHERE id=? AND user_id=?", rec["zan"])
    posts = [h for h in rec["heroes"] if h[0] not in {r["id"] for r in rec["slain"]}]
    for r in rec["slain"]:
        if hid := await heroes.revive(r):
            tell(r["user_id"], f"🦸 Halok bo'lgan {heroes.name(r)} safingizga qaytdi")
            posts += [[hid, r["territory_id"], 0]] * bool(r["territory_id"])
        elif await game.get_player(r["user_id"]):
            tell(r["user_id"], f"🦸 {heroes.name(r)} qaytmadi: unday personaj sizda yana bor")
    for i, tid, _ in posts:
        await db.run("UPDATE heroes SET status='home', territory_id=NULL, until=0 WHERE id=? AND status='rest' AND until<=?", i, rec["at"] + HERO_REST_H * 3600 + 60)
        await db.run("UPDATE heroes SET status='guard', territory_id=? WHERE id=? AND status='home' AND user_id=? "
                     "AND NOT EXISTS(SELECT 1 FROM heroes h WHERE h.status='guard' AND h.territory_id=?)", tid, i, ruler.get(tid), tid)
    for uid, lines in own.items():
        await msg.notify(bot, uid, "↩️ <b>Bosqin bekor qilindi!</b>\n\n" + "\n".join(lines))
    return {"streets": streets, "yuan": back, "food": food, "men": sum(total.values()) + healed, "skipped": skipped,
            "took": took, "xp": xp, "short": sorted(short, key=lambda x: -x[1])}
