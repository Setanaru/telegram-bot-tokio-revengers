"""👑 Haqiqiy Don va darbarlik.

Don hududini ketma-ket REAL_DON_WARS urush kunida va REAL_DON_DAYS sutkada bir daqiqaga ham boy bermagan sardor — haqiqiy Don.
Hisob don_log dagi joriy taxt yozuvida turadi: taxt qo'ldan ketsa yangi yozuv ochiladi, ya'ni hammasi 0 dan boshlanadi."""
from . import db, game, msg
from .data import *  # noqa: F401,F403
from .progress import day_key, local

now, esc, money = game.now, game.esc, game.money
DAY = 86400


async def reign():
    """Hozirgi Donning taxt yozuvi (taxt bo'sh bo'lsa — None)."""
    hq = await game.get_hq()
    r = await db.one("SELECT * FROM don_log WHERE until IS NULL ORDER BY id DESC LIMIT 1")
    return r if r and r["user_id"] == hq["owner_id"] else None


async def war_date():
    """Hozirgi urush qaysi kunning urushi (Toshkent sanasi). Yarim tundan oshgan urush boshlangan kunniki, sutkadan uzuni — har sutkaga bitta kun."""
    if not await game.war_enabled():
        return None
    start = int(await db.get_setting("war_start", 0) or 0) or now()
    return day_key(start + max(0, now() - start) // DAY * DAY)


async def progress(r) -> tuple:
    """(yakunlangan urush kunlari, taxtdagi soniyalar). Bugungi urush kuni tugamaguncha hisobga kirmaydi."""
    today_ = r["war_last"] and (r["war_last"] >= day_key() or r["war_last"] == await war_date())
    return r["war_days"] - (1 if today_ else 0), now() - r["since"]


async def is_real(uid) -> bool:
    r = await reign()
    return bool(r and r["user_id"] == uid and r["real_at"])


@db.whole
async def tick(bot):
    r = await reign()
    if not r:
        return
    day = await war_date()
    if day and day > r["war_last"]:
        await db.run("UPDATE don_log SET war_days=war_days+1, war_last=? WHERE id=? AND until IS NULL", day, r["id"])
        r = dict(r, war_days=r["war_days"] + 1, war_last=day)
    if not r["real_at"]:
        wars, held = await progress(r)
        # hujum yo'lda bo'lsa, natijasi kutiladi
        if wars < REAL_DON_WARS or held < REAL_DON_DAYS * DAY or await game.active_attack_on((await game.get_hq())["id"]):
            return
        if not await db.change("UPDATE don_log SET real_at=? WHERE id=? AND until IS NULL AND real_at=0", now(), r["id"]):
            return
        await proclaim(bot, r["user_id"])
    if TRIBUTE and local().hour >= TRIBUTE_HOUR and await db.get_setting("tribute_day") != day_key():
        await db.set_setting("tribute_day", day_key())
        await collect(bot, r["user_id"])


async def proclaim(bot, uid):
    p = await game.get_player(uid)
    await game.notify(bot, uid, f"👑 <b>SIZ — HAQIQIY DONSIZ!</b>\n\n{REAL_DON_WARS} urush kunida taxtni hech kimga bermadingiz.\n"
                                + (f"Endi har kuni soat {TRIBUTE_HOUR}:00 dan keyin shahar sizga <b>darbarlik</b> to'laydi: {TRIBUTE_PEOPLE} tagacha odamning "
                                f"qo'lidagi pulidan {TRIBUTE:.0%}.\n" if TRIBUTE else "Endi bu unvon profilingizda hammaga ko'rinib turadi.\n") +
                                f"⚠️ Taxtni 1 daqiqaga boy bersangiz ham hammasi 0 dan boshlanadi!")
    text = (f"👑 <b>TOKIODA HAQIQIY DON!</b>\n\n<b>{esc(p['name'])}</b> ({esc(p['gang'])}) ketma-ket {REAL_DON_WARS} urush kunida Don hududini hech kimga bermadi.\n"
            + (f"Endi shahar unga har kuni darbarlik to'laydi: qo'ldagi pulning {TRIBUTE:.0%} i.\n" if TRIBUTE else "") +
            "Buni to'xtatishning bitta yo'li bor — urushda taxtni tortib oling!")
    await msg.group_post(bot, text)
    for r in await db.all("SELECT user_id FROM players WHERE banned=0 AND user_id!=?", uid):
        await game.info(bot, r["user_id"], text)


@db.tagged("tribute")
@db.whole
async def collect(bot, uid) -> tuple:
    """Kunlik darbarlik: eng ko'p naqd puli bor faol o'yinchilardan. (jami, necha kishidan)"""
    rows = await db.all("SELECT user_id, CAST(yuan*? AS INTEGER) n FROM players WHERE banned=0 AND boss=0 AND user_id!=? AND last_seen>? AND yuan*?>=1 "
                        "ORDER BY yuan DESC, user_id LIMIT ?", TRIBUTE, uid, now() - TRIBUTE_ACTIVE_DAYS * DAY, TRIBUTE, TRIBUTE_PEOPLE)
    don, total, people = await game.get_player(uid), 0, 0
    for r in rows:
        if await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", r["n"], r["user_id"], r["n"]):
            await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", r["n"], uid)
            total, people = total + r["n"], people + 1
            await game.info(bot, r["user_id"], f"👑 Haqiqiy Don <b>{esc(don['gang'])}</b> ga kunlik darbarlik: −{money(r['n'])}")
    await db.set_setting("tribute_last", f"{uid}:{total}:{people}")
    if total:
        await game.notify(bot, uid, f"👑 <b>Bugungi darbarlik keldi!</b>\n💰 {people} kishidan +{money(total)}")
    return total, people


async def page_lines() -> list:
    """Don sahifasi uchun: haqiqiy Donlikka qancha qolgani yoki darbarlik."""
    r = await reign()
    if not r:
        return []
    if r["real_at"] and not TRIBUTE:
        return ["\n👑 <b>HAQIQIY DON</b>"]
    if r["real_at"]:
        who, total, people = (await db.get_setting("tribute_last") or "0:0:0").split(":")
        total = total if int(who) == r["user_id"] else 0
        return ["\n👑 <b>HAQIQIY DON</b> — shahar unga har kuni darbarlik to'laydi",
                f"💰 Oxirgi darbarlik: {people} kishidan {money(int(total))}" if int(total) else f"💰 Darbarlik har kuni soat {TRIBUTE_HOUR}:00 dan keyin keladi"]
    wars, held = await progress(r)
    return ["\n👑 <b>Haqiqiy Donlikka yo'l</b>",
            f"⚔️ Urush kunlari: {min(wars, REAL_DON_WARS)}/{REAL_DON_WARS}   ⏳ Sutkalar: {min(held // DAY, REAL_DON_DAYS)}/{REAL_DON_DAYS}"]
