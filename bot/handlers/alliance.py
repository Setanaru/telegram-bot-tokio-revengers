"""Ittifoq: taklif, qabul, tinch chiqish, xiyonat, kapitanni chiqarish."""
import html

from aiogram import BaseMiddleware, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game
from ..data import *  # noqa: F401,F403
from ..ui import BACK, AllyInvite, Player, alert, grid, kb, show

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


async def close_all():
    """Hamma ittifoqni bekor qiladi va yordamga borganlarni uyga qaytaradi. Yangi yopilgan bo'lsa — True (bir marta xabar qilinadi)."""
    if ALLIANCE_ON:
        await db.set_setting("ally_closed", "0")
        return False
    await db.run("UPDATE members SET status='home', territory_id=NULL, until=NULL WHERE status='guard' AND EXISTS "
                 "(SELECT 1 FROM territories t WHERE t.id=members.territory_id AND t.owner_id IS NOT NULL AND t.owner_id!=members.owner_id)")
    await db.run("UPDATE players SET role='sardor', commander_id=NULL WHERE commander_id IS NOT NULL OR role!='sardor'")
    await db.run("DELETE FROM invites")
    if await db.get_setting("ally_closed") == "1":
        return False
    await db.set_setting("ally_closed", "1")
    return bool(await db.val("SELECT 1 FROM players LIMIT 1"))


async def check_commander_alone(bot, cid):
    """Kapitanlari qolmagan qo'mondon yana sardorga aylanadi."""
    members = await game.alliance_members(cid)
    if all(m["user_id"] == cid for m in members):
        await set_sardor(cid)
        await game.notify(bot, cid, "ℹ️ Ittifoqingizda kapitan qolmadi — ittifoq tarqaldi, siz yana sardorsiz.")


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
                                "Endi 🤝 Ittifoq bo'limida o'z ittifoqingizni tuzishingiz mumkin.")
    await game.notify(bot, cid, f"🎩 Kapitaningiz <b>{esc(p['gang'])}</b> Tokio Doni bo'ldi. Don hech kimga bo'ysunmaydi, shuning uchun u ittifoqingizdan chiqdi.")
    await check_commander_alone(bot, cid)


async def captains(cid) -> int:
    return await db.val("SELECT COUNT(*) FROM players WHERE commander_id=? AND user_id!=?", cid, cid)


GONE = "Bu tugma eskirgan: siz endi bu ittifoqda emassiz yoki lavozimingiz o'zgargan."
DON_FREE = "🎩 Don boshqa qo'mondonga bo'ysunmaydi. U faqat o'z ittifoqini tuzadi."
FULL = f"Ittifoq to'la: qo'mondon ko'pi bilan {CAPTAINS_MAX} ta kapitan oladi."


async def join(uid, cid) -> str:
    """uid ni cid ga kapitan, cid ni qo'mondon qiladi. Xato matn qaytarsa — hech narsa o'zgarmagan. Hamma shart bitta so'rovning
    ichida tekshiriladi: necha kishi bir vaqtda bossa ham kapitanlar CAPTAINS_MAX dan oshmaydi."""
    if await db.change("UPDATE players SET role=CASE user_id WHEN ? THEN 'qomondon' ELSE 'kapitan' END, commander_id=? WHERE user_id IN (?,?) "
                       "AND EXISTS (SELECT 1 FROM players c WHERE c.user_id=? AND c.role!='kapitan') "
                       "AND EXISTS (SELECT 1 FROM players u WHERE u.user_id=? AND u.role='sardor') "
                       "AND NOT EXISTS (SELECT 1 FROM territories d WHERE d.special=1 AND d.owner_id=?) "
                       "AND (SELECT COUNT(*) FROM players k WHERE k.commander_id=? AND k.user_id!=?) < ?",
                       cid, cid, cid, uid, cid, uid, uid, cid, cid, CAPTAINS_MAX):
        return ""
    if await is_don(uid):
        return DON_FREE
    return FULL if await captains(cid) >= CAPTAINS_MAX else "Taklif endi kuchda emas yoki siz allaqachon ittifoqdasiz."


@router.callback_query(F.data == "ally")
async def cb_ally(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    tc = await game.territory_count(p["user_id"])
    rows = []
    if p["role"] == "sardor":
        lines = ["🤝 <b>Ittifoq</b>\n", "Siz hech qaysi ittifoqda emassiz.\n",
                 f"👑 Qo'mondon bo'lish uchun kamida {COMMANDER_MIN_TERRITORIES} ta hudud kerak (sizda {tc}).",
                 f"Qo'mondon o'ziga ko'pi bilan {CAPTAINS_MAX} ta kapitan oladi va ular daromadidan {int(ALLIANCE_TAX * 100)}% ulush oladi.",
                 "\n🎩 Siz Donsiz: boshqa qo'mondonga bo'ysunmaysiz, faqat o'z ittifoqingizni tuzasiz." if await is_don(p["user_id"])
                 else "\nYoki biror qo'mondon sizga taklif yuborishini kuting."]
        if tc >= COMMANDER_MIN_TERRITORIES:
            rows.append([("📨 Ittifoqqa taklif yuborish", "ally_inv")])
    else:
        cid = p["commander_id"]
        members = await game.alliance_members(cid)
        cmd = await game.get_player(cid)
        total_t = 0
        lines = [f"🤝 <b>{esc(cmd['gang'])} ittifoqi</b>\n"]
        for m in members:
            n = await game.territory_count(m["user_id"])
            total_t += n
            lines.append(f"{ROLES[m['role']]} {esc(m['name'])} — 🏴 {esc(m['gang'])}, 🗺 {n}")
        caps = sum(m["user_id"] != cid for m in members)
        lines.append(f"\n🎖 Kapitanlar: {caps}/{CAPTAINS_MAX}" + (" — to'la" if caps >= CAPTAINS_MAX else "") + f"\n🗺 Ittifoq hududlari: {total_t} ta")
        if p["role"] == "qomondon":
            lines.append(f"💴 Kapitanlardan olingan ulush: {game.money(p['tax_earned'])}")
            rows = grid([("📣 Xabar", "ally_msg")] + ([("📨 Taklif", "ally_inv")] if caps < CAPTAINS_MAX else [])
                        + ([("🚪 Chiqarish", "ally_kick")] if caps else []))
        else:
            lines.append(f"Daromadingizning {int(ALLIANCE_TAX * 100)}% qo'mondonga o'tadi.")
            rows = [[("📣 Xabar yozish", "ally_msg"), ("🤝 Tinch chiqish", "lr")], [("🗡 Keskin chiqish (xiyonat)", "lx")]]
    rows.append([("🏆 Reyting", "top:i"), BACK])
    await show(cb, "\n".join(lines), rows)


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


# ------------------------------------------------------------------ taklif
@router.callback_query(F.data == "ally_inv")
async def cb_inv(cb: CallbackQuery, state: FSMContext, player):
    p = await game.get_player(player["user_id"])
    if p["role"] == "kapitan":
        await alert(cb, "Taklifni faqat qo'mondon yuboradi.")
        return
    if p["role"] == "sardor" and await game.territory_count(p["user_id"]) < COMMANDER_MIN_TERRITORIES:
        await alert(cb, f"Qo'mondon bo'lish uchun kamida {COMMANDER_MIN_TERRITORIES} ta hudud kerak.")
        return
    if await captains(p["user_id"]) >= CAPTAINS_MAX:
        await alert(cb, FULL)
        return
    await state.set_state(AllyInvite.gang)
    await show(cb, "📨 Ittifoqqa taklif qilmoqchi bo'lgan <b>to'da nomini</b> yozing:", [[("❌ Bekor qilish", "menu")]])


@router.message(AllyInvite.gang, F.text, ~F.text.startswith("/"))
async def msg_inv(msg: Message, state: FSMContext, player):
    await state.clear()
    p = await game.get_player(player["user_id"])
    target = await game.get_player_by_gang(msg.text)
    back = kb([[("🤝 Ittifoq", "ally"), BACK]])
    if p["role"] == "kapitan" or await captains(p["user_id"]) >= CAPTAINS_MAX:
        await msg.answer("❗ " + (FULL if p["role"] != "kapitan" else "Kapitan taklif yubora olmaydi."), reply_markup=back)
        return
    if not target or target["user_id"] == p["user_id"] or target["banned"]:
        await msg.answer("❗ Bunday to'da topilmadi.", reply_markup=back)
        return
    if target["role"] != "sardor":
        await msg.answer("❗ Bu to'da allaqachon ittifoqda.", reply_markup=back)
        return
    if await is_don(target["user_id"]):
        await msg.answer("❗ Bu to'da sardori — Tokio Doni. " + DON_FREE, reply_markup=back)
        return
    if await db.val("SELECT 1 FROM invites WHERE inviter=? AND user_id=? AND at>?", p["user_id"], target["user_id"], game.now() - INVITE_AGAIN_MIN * 60):
        await msg.answer(f"⏳ Bu to'daga hozirgina taklif yubordingiz. {INVITE_AGAIN_MIN} daqiqadan keyin qaytadan yuborishingiz mumkin.", reply_markup=back)
        return
    await db.run("INSERT OR REPLACE INTO invites(inviter, user_id, at) VALUES(?,?,?)", p["user_id"], target["user_id"], game.now())
    await game.notify(msg.bot, target["user_id"],
                      f"👑 <b>{esc(p['name'])}</b> ({esc(p['gang'])}) sizni ittifoqqa taklif qilmoqda!\n\n"
                      f"• Siz <b>kapitan</b> bo'lasiz va odamlaringizni o'zingiz boshqarasiz.\n"
                      f"• Daromadingizning {int(ALLIANCE_TAX * 100)}% qo'mondonga o'tadi.\n"
                      f"• Hududlaringiz ittifoq hududlariga qo'shiladi, hujumda yordam so'rashingiz mumkin.",
                      kb([[("✅ Qabul qilish", f"ai:{p['user_id']}"), ("❌ Rad etish", f"ad:{p['user_id']}")]]))
    await msg.answer(f"📨 Taklif <b>{esc(target['gang'])}</b> to'dasiga yuborildi.", reply_markup=back)


async def invited(inviter, uid) -> bool:
    """Taklif hali kuchdami. Chiqarilgan kapitan eski tugma bilan qaytib kira olmaydi."""
    return bool(await db.val("SELECT 1 FROM invites WHERE inviter=? AND user_id=? AND at>?", inviter, uid, game.now() - INVITE_DAYS * 86400))


@router.callback_query(F.data.startswith("ai:"))
async def cb_accept(cb: CallbackQuery, player):
    uid, cid = player["user_id"], int(cb.data[3:])
    inviter = await game.get_player(cid)
    if (await game.get_player(uid))["role"] != "sardor":
        await alert(cb, "Siz allaqachon ittifoqdasiz.")
        return
    if not inviter or inviter["banned"] or not await invited(cid, uid) or (
            inviter["role"] == "sardor" and await game.territory_count(cid) < COMMANDER_MIN_TERRITORIES):
        await alert(cb, "Taklif endi kuchda emas.")
        return
    err = await join(uid, cid)
    if err:
        await alert(cb, err)
        return
    await db.run("DELETE FROM invites WHERE user_id=?", uid)
    n = await captains(cid)
    await game.notify(cb.bot, cid, f"🤝 <b>{esc(player['gang'])}</b> taklifingizni qabul qildi! "
                                   f"{esc(player['name'])} endi sizning kapitaningiz ({n}/{CAPTAINS_MAX}). Siz — 👑 Qo'mondon!")
    await show(cb, f"🤝 Siz <b>{esc(inviter['gang'])}</b> ittifoqiga qo'shildingiz! Lavozimingiz: 🎖 Kapitan.",
               [[("🤝 Ittifoq", "ally"), BACK]])


@router.callback_query(F.data.startswith("ad:"))
async def cb_decline(cb: CallbackQuery, player):
    if await db.change("DELETE FROM invites WHERE inviter=? AND user_id=?", int(cb.data[3:]), player["user_id"]):
        await game.notify(cb.bot, int(cb.data[3:]), f"❌ <b>{esc(player['gang'])}</b> ittifoq taklifingizni rad etdi.")
    await show(cb, "❌ Taklif rad etildi.", [[BACK]])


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
    await game.notify(cb.bot, cap["user_id"], "🤝 Qo'mondon ruxsat berdi — siz ittifoqni tinch tark etdingiz. Endi yana sardorsiz.")
    await show(cb, f"✅ {esc(cap['name'])} ittifoqni tinch tark etdi.", [[BACK]])
    await check_commander_alone(cb.bot, player["user_id"])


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
    await db.run("UPDATE players SET betrayals=betrayals+1 WHERE user_id=?", p["user_id"])
    text = f"⚠️ <b>XIYONAT!</b>\n\nKapitan <b>{esc(p['name'])}</b> ({esc(p['gang'])}) bizga xiyonat qildi va ittifoqni tark etdi!"
    for m in await game.alliance_members(cid):
        await game.notify(cb.bot, m["user_id"], text)
    await show(cb, "🗡 Siz ittifoqni tark etdingiz. Endi mustaqil sardorsiz.", [[BACK]])
    await check_commander_alone(cb.bot, cid)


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
    await game.notify(cb.bot, cap["user_id"], "🚪 Qo'mondon sizni ittifoqdan chiqardi. Endi yana mustaqil sardorsiz.")
    await show(cb, f"🚪 {esc(cap['name'])} ittifoqdan chiqarildi.", [[("🤝 Ittifoq", "ally"), BACK]])
    await check_commander_alone(cb.bot, player["user_id"])
