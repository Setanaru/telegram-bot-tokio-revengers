"""Server hayoti: ishlar, arena, urush jadvali, haftalik mukofotlar va kun almashinuvi."""
import logging
import random

from . import agenda, bank, bans, book, casino, db, device, discount, don, faces, festival, game, girls, giveaway, heroes, invasion, kisaki, msg, news, nights, premium, qamal, quiz, raiders, season, stroll, trouble, twist, warplan, watch
from .data import *  # noqa: F401,F403
from .progress import day_key, local, reward, today, track, week_key

log = logging.getLogger(__name__)
esc, money, now = game.esc, game.money, game.now


# ------------------------------------------------------------------ ishlar
def mission_slots(level) -> int:
    return [n for l, n in MISSION_SLOTS if level >= l][-1]


async def active_missions(uid):
    return await db.all("SELECT * FROM missions WHERE user_id=? AND done=0 ORDER BY until", uid)


async def missions_today(uid) -> dict:
    """Bugun (Toshkent vaqti) boshlangan ishlar: {ish: necha marta}"""
    if uid in db.BOSS:
        return {}
    ts = now()
    midnight = ts - (ts + TZ_OFFSET) % 86400
    out = {}
    for r in await db.all("SELECT key, until FROM missions WHERE user_id=? AND until>=?", uid, midnight):
        if r["key"] in MISSIONS and r["until"] - MISSIONS[r["key"]]["min"] * 60 >= midnight:
            out[r["key"]] = out.get(r["key"], 0) + 1
    return out


@db.whole
async def start_mission(uid, key, level):
    """(ok, xabar)"""
    m = MISSIONS[key]
    if level < m["level"]:
        return False, f"Bu ish {m['level']}-darajadan ochiladi."
    if len(await active_missions(uid)) >= mission_slots(level):
        nxt = next((l for l, _ in MISSION_SLOTS if l > level), None)
        return False, "Bir vaqtda bundan ko'p ish ololmaysiz." + (f" {nxt}-darajada yana bittasi ochiladi." if nxt else "")
    if (await missions_today(uid)).get(key, 0) >= MISSION_DAILY:
        return False, f"Bu ishga bugun {MISSION_DAILY} marta bordingiz. Boshqasini tanlang, bu esa 00:00 da yana ochiladi."
    # avval eng arzon a'zolar ketadi — kuchlilar jangga qolsin
    rows = await db.all("SELECT id, type FROM members WHERE owner_id=? AND status='home'", uid)
    rows.sort(key=lambda r: UNITS[r["type"]]["price"])
    if len(rows) < m["n"]:
        return False, f"Uyda {m['n']} kishi kerak, sizda {len(rows)} ta bor. Odam yollang yoki qo'riqdagilar qaytishini kuting."
    mid = await db.run("INSERT INTO missions(user_id, key, until) VALUES(?,?,?)", uid, key, now() + m["min"] * 60)
    await db.many("UPDATE members SET status='mission', mission_id=? WHERE id=? AND status='home'", [(mid, r["id"]) for r in rows[:m["n"]]])
    return True, f"{m['title']}: {m['n']} kishi ketdi. {game.left(m['min'] * 60)}dan keyin qaytishadi."


async def mission_home(ms) -> bool:
    """Ishga ketganlar uyga qaytadi. True — shu ish hozirgina yakunlandi."""
    if not await db.change("UPDATE missions SET done=1 WHERE id=? AND done=0", ms["id"]):
        return False
    await db.run("UPDATE members SET status='home', mission_id=NULL WHERE mission_id=? AND status='mission'", ms["id"])
    return True


async def finish_mission(bot, ms):
    from .ui import kb
    m, uid = MISSIONS.get(ms["key"]), ms["user_id"]
    if not await mission_home(ms) or not m:
        return
    ok = random.random() < MISSION_SUCCESS
    k = 1 if ok else 0.4
    yuan, food = int(random.randint(*m["yuan"]) * k), int(m["food"] * k)
    await track(uid, "mission")
    await reward(uid, yuan, food, m["xp"] if ok else m["xp"] // 2)
    text = (f"{m['title']}: ish yakunlandi!\n" if ok else f"{m['title']}: omad kelmadi, haqning bir qismi berildi.\n") \
        + f"💴 +{money(yuan)}" + (f", 🍙 +{food}" if food else "") + ". Yigitlar uyda."
    await msg.info(bot, uid, text, kb([[("🔁 Yana jo'natish", f"ms:{ms['key']}"), ("💼 Ishlar", "miss")]]))


@db.tagged("mission")
async def finish_missions(bot):
    await db.each("ish", await db.all("SELECT * FROM missions WHERE done=0 AND until<=?", now()), lambda ms: finish_mission(bot, ms), mission_home)


# ------------------------------------------------------------------ arena
async def arena_squad(uid, own=False):
    """Eng kuchli ARENA_SQUAD kishi. O'yinchining o'zida kasal va qamoqdagilar qatnashmaydi."""
    q = "SELECT * FROM members WHERE owner_id=?" + (" AND status NOT IN ('hospital','jail')" if own else "")
    rows = sorted(await db.all(q, uid), key=lambda m: -UNITS[m["type"]]["price"])
    return rows[:ARENA_SQUAD]


@db.tagged("arena")
@db.whole
async def arena_fight(uid):
    """Natija dict yoki xato matni."""
    if await today(uid, "arena") >= ARENA_DAILY:
        return f"Bugungi {ARENA_DAILY} ta jang tugadi. Ertaga keling!"
    me = await game.get_player(uid)
    mine = await arena_squad(uid, own=True)
    if not mine:
        return "Jangga chiqadigan sog' odamingiz yo'q."
    rivals = await db.all("SELECT * FROM players p WHERE user_id!=? AND banned=0 AND EXISTS "
                          "(SELECT 1 FROM members m WHERE m.owner_id=p.user_id) ORDER BY ABS(arena-?) LIMIT 8",
                          uid, me["arena"])
    if rivals:
        foe = random.choice(rivals)
        theirs = await arena_squad(foe["user_id"])
    else:       # hali hech kim yo'q — mahalla bolalari bilan mashq
        foe = {"gang": "Mahalla bolalari", "arena": 1000, "tr_atk": 0, "tr_def": 0}
        theirs = [{"id": -i, "owner_id": 0, "type": random.choice(UNIT_ORDER[:2])} for i in range(len(mine))]
    win, st = game.simulate_battle([game.make_unit(m, 1.0, me) for m in mine], [game.make_unit(m, 1.0, foe) for m in theirs],
                                   luck=ARENA_LUCK)
    won = win == "att"
    expect = 1 / (1 + 10 ** ((foe["arena"] - me["arena"]) / 400))
    delta = round(24 * ((1 if won else 0) - expect)) or (1 if won else -1)
    await db.run("UPDATE players SET arena=MAX(0, arena+?) WHERE user_id=?", delta, uid)
    yuan, xp = ARENA_WIN if won else ARENA_LOSE
    await track(uid, "arena")
    if won:
        await track(uid, "arena_win")
    await reward(uid, yuan, 0, xp)
    return {"won": won, "foe": foe["gang"], "delta": delta, "rating": max(0, me["arena"] + delta), "yuan": yuan, "xp": xp,
            "mine": game.count_members(mine), "theirs": game.count_members(theirs), "st": st}


# ------------------------------------------------------------------ urush
@db.whole
async def start_war(bot, hours=0):
    """hours=0 — admin o'chirmaguncha."""
    from .ui import kb
    if await game.war_enabled():
        return
    await game.set_war(True)
    await db.set_setting("war_start", now())
    await db.set_setting("war_until", now() + int(hours * 3600) if hours else 0)
    await db.set_setting("war_day", day_key())
    await book.add("war")
    free = await game.open_count()
    text = ("🔥 <b>TO'DALAR URUSHI BOSHLANDI!</b>\n\n"
            + (f"⏱ Davomiyligi: {game.left(hours * 3600)}\n" if hours else "")
            + (f"🏙 {free} ta egasiz ko'cha ochiq — ulgurgan oladi!\n" if free else "")
            + "🕵️ Avval josus yuboring, keyin bikelaringizni mining. Qo'riqchilarni ham unutmang! ⚔️")
    await msg.group_post(bot, text)
    await msg.broadcast(bot, text, kb([[("⚔️ Urush", "war"), ("📋 Vazifalar", "quests")]]))


@db.whole
async def stop_war(bot):
    if not await game.war_enabled():
        return
    await game.set_war(False)
    await db.set_setting("war_until", 0)
    since = int(await db.get_setting("war_start", 0) or 0)
    n = await db.val("SELECT COUNT(*) FROM attacks WHERE created>=?", since)
    dead = await db.val("SELECT COALESCE(SUM(dead),0) FROM attacks WHERE created>=?", since)
    caps = await db.val("SELECT COUNT(*) FROM attacks WHERE created>=? AND result IN ('att','free')", since)
    best = await db.all("SELECT p.gang, COUNT(*) c FROM (SELECT attacker_id u FROM attacks WHERE created>=? AND result='att' AND alias='' "
                        "UNION ALL SELECT defender_id FROM attacks WHERE created>=? AND result='def') w "
                        "JOIN players p ON p.user_id=w.u WHERE p.boss=0 GROUP BY p.user_id ORDER BY c DESC LIMIT 5", since, since)
    await book.add("peace", n=n, caps=caps, dead=dead)
    text = f"🕊 <b>Urush tugadi!</b>\n\n⚔️ Hujumlar: {n}\n🏴 Qo'lga kiritilgan ko'chalar: {caps}\n☠️ Halok bo'lgan va ketganlar: {dead}"
    if best:
        text += "\n\n🏆 <b>Eng ko'p g'alaba:</b>\n" + "\n".join(f"{i}. {esc(b['gang'])} — {b['c']}" for i, b in enumerate(best, 1))
    text += "\n\nYo'ldagi hujumlar yakunigacha boradi. Kuch to'plang — keyingi urush yaqin!"
    await msg.group_post(bot, text, channel=False)
    await news.digest(bot)          # oxirgi janglar solnomadan oldin chiqsin
    await news.post(bot, await news.chronicle(since, now()))
    await msg.broadcast(bot, text)


@db.whole
async def war_schedule(bot):
    until = int(await db.get_setting("war_until", 0) or 0)
    on = await game.war_enabled()
    if on and until and until <= now():
        await stop_war(bot)
        return
    for start, mins in await warplan.due():
        await warplan.mark(start)
        end = now() + mins * 60 if now() - start < 120 else start + mins * 60          # server kech yongan bo'lsa ham o'z vaqtida tugaydi
        if not await game.war_enabled():
            await start_war(bot, (end - now()) / 3600)
        elif 0 < int(await db.get_setting("war_until", 0) or 0) < end:         # admin oldinroq ochgan: jadvaldagi vaqtgacha cho'ziladi
            await db.set_setting("war_until", end)


# ------------------------------------------------------------------ kun va hafta almashinuvi
@db.tagged("week")
@db.whole
async def weekly_prizes(bot):
    top = await db.all("SELECT user_id, gang, week_xp FROM players WHERE week_xp>0 AND banned=0 AND boss=0 "
                       "ORDER BY week_xp DESC, user_id LIMIT ?", len(WEEK_PRIZES))
    await db.run("UPDATE players SET week_xp=0")
    lines = []
    for i, p in enumerate(top):
        mark = "🥇🥈🥉"[i] if i < 3 else f"{i + 1}."
        await db.run("UPDATE players SET yuan=yuan+?, medals=substr(medals || ?, -8) WHERE user_id=?",
                     WEEK_PRIZES[i], mark if i < 3 else "", p["user_id"])
        lines.append(f"{mark} {esc(p['gang'])} — {p['week_xp']} obro' → {money(WEEK_PRIZES[i])}")
        await msg.notify(bot, p["user_id"], f"🏆 Haftalik reytingda {i + 1}-o'rin! Mukofot: {money(WEEK_PRIZES[i])}")
    if lines:
        await msg.group_post(bot, "🏆 <b>Hafta yakunlari</b>\n\n" + "\n".join(lines) + "\n\nYangi hafta boshlandi — hamma 0 dan!")


async def rollover(bot):
    """Kun va hafta almashinuvi."""
    await jobs(bot, new_day, new_week, week_boss)


async def comeback(bot):
    """24 soat hududsiz qolgan to'da yangi ko'cha oladi (72 soatda bir marta)."""
    ts = now()
    has = "EXISTS (SELECT 1 FROM territories t WHERE t.owner_id=players.user_id)"
    await db.run(f"UPDATE players SET homeless_since=0 WHERE homeless_since>0 AND {has}")
    await db.run(f"UPDATE players SET homeless_since=? WHERE homeless_since=0 AND banned=0 AND NOT {has}", ts)
    await db.each("comeback", await db.all("SELECT user_id FROM players WHERE homeless_since>0 AND homeless_since<=? AND comeback_at<=? "
                                           "AND banned=0", ts - COMEBACK_WAIT_H * 3600, ts - COMEBACK_COOLDOWN_H * 3600), lambda p: come_back(bot, p, ts), key="user_id")


async def come_back(bot, p, ts):
    if await game.territory_count(p["user_id"]):        # shu orada o'zi ko'cha olib ulgurgan
        return
    t = await game.grant_street(p["user_id"])
    if t:
        await db.run("UPDATE players SET comeback_at=?, shield_until=MAX(shield_until, ?) WHERE user_id=?",
                     ts, ts + 12 * 3600, p["user_id"])
        await msg.notify(bot, p["user_id"], f"🏠 Eski do'stlaringiz yordam berdi: <b>{esc(game.tfull(t))}</b> endi sizniki!\n"
                                            "🐣 12 soat himoyadasiz — to'dani tiklab oling.")


@db.whole
async def new_day(bot):
    day = day_key()
    if await db.get_setting("day") != day:
        await db.set_setting("day", day)
        await db.run("UPDATE territories SET npc=100 WHERE owner_id IS NULL")      # mahalliy to'dalar qayta to'planadi
        await db.run("DELETE FROM pending WHERE at<?", now() - 2 * 86400)
        await db.run("DELETE FROM ally_out WHERE at<?", now() - ALLIANCE_BACK_H * 3600)
        if await game.war_enabled():
            await db.set_setting("war_day", day)
        await db.run("DELETE FROM casino WHERE day<?", day_key(now() - 60 * 86400))
        old = f"d:{day_key(now() - 3 * 86400)}"
        await db.run("DELETE FROM counters WHERE period LIKE 'd:%' AND period<?", old)
        await db.run("DELETE FROM claims WHERE key LIKE 'd:%' AND key<?", old)
        await db.run("DELETE FROM missions WHERE done=1 AND until<?", now() - 7 * 86400)
        await db.run("DELETE FROM police WHERE done=1 AND deadline<?", now() - 7 * 86400)
        await db.run("DELETE FROM admin_log WHERE created<?", now() - 60 * 86400)
        await db.run("DELETE FROM staff_acts WHERE created<?", now() - 60 * 86400)


@db.whole
async def new_week(bot):
    week, last = week_key(), await db.get_setting("week")
    if last != week:
        await db.set_setting("week", week)
        await db.run("DELETE FROM counters WHERE period LIKE 'w:%' AND period!=?", f"w:{week}")
        await db.run("DELETE FROM claims WHERE key LIKE 'w:%' AND key NOT LIKE ?", f"w:{week}:%")
        if last:
            await weekly_prizes(bot)


@db.whole
async def week_boss(bot):
    """Shanba 18:00 (Toshkent) — haftalik bosqin, faqat admin yoqqan bo'lsa."""
    t, week = local(), week_key()
    if t.weekday() == 5 and t.hour >= 18 and await db.get_setting("inv_auto", "0") == "1" \
            and await db.get_setting("boss_week") != week:
        await db.set_setting("boss_week", week)
        await invasion.spawn(bot, *INV_AUTO, plan=await invasion.planned())


@db.whole
async def rescue_stuck(bot):
    """Bot jang yoki ish o'rtasida o'chib qolgan bo'lsa ham, hech kim yo'lda abadiy qolib ketmaydi."""
    await db.run("UPDATE members SET status='home', attack_id=NULL WHERE status='attack' AND NOT EXISTS "
                 "(SELECT 1 FROM attacks a WHERE a.id=members.attack_id AND a.done=0) AND NOT EXISTS "
                 "(SELECT 1 FROM police p WHERE p.attack_id=members.attack_id AND p.done=0)")
    await db.run("UPDATE members SET status='home', mission_id=NULL WHERE status='mission' AND NOT EXISTS "
                 "(SELECT 1 FROM missions s WHERE s.id=members.mission_id AND s.done=0)")
    await invasion.back_to_post("NOT EXISTS (SELECT 1 FROM invasion i WHERE i.id=members.invasion_id AND i.done=0)")


_backup_at = 0          # shu vaqtgacha nusxa olishga qayta urinilmaydi


async def daily_backup(bot=None):
    """Har kuni bazaning nusxasi serverda yangilanadi (tokyo.db yonida). Chiqmasa (masalan, joy tugagan), bir soatdan keyin yana uriniladi."""
    global _backup_at
    from .config import DB_PATH
    if DB_PATH == ":memory:" or _backup_at > now() or await db.get_setting("backup_day") == day_key():
        return
    _backup_at = now() + 3600
    await db.backup(DB_PATH + ".backup")
    await db.set_setting("backup_day", day_key())


async def jobs(bot, *todo):
    """Ishlarni ketma-ket bajaradi: birida xato chiqsa, qolganlari to'xtab qolmaydi."""
    for job in todo:
        try:
            await job(bot)
        except Exception:
            log.exception("%s.%s", job.__module__, job.__name__)


async def tick(bot):
    await jobs(bot, invasion.tick, finish_missions, raiders.tick, qamal.tick, heroes.tick, war_schedule, twist.tick, don.tick, kisaki.tick, stroll.tick, nights.tick, trouble.tick,
               rollover, comeback, rescue_stuck, bans.tick, season.tick, news.tick, festival.tick, giveaway.tick, agenda.tick, casino.tick, bank.tick, watch.tick, daily_backup)


async def startup(bot):
    """Bot har yonganda. Birida xato chiqsa ham bot yonadi."""
    # bosqin kunlik nusxa yangilanmasidan oldin: undan bosqingacha bo'lgan holat o'qiladi
    await jobs(bot, split_x2, watch.startup, kisaki.gift_bikes, invasion.startup, season.startup, invasion.give_missed, watch.refund_false, stroll.startup, nights.startup, twist.startup,
               book.startup, quiz.startup, premium.load_badges, heroes.undo_free4, girls.startup, bank.startup, device.startup, discount.startup, faces.startup, bans.startup, tidy, alliances, upgrade_v2, upgrade_v4)


@db.whole
async def tidy(bot):
    if not await db.val("SELECT 1 FROM players LIMIT 1"):       # faqat yangi bazada; keyin egasiz ko'chani admin ochadi
        await game.refill_pool()
    await db.run("UPDATE players SET title='👹 Iblis' WHERE title LIKE '%Shayton'")         # unvon nomi almashdi
    # tinchlik vaqti sozlamada qisqartirilgan bo'lsa, eski janglardan bazada qolgani ham qisqaradi
    longest = now() + max(CAPTURE_SHIELD_MIN, DEFENDED_SHIELD_MIN) * 60
    await db.run("UPDATE territories SET shield_until=? WHERE shield_until>? AND id NOT IN (SELECT territory_id FROM sales WHERE at>?)",
                 longest, longest, now() - MARKET_SHIELD_H * 3600)         # bozordan olingan ko'chaning himoyasi to'liq qoladi
    hq = await game.get_hq()
    if hq["owner_id"]:
        if not await db.get_setting("don5"):        # bir marta: Don hududi endi 5 talik chegaraga kiradi — eski Donda 6 ta bo'lsa, bittasi bo'shaydi
            await db.set_setting("don5", 1)
            await game.make_room(bot, hq["owner_id"], hq["id"])
        from .handlers.alliance import free_don
        await free_don(bot, hq["owner_id"])     # yangilanishdan oldin kapitan bo'lib qolgan Don


@db.whole
async def alliances(bot):
    from .handlers import alliance
    if text := await alliance.switched():
        await msg.broadcast(bot, text)


@db.whole
async def upgrade_v2(bot):
    """Yangilanishdan keyin bir marta hududsizlarga ko'cha."""
    if await db.get_setting("v2") == "1":
        return
    await db.set_setting("v2", "1")
    await db.run("UPDATE players SET last_seen=? WHERE last_seen=0", now())
    await game.grant_all_homeless(bot, "🎉 <b>Katta yangilanish!</b> Endi har bir to'dada kamida bitta ko'cha bor.")


@db.whole
async def split_x2(bot):
    """Yangilanish x2 paytiga to'g'ri kelsa: to'planganning yarmi x2 qo'shimchasi deb ajratiladi, asosiy daromad to'xtab turmaydi (bir marta)."""
    if await db.get_setting("x2_split") == "1":
        return
    await db.set_setting("x2_split", "1")
    if int(await db.get_setting("x2_until", 0) or 0) > now() - INCOME_CAP_HOURS * 3600:
        await db.run("UPDATE territories SET x2_yuan=pending/2, x2_food=food_pending/2 WHERE owner_id IS NOT NULL")


@db.whole
async def upgrade_v4(bot):
    """Avval sotib olingan packlar egalari yangi imkoniyatlardan quruq qolmasin."""
    if await db.get_setting("v4") == "1":
        return
    await db.set_setting("v4", "1")
    for o in await db.all("SELECT user_id, pack FROM orders WHERE status='approved'"):
        pk = VIP_PACKS.get(o["pack"])
        if not pk:
            continue
        cols = (["photo_until"] if pk["media"] else []) + (["video_until"] if pk["media"] == "video" else []) + (["sub_until"] if pk.get("sub") else [])
        sets = [f"{c}=vip_until" for c in cols] + [f"renames=renames+{pk['renames']}"]
        await db.run(f"UPDATE players SET {', '.join(sets)} WHERE user_id=?", o["user_id"])
