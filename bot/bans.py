"""⛔ Bloklash: kim, qachon, nega va qancha muddatga. Karta, yordamchilar, qurilmalar va hisobot — hammasi shu yerdan o'tadi."""
from . import db, game, msg, staff
from .progress import local

now = game.now
WHY = {     # kalit: (admin ko'radigan sabab, o'yinchiga aytiladigani). Ikkinchisi bo'sh bo'lsa, o'yinchiga sababi aytilmaydi
    "twin": ("👥 2-akkaunt", ""),
    "bug": ("🐞 Xatodan foydalangan", "o'yindagi xatodan foydalanish"),
    "fake": ("💳 Soxta chek", "soxta to'lov cheki"),
    "rude": ("🤬 Haqorat", "haqorat va so'kinish"),
    "spam": ("📣 Reklama", "reklama tarqatish"),
}
DAYS = (0, 1, 3, 7, 30)         # bloklash muddati, kun; 0 — doimiy
WHY_MAX = 80                    # admin o'zi yozadigan sababning uzunligi


def why(p) -> str:
    """Sababi, adminga ko'rinadigani."""
    return WHY[p["ban_why"]][0] if p["ban_why"] in WHY else p["ban_why"]


def term(p) -> str:
    return f"yana {game.left(p['ban_until'] - now())}" if p["ban_until"] else "doimiy"


async def about(p) -> str:
    """Ro'yxatdagi bir satr: sababi, vaqti, muddati va kim bloklagani."""
    by = await game.get_player(p["ban_by"]) if p["ban_by"] else None
    return " · ".join(filter(None, [game.esc(why(p)) or "sababi yozilmagan", f"{local(p['ban_at']):%d.%m.%Y %H:%M}" if p["ban_at"] else "", f"⏳ {term(p)}" if p["banned"] else "",
                                    f"👮 {game.esc(by['name'])}" if by else "👮 admin" if p["ban_by"] else ""]))


async def line(p) -> str:
    """Kartadagi yozuv."""
    return f"⛔ <b>BLOKLANGAN</b>\n{await about(p)}"


def told(p) -> str:
    """O'yinchiga aytiladigan qismi: sababi va muddati."""
    w = WHY[p["ban_why"]][1] if p["ban_why"] in WHY else p["ban_why"]
    return (f"\n📝 Sababi: {w}" if w else "") + (f"\n⏳ Muddati: {term(p)}" if p["ban_until"] else "")


@db.whole
async def ban(bot, uid, by, reason="", days=0) -> bool:
    """Bloklaydi; allaqachon bloklangan bo'lsa, sababi va muddati yangilanadi (False). Kim bloklaganini va qachonligini ro'yxat ko'rsatadi."""
    until = now() + days * 86400 if days else 0
    if not await db.change("UPDATE players SET banned=1, ban_at=?, ban_by=?, ban_why=?, ban_until=? WHERE user_id=? AND banned=0", now(), by, reason, until, uid):
        await db.run("UPDATE players SET ban_why=?, ban_until=? WHERE user_id=? AND banned=1", reason, until, uid)
        return False
    if uid in staff.STAFF:          # bloklangan odam yordamchi admin bo'lib qolmaydi
        await staff.put(uid, ())
    await db.run("DELETE FROM market WHERE seller=?", uid)
    if text := told(await game.get_player(uid)):
        await msg.notify(bot, uid, f"⛔ <b>Siz bloklandingiz</b>\n{game.esc(text)}\n\nXato deb o'ylasangiz, rasmiy guruhdagi adminga yozing.")
    return True


@db.whole
async def free(bot, uid, over=False) -> bool:
    """Blokdan chiqaradi. Sababi bazada qoladi: keyin yana bloklansa, avvalgisi ham ko'rinadi."""
    if not await db.change("UPDATE players SET banned=0, ban_until=0 WHERE user_id=? AND banned=1", uid):
        return False
    await msg.notify(bot, uid, ("⏳ Blok muddati tugadi" if over else "✅ Siz blokdan chiqarildingiz") + ". O'yin davom etadi: /menu")
    return True


async def over(bot, p) -> bool:
    """Muddatli blok tugagan bo'lsa, ochadi (o'yinchi o'zi bosganda ham, fon vazifasida ham)."""
    return bool(p["banned"] and 0 < p["ban_until"] <= now() and await free(bot, p["user_id"], True))


async def tick(bot) -> None:
    await db.each("blok muddati", await db.all("SELECT * FROM players WHERE banned=1 AND ban_until>0 AND ban_until<=?", now()), lambda p: over(bot, p), key="user_id")


@db.whole
async def startup(bot) -> None:
    """Sabab va vaqt yozilmasidan oldin bloklanganlar: kim va qachonligi admin jurnalidan olinadi (bir marta)."""
    if await db.get_setting("bans_old"):
        return
    await db.set_setting("bans_old", 1)
    for p in await db.all("SELECT user_id, gang FROM players WHERE banned=1 AND ban_at=0"):
        row = await db.one("SELECT who, at FROM (SELECT admin_id who, created at FROM admin_log WHERE text=? UNION ALL SELECT uid, created FROM staff_acts WHERE kind='ban' AND ref=?) "
                           "ORDER BY at DESC LIMIT 1", f"{p['gang']}: bloklandi", str(p["user_id"]))
        if row:
            await db.run("UPDATE players SET ban_at=?, ban_by=? WHERE user_id=?", row["at"], row["who"], p["user_id"])
