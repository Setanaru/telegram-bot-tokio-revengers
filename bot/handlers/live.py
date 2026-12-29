"""📡 Real-time view game — admin sahifalari: jonli lenta, o'sish, iqtisod, signallar va bo'limlarni yopish."""
import asyncio
import html
import time
from contextlib import suppress

from aiogram import F, Router
from aiogram.exceptions import TelegramRetryAfter
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from .. import db, game, watch
from ..config import ADMIN_IDS
from ..progress import level_of, local
from ..ui import alert, cut, grid, homeward, kb, show

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS), F.chat.type == "private")
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))
esc, money, num = lambda s: html.escape(str(s), quote=False), game.money, game.num
REFRESH_SEC, REFRESH_N = 5, 60         # 5 soniyada bir, 5 daqiqa davomida
HOME = [("📡 Jonli kuzatuv", "rt"), ("🛠 Admin panel", "adm")]
WAVE = "▁▂▃▄▅▆▇█"
KINDS = {"limit": "Qoida buzilgan", "err": "Botda xato", "fix": "Tuzatildi", "grow": "Jadal o'sish", "sale": "Shubhali savdo",
         "robot": "Avto-bosuvchi", "night": "Uxlamayapti", "income": "Daromad ko'p", "goods": "Tekin odam", "streets": "Ko'p hudud"}


def clock(ts) -> str:
    return local(ts).strftime("%H:%M:%S")


def signed(n) -> str:
    return ("+" if n >= 0 else "−") + money(abs(n))


async def log(admin_id, text):
    await db.run("INSERT INTO admin_log(admin_id, text, created) VALUES(?,?,?)", admin_id, text, game.now())


async def gangs(ids) -> dict:
    ids = list(set(ids))
    return {r["user_id"]: esc(r["gang"]) for r in await db.all(
        f"SELECT user_id, gang FROM players WHERE user_id IN ({','.join('?' * len(ids))})", *ids)} if ids else {}


async def earned(hours) -> list:
    """Oxirgi soatlarda ishlab topilgan pul, manbalar bo'yicha (o'tkazma va sovg'alarsiz)."""
    keys = [k for k, v in watch.GAINS.items() if v[1] == "earn"]
    return await db.all(f"SELECT src, SUM(yin) y, SUM(n) n FROM flow WHERE hour>? AND src IN ({','.join('?' * len(keys))}) "
                        "GROUP BY src HAVING y>0 ORDER BY y DESC", game.now() // 3600 - hours, *keys)


async def activity(hour) -> str:
    """24 soatlik faollik: har soatda nechta odam o'ynagan. Oxirgi ustun — hali tugamagan shu soat."""
    per = {r["hour"]: r for r in await db.all("SELECT hour, COUNT(*) people, SUM(n) clicks FROM flow WHERE src='~click' AND hour>? AND hour<=? GROUP BY hour", hour - 24, hour)}
    line = [per[h]["people"] if h in per else 0 for h in range(hour - 23, hour + 1)]
    top = max(line)
    if not top:
        return "👥 <b>Faollik, 24 soat</b>\nHali ma'lumot yig'ilmagan."
    at = lambda i: f"{local((hour - 23 + i) * 3600):%H}"
    wave = "".join(WAVE[-(-v * 7 // top)] for v in line)
    busy, calm = line.index(top), min(range(23), key=lambda i: line[i])
    return (f"👥 <b>Faollik, 24 soat</b> <i>(har ustun 1 soat)</i>\n<code>{wave}\n{''.join(at(i).ljust(6) for i in range(0, 24, 6)).rstrip()}</code>\n"
            f"🔺 Eng gavjum: {at(busy)}:00 da {top} kishi, {num(per[hour - 23 + busy]['clicks'])} bosish\n🔻 Eng tinch: {at(calm)}:00 da {line[calm]} kishi\n"
            f"⏱ Shu soatda: {line[-1]} kishi")


# ------------------------------------------------------------------ jonli sahifa
async def live_text(running=True) -> str:
    await watch.pulse()
    ts = time.time()
    online = sum(1 for q in watch.CLICKS.values() if q and q[-1] > ts - 300)
    clicks = sum(1 for q in watch.CLICKS.values() for t in q if t > ts - 60)
    hour = game.now() // 3600
    spent = await db.val("SELECT SUM(yout) FROM flow WHERE hour>? AND src NOT IN ('loan','dep','admin','season','market','watch')", hour - 1) or 0
    top = await earned(1)
    made = sum(r["y"] for r in top)
    war = await db.val("SELECT COUNT(*) FROM attacks WHERE done=0")
    sig = await db.all("SELECT level, COUNT(*) c FROM signals WHERE done=0 GROUP BY level")
    feed = list(watch.FEED)[-10:][::-1]
    names = await gangs(f[1] for f in feed)
    closed = [s for (u, s) in watch.LOCKS if u == 0 and watch.locked(0, s)]
    return ("📡 <b>REAL-TIME VIEW GAME</b>\n" + ("🔴 jonli" if running else "⏸ to'xtagan") + f" · {clock(ts)}\n\n"
            f"🟢 Hozir o'ynayapti: <b>{online}</b>   👆 {clicks} bosish/daqiqa\n⚔️ Yo'ldagi hujumlar: {war}\n"
            f"💴 Shu soatda: +{money(made)} topildi, −{money(spent)} sarflandi\n"
            "🚨 Ochiq signallar: " + (", ".join(f"{r['level']} {r['c']}" for r in sig) or "yo'q ✅")
            + (f"\n🔒 Yopilgan: {', '.join(watch.title(s) for s in closed)}" if closed else "")
            + ("\n\n<b>Shu soatda pul qayerdan kelyapti</b>\n" + "\n".join(f"• {watch.title(r['src'])}: {money(r['y'])} ({r['n']} marta)" for r in top[:4]) if top else "")
            + "\n\n" + await activity(hour)
            + "\n\n<b>So'nggi harakatlar</b>\n" + ("\n".join(f"<code>{clock(at)}</code> {names.get(u, '?')}: {t}" for at, u, t in feed) or "Hozircha jim."))


def live_rows(sig, running=True):
    return [[(f"🚨 Signal {sig}", "rt:a:0"), ("📈 O'sish", "rt:g:24"), ("💹 Iqtisod", "rt:e")],
            [("🔒 Bo'limlar", "rt:l"), ("🩺 Tekshirish", "rt:chk"), ("⚙️ Sozlama", "rt:s")],
            [("🔄 Yangilash" if running else "▶️ Davom etish", "rt"), ("🛠 Admin panel", "adm")]]


async def live_page(running=True):
    return await live_text(running), live_rows(await db.val("SELECT COUNT(*) FROM signals WHERE done=0"), running)


async def keep_live(bot, chat_id, message_id, uid):
    """Xabarni joyida yangilab turadi. Admin boshqa tugmani bossa yoki 5 daqiqa o'tsa to'xtaydi."""
    try:
        for i in range(1, REFRESH_N + 1):
            await asyncio.sleep(REFRESH_SEC)
            text, rows = await live_page(i < REFRESH_N)
            try:
                await bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, reply_markup=kb(homeward("rt", rows, uid)))
            except TelegramRetryAfter as e:
                await asyncio.sleep(e.retry_after)
            except Exception as e:
                if "not modified" not in str(e):
                    return          # xabar o'chirilgan yoki almashtirilgan
    finally:
        if watch.LIVE.get(uid) is asyncio.current_task():
            watch.LIVE.pop(uid, None)


def start_live(bot, chat_id, message_id, uid):
    watch.stop_live(uid)
    watch.LIVE[uid] = asyncio.create_task(keep_live(bot, chat_id, message_id, uid))


@router.callback_query(F.data == "rt")
async def cb_live(cb: CallbackQuery):
    await show(cb, *await live_page())
    if getattr(cb.message, "text", "eski"):         # rasmli xabar o'rniga yangisi chiqadi, uning raqamini bilmaymiz
        start_live(cb.bot, cb.message.chat.id, cb.message.message_id, cb.from_user.id)


@router.message(Command("live"))
async def cmd_live(msg: Message):
    text, rows = await live_page()
    m = await msg.answer(text, reply_markup=kb(rows))
    start_live(msg.bot, m.chat.id, m.message_id, msg.from_user.id)


# ------------------------------------------------------------------ o'sish
@router.callback_query(F.data.regexp(r"^rt:g:(1|24|168)$"))
async def cb_growth(cb: CallbackQuery):
    h = int(cb.data[5:])
    await watch.pulse()
    rows = await watch.growth(h)
    name = {1: "1 soat", 24: "24 soat", 168: "7 kun"}
    lines = [f"{i}. <b>{esc(r['gang'])}</b> {signed(r['up'])}\n    👥 {r['people']:+d}   💪 {r['power']:+d}   ✨ {r['xp']:+d}   💰 jami {money(r['worth'])}"
             for i, r in enumerate(rows[:10], 1)]
    await show(cb, f"📈 <b>Kim o'syapti — oxirgi {name[h]}</b>\n\n" + ("\n".join(lines) or "Hali ma'lumot yig'ilmagan. Birinchi natija bir soatdan keyin chiqadi.")
               + "\n\n<i>Boylik = pul, safe va omonat + odam + mototsikl + ko'chalar qiymati − qarz. Admin sovg'asi, promokod va packlar hisobga olinmaydi.</i>",
               [[(("• " if k == h else "") + v, f"rt:g:{k}") for k, v in name.items()]]
               + grid([(cut(f"{i}. {r['gang']}"), f"rt:p:{r['user_id']}") for i, r in enumerate(rows[:10], 1)]) + [HOME])


@router.callback_query(F.data.startswith("rt:p:"))
async def cb_player(cb: CallbackQuery):
    uid = int(cb.data[5:])
    await watch.pulse()
    p, st = await game.get_player(uid), (await watch.state()).get(uid)
    if not p:
        await alert(cb, "O'yinchi topilmadi.")
        return
    ups = []
    for h, name in ((1, "1 soat"), (24, "24 soat"), (168, "7 kun")):
        r = next((x for x in await watch.growth(h) if x["user_id"] == uid), None)
        if r:
            ups.append(f"• {name}: {signed(r['up'])}, 👥 {r['people']:+d}, 💪 {r['power']:+d}")
    got, spent = await watch.sources(uid), await watch.sources(uid, col="yout")
    q = watch.CLICKS.get(uid, ())
    hours = await db.val("SELECT COUNT(*) FROM flow WHERE user_id=? AND src='~click' AND hour>?", uid, game.now() // 3600 - 24)
    sigs = await db.all("SELECT * FROM signals WHERE user_id=? ORDER BY last DESC LIMIT 4", uid)
    locks = [s for (u, s) in watch.LOCKS if u == uid and watch.locked(uid, s)]
    feed = [f for f in watch.FEED if f[1] == uid][-5:][::-1]
    body = [f"📡 <b>{esc(p['gang'])}</b> — kuzatuv\n",
            (f"💰 Boylik: {money(st['worth'])} (pul {money(st['money'])})\n👥 {st['people']} kishi   💪 {num(st['power'])}   🗺 {st['streets']} ko'cha\n"
             f"⏱ Hududlari soatiga {money(st['rate'])} beradi" if st else "⛔ Bloklangan") + f"\n✨ {level_of(p['xp'])}-daraja",
            "\n<b>O'sishi</b>\n" + ("\n".join(ups) or "Hali ma'lumot kam."),
            "\n<b>24 soatda pul qayerdan keldi</b>\n" + ("\n".join(f"• {watch.title(r['src'])}: {money(r['y'])} ({r['n']} marta)" for r in got[:7]) or "—"),
            "\n<b>Nimaga sarfladi</b>\n" + ("\n".join(f"• {watch.title(r['src'])}: {money(r['y'])}" for r in spent[:5]) or "—"),
            f"\n👆 Oxirgi 10 daqiqada {sum(1 for t in q if t > time.time() - 600)} bosish, 24 soatning {hours} soatida o'ynagan"]
    if feed:
        body.append("\n<b>So'nggi harakatlari</b>\n" + "\n".join(f"<code>{clock(at)}</code> {t}" for at, _, t in feed))
    if locks:
        body.append("\n🔒 Unga yopilgan: " + ", ".join(watch.title(s) for s in locks))
    await show(cb, "\n".join(body),
               grid([(f"{s['level']} {KINDS.get(s['kind'], s['kind'])}" + (" ✅" if s["done"] else ""), f"rt:al:{s['id']}") for s in sigs])
               + grid([(f"🔓 Ochish: {LOCK_BTN.get(s, watch.title(s))}", f"rt:u:{uid}:{s}") for s in locks])
               + [[("🪪 O'yinchi kartasi", f"ap:{uid}:view"), ("🔄 Yangilash", f"rt:p:{uid}")], HOME])


# ------------------------------------------------------------------ iqtisod
@router.callback_query(F.data == "rt:e")
async def cb_economy(cb: CallbackQuery):
    await watch.pulse()
    rows, hour = await earned(24), game.now() // 3600
    made = sum(r["y"] for r in rows)
    out = await db.all("SELECT src, SUM(yout) y FROM flow WHERE hour>? AND src NOT IN ('loan','dep','admin','season','market','watch') "
                       "GROUP BY src HAVING y>0 ORDER BY y DESC", hour - 24)
    spent = sum(r["y"] for r in out)
    cash = sorted((s["money"] for s in (await watch.state()).values()), reverse=True)
    total, k = sum(cash), max(1, len(cash) // 10)
    past = await db.one("SELECT SUM(money) m, hour FROM snap WHERE hour>=? AND hour<? GROUP BY hour ORDER BY hour LIMIT 1", hour - 24, hour)
    share = 100 * sum(cash[:k]) // total if total else 0
    left = made - spent
    await show(cb, "💹 <b>Iqtisod — oxirgi 24 soat</b>\n\n"
               f"➕ Topildi: {money(made)}\n➖ Sarflandi: {money(spent)}\n⚖️ Farqi: {signed(left)}"
               + (" — pul ko'payyapti" if left > made * .4 and made > 5000 else "") + "\n\n"
               f"🏦 O'yinchilardagi jami pul: {money(total)}" + (f" ({hour - past['hour']} soat oldin {money(past['m'])})" if past else "")
               + f"\n👑 Eng boy {k} kishida: {share}%\n🙂 O'rtadagi o'yinchida: {money(cash[len(cash) // 2]) if cash else 0}\n\n<b>Pul qayerdan keldi</b>\n"
               + ("\n".join(f"• {watch.title(r['src'])}: {money(r['y'])} ({r['y'] * 100 // made}%)" for r in rows[:12]) or "—")
               + "\n\n<b>Nimaga ketdi</b>\n" + ("\n".join(f"• {watch.title(r['src'])}: {money(r['y'])}" for r in out[:10]) or "—"),
               [[("🔄 Yangilash", "rt:e")], HOME])


# ------------------------------------------------------------------ signallar
@router.callback_query(F.data.regexp(r"^rt:(a|h):\d+$"))
async def cb_signals(cb: CallbackQuery):
    _, tab, page = cb.data.split(":")
    page, done = int(page), int(tab == "h")
    rows = await db.all("SELECT s.*, p.gang FROM signals s LEFT JOIN players p ON p.user_id=s.user_id WHERE s.done=? "
                        "ORDER BY s.last DESC LIMIT 9 OFFSET ?", done, page * 8)
    nav = ([("◀️", f"rt:{tab}:{page - 1}")] if page else []) + ([("▶️", f"rt:{tab}:{page + 1}")] if len(rows) > 8 else [])
    some = list(enumerate(rows[:8], page * 8 + 1))
    await show(cb, ("✅ <b>Hal qilingan signallar</b>" if done else "🚨 <b>Ochiq signallar</b>") + "\n\n"
               + ("\n".join(f"{i}. {r['level']} {KINDS.get(r['kind'], r['kind'])}" + (f" · {esc(r['gang'])}" if r["gang"] else "") + (f" ×{r['n']}" if r["n"] > 1 else "")
                            + f" · {game.left(game.now() - r['last'])} oldin" for i, r in some)
                  + "\n\n🔴 xato yoki hiyla   🟠 shubhali   📈 jadal o'sish   🔧 avtomatik tuzatilgan\n👇 Batafsil: raqamini bosing" if rows else "Hech narsa yo'q — hammasi joyida ✅"),
               grid([(f"{i} {r['level']}", f"rt:al:{r['id']}") for i, r in some], 4)
               + [nav, [("🚨 Ochiqlari", "rt:a:0") if done else ("✅ Hal qilinganlari", "rt:h:0")]
                  + ([] if done or not rows else [("🧹 Hammasini yopish", "rt:aa")]), HOME])


@router.callback_query(F.data == "rt:aa")
async def cb_close_all(cb: CallbackQuery):
    n = await db.change("UPDATE signals SET done=1 WHERE done=0 AND kind NOT IN ('limit','income','goods')")
    rest = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
    await alert(cb, f"{n} ta signal yopildi." + (f" Pulga tegishli {rest} tasini bittalab hal qiling." if rest else ""))
    await show(cb, *await live_page())


async def signal_page(sid):
    s = await db.one("SELECT * FROM signals WHERE id=?", sid)
    if not s:
        return "Signal topilmadi.", [HOME]
    uid, src = s["user_id"], watch.LOCK_OF.get(s["src"], s["src"])
    text = (f"{s['level']} {s['text']}\n\n🕒 Birinchi: {local(s['at']).strftime('%d.%m %H:%M')}, oxirgi: {local(s['last']).strftime('%d.%m %H:%M')}"
            f"\n🔁 Necha marta: {s['n']}")
    if s["kind"] in watch.CHECKED:
        text += f"\n💸 Ortiqcha: {money(s['yuan'])}" + (f", {s['food']} 🍙" if s["food"] else "") \
                + f"\n↩️ Qaytarib olingan: {money(s['took_yuan'])}" + (f", {s['took_food']} 🍙" if s["took_food"] else "")
    if s["done"]:
        text += "\n\n✅ Hal qilingan"
    a = lambda act: f"rt:x:{sid}:{act}"
    rows = []
    if s["kind"] in watch.CHECKED and not s["done"]:
        if s["yuan"] > s["took_yuan"] or s["food"] > s["took_food"]:
            rows.append([("💸 Ortiqchasini qaytarib olish", a("take"))])
        rows.append([("✅ Ha, xato edi", a("done")), ("↩️ Xato emas", a("undo"))])
        text += "\n\n✅ — signalni yopish, ↩️ — olinganini o'yinchiga qaytarish"
    elif not s["done"]:
        rows.append([("✅ Ko'rdim, yopish", a("done"))])
    if src in watch.LOCKABLE:
        if uid:
            rows.append([(f"🔓 Unga ochish: {watch.title(src)}", a("open")) if (uid, src) in watch.LOCKS and watch.locked(uid, src)
                         else (f"🔒 Unga yopish: {watch.title(src)}", a("lock"))])
        rows.append([(f"🔓 Hammaga ochish: {watch.title(src)}", a("aopen")) if watch.locked(0, src)
                     else (f"🚧 Hammaga yopish: {watch.title(src)}", a("alock"))])
    if s["trace"]:
        rows.append([("📄 Xatoning to'liq matni", f"rt:tr:{sid}")])
    if uid:
        rows.append([("📡 O'yinchi kuzatuvi", f"rt:p:{uid}"), ("🪪 Kartasi", f"ap:{uid}:view")])
    return text, rows + [[("🚨 Signallar", "rt:a:0")] + HOME[:1]]


@router.callback_query(F.data.regexp(r"^rt:al:\d+$"))
async def cb_signal(cb: CallbackQuery):
    await show(cb, *await signal_page(int(cb.data[6:])))


@router.callback_query(F.data.regexp(r"^rt:tr:\d+$"))
async def cb_trace(cb: CallbackQuery):
    sid = int(cb.data[6:])
    trace = await db.val("SELECT trace FROM signals WHERE id=?", sid) or "—"
    await show(cb, "📄 <b>Xatoning to'liq matni</b>\nDasturchiga shuni yuboring:\n\n<pre>" + esc(trace[-2800:])[-3600:].split("\n", 1)[-1] + "</pre>",
               [[("⬅️ Orqaga", f"rt:al:{sid}")], HOME])


@router.callback_query(F.data.regexp(r"^rt:x:\d+:(take|done|undo|lock|open|alock|aopen)$"))
async def cb_act(cb: CallbackQuery):
    _, _, sid, act = cb.data.split(":")
    sid, me = int(sid), cb.from_user.id
    s = await db.one("SELECT * FROM signals WHERE id=?", sid)
    if not s:
        return
    uid, src, who = s["user_id"], watch.LOCK_OF.get(s["src"], s["src"]), await watch.gang(s["user_id"])
    if act == "take" and s["kind"] in watch.CHECKED and not s["done"]:
        y, f = await watch.take_back(sid)
        await log(me, f"{html.unescape(who)}: ortiqcha {y} ¥, {f} oziq qaytarib olindi ({src})")
        if y or f:
            await game.notify(cb.bot, uid, f"ℹ️ Texnik xato tufayli ortiqcha berilgan {money(y)}" + (f" va {f} 🍙" if f else "") + " qaytarib olindi.")
        await alert(cb, f"Qaytarib olindi: {money(y)}, {f} 🍙" if y or f else "O'yinchida qaytarib oladigan pul qolmagan.")
    elif act == "done":
        await db.run("UPDATE signals SET done=1 WHERE id=?", sid)
    elif act == "undo" and s["kind"] in watch.CHECKED and not s["done"]:
        await watch.give_back(sid)
        await log(me, f"{html.unescape(who)}: «xato emas» — {s['took_yuan']} ¥, {s['took_food']} oziq qaytarildi ({src})")
        if s["took_yuan"] or s["took_food"]:
            await game.notify(cb.bot, uid, f"✅ Admin tekshirdi: hammasi joyida. {money(s['took_yuan'])}"
                              + (f" va {s['took_food']} 🍙" if s["took_food"] else "") + " qaytarildi, bo'lim ochildi. Uzr!")
    elif src in watch.LOCKABLE and act in ("lock", "open", "alock", "aopen"):
        target = 0 if act[0] == "a" else uid
        await (watch.set_lock(target, src, 0 if not target else watch.LOCK_H) if act.endswith("lock") else watch.unlock(target, src))
        await log(me, f"{watch.title(src)}: {'hammaga' if not target else html.unescape(who)} {'yopildi' if act.endswith('lock') else 'ochildi'}")
    await show(cb, *await signal_page(sid))


# ------------------------------------------------------------------ bo'limlar, sozlama, qo'lda tekshirish
# bo'limning tugmadagi qisqa nomi
LOCK_BTN = {k: watch.title(k) for k in watch.LOCKABLE} | {
    "income": "💴 Daromad", "gift": "🎁 Sovg'a", "street": "🌃 Ko'cha", "race": "🏁 Poyga", "vipday": "👑 VIP sovg'a", "food": "🍙 Oziq", "market": "🏘 Savdo",
    "recruit": "👥 Yollash", "build": "🏗 Qurilish", "attack": "🏍 Hujum", "inv": "🚨 Bosqin", "rename": "✏️ Nom"}


async def locks_page():
    shut = [s for s in watch.LOCKABLE if watch.locked(0, s)]
    btn = [("🔒 " + LOCK_BTN[s].split(" ", 1)[1] if s in shut else LOCK_BTN[s], f"rt:k:{s}") for s in watch.LOCKABLE]
    return ("🔒 <b>Bo'limlarni yopish</b>\n\nBiror bo'limda xato chiqsa, tuzatilguncha uni hammaga yopib qo'ying. O'yinning qolgan qismi ishlayveradi.\n\n"
            + ("Hozir yopiq: " + ", ".join(watch.title(s) for s in shut) if shut else "Hozir hammasi ochiq ✅"),
            grid(btn) + [HOME])


@router.callback_query(F.data == "rt:l")
async def cb_locks(cb: CallbackQuery):
    await show(cb, *await locks_page())


@router.callback_query(F.data.startswith("rt:k:"))
async def cb_lock(cb: CallbackQuery):
    src = cb.data[5:]
    if src not in watch.LOCKABLE:
        return
    shut = watch.locked(0, src)
    await (watch.unlock(0, src) if shut else watch.set_lock(0, src))
    await log(cb.from_user.id, f"{watch.title(src)}: hammaga {'ochildi' if shut else 'yopildi'}")
    await show(cb, *await locks_page())


@router.callback_query(F.data.regexp(r"^rt:u:\d+:\w+$"))
async def cb_unlock(cb: CallbackQuery):
    _, _, uid, src = cb.data.split(":")
    await watch.unlock(int(uid), src)
    await log(cb.from_user.id, f"{watch.title(src)}: {html.unescape(await watch.gang(int(uid)))}ga ochildi")
    await alert(cb, "🔓 Ochildi.")
    await show(cb, *await live_page())


@router.callback_query(F.data.in_({"rt:s", "rt:s:auto", "rt:s:push"}))
async def cb_settings(cb: CallbackQuery):
    key = cb.data[5:]
    if key:
        await db.set_setting(f"rt_{key}", "0" if await db.get_setting(f"rt_{key}", "1") == "1" else "1")
        await log(cb.from_user.id, f"Kuzatuv sozlamasi «{key}» o'zgartirildi")
    auto, push = [await db.get_setting(f"rt_{k}", "1") == "1" for k in ("auto", "push")]
    await show(cb, "⚙️ <b>Kuzatuv sozlamasi</b>\n\n"
               f"🤖 <b>Avto-tuzatish: {'yoniq' if auto else 'o`chiq'}</b>\nMukofot o'yin qoidasidan ko'p olinsa (masalan, kunlik sovg'a bir kunda bir necha marta), "
               f"bot ortiqchasini qaytarib oladi va o'sha bo'limni o'yinchiga {watch.LOCK_H} soat yopadi. O'chiq bo'lsa — faqat sizga xabar beradi.\n\n"
               f"🔔 <b>Xabarnoma: {'yoniq' if push else 'o`chiq'}</b>\nYangi signal darrov shaxsiy chatingizga keladi. Bir xil muammo bir marta aytiladi.",
               [[("🤖 Avto-tuzatishni " + ("o'chirish" if auto else "yoqish"), "rt:s:auto")],
                [("🔔 Xabarnomani " + ("o'chirish" if push else "yoqish"), "rt:s:push")], HOME])


@router.callback_query(F.data == "rt:chk")
async def cb_check(cb: CallbackQuery):
    t = time.monotonic()
    await watch.pulse()
    fixed = await watch.audit()
    sig = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
    with suppress(Exception):
        await cb.answer()
    await show(cb, f"🩺 <b>To'liq tekshiruv tugadi</b> ({time.monotonic() - t:.1f} soniya)\n\n"
               + ("🔧 Tuzatildi:\n" + "\n".join(f"• {x}" for x in fixed) if fixed else "✅ Bazada noto'g'ri holat topilmadi.")
               + f"\n🚨 Ochiq signallar: {sig}\n\nTekshirildi: manfiy pul va oziq, daraja va palata chegaralari, adashgan qo'riqchilar, bozor e'lonlari, "
                 "hudud chegarasi, kunlik mukofotlar, hudud daromadi, tekin odamlar, jadal o'sish va avto-bosuvchilar.\nBu tekshiruv har 5 daqiqada o'zi ham ishlaydi.",
               [[(f"🚨 Signallar ({sig})", "rt:a:0")], HOME])
