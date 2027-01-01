"""Ittifoq: yaratish (nom, rasm, shior), qo'shilish, tinch chiqish, xiyonat, kapitanni chiqarish.

ALLIANCE_LEVEL-daraja va undan yuqori, ALLIANCE_STREETS ta hududi bor sardor ALLIANCE_PRICE ¥ ga o'z ittifoqini yaratadi. Ochiq ittifoqqa shu darajaga yetmaganlar qo'shiladi.
Egasining taklif havolasi bilan o'yinga kirgan do'sti esa istalgan darajada va ittifoq yopiq bo'lsa ham kira oladi."""
import html
import sqlite3
from contextlib import suppress

from aiogram import BaseMiddleware, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, progress
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Ally, Player, alert, kb, show, show_photo
from .looks import LINK_RE
from .menu import NAME_RE

router = Router()


class Closed(BaseMiddleware):
    """Ittifoqlar yopiq paytda eski xabarlardagi tugmalar."""
    async def __call__(self, handler, event, data):
        if ALLIANCE_ON:
            return await handler(event, data)
        if isinstance(event, CallbackQuery):
            await alert(event, "🤝 Ittifoqlar yopilgan.")
        else:
            await event.answer("🤝 Ittifoqlar yopilgan.", reply_markup=kb([[BACK]]))


router.callback_query.middleware(Closed())
router.message.middleware(Closed())
esc = lambda s: html.escape(str(s), quote=False)


async def set_sardor(uid):
    """O'yinchini ittifoqdan chiqaradi va ittifoqdoshlar orasidagi yordamchi qo'riqchilarni uyga qaytaradi."""
    p = await game.get_player(uid)
    if p and p["commander_id"]:
        others = [m["user_id"] for m in await game.alliance_members(p["commander_id"]) if m["user_id"] != uid]
        for o in others:
            for a, b in ((uid, o), (o, uid)):  # a ning b hududidagi qo'riqchilari
                await db.run("UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE owner_id=? "
                             "AND status='guard' AND territory_id IN (SELECT id FROM territories WHERE owner_id=?)", a, b)
    await db.run("UPDATE players SET role='sardor', commander_id=NULL WHERE user_id=?", uid)


CLOSED = ("🚫 <b>ITTIFOQLAR TO'LIQ YOPILDI</b>\n\nO'yinchilar qoidabuzarligi sababli ittifoqlar to'liq yopildi, hamma ittifoq bekor qilindi.\n\n"
          "• Har bir sardor endi mustaqil, qo'mondonga ulush to'lanmaydi\n• Boshqa to'da ko'chasida yordamga turgan odamlar uyiga qaytdi\n"
          "• Sobiq ittifoqdoshlar endi bir-biriga hujum qila oladi\n\n🛡 Ko'changizda qo'riqchi qolganini tekshirib qo'ying!")


OPENED = (f"🤝 <b>ITTIFOQLAR QAYTDI!</b>\n\n"
          f"• 👑 {ALLIANCE_LEVEL}-daraja va undan yuqori, {ALLIANCE_STREETS} ta hududi bor sardorlar {ALLIANCE_PRICE} ¥ ga o'z ittifoqini yaratadi: nomi, rasmi va shiori bilan\n"
          f"• 🎖 {ALLIANCE_LEVEL}-darajaga yetmaganlar ochiq ittifoqlardan birini tanlab qo'shiladi\n"
          f"• 📨 Sizni o'yinga taklif qilgan do'stingiz ittifoq yaratgan bo'lsa, darajangizdan qat'i nazar unga qo'shila olasiz\n"
          f"• Bitta ittifoqda ko'pi bilan {CAPTAINS_MAX} ta kapitan, daromadining {int(ALLIANCE_TAX * 100)}% ulushi qo'mondonga o'tadi\n"
          "• Ittifoqdoshlar bir-biriga hujum qilmaydi, jangda yordamga boradi\n\n🏠 Menyu → 🤝 Ittifoq")


async def switched() -> str:
    """Ittifoqlar yopilgan yoki qayta ochilgan bo'lsa, hammaga bir marta boradigan xabar ('' — o'zgarish yo'q)."""
    if not ALLIANCE_ON:
        return CLOSED if await close_all() else ""
    was = await db.get_setting("ally_closed")
    await db.set_setting("ally_closed", "0")
    await db.run("UPDATE players SET role='sardor', commander_id=NULL WHERE (commander_id IS NOT NULL OR role!='sardor') AND COALESCE(commander_id, 0) NOT IN (SELECT cid FROM alliances)")
    return OPENED if was == "1" else ""


async def close_all():
    """Hamma ittifoqni bekor qiladi va yordamga borganlarni uyga qaytaradi. Yangi yopilgan bo'lsa — True (bir marta xabar qilinadi)."""
    await db.run("UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE status='guard' AND EXISTS "
                 "(SELECT 1 FROM territories t WHERE t.id=members.territory_id AND t.owner_id IS NOT NULL AND t.owner_id!=members.owner_id)")
    await db.run("UPDATE players SET role='sardor', commander_id=NULL WHERE commander_id IS NOT NULL OR role!='sardor'")
    await db.run("DELETE FROM alliances")
    if await db.get_setting("ally_closed") == "1":
        return False
    await db.set_setting("ally_closed", "1")
    return bool(await db.val("SELECT 1 FROM players LIMIT 1"))


async def disband(cid) -> list:
    """Ittifoqni tarqatadi, sobiq kapitanlarini qaytaradi."""
    caps = [m for m in await game.alliance_members(cid) if m["user_id"] != cid]
    for uid in [m["user_id"] for m in caps] + [cid]:
        await set_sardor(uid)
    await db.run("DELETE FROM alliances WHERE cid=?", cid)
    return caps


async def is_don(uid) -> bool:
    return bool(await db.val("SELECT 1 FROM territories WHERE special=1 AND owner_id=?", uid))


async def free_don(bot, uid):
    """Don hech kimga bo'ysunmaydi: kapitan taxtga chiqsa, ittifoqdan tinch (xiyonatsiz) chiqadi."""
    p = await game.get_player(uid)
    if not p or p["role"] != "kapitan":
        return
    cid = p["commander_id"]
    await set_sardor(uid)
    await game.notify(bot, uid, "🎩 Don hech kimga bo'ysunmaydi: siz ittifoqdan tinch chiqdingiz, xiyonat hisoblanmaydi. "
                                "Endi 🤝 Ittifoq bo'limida o'z ittifoqingizni yaratishingiz mumkin.")
    await game.notify(bot, cid, f"🎩 Kapitaningiz <b>{esc(p['gang'])}</b> Tokio Doni bo'ldi. Don hech kimga bo'ysunmaydi, shuning uchun u ittifoqingizdan chiqdi.")


PAGE = 8
GROWN = f"Siz {ALLIANCE_LEVEL}-darajaga yetgansiz: faqat sizni o'yinga taklif qilgan do'stingizning ittifoqiga qo'shila olasiz yoki o'zingiz ittifoq yaratasiz."
AWAY = f"Siz bu ittifoqdan yaqinda chiqqansiz. {ALLIANCE_BACK_H} soatdan keyin yana qo'shila olasiz."


async def friend(cid, uid) -> bool:
    """uid o'yinga cid ning taklif havolasi bilan kelganmi."""
    return bool(await db.val("SELECT 1 FROM referrals WHERE user_id=? AND inviter=?", uid, cid))


async def host(uid):
    """uid ni o'yinga taklif qilgan sardor (bo'lsa)."""
    return await db.one("SELECT p.* FROM referrals r JOIN players p ON p.user_id=r.inviter WHERE r.user_id=? AND p.banned=0 AND p.user_id!=r.user_id", uid)


async def get(cid):
    """Ittifoq va uning qo'mondoni. Bloklangan qo'mondonniki ko'rinmaydi."""
    return await db.one("SELECT a.*, p.name boss_name, p.gang, (SELECT COUNT(*) FROM players k WHERE k.commander_id=a.cid AND k.user_id!=a.cid) caps, "
                        "(SELECT COUNT(*) FROM territories t JOIN players k ON k.user_id=t.owner_id WHERE k.commander_id=a.cid) lands "
                        "FROM alliances a JOIN players p ON p.user_id=a.cid WHERE a.cid=? AND p.banned=0", cid)


async def left_at(uid, cid) -> None:
    """Chiqqan odam shu ittifoqqa darrov qaytib kira olmasligi uchun."""
    await db.run("INSERT OR REPLACE INTO ally_out(cid, user_id, at) VALUES(?,?,?)", cid, uid, game.now())


async def away(uid, cid) -> bool:
    return bool(await db.val("SELECT 1 FROM ally_out WHERE cid=? AND user_id=? AND at>?", cid, uid, game.now() - ALLIANCE_BACK_H * 3600))


GONE = "Bu tugma eskirgan: siz endi bu ittifoqda emassiz yoki lavozimingiz o'zgargan."
DON_FREE = "🎩 Don boshqa qo'mondonga bo'ysunmaydi. U faqat o'z ittifoqini tuzadi."
FULL = f"Ittifoq to'la: qo'mondon ko'pi bilan {CAPTAINS_MAX} ta kapitan oladi."


async def join(uid, cid) -> str:
    """uid ni cid ning ittifoqiga kapitan qiladi. Xato matn qaytarsa — hech narsa o'zgarmagan. Hamma shart bitta so'rovning
    ichida tekshiriladi: necha kishi bir vaqtda bossa ham kapitanlar CAPTAINS_MAX dan oshmaydi."""
    low = progress.xp_for(ALLIANCE_LEVEL)
    if await db.change("UPDATE players SET role='kapitan', commander_id=? WHERE user_id=? AND role='sardor' "
                       "AND EXISTS (SELECT 1 FROM alliances a JOIN players c ON c.user_id=a.cid WHERE a.cid=? AND c.role='qomondon' AND c.banned=0 "
                       "AND (a.open=1 AND players.xp<? OR EXISTS (SELECT 1 FROM referrals f WHERE f.user_id=players.user_id AND f.inviter=a.cid))) "
                       "AND NOT EXISTS (SELECT 1 FROM territories d WHERE d.special=1 AND d.owner_id=players.user_id) "
                       "AND NOT EXISTS (SELECT 1 FROM ally_out o WHERE o.cid=? AND o.user_id=players.user_id AND o.at>?) "
                       "AND (SELECT COUNT(*) FROM players k WHERE k.commander_id=? AND k.user_id!=?) < ?",
                       cid, uid, cid, low, cid, game.now() - ALLIANCE_BACK_H * 3600, cid, cid, CAPTAINS_MAX):
        return ""
    a, p = await get(cid), await game.get_player(uid)
    if p["role"] != "sardor":
        return "Siz allaqachon ittifoqdasiz."
    if not a:
        return "Bu ittifoq endi yo'q."
    if await is_don(uid):
        return DON_FREE
    if await away(uid, cid):
        return AWAY
    if not await friend(cid, uid):
        if p["xp"] >= low:
            return GROWN
        if not a["open"]:
            return "Bu ittifoq yopiq: faqat qo'mondonning o'zi taklif qilgan do'stlari qo'shila oladi."
    return FULL


@db.tagged("ally")
@db.whole
async def found(uid, name) -> str:
    """Ittifoq yaratadi va pulini yechadi. Xato matn qaytarsa — hech narsa o'zgarmagan."""
    p = await game.get_player(uid)
    if p["role"] != "sardor":
        return "Siz allaqachon ittifoqdasiz."
    if progress.level_of(p["xp"]) < ALLIANCE_LEVEL:
        return f"Ittifoqni {ALLIANCE_LEVEL}-darajadan boshlab yaratsa bo'ladi."
    if await game.territory_count(uid) < ALLIANCE_STREETS:
        return f"Ittifoq yaratish uchun {ALLIANCE_STREETS} ta hudud kerak, sizda {await game.territory_count(uid)}."
    if await db.val("SELECT 1 FROM alliances WHERE name=? COLLATE NOCASE OR cid=?", name, uid):
        return TAKEN
    if not await game.pay(uid, ALLIANCE_PRICE, ", role='qomondon', commander_id=user_id, tax_earned=0"):
        return f"Pul yetmaydi: ittifoq yaratish {game.money(ALLIANCE_PRICE)}, sizda {game.money(p['yuan'])}."
    await db.run("INSERT INTO alliances(cid, name, at) VALUES(?,?,?)", uid, name, game.now())
    return ""


TAKEN = "Bu nomli ittifoq bor. Boshqa nom yozing."


def face(a) -> str:
    return f"🤝 <b>{esc(a['name'])}</b>\n" + (f"<blockquote><b>«{esc(a['motto'])}»</b></blockquote>\n" if a["motto"] else "")


async def crew(cid) -> str:
    return "\n".join([f"{ROLES[m['role']]} {esc(m['name'])} — 🏴 {esc(m['gang'])}, 🗺 {await game.territory_count(m['user_id'])}" for m in await game.alliance_members(cid)])


OPEN_SQL = ("FROM alliances a JOIN players p ON p.user_id=a.cid WHERE a.open=1 AND p.banned=0 AND p.role='qomondon' "
            "AND (SELECT COUNT(*) FROM players k WHERE k.commander_id=a.cid AND k.user_id!=a.cid) < ? "
            "AND NOT EXISTS (SELECT 1 FROM ally_out o WHERE o.cid=a.cid AND o.user_id=? AND o.at>?) ")


async def lobby(cb, p, n=0):
    """Hali ittifoqsiz sardor: yaratish, do'stining ittifoqi yoki ochiq ittifoqlar."""
    uid, lvl = p["user_id"], progress.level_of(p["xp"])
    by, don = await host(uid), await is_don(uid)
    theirs = await get(by["user_id"]) if by else None
    rows, text = [], "🤝 <b>Ittifoq</b>\n\nIttifoqdoshlar bir-biriga hujum qilmaydi va jangda yordamga boradi.\n\n"
    if lvl >= ALLIANCE_LEVEL:
        text += (f"👑 <b>O'z ittifoqingizni yarating</b>\nKerak: {ALLIANCE_STREETS} ta hudud (sizda {await game.territory_count(uid)}) va {game.money(ALLIANCE_PRICE)}. Nom berasiz, rasm va shior qo'yasiz. Ko'pi bilan {CAPTAINS_MAX} ta kapitan qo'shiladi, "
                 f"har birining daromadidan {int(ALLIANCE_TAX * 100)}% olasiz.\n")
        rows.append([(f"👑 Ittifoq yaratish — {game.money(ALLIANCE_PRICE)}", "ally_new")])
        if theirs and not don:
            text += f"\n📨 Sizni o'yinga taklif qilgan <b>{esc(by['gang'])}</b> ittifoq yaratgan: <b>{esc(theirs['name'])}</b>. Unga qo'shila olasiz."
            rows.append([("🤝 Do'st ittifoqiga qo'shilish", "ally_f")])
    elif don:
        text += f"{DON_FREE} Buning uchun {ALLIANCE_LEVEL}-daraja kerak, sizda {lvl}."
    else:
        args = (CAPTAINS_MAX, uid, game.now() - ALLIANCE_BACK_H * 3600)
        total = await db.val("SELECT COUNT(*) " + OPEN_SQL, *args)
        last = max(0, (total - 1) // PAGE)
        n = min(n, last)
        some = await db.all("SELECT a.cid, a.name, (SELECT COUNT(*) FROM players k WHERE k.commander_id=a.cid AND k.user_id!=a.cid) caps " + OPEN_SQL + "ORDER BY caps DESC, a.at, a.cid LIMIT ? OFFSET ?", *args, PAGE, n * PAGE)
        if by:
            text += f"📨 Sizni o'yinga <b>{esc(by['gang'])}</b> taklif qilgan" + (f", uning ittifoqi: <b>{esc(theirs['name'])}</b>.\n\n" if theirs else ". U hali ittifoq yaratmagan.\n\n")
            rows.append([("🤝 Do'st ittifoqiga qo'shilish", "ally_f")])
        text += (f"🔓 <b>Ochiq ittifoqlar: {total} ta</b>\nBirini tanlang, ma'lumotini ko'rib qo'shilasiz 👇" if total else "🔓 Hozir ochiq ittifoq yo'q. Birozdan keyin qarang.")
        text += f"\n\n<i>{ALLIANCE_LEVEL}-darajaga chiqsangiz, o'z ittifoqingizni yaratasiz. Hozir {lvl}-daraja.</i>"
        rows += [[(f"🤝 {a['name']} · {a['caps']}/{CAPTAINS_MAX}", f"ally_c:{a['cid']}")] for a in some]
        nav = ([("◀️", f"ally_l:{n - 1}")] if n else []) + ([("▶️", f"ally_l:{n + 1}")] if n < last else [])
        rows += [nav] * bool(nav)
    await show(cb, text, rows + [[("🏆 Reyting", "top:i"), BACK]])


@router.callback_query(F.data.regexp(r"^(ally|ally_l:\d{1,4})$"))
async def cb_ally(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    p = await game.get_player(player["user_id"])
    a = await get(p["commander_id"]) if p["role"] != "sardor" else None
    if p["role"] == "sardor":
        await lobby(cb, p, int(cb.data[7:]) if ":" in cb.data else 0)
        return
    if not a:           # qo'mondon bloklangan: kapitan tinch chiqib keta oladi
        await show(cb, "🤝 <b>Ittifoq</b>\n\nQo'mondoningiz o'yindan bloklangan. Ittifoqdan bemalol chiqishingiz mumkin, xiyonat hisoblanmaydi.", [[("🚪 Chiqish", "ally_gone"), BACK]])
        return
    text = face(a) + "\n" + await crew(a["cid"]) + f"\n\n🎖 Kapitanlar: {a['caps']}/{CAPTAINS_MAX}" + (" — to'la" if a["caps"] >= CAPTAINS_MAX else "") + f"\n🗺 Ittifoq hududlari: {a['lands']} ta"
    if p["role"] == "qomondon":
        text += f"\n💴 Kapitanlardan olingan ulush: {game.money(p['tax_earned'])}\n" + ("🔓 Ochiq: istagan yangi sardor qo'shila oladi" if a["open"] else "🔒 Yopiq: faqat o'zingiz taklif qilgan do'stlar qo'shiladi")
        rows = [[("📣 Xabar", "ally_msg"), ("✏️ Sozlash", "ally_set")] + ([("🚪 Chiqarish", "ally_kick")] if a["caps"] else []), [("📨 Do'st taklif qilish", "ref")]]
    else:
        text += f"\nDaromadingizning {int(ALLIANCE_TAX * 100)}% qo'mondonga o'tadi."
        rows = [[("📣 Xabar yozish", "ally_msg"), ("🤝 Tinch chiqish", "lr")], [("🗡 Keskin chiqish (xiyonat)", "lx")]]
    await show_photo(cb, a["photo"], text, rows + [[("🏆 Reyting", "top:i"), BACK]])


@router.callback_query(F.data == "ally_gone")
async def cb_gone(cb: CallbackQuery, player, state: FSMContext):
    p = await game.get_player(player["user_id"])
    if p["role"] == "kapitan" and not await get(p["commander_id"]):
        await set_sardor(p["user_id"])
    await cb_ally(cb, player, state)


# ------------------------------------------------------------------ qo'shilish
async def card(cb, uid, a):
    text = (face(a) + "\n" + await crew(a["cid"]) + f"\n\n🎖 Kapitanlar: {a['caps']}/{CAPTAINS_MAX}\n🗺 Ittifoq hududlari: {a['lands']} ta\n\n"
            f"Qo'shilsangiz, 🎖 kapitan bo'lasiz: to'dangizni o'zingiz boshqarasiz, daromadingizning {int(ALLIANCE_TAX * 100)}% qo'mondonga o'tadi.")
    await show_photo(cb, a["photo"], text, [[("✅ Qo'shilish", f"ally_j:{a['cid']}")], [("⬅️ Ittifoq", "ally"), BACK]])


@router.callback_query(F.data == "ally_f")
async def cb_friend(cb: CallbackQuery, player):
    by = await host(player["user_id"])
    if not by or not (a := await get(by["user_id"])):
        await alert(cb, "Sizni taklif qilgan do'stingiz hali ittifoq yaratmagan." if by else "Siz o'yinga do'st havolasi bilan kirmagansiz.")
        return
    await card(cb, player["user_id"], a)


@router.callback_query(F.data.regexp(r"^ally_c:\d{1,15}$"))
async def cb_card(cb: CallbackQuery, player):
    if not (a := await get(int(cb.data[7:]))):
        await alert(cb, "Bu ittifoq endi yo'q.")
        return
    await card(cb, player["user_id"], a)


@router.callback_query(F.data.regexp(r"^ally_j:\d{1,15}$"))
async def cb_join(cb: CallbackQuery, player):
    uid, cid = player["user_id"], int(cb.data[7:])
    if err := await join(uid, cid):
        await alert(cb, err)
        return
    a, p = await get(cid), await game.get_player(uid)
    await game.notify(cb.bot, cid, f"🤝 <b>{esc(p['gang'])}</b> ({esc(p['name'])}, {progress.level_of(p['xp'])}-daraja) ittifoqingizga qo'shildi! Endi u kapitaningiz ({a['caps']}/{CAPTAINS_MAX}).",
                      kb([[("🤝 Ittifoq", "ally")]]))
    await show(cb, f"🎉 Siz <b>{esc(a['name'])}</b> ittifoqiga qo'shildingiz! Lavozimingiz: 🎖 Kapitan.", [[("🤝 Ittifoq", "ally"), BACK]])


# ------------------------------------------------------------------ yaratish va sozlash
SKIP = [[("⏭ O'tkazib yuborish", "ally_skip")]]
STOP = [[("❌ Bekor qilish", "ally")]]
ASK = {"name": "✍️ Ittifoq nomini yozing (3–20 belgi):",
       "photo": "🖼 Ittifoq rasmini yuboring (fayl emas, oddiy rasm qilib).\n\n⚠️ Odobsiz yoki birovning shaxsiy rasmini qo'ymang: admin o'chiradi va bloklaydi.",
       "motto": f"🗣 Ittifoq shiorini yozing ({MOTTO_LEN[0]}–{MOTTO_LEN[1]} belgi).\nMasalan: <i>Birga turamiz, birga yengamiz!</i>\n\n⚠️ Haqorat, havola va reklama yozmang."}


@router.callback_query(F.data == "ally_new")
async def cb_new(cb: CallbackQuery, player, state: FSMContext):
    p = await game.get_player(player["user_id"])
    if p["role"] != "sardor":
        await alert(cb, "Siz allaqachon ittifoqdasiz.")
    elif progress.level_of(p["xp"]) < ALLIANCE_LEVEL:
        await alert(cb, f"Ittifoqni {ALLIANCE_LEVEL}-darajadan boshlab yaratsa bo'ladi.")
    elif (have := await game.territory_count(p["user_id"])) < ALLIANCE_STREETS:
        await alert(cb, f"Ittifoq yaratish uchun {ALLIANCE_STREETS} ta hudud kerak, sizda {have}.")
    elif p["yuan"] < ALLIANCE_PRICE:
        await alert(cb, f"Pul yetmaydi: ittifoq yaratish {game.money(ALLIANCE_PRICE)}, sizda {game.money(p['yuan'])}.")
    else:
        await state.set_state(Ally.name)
        await state.set_data({"new": 1})
        await show(cb, "👑 <b>Ittifoq yaratish</b>\n\n" + ASK["name"], STOP)


@router.message(Ally.name, F.text, ~F.text.startswith("/"))
async def msg_name(msg: Message, player, state: FSMContext):
    new, uid = " ".join(msg.text.split()), player["user_id"]
    if not 3 <= len(new) <= 20 or not NAME_RE.match(new) or not any(c.isalnum() for c in new):
        await msg.answer("❗ 3–20 belgi: harf, raqam, probel. Qayta yozing:", reply_markup=kb(STOP))
        return
    if await db.val("SELECT 1 FROM alliances WHERE name=? COLLATE NOCASE AND cid!=?", new, uid):
        await msg.answer(f"❗ {TAKEN}", reply_markup=kb(STOP))
        return
    if (await state.get_data()).get("new"):
        await state.set_state(None)
        await state.set_data({"ally": new})
        await msg.answer(f"🤝 <b>{esc(new)}</b>\n\nShu nom bilan ittifoq yaratamizmi? Narxi {game.money(ALLIANCE_PRICE)}. Rasm va shiorni keyingi qadamda qo'yasiz.",
                         reply_markup=kb([[(f"✅ Yaratish — {game.money(ALLIANCE_PRICE)}", "ally_go")], [("✏️ Boshqa nom", "ally_new"), ("❌ Bekor qilish", "ally")]]))
        return
    await state.clear()
    try:
        ok = await db.change("UPDATE alliances SET name=? WHERE cid=?", new, uid)
    except sqlite3.IntegrityError:
        ok = 0
    await msg.answer(f"✅ Ittifoqingiz endi <b>{esc(new)}</b>!" if ok else f"❗ {TAKEN}", reply_markup=kb([[("🤝 Ittifoq", "ally"), BACK]]))
    if ok:
        await report(msg.bot, player, "name", new)


@router.callback_query(F.data == "ally_go")
async def cb_go(cb: CallbackQuery, player, state: FSMContext):
    name, uid = (await state.get_data()).get("ally"), player["user_id"]
    if not name:
        await alert(cb, "Ittifoq nomini qaytadan yozing.")
        return
    if err := await found(uid, name):
        await alert(cb, err)
        return
    await state.set_state(Ally.photo)
    await state.set_data({"new": 1})
    await show(cb, f"🎉 <b>{esc(name)}</b> ittifoqi yaratildi! Siz — 👑 Qo'mondon.\n\n{ASK['photo']}", SKIP)
    await report(cb.bot, player, "name", name)
    for f in await db.all("SELECT p.user_id FROM referrals r JOIN players p ON p.user_id=r.user_id WHERE r.inviter=? AND p.banned=0 AND p.role='sardor' AND p.user_id!=r.inviter", uid):
        await game.notify(cb.bot, f["user_id"], f"👑 Sizni o'yinga taklif qilgan <b>{esc(player['gang'])}</b> ittifoq yaratdi: <b>{esc(name)}</b>! Xohlasangiz, qo'shila olasiz.",
                          kb([[("🤝 Do'st ittifoqiga qo'shilish", "ally_f")]]))


async def advance(target, state, uid, done) -> None:
    """Yaratish paytida rasmdan keyin shior so'raladi, sozlashda esa darrov tugaydi. target — matn va tugmalarni chiqaradigan funksiya."""
    if (await state.get_data()).get("new") and await state.get_state() == Ally.photo.state:
        await state.set_state(Ally.motto)
        await target(done + ASK["motto"], SKIP)
        return
    new = (await state.get_data()).get("new")
    await state.clear()
    await target((done + ("🎉 Ittifoqingiz tayyor!\n\nEndi kapitan yig'ing: do'stlaringizni o'z havolangiz bilan o'yinga chaqiring yoki yangi sardorlar o'zi qo'shilishini kuting." if new else "")).strip(),
                 [[("📨 Do'st taklif qilish", "ref")]] * bool(new) + [[("🤝 Ittifoq", "ally"), BACK]])


@router.callback_query(F.data == "ally_skip")
async def cb_skip(cb: CallbackQuery, player, state: FSMContext):
    if await state.get_state() not in (Ally.photo.state, Ally.motto.state):
        await cb_ally(cb, player, state)
        return
    await advance(lambda text, rows: show(cb, text, rows), state, player["user_id"], "")


@router.message(Ally.photo, F.photo)
async def msg_photo(msg: Message, player, state: FSMContext):
    pic = msg.photo[-1].file_id
    if not await db.change("UPDATE alliances SET photo=? WHERE cid=?", pic, player["user_id"]):
        await state.clear()
        return
    await report(msg.bot, player, "photo", pic)
    await advance(lambda text, rows: msg.answer(text, reply_markup=kb(rows)), state, player["user_id"], "✅ Rasm qo'yildi.\n\n")


@router.message(Ally.photo, ~F.text.startswith("/"))
async def msg_photo_wrong(msg: Message, state: FSMContext):
    await msg.answer("🖼 Rasm yuboring (fayl yoki video emas, oddiy rasm qilib).", reply_markup=kb(SKIP if (await state.get_data()).get("new") else STOP))


@router.message(Ally.motto, F.text, ~F.text.startswith("/"))
async def msg_motto(msg: Message, player, state: FSMContext):
    new = " ".join("".join(c if c.isprintable() or c == "\u200d" else " " for c in msg.text).split()).strip("«»\"“”").strip()
    back = kb(SKIP if (await state.get_data()).get("new") else STOP)
    if not MOTTO_LEN[0] <= len(new) <= MOTTO_LEN[1] or not any(c.isalpha() for c in new):
        await msg.answer(f"❗ Shior {MOTTO_LEN[0]}–{MOTTO_LEN[1]} belgi bo'lsin va ichida harf bo'lsin. Sizniki: {len(new)} belgi. Qayta yozing:", reply_markup=back)
        return
    if LINK_RE.search(new):
        await msg.answer("❗ Shiorda havola va @nom bo'lmaydi. Qayta yozing:", reply_markup=back)
        return
    if not await db.change("UPDATE alliances SET motto=? WHERE cid=?", new, player["user_id"]):
        await state.clear()
        return
    await report(msg.bot, player, "motto", new)
    await advance(lambda text, rows: msg.answer(text, reply_markup=kb(rows)), state, player["user_id"], "✅ Shior yozildi.\n\n")


async def report(bot, p, what, value) -> None:
    """Tartib uchun: ittifoqning yangi nomi, rasmi va shiorini admin ko'radi va kerak bo'lsa o'chiradi."""
    uid, title = p["user_id"], {"name": "ittifoq nomini yozdi", "photo": "ittifoqiga shu rasmni qo'ydi", "motto": "ittifoq shiorini yozdi"}[what]
    text, mk = f"🤝 <b>{esc(p['gang'])}</b> ({esc(p['name'])}) {title}", kb([[("🗑 O'chirish", f"allydel:{what}:{uid}"), ("👤 Kartasi", f"ap:{uid}:view")]])
    for a in ADMIN_IDS:
        if a == uid:
            continue
        if what == "photo":
            with suppress(Exception):
                await bot.send_photo(a, value, caption=text + ".", reply_markup=mk)
        else:
            await game.notify(bot, a, f"{text}:\n<blockquote>{esc(value)}</blockquote>", mk)


@router.callback_query(F.from_user.id.in_(ADMIN_IDS), F.data.regexp(r"^allydel:(name|photo|motto):\d{1,15}$"))
async def cb_moderate(cb: CallbackQuery):
    _, what, uid = cb.data.split(":")
    if what == "name":      # nomsiz ittifoq bo'lmaydi: vaqtincha betakror nom beriladi
        n = await db.val("SELECT COALESCE(MAX(CAST(SUBSTR(name, 9) AS INTEGER)), 0) + 1 FROM alliances WHERE name GLOB 'Ittifoq [0-9]*'")
        ok = await db.change("UPDATE alliances SET name=? WHERE cid=?", f"Ittifoq {n}", int(uid))
    else:
        ok = await db.change(f"UPDATE alliances SET {what}='' WHERE cid=? AND {what}!=''", int(uid))
    if ok:
        await game.notify(cb.bot, int(uid), f"🗑 Admin ittifoqingizning {dict(name='nomini', photo='rasmini', motto='shiorini')[what]} o'chirdi. Iltimos, odoblisini qo'ying.", kb([[("✏️ Sozlash", "ally_set")]]))
    await show(cb, "🗑 O'chirildi." if ok else "Allaqachon o'chirilgan yoki ittifoq tarqalgan.", [[("👤 Kartasi", f"ap:{uid}:view"), ("🛠 Admin panel", "adm")]])


async def own(cb, player):
    """Qo'mondonning o'z ittifoqi; bo'lmasa, ogohlantiradi."""
    a = await get(player["user_id"])
    if not a:
        await alert(cb, GONE)
    return a


@router.callback_query(F.data == "ally_set")
async def cb_set(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    if not (a := await own(cb, player)):
        return
    who = f"🔓 Ochiq: {ALLIANCE_LEVEL}-darajaga yetmagan istagan sardor qo'shila oladi" if a["open"] else "🔒 Yopiq: faqat o'zingiz taklif qilgan do'stlar qo'shiladi"
    await show(cb, face(a) + f"\n🖼 Rasm: {'bor' if a['photo'] else 'hali tanlanmagan'}\n{who}",
               [[("✏️ Nom", "ally_e:name"), ("🖼 Rasm", "ally_e:photo"), ("🗣 Shior", "ally_e:motto")],
                [("🔒 Yopiq qilish" if a["open"] else "🔓 Ochiq qilish", "ally_open")], [("💔 Ittifoqni tarqatish", "ally_end")], [("⬅️ Ittifoq", "ally"), BACK]])


@router.callback_query(F.data.regexp(r"^ally_e:(name|photo|motto)$"))
async def cb_edit(cb: CallbackQuery, player, state: FSMContext):
    if not (a := await own(cb, player)):
        return
    what = cb.data[7:]
    await state.set_state(getattr(Ally, what))
    await state.set_data({})
    await show(cb, ASK[what], [[("🗑 Olib tashlash", f"ally_x:{what}")]] * bool(what != "name" and a[what]) + [[("❌ Bekor qilish", "ally_set")]])


@router.callback_query(F.data.regexp(r"^ally_x:(photo|motto)$"))
async def cb_remove(cb: CallbackQuery, player, state: FSMContext):
    await db.run(f"UPDATE alliances SET {cb.data[7:]}='' WHERE cid=?", player["user_id"])
    await cb_set(cb, player, state)


@router.callback_query(F.data == "ally_open")
async def cb_open(cb: CallbackQuery, player, state: FSMContext):
    await db.run("UPDATE alliances SET open=1-open WHERE cid=?", player["user_id"])
    await cb_set(cb, player, state)


@router.callback_query(F.data == "ally_end")
async def cb_end(cb: CallbackQuery, player):
    if a := await own(cb, player):
        await show(cb, f"💔 <b>{esc(a['name'])}</b> ittifoqini tarqatasizmi?\n\nKapitanlar mustaqil sardor bo'ladi, yordamga borganlar uyiga qaytadi. Pul qaytarilmaydi.",
                   [[("💔 Ha, tarqataman", "ally_endy"), ("❌ Yo'q", "ally_set")]])


@router.callback_query(F.data == "ally_endy")
async def cb_end_yes(cb: CallbackQuery, player):
    if not (a := await own(cb, player)):
        return
    for m in await disband(a["cid"]):
        await game.notify(cb.bot, m["user_id"], f"💔 Qo'mondon <b>{esc(a['name'])}</b> ittifoqini tarqatdi. Endi mustaqil sardorsiz.", kb([[("🤝 Ittifoq", "ally")]]))
    await show(cb, "💔 Ittifoq tarqatildi. Endi mustaqil sardorsiz.", [[("🤝 Ittifoq", "ally"), BACK]])


@router.callback_query(F.data == "ally_msg")
async def cb_ally_msg(cb: CallbackQuery, state: FSMContext, player):
    if not player["commander_id"]:
        await alert(cb, GONE)
        return
    await state.set_state(Player.ally_msg)
    await show(cb, "📣 Ittifoqdoshlarga xabaringizni yozing (300 belgigacha):", [[("❌ Bekor qilish", "menu")]])


@router.message(Player.ally_msg, F.text, ~F.text.startswith("/"))
async def msg_ally(msg: Message, state: FSMContext, player):
    await state.clear()
    p = await game.get_player(player["user_id"])
    if not p["commander_id"]:
        return
    sent = 0
    for m in await game.alliance_members(p["commander_id"]):
        if m["user_id"] != p["user_id"]:
            await game.notify(msg.bot, m["user_id"], f"📣 {ROLES[p['role']]} <b>{esc(p['name'])}</b> ({esc(p['gang'])}):\n\n"
                                                     f"{esc(msg.text[:300])}", kb([[("↩️ Javob yozish", "ally_msg")]]))
            sent += 1
    await msg.answer(f"✅ {sent} ta ittifoqdoshga yuborildi.", reply_markup=kb([[("🤝 Ittifoq", "ally"), BACK]]))


@router.callback_query(F.data.regexp(r"^(ai|ad):\d+$"))
async def cb_old(cb: CallbackQuery):
    await alert(cb, "Bu taklif eskirgan. Endi ittifoqqa 🏠 Menyu → 🤝 Ittifoq orqali qo'shilinadi.")


# ------------------------------------------------------------------ chiqish
@router.callback_query(F.data == "lr")
async def cb_leave_request(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    if p["role"] != "kapitan":
        return
    await game.notify(cb.bot, p["commander_id"],
                      f"🤝 Kapitan <b>{esc(p['name'])}</b> ({esc(p['gang'])}) ittifoqni tinch tark etish uchun "
                      "siz bilan kelishmoqchi.",
                      kb([[("✅ Ruxsat berish", f"la:{p['user_id']}"), ("❌ Rad etish", f"ln:{p['user_id']}")]]))
    await alert(cb, "📨 So'rov qo'mondonga yuborildi.")


@router.callback_query(F.data.startswith("la:"))
async def cb_leave_ok(cb: CallbackQuery, player):
    cap = await game.get_player(int(cb.data[3:]))
    if not cap or cap["commander_id"] != player["user_id"] or cap["role"] != "kapitan":
        await alert(cb, "So'rov endi kuchda emas.")
        return
    await set_sardor(cap["user_id"])
    await left_at(cap["user_id"], player["user_id"])
    await game.notify(cb.bot, cap["user_id"], "🤝 Qo'mondon ruxsat berdi — siz ittifoqni tinch tark etdingiz. Endi yana sardorsiz.")
    await show(cb, f"✅ {esc(cap['name'])} ittifoqni tinch tark etdi.", [[BACK]])



@router.callback_query(F.data.startswith("ln:"))
async def cb_leave_no(cb: CallbackQuery, player):
    cap = await game.get_player(int(cb.data[3:]))
    if not cap or cap["commander_id"] != player["user_id"] or cap["role"] != "kapitan":
        await alert(cb, "So'rov endi kuchda emas.")
        return
    await game.notify(cb.bot, cap["user_id"], "❌ Qo'mondon ittifoqdan chiqishingizga rozi bo'lmadi.")
    await show(cb, "❌ So'rov rad etildi.", [[BACK]])


@router.callback_query(F.data == "lx")
async def cb_betray(cb: CallbackQuery, player):
    if player["role"] != "kapitan":
        await alert(cb, GONE)
        return
    await show(cb, "🗡 <b>Keskin chiqish</b>\n\nQo'mondon bilan kelishmasdan chiqsangiz, bu <b>xiyonat</b> hisoblanadi: "
                   "qo'mondon va butun ittifoqqa xabar boradi, profilingizda xiyonat belgisi qoladi.\n\nRostdan ham chiqasizmi?",
               [[("🗡 Ha, chiqaman", "lxy"), ("❌ Yo'q", "ally")]])


@router.callback_query(F.data == "lxy")
async def cb_betray_yes(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    if p["role"] != "kapitan":
        return
    cid = p["commander_id"]
    await set_sardor(p["user_id"])
    await left_at(p["user_id"], cid)
    await db.run("UPDATE players SET betrayals=betrayals+1 WHERE user_id=?", p["user_id"])
    text = f"⚠️ <b>XIYONAT!</b>\n\nKapitan <b>{esc(p['name'])}</b> ({esc(p['gang'])}) bizga xiyonat qildi va ittifoqni tark etdi!"
    for m in await game.alliance_members(cid):
        await game.notify(cb.bot, m["user_id"], text)
    await show(cb, "🗡 Siz ittifoqni tark etdingiz. Endi mustaqil sardorsiz.", [[BACK]])


@router.callback_query(F.data == "ally_kick")
async def cb_kick(cb: CallbackQuery, player):
    if player["role"] != "qomondon":
        await alert(cb, GONE)
        return
    caps = [m for m in await game.alliance_members(player["user_id"]) if m["role"] == "kapitan"]
    rows = [[(f"🚪 {m['name']} — {m['gang']}", f"ak:{m['user_id']}")] for m in caps]
    rows.append([("⬅️ Ittifoq", "ally")])
    await show(cb, "Qaysi kapitanni ittifoqdan chiqarasiz?", rows)


@router.callback_query(F.data.startswith("ak:"))
async def cb_kick_yes(cb: CallbackQuery, player):
    cap = await game.get_player(int(cb.data[3:]))
    if not cap or cap["commander_id"] != player["user_id"] or cap["role"] != "kapitan":
        return
    await set_sardor(cap["user_id"])
    await left_at(cap["user_id"], player["user_id"])
    await game.notify(cb.bot, cap["user_id"], "🚪 Qo'mondon sizni ittifoqdan chiqardi. Endi yana mustaqil sardorsiz.")
    await show(cb, f"🚪 {esc(cap['name'])} ittifoqdan chiqarildi.", [[("🤝 Ittifoq", "ally"), BACK]])
