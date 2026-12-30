"""🎮 O'yinli sovg'a: admin nomi va miqdorini yozadi, xabar o'yinchilarga, kanal va guruhga ketadi. Tugma mini ilovani ochadi (docs/index.html),
kichik o'yinni yutgan odam sovg'ani oladi va xabari o'chadi.

Mini ilova GitHub Pages'da turadi va botga to'g'ridan-to'g'ri yoza olmaydi: yutgan odamni /start gw<sovg'a>-<qurilma>-<ko'rinish>-<raqami>-<modeli> havolasi bilan qaytaradi.
qurilma — shu telefonda bir marta yaratilgan tasodifiy raqam (bir xil bo'lsa, telefon aniq bitta), ko'rinish — modeli va sozlamalarining qisqa kodi (ehtimol),
raqami — o'ynagan odamning Telegram raqami: havolani boshqaga yuborib bo'lmaydi."""
import json
import re
from urllib.parse import urlencode

import aiohttp

from . import db, game, msg
from .chats import CHATS
from .config import ADMIN_IDS, GIFT_URL
from .data import *  # noqa: F401,F403
from .progress import reward

now, esc = game.now, game.esc
MARK = "tr-sovga-1"          # docs/index.html ichidagi belgi: sahifa haqiqatan bizniki
WIN = re.compile(r"^gw(\d{1,9})-([a-z0-9]{12}|0)-([ai][a-z0-9]{9})-([a-z0-9]{1,12})(?:-(\w{1,50}))?$", re.ASCII)
DRAFT = {"name": "", "yuan": 500, "food": 300, "xp": 0, "hours": 24, "chats": ["dm", "group", "channel"]}
WHERE = {"dm": "👤 O'yinchilar", "group": "👥 Guruh", "channel": "📢 Kanal"}


async def draft() -> dict:
    return DRAFT | json.loads(await db.get_setting("giveaway_draft") or "{}")


async def save(d) -> None:
    await db.set_setting("giveaway_draft", json.dumps(d, ensure_ascii=False))


async def active():
    return await db.one("SELECT * FROM gifts WHERE done=0 AND until>? ORDER BY id DESC LIMIT 1", now())


def prize(g) -> str:
    return ", ".join(x for x in (f"+{game.money(g['yuan'])}" if g["yuan"] else "", f"+{game.num(g['food'])} 🍙" if g["food"] else "", f"+{game.num(g['xp'])} obro'" if g["xp"] else "") if x)


def text_of(g) -> str:
    return (f"🎁 <b>{esc(g['name'].upper())}</b>\n\n{prize(g)}\n\n"
            f"🎮 Kichik o'yinni yuting va sovg'ani oling. Atigi 3 ta urinish bor!\n⏳ {game.left(max(60, g['until'] - now()))} ichida ulguring! Bir odamga bitta.")


def app(g, bot_name) -> str:
    """Mini ilova havolasi (faqat shaxsiy chatdagi tugmada ishlaydi)."""
    return "app:" + GIFT_URL + "?" + urlencode({"g": g["id"], "n": g["name"], "p": prize(g), "b": bot_name, "m": 1})


async def page_error() -> str:
    """Mini ilova sahifasi ochiladimi. Ochilmasa — sababi."""
    await db.release()          # javob kelguncha bazani band qilib turmaydi
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as s, s.get(GIFT_URL) as r:
            if r.status == 200 and MARK in await r.text():
                return ""
            return f"sahifa topilmadi ({r.status})"
    except Exception as e:
        return f"serverdan ochilmadi ({type(e).__name__})"


@db.whole
async def start(bot, by, d):
    """Sovg'ani boshlaydi va hammaga yuboradi. Boshqasi ketayotgan bo'lsa — None."""
    from .ui import kb
    if await active():
        return None
    gid = await db.run("INSERT INTO gifts(name, yuan, food, xp, until, by_uid, at) VALUES(?,?,?,?,?,?,?)", d["name"], d["yuan"], d["food"], d["xp"], now() + d["hours"] * 3600, by, now())
    g, me = await db.one("SELECT * FROM gifts WHERE id=?", gid), await bot.me()
    msg.GONE.discard(-gid)
    with msg.about(-gid):           # manfiy raqam — sovg'a xabari: keyin o'chirish uchun eslab qolinadi
        if "dm" in d["chats"]:
            await msg.broadcast(bot, text_of(g), kb([[("🎁 Olish", app(g, me.username))]]))
        # kanal va guruhda ilova tugmasi ishlamaydi. BotFather'da asosiy ilova ulangan bo'lsa, havola uni darrov ochadi, aks holda bot orqali
        link = f"https://t.me/{me.username}?{'startapp' if me.has_main_web_app else 'start'}=gift_{gid}"
        for k in ("group", "channel"):
            if k in d["chats"] and CHATS[k]["id"]:
                await msg.notify(bot, CHATS[k]["id"], text_of(g), kb([[("🎁 Olish", link)]]))
    return g


@db.whole
async def finish(bot, g) -> None:
    """Muddati tugadi yoki admin to'xtatdi: hamma xabari o'chadi."""
    if not await db.change("UPDATE gifts SET done=1 WHERE id=? AND done=0", g["id"]):
        return
    await msg.erase(bot, -g["id"])
    for a in ADMIN_IDS:
        await msg.notify(bot, a, f"🏁 <b>{esc(g['name'])}</b> tugadi: {await taken(g['id'])} kishi oldi. Sovg'a xabarlari o'chirildi.")


async def tick(bot):
    for g in await db.all("SELECT * FROM gifts WHERE done=0 AND until<=?", now()):
        await finish(bot, g)


async def taken(gid) -> int:
    return await db.val("SELECT COUNT(*) FROM gift_wins WHERE gift_id=?", gid)


async def offer(bot, uid, gid) -> str:
    """Kanal yoki guruhdan kirgan odamga o'yin tugmasi. Bo'lmasa — sababi."""
    from .ui import kb
    g = await active()
    if not g or g["id"] != gid:
        return "🎁 Bu sovg'aning muddati tugagan."
    if await db.val("SELECT 1 FROM gift_wins WHERE gift_id=? AND user_id=?", gid, uid):
        return "🎁 Siz bu sovg'ani olgansiz."
    with msg.about(-gid):
        await msg.notify(bot, uid, text_of(g), kb([[("🎁 Olish", app(g, (await bot.me()).username))]]))
    return ""


@db.tagged("giveaway")
@db.whole
async def win(bot, uid, payload) -> str:
    """O'yinni yutib qaytdi: sovg'a beriladi, xabari o'chadi, qurilmasi tekshiriladi. Javob matni."""
    m = WIN.match(payload)
    g = await active()
    if not m or not g or g["id"] != int(m[1]):
        return "🎁 Bu sovg'aning muddati tugagan."
    if int(m[4], 36) != uid:
        return "🎁 Bu havola boshqa odamniki. Sovg'ani olish uchun o'yinni o'zingiz yuting: xabardagi «🎁 Olish» tugmasini bosing."
    if not await db.change("INSERT OR IGNORE INTO gift_wins(gift_id, user_id, dev, look, model, at) VALUES(?,?,?,?,?,?)", g["id"], uid, m[2], m[3], (m[5] or "").replace("_", " ").strip(" 0"), now()):
        return "🎁 Siz bu sovg'ani olgansiz."
    await reward(uid, g["yuan"], g["food"], g["xp"])
    await twins(bot, uid, m[2], m[3])
    await clean(bot, uid, g["id"])
    return f"🎉 <b>{esc(g['name'])}</b> sizniki!\n\n{prize(g)}"


async def clean(bot, uid, gid) -> None:
    """Shu odamdagi sovg'a xabarlarini o'chiradi."""
    await msg.store()
    ids = [r["mid"] for r in await db.all("SELECT mid FROM inv_msgs WHERE inv_id=? AND chat=? ORDER BY mid LIMIT 100", -gid, str(uid))]
    await db.run("DELETE FROM inv_msgs WHERE inv_id=? AND chat=?", -gid, str(uid))
    await wipe(bot, uid, ids)


async def wipe(bot, uid, ids) -> None:
    if ids:
        async def job(chat, attempt):
            await attempt(lambda: bot.delete_messages(chat, ids))
        await msg.notify(bot, uid, job)


async def twins(bot, uid, dev, look) -> None:
    """Shu qurilmadan boshqa akkaunt ham sovg'a olganmi — bo'lsa, adminga (o'yinchining o'ziga hech narsa aytilmaydi)."""
    from .ui import kb
    same = {r["user_id"] for r in await db.all("SELECT DISTINCT user_id FROM gift_wins WHERE dev=? AND dev!='0' AND user_id!=?", dev, uid)}
    alike = {r["user_id"] for r in await db.all("SELECT DISTINCT user_id FROM gift_wins WHERE look=? AND user_id!=?", look, uid)} - same
    if len(alike) > GIFT_ALIKE_MAX:         # ko'p odamda bir xil: shunchaki keng tarqalgan telefon modeli
        alike = set()
    fresh = {}
    for x, sure in [(u, 1) for u in sorted(same)] + [(u, 0) for u in sorted(alike)]:
        a, b = sorted((uid, x))
        if await db.change("INSERT INTO gift_twins(a, b, sure, at) VALUES(?,?,?,?) ON CONFLICT(a, b) DO UPDATE SET sure=1, at=excluded.at WHERE excluded.sure>gift_twins.sure", a, b, sure, now()):
            fresh[x] = sure
    if not fresh:
        return
    text, btn = [], []
    name = esc(await db.val("SELECT model FROM gift_wins WHERE look=? AND model!='' ORDER BY at DESC LIMIT 1", look) or "")
    for sure in (1, 0):
        if sure in fresh.values():      # shu qurilmadagi hamma akkaunt birga ko'rsatiladi, avval aytilganlari ham
            t, b = await block(f"📱 <b>{name or 'Bitta telefon'}</b>: shu telefonda {len(same) + 1} ta akkaunt birga" if sure else f"📱 <b>{name or 'Modeli noma`lum'}</b>: juda o'xshash telefonlar", [uid, *sorted(same if sure else alike)], uid)
            text.append(t + ("" if sure else "\n⚠️ Aniq dalil emas: ikki odamda bir xil modeldagi telefon bo'lishi mumkin."))
            btn += [x for x in b if x not in btn]
    head = "🕵️ <b>Bitta qurilmadan bir necha akkaunt!</b>" if 1 in fresh.values() else "🕵️ <b>Qurilmasi juda o'xshash akkauntlar</b>"
    for a in ADMIN_IDS:
        await msg.notify(bot, a, "\n\n".join([head, *text, "<i>O'yinchilarga bu haqda aytilmadi, sovg'a berildi.</i>"]), kb([[x] for x in btn[:8]] + [[("🕵️ Hamma qurilmalar", "adm_gw:tw")]]))


async def block(title, users, new=0) -> tuple:
    """Bitta qurilma: sarlavha va ichidagi akkauntlar birga. (matn, profil tugmalari)"""
    from .ui import cut
    lines, btn = [title], []
    for i, u in enumerate(users[:15]):
        p = await game.get_player(u)
        end = "└" if i == min(len(users), 15) - 1 else "├"
        if not p:
            lines.append(f"{end} o'chirilgan o'yinchi <code>{u}</code>")
            continue
        lines.append(f"{end} <b>{esc(p['gang'])}</b> — {esc(p['name'])}" + (f", @{esc(p['username'])}" if p["username"] else "") + f" <code>{u}</code>" + (" 🆕" if u == new else "") + (" 🚫" if p["banned"] else ""))
        btn.append((cut(f"👤 {p['gang']}"), f"ap:{u}:view"))
    return "\n".join(lines), btn


async def devices() -> list:
    """Bir necha akkaunt sovg'a olgan qurilmalar: (aniqmi, modeli, akkauntlar). Avval aniq bittalari, yangisi tepada."""
    out = []
    for col, sure in (("dev", 1), ("look", 0)):
        got = {}
        for r in await db.all(f"SELECT {col} k, user_id, MAX(at) at, MAX(look) look, MAX(model) model FROM gift_wins WHERE {col}!='0' GROUP BY {col}, user_id ORDER BY MIN(at), user_id"):
            got.setdefault(r["k"], []).append(r)
        for rows in sorted(got.values(), key=lambda x: -max(r["at"] for r in x)):
            users = [r["user_id"] for r in rows]
            if len(users) < 2 or not sure and len(users) > GIFT_ALIKE_MAX + 1 or any(set(users) <= set(o[2]) for o in out):
                continue
            name = next((r["model"] for r in rows if r["model"]), "")
            out.append((sure, esc(name) or ("Apple" if rows[0]["look"].startswith("i") else "Android yoki kompyuter"), users))
    return out
