"""🎬 Mavsum kechalari: guruhdagi va botdagi tanlov tugmalari, admin taqvimi."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import nights, twist, warplan
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import local
from ..ui import BACK, alert, grid, show
from .admin import log

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)


@router.callback_query(F.data.regexp(r"^nv:\d{1,12}:\d:\d{1,2}$"))
async def cb_vote(cb: CallbackQuery):
    night, act, opt = map(int, cb.data.split(":")[1:])
    await alert(cb, await nights.vote(cb.from_user.id, night, act, opt))
    if cb.message and cb.message.chat.type == "private":
        text, rows = await nights.page(cb.from_user.id)
        await show(cb, text, rows + [[BACK]])


@router.callback_query(F.data == "nt")
async def cb_page(cb: CallbackQuery):
    text, rows = await nights.page(cb.from_user.id)
    await show(cb, text, rows + [[BACK]])


async def view() -> tuple:
    s, off, soon = await nights.now_on(), await nights.off(), await nights.coming()
    war, t = await warplan.next_line(), await twist.state()
    lines = ["🎬 <b>Mavsum taqvimi</b>\n", "Urush kunora, orasidagi kechalarda voqea. Hammasi o'zi boshlanadi, kunduzi soat 12 da guruhga sirli xabar chiqadi.\n"]
    if s:
        lines.append(f"🟢 Hozir: <b>{nights.title(s['key'])}</b>, {s['act'] + 1}-bosqich\n")
    lines += [f"{'⏸' if d in off else '🔹'} {local(at):%d.%m %H:%M} — {nights.title(k)}" for d, k, at in soon] or ["Taqvim tugadi."]
    lines += [f"\n⚔️ Keyingi urush: <b>{war or 'yo`q'}</b>".replace("`", "'"), "⚡️ Har urushda ikkita burilish: tuman, jala, qo'shimcha hujum yoki nishon ko'cha.", "\nKechani bosing: hozir boshlash yoki bekor qilish."]
    rows = grid([(("⏸ " if d in off else "") + f"{local(at):%d.%m} {nights.title(k)}", f"adm_ssn:d:{d}") for d, k, at in soon])
    if s:
        rows.insert(0, [("⏹ Ketayotganini to'xtatish", "adm_ssn:stop")])
    return "\n".join(lines), rows + [[("🗓 Urush jadvali", "adm_sched"), ("🛠 Admin panel", "adm")]]


@router.callback_query(owner, F.data.regexp(r"^adm_ssn(:(stop|[dsg]:\d{4}-\d\d-\d\d))?$"))
async def cb_season(cb: CallbackQuery):
    act, d = (cb.data.split(":") + ["", ""])[1:3]
    if act == "stop" and (s := await nights.now_on()):
        await nights.save(s | {"on": 0})
        await log(cb.from_user.id, f"Kecha to'xtatildi: {nights.title(s['key'])}")
        await alert(cb, "⏹ To'xtatildi. Mukofot berilmaydi.")
    elif d in SEASON_NIGHTS:
        key, hm = SEASON_NIGHTS[d]
        if act == "s":
            off = await nights.switch(d)
            await log(cb.from_user.id, f"Kecha {'bekor' if off else 'qaytarildi'}: {d} {nights.title(key)}")
            await alert(cb, "⏸ Bu kecha bo'lmaydi." if off else "✅ Bu kecha yana taqvimda.")
        elif act == "g":
            why = await nights.begin(cb.bot, key, d)
            if not why:
                await nights.passed(d)
                await log(cb.from_user.id, f"Kecha qo'lda boshlandi: {nights.title(key)}")
            await alert(cb, why or "▶️ Boshlandi, guruhga xabar ketdi.")
        if act != "g":
            off = d in await nights.off()
            warn = f"\n\n⚠️ Bu haqiqiy bosqin: odamlar halok bo'lishi mumkin. E'londan {nights.road(d)} soat keyin chegarada bo'ladi." if key == "inv" else \
                f"\n\n🤕 Mushtlashgan personajlar {STROLL_REST_H} soat dam oladi." if key == "stroll" else "\n\n🕊 Hech kim hech narsa yo'qotmaydi."
            await show(cb, f"<b>{nights.title(key)}</b>\n🗓 {d[8:]}.{d[5:7]}, {hm}" + (" — ⏸ bekor qilingan" if off else "") + f"\n\n<i>{nights.tease(key)}</i>{warn}",
                       [[("▶️ Hozir boshlash", f"adm_ssn:g:{d}"), ("✅ Qaytarish" if off else "⏸ Bekor qilish", f"adm_ssn:s:{d}")], [("🎬 Taqvim", "adm_ssn"), ("🛠 Admin panel", "adm")]])
            return
    await show(cb, *await view())
