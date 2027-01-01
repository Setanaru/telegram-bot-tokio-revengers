"""🕵️ Bitta qurilmadagi akkauntlar: bosh admin va bloklash vazifasi berilgan yordamchi ko'radi, tekshirib yopadi."""
from contextlib import suppress

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import device
from ..config import ADMIN_IDS
from ..staff import Can
from ..ui import alert, cut, show, toast

router = Router()
SHOWN = 8        # bitta sahifada ko'pi bilan shuncha akkaunt (xabar sig'ishi uchun)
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
                    "🔴 aynan bitta telefon\n🟡 juda o'xshash telefon, aniq dalil emas\n\n📱 — akkauntlarni solishtirish\n✅ — tekshirdim, ro'yxatdan olinsin. Shu telefonga yangi akkaunt qo'shilsa, yana chiqadi.")
    nav = ([("◀️", f"adm_gw:{go}:{page - 1}")] if page else []) + ([("▶️", f"adm_gw:{go}:{page + 1}")] if (page + 1) * per < len(all_) else [])
    w = 2 if checked else 4
    more = [("🕵️ Hamma qurilmalar", "adm_gw:tw")] if checked else [(f"🗂 Tekshirilgan ({old})", "adm_gw:old")] if old else []
    return "\n\n".join(text), [*(rows[i:i + w] for i in range(0, len(rows), w)), nav, more, *([[("🎮 O'yinli sovg'a", "adm_gw"), ("🎰 Kazino", "adm_cz")], [ADM]] if me in ADMIN_IDS else [[("🚫 Bloklash", "st_ban"), ADM]])]


async def device_page(me, n=0, k="") -> tuple:
    """Bitta qurilma: akkauntlarining holati yonma-yon, qaysi biri 2-akkaunt ekanini aniqlash uchun. n — ro'yxatdagi raqami yoki k — belgisi."""
    all_ = await device.groups(viewer=me)
    g = next((g for g in all_ + await device.groups(True, me) if device.key(g) == k), None) if k else all_[n - 1] if 1 <= n <= len(all_) else None
    if not g:
        return await twins_page(me)
    sure, kind, users = g
    got = [p for u in users[:SHOWN] if (p := await device.facts(u))]
    text = [f"{'🔴' if sure else '🟡'} <b>📱 {kind}</b> — {len(users)} ta akkaunt birga\n" + ("Aynan bitta telefon." if sure else "Juda o'xshash telefon, aniq dalil emas.")]
    text += [f"{i}. {device.profile(p)}" for i, p in enumerate(got, 1)] + ["\n".join(x) for x in [await device.ties(users)] if x] + list(filter(None, [device.verdict(got)]))
    if len(users) > SHOWN:
        text.append(f"… yana {len(users) - SHOWN} ta akkaunt")
    btn = device.cards([(cut(f"{'🚫' if p['banned'] else '👤'} {i}. {p['gang']}"), f"ap:{p['user_id']}:view") for i, p in enumerate(got, 1)], me)
    return "\n\n".join(text), [*(btn[i:i + 2] for i in range(0, len(btn), 2)), [("✅ Tekshirdim, yopish", f"adm_gw:ok:{device.key(g)}")] if g in all_ else [],
                                [("🕵️ Hamma qurilmalar", "adm_gw:tw"), ADM]]


@router.callback_query(Can("ban"), F.data.regexp(r"^adm_gw:((tw|old)(:\d{1,4})?|d:\d{1,4}|k:[0-9a-f]{10})$"))
async def cb_devices(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, act, arg = (cb.data.split(":") + [""])[:3]
    me = cb.from_user.id
    if act == "k":
        await show(cb, *await device_page(me, k=arg))
        return
    n = int(arg or 0)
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
