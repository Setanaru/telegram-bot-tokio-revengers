"""🕵️ Bitta qurilmadagi akkauntlar: bosh admin va bloklash vazifasi berilgan yordamchi ko'radi, tekshirib yopadi."""
from contextlib import suppress

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import device
from ..config import ADMIN_IDS
from ..staff import Can
from ..ui import alert, show, toast

router = Router()
ADM = ("🛠 Admin panel", "adm")


async def twins_page(me, page=0, checked=False) -> tuple:
    """Har qurilma alohida blok: ichida shu telefondagi akkauntlar birga. checked — admin tekshirib yopganlari."""
    all_, per, old = await device.groups(checked, me), 6, len(await device.groups(True, me))
    page = max(0, min(page, (len(all_) - 1) // per))
    head, go = ("🗂 <b>Tekshirilgan qurilmalar</b>", "old") if checked else ("🕵️ <b>Bitta qurilmadagi akkauntlar</b>", "tw")
    text, rows = [f"{head}\nQurilmalar: <b>{len(all_)}</b> ta" if all_ else f"{head}\n\n" + ("Hozircha yo'q." if checked or not old else "✅ Hammasi tekshirilgan.")], []
    for i, g in enumerate(all_[page * per:(page + 1) * per], page * per + 1):
        sure, kind, users = g
        text.append((await device.block(f"{'🔴' if sure else '🟡'} <b>{i}. 📱 {kind}</b> — {len(users)} ta akkaunt birga", users))[0] + (f"\n{await device.closed_by(g)}" if checked else ""))
        rows += [(f"↩️ {i}-ni qaytarish", f"adm_gw:un:{device.key(g)}")] if checked else [(f"📱 {i}", f"adm_gw:d:{i}"), (f"✅ {i}", f"adm_gw:ok:{device.key(g)}")]
    if all_:
        text.append("↩️ Qaytarsangiz, qurilma yana asosiy ro'yxatda turadi." if checked else
                    "🔴 aynan bitta telefon\n🟡 juda o'xshash telefon, aniq dalil emas\n\n📱 — akkauntlar kartasi\n✅ — tekshirdim, ro'yxatdan olinsin. Shu telefonga yangi akkaunt qo'shilsa, yana chiqadi.")
    nav = ([("◀️", f"adm_gw:{go}:{page - 1}")] if page else []) + ([("▶️", f"adm_gw:{go}:{page + 1}")] if (page + 1) * per < len(all_) else [])
    w = 2 if checked else 4
    more = [("🕵️ Hamma qurilmalar", "adm_gw:tw")] if checked else [(f"🗂 Tekshirilgan ({old})", "adm_gw:old")] if old else []
    return "\n\n".join(text), [*(rows[i:i + w] for i in range(0, len(rows), w)), nav, more, [("🎮 O'yinli sovg'a", "adm_gw"), ("🎰 Kazino", "adm_cz"), ADM] if me in ADMIN_IDS else [("🚫 Bloklash", "st_ban"), ADM]]


async def device_page(me, n) -> tuple:
    all_ = await device.groups(viewer=me)
    if not 1 <= n <= len(all_):
        return await twins_page(me)
    sure, kind, users = all_[n - 1]
    text, btn = await device.block(f"{'🔴' if sure else '🟡'} <b>{n}. 📱 {kind}</b> — {len(users)} ta akkaunt birga", users)
    return text + ("\n\nAynan bitta telefon." if sure else "\n\nJuda o'xshash telefon, aniq dalil emas."), [
        [("✅ Tekshirdim, yopish", f"adm_gw:ok:{device.key(all_[n - 1])}")], *([b] for b in device.cards(btn, me)), [("🕵️ Hamma qurilmalar", "adm_gw:tw"), ADM]]


@router.callback_query(Can("ban"), F.data.regexp(r"^adm_gw:((tw|old)(:\d{1,4})?|d:\d{1,4})$"))
async def cb_devices(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, act, arg = (cb.data.split(":") + [""])[:3]
    me, n = cb.from_user.id, int(arg or 0)
    await show(cb, *(await device_page(me, n) if act == "d" else await twins_page(me, n, act == "old")))


@router.callback_query(Can("ban"), F.data.regexp(r"^adm_gw:(ok|un|x):[0-9a-f.]{10,43}$"))
async def cb_checked(cb: CallbackQuery, state: FSMContext):
    """Admin qurilmani tekshirdi (ok — ro'yxatdan, x — kelgan xabardan) yoki yopilganini qaytardi (un)."""
    await state.clear()
    (_, act, keys), me = cb.data.split(":"), cb.from_user.id
    if act == "un":
        await device.uncheck(keys, me)
        await show(cb, *await twins_page(me, checked=True))
        return
    known = {device.key(g) for g in await device.groups(True, me)}
    closed = [await device.check(k, me) or k in known for k in keys.split(".")]
    if not all(closed):         # admin ko'rmagan akkaunt bilan birga yopilib ketmasin
        await alert(cb, "Bu telefonga yangi akkaunt qo'shilgan. Yangi ro'yxatni ko'ring.")
    elif act == "x":
        await toast(cb, "✅ Yopildi")
        with suppress(Exception):
            await cb.message.delete()
            return
    await show(cb, *await twins_page(me))
