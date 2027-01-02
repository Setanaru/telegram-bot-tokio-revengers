"""🎟 Promokodlar: tayyorlash (tugma yoki matn bilan), ochish, to'xtatish, qayta e'lon qilish. Yordamchining kodida chegara bor (data.PROMO_HELPER*)."""
import random
import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, festival, game, staff
from .. import msg as msg_
from ..acts import log
from ..chats import CHATS
from ..config import ADMIN_IDS
from ..data import PROMO_HELPER, PROMO_HELPER_DAY
from ..progress import local
from ..ui import Admin, alert, cut, grid, kb, show

router = Router()
router.message.filter(staff.Can("promo"))
router.callback_query.filter(staff.Can("promo"))
esc = game.esc
owner = F.from_user.id.in_(ADMIN_IDS)
ADM = ("🛠 Admin panel", "adm")
STEPS = {"y": ("yuan", "💴", (0, 200, 500, 1000)), "f": ("food", "🍙", (0, 200, 300, 500)), "m": ("men", "👥", (20, 50, 100, 300))}
PER = 10
_draft: dict[int, dict] = {}        # admin -> tayyorlayotgan kodi (ochilguncha)


def fresh() -> str:
    return "TOKYO-" + "".join(random.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(4))


def mine(uid) -> dict:
    return _draft.setdefault(uid, {"code": fresh(), "yuan": 500, "food": 300, "men": 50})


async def promo_draft(uid):
    """Tayyorlanayotgan kod (ruxsat so'rovi uchun)."""
    return _draft.get(uid)


async def promo_left(uid) -> int:
    return PROMO_HELPER_DAY - await db.val("SELECT COUNT(*) FROM promo WHERE by_uid=? AND created>?", uid, game.now() - 86400)


async def barred(uid, d) -> str:
    """Bu kodni ochib bo'lmasa — sababi."""
    if not d["men"] or not d["yuan"] + d["food"]:
        return "Mukofot ham, kishilar soni ham 0 dan katta bo'lsin."
    if uid not in ADMIN_IDS:
        from ..sure import APPROVED
        if not APPROVED.get() and (d["yuan"] > PROMO_HELPER[0] or d["food"] > PROMO_HELPER[1] or d["men"] > PROMO_HELPER[2]):
            return f"Sizga ruxsat: {game.money(PROMO_HELPER[0])}, {game.food_str(PROMO_HELPER[1])} va {PROMO_HELPER[2]} kishigacha. Kattarog'ini bosh admin ochadi."
        if not APPROVED.get() and await promo_left(uid) <= 0:
            return f"24 soatda {PROMO_HELPER_DAY} ta kod ochish mumkin, chegara tugadi."
    return "Bu kod allaqachon bor. Boshqasini yozing." if await db.val("SELECT 1 FROM promo WHERE code=?", d["code"]) else ""


async def view(uid) -> tuple:
    d, boss = mine(uid), uid in ADMIN_IDS
    live = await db.val("SELECT COUNT(*) FROM promo WHERE uses_left>0 AND (? OR by_uid=?)", int(boss), uid)
    text = (f"🎟 <b>Yangi promokod</b>\n\n🔤 Kod: <code>{d['code']}</code>\n💴 {game.money(d['yuan'])}\n🍙 {game.food_str(d['food'])}\n👥 Birinchi <b>{d['men']}</b> kishiga\n"
            f"💰 Jami ketadi: {game.money(d['yuan'] * d['men'])} va {game.num(d['food'] * d['men'])} 🍙\n\n"
            "Tugmalar bilan tanlang yoki yozib yuboring:\n• faqat kod nomi: <code>YANGIYIL</code>\n• yoki hammasi birdan — <code>KOD yuan oziq necha_kishi</code>: <code>YANGIYIL 500 300 50</code>")
    top = None if boss else dict(zip("yfm", PROMO_HELPER))
    if top:
        text += (f"\n\n<b>Chegara</b>: {game.money(top['y'])}, {game.num(top['f'])} 🍙, {top['m']} kishi; 24 soatda {PROMO_HELPER_DAY} ta kod, hozir yana <b>{max(0, await promo_left(uid))}</b> ta ocha olasiz")
    rows = [[((f"• {n}" if d[key] == n else f"{icon} {n}"), f"adm_pr:{k}:{n}") for n in steps if not top or n <= top[k]] for k, (key, icon, steps) in STEPS.items()]
    return text, rows + [[("🎲 Boshqa kod", "adm_pr:c"), (f"📋 Kodlar ({live})", "adm_pr:l:0")], [("✅ Ochish va e'lon qilish", f"adm_pr:go:{uid}")], ([("📅 Oldindan rejalash", "adm_pl")] if boss else []), [ADM]]


@router.callback_query(F.data == "adm_promo")
async def cb_promo(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.promo)
    await show(cb, *await view(cb.from_user.id))


@router.callback_query(F.data.regexp(r"^adm_pr:([yfm]:\d{1,6}|c)$"))
async def cb_set(cb: CallbackQuery, state: FSMContext):
    d, (_, k, *n) = mine(cb.from_user.id), cb.data.split(":")
    if k == "c":
        d["code"] = fresh()
    else:
        d[STEPS[k][0]] = int(n[0])
    await state.set_state(Admin.promo)
    await show(cb, *await view(cb.from_user.id))


@router.message(Admin.promo, F.text, ~F.text.startswith("/"))
async def msg_promo(msg: Message):
    me, d = msg.from_user.id, mine(msg.from_user.id)
    m = re.fullmatch(r"([A-Za-z0-9_-]{3,20})(?:\s+([0-9]{1,6})\s+([0-9]{1,6})\s+([0-9]{1,5}))?", msg.text.strip())
    if not m:
        await msg.answer("❗ Format: <code>KOD yuan oziq necha_kishi</code> yoki faqat kod.\nKod 3–20 belgi: lotin harfi, raqam, - yoki _", reply_markup=kb([[("🎟 Promokod", "adm_promo"), ADM]]))
        return
    d["code"] = m[1].upper()
    if m[2]:
        d |= {"yuan": int(m[2]), "food": int(m[3]), "men": int(m[4])}
        _draft[me] = d
    why = await barred(me, d)
    text, rows = await view(me)
    await msg.answer((f"❗ {why}\n\n" if why else "") + text, reply_markup=kb(rows))


async def announce(bot, code, yuan, food, men) -> bool:
    ch = CHATS["channel"]["id"]
    if ch:
        await msg_.notify(bot, ch, f"🎟 <b>YANGI PROMOKOD!</b>\n\n<code>{code}</code>\n\n🎁 {game.money(yuan)} va {food} 🍙\n👥 Birinchi {men} kishiga!\n\nPastdagi tugmani bosing — bonus avtomatik beriladi 👇",
                          kb([[("🎁 Bonusni olish", await festival.link(bot, "promo_" + code))]]))
    return bool(ch)


@router.callback_query(F.data.regexp(r"^adm_pr:go:\d{1,15}$"))
async def cb_open(cb: CallbackQuery, state: FSMContext):
    me, d = cb.from_user.id, _draft.get(cb.from_user.id)
    if not d:
        await alert(cb, "Bu kod ochib bo'lingan yoki eskirgan. Yangisini tayyorlang.")
        await show(cb, *await view(me))
        return
    why = await barred(me, d)
    if why or not await db.change("INSERT OR IGNORE INTO promo(code, yuan, food, uses_left, created, by_uid) VALUES(?,?,?,?,?,?)", d["code"], d["yuan"], d["food"], d["men"], game.now(), me):
        await alert(cb, f"❗ {why or 'Bu kod allaqachon bor.'}")
        await show(cb, *await view(me))
        return
    _draft.pop(me, None)
    await state.clear()
    code = d["code"]
    sent = await announce(cb.bot, code, d["yuan"], d["food"], d["men"])
    await log(me, f"Promokod {code}: {d['yuan']} ¥, {d['food']} oziq, {d['men']} kishi", "promo", code, code)
    await show(cb, f"✅ Promokod tayyor: <code>{code}</code>\n" + ("📢 Kanalga tugma bilan e'lon qilindi." if sent else "⚠️ Kanal ulanmagan, e'lon chiqmadi.") + f"\nQo'lda: /promo {code}",
               [[("📋 Kodlar", "adm_pr:l:0"), ("🎟 Yana bitta", "adm_promo")], [ADM]])


# ------------------------------------------------------------------ mavjud kodlar
async def taken(r) -> int:
    return await db.val("SELECT COUNT(*) FROM claims WHERE key=?", f"promo:{r['code'].lower()}:{r['created']}")


async def listing(uid, n=0) -> tuple:
    boss = int(uid in ADMIN_IDS)
    all_ = await db.val("SELECT COUNT(*) FROM promo WHERE ? OR by_uid=?", boss, uid)
    n = max(0, min(n, (all_ - 1) // PER))
    rows = await db.all("SELECT * FROM promo WHERE ? OR by_uid=? ORDER BY uses_left>0 DESC, created DESC LIMIT ? OFFSET ?", boss, uid, PER, n * PER)
    lines = [f"{i}. {'🟢' if r['uses_left'] > 0 else '⚪️'} <code>{esc(r['code'])}</code> — {r['yuan']}¥ {r['food']}🍙 · {await taken(r)} kishi oldi, {r['uses_left']} ta qoldi" for i, r in enumerate(rows, n * PER + 1)]
    nav = ([("◀️", f"adm_pr:l:{n - 1}")] if n else []) + ([("▶️", f"adm_pr:l:{n + 1}")] if (n + 1) * PER < all_ else [])
    return ("🎟 <b>Promokodlar</b>\n\n" + ("\n".join(lines) or "Hali kod ochilmagan."),
            grid([(cut(f"{i}. {r['code']}"), f"adm_pr:v:{r['code']}") for i, r in enumerate(rows, n * PER + 1)], 2) + [nav, [("➕ Yangi kod", "adm_promo"), ADM]])


@router.callback_query(F.data.regexp(r"^adm_pr:l:\d{1,4}$"))
async def cb_codes(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(cb, *await listing(cb.from_user.id, int(cb.data[9:])))


@router.message(owner, Command("promos"))
async def cmd_promos(msg: Message):
    text, rows = await listing(msg.from_user.id)
    await msg.answer(text, reply_markup=kb(rows))


@router.message(owner, Command("delpromo"))
async def cmd_delpromo(msg: Message):
    code = msg.text.partition(" ")[2].strip()
    n = await db.change("DELETE FROM promo WHERE code=?", code)
    if n:
        await log(msg.from_user.id, f"Promokod {code.upper()} o'chirildi")
    await msg.answer("✅ O'chirildi." if n else "❗ Bunday kod yo'q.", reply_markup=kb([[("📋 Kodlar", "adm_pr:l:0"), ADM]]))


@router.callback_query(F.data.regexp(r"^adm_pr:[vxad]:[\w-]{3,30}$"))
async def cb_one(cb: CallbackQuery, state: FSMContext):
    """v — ko'rish, x — to'xtatish, a — qayta e'lon, d — o'chirish (faqat bosh admin)."""
    await state.clear()
    _, act, code = cb.data.split(":")
    me = cb.from_user.id
    r = await db.one("SELECT * FROM promo WHERE code=?", code)
    if not r or me not in ADMIN_IDS and r["by_uid"] != me:
        await alert(cb, "Bu kod o'chirilgan." if not r else "Bu kodni boshqa admin ochgan.")
        await show(cb, *await listing(me))
        return
    if act == "x" and await db.change("UPDATE promo SET uses_left=0 WHERE code=? AND uses_left>0", code):
        await log(me, f"Promokod {r['code']} to'xtatildi")
        await alert(cb, "⏹ To'xtatildi: endi hech kim ishlata olmaydi.")
    elif act == "a" and r["uses_left"] > 0:
        sent = await announce(cb.bot, r["code"], r["yuan"], r["food"], r["uses_left"])
        await log(me, f"Promokod {r['code']} kanalda qayta e'lon qilindi")
        await alert(cb, "📢 Kanalda qayta e'lon qilindi." if sent else "Kanal ulanmagan.")
    elif act == "d" and me in ADMIN_IDS:
        await db.run("DELETE FROM promo WHERE code=?", code)
        await log(me, f"Promokod {r['code']} o'chirildi")
        await alert(cb, "🗑 O'chirildi.")
        await show(cb, *await listing(me))
        return
    r = await db.one("SELECT * FROM promo WHERE code=?", code)
    by, n, on = await game.get_player(r["by_uid"]) if r["by_uid"] else None, await taken(r), r["uses_left"] > 0
    await show(cb, f"🎟 <code>{esc(r['code'])}</code> — {'🟢 ishlayapti' if on else '⚪️ tugagan'}\n\n🎁 {game.money(r['yuan'])} va {game.food_str(r['food'])}\n👥 Oldi: <b>{n}</b> kishi, qoldi: <b>{r['uses_left']}</b>\n"
                   f"💰 Berildi: {game.money(r['yuan'] * n)} va {game.num(r['food'] * n)} 🍙\n🕒 {local(r['created']):%d.%m.%Y %H:%M}" + (f"\n👮 {esc(by['name'])}" if by else ""),
               ([[("⏹ To'xtatish", f"adm_pr:x:{code}"), ("📢 Qayta e'lon", f"adm_pr:a:{code}")]] if on else []) + ([[("🗑 O'chirish", f"adm_pr:d:{code}")]] if me in ADMIN_IDS else []) + [[("📋 Kodlar", "adm_pr:l:0"), ADM]])
