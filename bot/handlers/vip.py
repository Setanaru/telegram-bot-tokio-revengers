"""💎 VIP do'kon: o'yinchi kartaga pul tashlaydi, chek yuboradi, admin tasdiqlaydi."""
import html
import logging
from contextlib import suppress

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, discount, game, girls, premium, season
from .. import msg as msg_
from ..config import ADMIN_IDS, PAY_CARD, PAY_CARD_OWNER
from ..data import *  # noqa: F401,F403
from ..ui import BACK, VipReceipt, alert, grid, kb, show, toast
from .menu import badge

router = Router()
log = logging.getLogger(__name__)
esc = lambda s: html.escape(str(s), quote=False)


def som(n) -> str:
    return f"{int(n):,}".replace(",", " ") + f" {PAY_CURRENCY}"


def price_tag(key, price) -> str:
    """Narx; chegirmada eskisi ustidan chizilgan holda."""
    base = VIP_PACKS[key]["price"]
    return f"<s>{som(base)}</s> <b>{som(price)}</b>" if price < base else f"<b>{som(base)}</b>"


def pack_lines(key, again=False, shield=True) -> str:
    return ", ".join(pack_parts(key, again, shield))


def pack_parts(key, again=False, shield=True) -> list:
    """Pack tarkibi, bittadan; again — qayta olinganda beriladigani (muddatlisiz)."""
    pk = ALL_PACKS[key]
    parts = []
    if pk["yuan"]:
        parts.append(f"💴 {game.money(pk['yuan'])}")
    if pk["food"]:
        parts.append(f"🍙 {game.num(pk['food'])} oziq")
    if pk["units"]:
        parts.append(f"👥 {sum(pk['units'].values())} yigit: " + " ".join(f"{UNITS[u]['emoji']}×{n}" for u, n in pk["units"].items()))
    parts += [f"🏍 {n} ta {BIKES[b]['name'].lower()}" for b, n in pk["bikes"].items()]
    if pk.get("streets"):
        parts.append(f"💎 {pk['streets']} ta 1-toifa hudud")
    if pk.get("shield_h") and shield:
        parts.append(f"🛡 {pk['shield_h']} soat himoya")
    if pk["beds"]:
        parts.append(f"🛏 +{pk['beds']} palata")
    if pk.get("spies"):
        parts.append(f"🥷 maxsus ko'cha josusi {pk['spies']} marta ({game.money(pk['spies'] * SPIES['pro']['price'])}lik)")
    if pk.get("heroes"):
        parts.append(f"🦸 {pk['heroes']} ta premium personaj (random, mavsum oxirigacha). Sizda bori tushsa, o'rniga {game.num(HERO_TWIN_YUAN)} ¥")
    if pk.get("girls"):
        parts.append(f"🎀 {pk['girls']} ta support girl (random, mavsum oxirigacha). Sizda bori tushsa, o'rniga {game.num(GIRL_TWIN_YUAN)} ¥")
    if pk["vip_days"] and not again:
        parts.append(f"👑 VIP {pk['vip_days']} kun")
    if pk["media"] and not again:
        parts.append(("🎬 profilga rasm va video" if pk["media"] == "video" else "🖼 profilga rasm") + f" ({pk['vip_days'] or pk['media_days']} kun)")
    if pk.get("sub") and not again:
        parts.append("✏️ nomni har kuni bepul almashtirish")
    if pk["renames"]:
        parts.append(f"✏️ nomni {pk['renames']} marta almashtirish")
    return parts


async def pending_order(uid):
    return await db.one("SELECT * FROM orders WHERE user_id=? AND status='pending' ORDER BY id DESC", uid)


async def owned(uid, key) -> tuple:
    """(bu pack avval olinganmi, muddati tugashiga necha soniya bor)."""
    had = await db.val("SELECT 1 FROM orders WHERE user_id=? AND pack=? AND status='approved'", uid, key)
    return bool(had), await game.pack_left(uid, key) if had else 0


def has_term(key) -> bool:
    pk = ALL_PACKS[key]
    return bool(pk["vip_days"] or pk["media"])


# ------------------------------------------------------------------ o'yinchi tomoni
async def shop_line(uid, key) -> str:
    """Packning do'kondagi bir satri: nomi, narxi, holati va kimga kerakligi."""
    pk = VIP_PACKS[key]
    done, (_, term) = pk.get("once") and await game.pack_bought(uid, key), await owned(uid, key)
    return (f"{pk['title']} — {price_tag(key, await discount.price_for(uid, key))}" + (" (bir martalik)" if pk.get("once") else "")
            + ("  ✅ olingan" if done else f"  ✅ sizda bor, {game.left(term)} qoldi" if term else "") + f"\n    <i>{pk['about']}</i>")


async def pending_line(uid) -> str:
    pend = await pending_order(uid)
    return f"⏳ <b>{ALL_PACKS[pend['pack']]['title']}</b> uchun to'lovingizni admin tekshiryapti. Tasdiqlasa, pack o'zi beriladi.\n" if pend else ""


async def vip_view(uid):
    """Do'konning bosh sahifasi: qisqa ro'yxat. Ichida nima borligi pack_page() da."""
    p, sale = await game.get_player(uid), await discount.active()
    vip = game.is_vip(p)
    lines = ["💎 <b>VIP do'kon</b>\n"] + ([f"🏷 <b>{esc(sale['name'] or 'CHEGIRMA')}: −{sale['pct']}%</b> — {game.left(sale['until'] - game.now())} qoldi!\n"] if sale else [])
    lines += filter(None, [await pending_line(uid)])
    lines += [f"👑 VIP holatingiz: ✅ faol, yana {game.left(p['vip_until'] - game.now())}\n"] * vip + [await shop_line(uid, "vip30")]
    rows = [[(VIP_PACKS["vip30"]["btn"], "vi:vip30")] + ([("🎁 VIP sovg'a", "vd")] if vip and p["vip_daily"] + 86400 <= game.now() else [])]
    for head, keys in PACK_SHELVES:
        lines += ["", head] + [await shop_line(uid, k) for k in keys]
        rows += grid([(VIP_PACKS[k]["btn"], f"vi:{k}") for k in keys])
    lines.append("\n👇 Ichida nima borligini ko'rish va sotib olish uchun packni bosing.")
    return "\n".join(lines), rows + [[BACK]]


@router.callback_query(F.data == "vip")
async def cb_vip(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    text, rows = await vip_view(player["user_id"])
    await show(cb, text, rows)


async def pack_page(cb, uid, key):
    """Bitta pack: ichida nima bor, narxi va sotib olish tugmasi. VIP obunada imtiyozlar va sozlamalari ham."""
    pk, p = VIP_PACKS[key], await game.get_player(uid)
    vip, done = game.is_vip(p), pk.get("once") and await game.pack_bought(uid, key)
    _, term = await owned(uid, key)
    lines, rows = [f"<b>{pk['title']}</b>\n<i>{pk['about'].capitalize()}</i>\n"], []
    if key == "vip30":
        gift = p["vip_daily"] + 86400 - game.now()
        lines += [f"Holati: ✅ faol, yana {game.left(p['vip_until'] - game.now())}\n" if vip else "Holati: ❌ yo'q\n",
                  "<b>VIP vaqtida:</b>",
                  f"• 💴 hududlardan +{int(VIP_INCOME_BONUS * 100)}% yuan va oziq",
                  f"• ⏳ daromad {INCOME_CAP_HOURS} emas, {VIP_CAP_HOURS} soatgacha to'planadi",
                  f"• 🎁 har kuni {game.money(VIP_DAILY_YUAN)} va {VIP_DAILY_FOOD} 🍙 sovg'a" + (f" (keyingisi {game.left(gift)}dan keyin)" if vip and gift > 0 else ""),
                  "• ✨ butun bot va guruhdagi /status premium emojilar bilan",
                  "• 🎖 VIP unvonlar va 🎭 ism yonida belgi",
                  "• 🗣 sardor shiori: /status da turadi, jangda yutsangiz, to'dangiz uni hayqiradi\n"]
        if vip:
            lines.insert(-1, f"• Premium emojilaringiz hozir {'o`chiq' if p['premium_off'] else 'yoniq'}")
            rows = [[("⏳ VIP sovg'a" if gift > 0 else "🎁 VIP sovg'a", "vd"), ("🎭 Belgi", "badge"), ("🎖 Unvon", "titles")],
                    [("🗣 Shior", "motto"), ("🖼 Rasm", "pm"), ("✏️ Nom", "rename")], [(f"✨ Emoji {'⏸' if p['premium_off'] else '✅'}", "premsw")]]
    lines += ["<b>Obuna bilan darrov beriladi:</b>" if key == "vip30" else "<b>Ichida:</b>"] + [f"• {x}" for x in pack_parts(key)]
    if pk.get("girls"):
        have = await girls.mine(uid)
        lines += ["\n<b>Kim chiqishi mumkin</b> (ehtimoli):"] + [f"• {girls.name(k)} — {girls.grows(k)} · {c:.0f}%" + (" ✅ sizda bor" if k in have else "") for k, c in girls.odds().items()] + [f"\n⭐ Yangi qiz 1-darajada keladi, {GIRL_MAX}-darajagacha yuanga oshirasiz."]
    lines.append(f"\n💰 Narxi: {price_tag(key, await discount.price_for(uid, key))}" + (" (bir martalik)" if pk.get("once") else ""))
    if rest := await season.rest_line():
        lines.append(f"\n⚠️ {rest}" + (" VIP muddati esa saqlanadi." if key == "vip30" else ""))
    pend = await pending_line(uid)
    if done:
        lines.append("✅ Siz bu packni olgansiz.")
    elif pend:
        lines.append("\n" + pend)
    else:
        if term:
            lines.append(f"✅ Sizda bor, muddati yana {game.left(term)}. Hozir qayta olsangiz, muddat uzaymaydi.")
        rows.append([("💳 Sotib olish", f"vb:{key}")])
    await show(cb, "\n".join(lines), rows + [[("⬅️ VIP do'kon", "vip"), BACK]])


@router.callback_query(F.data.startswith("vi:"))
async def cb_pack(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    key = cb.data[3:]
    if key not in VIP_PACKS:
        await alert(cb, "Bu pack endi sotilmaydi.")
        await cb_vip(cb, player, state)
        return
    await pack_page(cb, player["user_id"], key)


async def can_order(cb, uid, key) -> bool:
    pk = VIP_PACKS.get(key)
    if not pk:
        return False
    if not PAY_CARD:
        await alert(cb, "To'lov kartasi hali sozlanmagan. Admin bilan bog'laning.")
        return False
    if await pending_order(uid):
        await alert(cb, "Sizda tasdiq kutayotgan to'lov bor. Avval admin uni ko'rib chiqsin.")
        return False
    if pk.get("once") and await game.pack_bought(uid, key):
        await alert(cb, "Bu pack bir martalik — siz uni allaqachon olgansiz.")
        return False
    if pk.get("girls") and not await girls.missing(uid):
        await alert(cb, "Sizda hamma support girl bor: packdan yangisi chiqmaydi.")
        return False
    today = await db.val("SELECT COUNT(*) FROM orders WHERE user_id=? AND created>? AND price>0 AND status!='approved'",
                         uid, game.now() - 86400)
    if today >= ORDER_LIMIT_PER_DAY:
        await alert(cb, "Bugun juda ko'p buyurtma yubordingiz. Ertaga urinib ko'ring.")
        return False
    return True


@router.callback_query(F.data.startswith("vb:"))
async def cb_pick(cb: CallbackQuery, player):
    key = cb.data[3:]
    uid = player["user_id"]
    if not await can_order(cb, uid, key):
        return
    had, term = await owned(uid, key)
    if had and (term or not has_term(key)):         # muddati tugagan pack yangidek, to'liq olinadi
        await again_page(cb, uid, key, term)
    else:
        await pay_page(cb, uid, key)


@router.callback_query(F.data.startswith("vg:"))
async def cb_again(cb: CallbackQuery, player):
    if await can_order(cb, player["user_id"], cb.data[3:]):
        await pay_page(cb, player["user_id"], cb.data[3:])


async def again_page(cb, uid, key, term):
    """Eslatma: pack o'yinchida allaqachon bor."""
    pk = VIP_PACKS[key]
    guarded = bool(pk.get("shield_h")) and game.pack_shield(await game.get_player(uid))
    text = f"⚠️ <b>{pk['title']} sizda allaqachon bor!</b>\n\nQayta olsangiz, faqat mukofotlarini olasiz" + (", <b>muddat uzaytirilmaydi</b>." if term else ".") \
        + f"\n\n🎁 <b>Beriladi:</b> {pack_lines(key, True, not guarded)}"
    if term:
        what, days = ("VIP", pk["vip_days"]) if pk["vip_days"] else ("profil rasmi va videosi" if pk["media"] == "video" else "profil rasmi", pk["media_days"])
        text += f"\n⏳ <b>Pack muddati</b> ({what}): yana {game.left(term)}, o'zgarmaydi" \
            + ("\n🛡 Pack himoyangiz hozir yoniq, u ham uzaytirilmaydi" if guarded else "") \
            + f"\n\n💡 Muddat tugagandan keyin olsangiz, mukofotlari bilan birga yangi {days} kun ham beriladi."
    await show(cb, text, [[("✅ Baribir olaman", f"vg:{key}")], [("⬅️ Orqaga", f"vi:{key}")]])


async def pay_page(cb, uid, key):
    pk = VIP_PACKS[key]
    await discount.remember(uid, key)
    price = await discount.price_for(uid, key)
    _, term = await owned(uid, key)
    text = (f"💳 <b>{pk['title']}</b>\n\n💰 To'lov summasi: {price_tag(key, price)}\n\n"
            + ("⚠️ Bu pack sizda bor: faqat mukofotlari beriladi, muddat uzaytirilmaydi.\n\n" if term else "") +
            f"1️⃣ Shu summani kartaga o'tkazing:\n💳 <code>{esc(PAY_CARD)}</code>\n" + (f"👤 {esc(PAY_CARD_OWNER)}\n" if PAY_CARD_OWNER else "")
            + "2️⃣ «📸 To'ladim — chek yuborish»ni bosib, chek rasmini yuboring.\n3️⃣ Admin tasdiqlagach, pack o'zi beriladi.\n\n"
              "⚠️ Aynan shu summani o'tkazing. Soxta chek yuborganlar o'yindan bloklanadi.")
    await show(cb, text, [[("📸 To'ladim — chek yuborish", f"vr:{key}:{price}")], [("⬅️ Orqaga", f"vi:{key}")]])


@router.callback_query(F.data.startswith("vr:"))
async def cb_receipt_wait(cb: CallbackQuery, player, state: FSMContext):
    _, key, shown = (cb.data.split(":") + [""])[:3]
    if not await can_order(cb, player["user_id"], key):
        return
    price, base = await discount.price_for(player["user_id"], key), VIP_PACKS[key]["price"]
    if shown.isdecimal():
        if int(shown) < price:
            await alert(cb, "🏷 Chegirma tugagan, narx o'zgardi. Pulni chegirma vaqtida o'tkazgan bo'lsangiz, guruhda adminga yozing.")
            await pay_page(cb, player["user_id"], key)
            return
        price = min(int(shown), base)       # o'yinchi shu summani ko'rib o'tkazgan
    await state.set_state(VipReceipt.photo)
    await state.update_data(pack=key, price=price)
    await show(cb, f"📸 <b>{VIP_PACKS[key]['title']}</b> — {som(price)}\n\n"
                   "To'lov chekining rasmini (skrinshot) yoki PDF faylini shu chatga yuboring:",
               [[("❌ Bekor qilish", "vip")]])


@router.message(VipReceipt.photo, F.photo | F.document)
async def msg_receipt(msg: Message, player, state: FSMContext):
    data = await state.get_data()
    key = data.get("pack")
    await state.clear()
    uid = player["user_id"]
    pk = VIP_PACKS.get(key)
    if not pk or await pending_order(uid) \
            or (pk.get("once") and await game.pack_bought(uid, key)):
        await msg.answer("Bu buyurtmani endi yuborib bo'lmaydi. VIP do'kondan qaytadan tanlang.",
                         reply_markup=kb([[("💎 VIP do'kon", "vip")]]))
        return
    if msg.photo:
        file_id, ftype = msg.photo[-1].file_id, "photo"
    else:
        file_id, ftype = msg.document.file_id, "document"
    oid = await db.run("INSERT INTO orders(user_id, pack, price, file_id, file_type, created) VALUES(?,?,?,?,?,?)",
                       uid, key, data["price"], file_id, ftype, game.now())
    await db.run("DELETE FROM quotes WHERE user_id=? AND pack=?", uid, key)
    for a in ADMIN_IDS:
        await send_order(msg.bot, a, await db.one("SELECT * FROM orders WHERE id=?", oid))
    await msg.answer(f"✅ Chek qabul qilindi! Buyurtma №{oid}\n\n⏳ Admin to'lovni tekshirib tasdiqlagach, "
                     f"<b>{pk['title']}</b> avtomatik beriladi va sizga xabar keladi.",
                     reply_markup=kb([[("⬅️ Bosh menyu", "menu")]]))


@router.message(VipReceipt.photo)
async def msg_receipt_wrong(msg: Message):
    await msg.answer("📸 Iltimos, to'lov chekining <b>rasmini</b> yoki faylini yuboring.",
                     reply_markup=kb([[("❌ Bekor qilish", "vip")]]))


@router.callback_query(F.data == "vd")
async def cb_daily(cb: CallbackQuery, player, state: FSMContext):
    p = await game.get_player(player["user_id"])
    if not game.is_vip(p):
        await alert(cb, "Kunlik sovg'a faqat VIP o'yinchilar uchun.")
        return
    wait = p["vip_daily"] + 86400 - game.now()
    if wait > 0:
        await alert(cb, f"🎁 Keyingi sovg'a {game.left(wait)}dan keyin.")
        return
    await db.run("UPDATE players SET yuan=yuan+?, food=food+?, vip_daily=? WHERE user_id=?",
                 VIP_DAILY_YUAN, VIP_DAILY_FOOD, game.now(), p["user_id"])
    await alert(cb, f"🎁 VIP sovg'a: +{game.money(VIP_DAILY_YUAN)} va +{VIP_DAILY_FOOD} 🍙!")
    await pack_page(cb, player["user_id"], "vip30")


@router.callback_query(F.data.regexp(r"^badge(:\d{1,3})?$"))
async def cb_badge(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    text, rows = premium.badge_grid("bd:", "badge:", int(cb.data.partition(":")[2] or 0))
    await show(cb, "🎭 <b>Profil belgisi</b>\n\n" + (f"Hozirgi: {badge(p).strip()}\n" if game.is_vip(p) else "👑 Belgi faqat VIP obunada qo'yiladi.\n")
               + (f"Ismingiz yonida turadigan belgini tanlang:\n\n{text}" if text else "\nAdmin hali belgi qo'shmagan."),
               rows + [[("⬅️ VIP obuna", "vi:vip30"), ("👤 Profil", "profile")]])


@router.callback_query(F.data.startswith("bd:"))
async def cb_badge_set(cb: CallbackQuery, player, state: FSMContext):
    key = cb.data[3:]
    if not game.is_vip(await game.get_player(player["user_id"])):
        await alert(cb, "Belgi faqat VIP o'yinchilar uchun.")
        return
    if key not in premium.BADGES:
        await alert(cb, "Bu belgi endi yo'q.")
        return
    await db.run("UPDATE players SET badge=? WHERE user_id=?", key, player["user_id"])
    await alert(cb, f"Yangi belgingiz: {premium.BADGES[key][0]}")
    await pack_page(cb, player["user_id"], "vip30")


@router.callback_query(F.data == "premsw")
async def cb_premium_switch(cb: CallbackQuery, player, state: FSMContext):
    await db.run("UPDATE players SET premium_off=1-premium_off WHERE user_id=?", player["user_id"])
    premium.forget(player["user_id"])
    await pack_page(cb, player["user_id"], "vip30")


@router.message(Command("paysupport"))
async def cmd_paysupport(msg: Message):
    await msg.answer("💬 <b>To'lov bo'yicha yordam</b>\n\nPul o'tkazdingiz-u, pack hali kelmagan bo'lsa — admin "
                     "chekni tekshirayotgan bo'lishi mumkin, biroz kuting. Uzoq vaqt javob bo'lmasa yoki to'lov rad "
                     "etilgan bo'lsa, rasmiy guruhda adminlarga yozing va buyurtma raqamini ayting.")


# ------------------------------------------------------------------ admin tomoni
async def order_caption(o) -> str:
    p = await game.get_player(o["user_id"])
    who = f"<b>{esc(p['gang'])}</b> ({esc(p['name'])}" + (f", @{esc(p['username'])}" if p.get("username") else "") \
          + f", ID <code>{p['user_id']}</code>)"
    return (f"🧾 <b>VIP to'lov — buyurtma №{o['id']}</b>\n\n👤 {who}\n"
            f"📦 {ALL_PACKS[o['pack']]['title']}\n💰 Summa: <b>{som(o['price'])}</b>" + (f" (🏷 chegirma bilan, asli {som(ALL_PACKS[o['pack']]['price'])})" if o["price"] < ALL_PACKS[o["pack"]]["price"] else "") + "\n"
            + ("🔁 Pack o'yinchida bor: faqat mukofotlari beriladi, muddat uzaytirilmaydi\n" if o["status"] == "pending" and await game.pack_left(o["user_id"], o["pack"], o["id"]) else "") +
            f"🕒 {game.left(game.now() - o['created'])} oldin\n\n"
            "Kartangizga shu summa tushganini tekshiring.")


def order_kb(oid):
    return kb([[("✅ Tasdiqlash", f"vok:{oid}"), ("❌ Rad etish", f"vno:{oid}")]])


async def send_order(bot, chat_id, o):
    """Chek navbat orqali boradi: Telegram bir lahza javob bermasa yoki bot o'chib qolsa ham yo'qolmaydi."""
    await msg_.notify(bot, chat_id, await order_caption(o), order_kb(o["id"]), file=("photo:" if o["file_type"] == "photo" else "") + o["file_id"])


admin_only = F.from_user.id.in_(ADMIN_IDS)


async def close_order_message(cb: CallbackQuery, oid, note: str):
    """Chek ostiga natijani yozib, tugmalarini olib tashlaydi (eski xabarning o'zi kelmaydi, shuning uchun raqami bo'yicha)."""
    with suppress(Exception):
        o = await db.one("SELECT * FROM orders WHERE id=?", oid)
        await cb.bot.edit_message_caption(chat_id=cb.message.chat.id, message_id=cb.message.message_id,
                                          caption=f"{await order_caption(o)}\n\n{note}", reply_markup=None)


@router.callback_query(admin_only, F.data.startswith("vok:"))
async def cb_approve(cb: CallbackQuery):
    oid = int(cb.data[4:])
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
        await alert(cb, f"Bu buyurtma allaqachon ko'rib chiqilgan ({o['status'] if o else 'topilmadi'}).")
        await close_order_message(cb, oid, "ℹ️ Allaqachon ko'rib chiqilgan.")
        return
    await game.notify(cb.bot, o["user_id"], f"✅ To'lovingiz tasdiqlandi! (buyurtma №{oid})\n\n{text}\n\nRahmat! 🙏",
                      kb(([[("🎴 Personaj ochish", "hx")]] if ALL_PACKS[o["pack"]].get("heroes") else [[("🎀 Support girl ochish", "sg")]] if ALL_PACKS[o["pack"]].get("girls") else []) + [[("💎 VIP", "vip"), ("⬅️ Bosh menyu", "menu")]]))
    await toast(cb, "✅ Tasdiqlandi, pack berildi.")
    await close_order_message(cb, oid, f"✅ TASDIQLANDI — {esc(cb.from_user.full_name)}")


@router.callback_query(admin_only, F.data.startswith("vno:"))
async def cb_reject(cb: CallbackQuery):
    oid = int(cb.data[4:])
    if not await db.change("UPDATE orders SET status='rejected', decided_by=?, decided_at=? "
                           "WHERE id=? AND status='pending'", cb.from_user.id, game.now(), oid):
        await alert(cb, "Bu buyurtma allaqachon ko'rib chiqilgan.")
        await close_order_message(cb, oid, "ℹ️ Allaqachon ko'rib chiqilgan.")
        return
    o = await db.one("SELECT * FROM orders WHERE id=?", oid)
    await game.notify(cb.bot, o["user_id"],
                      f"❌ Buyurtma №{oid} ({ALL_PACKS[o['pack']]['title']}) bo'yicha to'lov tasdiqlanmadi.\n\n"
                      "Pul kartaga tushmagan yoki chek noto'g'ri. Xato deb o'ylasangiz, rasmiy guruhda adminga "
                      "buyurtma raqamini aytib yozing.", kb([[("💎 VIP do'kon", "vip")]]))
    await toast(cb, "❌ Rad etildi.")
    await close_order_message(cb, oid, f"❌ RAD ETILDI — {esc(cb.from_user.full_name)}")


@router.callback_query(admin_only, F.data == "adm_orders")
async def cb_orders(cb: CallbackQuery):
    orders = await db.all("SELECT * FROM orders WHERE status='pending' ORDER BY id LIMIT 10")
    if not orders:
        await alert(cb, "Tasdiq kutayotgan to'lov yo'q.")
        return
    await toast(cb, f"{len(orders)} ta buyurtma yuborilmoqda...")
    for o in orders:
        await send_order(cb.bot, cb.from_user.id, o)
