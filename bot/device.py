"""🕵️ Bitta telefondan kirgan akkauntlar. Mini ilovalar (sovg'a o'yini va kazino) telefonning qisqa kodini yuboradi, bu yerda solishtiriladi."""
from . import db, game, msg
from .config import ADMIN_IDS
from .data import *  # noqa: F401,F403

now, esc = game.now, game.esc


@db.whole
async def startup(bot):
    """Avvalgi sovg'alarda yozilgan telefonlar umumiy ro'yxatga o'tadi."""
    await db.run("INSERT OR IGNORE INTO devices(user_id, dev, look, model, at) SELECT user_id, dev, look, model, at FROM gift_wins")


async def seen(bot, uid, dev, look, model, where) -> None:
    """Akkaunt shu telefondan kirdi: eslab qoladi. Shu telefonda boshqa akkaunt ham bo'lsa, adminga aytadi (o'yinchining o'ziga hech narsa aytilmaydi)."""
    from .ui import kb
    model = (model or "").replace("_", " ").strip(" 0")
    await db.run("INSERT INTO devices(user_id, dev, look, model, at) VALUES(?,?,?,?,?) ON CONFLICT(user_id, dev, look) DO UPDATE SET at=excluded.at, "
                 "model=CASE excluded.model WHEN '' THEN model ELSE excluded.model END", uid, dev, look, model, now())
    same = {r["user_id"] for r in await db.all("SELECT DISTINCT user_id FROM devices WHERE dev=? AND dev!='0' AND user_id!=?", dev, uid)}
    alike = {r["user_id"] for r in await db.all("SELECT DISTINCT user_id FROM devices WHERE look=? AND user_id!=?", look, uid)} - same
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
    name = esc(await db.val("SELECT model FROM devices WHERE look=? AND model!='' ORDER BY at DESC LIMIT 1", look) or "")
    for sure in (1, 0):
        if sure in fresh.values():      # shu qurilmadagi hamma akkaunt birga ko'rsatiladi, avval aytilganlari ham
            t, b = await block(f"📱 <b>{name or 'Bitta telefon'}</b>: shu telefonda {len(same) + 1} ta akkaunt birga" if sure else f"📱 <b>{name or 'Modeli noma`lum'}</b>: juda o'xshash telefonlar", [uid, *sorted(same if sure else alike)], uid)
            text.append(t + ("" if sure else "\n⚠️ Aniq dalil emas: ikki odamda bir xil modeldagi telefon bo'lishi mumkin."))
            btn += [x for x in b if x not in btn]
    head = "🕵️ <b>Bitta qurilmadan bir necha akkaunt!</b>" if 1 in fresh.values() else "🕵️ <b>Qurilmasi juda o'xshash akkauntlar</b>"
    for a in ADMIN_IDS:
        await msg.notify(bot, a, "\n\n".join([head, *text, f"<i>{where} aniqlandi. O'yinchilarga bu haqda aytilmadi.</i>"]), kb([[x] for x in btn[:8]] + [[("🕵️ Hamma qurilmalar", "adm_gw:tw")]]))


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
        cz = await db.one("SELECT COUNT(*) n, TOTAL(win - stake) d FROM casino WHERE user_id=?", u)
        if cz["n"]:
            lines.append(f"{'  ' if end == '└' else '│'}   🎰 {cz['n']} ta o'yin, {'+' if cz['d'] > 0 else ''}{game.money(cz['d'])}")
        btn.append((cut(f"👤 {p['gang']}"), f"ap:{u}:view"))
    return "\n".join(lines), btn


async def groups() -> list:
    """Bir necha akkaunt kirgan telefonlar: (aniqmi, modeli, akkauntlar). Avval aniq bittalari, yangisi tepada."""
    out = []
    for col, sure in (("dev", 1), ("look", 0)):
        got = {}
        for r in await db.all(f"SELECT {col} k, user_id, MAX(at) at, MAX(look) look, MAX(model) model FROM devices WHERE {col}!='0' GROUP BY {col}, user_id ORDER BY MIN(at), user_id"):
            got.setdefault(r["k"], []).append(r)
        for rows in sorted(got.values(), key=lambda x: -max(r["at"] for r in x)):
            users = [r["user_id"] for r in rows]
            if len(users) < 2 or not sure and len(users) > GIFT_ALIKE_MAX + 1 or any(set(users) <= set(o[2]) for o in out):
                continue
            name = next((r["model"] for r in rows if r["model"]), "")
            out.append((sure, esc(name) or ("Apple" if rows[0]["look"].startswith("i") else "Android yoki kompyuter"), users))
    return out
