"""⛔ Bloklash sahifalari: bloklanganlar ro'yxati, bitta o'yinchi, sabab va muddat tanlash. Bosh admin va «Bloklash» vazifasidagi yordamchi uchun."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import bans, db, device, game, staff
from ..acts import log
from ..config import ADMIN_IDS
from ..ui import Admin, alert, cut, grid, kb, show
from .people import found_text, lookup

router = Router()
router.message.filter(staff.Can("ban"))
router.callback_query.filter(staff.Can("ban"))
esc = game.esc
ADM = ("🛠 Admin panel", "adm")
PER = 10
_why: dict[tuple, str] = {}         # (admin, o'yinchi) -> o'zi yozgan sabab, tasdiqlash tugmasi bosilguncha


async def count() -> int:
    return await db.val("SELECT COUNT(*) FROM players WHERE banned=1")


# ------------------------------------------------------------------ bosh sahifa va ro'yxat
@router.callback_query(F.data == "st_ban")
async def cb_home(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Admin.staff_ban)
    n, twins = await count(), len(await device.groups(viewer=cb.from_user.id))
    await show(cb, "🚫 <b>Bloklash</b>\n\nKimni bloklash yoki blokdan chiqarish kerak? ID raqami, @username, ismi yoki to'da nomini yozing.\n\n"
                   f"⛔ Hozir bloklangan: <b>{n}</b> kishi\n🕵️ Bir telefondan kirgan akkauntlar: <b>{twins}</b> ta telefon",
               [[(f"⛔ Bloklanganlar ({n})", "adm_bl:0")], [(f"🕵️ Bir qurilmadagilar ({twins})", "adm_gw:tw")], [ADM]])


@router.callback_query(F.data.regexp(r"^adm_bl(:\d{1,4}(:\w{1,8})?)?$"))
async def cb_list(cb: CallbackQuery, state: FSMContext):
    """adm_bl:<bet>[:<sababi>]"""
    await state.clear()
    _, page, only = (cb.data.split(":") + ["0", ""])[:3] if ":" in cb.data else ("", "0", "")
    kinds = {r["ban_why"]: r["n"] for r in await db.all("SELECT ban_why, COUNT(*) n FROM players WHERE banned=1 GROUP BY ban_why")}
    only = only if only in bans.WHY and only in kinds else ""
    all_ = kinds[only] if only else sum(kinds.values())
    page = max(0, min(int(page), (all_ - 1) // PER))
    rows = await db.all("SELECT * FROM players WHERE banned=1 AND (?='' OR ban_why=?) ORDER BY ban_at DESC, last_seen DESC LIMIT ? OFFSET ?", only, only, PER, page * PER)
    some = list(enumerate(rows, page * PER + 1))
    text = f"⛔ <b>Bloklanganlar</b>: {all_} ta" + (f" — {bans.WHY[only][0]}" if only else "") + "\n\n"
    text += "\n".join([f"{i}. <b>{esc(p['gang'])}</b> ({esc(p['name'])})" + (f" @{esc(p['username'])}" if p["username"] else "") + f"\n    {await bans.about(p)}" for i, p in some]) or "Hozir hech kim bloklanmagan ✅"
    if some:
        text += "\n\n👇 Blokdan chiqarish, sababi yoki muddatini o'zgartirish uchun tanlang."
    nav = ([("◀️", f"adm_bl:{page - 1}:{only or 'all'}")] if page else []) + ([("▶️", f"adm_bl:{page + 1}:{only or 'all'}")] if (page + 1) * PER < all_ else [])
    by = [(f"{'• ' if k == only else ''}{bans.WHY[k][0]} ({n})", "adm_bl:0" if k == only else f"adm_bl:0:{k}") for k, n in kinds.items() if k in bans.WHY] if len(kinds) > 1 else []
    await show(cb, text, grid([(cut(f"{i}. {p['gang']}"), f"st_ban:{p['user_id']}") for i, p in some]) + [nav] + grid(by, 2) + [[("🔎 Qidirish", "st_ban"), ADM]])


# ------------------------------------------------------------------ bitta o'yinchi
async def view(uid, me) -> tuple:
    p = await device.facts(uid)
    if not p:
        return "O'yinchi topilmadi.", [[("⬅️ Bloklash", "st_ban")]]
    # to'liq holati faqat 2-akkauntlikda gumon qilinganda ko'rinadi: yordamchi raqiblarini kuzatib o'tirmasin
    twins = [g for g in await device.groups(viewer=me) + await device.groups(True, me) if uid in g[2]]
    info = device.profile(p) if twins or me in ADMIN_IDS else (f"<b>{esc(p['gang'])}</b> ({esc(p['name'])})\n🆔 <code>{uid}</code>" + (f"  @{esc(p['username'])}" if p["username"] else "")
                                                               + f"\n🕒 Oxirgi faollik: {game.left(game.now() - p['last_seen'])} oldin")
    row = [("✅ Blokdan chiqarish", f"st_ban:{uid}:0"), ("✏️ Sabab, muddat", f"adm_bn:{uid}")] if p["banned"] else [("🚫 Bloklash", f"adm_bn:{uid}")]
    return (f"👤 {info}\n\n" + (await bans.line(p) if p["banned"] else "✅ Bloklanmagan" + (f"\n<i>Avval bloklangan: {await bans.about(p)}</i>" if p["ban_at"] else "")),
            [row] + [[(f"🔍 Shu qurilmadagi {len(g[2])} ta akkaunt", f"adm_gw:k:{device.key(g)}")] for g in twins[:3]]
            + [[("👤 Kartasi", f"ap:{uid}:view"), ("⛔ Ro'yxat", "adm_bl:0")], [("⬅️ Bloklash", "st_ban"), ADM]])


@router.message(Admin.staff_ban, F.text, ~F.text.startswith("/"))
async def msg_search(msg: Message, state: FSMContext):
    rows = await lookup(msg.text)
    if len(rows) == 1:
        await state.clear()
        text, btn = await view(rows[0]["user_id"], msg.from_user.id)
        await msg.answer(text, reply_markup=kb(btn))
        return
    await msg.answer(found_text(rows), reply_markup=kb(grid([(cut(f"{i}. {p['gang']}"), f"st_ban:{p['user_id']}") for i, p in enumerate(rows, 1)]) + [[ADM]]))


@router.callback_query(F.data.regexp(r"^st_ban:[0-9]{1,15}(:[01])?$"))
async def cb_one(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, uid, act = (cb.data.split(":") + [""])[:3]
    uid, me = int(uid), cb.from_user.id
    p = await game.get_player(uid)
    if act == "1" and p and not p["banned"]:        # eski xabarlardagi tugma
        await chooser(cb, state, p)
        return
    if act == "0" and p and await bans.free(cb.bot, uid):
        await log(me, f"{p['gang']}: blokdan chiqarildi", "free", uid, p["gang"], [[("👤 O'yinchi kartasi", f"ap:{uid}:view")]])
        await alert(cb, f"✅ {p['gang'][:60]} blokdan chiqarildi, unga xabar ketdi.")
    await show(cb, *await view(uid, me))


# ------------------------------------------------------------------ sabab va muddat
async def chooser(cb, state, p, days=None):
    uid = p["user_id"]
    if uid in ADMIN_IDS or uid in staff.STAFF and cb.from_user.id not in ADMIN_IDS:
        await alert(cb, "Adminni bloklab bo'lmaydi.")
        return
    if days is None:
        days = 0
    await state.set_state(Admin.ban_why)
    await state.update_data(uid=uid, days=days)
    name = lambda n: f"{n} kun" if n else "Doimiy"
    await show(cb, f"🚫 <b>{esc(p['gang'])}</b> ({esc(p['name'])})\n\n" + (f"{await bans.line(p)}\n\n" if p["banned"] else "") + f"⏳ Muddati: <b>{name(days).lower()}</b>\n\n"
                   "Sababini tanlang yoki o'zingiz yozing. Sababi tanlangan zahoti bloklanadi.\n\n"
                   f"ℹ️ O'yinchiga muddati va sababi aytiladi. «{bans.WHY['twin'][0]}» tanlansa, sababi aytilmaydi.",
               [[(("• " if n == days else "") + name(n), f"adm_bn:{uid}:{n}") for n in bans.DAYS[i:i + 3]] for i in (0, 3)]
               + grid([(t, f"adm_bn:{uid}:{days}:{k}") for k, (t, _) in bans.WHY.items()] + [("▫️ Sababsiz", f"adm_bn:{uid}:{days}:none")], 2) + [[("❌ Bekor qilish", f"st_ban:{uid}")]])


@router.callback_query(F.data.regexp(r"^adm_bn:[0-9]{1,15}(:\d{1,2}(:\w{1,8})?)?$"))
async def cb_choose(cb: CallbackQuery, state: FSMContext):
    """adm_bn:<kim>[:<kun>[:<sabab>]] — sabab tanlansa, bloklaydi (own — o'zi yozgani)."""
    _, uid, days, why = (cb.data.split(":") + ["", ""])[:4]
    uid, me, days = int(uid), cb.from_user.id, int(days) if days and int(days) in bans.DAYS else 0
    p = await game.get_player(uid)
    if not p:
        await alert(cb, "O'yinchi topilmadi.")
        return
    if why == "own" and (me, uid) not in _why:
        await alert(cb, "Sababni qaytadan yozing.")
        why = ""
    if not why or why not in bans.WHY and why not in ("own", "none") or uid in ADMIN_IDS or uid in staff.STAFF and me not in ADMIN_IDS:
        await chooser(cb, state, p, days)
        return
    await state.clear()
    reason = _why.pop((me, uid)) if why == "own" else "" if why == "none" else why
    new = await bans.ban(cb.bot, uid, me, reason, days)
    what = ", ".join(filter(None, [bans.WHY[reason][0].split(" ", 1)[1] if reason in bans.WHY else reason, f"{days} kun" if days else "doimiy"]))
    if new:
        await log(me, f"{p['gang']}: bloklandi ({what})", "ban", uid, p["gang"], [[("👤 O'yinchi kartasi", f"ap:{uid}:view")]])
    else:
        await log(me, f"{p['gang']}: blok sababi va muddati o'zgardi ({what})")
    await alert(cb, f"🚫 {p['gang'][:60]} bloklandi." if new else "✅ Saqlandi.")
    await show(cb, *await view(uid, me))


@router.message(Admin.ban_why, F.text, ~F.text.startswith("/"))
async def msg_why(msg: Message, state: FSMContext):
    data, me = await state.get_data(), msg.from_user.id
    p = await game.get_player(data.get("uid", 0))
    text = " ".join(msg.text.split())
    if not p:
        await state.clear()
        return
    if len(text) > bans.WHY_MAX:
        await msg.answer(f"❗ {bans.WHY_MAX} belgidan oshmasin. Qisqaroq yozing:", reply_markup=kb([[("❌ Bekor qilish", f"st_ban:{p['user_id']}")]]))
        return
    _why[me, p["user_id"]] = text
    days = data.get("days", 0)
    await msg.answer(f"🚫 <b>{esc(p['gang'])}</b> bloklansinmi?\n\n📝 Sababi: {esc(text)}\n⏳ Muddati: {f'{days} kun' if days else 'doimiy'}\n\nSababi o'yinchiga ham yoziladi.",
                     reply_markup=kb([[("🚫 Bloklash", f"adm_bn:{p['user_id']}:{days}:own"), ("❌ Bekor qilish", f"st_ban:{p['user_id']}")]]))
