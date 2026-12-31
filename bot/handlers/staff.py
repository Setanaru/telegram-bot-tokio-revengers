"""👮 Yordamchi adminlar sahifalari: bosh admin ularni qo'shadi, ular esa faqat o'z vazifasining tugmalarini ko'radi."""
import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import acts, db, device, festival, game, staff
from ..chats import CHATS
from ..config import ADMIN_IDS
from ..data import PROMO_HELPER, PROMO_HELPER_DAY
from ..staff import ROLES, Can, IsHelper
from ..ui import BACK, Admin, alert, cut, grid, kb, show
from .admin import ADM_BACK, esc, find_player, log

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)
BTN = {"quiz": ("🧠 Quiz", "adm_quiz"), "promo": ("🎟 Promokod", "adm_promo"), "ban": ("🚫 Bloklash", "st_ban"), "inv": ("🚨 Bosqin", "adm_inv")}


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
    n = await db.val("SELECT COUNT(*) FROM staff_acts")
    url, older = await acts.app(cb.from_user.id) if n else ("", 0)
    await show(cb, "👮 <b>Yordamchi adminlar</b>\n\n" + ("\n".join(f"• <b>{esc(p['name'] if p else u)}</b> — {staff.names(u)}" for u, p in rows) or "Hozircha hech kim yo'q.")
               + "\n\n<b>Vazifalar</b>\n" + "\n".join(f"{n} — {t}" for n, t in ROLES.values())
               + "\n\nPul berish, to'lovlar, baza va qolgan hamma sozlama faqat sizda qoladi. Ular bosqin boshlasa, promokod ochsa yoki kimnidir bloklasa, sizga xabar keladi. Hamma ishlari 📱 hisobotda turadi, har birini o'sha yerda bekor qilasiz."
               + f"\n\n🎟 Yordamchining promokodi: ko'pi bilan {game.money(PROMO_HELPER[0])}, {game.food_str(PROMO_HELPER[1])}, {PROMO_HELPER[2]} kishi; 24 soatda {PROMO_HELPER_DAY} ta.",
               grid([(cut(f"👮 {p['name'] if p else u}"), f"adm_st:{u}") for u, p in rows]) + ([[(f"📱 Ishlari hisoboti ({n})", url)]] if n else []) + ([[("◀️ Eskiroq ishlar", f"adm_sa:0:{older}")]] if older else []) + [[("➕ Qo'shish", "adm_stadd"), ("🛠 Admin panel", "adm")]])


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
            + [[("📱 Qilgan ishlari", f"adm_sa:{uid}:0")]] + ([[("🗑 Yordamchilikdan olish", f"adm_st:{uid}:off")]] if have else []) + [[("⬅️ Yordamchilar", "adm_st"), ("🛠 Admin panel", "adm")]])


@router.callback_query(owner, F.data.regexp(r"^adm_st:[0-9]{1,15}(:(quiz|promo|ban|inv|off))?$"))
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


# ------------------------------------------------------------------ promokod (bosh admin va shu vazifadagi yordamchi)
async def promo_left(uid) -> int:
    return PROMO_HELPER_DAY - await db.val("SELECT COUNT(*) FROM promo WHERE by_uid=? AND created>?", uid, game.now() - 86400)


@router.callback_query(Can("promo"), F.data == "adm_promo")
async def cb_promo(cb: CallbackQuery, state: FSMContext):
    me = cb.from_user.id
    boss = me in ADMIN_IDS
    text = "🎟 <b>Yangi promokod</b>\n\nBitta xabarda yozing: <code>KOD yuan oziq necha_kishi</code>\nMasalan: <code>TOKYO2026 500 300 50</code>\n\n📢 Kod darrov kanalda tugma bilan e'lon qilinadi."
    if boss:
        text += "\n\n/promos — mavjud kodlar, /delpromo KOD — o'chirish"
    else:
        left = await promo_left(me)
        text += (f"\n\n<b>Chegara</b>\n💴 {game.money(PROMO_HELPER[0])} gacha\n🍙 {game.num(PROMO_HELPER[1])} gacha\n👥 {PROMO_HELPER[2]} kishigacha\n🎟 24 soatda {PROMO_HELPER_DAY} ta kod, hozir yana <b>{max(0, left)}</b> ta ocha olasiz")
        if left <= 0:
            await state.clear()
            await show(cb, text, [[("🛠 Admin panel", "adm")]])
            return
    await state.set_state(Admin.promo)
    await show(cb, text, [[("❌ Bekor qilish", "adm")]])


@router.message(Can("promo"), Admin.promo, F.text, ~F.text.startswith("/"))
async def msg_promo(msg: Message, state: FSMContext):
    me = msg.from_user.id
    m = re.fullmatch(r"([A-Za-z0-9_-]{3,20})\s+([0-9]{1,6})\s+([0-9]{1,6})\s+([0-9]{1,5})", msg.text.strip())
    if not m:
        await msg.answer("❗ Format: <code>KOD yuan oziq necha_kishi</code>\nKod 3–20 belgi: lotin harfi, raqam, - yoki _", reply_markup=ADM_BACK)
        return
    code, yuan, food, men = m[1].upper(), int(m[2]), int(m[3]), int(m[4])
    if not men or not yuan + food:
        await msg.answer("❗ Mukofot ham, kishilar soni ham 0 dan katta bo'lsin.", reply_markup=ADM_BACK)
        return
    if me not in ADMIN_IDS:
        if yuan > PROMO_HELPER[0] or food > PROMO_HELPER[1] or men > PROMO_HELPER[2]:
            await msg.answer(f"❗ Sizga ruxsat: {game.money(PROMO_HELPER[0])}, {game.food_str(PROMO_HELPER[1])} va {PROMO_HELPER[2]} kishigacha. Kattarog'ini bosh admin ochadi.\n\nQaytadan yozing:", reply_markup=ADM_BACK)
            return
        if await promo_left(me) <= 0:
            await state.clear()
            await msg.answer(f"❗ 24 soatda {PROMO_HELPER_DAY} ta kod ochish mumkin, chegara tugadi.", reply_markup=ADM_BACK)
            return
    if not await db.change("INSERT OR IGNORE INTO promo(code, yuan, food, uses_left, created, by_uid) VALUES(?,?,?,?,?,?)", code, yuan, food, men, game.now(), me):
        await msg.answer("❗ Bu kod allaqachon bor. Boshqasini yozing:", reply_markup=ADM_BACK)
        return
    await state.clear()
    await log(me, f"Promokod {code}: {yuan} ¥, {food} oziq, {men} kishi")
    ch = CHATS["channel"]["id"]
    if ch:
        await game.notify(msg.bot, ch, f"🎟 <b>YANGI PROMOKOD!</b>\n\n<code>{code}</code>\n\n🎁 {game.money(yuan)} va {food} 🍙\n👥 Birinchi {men} kishiga!\n\nPastdagi tugmani bosing — bonus avtomatik beriladi 👇",
                          kb([[("🎁 Bonusni olish", await festival.link(msg.bot, "promo_" + code))]]))
    await acts.did(msg.bot, me, "promo", code, code, f"🎟 promokod ochdi: <code>{code}</code> — {game.money(yuan)}, {game.food_str(food)}, {men} kishiga.")
    await msg.answer(f"✅ Promokod tayyor: <code>{code}</code>\n" + ("📢 Kanalga tugma bilan e'lon qilindi." if ch else "⚠️ Kanal ulanmagan, e'lon chiqmadi" + (" (🛠 Admin panel → 📢 Obuna)." if me in ADMIN_IDS else "."))
                     + f"\nQo'lda: /promo {code}", reply_markup=ADM_BACK)


@router.callback_query(owner, F.data.regexp(r"^adm_sd:[0-9]{1,9}$"))
async def cb_undo(cb: CallbackQuery):
    """Bosh adminga borgan xabardagi «Bekor qilish»."""
    text, rows = await acts.undo(cb.bot, cb.from_user.id, int(cb.data[7:]))
    await alert(cb, re.sub(r"<[^>]+>", "", text)[:190])


@router.callback_query(owner, F.data.regexp(r"^adm_sa:[0-9]{1,15}:[0-9]{1,9}$"))
async def cb_acts(cb: CallbackQuery):
    """Hisobotning eskiroq qismi yoki bitta yordamchiniki."""
    uid, before = map(int, cb.data.split(":")[1:])
    n = await db.val("SELECT COUNT(*) FROM staff_acts WHERE ?=0 OR uid=?", uid, uid)
    p = await game.get_player(uid) if uid else None
    url, older = await acts.app(cb.from_user.id, uid, before)
    kinds = await db.all("SELECT kind, COUNT(*) n FROM staff_acts WHERE ?=0 OR uid=? GROUP BY kind ORDER BY n DESC", uid, uid)
    await show(cb, f"📱 <b>{esc(p['name'] if p else uid) if uid else 'Hamma yordamchilar'}</b> — {n} ta ish\n\n" + ("\n".join(f"{' '.join(acts.KINDS[r['kind']])}: {r['n']} ta" for r in kinds) or "Hali hech narsa qilinmagan.")
               + f"\n\n{'Eskiroq ishlar' if before else 'Oxirgi ishlar'} ilovada ochiladi, har birini o'sha yerda bekor qilsa bo'ladi. Ishlar {acts.KEEP // 86400} kun saqlanadi.",
               ([[("📱 Ochish", url)]] if n else []) + ([[("◀️ Eskirog'i", f"adm_sa:{uid}:{older}")]] if older else []) + ([[("⏫ Eng yangisi", f"adm_sa:{uid}:0")]] if before else [])
               + [[("⬅️ Yordamchi", f"adm_st:{uid}") if uid else ("⬅️ Yordamchilar", "adm_st"), ("🛠 Admin panel", "adm")]])


# ------------------------------------------------------------------ bloklovchi
@router.callback_query(Can("ban"), F.data == "st_ban")
async def cb_ban(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.staff_ban)
    rows = await db.all("SELECT user_id, gang, name FROM players WHERE banned=1 ORDER BY last_seen DESC LIMIT 12")
    twins = len(await device.groups(viewer=cb.from_user.id))
    await show(cb, "🚫 <b>Bloklash</b>\n\nO'yinchining ID raqami, @username, ismi yoki to'da nomini yozing."
               + ("\n\n⛔ <b>Bloklanganlar:</b>\n" + "\n".join(f"{i}. {esc(p['gang'])} ({esc(p['name'])})" for i, p in enumerate(rows, 1)) if rows else ""),
               grid([(cut(f"{i}. {p['gang']}"), f"st_ban:{p['user_id']}") for i, p in enumerate(rows, 1)]) + [[(f"🕵️ Bir qurilmadagilar ({twins})", "adm_gw:tw")], [("🛠 Admin panel", "adm")]])


async def ban_view(uid, me) -> tuple:
    p = await device.facts(uid)
    if not p:
        return "O'yinchi topilmadi.", [[("⬅️ Orqaga", "st_ban")]]
    # to'liq holati faqat 2-akkauntlikda gumon qilinganda ko'rinadi: yordamchi raqiblarini kuzatib o'tirmasin
    twins = [g for g in await device.groups(viewer=me) + await device.groups(True, me) if uid in g[2]]
    info = device.profile(p) if twins else (f"<b>{esc(p['gang'])}</b> ({esc(p['name'])})\n🆔 <code>{uid}</code>" + (f"  @{esc(p['username'])}" if p["username"] else "")
                                           + f"\n🕒 Oxirgi faollik: {game.left(game.now() - p['last_seen'])} oldin")
    return (f"👤 {info}\n\n" + ("⛔ <b>Bloklangan</b>" if p["banned"] else "✅ Bloklanmagan"),
            [[("✅ Blokdan chiqarish", f"st_ban:{uid}:0") if p["banned"] else ("🚫 Bloklash", f"st_ban:{uid}:1")]]
            + [[(f"🔍 Shu qurilmadagi {len(g[2])} ta akkaunt", f"adm_gw:k:{device.key(g)}")] for g in twins[:3]]
            + [[("🕵️ Qurilmalar", "adm_gw:tw"), ("⬅️ Orqaga", "st_ban"), ("🛠 Admin panel", "adm")]])


@router.message(Can("ban"), Admin.staff_ban, F.text, ~F.text.startswith("/"))
async def msg_ban(msg: Message, state: FSMContext):
    rows = await lookup(msg.text)
    if len(rows) == 1:
        await state.clear()
        text, btn = await ban_view(rows[0]["user_id"], msg.from_user.id)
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
            await acts.did(cb.bot, me, "ban" if act == "1" else "free", p["gang"], uid, f"<b>{esc(p['gang'])}</b> {done}.", [[("👤 O'yinchi kartasi", f"ap:{uid}:view")]])
    await show(cb, *await ban_view(uid, me))
