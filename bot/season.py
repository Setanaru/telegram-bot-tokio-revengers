"""🎩 Tokio Doni taxti va 🗓 mavsumlar: ochkolar, rekordlar, chempionlar tarixi, yangi mavsum."""
import logging
import time

from . import bank, book, db, game, girls, heroes, msg, twist, watch
from .config import ADMIN_IDS
from .data import *  # noqa: F401,F403

log = logging.getLogger(__name__)
esc, money, now, num = game.esc, game.money, game.now, game.num
_cache = (0.0, [])


def span(sec) -> str:
    """Kun va soat: «12 kun 5 soat». Bir kundan kam qolsa — soat va daqiqa."""
    d, h = divmod(max(0, int(sec)) // 3600, 24)
    return (f"{d} kun" + (f" {h} soat" if h else "")) if d else game.left(sec)


async def closed() -> bool:
    """Shu mavsum yakunlangan (chempionlar yozilgan), yangisi hali boshlanmagan."""
    return await db.get_setting("season_closed") == str(await game.season_no())


async def score_rows(fresh=False):
    """Mavsum o'rinlari: Tokio Doni birinchi, qolganlar mavsum ochkosi bo'yicha (60 soniya eslab qolinadi)."""
    global _cache
    if not fresh and _cache[0] > time.monotonic():
        return _cache[1]
    rows = await db.all(
        "SELECT p.user_id, p.gang, p.name, p.badge, p.vip_until, p.xp, COALESCE(t.c,0) tc, COALESCE(t.d,0) don, "
        "CAST(COALESCE(m.pw,0) AS INTEGER) pw FROM players p "
        "LEFT JOIN (SELECT owner_id, SUM(special=0) c, SUM(special) d FROM territories GROUP BY owner_id) t ON t.owner_id=p.user_id "
        f"LEFT JOIN (SELECT owner_id, SUM({game.POWER_SQL}) pw FROM members m WHERE secret=0 GROUP BY owner_id) m ON m.owner_id=p.user_id "
        "WHERE p.banned=0")
    crew = await heroes.home_power()
    for r in rows:
        r["pw"] += crew.get(r["user_id"], (0, 0))[1]
        r["score"] = r["xp"] + r["pw"] // SEASON_POWER_DIV + r["tc"] * SEASON_TERR + r["don"] * SEASON_DON
    rows.sort(key=lambda r: (-r["don"], -r["score"], r["user_id"]))
    _cache = (time.monotonic() + 60, rows)
    return rows


async def record(event, limit=1):
    return await db.all("SELECT c.user_id, p.gang, c.n FROM counters c JOIN players p ON p.user_id=c.user_id "
                        "WHERE c.period='all' AND c.event=? AND p.banned=0 ORDER BY c.n DESC, c.user_id LIMIT ?", event, limit)


async def reigns(season, limit=5):
    """Shu mavsumda taxtda eng uzoq o'tirganlar."""
    return await db.all("SELECT user_id, MAX(gang) gang, SUM(COALESCE(until, ?)-since) s, COUNT(*) c FROM don_log WHERE season=? "
                        "GROUP BY user_id ORDER BY s DESC LIMIT ?", now(), season, limit)


async def top_alliance():
    return await db.one("SELECT c.user_id, c.gang, (SELECT COUNT(*) FROM territories t JOIN players k ON k.user_id=t.owner_id "
                        "WHERE k.commander_id=c.user_id) n FROM players c WHERE c.role='qomondon' AND c.banned=0 "
                        "ORDER BY n DESC LIMIT 1")


# ------------------------------------------------------------------ Don
@db.whole
async def ensure_don(bot):
    """Taxt bo'sh yoki Don yo'qolib qolgan bo'lsa, eng kuchli faol to'dani Don qiladi."""
    hq, ts = await game.get_hq(), now()
    active = ts - DON_INACTIVE_DAYS * 86400
    old = hq["owner_id"]
    if old:
        p = await game.get_player(old)
        if p and not p["banned"] and p["last_seen"] > active:
            return
    if game.garrison(hq):       # bosqinchi egallab turibdi: taxt faqat jangda ozod bo'ladi
        return
    if not old and await db.get_setting("throne_free"):      # Takemichi Kisakini ag'dargan: taxt jangda olinmaguncha bo'sh turadi
        return
    if ts < int(await db.get_setting("don_from", 0) or 0) or await game.active_attack_on(hq["id"]):
        return
    cand = await db.all(f"SELECT p.*, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0) pw "
                        "FROM players p WHERE p.banned=0 AND p.last_seen>? AND p.user_id IS NOT ? ORDER BY pw DESC, p.xp DESC, p.user_id",
                        active, old)
    if len(cand) < DON_MIN_PLAYERS:
        return
    crew = await heroes.home_power()        # kuch reytingidagidek: uydagi personajlar ham sanaladi
    cand.sort(key=lambda p: (-p["pw"] - crew.get(p["user_id"], (0, 0))[1], -p["xp"], p["user_id"]))
    await game.enthrone(bot, cand[0]["user_id"], "shahardagi eng kuchli to'da sardori sifatida taxtga o'tirdi")


# ------------------------------------------------------------------ mavsum
@db.tagged("season")
@db.whole
async def close_season(ended) -> str:
    """Mavsum natijalarini tarixga yozadi va e'lon matnini qaytaradi (bir mavsumga bir marta)."""
    if await closed():
        return ""
    n = await game.season_no()
    await db.set_setting("season_closed", n)
    rows = [r for r in await score_rows(fresh=True) if r["score"] > 0][:10]
    save = lambda kind, place, uid, gang, val: db.run(
        "INSERT OR REPLACE INTO season_results(season, kind, place, user_id, gang, val, ended) VALUES(?,?,?,?,?,?,?)",
        n, kind, place, uid, gang, str(val), ended)
    lines = [f"🏁 <b>{n}-MAVSUM YAKUNLANDI!</b>\n"]
    for i, r in enumerate(rows, 1):
        val = ("🎩 Tokio Doni, " if r["don"] else "") + f"{num(r['score'])} ochko"
        await save("top", i, r["user_id"], r["gang"], val)
        lines.append(f"{'🥇🥈🥉'[i - 1] if i <= 3 else f'{i}.'} <b>{esc(r['gang'])}</b> — {val}" + (f" (+{SEASON_VIP_DAYS[i - 1]} kun VIP)" if i <= 3 else ""))
    for r in (await reigns(n, 1)):
        await save("don", 1, r["user_id"], r["gang"], game.left(r["s"]))
        lines.append(f"\n🎩 Eng uzoq Don: {esc(r['gang'])} — {game.left(r['s'])}")
    a = await top_alliance()
    if a and a["n"]:
        await save("ally", 1, a["user_id"], a["gang"], f"{a['n']} ko'cha")
        lines.append(f"🤝 Eng kuchli ittifoq: {esc(a['gang'])}")
    for kind, title in (("kill", "☠️ Eng ko'p dushman yiqitgan"), ("capture", "🏴 Eng ko'p ko'cha olgan")):
        for r in await record(kind):
            await save(kind, 1, r["user_id"], r["gang"], num(r["n"]))
            lines.append(f"{title}: {esc(r['gang'])} — {num(r['n'])}")
    r = await db.one("SELECT user_id, gang, arena FROM players WHERE banned=0 AND arena>1000 ORDER BY arena DESC LIMIT 1")
    if r:
        await save("arena", 1, r["user_id"], r["gang"], r["arena"])
        lines.append(f"🥊 Arena chempioni: {esc(r['gang'])} — {r['arena']}")
    for i, r in enumerate(rows[:3]):
        await game.add_vip(r["user_id"], SEASON_VIP_DAYS[i])
        await db.run("UPDATE players SET medals=substr(medals || '🏆', -8) WHERE user_id=?", r["user_id"])
    return "\n".join(lines) if rows else ""


@db.tagged("season")
@db.whole
async def reset() -> tuple:
    """Hammani noldan boshlaydi: yo hammasi bajariladi, yo hech narsa o'zgarmaydi. (yakunlangan mavsum e'loni, o'yinchilar soni)"""
    ts = now()
    result = await close_season(ts)
    await db.run("UPDATE don_log SET until=? WHERE until IS NULL", ts)
    await db.set_setting("season_no", await game.season_no() + 1)
    await db.set_setting("season_start", ts)
    await db.set_setting("season_end", ts + SEASON_DAYS * 86400)
    await db.set_setting("don_from", ts + DON_START_DELAY_H * 3600)
    await db.set_setting("throne_free", "")
    await db.set_setting("don_decree", "")
    await db.set_setting("don_decree_at", 0)
    await game.set_war(False)
    await db.set_setting("war_until", 0)
    for table in ("members", "attacks", "police", "missions", "invasion", "inv_undo", "market", "sales", "counters", "spies", "invites", "raids", "kisaki_deals", "kisaki_jobs"):
        await db.run(f"DELETE FROM {table}")
    await db.run("DELETE FROM inv_msgs WHERE inv_id>0")           # manfiylari — ketayotgan sovg'a xabarlari
    await db.set_setting("kisaki", "")
    for key in ("night", "twist", "stroll", "stroll_eyes", "trouble", "rally"):
        await db.set_setting(key, "")
    await db.run("DELETE FROM night_votes")
    await db.run("DELETE FROM keep WHERE kind IN ('race','scene')")
    await db.set_setting("saga", "")            # bosqin raqamlari boshidan boshlanadi: eski hikoya yangisiga aralashmasin
    await db.set_setting("saga_out", "")
    await bank.wipe()
    await db.after(twist.remember, {})
    await heroes.wipe()
    await girls.wipe()
    await db.run("DELETE FROM claims WHERE key NOT LIKE 'promo:%'")
    await db.run("UPDATE staff_acts SET undone=3")          # yangi mavsumda eski mukofot qaytarib olinmaydi, bosqin raqamlari ham boshidan boshlanadi
    await db.run("UPDATE territories SET owner_id=NULL, level=CASE special WHEN 1 THEN 5 ELSE 1 END, damage=0, pending=0, "
                 "food_pending=0, barricade_level=0, barricade_hp=0, shield_until=0, weak_until=0, open=0, npc=100, garrison=''")
    await db.run("UPDATE players SET yuan=?, food=?, food_tick=?, beds=?, bikes_eski=0, bikes_kocha=0, bikes_kuchli=0, "
                 "role='sardor', commander_id=NULL, tax_earned=0, betrayals=0, last_work=0, xp=0, week_xp=0, tr_atk=0, tr_def=0, "
                 "arena=1000, nerf='', nerf_until=0, energy=12, energy_at=0, paid_yuan=0, free_capture_at=0, homeless_since=0, comeback_at=0, shield_until=?",
                 START_YUAN, START_FOOD, ts, START_BEDS, ts + NEWBIE_SHIELD_H * 3600)
    players = await db.all("SELECT user_id FROM players WHERE banned=0")
    for p in players:
        t = await game.grant_street(p["user_id"])
        await game.add_members(p["user_id"], "talaba", START_MEMBERS, "guard", t["id"], ts + GUARD_HOURS * 3600)
    await game.set_free_pool(FREE_POOL)
    await watch.new_season()
    await db.set_setting("book_due", f"{await game.season_no() - 1}:0")
    await db.after(forget_scores)
    return result, len(players)


def forget_scores() -> None:
    global _cache
    _cache = (0.0, [])


async def new_season(bot) -> int:
    """Natijalarni saqlab, yangi mavsumni ochadi. Ism, to'da nomi, VIP, belgi, medal va to'lovlar saqlanadi."""
    result, n = await reset()
    if result:
        await msg.group_post(bot, result)
        await msg.broadcast(bot, result)
    text = (f"♻️ <b>{await game.season_no()}-MAVSUM BOSHLANDI!</b>\n\nHamma noldan boshlaydi: 1 ta ko'cha, 4 yigit va teng imkoniyat. Mavsum {SEASON_DAYS} kun davom etadi.\n"
            f"🐣 {NEWBIE_SHIELD_H} soat tinchlik — to'dangizni quring!\n🎩 Birinchi Don {DON_START_DELAY_H} soatdan keyin aniqlanadi.")
    await msg.group_post(bot, text)
    await msg.broadcast(bot, text)
    return n


async def send_book(bot) -> None:
    """Tugagan mavsum kitobi (book_due — mavsum:urinishlar). Bot uni chizayotganda o'chib qolsa, keyingi safar yana uriniladi, jami uch marta."""
    n, k = map(int, (await db.get_setting("book_due") or "0:0").split(":"))
    if n:
        await db.set_setting("book_due", f"{n}:{k + 1}" if k < 2 else "")
        await book.publish(bot, n)
        await db.set_setting("book_due", "")


async def startup(bot=None):
    if not await db.get_setting("season_start"):
        fresh = not await db.val("SELECT COUNT(*) FROM players")
        await db.set_setting("season_start", now())
        await db.set_setting("don_from", now() + DON_START_DELAY_H * 3600 if fresh else 0)
    if not int(await db.get_setting("season_end", 0) or 0):     # muddatsiz boshlangan mavsum: boshlanganidan 1 oy
        end = int(await db.get_setting("season_start")) + SEASON_DAYS * 86400
        await db.set_setting("season_end", end if end > now() + 86400 else now() + SEASON_DAYS * 86400)


async def tick(bot):
    await ensure_don(bot)
    end = int(await db.get_setting("season_end", 0) or 0)

    async def finale(_):
        text = await close_season(end)
        await db.set_setting("book_due", f"{await game.season_no()}:0")
        if text:
            await msg.group_post(bot, text)
            await msg.broadcast(bot, text)
        for a in ADMIN_IDS:
            await msg.notify(bot, a, "🏁 Mavsum muddati tugadi! Top 10 aniqlandi va chempionlar tarixiga yozildi. Hech kimning puli va odamlari o'chirilmadi: "
                                     "o'yin davom etyapti.\n\nHammani noldan boshlatib yangi mavsum ochish uchun: /admin → ♻️ Mavsum.")
    if end and end <= now() and not await closed():
        await db.each("mavsum yakuni", [{"id": end}], finale)
    await send_book(bot)
