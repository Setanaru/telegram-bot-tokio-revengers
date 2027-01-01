"""📖 Mavsum kitobi: admin istagan payti yozilgan qismini yuklab oladi, o'yinchilar esa tugagan mavsum kitobini o'qiydi."""
from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import book, db, faces, game
from ..config import ADMIN_IDS
from ..ui import alert, grid, show, toast

router, admin = Router(), Router()
admin.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))
router.include_router(admin)
esc = game.esc
PAGE = 9
_busy = set()


@admin.callback_query(F.data.regexp(r"^adm_book(:p:\d+:\d+)?$"))
async def cb_book(cb: CallbackQuery):
    now = await game.season_no()
    n, page = map(int, cb.data.split(":")[2:]) if ":" in cb.data else (now, -1)
    t = await book.write(n)
    ch, last = t.chapters, max(0, (len(t.chapters) - 1) // PAGE)
    page = last if page < 0 else min(page, last)
    part = ch[page * PAGE:(page + 1) * PAGE]
    done = await book.over(n)
    text = f"📖 <b>{n}-MAVSUM KITOBI</b>\n\n" + ("✅ Mavsum tugagan, kitob to'liq." if done else "✍️ Kitob yozilyapti: har jang va voqea o'zi qo'shiladi. Mavsum tugaganda PDF hammaga o'zi yuboriladi.")
    text += "\n\n<b>Boblar</b>\n" + "\n".join(f"{c['no']}. <b>{esc(c['title'])}</b> — {esc(c['when'])}" for c in part) if part else "\n\nHali birorta voqea yozilmagan."
    if part:
        text += "\n\n<i>Butun kitobni yoki raqamini bosib bitta bobni yuklab oling. Oxirgi bob hali to'ldirilayotgan bo'lishi mumkin.</i>" if not done else "\n\n<i>Butun kitobni yoki raqamini bosib bitta bobni yuklab oling.</i>"
    rows = [[("📕 Hammasini yuklash" if done else "📕 Shu yergacha hammasi", f"adm_book:get:{n}:0")]] if part else []
    rows += grid([(f"{c['no']}-bob", f"adm_book:get:{n}:{c['no']}") for c in part], 3)
    rows += [[b for b in ((page > 0 and ("◀️ Oldingi", f"adm_book:p:{n}:{page - 1}")), (page < last and ("Keyingi ▶️", f"adm_book:p:{n}:{page + 1}"))) if b]] if last else []
    other = [r["season"] for r in await db.all("SELECT DISTINCT season FROM book WHERE season!=? ORDER BY season DESC LIMIT 3", n)]
    rows += [[(f"📚 {s}-mavsum", f"adm_book:p:{s}:0") for s in other]] if other else []
    if done and part:
        rows.append([("📢 Hammaga yuborish", f"adm_book:ask:{n}")])
    pic = await faces.count()
    text += f"\n\n📸 Rasmi bor sardorlar: {pic['has']}/{pic['has'] + pic['no']}" + (f", ko'rilmagani {pic['new']} ta" if pic["new"] else "")
    rows.append([("📸 Sardorlar rasmi" + (f" ({pic['new']})" if pic["new"] else ""), "adm_fc")])
    await show(cb, text, rows + [[("🔄 Yangilash", f"adm_book:p:{n}:{page}"), ("🛠 Admin panel", "adm")]])


@admin.callback_query(F.data.regexp(r"^adm_book:get:\d+:\d+$"))
async def cb_get(cb: CallbackQuery):
    n, only = map(int, cb.data.split(":")[2:])
    if cb.from_user.id in _busy:
        await alert(cb, "⏳ Oldingi fayl hali chizilyapti, biroz kuting.")
        return
    _busy.add(cb.from_user.id)
    try:
        await toast(cb, "✍️ Chizilyapti, bir necha soniya...")
        if only and not any(c["no"] == only for c in (await book.write(n)).chapters):
            await cb.message.answer("❗ Bunday bob yo'q.")
            return
        data = await book.build(cb.bot, n, only or None)
        await cb.bot.send_document(cb.from_user.id, book.file(data, n, only), caption=f"📖 {n}-mavsum kitobi" + (f", {only}-bob" if only else "") + ("" if await book.over(n) else "\n✍️ Davomi yozilyapti"))
    finally:
        _busy.discard(cb.from_user.id)


@admin.callback_query(F.data.regexp(r"^adm_book:ask:\d+$"))
async def cb_ask(cb: CallbackQuery):
    n = int(cb.data.split(":")[2])
    was = await db.get_setting(f"book_sent:{n}")
    await show(cb, f"📢 <b>{n}-mavsum kitobini hammaga yuborasizmi?</b>\n\nPDF har bir o'yinchiga, guruh va kanalga boradi." + ("\n\n⚠️ Bu kitob avval yuborilgan: hamma uni ikkinchi marta oladi." if was else ""),
               [[("✅ Ha, yuborilsin", f"adm_book:yes:{n}"), ("❌ Yo'q", f"adm_book:p:{n}:0")]])


@admin.callback_query(F.data.regexp(r"^adm_book:yes:\d+$"))
async def cb_yes(cb: CallbackQuery):
    n = int(cb.data.split(":")[2])
    if not await book.over(n):
        await alert(cb, "❗ Mavsum hali tugamagan: kitob mavsum oxirida yuboriladi.")
        return
    back = [[("📖 Kitob", f"adm_book:p:{n}:0"), ("🛠 Admin panel", "adm")]]
    await show(cb, "✍️ Kitob chizilyapti va yuborilyapti...", back)
    k = await book.publish(cb.bot, n, again=True)
    await show(cb, f"✅ Kitob {k} ta o'yinchiga yuborildi." if k else "❌ Kitob yuborilmadi. Birozdan keyin qayta urinib ko'ring.", back)


@router.callback_query(F.data.regexp(r"^season:b:\d+$"))
async def cb_read(cb: CallbackQuery, player):
    fid = await db.get_setting("book_file:" + cb.data.split(":")[2])
    if not fid:
        await alert(cb, "❗ Bu mavsum kitobi topilmadi.")
        return
    await toast(cb, "📖 Kitob yuborildi")
    await cb.bot.send_document(cb.from_user.id, fid, caption=book.caption(int(cb.data.split(":")[2])))
