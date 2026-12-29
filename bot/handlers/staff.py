"""👮 Yordamchi adminlar sahifalari: bosh admin ularni qo'shadi, ular esa faqat o'z vazifasining tugmalarini ko'radi."""
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, staff
from ..config import ADMIN_IDS
from ..staff import ROLES, Can, IsHelper
from ..ui import BACK, Admin, alert, cut, grid, kb, show
from .admin import esc, find_player, log

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)
BTN = {"quiz": ("🧠 Quiz", "adm_quiz"), "ban": ("🚫 Bloklash", "st_ban"), "inv": ("🚨 Bosqin", "adm_inv")}


async def lookup(text) -> list:
    """ID, @username, to'da nomi yoki ismi bo'yicha o'yinchilar (aniq topilsa — bitta)."""
    q = text.strip().lstrip("@")
    p = await db.one("SELECT * FROM players WHERE username=? COLLATE NOCASE", q) or await find_player(q)
    if p:
        return [p]
    like = "%" + q.replace("%", "").replace("_", "")[:30] + "%"
    return await db.all("SELECT * FROM players WHERE gang LIKE ? OR name LIKE ? OR username LIKE ? LIMIT 15", like, like, like)


def found_text(rows) -> str:
    return f"{len(rows)} ta topildi:\n" + "\n".join(f"{i}. {esc(p['gang'])} ({esc(p['name'])})" for i, p in enumerate(rows, 1)) if rows else "Hech kim topilmadi. Boshqacha yozib ko'ring:"


# ------------------------------------------------------------------ bosh admin: yordamchilar
@router.callback_query(owner, F.data == "adm_st")
async def cb_staff(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    rows = [(u, await game.get_player(u)) for u in staff.STAFF]
    await show(cb, "👮 <b>Yordamchi adminlar</b>\n\n" + ("\n".join(f"• <b>{esc(p['name'] if p else u)}</b> — {staff.names(u)}" for u, p in rows) or "Hozircha hech kim yo'q.")
               + "\n\n<b>Vazifalar</b>\n" + "\n".join(f"{n} — {t}" for n, t in ROLES.values())
               + "\n\nPul berish, to'lovlar, baza va qolgan hamma sozlama faqat sizda qoladi. Ular bosqin boshlasa yoki kimnidir bloklasa, sizga xabar keladi.",
               grid([(cut(f"👮 {p['name'] if p else u}"), f"adm_st:{u}") for u, p in rows]) + [[("➕ Qo'shish", "adm_stadd"), ("🛠 Admin panel", "adm")]])


@router.callback_query(owner, F.data == "adm_stadd")
async def cb_staff_add(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.staff)
    await show(cb, "➕ <b>Kim yordamchi bo'lsin?</b>\n\nID raqami, @username yoki to'da nomini yozing. U botda ro'yxatdan o'tgan bo'lishi kerak.", [[("❌ Bekor qilish", "adm_st")]])


@router.message(owner, Admin.staff, F.text, ~F.text.startswith("/"))
async def msg_staff_add(msg: Message, state: FSMContext):
    rows = [p for p in await lookup(msg.text) if p["user_id"] not in ADMIN_IDS]
    if rows:
        await state.clear()
    if len(rows) == 1:
        text, btn = await staff_view(rows[0]["user_id"])
        await msg.answer(text, reply_markup=kb(btn))
        return
    await msg.answer(found_text(rows), reply_markup=kb(grid([(cut(f"{i}. {p['gang']}"), f"adm_st:{p['user_id']}") for i, p in enumerate(rows, 1)]) + [[("❌ Bekor qilish", "adm_st")]]))


async def staff_view(uid) -> tuple:
    p, have = await game.get_player(uid), staff.STAFF.get(uid, ())
    return (f"👮 <b>{esc(p['name'] if p else uid)}</b>" + (f" ({esc(p['gang'])})" if p else "") + "\n\nVazifani yoqish yoki o'chirish uchun bosing:\n\n"
            + "\n".join(f"{'✅' if r in have else '▫️'} {n} — {t}" for r, (n, t) in ROLES.items()),
            [[(f"{'✅' if r in have else '▫️'} {n}", f"adm_st:{uid}:{r}")] for r, (n, _) in ROLES.items()]
            + ([[("🗑 Yordamchilikdan olish", f"adm_st:{uid}:off")]] if have else []) + [[("⬅️ Yordamchilar", "adm_st"), ("🛠 Admin panel", "adm")]])


@router.callback_query(owner, F.data.regexp(r"^adm_st:[0-9]{1,15}(:(quiz|ban|inv|off))?$"))
async def cb_staff_one(cb: CallbackQuery, state: FSMContext):
    _, uid, act = (cb.data.split(":") + [""])[:3]
    uid = int(uid)
    p, was = await game.get_player(uid), set(staff.STAFF.get(uid, ()))
    if act and (uid in ADMIN_IDS or not was and (not p or p["banned"])):
        await alert(cb, "Bu odamni yordamchi qilib bo'lmaydi: u bosh admin, bloklangan yoki ro'yxatdan o'tmagan.")
        return
    if act:
        new = set() if act == "off" else was ^ {act}
        await staff.put(uid, new)
        await log(cb.from_user.id, f"Yordamchi {p['gang'] if p else uid}: {staff.names(uid) or 'olib tashlandi'}")
        if new - was:
            await game.notify(cb.bot, uid, f"👮 Siz yordamchi adminsiz! Vazifangiz: <b>{staff.names(uid)}</b>\nTugmalari /admin sahifasida.")
        elif was and not new:
            await game.notify(cb.bot, uid, "👮 Siz endi yordamchi admin emassiz.")
        if act == "off":
            await cb_staff(cb, state)
            return
    await show(cb, *await staff_view(uid))


# ------------------------------------------------------------------ yordamchining o'z paneli
def helper_panel(uid) -> tuple:
    have = [r for r in ROLES if r in staff.STAFF.get(uid, ())]
    return "👮 <b>Yordamchi admin paneli</b>\n\n" + "\n".join(f"{ROLES[r][0]} — {ROLES[r][1]}" for r in have), grid([BTN[r] for r in have]) + [[BACK]]


@router.message(IsHelper(), Command("admin"), F.chat.type == "private")
async def cmd_helper(msg: Message, state: FSMContext):
    await state.clear()
    text, rows = helper_panel(msg.from_user.id)
    await msg.answer(text, reply_markup=kb(rows))


@router.callback_query(IsHelper(), F.data == "adm")
async def cb_helper(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(cb, *helper_panel(cb.from_user.id))


# ------------------------------------------------------------------ bloklovchi
@router.callback_query(Can("ban"), F.data == "st_ban")
async def cb_ban(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.staff_ban)
    rows = await db.all("SELECT user_id, gang, name FROM players WHERE banned=1 ORDER BY last_seen DESC LIMIT 12")
    await show(cb, "🚫 <b>Bloklash</b>\n\nO'yinchining ID raqami, @username, ismi yoki to'da nomini yozing."
               + ("\n\n⛔ <b>Bloklanganlar:</b>\n" + "\n".join(f"{i}. {esc(p['gang'])} ({esc(p['name'])})" for i, p in enumerate(rows, 1)) if rows else ""),
               grid([(cut(f"{i}. {p['gang']}"), f"st_ban:{p['user_id']}") for i, p in enumerate(rows, 1)]) + [[("🛠 Admin panel", "adm")]])


async def ban_view(uid) -> tuple:
    p = await game.get_player(uid)
    if not p:
        return "O'yinchi topilmadi.", [[("⬅️ Orqaga", "st_ban")]]
    return (f"👤 <b>{esc(p['gang'])}</b> ({esc(p['name'])})\n🆔 <code>{uid}</code>" + (f"  @{esc(p['username'])}" if p["username"] else "")
            + f"\n🕒 Oxirgi faollik: {game.left(game.now() - p['last_seen'])} oldin\n\n" + ("⛔ <b>Bloklangan</b>" if p["banned"] else "✅ Bloklanmagan"),
            [[("✅ Blokdan chiqarish", f"st_ban:{uid}:0") if p["banned"] else ("🚫 Bloklash", f"st_ban:{uid}:1")], [("⬅️ Orqaga", "st_ban"), ("🛠 Admin panel", "adm")]])


@router.message(Can("ban"), Admin.staff_ban, F.text, ~F.text.startswith("/"))
async def msg_ban(msg: Message, state: FSMContext):
    rows = await lookup(msg.text)
    if len(rows) == 1:
        await state.clear()
        text, btn = await ban_view(rows[0]["user_id"])
        await msg.answer(text, reply_markup=kb(btn))
        return
    await msg.answer(found_text(rows), reply_markup=kb(grid([(cut(f"{i}. {p['gang']}"), f"st_ban:{p['user_id']}") for i, p in enumerate(rows, 1)]) + [[("🛠 Admin panel", "adm")]]))


@router.callback_query(Can("ban"), F.data.regexp(r"^st_ban:[0-9]{1,15}(:[01])?$"))
async def cb_ban_one(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, uid, act = (cb.data.split(":") + [""])[:3]
    uid, me = int(uid), cb.from_user.id
    p = await game.get_player(uid)
    if act and p:
        if uid in ADMIN_IDS or uid in staff.STAFF:
            await alert(cb, "Adminni bloklab bo'lmaydi.")
            return
        if await db.change("UPDATE players SET banned=? WHERE user_id=? AND banned!=?", int(act), uid, int(act)):
            done = "bloklandi" if act == "1" else "blokdan chiqarildi"
            await log(me, f"{p['gang']}: {done}")
            await staff.tell_owners(cb.bot, me, f"<b>{esc(p['gang'])}</b> {done}.", kb([[("👤 O'yinchi kartasi", f"ap:{uid}:view")]]))
    await show(cb, *await ban_view(uid))
