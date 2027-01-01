"""👤 Admin: o'yinchilarni topish, ro'yxati, takliflari va kartasi. Pul, odam, pack va ko'cha berish, VIP, pasaytirish, nolga qaytarish — hammasi kartadan."""
import html
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import bank, bans, db, demote, game, girls, heroes, progress, staff
from ..acts import log
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import Admin, alert, cut, grid, kb, show

router = Router()
router.message.filter(staff.Allowed())
router.callback_query.filter(staff.Allowed())
esc = lambda s: html.escape(str(s), quote=False)
ADM = ("🛠 Admin panel", "adm")
ADM_BACK = kb([[ADM]])
NAMES = {"yuan": "¥", "food": "🍙 oziq"}
COL = {"y": "yuan", "f": "food"}
UNIT_STEPS = (1, 10, 50)
MONEY_STEPS, HELPER_STEPS = (500, 2000, 10000), (100, 500, 1000)      # bosh admin va yordamchi beradigan miqdorlar


# ------------------------------------------------------------------ qidirish
async def find_player(s: str):
    """ID yoki to'da nomi bo'yicha aniq bitta o'yinchi."""
    s = s.strip()
    if re.fullmatch(r"-?[0-9]{1,15}", s):
        p = await game.get_player(int(s))
        if p:
            return p
    return await game.get_player_by_gang(s)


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


# qaysi tugmadan qidirilgani: topilgach kartaning shu sahifasi ochiladi. Nomdan keyin miqdor yoki pack yozilsa, darrov beriladi
ASK = {"adm_find": ("view", "🔎 O'yinchi ID raqami, @username, ismi yoki to'da nomini (bir qismini) yozing:"),
       "adm_give": ("money", "💴 <b>Kimga pul beriladi?</b>\n\nTo'da nomi, ID yoki @username yozing, miqdorini keyin tanlaysiz.\n\nBirdaniga ham bo'ladi: <code>Shamol 5000</code>"),
       "adm_vip": ("pk", "💎 <b>Kimga pack beriladi?</b> (to'lovsiz sovg'a)\n\nTo'da nomi, ID yoki @username yozing, packni keyin tanlaysiz.\n\n"
                         f"Birdaniga ham bo'ladi: <code>Shamol oltin</code>\nPacklar: {', '.join(VIP_PACKS)}")}


@router.callback_query(F.data.in_(ASK.keys()))
async def cb_find(cb: CallbackQuery, state: FSMContext):
    to, text = ASK[cb.data]
    await state.set_state(Admin.find)
    await state.update_data(to=to)
    await show(cb, text, [[("❌ Bekor qilish", "adm")]])


@router.message(Admin.find, F.text, ~F.text.startswith("/"))
async def msg_find(msg: Message, state: FSMContext):
    me, to = msg.from_user.id, (await state.get_data()).get("to", "view")
    who, _, arg = msg.text.strip().rpartition(" ")
    if me in ADMIN_IDS and who and (re.fullmatch(r"-?[0-9]{1,9}", arg) if to == "money" else to == "pk" and arg.lower() in VIP_PACKS) and (p := await find_player(who)):
        if to == "money":
            await state.clear()
            await give(msg.bot, me, p, "yuan", int(arg))
            await msg.answer(f"✅ {esc(p['gang'])} to'dasiga {game.money(int(arg))} berildi.", reply_markup=ADM_BACK)
        else:
            bad = await give_pack(msg.bot, me, p, arg.lower())
            if not bad:         # bo'lmasa, qadam ochiq qoladi: boshqa pack yozsa bo'ladi
                await state.clear()
            await msg.answer(f"❗ {bad}" if bad else f"✅ {esc(p['gang'])} to'dasiga {VIP_PACKS[arg.lower()]['title']} berildi.", reply_markup=ADM_BACK)
        return
    rows = await lookup(msg.text)
    if len(rows) == 1:
        await state.clear()
        text, btn = await page(rows[0], to, me)
        await msg.answer(text, reply_markup=kb(btn))
        return
    await msg.answer(found_text(rows), reply_markup=kb(grid([(cut(f"{i}. {p['gang']}"), f"ap:{p['user_id']}:{to}") for i, p in enumerate(rows, 1)]) + [[ADM]]))


async def page(p, to, me) -> tuple:
    return await money_view(p, me) if to == "money" else await pack_view(p) if to == "pk" else await card(p["user_id"], me)


# ------------------------------------------------------------------ ro'yxat
PAID = "(SELECT COALESCE(SUM(price), 0) FROM orders o WHERE o.user_id=players.user_id AND o.status='approved')"
SORTS = {"s": ("🕒 Faol", "last_seen", lambda r: f"{game.left(game.now() - r['last_seen'])} oldin"), "n": ("🆕 Yangi", "created", lambda r: f"{progress.local(r['created'] or 0):%d.%m.%Y} da qo'shilgan"),
         "x": ("✨ Obro'", "xp", lambda r: f"{progress.level_of(r['xp'])}-daraja, {game.num(r['xp'])} obro'"), "y": ("💴 Pul", "yuan+safe", lambda r: game.money(r["v"])),
         "p": ("💎 To'lagan", PAID, lambda r: f"{game.num(r['v'])} so'm")}


@router.callback_query(F.data.regexp(r"^adm_list:\d{1,6}(:[snxyp])?$"))
async def cb_list(cb: CallbackQuery):
    _, n, by = (cb.data.split(":") + ["s"])[:3]
    boss, n = cb.from_user.id in ADMIN_IDS, int(n)
    by = by if boss or by != "p" else "s"           # to'lovlar faqat bosh adminga ko'rinadi
    title, col, about = SORTS[by]
    rows = await db.all(f"SELECT user_id, name, gang, last_seen, created, xp, banned, {col} v FROM players ORDER BY v DESC, user_id LIMIT 11 OFFSET ?", n * 10)
    some = list(enumerate(rows[:10], n * 10 + 1))
    nav = ([("◀️", f"adm_list:{n - 1}:{by}")] if n else []) + ([("▶️", f"adm_list:{n + 1}:{by}")] if len(rows) > 10 else [])
    await show(cb, f"👥 <b>O'yinchilar</b> — {title.split(' ', 1)[1].lower()} bo'yicha, {n + 1}-bet\n\n"
               + "\n".join(f"{i}. {'⛔ ' if r['banned'] else ''}{esc(r['gang'])} ({esc(r['name'])}) — {about(r)}" for i, r in some),
               [[(("• " if k == by else "") + t, f"adm_list:0:{k}") for k, (t, *_) in SORTS.items() if k != by and (boss or k != "p")][i:i + 2] for i in (0, 2)]
               + grid([(cut(f"{i}. {r['gang']}"), f"ap:{r['user_id']}:view") for i, r in some]) + [nav, [("🔎 Qidirish", "adm_find"), ADM]])


REF_SQL = ("SELECT r.inviter, i.name, i.gang, COUNT(*) link, COUNT(p.user_id) joined, SUM(r.rewarded) paid, COALESCE(SUM(p.banned=0 AND p.last_seen>=?),0) live "
           "FROM referrals r LEFT JOIN players p ON p.user_id=r.user_id LEFT JOIN players i ON i.user_id=r.inviter ")


@router.callback_query(F.data.regexp(r"^adm_ref:\d{1,6}$"))
async def cb_refs(cb: CallbackQuery):
    """Kim nechta do'st taklif qilgani."""
    since, all_ = game.now() - REF_ACTIVE_DAYS * 86400, await db.val("SELECT COUNT(DISTINCT inviter) FROM referrals") or 0
    n = min(int(cb.data[8:]), max(0, (all_ - 1) // 10))
    t = await db.one(REF_SQL, since)
    rows = await db.all(REF_SQL + "GROUP BY r.inviter ORDER BY joined DESC, link DESC, r.inviter LIMIT 10 OFFSET ?", since, n * 10)
    some = list(enumerate(rows, n * 10 + 1))
    text = "📨 <b>TAKLIFLAR</b>\n\n"
    if not some:
        text += "Hali hech kim do'st taklif qilmagan."
    else:
        text += (f"Taklif qilganlar: <b>{all_}</b>\n👥 Ro'yxatdan o'tgan do'stlar: <b>{t['joined']}</b>\n🟢 Faol: <b>{t['live']}</b> · 💤 Nofaol: <b>{t['joined'] - t['live']}</b>\n"
                 f"🔗 Kirib, ro'yxatdan o'tmagan: {t['link'] - t['joined']}\n🎁 Bonus berilgan: {t['paid']}\n\n"
                 + "\n".join(f"{i}. <b>{esc(r['gang'] or '''O'chgan''')}</b> ({esc(r['name'] or r['inviter'])}) — 👥 {r['joined']} · 🟢 {r['live']} · 💤 {r['joined'] - r['live']}" for i, r in some)
                 + f"\n\n<i>🟢 faol — oxirgi {REF_ACTIVE_DAYS} kunda o'ynagan. Batafsil ko'rish uchun to'dani bosing.</i>")
    nav = ([("◀️", f"adm_ref:{n - 1}")] if n else []) + ([("▶️", f"adm_ref:{n + 1}")] if all_ > (n + 1) * 10 else [])
    await show(cb, text, grid([(cut(f"{i}. {r['gang'] or r['inviter']}"), f"adm_ref:{r['inviter']}:0") for i, r in some]) + [nav, [("⬅️ O'yinchilar", "adm_g:pl"), ADM]])


@router.callback_query(F.data.regexp(r"^adm_ref:\d{1,15}:\d{1,6}$"))
async def cb_ref_of(cb: CallbackQuery):
    """Bitta o'yinchi taklif qilganlar: darajasi va faolligi."""
    uid, n = map(int, cb.data[8:].split(":"))
    since, who = game.now() - REF_ACTIVE_DAYS * 86400, await game.get_player(uid)
    t = await db.one(REF_SQL + "WHERE r.inviter=?", since, uid)
    n = min(n, max(0, (t["joined"] - 1) // 10))
    rows = await db.all("SELECT p.user_id, p.name, p.gang, p.xp, p.last_seen, p.banned, r.rewarded FROM referrals r JOIN players p ON p.user_id=r.user_id WHERE r.inviter=? "
                        "ORDER BY p.xp DESC, p.user_id LIMIT 10 OFFSET ?", uid, n * 10)
    some = list(enumerate(rows, n * 10 + 1))
    mark = lambda r: "⛔" if r["banned"] else "🟢" if r["last_seen"] >= since else "💤"
    text = (f"📨 <b>{esc(who['gang']) if who else uid}</b>{' (' + esc(who['name']) + ')' if who else ''} taklif qilganlar\n\n👥 Ro'yxatdan o'tgan: <b>{t['joined']}</b>\n🟢 Faol: <b>{t['live']}</b> · 💤 Nofaol: <b>{t['joined'] - t['live']}</b>\n"
            f"🔗 Kirib, ro'yxatdan o'tmagan: {t['link'] - t['joined']}\n🎁 Bonus olingan: {t['paid'] or 0} ta do'st uchun\n\n"
            + ("\n".join(f"{i}. {mark(r)} <b>{esc(r['gang'])}</b> ({esc(r['name'])}) — ⭐ {progress.level_of(r['xp'])}-daraja, {game.left(max(0, game.now() - r['last_seen']))} oldin{' 🎁' if r['rewarded'] else ''}" for i, r in some) or "Hali hech biri ro'yxatdan o'tmagan.")
            + "\n\n<i>🎁 — shu do'st uchun bonus berilgan, ⛔ — bloklangan</i>")
    nav = ([("◀️", f"adm_ref:{uid}:{n - 1}")] if n else []) + ([("▶️", f"adm_ref:{uid}:{n + 1}")] if t["joined"] > (n + 1) * 10 else [])
    await show(cb, text, grid([(cut(f"{i}. {r['gang']}"), f"ap:{r['user_id']}:view") for i, r in some]) + [nav, ([(cut(f"👤 {who['gang']}"), f"ap:{uid}:view")] if who else []) + [("⬅️ Takliflar", "adm_ref:0")]])


# ------------------------------------------------------------------ berish
async def give(bot, me, p, what, n):
    """Yuan yoki oziq beradi/oladi. Hech qachon manfiyga tushirmaydi. yuan/food nomlari koddan keladi."""
    assert what in NAMES
    await db.run(f"UPDATE players SET {what}=MAX(0, {what}+?) WHERE user_id=?", n, p["user_id"])
    await log(me, f"{p['gang']}: {n:+d} {NAMES[what]}", "gift", f"{p['user_id']}:{what}:{n}", f"{p['gang']} {n:+d} {'¥' if what == 'yuan' else '🍙'}", [[("👤 Kartasi", f"ap:{p['user_id']}:view")]])
    await game.notify(bot, p["user_id"], f"🎁 Admin sizga {n} {NAMES[what]} berdi!" if n > 0
                      else f"ℹ️ Admin hisobingizdan {-n} {NAMES[what]} yechdi.")


async def give_units(bot, me, p, u, n):
    await game.add_members(p["user_id"], u, n)
    await log(me, f"{p['gang']}: +{n} {UNITS[u]['name']}", "gift", f"{p['user_id']}:{u}:{n}", f"{p['gang']} +{n} {UNITS[u]['emoji']}", [[("👤 Kartasi", f"ap:{p['user_id']}:view")]])
    await game.notify(bot, p["user_id"], f"🎁 Admin to'dangizga {game.num(n)} ta {UNITS[u]['emoji']} {UNITS[u]['name']} berdi!")


async def give_pack(bot, me, p, key) -> str:
    """To'lovsiz pack. Berib bo'lmasa, sababi qaytadi."""
    if VIP_PACKS[key].get("girls") and not await girls.missing(p["user_id"]):
        return f"{esc(p['gang'])}da hamma support girl bor: packdan yangisi chiqmaydi. Boshqa pack tanlang."
    async with db.hold():
        await db.run("INSERT INTO orders(user_id, pack, price, status, created, decided_by, decided_at) VALUES(?,?,0,'approved',?,?,?)", p["user_id"], key, game.now(), me, game.now())
        text = await game.apply_pack(p["user_id"], key)
    await log(me, f"{p['gang']}: {VIP_PACKS[key]['title']} sovg'a qilindi")
    await game.notify(bot, p["user_id"], "🎁 Admin sizga sovg'a qildi!\n\n" + text)
    return ""


async def gift_left(me) -> dict:
    """Yordamchi 24 soatda yana qancha bera oladi: {yuan, food, men}. Bekor qilinganlari sanalmaydi."""
    left = dict(zip(("yuan", "food", "men"), GIFT_HELPER))
    for a in await db.all("SELECT ref FROM staff_acts WHERE uid=? AND kind='gift' AND undone=0 AND created>?", me, game.now() - 86400):
        _, what, n = a["ref"].split(":")
        left[what if what in left else "men"] -= int(n)
    return {k: max(0, v) for k, v in left.items()}


async def barred(me, uid, what, n) -> str:
    """Yordamchi shu sovg'ani bera olmasa — sababi."""
    from ..sure import APPROVED
    if me in ADMIN_IDS or APPROVED.get():
        return ""
    if uid == me:
        return "O'zingizga bera olmaysiz."
    left = (await gift_left(me))[what]
    return "" if n <= left else f"24 soatlik chegara: yana {game.num(left)} " + {"yuan": "¥", "food": "🍙", "men": "odam"}[what] + " bera olasiz."


def limits(left) -> str:
    return f"\n\n🎟 24 soatda yana bera olasiz: {game.money(left['yuan'])}, {game.food_str(left['food'])}, {left['men']} odam"


async def money_view(p, me) -> tuple:
    uid, boss = p["user_id"], me in ADMIN_IDS
    p = await game.get_player(uid)
    debt = (await bank.get(uid, "loan") or {"due": 0})["due"]
    text = (f"💴 <b>{esc(p['gang'])}</b> — pul va oziq\n\n💴 Qo'lida: <b>{game.money(p['yuan'])}</b>\n🔐 Safe: {game.money(p['safe'])}\n🍙 Oziq: <b>{game.food_str(p['food'])}</b>\n📦 Ombor: {game.food_str(p['stock'])}"
            + (f"\n💳 Qarz: {game.money(debt)}" if debt else "") + ("\n\n➕ berish, ➖ olish. Hisob 0 dan pastga tushmaydi, o'yinchiga xabar boradi." if boss else limits(await gift_left(me))))
    rows = [[(f"+{game.num(n)} {icon}", f"ap:{uid}:m-{c}-{n}") for n in (MONEY_STEPS if boss else HELPER_STEPS)] for c, icon in (("y", "¥"), ("f", "🍙"))]
    if boss:
        rows += [[(f"−{game.num(n)} {icon}", f"ap:{uid}:t-{c}-{n}") for n in MONEY_STEPS] for c, icon in (("y", "¥"), ("f", "🍙"))] + [[("✍️ Boshqa miqdor", f"ap:{uid}:amt")]]
    return text, rows + [[("⬅️ Karta", f"ap:{uid}:view"), ADM]]


async def units_view(p, me=0) -> tuple:
    uid, boss = p["user_id"], me in ADMIN_IDS
    have = {r["type"]: r["c"] for r in await db.all("SELECT type, COUNT(*) c FROM members WHERE owner_id=? AND secret=0 GROUP BY type", uid)}
    text = (f"👥 <b>{esc(p['gang'])}</b>ga odam berish\n\nHozir to'dasida:\n"
            + "\n".join(f"{UNITS[u]['emoji']} {UNITS[u]['name']}: <b>{game.num(have.get(u, 0))}</b>" for u in UNIT_ORDER)
            + f"\n\nJami: <b>{game.num(sum(have.values()))}</b> kishi\n" + ("✍️ — istagan sonni o'zingiz yozasiz. " if boss else "") + "Berilganlar uyiga keladi, o'yinchiga xabar boradi." + ("" if boss else limits(await gift_left(me))))
    rows = [[(f"{UNITS[u]['emoji']} +{n}", f"ap:{uid}:un-{u}-{n}") for n in UNIT_STEPS if boss or n <= GIFT_HELPER[2]] + [(f"✍️ {UNITS[u]['emoji']}", f"ap:{uid}:un-{u}-w")] * boss for u in UNIT_ORDER]
    return text, rows + [[("⬅️ Karta", f"ap:{uid}:view"), ADM]]


async def pack_view(p) -> tuple:
    uid, vip = p["user_id"], game.is_vip(p)
    text = (f"💎 <b>{esc(p['gang'])}</b> — VIP va packlar\n\n👑 VIP: <b>{'yana ' + game.left(p['vip_until'] - game.now()) if vip else '''yo'q'''}</b>"
            + "\n\nPack to'lovsiz, sovg'a qilib beriladi: ichidagi hammasi o'yinchiga o'tadi.")
    return text, grid([(pk["btn"], f"ap:{uid}:pk-{k}") for k, pk in VIP_PACKS.items()]) + [[(f"👑 +{n} kun", f"ap:{uid}:vip{n}") for n in (1, 7, 30)]] + [[("🚫 VIP olib tashlash", f"ap:{uid}:vip0")]] * vip + [[("⬅️ Karta", f"ap:{uid}:view"), ADM]]


async def land_view(p, me) -> tuple:
    uid, boss = p["user_id"], me in ADMIN_IDS
    have = await game.territories_of(uid)
    lines, rows = [], []
    for i, t in enumerate(have, 1):
        men = await db.val("SELECT COUNT(*) FROM members WHERE territory_id=? AND status='guard'", t["id"])
        lines.append(f"{i}. {'🎩 ' if t['special'] else ''}<b>{esc(game.tfull(t))}</b> — ⭐ {t['level']}" + (     # himoyasi yordamchiga ko'rinmaydi: u ham o'yinchi
            f", 🛡 {men} kishi" + (f", 🧱 {t['barricade_level']}" if t["barricade_level"] else "") + (f", 💥 zarar {t['damage']}%" if t["damage"] else "") if boss else ""))
        if not t["special"]:
            rows.append((cut(f"🗑 {i}. {t['name']}"), f"ap:{uid}:lx-{t['id']}"))
    return (f"🏙 <b>{esc(p['gang'])}</b> hududlari: {len(have)}/{MAX_TERRITORIES}\n\n" + ("\n".join(lines) or "Hududi yo'q.") + ("\n\n🗑 — ko'cha olib qo'yiladi va egasiz qoladi, qo'riqchilari uyiga qaytadi." if rows and boss else ""),
            ([[("➕ Ko'cha berish", f"ap:{uid}:street")]] + grid(rows) if boss else []) + [[("⬅️ Karta", f"ap:{uid}:view"), ADM]])


async def log_view(p, me) -> tuple:
    """Adminlar bu o'yinchi bilan nima qilgani va to'lovlari."""
    uid, name = p["user_id"], p["gang"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    acts_ = await db.all("SELECT * FROM admin_log WHERE text LIKE ? ESCAPE '\\' ORDER BY id DESC LIMIT 15", name + ": %")
    pays = await db.all("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC LIMIT 8", uid) if me in ADMIN_IDS else []
    day = lambda ts: f"{progress.local(ts or 0):%d.%m %H:%M}"
    return (f"📜 <b>{esc(p['gang'])}</b> tarixi\n\n<b>Admin amallari</b>\n" + ("\n".join(f"• {day(r['created'])} — {esc(r['text'][len(p['gang']) + 2:][:100])}" for r in acts_) or "Hali yo'q.")
            + ("\n\n<b>To'lovlari</b>\n" + "\n".join(f"{ {'approved': '✅', 'rejected': '❌'}.get(o['status'], '⏳') } {day(o['created'])} — {ALL_PACKS[o['pack']]['title'] if o['pack'] in ALL_PACKS else esc(o['pack'])}"
                                                     + (f", {game.num(o['price'])} so'm" if o["price"] else ", sovg'a") for o in pays) if pays else ""),
            [[("⬅️ Karta", f"ap:{uid}:view"), ADM]])


# ------------------------------------------------------------------ o'yinchi kartasi
async def card(uid, me=0) -> tuple:
    from .menu import status_text
    p = await game.get_player(uid)
    if not p:
        return "O'yinchi topilmadi.", [[ADM]]
    ts, boss = game.now(), me in ADMIN_IDS or not me
    paid = await db.val("SELECT COALESCE(SUM(price),0) FROM orders WHERE user_id=? AND status='approved'", uid)
    text = (await status_text(uid, secret=boss) + f"\n\n🆔 <code>{uid}</code>" + (f"  @{esc(p['username'])}" if p["username"] else "")
            + f"\n🔐 Safe: {game.money(p['safe'])}   📦 Ombor: {game.food_str(p['stock'])}   🥷 Josus: {p['spy_pass']}   💳 Qarz: {game.money((await bank.get(uid, 'loan') or {'due': 0})['due'])}"
            + (f"\n👑 VIP: yana {game.left(p['vip_until'] - ts)}" if game.is_vip(p) else "") + (f"\n🐣 Yangi o'yinchi himoyasi: yana {game.left(p['shield_until'] - ts)}" if p["shield_until"] > ts else "")
            + f"\n📅 Qo'shilgan: {progress.local(p['created']).strftime('%d.%m.%Y')}\n"
              f"🕒 Oxirgi faollik: {game.left(ts - p['last_seen'])} oldin" + (f"\n💎 To'lagan: {game.num(paid)} so'm" if boss else "")
            + (f"\n👮 Yordamchi admin: {staff.names(uid)}" if uid in staff.STAFF else "") + (f"\n\n{await bans.line(p)}" if p["banned"] else ""))
    a = lambda act: f"ap:{uid}:{act}"
    rows = [[("💴 Pul, oziq", a("money")), ("👥 Odam", a("un")), ("💎 Pack", a("pk"))], [("🏙 Hududlari", a("land")), ("📜 Tarixi", a("log")), ("📨 Takliflar", f"adm_ref:{uid}:0")],
            [("✉️ Xabar", a("msg")), ("📡 Kuzatuv", f"rt:p:{uid}"), ("✅ Blokni ol", a("unban")) if p["banned"] else ("🚫 Bloklash", a("ban"))],
            [("📉 Pasaytirish", a("dn-10")), ("👥 Odam olish", a("cut"))], [("♻️ Nolga qaytarish", a("reset")), ("🔄 Yangilash", a("view"))]]
    if p["commander_id"]:
        rows.insert(3, [("🤝 Ittifoqi", f"adm_al:v:{p['commander_id']}")])
    return text, rows + [[("🔎 Boshqasi", "adm_find"), ADM]]


@router.callback_query(F.data.regexp(r"^ap:\d{1,15}:[\w-]{2,30}$"))
async def cb_card(cb: CallbackQuery, state: FSMContext):
    _, uid, act = cb.data.split(":")
    uid, me = int(uid), cb.from_user.id
    p = await game.get_player(uid)
    if not p:
        await alert(cb, "O'yinchi topilmadi.")
        return
    await state.clear()
    if m := re.fullmatch(r"([mt])-([yf])-(\d{1,6})|([yf])(\d{3,4})", act):         # ikkinchisi — eski xabarlardagi tugma
        col, n = COL[m[2] or m[4]], int(m[3] or m[5])
        if why := await barred(me, uid, col, n):
            await alert(cb, why)
        else:
            await give(cb.bot, me, p, col, -n if m[1] == "t" else n)
        await show(cb, *await money_view(p, me))
    elif act == "money":
        await show(cb, *await money_view(p, me))
    elif act in ("un", "unit"):
        await show(cb, *await units_view(p, me))
    elif act.startswith("un-"):
        await cb_units(cb, state, p, act)
    elif act == "pk":
        await show(cb, *await pack_view(p))
    elif act.startswith("pk-") and act[3:] in VIP_PACKS:
        if bad := await give_pack(cb.bot, me, p, act[3:]):
            await alert(cb, re.sub(r"<[^>]+>", "", bad)[:190])
        else:
            await alert(cb, f"✅ {p['gang'][:40]}ga {VIP_PACKS[act[3:]]['title']} berildi.")
        await show(cb, *await pack_view(await game.get_player(uid)))
    elif act in ("vip0", "vip1", "vip7", "vip30"):
        n = int(act[3:])
        await (game.add_vip(uid, n) if n else game.remove_vip(uid))
        await log(me, f"{p['gang']}: VIP {f'+{n} kun' if n else 'olib tashlandi'}")
        if n:
            await game.notify(cb.bot, uid, f"👑 Admin sizga {n} kun VIP berdi!")
        await show(cb, *await pack_view(await game.get_player(uid)))
    elif act == "land":
        await show(cb, *await land_view(p, me))
    elif act == "street":
        if await game.territory_count(uid) >= MAX_TERRITORIES:
            await alert(cb, "Hududlari to'la.")
        elif not (t := await game.grant_street(uid)):
            await alert(cb, "Bo'sh ko'cha topilmadi. Birozdan keyin urinib ko'ring.")
        else:
            await log(me, f"{p['gang']}: ko'cha berildi — {game.tname(t)}")
            await game.notify(cb.bot, uid, f"🏙 Admin sizga <b>{esc(game.tfull(t))}</b>ni berdi!")
        await show(cb, *await land_view(p, me))
    elif act.startswith("lx-") and act[3:].isdigit():
        t = await game.get_territory(int(act[3:]))
        if not t or t["owner_id"] != uid or t["special"]:
            await alert(cb, "Bu ko'cha endi uniki emas.")
        elif await db.val("SELECT 1 FROM attacks WHERE territory_id=? AND done=0", t["id"]):
            await alert(cb, "Bu ko'chaga hujum ketyapti. Jang tugagach olib qo'ysangiz bo'ladi.")
        else:
            await game.free_territory(t["id"])
            await log(me, f"{p['gang']}: ko'cha olib qo'yildi — {game.tname(t)}")
            await game.notify(cb.bot, uid, f"🏙 Admin <b>{esc(game.tfull(t))}</b>ni sizdan olib qo'ydi. Qo'riqchilaringiz uyga qaytdi.")
        await show(cb, *await land_view(p, me))
    elif act == "log":
        await show(cb, *await log_view(p, me))
    elif act == "ban":
        from .bans import chooser
        await chooser(cb, state, p)
    elif act == "unban":
        if await bans.free(cb.bot, uid):
            await log(me, f"{p['gang']}: blokdan chiqarildi")
        await show(cb, *await card(uid, me))
    elif act.startswith("dn-"):
        await cb_demote(cb, p, act)
    elif act == "reset":
        await show(cb, f"♻️ <b>{esc(p['gang'])}</b> noldan boshlasinmi?\n\n"
                       f"Obro', bikelar va mashg'ulot 0 bo'ladi; pul {START_YUAN} ¥, oziq {START_FOOD}, {START_MEMBERS} talaba va bitta yangi ko'cha bilan boshlaydi. Eski odamlari, personajlari va artefaktlari o'chadi, "
                       "hududlari bo'shab, egasiz ko'chaga aylanadi. Don bo'lsa, Donlik ham olinadi. "
                       "Ism, VIP va blok saqlanadi.",
                   [[("✅ Ha, nolga qaytarish", f"ap:{uid}:reset2")], [("❌ Yo'q", f"ap:{uid}:view")]])
    elif act == "reset2":
        if err := await reset_player(uid):
            await alert(cb, err)
            return
        await log(me, f"{p['gang']}: nolga qaytarildi")
        await game.notify(cb.bot, uid, "♻️ Admin to'dangizni noldan boshlashga qaytardi. Omad!")
        await show(cb, *await card(uid, me))
    elif act in ("cut", "amt"):
        await state.set_state(Admin.amount)
        await state.update_data(uid=uid, cut=act == "cut")
        await show(cb, f"👥 <b>{esc(p['gang'])}</b>dan nechta odam olinsin? Sonini yozing, masalan: <code>5</code>\n"
                       "Uydagi va qo'riqdagilar olinadi. Jangda yoki ishda turganlarga tegilmaydi." if act == "cut" else
                   "✍️ Format: <code>yuan 1500</code> yoki <code>oziq -300</code> (minus — yechib olish)", [[("❌ Bekor qilish", f"ap:{uid}:{'view' if act == 'cut' else 'money'}")]])
    elif act == "msg":
        from .mail import begin
        await begin(cb, state, uid)
    else:
        await show(cb, *await card(uid, me))


async def cb_units(cb, state, p, act):
    uid, me = p["user_id"], cb.from_user.id
    _, u, n = act.split("-")
    if u not in UNITS or n != "w" and n not in map(str, UNIT_STEPS):
        return
    if n == "w" and me in ADMIN_IDS:
        await state.set_state(Admin.amount)
        await state.update_data(uid=uid, unit=u)
        await show(cb, f"{UNITS[u]['emoji']} <b>{esc(p['gang'])}</b>ga nechta {UNITS[u]['name']} berilsin?\n\nSonini yozing: 1 dan {game.num(QTY_MAX)} gacha.",
                   [[("❌ Bekor qilish", f"ap:{uid}:un")]])
        return
    if n != "w":
        if why := await barred(me, uid, "men", int(n)):
            await alert(cb, why)
        else:
            await give_units(cb.bot, me, p, u, int(n))
    await show(cb, *await units_view(p, me))


async def cb_demote(cb, p, act):
    """📉 dn-<foiz>[-<qism>-<belgi>]: belgi ikki marta bosilishdan saqlaydi."""
    uid, me = p["user_id"], cb.from_user.id
    _, pct, *rest = act.split("-")
    if not pct.isdigit() or int(pct) not in demote.PERCENTS:
        return
    pct = int(pct)
    if rest:
        what, stamp = rest
        if int(stamp) != demote.stamp(uid):
            await alert(cb, "Bu tugma eskirgan (pasaytirish allaqachon bajarilgan). Yangi sonlarni ko'rib, qayta bosing.")
        else:
            ch = await demote.apply(uid, pct, demote.PARTS if what == "a" else what)
            if ch:
                await log(me, f"{p['gang']}: −{pct}% — " + ", ".join(f"{demote.PARTS[k].split()[0]}{x}→{y}" for k, (x, y) in ch.items()))
                await game.notify(cb.bot, uid, f"📉 Admin to'dangiz ko'rsatkichlarini {pct}% pasaytirdi:\n\n" + demote.lines(ch))
            await alert(cb, f"✅ {p['gang']}: {pct}% pasaytirildi." if ch else "Pasaytiradigan narsa yo'q.")
    await show(cb, *await demote.view(uid, esc(p["gang"]), pct))


async def reset_player(uid) -> str:
    """Noldan boshlatadi. Xato matn qaytarsa — hech narsa o'zgarmaydi."""
    busy = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND status IN ('attack','border','mission') "
                        "AND (status!='attack' OR attack_id IN (SELECT id FROM attacks WHERE done=0))", uid)
    if busy:
        return "Bu to'daning odamlari jang, ish yoki chegarada. Ular qaytguncha nolga qaytarib bo'lmaydi."
    ts = game.now()
    p = await game.get_player(uid)
    if p["role"] == "qomondon":         # qo'mondonsiz qolgan kapitanlar yana mustaqil sardor
        from .alliance import disband
        await disband(uid)          # yordamdagi odamlar ham uyiga qaytadi
    for t in await game.territories_of(uid):
        await (game.dethrone() if t["special"] else game.free_territory(t["id"]))
    await db.run("DELETE FROM market WHERE seller=?", uid)
    await bank.wipe(uid)
    await db.run("DELETE FROM members WHERE owner_id=?", uid)
    from .. import invasion
    for inv in await invasion.undoable():       # bosqin keyin bekor qilinsa, nolga tushgan o'yinchiga eski odamlari qaytmasin
        rec = await invasion.record(inv)
        if rec and (uid in rec["yuan"] or uid in rec["xp"] or any(d[0] == uid for d in rec["dead"])):
            rec["dead"] = [d for d in rec["dead"] if d[0] != uid]
            rec["track"] = [x for x in rec["track"] if x[0] != uid]
            for k in ("yuan", "xp"):
                rec[k].pop(uid, None)
            await invasion.save(inv["id"], rec)
    await heroes.wipe(uid)
    await girls.wipe(uid)
    await db.run("UPDATE players SET yuan=?, food=?, food_tick=?, xp=0, week_xp=0, arena=1000, tr_atk=0, tr_def=0, "
                 "bikes_eski=0, bikes_kocha=0, bikes_kuchli=0, beds=?, commander_id=NULL, role='sardor', "
                 "shield_until=?, homeless_since=0 WHERE user_id=?",
                 START_YUAN, START_FOOD, ts, START_BEDS, ts + NEWBIE_SHIELD_H * 3600, uid)
    await game.add_members(uid, "talaba", START_MEMBERS)
    await game.grant_street(uid)
    return ""


@router.message(Admin.amount, F.text, ~F.text.startswith("/"))
async def msg_amount(msg: Message, state: FSMContext):
    data, me = await state.get_data(), msg.from_user.id
    uid = data.get("uid", 0)
    p = await game.get_player(uid)
    if data.get("unit") in UNITS:
        s = re.sub(r"[\s.,'’+]", "", msg.text)
        if not p or not re.fullmatch(r"[0-9]{1,6}", s) or not 1 <= int(s) <= QTY_MAX:
            await msg.answer(f"❗ 1 dan {game.num(QTY_MAX)} gacha son yozing. Masalan: 25", reply_markup=kb([[("❌ Bekor qilish", f"ap:{uid}:un")]]))
            return
        await state.clear()
        await give_units(msg.bot, me, p, data["unit"], int(s))
        text, rows = await units_view(p, me)
        await msg.answer(f"✅ {game.num(int(s))} ta {UNITS[data['unit']]['name']} berildi.\n\n" + text, reply_markup=kb(rows))
        return
    if data.get("cut"):
        m = re.fullmatch(r"(?:odam\s+)?(\d{1,4})", msg.text.strip().lower())
        if not m or not p:
            await msg.answer("❗ Faqat sonini yozing. Masalan: <code>5</code>", reply_markup=kb([[("❌ Bekor qilish", f"ap:{uid}:view")]]))
            return
        await state.clear()
        k = await db.change("DELETE FROM members WHERE id IN (SELECT id FROM members WHERE owner_id=? AND secret=0 AND (status='home' OR status='guard' "
                            "AND territory_id NOT IN (SELECT territory_id FROM attacks WHERE done=0 AND fight>0)) ORDER BY status='home' DESC, id LIMIT ?)", uid, int(m[1]))
        await log(me, f"{p['gang']}: {k} ta odam olib tashlandi")
        text, rows = await card(uid, me)
        await msg.answer(f"✅ {k} ta odam olib tashlandi.\n\n" + text, reply_markup=kb(rows))
        return
    m = re.fullmatch(r"(?:(yuan|oziq)\s+)?([+-]?\d{1,9})", msg.text.strip().lower())
    if not m or not p:
        await msg.answer("❗ Format: <code>yuan 1500</code> yoki <code>oziq -300</code>", reply_markup=kb([[("❌ Bekor qilish", f"ap:{uid}:money")]]))
        return
    await state.clear()
    await give(msg.bot, me, p, "food" if m[1] == "oziq" else "yuan", int(m[2]))
    text, rows = await money_view(p, me)
    await msg.answer("✅ Bajarildi.\n\n" + text, reply_markup=kb(rows))
