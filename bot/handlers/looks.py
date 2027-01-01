"""🎨 Profil bezagi: rasm/video, unvon, nom almashtirish; admin uchun premium emoji va profil belgilari."""
import html
import json
import logging
import re
import sqlite3
from contextlib import suppress

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import book, db, game, premium, staff
from .. import msg as msg_
from ..acts import log as write
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Admin, Player, alert, grid, kb, show, toast
from .menu import NAME_RE, status_text

router = Router()
log = logging.getLogger(__name__)
esc = lambda s: html.escape(str(s), quote=False)
money = game.money
is_admin = F.from_user.id.in_(ADMIN_IDS)
SENDERS = {"photo": "answer_photo", "video": "answer_video", "animation": "answer_animation"}


async def send_profile(target: Message, p, text, rows=None) -> bool:
    """Profilni rasm/video bilan yuboradi. Ruxsat, rasm yo'q yoki xato bo'lsa — False."""
    kind = game.media_kind(p)
    if not kind:
        return False
    send, markup = getattr(target, SENDERS[kind]), kb(rows) if rows else None
    try:
        if msg_.size(text) <= 1000:
            await send(p["media_id"], caption=text, reply_markup=markup)
        else:       # Telegram rasm ostiga 1024 belgidan ortiq yozdirmaydi
            await send(p["media_id"])
            await target.answer(text, reply_markup=markup)
        return True
    except Exception as e:
        log.warning("profil rasmi yuborilmadi (%s): %s", p["user_id"], e)
        return False


@router.callback_query(F.data == "profile")
async def cb_profile(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    uid = player["user_id"]
    p, text = await game.get_player(uid), await status_text(uid)
    rows = [[("🖼 Rasm", "pm"), ("🎖 Unvon", "titles"), ("🎭 Belgi", "badge")], [("✏️ Nom", "rename"), ("🗣 Shior", "motto"), ("📖 Komiks", "cf")], [BACK]]
    if await send_profile(cb.message, p, text, rows):
        with suppress(Exception):
            await cb.message.delete()
        await toast(cb)
        return
    await show(cb, text, rows)


# ------------------------------------------------------------------ rasm / video
@router.callback_query(F.data == "pm")
async def cb_media(cb: CallbackQuery, player, state: FSMContext):
    p = await game.get_player(player["user_id"])
    allow = game.media_allowed(p)
    if not allow:
        await show(cb, "🖼 <b>Profil rasmi va videosi</b>\n\nProfilingiz va guruhdagi /status rasm yoki video bilan chiqadi.\n\n"
                       "• 🥈 Kumush pack — rasm\n• 🥇 Oltin pack — rasm va video\n• 👑 VIP obuna — rasm va video",
                   [[("💎 VIP do'kon", "vip")], [("👤 Profil", "profile"), BACK]])
        return
    await state.set_state(Player.media)
    until = max(p["video_until"], p["photo_until"])
    rows = [[("🗑 Olib tashlash", "pmx")]] if p["media_id"] else []
    await show(cb, f"🖼 <b>Profil bezagi</b>\n\nShu yerga {'rasm yoki video (' + str(MEDIA_VIDEO_SEC) + ' soniyagacha)' if 'video' in allow else 'rasm'} yuboring.\n"
                   f"U profilingizda va guruhdagi /status da chiqadi.\n⏳ Imkoniyat tugashiga: {game.left(until - game.now())}\n\n"
                   "⚠️ Odobsiz yoki birovning shaxsiy rasmini qo'ymang — admin o'chiradi va bloklaydi.",
               rows + [[("❌ Bekor qilish", "profile")]])


@router.message(Player.media, F.photo | F.video | F.animation)
async def msg_media(msg: Message, player, state: FSMContext):
    allow = game.media_allowed(await game.get_player(player["user_id"]))
    kind, f = ("photo", msg.photo[-1]) if msg.photo else ("animation", msg.animation) if msg.animation else ("video", msg.video)
    again = kb([[("❌ Bekor qilish", "profile")]])
    if ("photo" if kind == "photo" else "video") not in allow:
        await msg.answer("❗ Video uchun 🥇 Oltin pack yoki 👑 VIP obuna kerak. Hozir rasm yuborishingiz mumkin." if allow
                         else "❗ Bu imkoniyat muddati tugagan.", reply_markup=again)
        return
    if kind != "photo" and (f.duration or 0) > MEDIA_VIDEO_SEC:
        await msg.answer(f"❗ Video {MEDIA_VIDEO_SEC} soniyadan oshmasin. Qisqarog'ini yuboring.", reply_markup=again)
        return
    await state.clear()
    uid = player["user_id"]
    await db.run("UPDATE players SET media_type=?, media_id=? WHERE user_id=?", kind, f.file_id, uid)
    await msg.answer("✅ Profilingiz bezatildi! Guruhda /status yozib ko'ring.", reply_markup=kb([[("👤 Profil", "profile"), BACK]]))
    for a in staff.crew("mod"):          # tartib uchun: admin ko'radi va kerak bo'lsa o'chiradi
        if a != uid:
            with suppress(Exception):
                await getattr(msg.bot, "send_" + kind)(a, f.file_id, caption=f"🖼 <b>{esc(player['gang'])}</b> ({esc(player['name'])}) profiliga shuni qo'ydi.",
                                                       reply_markup=kb([[("🗑 O'chirish", f"pmdel:{uid}"), ("👤 Kartasi", f"ap:{uid}:view")]]))


@router.message(Player.media, ~F.text.startswith("/"))
async def msg_media_wrong(msg: Message):
    await msg.answer("🖼 Rasm yoki video yuboring (fayl emas, oddiy rasm qilib).", reply_markup=kb([[("❌ Bekor qilish", "profile")]]))


@router.callback_query(F.data == "pmx")
async def cb_media_remove(cb: CallbackQuery, player, state: FSMContext):
    await db.run("UPDATE players SET media_type='', media_id='' WHERE user_id=?", player["user_id"])
    await alert(cb, "🗑 Olib tashlandi.")
    await cb_profile(cb, player, state)


@router.callback_query(staff.Can("mod"), F.data.regexp(r"^pmdel:\d{1,15}$"))
async def cb_media_moderate(cb: CallbackQuery):
    uid = int(cb.data[6:])
    p = await game.get_player(uid)
    if await db.change("UPDATE players SET media_type='', media_id='' WHERE user_id=? AND media_id!=''", uid):
        await write(cb.from_user.id, f"{p['gang']}: profilidagi rasm yoki video o'chirildi", "mod", f"media:{uid}", f"{p['gang']}: rasm", info=json.dumps({"media_type": p["media_type"], "media_id": p["media_id"]}))
        await game.notify(cb.bot, uid, "🗑 Admin profilingizdagi rasm/videoni o'chirdi. Iltimos, odobli rasm qo'ying.")
    await toast(cb, "O'chirildi.")
    with suppress(Exception):
        await cb.bot.edit_message_caption(chat_id=cb.message.chat.id, message_id=cb.message.message_id, caption="🗑 O'chirildi", reply_markup=None)


# ------------------------------------------------------------------ unvon
@router.callback_query(F.data == "titles")
async def cb_titles(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    btn = [((f"{t} ✅" if t == p["title"] else t), f"tt:{i}") for i, t in enumerate(VIP_TITLES)]
    await show(cb, "🎖 <b>VIP unvonlar</b>\n\nUnvon profilda, bosh menyuda va guruhdagi /status da ismingiz ostida turadi. VIP davrida ishlaydi.\n"
                   f"Hozir: {p['title'] if p['title'] and game.is_vip(p) else 'tanlanmagan'}",
               grid(btn) + [[("🚫 Unvonsiz", "tt:x"), ("👤 Profil", "profile"), BACK]])


@router.callback_query(F.data.startswith("tt:"))
async def cb_title_set(cb: CallbackQuery, player):
    if not game.is_vip(await game.get_player(player["user_id"])):
        await alert(cb, "🎖 Unvonlar faqat VIP o'yinchilar uchun. VIP do'konga qarang!")
        return
    i = cb.data[3:]
    title = VIP_TITLES[int(i)] if i.isdigit() and int(i) < len(VIP_TITLES) else ""
    await db.run("UPDATE players SET title=? WHERE user_id=?", title, player["user_id"])
    await alert(cb, f"Yangi unvoningiz: {title}" if title else "Unvon olib tashlandi.")
    await cb_titles(cb, player)


# ------------------------------------------------------------------ sardor shiori
LINK_RE = re.compile(r"@\w|://|\bt\.me\b|\bwww\.|\w\.(com|uz|ru|net|org|me|io|bot|xyz|info|link)\b", re.I)


@router.callback_query(F.data == "motto")
async def cb_motto(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    p = await game.get_player(player["user_id"])
    what = ("🗣 <b>Sardor shiori</b>\n\nShioringiz guruhdagi /status da profilingiz ostida turadi. To'dangiz jangda yutsa, "
            "jang hikoyasi oxirida yigitlaringiz uni bir ovozdan aytadi.\n\n")
    if not game.is_vip(p):
        await show(cb, what + "👑 Shior faqat VIP o'yinchilar uchun." + (" Yozgan shioringiz saqlanib turibdi, VIP olsangiz, yana ko'rinadi." if p["motto"] else ""),
                   [[("💎 VIP do'kon", "vip")], [("👤 Profil", "profile"), BACK]])
        return
    await state.set_state(Player.motto)
    await show(cb, what + (f"Hozirgi shioringiz:\n{game.motto(p)}\n\n" if p["motto"] else "") + f"✍️ {'Yangi shiorni' if p['motto'] else 'Shioringizni'} yozing ({MOTTO_LEN[0]}–{MOTTO_LEN[1]} belgi).\n"
                   "Masalan: <i>Tosva yiqilmaydi, Tosva qaytadi!</i>\n\n⚠️ Haqorat, havola va reklama yozmang: admin o'chiradi va bloklaydi.",
               [[("🗑 Olib tashlash", "mottox")]] * bool(p["motto"]) + [[("👤 Profil", "profile"), BACK]])


@router.message(Player.motto, F.text, ~F.text.startswith("/"))
async def msg_motto(msg: Message, player, state: FSMContext):
    p, back = await game.get_player(player["user_id"]), kb([[("❌ Bekor qilish", "profile")]])
    if not game.is_vip(p):
        await state.clear()
        await msg.answer("❗ VIP muddati tugagan. Shior faqat VIP o'yinchilar uchun.", reply_markup=kb([[("💎 VIP do'kon", "vip"), BACK]]))
        return
    new = " ".join("".join(c if c.isprintable() or c == "\u200d" else " " for c in msg.text).split()).strip("«»\"“”").strip()
    if not MOTTO_LEN[0] <= len(new) <= MOTTO_LEN[1] or not any(c.isalpha() for c in new):
        await msg.answer(f"❗ Shior {MOTTO_LEN[0]}–{MOTTO_LEN[1]} belgi bo'lsin va ichida harf bo'lsin. Sizniki: {len(new)} belgi. Qayta yozing:", reply_markup=back)
        return
    if LINK_RE.search(new):
        await msg.answer("❗ Shiorda havola va @nom bo'lmaydi. Qayta yozing:", reply_markup=back)
        return
    await state.clear()
    await db.run("UPDATE players SET motto=? WHERE user_id=?", new, p["user_id"])
    await msg.answer(f"✅ Shioringiz tayyor:\n{game.motto(p | {'motto': new})}\n\nGuruhda /status yozib ko'ring.", reply_markup=kb([[("👤 Profil", "profile"), BACK]]))
    for a in staff.crew("mod"):          # tartib uchun: admin ko'radi va kerak bo'lsa o'chiradi
        if a != p["user_id"] and new != p["motto"]:
            await game.notify(msg.bot, a, f"🗣 <b>{esc(p['gang'])}</b> ({esc(p['name'])}) yangi shior yozdi:\n<blockquote>{esc(new)}</blockquote>",
                              kb([[("🗑 O'chirish", f"mottodel:{p['user_id']}"), ("👤 Kartasi", f"ap:{p['user_id']}:view")]]))


@router.callback_query(F.data == "mottox")
async def cb_motto_remove(cb: CallbackQuery, player, state: FSMContext):
    await db.run("UPDATE players SET motto='' WHERE user_id=?", player["user_id"])
    await alert(cb, "🗑 Shior olib tashlandi.")
    await cb_motto(cb, player, state)


@router.callback_query(staff.Can("mod"), F.data.regexp(r"^mottodel:\d{1,15}$"))
async def cb_motto_moderate(cb: CallbackQuery):
    uid = int(cb.data[9:])
    p = await game.get_player(uid)
    if await db.change("UPDATE players SET motto='' WHERE user_id=? AND motto!=''", uid):
        await write(cb.from_user.id, f"{p['gang']}: shiori o'chirildi — {p['motto']}", "mod", f"motto:{uid}", f"{p['gang']}: shior", info=json.dumps({"motto": p["motto"]}, ensure_ascii=False))
        await game.notify(cb.bot, uid, "🗑 Admin shioringizni o'chirdi. Iltimos, odobli shior yozing.")
    await show(cb, "🗑 Shior o'chirildi.", [[("👤 Kartasi", f"ap:{uid}:view"), ("🛠 Admin panel", "adm")]])


# ------------------------------------------------------------------ nom almashtirish
def rename_cost(p):
    """(usul, izoh). Usul: 'vip' | 'credit' | 'yuan'"""
    ts = game.now()
    if p["sub_until"] > ts and p["renamed_at"] + RENAME_VIP_HOURS * 3600 <= ts:
        return "vip", "👑 VIP obuna: bepul"
    if p["renames"] > 0:
        return "credit", f"🎟 Bepul almashtirish: {p['renames']} ta bor"
    note = f"💴 Narxi: {money(RENAME_PRICE)}"
    if p["sub_until"] > ts:
        note += f" (👑 bepuli {game.left(p['renamed_at'] + RENAME_VIP_HOURS * 3600 - ts)}dan keyin)"
    return "yuan", note


@router.callback_query(F.data == "rename")
async def cb_rename(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    p = await game.get_player(player["user_id"])
    await show(cb, f"✏️ <b>Nom almashtirish</b>\n\n👤 Ismingiz: <b>{esc(p['name'])}</b>\n🏴 To'dangiz: <b>{esc(p['gang'])}</b>\n\n{rename_cost(p)[1]}",
               [[("👤 Ismim", "rn:name"), ("🏴 To'da nomi", "rn:gang")], [("👤 Profil", "profile"), BACK]])


@router.callback_query(F.data.startswith("rn:"))
async def cb_rename_what(cb: CallbackQuery, state: FSMContext):
    what = "gang" if cb.data == "rn:gang" else "name"
    await state.set_state(Player.rename)
    await state.update_data(what=what)
    await show(cb, "🏴 To'daning yangi nomini yozing (3–20 belgi):" if what == "gang" else "👤 Yangi ismingizni yozing (2–20 belgi):",
               [[("❌ Bekor qilish", "rename")]])


@router.message(Player.rename, F.text, ~F.text.startswith("/"))
async def msg_rename(msg: Message, player, state: FSMContext):
    what = "name" if (await state.get_data()).get("what") == "name" else "gang"
    new, least = " ".join(msg.text.split()), 3 if what == "gang" else 2
    back = kb([[("❌ Bekor qilish", "rename")]])
    if not least <= len(new) <= 20 or not NAME_RE.match(new):
        await msg.answer(f"❗ {least}–20 belgi: harf, raqam, probel. Qayta yozing:", reply_markup=back)
        return
    p = await game.get_player(player["user_id"])
    if new == p[what]:
        await msg.answer("❗ Bu hozirgi nomingiz. Boshqasini yozing:", reply_markup=back)
        return
    other = await game.get_player_by_gang(new) if what == "gang" else None
    if other and other["user_id"] != p["user_id"]:
        await msg.answer("❗ Bu nom band. Boshqasini yozing:", reply_markup=back)
        return
    how, _ = rename_cost(p)
    pay = {"vip": ("renamed_at=?", game.now()), "credit": ("renames=MAX(0, renames-?)", 1), "yuan": ("yuan=MAX(0, yuan-?)", RENAME_PRICE)}[how]
    if how == "yuan" and p["yuan"] < RENAME_PRICE:
        await state.clear()
        await msg.answer(f"Pul yetmaydi: {money(RENAME_PRICE)} kerak. VIP obuna va packlarda almashtirish bepul!",
                         reply_markup=kb([[("💎 VIP do'kon", "vip"), BACK]]))
        return
    try:
        await db.run(f"UPDATE players SET {what}=?, {pay[0]} WHERE user_id=?", new, pay[1], p["user_id"])
    except sqlite3.IntegrityError:
        await msg.answer("❗ Bu nom band. Boshqasini yozing:", reply_markup=back)
        return
    await state.clear()
    if what == "gang":
        await book.renamed(p["user_id"], p["gang"], new)
        await msg_.group_post(msg.bot, f"✏️ <b>{esc(p['gang'])}</b> to'dasi endi <b>{esc(new)}</b> deb ataladi.", minor=True)
    await msg.answer(f"✅ {'''To'dangiz''' if what == 'gang' else 'Ismingiz'} endi <b>{esc(new)}</b>!", reply_markup=kb([[("👤 Profil", "profile"), BACK]]))


# ------------------------------------------------------------------ admin: premium emoji
MAIN = "💴🍙🏴👤👥🗺⚔🛡🏆🎩👑🔥✨💎🏪🛒🎁📋💼🥊🤝🗓🏍💪☠🩸🎒👊🛵🏏🚨📍⭐🏥🚧🎖"


@router.callback_query(is_admin, F.data == "adm_prem")
async def cb_premium(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.emoji)
    have = " ".join(list(premium.MAP)[:60])
    miss = " ".join(e for e in MAIN if e not in premium.MAP)
    seen = lambda k: {True: "✅ premium", False: "❌ Telegram oddiyga aylantirdi"}.get(premium.SEEN.get(k), "hali xabar chiqmadi")
    await show(cb, f"✨ <b>Premium emoji</b> — {len(premium.MAP)} ta\n{have or '''hali qo'shilmagan'''}\n\n"
                   "Qo'shilgan emoji VIP o'yinchilarning butun botida va botning kanal, guruhdagi xabarlarida chiqadi. "
                   f"Oddiy a'zolar /status, /top va botda oddiysini ko'radi.\n\n💬 Guruh: {seen('group')}\n📢 Kanal: {seen('channel')}\n\n<b>Qo'shish — shu yerga yuboring:</b>\n"
                   "• premium emojilarning o'zini (nechta bo'lsa ham), yoki\n"
                   "• to'plam havolasini: <code>t.me/addemoji/Nomi</code>, yoki\n"
                   "• almashtirishni: avval oddiy, keyin premium emoji. Masalan <code>💴</code> yoniga premium pul — har qatorga bittadan.\n"
                   "O'chirish: <code>- 💴</code>\n\n"
                   + (f"Botda ko'p uchraydi, hali yo'q:\n{miss}\n\n" if miss else "")
                   + "⚠️ Telegram qoidasi: botni @BotFather'da ochgan akkauntda <b>Telegram Premium</b> bo'lishi kerak. Bu guruh va shaxsiy chat uchun yetadi, kanalda Telegram ruxsat bermasligi mumkin.",
               grid([("👁 Sinash", "adm_premtest")] + ([("🗑 Tozalash", "adm_premclear")] if premium.MAP else []) + [("🛠 Admin panel", "adm")]))


@router.callback_query(is_admin, F.data == "adm_premclear")
async def cb_premium_clear(cb: CallbackQuery):
    await show(cb, f"🗑 {len(premium.MAP)} ta premium emoji o'chirilsinmi?", [[("✅ Ha", "adm_premclear2"), ("❌ Yo'q", "adm_prem")]])


@router.callback_query(is_admin, F.data == "adm_premclear2")
async def cb_premium_clear2(cb: CallbackQuery, state: FSMContext):
    await db.run("DELETE FROM custom_emoji")
    await premium.load()
    await cb_premium(cb, state)


async def premium_test(bot, uid) -> str:
    """Telegram premium emojini haqiqatan qabul qilyaptimi — yuborib, javobidan tekshiradi."""
    if not premium.MAP:
        return "Avval premium emoji qo'shing."
    premium.reset()
    try:
        m = await bot.send_message(uid, premium.apply("👁 Namuna: " + " ".join(list(premium.MAP)[:30])))
        ok = any(e.type == "custom_emoji" for e in m.entities or [])
    except Exception as e:
        return f"❌ Telegram qabul qilmadi: {esc(e)}"
    return ("✅ Ishlayapti! VIP o'yinchilar shunday ko'radi." if ok else
            "❌ Telegram premium emojini oddiysiga aylantirib qo'ydi.\nBotni @BotFather'da ochgan akkauntda <b>Telegram Premium</b> obunasi bormi? "
            "Bo'lmasa, o'sha akkauntga Premium oling yoki botni Premium bor akkauntga o'tkazing.")


@router.callback_query(is_admin, F.data == "adm_premtest")
async def cb_premium_test(cb: CallbackQuery):
    await toast(cb)
    await cb.message.answer(await premium_test(cb.bot, cb.from_user.id), reply_markup=kb([[("✨ Premium emoji", "adm_prem"), ("🛠 Admin panel", "adm")]]))


def parse_emoji(html_text) -> list:
    """Xabardan (emoji, id) juftliklari. Qatorda oddiy emoji + bitta premium bo'lsa — oddiysi almashtiriladi."""
    out = []
    for line in html_text.split("\n"):
        found = premium.CUSTOM.findall(line)
        rest = re.sub(r"<[^>]+>|[\s→=>\-:]|&gt;", "", premium.CUSTOM.sub("", line))
        if len(found) == 1 and rest and len(rest) <= 12 and not re.search(r"\w", rest):
            out.append((rest, found[0][0]))
        else:
            out += [(e, cid) for cid, e in found]
    return out


@router.message(is_admin, Admin.emoji, ~F.text.startswith("/"))
async def msg_premium(msg: Message):
    back = kb([[("👁 Sinab ko'rish", "adm_premtest")], [("✨ Premium emoji", "adm_prem"), ("🛠 Admin panel", "adm")]])
    text = msg.text or msg.caption or ""
    pack = re.search(r"addemoji/(\w+)", text)
    drop = re.fullmatch(r"-\s*(\S+)", text.strip())
    if drop and not pack:
        n = await db.change("DELETE FROM custom_emoji WHERE emoji=?", premium.norm(drop[1]))
        await premium.load()
        await msg.answer("🗑 O'chirildi." if n else "Bunday emoji ro'yxatda yo'q.", reply_markup=back)
        return
    if pack:
        try:
            s = await msg.bot.get_sticker_set(pack[1])
        except Exception:
            await msg.answer("❗ To'plam topilmadi. Havolani tekshiring.", reply_markup=back)
            return
        pairs = [(x.emoji, x.custom_emoji_id) for x in s.stickers if x.custom_emoji_id and x.emoji]
    else:
        pairs = parse_emoji(msg.html_text if text else "")
    if not pairs:
        await msg.answer("❗ Premium emoji topilmadi. Premium emojining o'zini yoki <code>t.me/addemoji/...</code> havolasini yuboring.", reply_markup=back)
        return
    n = await premium.add(pairs)
    await msg.answer(f"✅ {n} ta premium emoji qo'shildi (jami {len(premium.MAP)}). Endi «👁 Sinab ko'rish»ni bosing.", reply_markup=back)


# ------------------------------------------------------------------ admin: profil belgilari
@router.callback_query(is_admin, F.data.regexp(r"^adm_badge(:\d{1,3})?$"))
async def cb_badges(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.badge)
    text, rows = premium.badge_grid("adm_bdx:", "adm_badge:", int(cb.data.partition(":")[2] or 0) if cb.data.startswith("adm_badge") else 0)
    await show(cb, f"🎭 <b>Profil belgilari</b> — {len(premium.BADGES)} ta\n\n{text or '''Ro'yxat bo'sh: VIP o'yinchilarda faqat 👑 chiqadi.'''}\n\n"
                   "VIP o'yinchi ismi yoniga belgini <b>faqat shu ro'yxatdan</b> tanlaydi. ✨ Premium emoji bo'limidagilar bu yerga tushmaydi.\n\n"
                   "➕ <b>Qo'shish:</b> shu yerga premium yoki oddiy emojini yuboring (nechta bo'lsa ham). Butun to'plam uchun — <code>t.me/addemoji/Nomi</code>\n"
                   "🗑 <b>O'chirish:</b> pastdan belgini bosing.",
               rows + [([("🗑 Hammasi", "adm_bdall")] if premium.BADGES else []) + [("🛠 Admin panel", "adm")]])


@router.callback_query(is_admin, F.data.startswith("adm_bdx:"))
async def cb_badge_ask(cb: CallbackQuery, state: FSMContext):
    key = cb.data[8:]
    if key not in premium.BADGES:
        await cb_badges(cb, state)
        return
    n = await db.val("SELECT COUNT(*) FROM players WHERE badge=? AND vip_until>?", key, game.now())
    await show(cb, f"🗑 {premium.badge_html(key)} belgisi o'chirilsinmi?\n\nHozir {n} ta VIP o'yinchi taqib yuribdi" + (" — ularda 👑 chiqadi." if n else "."),
               [[("✅ Ha", f"adm_bdy:{key}"), ("❌ Yo'q", "adm_badge")]])


@router.callback_query(is_admin, F.data == "adm_bdall")
async def cb_badge_all(cb: CallbackQuery):
    await show(cb, f"🗑 {len(premium.BADGES)} ta belgining hammasi o'chirilsinmi? VIP o'yinchilarda 👑 chiqadi.", [[("✅ Ha", "adm_bdy:*"), ("❌ Yo'q", "adm_badge")]])


@router.callback_query(is_admin, F.data.startswith("adm_bdy:"))
async def cb_badge_drop(cb: CallbackQuery, state: FSMContext):
    key = cb.data[8:]
    await db.run("DELETE FROM badges WHERE key=? OR ?='*'", key, key)
    await premium.load_badges()
    await cb_badges(cb, state)


@router.message(is_admin, Admin.badge, ~F.text.startswith("/"))
async def msg_badges(msg: Message):
    back = kb([[("🎭 Profil belgilari", "adm_badge"), ("🛠 Admin panel", "adm")]])
    text = msg.text or msg.caption or ""
    pack = re.search(r"addemoji/(\w+)", text)
    if pack:
        try:
            s = await msg.bot.get_sticker_set(pack[1])
        except Exception:
            await msg.answer("❗ To'plam topilmadi. Havolani tekshiring.", reply_markup=back)
            return
        pairs = [(x.emoji, x.custom_emoji_id) for x in s.stickers if x.custom_emoji_id and x.emoji]
    else:
        pairs = premium.find_badges(msg.html_text if text else "")
    if not pairs:
        await msg.answer("❗ Emoji topilmadi. Premium yoki oddiy emojining o'zini yuboring.", reply_markup=back)
        return
    had = set(premium.BADGES)
    n, over = await premium.add_badges(pairs)
    fresh = " ".join(premium.badge_html(k) for k in list(premium.BADGES) if k not in had) if n <= 40 else ""
    await msg.answer((f"✅ {n} ta belgi qo'shildi (jami {len(premium.BADGES)}). {fresh}" if n else "Bu belgilar ro'yxatda bor." if not over else "")
                     + (f"\n⚠️ {over} tasi sig'madi: ko'pi bilan {premium.MAX_BADGES} ta belgi bo'ladi." if over else "")
                     + ("\n\nPremium belgi oddiy bo'lib ko'rinsa: botni @BotFather'da ochgan akkauntda <b>Telegram Premium</b> yo'q."
                        if any(cid for _, cid in pairs) else ""), reply_markup=back)
