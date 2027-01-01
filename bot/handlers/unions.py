"""🤝 Ittifoqlar nazorati: ro'yxati, tarkibi, odobsiz nom/rasm/shiorni o'chirish va ittifoqni tarqatish. Yangi nom, rasm va shiorlar adminga o'zi keladi."""
import json
import re
from contextlib import suppress

from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import db, game, staff
from ..acts import log
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import local
from ..ui import alert, cut, grid, kb, show

router = Router()
router.callback_query.filter(staff.Allowed())
esc = game.esc
ADM = ("🛠 Admin panel", "adm")
PER = 10
WHAT = {"name": ("ittifoq nomini yozdi", "nomini"), "photo": ("ittifoqiga shu rasmni qo'ydi", "rasmini"), "motto": ("ittifoq shiorini yozdi", "shiorini")}
SQL = ("SELECT a.*, p.name boss_name, p.gang, p.banned, (SELECT COUNT(*) FROM players k WHERE k.commander_id=a.cid AND k.user_id!=a.cid) caps, "
       "(SELECT COUNT(*) FROM territories t JOIN players k ON k.user_id=t.owner_id WHERE k.commander_id=a.cid) lands, "
       "(SELECT COUNT(*) FROM members m JOIN players k ON k.user_id=m.owner_id WHERE k.commander_id=a.cid AND m.secret=0) men FROM alliances a JOIN players p ON p.user_id=a.cid ")


async def report(bot, p, what, value) -> None:
    """Tartib uchun: ittifoqning yangi nomi, rasmi va shiorini admin ko'radi va kerak bo'lsa o'chiradi."""
    uid = p["user_id"]
    text, mk = f"🤝 <b>{esc(p['gang'])}</b> ({esc(p['name'])}) {WHAT[what][0]}", kb([[("🗑 O'chirish", f"allydel:{what}:{uid}"), ("👤 Kartasi", f"ap:{uid}:view")]])
    for a in staff.crew("mod"):
        if a == uid:
            continue
        if what == "photo":
            with suppress(Exception):
                await bot.send_photo(a, value, caption=text + ".", reply_markup=mk)
        else:
            await game.notify(bot, a, f"{text}:\n<blockquote>{esc(value)}</blockquote>", mk)


@router.callback_query(F.data.regexp(r"^allydel:(name|photo|motto):\d{1,15}$"))
async def cb_moderate(cb: CallbackQuery):
    _, what, uid = cb.data.split(":")
    uid, a = int(uid), await db.one("SELECT * FROM alliances WHERE cid=?", int(uid))
    new, ok = "", False
    if a and what == "name":      # nomsiz ittifoq bo'lmaydi: vaqtincha betakror nom beriladi
        if not re.fullmatch(r"Ittifoq [0-9]+", a["name"]):
            n = await db.val("SELECT COALESCE(MAX(CAST(SUBSTR(name, 9) AS INTEGER)), 0) + 1 FROM alliances WHERE name GLOB 'Ittifoq [0-9]*'")
            new = f"Ittifoq {n}"
            ok = await db.change("UPDATE alliances SET name=? WHERE cid=?", new, uid)
    elif a:
        ok = await db.change(f"UPDATE alliances SET {what}='' WHERE cid=? AND {what}!=''", uid)
    if ok:
        p = await game.get_player(uid)
        await log(cb.from_user.id, f"{p['gang']}: ittifoq {WHAT[what][1]} o'chirildi" + ("" if what == "photo" else f" — {a[what]}"), "mod", f"a{what}:{uid}", f"{p['gang']}: {what}",
                  info=json.dumps({what: a[what], "now": new}, ensure_ascii=False))
        await game.notify(cb.bot, uid, f"🗑 Admin ittifoqingizning {WHAT[what][1]} o'chirdi. Iltimos, odoblisini qo'ying.", kb([[("✏️ Sozlash", "ally_set")]]))
    await show(cb, "🗑 O'chirildi." if ok else "Allaqachon o'chirilgan yoki ittifoq tarqalgan.", [[("🤝 Ittifoq", f"adm_al:v:{uid}"), ("👤 Kartasi", f"ap:{uid}:view")], [ADM]])


@router.callback_query(F.data.regexp(r"^adm_al(:\d{1,4})?$"))
async def cb_list(cb: CallbackQuery):
    n, all_ = int(cb.data[7:] or 0), await db.val("SELECT COUNT(*) FROM alliances")
    n = max(0, min(n, (all_ - 1) // PER))
    rows = await db.all(SQL + "ORDER BY caps DESC, lands DESC, a.at, a.cid LIMIT ? OFFSET ?", PER, n * PER)
    some = list(enumerate(rows, n * PER + 1))
    nav = ([("◀️", f"adm_al:{n - 1}")] if n else []) + ([("▶️", f"adm_al:{n + 1}")] if (n + 1) * PER < all_ else [])
    await show(cb, f"🤝 <b>Ittifoqlar</b>: {all_} ta\n\n" + ("\n".join(f"{i}. {'⛔ ' if a['banned'] else '' if a['open'] else '🔒 '}<b>{esc(a['name'])}</b> — 👑 {esc(a['gang'])}, 🎖 {a['caps']}/{CAPTAINS_MAX}, 🗺 {a['lands']}" for i, a in some) or "Hali ittifoq tuzilmagan.")
               + ("\n\n<i>🔒 — yopiq (faqat do'stlar qo'shiladi)</i>" if any(not a["open"] for a in rows) else ""),
               grid([(cut(f"{i}. {a['name']}"), f"adm_al:v:{a['cid']}") for i, a in some]) + [nav, [ADM]])


@router.callback_query(F.data.regexp(r"^adm_al:[vx]:\d{1,15}$"))
async def cb_one(cb: CallbackQuery):
    """v — ko'rish, x — tarqatish (faqat bosh admin, avval savol chiqadi)."""
    _, act, cid = cb.data.split(":")
    cid, a = int(cid), await db.one(SQL + "WHERE a.cid=?", int(cid))
    if not a:
        await alert(cb, "Bu ittifoq endi yo'q.")
        return
    if act == "x":
        from .alliance import disband
        caps = await disband(cid)
        await log(cb.from_user.id, f"{a['gang']}: «{a['name']}» ittifoqi tarqatildi")
        for uid in [cid, *(m["user_id"] for m in caps)]:
            await game.notify(cb.bot, uid, f"🤝 Admin <b>{esc(a['name'])}</b> ittifoqini tarqatdi. Endi siz mustaqil sardorsiz, yordamdagi odamlar uyiga qaytdi.", kb([[("🤝 Ittifoq", "ally")]]))
        await show(cb, f"🤝 <b>{esc(a['name'])}</b> tarqatildi, {len(caps) + 1} kishiga xabar ketdi.", [[("🤝 Ittifoqlar", "adm_al"), ADM]])
        return
    from .alliance import face
    members, boss = await game.alliance_members(cid), cb.from_user.id in ADMIN_IDS
    lines = [f"{ROLES[m['role']]} {'⛔ ' if m['banned'] else ''}{esc(m['name'])} — 🏴 {esc(m['gang'])}, 🗺 {await game.territory_count(m['user_id'])}" for m in members]
    await show(cb, face(a) + "\n" + "\n".join(lines) + f"\n\n🎖 Kapitanlar: {a['caps']}/{CAPTAINS_MAX}\n🗺 Hududlari: {a['lands']}\n" + (f"👥 Odamlari: {game.num(a['men'])}\n" if boss else "")
               + ("🖼 Rasmi: bor\n" if a["photo"] else "🖼 Rasmi: yo'q\n") + ("🔓 Ochiq" if a["open"] else "🔒 Yopiq") + f"\n📅 Tuzilgan: {local(a['at']):%d.%m.%Y}",
               [[("🗑 Nomi", f"allydel:name:{cid}")] + [("🗑 Rasmi", f"allydel:photo:{cid}")] * bool(a["photo"]) + [("🗑 Shiori", f"allydel:motto:{cid}")] * bool(a["motto"])]
               + grid([(cut(f"{'👑' if m['user_id'] == cid else '🎖'} {m['gang']}"), f"ap:{m['user_id']}:view") for m in members]) + [[("💔 Ittifoqni tarqatish", f"adm_al:x:{cid}")]] + [[("🤝 Ittifoqlar", "adm_al"), ADM]])
