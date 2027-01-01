"""📊 Bot statistikasi: bugun kechaga nisbatan, 7 kunlik chiziqlar va oddiy tildagi xulosa."""
import html

from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import db, game, staff, watch
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import level_of, local
from ..ui import bar, grid, show
from .live import earned
from .vip import som

router = Router()
router.callback_query.filter(staff.Allowed())
esc = lambda s: html.escape(str(s), quote=False)
money, num = game.money, game.num
TABS = {"adm_stats": "📊 Umumiy", "adm_stats:p": "👥 O'yinchilar", "adm_stats:g": "🎮 O'yin", "adm_stats:e": "💴 O'yin puli", "adm_stats:s": "💰 Savdo"}
WEEK = ("Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya")
DAY, HOUR = 86400, 3600


def midnight(back=0) -> int:
    """Toshkent vaqti bilan bugungi (yoki back kun oldingi) kun boshi."""
    t = local(game.now())
    return game.now() - t.hour * HOUR - t.minute * 60 - t.second - back * DAY


def versus(n, was) -> str:
    """Kechagi bilan farqi."""
    return f"<b>{num(n)}</b> " + (f"🔺 +{num(n - was)}" if n > was else f"🔻 −{num(was - n)}" if n < was else "▪️ kechagidek")


def pct(a, b) -> int:
    return round(100 * a / b) if b else 0


def chart(values, show_=num) -> str:
    """Oxirgi 7 kun: har kun bitta satr, uzun chiziq — katta son."""
    top, d0 = max(values) or 1, local(game.now()).weekday()
    k = len(values)
    return "\n".join(f"<code>{WEEK[(d0 - (k - 1 - i)) % 7]} {bar(v, top, 10) if v else '▱' * 10}</code> {show_(v)}" + (" ← bugun" if i == k - 1 else "") for i, v in enumerate(values))


async def by_day(sql, *args) -> list:
    """7 kunlik qator. sql: {a} va {b} — kunning boshi va oxiri."""
    return [await db.val(sql.format(a=midnight(i), b=midnight(i) + DAY, ha=midnight(i) // HOUR, hb=midnight(i) // HOUR + 24), *args) or 0 for i in range(6, -1, -1)]


async def between(a, b) -> dict:
    """Asosiy sonlar shu vaqt oralig'ida."""
    clicks = await db.one("SELECT COUNT(DISTINCT f.user_id) c, COALESCE(SUM(f.n),0) n FROM flow f JOIN players p ON p.user_id=f.user_id "
                          "WHERE f.src='~click' AND f.hour>=? AND f.hour<=?", a // HOUR, b // HOUR)
    return {"people": clicks["c"], "clicks": clicks["n"], "new": await db.val("SELECT COUNT(*) FROM players WHERE created>=? AND created<=?", a, b),
            "fights": await db.val(FIGHTS, a, b), "cash": await db.val("SELECT COALESCE(SUM(price),0) FROM orders WHERE status='approved' AND COALESCE(decided_at,created) BETWEEN ? AND ?", a, b)}


# bitta ko'chadagi bir vaqtdagi hamma hujumlar — bitta jang; jangsiz olingan bo'sh ko'cha sanalmaydi
FIGHTS = "SELECT COUNT(DISTINCT territory_id || ':' || fight) FROM attacks WHERE done=1 AND result IS NOT NULL AND result!='free' AND arrive_at BETWEEN ? AND ?"


async def main_page(boss=True) -> str:
    """boss — bosh admin: tushum va to'lovlar faqat unga ko'rinadi."""
    ts, a = game.now(), midnight()
    now_, was = await between(a, ts), await between(a - DAY, ts - DAY)
    total = await db.val("SELECT COUNT(*) FROM players WHERE banned=0")
    week = await db.val("SELECT COUNT(*) FROM players WHERE banned=0 AND last_seen>?", ts - 7 * DAY)
    online = await db.val("SELECT COUNT(*) FROM players WHERE last_seen>?", ts - 900)
    pend = await db.val("SELECT COUNT(*) FROM orders WHERE status='pending'")
    sig = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
    homeless = await db.val("SELECT COUNT(*) FROM players p WHERE banned=0 AND last_seen>? AND NOT EXISTS (SELECT 1 FROM territories t WHERE t.owner_id=p.user_id)", ts - 7 * DAY)
    tips = []
    if was["people"] >= 5:
        d = pct(now_["people"], was["people"]) - 100
        tips.append(f"📈 Bugun odam kechagidan {d}% ko'p" if d >= 10 else f"📉 Bugun odam kechagidan {-d}% kam. Urush yoki festival jonlantiradi" if d <= -10 else "⚖️ Faollik kechagidek")
    if total - week >= max(3, total * .15):
        tips.append(f"💤 {total - week} kishi 7 kundan beri kirmagan. 📢 Xabar → «💤 kirmaganlar» orqali chaqirsa bo'ladi")
    if homeless:
        tips.append(f"🏚 {homeless} faol o'yinchida hudud yo'q. 👥 O'yinchilar → «🏠 Hududsizga ko'cha»")
    if pend and boss:
        tips.append(f"🧾 {pend} ta to'lov tasdiq kutyapti")
    if sig:
        tips.append(f"🚨 {sig} ta ochiq signal bor, Real-time bo'limida ko'ring")
    return (f"📊 <b>BOT STATISTIKASI</b>\n<i>{local(ts).strftime('%d.%m.%Y, soat %H:%M')}</i>\n\n"
            f"👥 Jami: <b>{num(total)}</b> o'yinchi\n🟢 Hozir o'ynayapti: <b>{online}</b>\n📅 7 kunda kirgan: <b>{week}</b> ({pct(week, total)}%)\n\n"
            "<b>Bugun</b> <i>(kecha shu paytga nisbatan)</i>\n"
            f"🙋 O'ynaganlar: {versus(now_['people'], was['people'])}\n🆕 Yangi kelganlar: {versus(now_['new'], was['new'])}\n"
            f"👆 Tugma bosishlar: {versus(now_['clicks'], was['clicks'])}\n⚔️ Janglar: {versus(now_['fights'], was['fights'])}\n"
            + (f"💰 Tushum: <b>{som(now_['cash'])}</b> (kecha {som(was['cash'])})\n" if boss else "") + "\n"
            "<b>💡 Xulosa</b>\n" + ("\n".join(tips) or "✅ Hammasi joyida, qiladigan ish yo'q."))


async def people_page() -> str:
    ts = game.now()
    total = await db.val("SELECT COUNT(*) FROM players WHERE banned=0") or 0
    seen = lambda a, b: db.val("SELECT COUNT(*) FROM players WHERE banned=0 AND last_seen>? AND last_seen<=?", ts - b * DAY, ts - a * DAY)
    groups = [("🟢 24 soat ichida", await seen(-1, 1)), ("🟡 1–3 kun oldin", await seen(1, 3)), ("🟠 3–7 kun oldin", await seen(3, 7)), ("🔴 7 kundan oldin", await seen(7, 99999))]
    days = await by_day("SELECT COUNT(DISTINCT f.user_id) FROM flow f JOIN players p ON p.user_id=f.user_id WHERE f.src='~click' AND f.hour>={ha} AND f.hour<{hb}")
    new = await by_day("SELECT COUNT(*) FROM players WHERE created>={a} AND created<{b}")
    fresh = await db.one("SELECT COUNT(*) c, COALESCE(SUM(last_seen>created+86400),0) k FROM players WHERE created BETWEEN ? AND ?", ts - 30 * DAY, ts - 2 * DAY)
    levels = [level_of(r["xp"]) for r in await db.all("SELECT xp FROM players WHERE banned=0")]
    steps = ((1, 5), (6, 10), (11, 20), (21, 40), (41, MAX_PLAYER_LEVEL))
    hours = {r["h"]: r["c"] for r in await db.all("SELECT (hour+5)%24 h, COUNT(*) c FROM flow WHERE src='~click' AND hour>? GROUP BY h", ts // HOUR - 7 * 24)}
    best = sorted(sorted(hours, key=lambda h: -hours[h])[:3])
    refs = await db.val("SELECT COUNT(*) FROM referrals r JOIN players p ON p.user_id=r.user_id")
    return ("👥 <b>O'YINCHILAR</b>\n\n<b>Oxirgi marta qachon kirgan</b>\n" + "\n".join(f"{t}: <b>{n}</b> ({pct(n, total)}%)" for t, n in groups)
            + "\n\n<b>Har kuni nechta odam o'ynagan</b>\n" + chart(days) + "\n\n<b>Har kuni nechta yangi odam kelgan</b>\n" + chart(new)
            + (f"\n\n🔁 Yangi kelganlardan ertasiga ham o'ynagani: <b>{pct(fresh['k'], fresh['c'])}%</b> ({fresh['c']} kishidan {fresh['k']} tasi)" if fresh["c"] else "")
            + f"\n📨 Do'st taklifi bilan kelgan: <b>{refs}</b>"
            + ("\n⏰ Eng gavjum soatlar: <b>" + ", ".join(f"{h:02d}:00" for h in best) + "</b> — urush va e'lonni shu paytga qo'ying" if best else "")
            + "\n\n<b>Darajalari</b>\n" + "\n".join(f"✨ {a}–{b}: {sum(a <= x <= b for x in levels)} kishi" for a, b in steps)
            + f"\n\n⛔ Bloklangan: {await db.val('SELECT COUNT(*) FROM players WHERE banned=1')}")


async def game_page() -> str:
    ts = game.now()
    fights = await by_day(FIGHTS.replace("? AND ?", "{a} AND {b}-1"))
    owned, all_ = await db.val("SELECT COUNT(*) FROM territories WHERE owner_id IS NOT NULL"), await db.val("SELECT COUNT(*) FROM territories WHERE owner_id IS NOT NULL OR open=1 OR special=1")
    men = game.count_members(await db.all("SELECT type FROM members"))
    keys = [k for k, v in watch.GAINS.items() if v[1] == "earn"]
    used = await db.all(f"SELECT src, COUNT(DISTINCT user_id) c FROM flow WHERE hour>? AND n>0 AND src IN ({','.join('?' * len(keys))}) GROUP BY src ORDER BY c DESC", ts // HOUR - 7 * 24, *keys)
    don = await game.get_player((await game.get_hq())["owner_id"] or 0)
    tops = await db.all("SELECT p.gang, SUM(c.n) n FROM counters c JOIN players p ON p.user_id=c.user_id WHERE c.event='battle_win' AND c.period>=? AND c.period LIKE 'd:%' AND p.boss=0 "
                        "GROUP BY c.user_id ORDER BY n DESC LIMIT 3", "d:" + local(ts - 6 * DAY).strftime("%Y-%m-%d"))
    people = await db.val("SELECT COUNT(DISTINCT f.user_id) FROM flow f JOIN players p ON p.user_id=f.user_id WHERE f.src='~click' AND f.hour>?", ts // HOUR - 7 * 24)
    return ("🎮 <b>O'YIN</b>\n\n<b>Har kungi janglar</b>\n" + chart(fights)
            + f"\n\n🏍 Hozir yo'lda yoki jangda: {await db.val('SELECT COUNT(*) FROM attacks WHERE done=0')} ta hujum\n🎩 Don: {esc(don['gang']) if don else '''yo'q'''}\n"
            f"🗺 Egali hududlar: <b>{owned}</b>/{all_} ({pct(owned, all_)}%)\n👥 Hamma to'dalardagi odamlar: <b>{num(sum(men.values()))}</b>\n    {game.count_str(men)}"
            + "\n\n<b>🥇 7 kunda eng ko'p jang yutganlar</b>\n" + ("\n".join(f"{'🥇🥈🥉'[i]} {esc(r['gang'])} — {r['n']} ta" for i, r in enumerate(tops)) or "Hali jang bo'lmagan.")
            + "\n\n<b>7 kunda nimani ko'p o'ynashgan</b>\n<i>har 100 o'yinchidan nechtasi mukofot olgan</i>\n"
            + ("\n".join(f"{watch.title(r['src'])}: {min(100, pct(r['c'], people))}" for r in used[:10]) or "—"))


async def economy_page() -> str:
    total = await db.one("SELECT COALESCE(SUM(yuan),0) y, COALESCE(SUM(safe),0) s, COUNT(*) c FROM players WHERE banned=0 AND boss=0")
    dep = await db.val("SELECT COALESCE(SUM(amount),0) FROM bank WHERE kind='dep'")
    debt = await db.one("SELECT COUNT(*) c, COALESCE(SUM(due),0) s, COALESCE(SUM(late>0),0) l FROM bank WHERE kind='loan'")
    rows = await earned(24)
    made = sum(r["y"] for r in rows)
    spent = await db.val("SELECT COALESCE(SUM(yout),0) FROM flow WHERE hour>? AND src NOT IN ('loan','dep','admin','season','market','watch')", game.now() // HOUR - 24)
    rich = await db.all("SELECT gang, yuan+safe m FROM players WHERE banned=0 AND boss=0 ORDER BY m DESC LIMIT 5")
    all_ = total["y"] + total["s"] + dep
    mood = ("Hali ma'lumot kam." if made < 1000 else "⚠️ Pul tez ko'payyapti: narxlar arzonlashib ketadi." if made > spent * 1.6 else
            "⚠️ Sarf topishdan ko'p: o'yinchilar kambag'allashyapti." if spent > made * 1.6 else "✅ Topish va sarflash muvozanatda.")
    return (f"💴 <b>O'YIN PULI</b>\n\n🏦 O'yinchilarda jami: <b>{money(all_)}</b>\n    👛 qo'lida {money(total['y'])}\n    🔐 safeda {money(total['s'])}\n    📈 omonatda {money(dep)}\n"
            f"🙂 Bir kishiga o'rtacha: {money(all_ // max(1, total['c']))}\n💳 Bankdan qarzdorlar: {debt['c']} ta — {money(debt['s'])}" + (f", muddati o'tgani {debt['l']} ta" if debt["l"] else "")
            + f"\n\n<b>Oxirgi 24 soat</b>\n➕ Topishdi: <b>{money(made)}</b>\n➖ Sarflashdi: <b>{money(spent)}</b>\n{mood}\n\n<b>Pul asosan qayerdan keldi</b>\n"
            + ("\n".join(f"• {watch.title(r['src'])}: {money(r['y'])} ({pct(r['y'], made)}%)" for r in rows[:5]) or "—")
            + "\n\n<b>Eng boylar</b>\n" + "\n".join(f"{i}. {esc(r['gang'])} — {money(r['m'])}" for i, r in enumerate(rich, 1)))


async def sales_page() -> str:
    ts, at = game.now(), "COALESCE(decided_at,created)"
    ok = "FROM orders WHERE status='approved' AND price>0"
    part = lambda a: db.one(f"SELECT COUNT(*) c, COALESCE(SUM(price),0) s {ok} AND {at}>=?", a)
    rows = [("Bugun", await part(midnight())), ("7 kun", await part(midnight(6))), ("30 kun", await part(ts - 30 * DAY)), ("Hammasi", await part(0))]
    days = await by_day(f"SELECT COALESCE(SUM(price),0) {ok} AND {at}>={{a}} AND {at}<{{b}}")
    packs = await db.all(f"SELECT pack, COUNT(*) c, SUM(price) s {ok} GROUP BY pack ORDER BY s DESC LIMIT 8")
    buyers = await db.val(f"SELECT COUNT(DISTINCT user_id) {ok}")
    total = await db.val("SELECT COUNT(*) FROM players")
    best = await db.all("SELECT COALESCE(p.gang,'?') gang, SUM(o.price) s FROM orders o LEFT JOIN players p ON p.user_id=o.user_id WHERE o.status='approved' AND o.price>0 "
                        "GROUP BY o.user_id ORDER BY s DESC LIMIT 5")
    all_ = rows[-1][1]
    return ("💰 <b>SAVDO</b> <i>(haqiqiy pul)</i>\n\n" + "\n".join(f"{t}: <b>{som(r['s'])}</b> — {r['c']} ta pack" for t, r in rows)
            + "\n\n<b>Har kungi tushum</b>\n" + chart(days, som)
            + f"\n\n🛍 Xaridorlar: <b>{buyers}</b> kishi (har 100 o'yinchidan {pct(buyers, total)} tasi)\n🧾 O'rtacha xarid: {som(all_['s'] // all_['c']) if all_['c'] else som(0)}\n"
            f"👑 Hozir VIP: {await db.val('SELECT COUNT(*) FROM players WHERE vip_until>?', ts)} kishi\n"
            f"⏳ Tasdiq kutyapti: {await db.val('''SELECT COUNT(*) FROM orders WHERE status='pending' ''')}   ❌ Rad etilgan: {await db.val('''SELECT COUNT(*) FROM orders WHERE status='rejected' ''')}"
            + "\n\n<b>Qaysi pack ko'p sotildi</b>\n" + ("\n".join(f"• {ALL_PACKS[r['pack']]['title'] if r['pack'] in ALL_PACKS else esc(r['pack'])}: {r['c']} ta — {som(r['s'])}" for r in packs) or "Hali sotuv yo'q.")
            + ("\n\n<b>Eng ko'p xarid qilganlar</b>\n" + "\n".join(f"{i}. {esc(r['gang'])} — {som(r['s'])}" for i, r in enumerate(best, 1)) if best else ""))


PAGES = {"adm_stats": main_page, "adm_stats:p": people_page, "adm_stats:g": game_page, "adm_stats:e": economy_page, "adm_stats:s": sales_page}


@router.callback_query(F.data.in_(PAGES))
async def cb_stats(cb: CallbackQuery):
    await watch.pulse()             # hali yozilmagan bosishlar ham hisobga kirsin
    boss = cb.from_user.id in ADMIN_IDS
    text = await (main_page(boss) if cb.data == "adm_stats" else PAGES[cb.data]())
    more = {"adm_stats:e": [("💹 Batafsil", "rt:e")], "adm_stats:s": [("🧾 To'lovlar", "adm_orders"), ("🗒 Tarix", "adm_ordh")], "adm_stats:p": [("👥 Ro'yxat", "adm_list:0"), ("⛔ Bloklanganlar", "adm_bl:0")]}.get(cb.data, [])
    await show(cb, text, grid([(("• " if k == cb.data else "") + t, k) for k, t in TABS.items() if boss or k != "adm_stats:s"]) + grid(more) + [[("🔄 Yangilash", cb.data), ("🛠 Admin panel", "adm")]])
