"""🏴 Qamal sahifasi (qm) va uning admin boshqaruvi (adm_qm)."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import db, game, qamal, staff, warplan
from ..acts import log
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import local
from ..ui import BACK, alert, cut, grid, show

router = Router()
esc, num = game.esc, game.num
ADM = ("🛠 Admin panel", "adm")
PER = 8


@router.callback_query(F.data == "qm")
async def cb_qamal(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    s, ally = await qamal.mine(p), ("🤝 Ittifoq", "ally")
    if not s:
        await show(cb, "🏴 <b>Qamal</b>\n\n" + ("Hozir ittifoqingiz ko'chalari tinch." if p["commander_id"] else "Qamal faqat ittifoqlarga keladi.")
                   + f"\n\nUrush kunlari raqib to'da eng kuchli ittifoqlarning bir nechta ko'chasiga birdan bostirib kirishi mumkin. Xabari {QAMAL_LEAD} soat oldin chiqadi: qaysi ko'chaga kim kelishi ko'rinadi.", [[ally, BACK]])
        return
    ts = game.now()
    when = f"⏱ Soat <b>{local(s['at']):%H:%M}</b> da kelishadi: {game.left(max(60, s['at'] - ts))} qoldi" if s["at"] > ts else "⚔️ Ular shu yerda!"
    beats = {v: k for k, v in BEATS.items()}
    await show(cb, f"🏴 <b>QAMAL: {s['gang'].upper()}</b>\n🤝 {esc(s['name'])}\n\n{when}\n\n{await qamal.fronts(s)}\n\n"
                   "🎯 Ustun turlar: " + ", ".join(f"{UNITS[u]['emoji']} ga qarshi {UNITS[beats[u]]['emoji']}" for u in UNITS) +
                   f"\n🛡 Ittifoqdosh ko'chasiga yuborganingizni jang yo'q paytda istalgan vaqt qaytarasiz.\n🎁 Saqlangan ko'cha uchun qatnashganlarga pul va {QAMAL_XP} obro', hammasi saqlansa {QAMAL_FULL} barobar.",
               await qamal.rows(s) + [[("🔄 Yangilash", "qm")], [ally, BACK]])


@router.callback_query(staff.Can("raid"), F.data.regexp(r"^adm_qm(:(sw|go:\d{1,15}|x:\d{1,12}|p:\d{1,3}))?$"))
async def cb_admin(cb: CallbackQuery):
    """sw — yoqish/o'chirish, go:<ittifoq> — hozir boshlash, x:<qamal> — bekor qilish, p:<sahifa> — ittifoqlar."""
    _, act, arg = (cb.data + "::").split(":")[:3]
    me, arg = cb.from_user.id, int(arg or 0)
    if act == "sw":
        on = await qamal.enabled()
        await db.set_setting("qamal_off", "1" if on else "0")
        await log(me, f"Qamallar {'o‘chirildi' if on else 'yoqildi'}".replace("‘", "'"), "qamal", "", "⏸" if on else "✅")
    elif act == "go":
        s, why = await qamal.start(cb.bot, arg)
        if s:
            await log(me, f"Qamal: {s['gang']} → {s['name']}, {len(s['rows'])} ko'cha", "qamal", s["id"], f"{s['gang']} → {s['name']}")
        await alert(cb, why or f"🏴 {s['gang']} yo'lga chiqdi: {s['name']}, {len(s['rows'])} ta ko'cha. Ittifoqqa va guruhga xabar ketdi.")
    elif act == "x":
        s = next((x for x in await qamal.load() if x["id"] == arg), None)
        if s and await qamal.stop(cb.bot, arg):
            await log(me, f"Qamal bekor qilindi: {s['gang']} → {s['name']}")
            await alert(cb, "🕊 Qamal bekor qilindi, kelganlar qaytib ketdi.")
        else:
            await alert(cb, "Bu qamal allaqachon tugagan.")
    on, all_, due, rest = await qamal.enabled(), await qamal.load(), await qamal.opening(True), await qamal.rested()
    some = await qamal.targets(game.now() + QAMAL_LEAD * 3600, {s["cid"] for s in all_})
    page = max(0, min(arg if act == "p" else 0, (len(some) - 1) // PER))
    text = (f"🏴 <b>Qamal</b> — {'yoniq ✅' if on else '''o'chiq ⏸'''}\n\nUrush kuni raqib to'da eng kuchli {QAMAL_MANY} ta ittifoqning bir nechta ko'chasiga birdan keladi. Xabari urushdan {QAMAL_LEAD + QAMAL_BEFORE} soat oldin chiqadi, "
            f"{QAMAL_LEAD} soatdan keyin yetib kelishadi. Haydalmasa, ko'cha {ROAM_HOLD_H} soatda egasiz qoladi.\n\n💪 Dushman kuchi: ittifoqnikining <b>{round(QAMAL_PART * 100)}%</b>i (🎛 Qoidalar → Qiyinlik)\n"
            f"🗓 Keyingisi: " + (f"{warplan.when(due[0])}" if due and on else "rejada yo'q"))
    for s in all_:
        when = f"soat {local(s['at']):%H:%M} da keladi" if s["at"] > game.now() else "jang ketyapti"
        text += f"\n\n🏴 <b>{s['gang']} → {esc(s['name'])}</b>, {when}\n{await qamal.fronts(s)}"
    if some:
        text += "\n\n👇 <b>Mos ittifoqlar</b> (kuchlisidan boshlab):\n" + "\n".join(
            f"{i}. {esc(a['name'])} — 💪 {num(a['power'])}, 🗺 {min(QAMAL_FRONTS, len(a['streets']))} ta ko'cha" + (" 💤" if a["cid"] in rest else "") for i, a in list(enumerate(some, 1))[page * PER:(page + 1) * PER]) + (
            f"\n💤 — yaqinda qamal bo'lgan, o'zi {QAMAL_REST_D} kun dam oladi" if any(a["cid"] in rest for a in some) else "")
    else:
        text += f"\n\nHozir mos ittifoq yo'q: kamida {QAMAL_GANGS} ta faol to'dasining 2 tadan ko'chasi bo'lishi kerak."
    nav = ([("◀️", f"adm_qm:p:{page - 1}")] if page else []) + ([("▶️", f"adm_qm:p:{page + 1}")] if (page + 1) * PER < len(some) else [])
    await show(cb, text, grid([(cut(f"🚀 {a['name']}"), f"adm_qm:go:{a['cid']}") for a in some[page * PER:(page + 1) * PER]], 2) + [nav]
               + grid([(cut(f"🕊 Bekor: {s['name']}"), f"adm_qm:x:{s['id']}") for s in all_], 2) + [[("⏸ O'chirish" if on else "▶️ Yoqish", "adm_qm:sw")] + [("🎛 Qiyinlik", "adm_tn:g:hard")] * (me in ADMIN_IDS), [("🥷 Bezorilar", "adm_raid"), ADM]])
