"""📖 Komiksdagi rasm: ro'yxatdan o'tishda so'rash, profildan almashtirish va adminning ko'rib chiqishi."""
import html
import json
import logging
from contextlib import suppress

from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message

from .. import book, db, faces, game, staff
from .. import msg as msg_
from ..acts import log as write
from ..ui import BACK, Player, alert, kb, show, show_photo, toast
from .menu import menu_view, send_menu

router, admin = Router(), Router()
admin.callback_query.filter(staff.Allowed())
router.include_router(admin)
log = logging.getLogger(__name__)
esc = lambda s: html.escape(str(s), quote=False)
SEE, PROFILE = ("👀 Komiksda ko'rish", "cf:see"), ("👤 Profil", "profile")
LATER = [[faces.MINE], [("⏭ Keyinroq", "cf:skip")]]
SMALL = "❗ Bu rasm juda kichik, komiksda xira chiqadi. Kattaroq rasm yuboring."
_album: dict[int, str] = {}         # bir nechta rasm birga yuborilsa, faqat birinchisi olinadi


def repeat(m: Message) -> bool:
    if not m.media_group_id:
        return False
    was, _album[m.from_user.id] = _album.get(m.from_user.id), m.media_group_id
    return was == m.media_group_id


async def ask(m: Message, state: FSMContext, gang) -> None:
    """Ro'yxatdan o'tishning oxirgi qadami. Rasm yuborilsa ham, «Keyinroq» bosilsa ham bosh menyu ochiladi."""
    await state.set_state(Player.face)
    await state.set_data({"new": 1})
    await m.answer(faces.welcome(gang), reply_markup=kb(LATER))


async def keep(m: Message, p, state: FSMContext, sizes, reply) -> None:
    """Rasmni qabul qiladi. reply(matn, tugmalar) — javob yo'li."""
    best, waiting = faces.pick(sizes), await state.get_state() == Player.face.state
    new = waiting and (await state.get_data()).get("new")
    if not best:
        await reply(SMALL, LATER if new else [[("📖 Komiks", "cf"), BACK]])
        return
    if waiting:                 # boshqa bo'limda boshlagan ishi (masalan, to'lov cheki kutilayotgani) buzilmasin
        await state.clear()
    await faces.put(m.bot, p["user_id"], best)
    await reply(f"✅ Rasm qabul qilindi! Endi komiksda <b>{esc(p['gang'])}</b> sardori shu ko'rinishda chiqadi.", [[SEE]] + [[PROFILE, BACK]] * (not new))
    if new:
        await send_menu(m, p)


@router.callback_query(F.data == "cf")
async def cb_face(cb: CallbackQuery, player, state: FSMContext):
    p = await game.get_player(player["user_id"])
    await state.set_state(Player.face)
    await state.set_data({})
    has = bool(p["face_id"])
    text = (f"📖 <b>Komiksdagi rasmingiz</b>\n\n" + (f"Mavsum oxirida chiqadigan komiksda <b>{esc(p['gang'])}</b> sardori shu rasm bilan chiqadi. Almashtirish uchun yangisini yuboring." if has else
            f"Hali rasm yubormagansiz: mavsum komiksida <b>{esc(p['gang'])}</b> sardori oddiy chizilgan yuz bilan chiqadi.") + f"\n\n{faces.HOW}")
    rows = [[faces.MINE]] + [[SEE], [("🗑 Olib tashlash", "cf:x")]] * has + [[PROFILE, BACK]]
    await show_photo(cb, p["face_id"], text, rows, swap=True)


@router.callback_query(F.data == "cf:me")
async def cb_mine(cb: CallbackQuery, player, state: FSMContext):
    try:
        sizes = await faces.own(cb.bot, player["user_id"])
    except Exception as e:
        log.info("telegramdagi rasmi olinmadi (%s): %s", player["user_id"], e)
        sizes = []
    if not faces.pick(sizes):
        await alert(cb, "❗ Telegramda rasmingiz yo'q yoki u yashirilgan. Shu yerga oddiy rasm yuboring.")
        if await state.get_state() is None:
            await state.set_state(Player.face)
        return
    await keep(cb.message, player, state, sizes, lambda text, rows: show(cb, text, rows))


@router.callback_query(F.data == "cf:skip")
async def cb_skip(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    await toast(cb, "Istagan payt: 👤 Profil → 📖 Komiks")
    await show(cb, *await menu_view(player))


@router.callback_query(F.data == "cf:x")
async def cb_remove(cb: CallbackQuery, player, state: FSMContext):
    await faces.drop(player["user_id"])
    await toast(cb, "🗑 Olib tashlandi")
    await cb_face(cb, player, state)


@router.callback_query(F.data == "cf:see")
async def cb_see(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    if not p["face_id"]:
        await alert(cb, "❗ Avval rasm yuboring.")
        return
    await toast(cb, "✍️ Chizilyapti...")
    data = await book.sample(cb.bot, p)
    if not data:
        await cb.message.answer("❗ Rasmni Telegramdan olib bo'lmadi. Qaytadan yuborib ko'ring.", reply_markup=kb([[("📖 Komiks", "cf"), BACK]]))
        return
    await cb.bot.send_document(p["user_id"], BufferedInputFile(data, "Komiksdan_namuna.pdf"), caption="👀 Sardoringiz komiksda shunday ko'rinadi. Yoqmasa, boshqa rasm yuboring.",
                               reply_markup=kb([[("🖼 Boshqa rasm", "cf"), BACK]]))


@router.message(Player.face, F.photo)
async def msg_face(msg: Message, player, state: FSMContext):
    if not repeat(msg):
        await keep(msg, player, state, msg.photo, lambda text, rows: msg.answer(text, reply_markup=kb(rows)))


@router.message(Player.face, ~F.text.startswith("/"))
async def msg_wrong(msg: Message, state: FSMContext):
    await msg.answer("📸 Komiks uchun rasm yuboring (fayl yoki video emas, oddiy rasm qilib).", reply_markup=kb(LATER if (await state.get_data()).get("new") else [[faces.MINE], [PROFILE, BACK]]))


# ------------------------------------------------------------------ hech narsa bosmay yuborilgan rasm
@router.message(StateFilter(None), F.photo)
async def msg_loose(msg: Message):
    """So'rovga to'g'ridan to'g'ri rasm bilan javob berishadi. To'lov cheki adashib komiksga tushmasligi uchun so'rab olinadi."""
    if not repeat(msg):
        await msg.answer_photo(msg.photo[-1].file_id, caption="📖 Komiksda sardoringiz shu rasm bilan chiqsinmi?\n\n🧾 Bu to'lov cheki bo'lsa: 💎 VIP do'kondan packni tanlab, o'sha yerda yuboring.",
                               reply_markup=kb([[("✅ Ha, shu rasm", "cf:ok"), ("❌ Yo'q", "cf:no")], [("💎 VIP do'kon", "vip")]]))


@router.callback_query(F.data == "cf:ok")
async def cb_ok(cb: CallbackQuery, player, state: FSMContext):
    sizes = getattr(cb.message, "photo", None)
    if not sizes:
        await alert(cb, "❗ Rasm topilmadi. Uni qaytadan yuboring.")
        return
    await keep(cb.message, player, state, sizes, lambda text, rows: show(cb, text, rows))


@router.callback_query(F.data == "cf:no")
async def cb_no(cb: CallbackQuery):
    with suppress(Exception):
        await cb.message.delete()


# ------------------------------------------------------------------ admin: rasmlarni ko'rib chiqish
HOME = [("📖 Kitob", "adm_book"), ("🛠 Admin panel", "adm")]


async def gallery(cb: CallbackQuery, i=None):
    """i — hamma rasmlar ichidagi tartib raqami (yangisi oldin); berilmasa — hali ko'rilmaganlarining birinchisi."""
    n = await faces.count()
    new = i is None
    if new:
        p = await db.one("SELECT * FROM players WHERE face_id!='' AND face_ok=0 AND banned=0 ORDER BY face_at, user_id LIMIT 1")
    else:
        i = max(0, min(i, n["has"] - 1))
        p = await db.one("SELECT * FROM players WHERE face_id!='' AND banned=0 ORDER BY face_at DESC, user_id LIMIT 1 OFFSET ?", i)
    if not p:
        asked = int(await db.get_setting("faces_asked", 0) or 0)
        await show(cb, f"📸 <b>Sardorlar rasmi</b>\n\nRasm qo'yganlar: <b>{n['has']}</b>\nHali qo'ymaganlar: {n['no']}\n\n" + ("✅ Hammasi ko'rib chiqilgan." if n["has"] else "Hali hech kim rasm yubormadi.")
                   + (f"\n\n📣 Oxirgi so'rov: {game.left(game.now() - asked)} oldin" if asked else ""),
                   [[("🖼 Hammasini ko'rish", "adm_fc:all:0")]] * bool(n["has"]) + [[(f"📣 Rasm so'rash ({n['no']})", "adm_fc:ask")]] * bool(n["no"]) + [HOME])
        return
    key = f"{p['user_id']}:{p['face_at']}"
    text = (f"📸 <b>{esc(p['gang'])}</b> — {esc(p['name'])}" + (f" (@{esc(p['username'])})" if p["username"] else "") + f"\n🕒 {game.left(game.now() - p['face_at'])} oldin\n\n"
            + (f"Ko'rilmagan rasmlar: {n['new']} ta. Hammasi komiksda ko'rinadi." if new else f"{i + 1}/{n['has']}"))
    if new:
        rows = [[("✅ Joyida", f"adm_fc:ok:{key}"), ("🗑 O'chirish", f"adm_fc:x:{key}")], [(f"✅ Hammasi joyida ({n['new']})", "adm_fc:allok")]]
    else:
        rows = [[("🗑 O'chirish", f"adm_fc:x:{key}:{i}")], [b for b in (i > 0 and ("◀️ Oldingi", f"adm_fc:all:{i - 1}"), i + 1 < n["has"] and ("Keyingi ▶️", f"adm_fc:all:{i + 1}")) if b]]
    await show_photo(cb, p["face_id"], text, rows + [[("👤 Kartasi", f"ap:{p['user_id']}:view"), ("📖 Kitob", "adm_book")]], swap=True)


@admin.callback_query(F.data == "adm_fc")
async def cb_gallery(cb: CallbackQuery):
    await gallery(cb)


@admin.callback_query(F.data.regexp(r"^adm_fc:all:\d+$"))
async def cb_all(cb: CallbackQuery):
    await gallery(cb, int(cb.data.split(":")[2]))


@admin.callback_query(F.data.regexp(r"^adm_fc:ok:\d+:\d+$"))
async def cb_seen(cb: CallbackQuery):
    await db.run("UPDATE players SET face_ok=1 WHERE user_id=? AND face_at=?", *map(int, cb.data.split(":")[2:]))
    await gallery(cb)


@admin.callback_query(F.data == "adm_fc:allok")
async def cb_seen_all(cb: CallbackQuery):
    await db.run("UPDATE players SET face_ok=1 WHERE face_id!=''")
    await gallery(cb)


@admin.callback_query(F.data.regexp(r"^adm_fc:x:\d+:\d+(:\d+)?$"))
async def cb_drop(cb: CallbackQuery):
    uid, at, *i = map(int, cb.data.split(":")[2:])
    p = await game.get_player(uid)
    if await faces.drop(uid, at):
        await write(cb.from_user.id, f"{p['gang']}: komiksdagi rasmi o'chirildi", "mod", f"face:{uid}", f"{p['gang']}: komiks", info=json.dumps({"face_id": p["face_id"], "face_at": p["face_at"], "face_ok": 1}))
        await toast(cb, "🗑 O'chirildi")
        await msg_.notify(cb.bot, uid, "🗑 Komiks uchun qo'ygan rasmingizni admin olib tashladi. Boshqa rasm yuborishingiz mumkin.", kb([[("📖 Boshqa rasm", "cf")]]))
    else:
        await toast(cb, "Bu rasm allaqachon almashtirilgan yoki o'chirilgan")
    await gallery(cb, *i)


@admin.callback_query(F.data == "adm_fc:ask")
async def cb_ask(cb: CallbackQuery):
    n = (await faces.count())["no"]
    await show(cb, f"📣 <b>Rasm so'ralsinmi?</b>\n\nRasm qo'ymagan {n} ta sardorga xabar boradi" + (", tunda ovozsiz." if faces.quiet() else "."), [[("✅ Ha, yuborilsin", "adm_fc:send"), ("❌ Yo'q", "adm_fc")]])


@admin.callback_query(F.data == "adm_fc:send")
async def cb_send(cb: CallbackQuery):
    n = await faces.ask_all(cb.bot)
    await write(cb.from_user.id, f"Komiks uchun rasm so'raldi: {n} sardor")
    await show(cb, f"📣 So'rov {n} ta sardorga yuborilyapti.", [[("📸 Rasmlar", "adm_fc"), ("🛠 Admin panel", "adm")]])
