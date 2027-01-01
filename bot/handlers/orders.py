"""💳 VIP to'lovlar: cheklarni tasdiqlash, rad etish va to'lovlar tarixi. Bosh admin va «To'lovlar» vazifasidagi yordamchi uchun."""
import html
import logging
from contextlib import suppress
from datetime import timedelta

from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import db, game, staff
from .. import msg as msg_
from ..acts import log as write
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import local
from ..ui import alert, cut, grid, kb, show, toast

router = Router()
router.callback_query.filter(staff.Can("pay"))
log = logging.getLogger(__name__)
esc = lambda s: html.escape(str(s), quote=False)
som = lambda n: f"{int(n):,}".replace(",", " ") + f" {PAY_CURRENCY}"
ADM = ("🛠 Admin panel", "adm")
PER = 10
MARK = {"pending": "⏳", "approved": "✅", "rejected": "❌"}
title = lambda o: ALL_PACKS[o["pack"]]["title"] if o["pack"] in ALL_PACKS else o["pack"]


async def order_caption(o) -> str:
    p = await game.get_player(o["user_id"])
    who = (f"<b>{esc(p['gang'])}</b> ({esc(p['name'])}" + (f", @{esc(p['username'])}" if p.get("username") else "") + f", ID <code>{p['user_id']}</code>)") if p else f"ID <code>{o['user_id']}</code>"
    base = ALL_PACKS[o["pack"]]["price"] if o["pack"] in ALL_PACKS else 0
    return (f"🧾 <b>VIP to'lov — buyurtma №{o['id']}</b>\n\n👤 {who}\n"
            f"📦 {title(o)}\n💰 Summa: <b>{som(o['price'])}</b>" + (f" (🏷 chegirma bilan, asli {som(base)})" if o["price"] < base else "") + "\n"
            + ("🔁 Pack o'yinchida bor: faqat mukofotlari beriladi, muddat uzaytirilmaydi\n" if o["status"] == "pending" and await game.pack_left(o["user_id"], o["pack"], o["id"]) else "") +
            f"🕒 {game.left(game.now() - o['created'])} oldin" + ("\n\nKartangizga shu summa tushganini tekshiring." if o["status"] == "pending" else ""))


def order_kb(oid):
    return kb([[("✅ Tasdiqlash", f"vok:{oid}"), ("❌ Rad etish", f"vno:{oid}")]])


async def send_order(bot, chat_id, o):
    """Chek navbat orqali boradi: Telegram bir lahza javob bermasa yoki bot o'chib qolsa ham yo'qolmaydi."""
    await msg_.notify(bot, chat_id, await order_caption(o), order_kb(o["id"]) if o["status"] == "pending" else kb([[("⬅️ To'lovlar", "adm_ordh")]]), file=("photo:" if o["file_type"] == "photo" else "") + o["file_id"])


async def arrived(bot, oid):
    """Yangi chek keldi: bosh admin va to'lovlarga qarovchi yordamchilarga boradi (o'zining chekini yordamchi ko'rmaydi)."""
    o = await db.one("SELECT * FROM orders WHERE id=?", oid)
    for a in staff.crew("pay"):
        if a in ADMIN_IDS or a != o["user_id"]:
            await send_order(bot, a, o)


async def close_order_message(cb: CallbackQuery, oid, note: str):
    """Chek ostiga natijani yozib, tugmalarini olib tashlaydi (eski xabarning o'zi kelmaydi, shuning uchun raqami bo'yicha)."""
    with suppress(Exception):
        o = await db.one("SELECT * FROM orders WHERE id=?", oid)
        await cb.bot.edit_message_caption(chat_id=cb.message.chat.id, message_id=cb.message.message_id,
                                          caption=f"{await order_caption(o)}\n\n{note}", reply_markup=kb([[("↩️ Adashdim, qayta ochish", f"adm_ordh:b:{oid}")]]) if o["status"] == "rejected" else None)


async def own(cb, oid) -> bool:
    """Yordamchi o'z to'lovini o'zi tasdiqlay olmaydi."""
    if cb.from_user.id not in ADMIN_IDS and await db.val("SELECT 1 FROM orders WHERE id=? AND user_id=?", oid, cb.from_user.id):
        await alert(cb, "Bu sizning to'lovingiz: uni bosh admin ko'rib chiqadi.")
        return True
    return False


@router.callback_query(F.data.regexp(r"^vok:\d{1,9}$"))
async def cb_approve(cb: CallbackQuery):
    oid = int(cb.data[4:])
    if await own(cb, oid):
        return
    text = o = None
    try:                    # tasdiq va pack birga saqlanadi: xato chiqsa, buyurtma navbatda qoladi va pack chala berilmaydi
        async with db.part():
            # bir vaqtda ikki admin bossa ham pack faqat bir marta beriladi
            if await db.change("UPDATE orders SET status='approved', decided_by=?, decided_at=? "
                               "WHERE id=? AND status='pending'", cb.from_user.id, game.now(), oid):
                o = await db.one("SELECT * FROM orders WHERE id=?", oid)
                again = bool(await game.pack_left(o["user_id"], o["pack"], oid))
                await db.run("UPDATE orders SET extended=? WHERE id=?", int(not again), oid)
                text = await game.apply_pack(o["user_id"], o["pack"], again)
    except Exception:
        log.exception("pack berilmadi: buyurtma №%s", oid)
        await alert(cb, f"⚠️ Xato chiqdi! Pack berilmadi, buyurtma №{oid} navbatda qoldi. Birozdan keyin tugmani qayta bosing.")
        return
    if not text:
        o = await db.one("SELECT * FROM orders WHERE id=?", oid)
        await alert(cb, f"Bu buyurtma allaqachon ko'rib chiqilgan ({ {'approved': 'tasdiqlangan', 'rejected': 'rad etilgan'}.get(o['status'], o['status']) if o else 'topilmadi'}).")
        await close_order_message(cb, oid, "ℹ️ Allaqachon ko'rib chiqilgan.")
        return
    await game.notify(cb.bot, o["user_id"], f"✅ To'lovingiz tasdiqlandi! (buyurtma №{oid})\n\n{text}\n\nRahmat! 🙏",
                      kb(([[("🎴 Personaj ochish", "hx")]] if ALL_PACKS[o["pack"]].get("heroes") else [[("🎀 Support girl ochish", "sg")]] if ALL_PACKS[o["pack"]].get("girls") else []) + [[("💎 VIP", "vip"), ("⬅️ Bosh menyu", "menu")]]))
    await record(cb, o, "tasdiqlandi")
    await toast(cb, "✅ Tasdiqlandi, pack berildi.")
    await close_order_message(cb, oid, f"✅ TASDIQLANDI — {esc(cb.from_user.full_name)}")


async def record(cb, o, done):
    p = await game.get_player(o["user_id"])
    await write(cb.from_user.id, f"{p['gang'] if p else o['user_id']}: №{o['id']} {title(o)}, {som(o['price'])} — to'lov {done}", "pay", "", f"№{o['id']} {done}", [[("🧾 Buyurtma", f"adm_ordh:v:{o['id']}")]])


@router.callback_query(F.data.regexp(r"^vno:\d{1,9}$"))
async def cb_reject(cb: CallbackQuery):
    oid = int(cb.data[4:])
    if await own(cb, oid):
        return
    if not await db.change("UPDATE orders SET status='rejected', decided_by=?, decided_at=? "
                           "WHERE id=? AND status='pending'", cb.from_user.id, game.now(), oid):
        await alert(cb, "Bu buyurtma allaqachon ko'rib chiqilgan.")
        await close_order_message(cb, oid, "ℹ️ Allaqachon ko'rib chiqilgan.")
        return
    o = await db.one("SELECT * FROM orders WHERE id=?", oid)
    await game.notify(cb.bot, o["user_id"],
                      f"❌ Buyurtma №{oid} ({title(o)}) bo'yicha to'lov tasdiqlanmadi.\n\n"
                      "Pul kartaga tushmagan yoki chek noto'g'ri. Xato deb o'ylasangiz, rasmiy guruhda adminga "
                      "buyurtma raqamini aytib yozing.", kb([[("💎 VIP do'kon", "vip")]]))
    await record(cb, o, "rad etildi")
    await toast(cb, "❌ Rad etildi.")
    await close_order_message(cb, oid, f"❌ RAD ETILDI — {esc(cb.from_user.full_name)}")


@router.callback_query(F.data == "adm_orders")
async def cb_orders(cb: CallbackQuery):
    orders = await db.all("SELECT * FROM orders WHERE status='pending' ORDER BY id LIMIT 10")
    if not orders:
        await alert(cb, "Tasdiq kutayotgan to'lov yo'q.")
        return
    await toast(cb, f"{len(orders)} ta buyurtma yuborilmoqda...")
    for o in orders:
        await send_order(cb.bot, cb.from_user.id, o)


# ------------------------------------------------------------------ tarix
@router.callback_query(F.data.regexp(r"^adm_ordh(:\d{1,5}(:[ar])?)?$"))
async def cb_history(cb: CallbackQuery):
    """adm_ordh:<bet>[:a tasdiqlangan | r rad etilgan]. Jami tushum faqat bosh adminga ko'rinadi."""
    n, _, only = (cb.data[9:] or "0").partition(":")
    st = {"a": "approved", "r": "rejected"}.get(only, "")
    where = "price>0 AND file_id IS NOT NULL AND (?='' OR status=?)"
    all_ = await db.val(f"SELECT COUNT(*) FROM orders WHERE {where}", st, st)
    n = max(0, min(int(n), (all_ - 1) // PER))
    rows = await db.all(f"SELECT o.*, p.gang FROM orders o LEFT JOIN players p ON p.user_id=o.user_id WHERE {where.replace('price', 'o.price').replace('status', 'o.status')} ORDER BY o.status='pending' DESC, o.id DESC LIMIT ? OFFSET ?", st, st, PER, n * PER)
    pend = await db.val("SELECT COUNT(*) FROM orders WHERE status='pending'")
    text = f"🧾 <b>To'lovlar</b>{': tasdiqlangan' if only == 'a' else ': rad etilgan' if only == 'r' else ''}\n\n"
    if cb.from_user.id in ADMIN_IDS:
        day = local().replace(hour=0, minute=0, second=0, microsecond=0)
        sums = [await db.one("SELECT COUNT(*) c, COALESCE(SUM(price),0) s FROM orders WHERE status='approved' AND price>0 AND decided_at>=?", int(x.timestamp())) for x in (day, day - timedelta(days=6), day.replace(day=1))]
        text += "💰 " + " · ".join(f"{t}: <b>{som(r['s'])}</b> ({r['c']})" for t, r in zip(("Bugun", "7 kun", "Shu oy"), sums)) + "\n"
    text += f"⏳ Tasdiq kutayotgan: <b>{pend}</b>\n\n" + ("\n".join(f"{MARK.get(o['status'], '▫️')} №{o['id']} · {local(o['created']):%d.%m %H:%M} · <b>{esc(o['gang'] or o['user_id'])}</b> — {title(o)}, {som(o['price'])}" for o in rows) or "Hali to'lov yo'q.")
    go = lambda m, k=only: f"adm_ordh:{m}" + (f":{k}" if k else "")
    nav = ([("◀️", go(n - 1))] if n else []) + ([("▶️", go(n + 1))] if (n + 1) * PER < all_ else [])
    await show(cb, text, [[(f"⏳ Cheklarni ko'rish ({pend})", "adm_orders")]] * bool(pend) + grid([(cut(f"{MARK.get(o['status'], '▫️')} №{o['id']} {o['gang'] or ''}"), f"adm_ordh:v:{o['id']}") for o in rows], 2)
               + [nav, [(("• " if only == k else "") + t, go(0, k)) for t, k in (("Hammasi", ""), ("✅ Tasdiq", "a"), ("❌ Rad", "r"))], [ADM]])


@router.callback_query(F.data.regexp(r"^adm_ordh:[vcb]:\d{1,9}$"))
async def cb_order(cb: CallbackQuery):
    """v — ko'rish, c — chekini yuborish, b — adashib rad etilganini qayta ochish."""
    _, act, oid = cb.data.split(":")
    o = await db.one("SELECT * FROM orders WHERE id=?", int(oid))
    if not o:
        await alert(cb, "Buyurtma topilmadi.")
        return
    if act == "c" and o["file_id"]:
        await send_order(cb.bot, cb.from_user.id, o)
        await toast(cb, "📎 Chek yuborildi")
        return
    if act == "b" and not await own(cb, o["id"]):
        if await db.val("SELECT 1 FROM orders WHERE user_id=? AND status='pending'", o["user_id"]):
            await alert(cb, "Bu o'yinchining boshqa to'lovi tasdiq kutyapti. Avval uni ko'rib chiqing.")
        elif await db.change("UPDATE orders SET status='pending', decided_by=NULL, decided_at=NULL WHERE id=? AND status='rejected'", o["id"]):
            o = await db.one("SELECT * FROM orders WHERE id=?", o["id"])
            await record(cb, o, "qayta ochildi")
            await send_order(cb.bot, cb.from_user.id, o)
            await toast(cb, "↩️ Qayta ochildi, chek pastda")
    by = await game.get_player(o["decided_by"]) if o["decided_by"] else None
    await show(cb, await order_caption(o) + f"\n\n{MARK.get(o['status'], '▫️')} <b>{ {'pending': 'Tasdiq kutyapti', 'approved': 'Tasdiqlangan', 'rejected': 'Rad etilgan'}.get(o['status'], o['status'])}</b>"
               + (f" — {local(o['decided_at']):%d.%m.%Y %H:%M}" if o["decided_at"] else "") + (f", 👮 {esc(by['name'])}" if by else ""),
               ([[("✅ Tasdiqlash", f"vok:{oid}"), ("❌ Rad etish", f"vno:{oid}")]] if o["status"] == "pending" else []) + ([[("📎 Chekni ko'rish", f"adm_ordh:c:{oid}")]] if o["file_id"] else [])
               + ([[("↩️ Qayta ochish", f"adm_ordh:b:{oid}")]] if o["status"] == "rejected" else []) + [[("👤 Kartasi", f"ap:{o['user_id']}:view"), ("🧾 To'lovlar", "adm_ordh")], [ADM]])
