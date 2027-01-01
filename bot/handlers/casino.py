"""🎰 Kazino sahifalari va admin nazorati."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import casino, db, device, game, staff
from ..acts import log
from ..data import *  # noqa: F401,F403
from ..progress import day_key
from ..ui import BACK, alert, show

router = Router()
money = game.money
HOME = ("🎰 Kazino", "cz")


async def main(p) -> tuple:
    uid = p["user_id"]
    left = max(0, CASINO_DAILY - await casino.used(uid))
    locked = int(p["yuan"]) - await casino.free_yuan(p)
    text = (f"🎰 <b>KAZINO</b>\n\n💴 {money(p['yuan'])}" + (f" (shundan {money(locked)} packdan kelgan, tikilmaydi)" if locked else "") + f"\n🎟 Bugun: <b>{left}/{CASINO_DAILY}</b> ta o'yin qoldi\n"
            f"💵 Bitta o'yinga {money(CASINO_STAKES[0])} dan {money(CASINO_STAKES[-1])} gacha\n🕹 Demo rejim cheklanmagan: pul ketmaydi, yutuq ham berilmaydi\n\n"
            + ("" if left else "Bugungi o'yinlaringiz tugadi, 00:00 dan keyin yangilanadi. Demo ochiq.\n\n")
            + "<i>Natija tasodifiy. Kazino uzoq o'ynagandan ko'proq oladi: faqat yo'qotishga tayyor pulingizni tiking.</i>")
    return text, [[("🎮 Kazinoni ochish", await casino.app(uid))]] + ([[("📄 Bugungi natijalar", "cz:h")]] if left < CASINO_DAILY else []) + [[BACK]]


async def answer(p, payload, bot) -> tuple:
    """Ilovadan tikish keldi: (matn, tugmalar)."""
    uid = p["user_id"]
    r, why = await casino.bet(bot, uid, payload)
    if not r:
        return why, [[("🎮 Kazinoni ochish", await casino.app(uid))], [BACK]]
    icon, name, _, picks = casino.GAMES[r["game"]]
    return (f"{icon} <b>{name}</b>" + (f" — {picks[r['pick']][0]}" if len(picks) > 1 else "") + f"\n💵 Tikildi: <b>{money(r['stake'])}</b>\n🎟 Bugun yana: {CASINO_DAILY - await casino.used(uid)} ta\n\n"
            "👇 O'yinni oching va natijani ko'ring! Yutsangiz, pul o'zi hisobingizga tushadi.",
            [[("🎮 O'yinni ochish", await casino.app(uid, r))], [("📄 Natija", f"cz:r:{r['id']}"), HOME]])


@router.callback_query(F.data.regexp(r"^cz(:.*)?$"))
async def cb_casino(cb: CallbackQuery, player):
    p, uid = player, player["user_id"]
    if not cb.message or cb.message.chat.type != "private":
        await alert(cb, "🎰 Kazino faqat bot bilan shaxsiy chatda ochiladi.")
        return
    if not await casino.enabled():
        await alert(cb, "🎰 Kazino hozir yopiq.")
        return
    if cb.data == "cz:h":
        rows = await db.all("SELECT * FROM casino WHERE user_id=? AND day=? ORDER BY id", uid, day_key())
        await show(cb, "📄 <b>Bugungi natijalar</b>\n\n" + ("\n\n".join(casino.result(r) for r in rows) or "Bugun hali o'ynamagansiz."), [[HOME, BACK]])
        return
    if cb.data.startswith("cz:r:") and cb.data[5:].isascii() and cb.data[5:].isdigit():
        r = await db.one("SELECT * FROM casino WHERE id=? AND user_id=?", int(cb.data[5:]), uid)
        if r:
            await show(cb, casino.result(r) + f"\n\n💴 Hisobingizda: {money(p['yuan'])}", [[HOME, BACK]])
            return
    await show(cb, *await main(p))


# ------------------------------------------------------------------ admin
@router.callback_query(staff.Can("cz"), F.data.in_({"adm_cz", "adm_cz:sw"}))
async def cb_admin(cb: CallbackQuery):
    if cb.data == "adm_cz:sw":
        on = not await casino.enabled()
        await db.set_setting("casino", "1" if on else "0")
        await log(cb.from_user.id, "Kazino " + ("ochildi" if on else "yopildi"), "cz", "1" if on else "0", "ochdi" if on else "yopdi")
    on, lines, twins = await casino.enabled(), [], len(await device.groups()) if staff.can(cb.from_user.id, "ban") else 0
    for name, since in (("Bugun", day_key()), ("7 kun", day_key(game.now() - 6 * 86400)), ("Jami", "")):
        r = await db.one("SELECT COUNT(*) n, COUNT(DISTINCT user_id) u, TOTAL(stake) s, TOTAL(win) w FROM casino WHERE day>=? AND user_id NOT IN (SELECT user_id FROM players WHERE boss=1)", since)
        lines.append(f"<b>{name}</b>: {r['u']} kishi, {r['n']} ta o'yin\n    tikildi {money(r['s'])}, yutildi {money(r['w'])}, kazinoda qoldi {money(r['s'] - r['w'])}")
    top = await db.all("SELECT c.user_id, p.gang, SUM(c.win - c.stake) d FROM casino c JOIN players p ON p.user_id=c.user_id WHERE c.day>=? AND p.boss=0 GROUP BY c.user_id ORDER BY d DESC LIMIT 5", day_key(game.now() - 6 * 86400))
    await show(cb, f"🎰 <b>Kazino</b> — {'ochiq ✅' if on else 'yopiq ⏸'}\n\n" + "\n".join(lines) + ("\n\n<b>7 kunda eng ko'p yutganlar</b>\n" + "\n".join(f"• {game.esc(r['gang'])}: {'+' if r['d'] > 0 else ''}{money(r['d'])}" for r in top) if top else "")
               + f"\n\nKuniga {CASINO_DAILY} ta o'yin, bittasiga {CASINO_STAKES[0]}–{CASINO_STAKES[-1]} ¥." + (f"\n🕵️ Bitta telefondan kirgan akkauntlar: <b>{twins}</b> ta telefon" if twins else ""),
               [[("⏸ Yopish" if on else "▶️ Ochish", "adm_cz:sw")] + ([(f"🕵️ Bir qurilma ({twins})", "adm_gw:tw")] if twins else []), [("🛠 Admin panel", "adm")]])
