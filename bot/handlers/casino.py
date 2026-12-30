"""🎰 Kazino sahifalari va admin nazorati."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import casino, db, game
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import day_key
from ..ui import BACK, alert, grid, show
from .admin import log

router = Router()
money = game.money
HOME = ("🎰 Kazino", "cz")


def pct(x) -> str:
    return f"{x * 100:.0f}%"


async def main(p, note="") -> tuple:
    left = CASINO_DAILY - await casino.used(p["user_id"])
    locked = int(p["yuan"]) - await casino.free_yuan(p)
    text = (note + "\n\n" if note else "") + (
        f"🎰 <b>KAZINO</b>\n\n💴 {money(p['yuan'])}" + (f" (shundan {money(locked)} packdan kelgan, tikilmaydi)" if locked else "") + f"\n🎟 Bugun: <b>{left}/{CASINO_DAILY}</b> ta o'yin qoldi\n"
        f"💵 Bitta o'yinga {money(CASINO_STAKES[0])} dan {money(CASINO_STAKES[-1])} gacha\n\n"
        + ("Qaysi o'yin?" if left else "Bugungi o'yinlaringiz tugadi. 00:00 dan keyin yana keling.")
        + "\n\n<i>Natija tasodifiy, uni oldindan bilib bo'lmaydi. Kazino uzoq o'ynagandan ko'proq oladi: faqat yo'qotishga tayyor pulingizni tiking.</i>")
    rows = grid([(f"{g[0]} {g[1]}", f"cz:g:{k}") for k, g in casino.GAMES.items()]) if left else []
    return text, rows + ([[("📄 Bugungi natijalar", "cz:h")]] if left < CASINO_DAILY else []) + [[BACK]]


@router.callback_query(F.data.regexp(r"^cz(:h|:g:\w+|:p:\w+:\w+|:r:\d+|:b:\w+:\w+:\d+:\d)?$"))
async def cb_casino(cb: CallbackQuery, player):
    p, uid = player, player["user_id"]
    if not cb.message or cb.message.chat.type != "private":
        await alert(cb, "🎰 Kazino faqat bot bilan shaxsiy chatda ochiladi.")
        return
    if not await casino.enabled():
        await alert(cb, "🎰 Kazino hozir yopiq.")
        return
    _, act, *a = cb.data.split(":") + [""]
    a = [x for x in a if x]
    if act == "h":
        rows = await db.all("SELECT * FROM casino WHERE user_id=? AND day=? ORDER BY id", uid, day_key())
        await show(cb, "📄 <b>Bugungi natijalar</b>\n\n" + ("\n\n".join(casino.result(r) for r in rows) or "Bugun hali o'ynamagansiz."), [[HOME, BACK]])
        return
    if act == "r":
        r = await db.one("SELECT * FROM casino WHERE id=? AND user_id=?", int(a[0]), uid)
        if r:
            await show(cb, casino.result(r) + f"\n\n💴 Hisobingizda: {money(p['yuan'])}", [[HOME, BACK]])
            return
    if act == "b":
        r, why = await casino.bet(uid, a[0], a[1], int(a[2]), int(a[3]))
        if not r:
            await alert(cb, why)
            await show(cb, *await main(await game.get_player(uid)))
            return
        icon, name, _, picks = casino.GAMES[r["game"]]
        await show(cb, f"{icon} <b>{name}</b>" + (f" — {picks[r['pick']][0]}" if len(picks) > 1 else "") + f"\n💵 Tikildi: <b>{money(r['stake'])}</b>\n\n👇 O'yinni oching va natijani ko'ring! Yutsangiz, pul o'zi hisobingizga tushadi.",
                   [[("🎮 O'yinni ochish", casino.app(r))], [("📄 Natija", f"cz:r:{r['id']}"), HOME]])
        return
    done = await casino.used(uid)
    if act in ("g", "p") and a[0] in casino.GAMES and done < CASINO_DAILY:
        key = a[0]
        icon, name, about, picks = casino.GAMES[key]
        pick = a[1] if act == "p" else next(iter(picks)) if len(picks) == 1 else ""
        if pick in picks:
            free = await casino.free_yuan(p)
            head = f"{icon} <b>{name}</b>" + (f" — {picks[pick][0]}, ×{picks[pick][1]:g}" if len(picks) > 1 else f"\n\n{about}")
            stakes = [(money(s), f"cz:b:{key}:{pick}:{s}:{done}") for s in CASINO_STAKES if s <= free]
            await show(cb, f"{head}\n🎯 Yutish ehtimoli: {pct(casino.CHANCE[key][pick])}\n\n💴 {money(p['yuan'])}\n🎟 Qoldi: {CASINO_DAILY - done} ta o'yin\n\n"
                       + ("Qancha tikasiz? Bossangiz, pul darrov yechiladi." if stakes else f"Tikish uchun kamida {money(CASINO_STAKES[0])} kerak."), grid(stakes) + [[HOME, BACK]])
            return
        if act == "g":
            await show(cb, f"{icon} <b>{name}</b>\n\n{about}\n\n" + "\n".join(f"{t}: ×{x:g}, ehtimoli {pct(casino.CHANCE[key][k])}" for k, (t, x) in picks.items()) + "\n\nNimani tanlaysiz?",
                       grid([(t, f"cz:p:{key}:{k}") for k, (t, _) in picks.items()]) + [[HOME, BACK]])
            return
    await show(cb, *await main(p))


# ------------------------------------------------------------------ admin
@router.callback_query(F.data.in_({"adm_cz", "adm_cz:sw"}), F.from_user.id.in_(ADMIN_IDS))
async def cb_admin(cb: CallbackQuery):
    if cb.data == "adm_cz:sw":
        on = not await casino.enabled()
        await db.set_setting("casino", "1" if on else "0")
        await log(cb.from_user.id, "Kazino " + ("ochildi" if on else "yopildi"))
    on, lines = await casino.enabled(), []
    for name, since in (("Bugun", day_key()), ("7 kun", day_key(game.now() - 6 * 86400)), ("Jami", "")):
        r = await db.one("SELECT COUNT(*) n, COUNT(DISTINCT user_id) u, TOTAL(stake) s, TOTAL(win) w FROM casino WHERE day>=?", since)
        lines.append(f"<b>{name}</b>: {r['u']} kishi, {r['n']} ta o'yin\n    tikildi {money(r['s'])}, yutildi {money(r['w'])}, kazinoda qoldi {money(r['s'] - r['w'])}")
    top = await db.all("SELECT c.user_id, p.gang, SUM(c.win - c.stake) d FROM casino c JOIN players p ON p.user_id=c.user_id WHERE c.day>=? GROUP BY c.user_id ORDER BY d DESC LIMIT 5", day_key(game.now() - 6 * 86400))
    await show(cb, f"🎰 <b>Kazino</b> — {'ochiq ✅' if on else 'yopiq ⏸'}\n\n" + "\n".join(lines) + ("\n\n<b>7 kunda eng ko'p yutganlar</b>\n" + "\n".join(f"• {game.esc(r['gang'])}: {'+' if r['d'] > 0 else ''}{money(r['d'])}" for r in top) if top else "")
               + f"\n\nKuniga {CASINO_DAILY} ta o'yin, bittasiga {CASINO_STAKES[0]}–{CASINO_STAKES[-1]} ¥.", [[("⏸ Yopish" if on else "▶️ Ochish", "adm_cz:sw")], [("🛠 Admin panel", "adm")]])
