"""🎮 Admin: o'yinli sovg'a tayyorlash, yuborish va natijasi."""
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, device, game, giveaway, staff
from ..acts import log
from ..chats import CHATS
from ..config import GIFT_URL
from ..data import *  # noqa: F401,F403
from ..ui import Admin, alert, kb, show

router = Router()
router.message.filter(staff.Allowed())
router.callback_query.filter(staff.Allowed())
esc = game.esc
ADM = ("🛠 Admin panel", "adm")
CANCEL = [[("❌ Bekor qilish", "adm_gw")]]
PAGES_HELP = ("📄 Mini ilova sahifasi ochilmayapti: {}.\n\nBuni bir marta yoqish kerak:\n1. GitHub'da omboringizni oching → <b>Settings</b> → <b>Pages</b>\n"
              "2. Source: <b>Deploy from a branch</b>\n3. Branch: <b>main</b>, papka: <b>/docs</b> → <b>Save</b>\n4. 2 daqiqa kutib, qayta urinib ko'ring\n\nSahifa: {}")


async def view(me) -> tuple:
    g, more = await giveaway.active(), []
    if staff.can(me, "ban") and ((twins := len(await device.groups())) or await device.groups(True)):
        more = [(f"🕵️ Bir qurilma ({twins})", "adm_gw:tw")]
    if g:
        return (f"🎮 <b>O'yinli sovg'a</b> — ketyapti ✅\n\n🎁 {esc(g['name'])}\n💰 {giveaway.prize(g)}\n👥 Oldi: <b>{await giveaway.taken(g['id'])}</b> kishi\n"
                f"⏳ Tugashiga: {game.left(max(60, g['until'] - game.now()))}\n\n<i>Olgan odamda xabar darrov o'chadi. Muddati tugaganda kanal, guruh va qolganlardagisi ham o'chadi.</i>",
                [[("🔄 Yangilash", "adm_gw"), ("⛔ Tugatish", "adm_gw:stop")], more, [ADM]])
    d = await giveaway.draft()
    return (f"🎮 <b>O'yinli sovg'a</b>\n\n✏️ Nomi: <b>{esc(d['name'] or 'yozilmagan')}</b>\n💰 Miqdori: <b>{giveaway.prize(d) or 'yozilmagan'}</b>\n⏳ Muddati: <b>{d['hours']} soat</b>\n\n"
            "«🎁 Olish» tugmasi kichik o'yinni ochadi. Yutgan odam sovg'ani oladi va xabari o'chadi. 3 marta yutqazganga berilmaydi.\n\nQayerga yuborilsin:",
            [[("✏️ Nomi", "adm_gw:name"), ("💰 Miqdori", "adm_gw:sum")], [(("• " if d["hours"] == h else "") + f"{h} soat", f"adm_gw:h:{h}") for h in GIFT_HOURS],
             *[[(("✅ " if k in d["chats"] else "▫️ ") + t, f"adm_gw:c:{k}")] for k, t in giveaway.WHERE.items()], [("📨 Yuborish", "adm_gw:ask")], more, [ADM]])


@router.callback_query(F.data.regexp(r"^adm_gw(:(name|sum|ask|go|force|stop|stop2|h:\d{1,2}|c:\w+))?$"))
async def cb_giveaway(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, act, arg = (cb.data.split(":") + ["", ""])[:3]
    g, d = await giveaway.active(), await giveaway.draft()
    if act == "stop" and g:
        await show(cb, f"⛔ <b>{esc(g['name'])}</b> hozir tugatilsinmi?\n\nHamma sovg'a xabari o'chadi, olmaganlar endi ololmaydi.", [[("✅ Ha, tugatish", "adm_gw:stop2"), ("❌ Yo'q", "adm_gw")]])
        return
    if act == "stop2" and g:
        await giveaway.finish(cb.bot, g)
        await log(cb.from_user.id, f"O'yinli sovg'a tugatildi: {g['name']}", "gw", "", "tugatdi")
    if act in ("", "stop", "stop2"):
        await show(cb, *await view(cb.from_user.id))
        return
    if g:               # eski xabardagi tugma
        await alert(cb, "Hozir bitta sovg'a ketyapti. Avval uni tugating.")
        await show(cb, *await view(cb.from_user.id))
        return
    if act == "name":
        await state.set_state(Admin.gw_name)
        await show(cb, "✏️ Sovg'a nomini yozing (40 belgigacha).\nMasalan: <code>Yangi yil sovg'asi</code>", CANCEL)
        return
    if act == "sum":
        await state.set_state(Admin.gw_sum)
        await show(cb, "💰 Miqdorini yozing: <code>yuan oziq obro'</code>\nMasalan: <code>1000 500 50</code>\n\nKeraksizi o'rniga 0 yozing.", CANCEL)
        return
    if act == "h" and int(arg) in GIFT_HOURS:
        await giveaway.save(d | {"hours": int(arg)})
    elif act == "c" and arg in giveaway.WHERE:
        await giveaway.save(d | {"chats": [k for k in giveaway.WHERE if (k in d["chats"]) != (k == arg)]})
    elif act in ("ask", "go", "force"):
        bad = "Avval nomini yozing." if not d["name"] else "Avval miqdorini yozing." if not giveaway.prize(d) else "Qayerga yuborishni tanlang." if not d["chats"] else ""
        if bad:
            await alert(cb, bad)
            return
        if act == "ask":
            n = await db.val("SELECT COUNT(*) FROM players WHERE banned=0")
            lost = [t for k, t in giveaway.WHERE.items() if k != "dm" and k in d["chats"] and not CHATS[k]["id"]]
            await show(cb, "👁 <b>Shunday ko'rinadi:</b>\n\n" + giveaway.text_of(d | {"until": game.now() + d["hours"] * 3600}) + "\n\n➖➖➖\n📨 Yuboriladi: " + ", ".join(giveaway.WHERE[k] for k in d["chats"])
                       + (f"\n👥 O'yinchilar: {n} ta" if "dm" in d["chats"] else "") + (f"\n⚠️ Ulanmagan: {', '.join(lost)}" if lost else ""),
                       [[("🚀 Yuborish", "adm_gw:go"), ("✏️ O'zgartirish", "adm_gw")]])
            return
        why = "" if act == "force" else await giveaway.page_error()
        if why:
            await show(cb, PAGES_HELP.format(why, GIFT_URL), [[("🔄 Qayta urinish", "adm_gw:go")]] + ([[("📨 Sahifa menda ochiladi, yuborilsin", "adm_gw:force")]] if "serverdan" in why else []) + [[("🎮 O'yinli sovg'a", "adm_gw"), ADM]])
            return
        if g := await giveaway.start(cb.bot, cb.from_user.id, d):
            await log(cb.from_user.id, f"O'yinli sovg'a: {g['name']}, {giveaway.prize(g)}, {d['hours']} soat", "gw", g["id"], g["name"])
    await show(cb, *await view(cb.from_user.id))


@router.message(Admin.gw_name, F.text, ~F.text.startswith("/"))
async def msg_name(msg: Message, state: FSMContext):
    name = " ".join(msg.text.split())
    if len(name) > 40:
        await msg.answer("❗ 40 belgidan oshmasin. Qayta yozing:", reply_markup=kb(CANCEL))
        return
    await done(msg, state, {"name": name})


@router.message(Admin.gw_sum, F.text, ~F.text.startswith("/"))
async def msg_sum(msg: Message, state: FSMContext):
    m = re.fullmatch(r"([0-9]{1,6})\s+([0-9]{1,6})(?:\s+([0-9]{1,4}))?", msg.text.strip())
    if not m or not any(int(x or 0) for x in m.groups()):
        await msg.answer("❗ Format: <code>yuan oziq obro'</code>, masalan <code>1000 500 50</code>", reply_markup=kb(CANCEL))
        return
    await done(msg, state, {"yuan": int(m[1]), "food": int(m[2]), "xp": int(m[3] or 0)})


async def done(msg, state, part):
    await state.clear()
    await giveaway.save(await giveaway.draft() | part)
    text, rows = await view(msg.from_user.id)
    await msg.answer(text, reply_markup=kb(rows))
