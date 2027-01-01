"""👮 Yordamchi adminlar sahifalari: bosh admin ularni qo'shadi va har biriga vazifa beradi, ular esa faqat o'z vazifasining tugmalarini ko'radi."""
import re

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import acts, db, game, staff, sure
from ..acts import log
from ..config import ADMIN_IDS
from ..data import GIFT_HELPER, PROMO_HELPER, PROMO_HELPER_DAY
from ..staff import ASKS, GROUPS, ROLES, SELF, SETS, IsHelper
from ..ui import BACK, Admin, alert, cut, grid, kb, show
from .admin import war_buttons, war_line
from .people import found_text, lookup

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)
esc = game.esc
ADM = ("🛠 Admin panel", "adm")
ICON = {0: "▫️", SELF: "✅", ASKS: "🙋"}
TOLD = 600                          # vazifalari o'zgargani haqida xabar shuncha soniyada ko'pi bilan bir marta boradi
_told: dict[int, int] = {}
of = lambda g: [r for r, x in ROLES.items() if x.group == g]


# ------------------------------------------------------------------ bosh admin: yordamchilar
@router.callback_query(owner, F.data == "adm_st")
async def cb_staff(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    rows = [(u, await game.get_player(u)) for u in staff.STAFF]
    n = await db.val("SELECT COUNT(*) FROM staff_acts")
    url, older = await acts.app(cb.from_user.id) if n else ("", 0)
    await show(cb, "👮 <b>Yordamchi adminlar</b>\n\n" + ("\n".join(f"• <b>{esc(p['name'] if p else u)}</b> — {staff.names(u)}" for u, p in rows) or "Hozircha hech kim yo'q.")
               + "\n\n<b>Qanday ishlaydi</b>\nOdamni tanlab, kerakli vazifalarni yoqasiz. U /admin sahifasida faqat shu tugmalarni ko'radi.\n"
                 "✅ — o'zi bajaradi, sizga xabar keladi\n🙋 — bajarishdan oldin sizdan ruxsat so'raydi\n\n"
                 "Hamma ishlari 📱 hisobotda turadi, har birini o'sha yerda bekor qilasiz. Baza, mavsum, Kisaki, qoidalar, sozlama va yordamchilar faqat sizda qoladi.",
               grid([(cut(f"👮 {p['name'] if p else u}"), f"adm_st:{u}") for u, p in rows]) + ([[(f"📱 Ishlari hisoboti ({n})", url)]] if n else []) + ([[("◀️ Eskiroq ishlar", f"adm_sa:0:{older}")]] if older else []) + [[("➕ Qo'shish", "adm_stadd"), ADM]])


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


async def who(uid) -> str:
    p = await game.get_player(uid)
    return f"👮 <b>{esc(p['name'] if p else uid)}</b>" + (f" ({esc(p['gang'])})" if p else "")


async def staff_view(uid) -> tuple:
    have = staff.STAFF.get(uid, {})
    mine = [f"<b>{t}</b>: " + ", ".join(f"{ICON[have[r]]} {ROLES[r].name.split(' ', 1)[1]}" for r in of(g) if r in have) for g, t in GROUPS.items() if any(r in have for r in of(g))]
    return (await who(uid) + "\n\n" + ("\n".join(mine) or "Hali vazifasi yo'q.") + "\n\n👇 Bo'limni tanlab, vazifalarni bittadan yoqing yoki tayyor to'plamni bering.",
            grid([(f"{t} {sum(r in have for r in of(g))}/{len(of(g))}", f"adm_st:{uid}:{g}") for g, t in GROUPS.items()], 2)
            + [[(f"➕ {t}", f"adm_st:{uid}:+{k}") for k, (t, _) in list(SETS.items())[i:i + 2]] for i in range(0, len(SETS), 2)]
            + ([[("🙋 Hammasi ruxsat bilan", f"adm_st:{uid}:ask"), ("✅ Hammasini o'zi", f"adm_st:{uid}:self")]] if have else [])
            + [[("📱 Qilgan ishlari", f"adm_sa:{uid}:0")] + [("🗑 Olib tashlash", f"adm_st:{uid}:off")] * bool(have)] + [[("⬅️ Yordamchilar", "adm_st"), ADM]])


async def group_view(uid, g) -> tuple:
    have = staff.STAFF.get(uid, {})
    limits = {"promo": f" Ko'pi bilan {game.money(PROMO_HELPER[0])}, {game.food_str(PROMO_HELPER[1])}, {PROMO_HELPER[2]} kishi; 24 soatda {PROMO_HELPER_DAY} ta.",
              "gift": f" 24 soatda ko'pi bilan {game.money(GIFT_HELPER[0])}, {game.food_str(GIFT_HELPER[1])}, {GIFT_HELPER[2]} odam."}
    return (await who(uid) + f"\n\n<b>{GROUPS[g]}</b>\n\n" + "\n".join(f"{ICON[have.get(r, 0)]} <b>{ROLES[r].name}</b> — {ROLES[r].about}.{limits.get(r, '')}" for r in of(g))
            + "\n\n✅ o'zi bajaradi · 🙋 avval sizdan ruxsat so'raydi · ▫️ berilmagan\nBosgan sayin almashadi.",
            grid([(f"{ICON[have.get(r, 0)]} {ROLES[r].name}", f"adm_st:{uid}:{r}") for r in of(g)], 2) + [[("⬅️ Hamma vazifalari", f"adm_st:{uid}"), ADM]])


def cycle(role, was) -> int:
    """Navbatdagi holat: yo'q → o'zi → ruxsat bilan → yo'q. Hech narsani o'zgartirmaydigan vazifaga ruxsat so'rash kerak emas."""
    return {0: SELF, SELF: 0 if role in staff.PLAIN else ASKS, ASKS: 0}[was]


@router.callback_query(owner, F.data.regexp(r"^adm_st:[0-9]{1,15}(:[+\w]{1,6})?$"))
async def cb_staff_one(cb: CallbackQuery, state: FSMContext):
    """adm_st:<kim>[:<bo'lim> | :<vazifa> | :+<to'plam> | :ask | :self | :off]"""
    await state.clear()
    _, uid, act = (cb.data.split(":") + [""])[:3]
    uid = int(uid)
    p, was = await game.get_player(uid), dict(staff.STAFF.get(uid, {}))
    if act and act not in GROUPS and (uid in ADMIN_IDS or not was and (not p or p["banned"])):
        await alert(cb, "Bu odamni yordamchi qilib bo'lmaydi: u bosh admin, bloklangan yoki ro'yxatdan o'tmagan.")
        return
    new = dict(was)
    if act in ROLES:
        new[act] = cycle(act, was.get(act, 0))
    elif act[:1] == "+" and act[1:] in SETS:
        new = dict.fromkeys(SETS[act[1:]][1], SELF) | was
    elif act in ("ask", "self"):
        new = {r: ASKS if act == "ask" and r not in staff.PLAIN else SELF for r in was}
    elif act == "off":
        new = {}
    new = {r: m for r, m in new.items() if m}
    if new != was:
        await staff.put(uid, new)
        await log(cb.from_user.id, f"Yordamchi {p['gang'] if p else uid}: {staff.names(uid) or 'olib tashlandi'}")
        if not new:
            _told.pop(uid, None)
            await game.notify(cb.bot, uid, "👮 Siz endi yordamchi admin emassiz.")
        elif not was or _told.get(uid, 0) < game.now() - TOLD and set(new) - set(was):
            _told[uid] = game.now()
            await game.notify(cb.bot, uid, "👮 <b>Siz yordamchi adminsiz!</b>\nVazifalaringiz va tugmalari /admin sahifasida." if not was else "👮 Vazifalaringiz yangilandi. Hammasi /admin sahifasida.", kb([[ADM]]))
    if act == "off":
        await cb_staff(cb, state)
        return
    await show(cb, *await (group_view(uid, act if act in GROUPS else ROLES[act].group) if act in GROUPS or act in ROLES else staff_view(uid)))


@router.callback_query(owner, F.data.regexp(r"^adm_ok:\d{1,12}:[01]$"))
async def cb_answer(cb: CallbackQuery):
    """Yordamchi ruxsat so'ragan edi."""
    _, n, yes = cb.data.split(":")
    await show(cb, await sure.answer(cb.bot, int(n), yes == "1"), [[("👮 Yordamchilar", "adm_st"), ADM]])


# ------------------------------------------------------------------ yordamchining o'z paneli
async def helper_panel(uid) -> tuple:
    have, page = staff.STAFF.get(uid, {}), {}
    text = ["👮 <b>Yordamchi admin paneli</b>"]
    for g, title in GROUPS.items():
        if some := [r for r in of(g) if r in have]:
            text.append(f"\n<b>{title}</b>\n" + "\n".join(f"{ROLES[r].name} — {ROLES[r].about}" + (" 🙋" if have[r] == ASKS else "") for r in some))
            for r in some:
                page.setdefault(ROLES[r].page, {"adm_find": "🔎 O'yinchi", "adm_sched": "🗓 Urush jadvali"}.get(ROLES[r].page, ROLES[r].name))
    if ASKS in have.values():
        text.append("\n🙋 — bu ishni bosh admin ruxsat bergandan keyin bot o'zi bajaradi")
    rows = [(t, d) for d, t in page.items()]
    if "view" in have:
        rows.append(("👥 O'yinchilar", "adm_list:0"))
    if "mod" in have:
        rows.append(("🤝 Ittifoqlar", "adm_al"))
    top = []
    if "war" in have:
        on = await game.war_enabled()
        text.insert(1, "\n" + await war_line(on))
        top = [war_buttons(on)]
    return "\n".join(text), top + grid(rows) + [[BACK]]


@router.message(IsHelper(), Command("admin"), F.chat.type == "private")
async def cmd_helper(msg: Message, state: FSMContext):
    await state.clear()
    text, rows = await helper_panel(msg.from_user.id)
    await msg.answer(text, reply_markup=kb(rows))


@router.callback_query(IsHelper(), F.data == "adm")
async def cb_helper(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(cb, *await helper_panel(cb.from_user.id))


# ------------------------------------------------------------------ hisobot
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
               + [[("⬅️ Yordamchi", f"adm_st:{uid}") if uid else ("⬅️ Yordamchilar", "adm_st"), ADM]])
