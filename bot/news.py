"""📰 Rasmiy kanal: muhim e'lonlar darhol, bozor va yangi to'dalar jamlanma bo'lib, urush oxirida — solnoma. Janglar va bosqin hikoyasi faqat guruhda."""
import logging

from . import db, game, msg
from .chats import CHATS
from .data import *  # noqa: F401,F403
from .progress import local

log = logging.getLogger(__name__)
esc, money, now = game.esc, game.money, game.now
HEADS = {"market": "🏪 <b>Bozor</b>", "news": "🏙 <b>Shahar hayoti</b>"}
MAX_LINES = 12          # jamlanmada har bo'limdan ko'pi bilan shuncha qator


async def enabled() -> bool:
    return bool(CHATS["channel"]["id"]) and await db.get_setting("news_on", "1") == "1"


async def post(bot, text, markup=None, quiet=False):
    """Kanalga darhol yozadi."""
    if await enabled():
        await msg.notify(bot, CHATS["channel"]["id"], text, markup, quiet)


async def record(kind, text):
    """Mayda voqea: keyingi jamlanmaga tushadi."""
    if await enabled():
        await db.run("INSERT INTO news(kind, text, at) VALUES(?,?,?)", kind, text.split("\n")[0], now())


@db.whole
async def digest(bot) -> bool:
    rows = [r for r in await db.all("SELECT * FROM news WHERE sent=0 ORDER BY id") if r["kind"] in HEADS]
    if not rows:
        return False
    await db.run("UPDATE news SET sent=1 WHERE id<=?", rows[-1]["id"])
    text = "📰 <b>TOKIO YANGILIKLARI</b>"
    text += f" — {local():%d.%m, %H:%M}"
    for kind, head in HEADS.items():
        part = [r for r in rows if r["kind"] == kind]
        if not part:
            continue
        text += f"\n\n{head}"
        for r in part[-MAX_LINES:]:
            if len(text) + len(r["text"]) < 3800:
                text += f"\n{local(r['at']):%H:%M} {r['text']}"
        if len(part) > MAX_LINES:
            text += f"\n…va yana {len(part) - MAX_LINES} ta voqea"
    await post(bot, text)
    return True


async def tick(bot):
    if int(await db.get_setting("news_at", 0) or 0) + NEWS_MIN * 60 > now():
        return
    await db.set_setting("news_at", now())
    if await enabled():
        await digest(bot)
    await db.run("DELETE FROM news WHERE at<?", now() - 7 * 86400)


@db.whole
async def chronicle(since, until) -> str:
    """📜 Urush solnomasi: raqamlar, qahramonlar, eng katta jang."""
    a = await db.one("SELECT COUNT(*) n, COALESCE(SUM(dead),0) dead, COALESCE(SUM(result='att'),0) att, "
                     "COALESCE(SUM(result='def'),0) def, COALESCE(SUM(result='free'),0) free FROM attacks WHERE created>=?", since)
    no = int(await db.get_setting("war_no", 0) or 0) + 1
    await db.set_setting("war_no", no)
    text = (f"📜 <b>{no}-URUSH SOLNOMASI</b>\n<i>{local(since):%d.%m %H:%M} — {local(until):%d.%m %H:%M} ({game.left(until - since)})</i>\n\n")
    if not a["n"]:
        return text + "Bu safar Tokio ko'chalari tinch qoldi: hech kim hujumga chiqmadi. Yo sulh, yo bo'rondan oldingi sukunat..."
    text += (f"⚔️ Hujumlar: <b>{a['n']}</b>\n🏴 Jangda olingan ko'chalar: {a['att']}\n🛡 Himoya qilingan: {a['def']}\n"
             f"🏙 Egasiz ko'chalardan olingan: {a['free']}\n☠️ Halok bo'lgan va ketganlar: {a['dead']}")

    async def top(sql, title, unit):
        rows = await db.all(f"SELECT p.gang, x.c FROM ({sql}) x JOIN players p ON p.user_id=x.u WHERE x.c>0 AND p.boss=0 "
                            "ORDER BY x.c DESC, p.user_id LIMIT 3", since)
        return f"\n\n{title}\n" + "\n".join(f"{'🥇🥈🥉'[i]} {esc(r['gang'])} — {r['c']} {unit}" for i, r in enumerate(rows)) if rows else ""
    text += await top("SELECT attacker_id u, COUNT(*) c FROM attacks WHERE created>=? AND result='att' AND alias='' GROUP BY attacker_id",
                      "🗡 <b>Eng zo'r hujumchilar</b>", "g'alaba")
    text += await top("SELECT defender_id u, COUNT(*) c FROM attacks WHERE created>=? AND result='def' GROUP BY defender_id",
                      "🛡 <b>Mustahkam himoyachilar</b>", "marta qaytardi")
    b = await db.one("SELECT a.dead, a.result, a.created, a.territory_id, COALESCE(NULLIF(a.alias,''),x.gang) ag, y.gang dg FROM attacks a "
                     "JOIN players x ON x.user_id=a.attacker_id JOIN players y ON y.user_id=a.defender_id "
                     "WHERE a.created>=? AND a.dead>0 AND a.result IN ('att','def') ORDER BY a.dead DESC LIMIT 1", since)
    if b:
        t = await game.get_territory(b["territory_id"])
        text += (f"\n\n💥 <b>Eng qonli jang</b>\n{esc(game.tname(t))}: <b>{esc(b['ag'])}</b> ⚔️ <b>{esc(b['dg'])}</b>. "
                 f"{b['dead']} kishi yo'qotildi, g'olib — <b>{esc(b['ag'] if b['result'] == 'att' else b['dg'])}</b>.")
    dons = await db.all("SELECT gang FROM don_log WHERE since>=? ORDER BY id", since)
    if dons:
        text += "\n\n🎩 <b>Taxt almashdi:</b> " + " → ".join(esc(d["gang"]) for d in dons[-5:])
    return text + "\n\n🕊 Qurollar jim. Keyingi solnomada kimning nomi bo'ladi?"
