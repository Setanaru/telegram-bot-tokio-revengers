"""Shahar: 🏪 hudud bozori, 🎩 Don taxti, 🗓 mavsum va 🚨 bosqin (chegara)."""
import html
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import book, db, don, front, game, heroes, invasion, progress, raiders, season
from .. import msg as msg_
from ..data import *  # noqa: F401,F403
from ..progress import day_key
from ..ui import BACK, Player, alert, bar, cut, grid, kb, show
from .menu import badge

router = Router()
esc = lambda s: html.escape(str(s), quote=False)
money, num = game.money, game.num
PAGE = 8


# ------------------------------------------------------------------ hudud bozori
LISTING = ("SELECT m.*, t.ward, t.name, t.tier, t.level, t.damage, t.barricade_level, t.special, p.gang FROM market m "
           "JOIN territories t ON t.id=m.territory_id AND t.owner_id=m.seller JOIN players p ON p.user_id=m.seller AND p.banned=0 ")


@router.callback_query(F.data.startswith("mk:"))
async def cb_market(cb: CallbackQuery, player, page=None):
    page = max(0, int(cb.data[3:])) if page is None else page
    rows_ = await db.all(LISTING + "ORDER BY m.price, m.created LIMIT ? OFFSET ?", PAGE + 1, page * PAGE)
    p = await game.get_player(player["user_id"])
    used = {s: await game.traded(p["user_id"], s) for s in ("seller", "buyer")}
    left_ = lambda s: "❌ limit tugagan" if used[s] else "✅ mumkin"
    sold = {r["seller"] for r in await db.all("SELECT seller FROM sales WHERE day=? GROUP BY seller HAVING COUNT(*)>=?", day_key(), MARKET_PER_DAY)}
    lines = ["🏪 <b>Hudud bozori</b>\n\nSardorlar o'z ko'chasini istagan narxiga e'longa qo'yadi, kim birinchi sotib olsa — o'shaniki. "
             f"Kuniga {MARKET_PER_DAY} ta ko'cha sotish va {MARKET_PER_DAY} ta olish mumkin.\n",
             f"💴 Pulingiz: {money(p['yuan'])}   🗺 {await game.territory_count(p['user_id'])}/{MAX_TERRITORIES}\n"
             f"📅 Bugun: sotish {left_('seller')} · olish {left_('buyer')}\n"]
    btn = []
    for m in rows_[:PAGE]:
        mine = " (sizniki)" if m["seller"] == p["user_id"] else ""
        lines.append(f"{game.ticon(m)} <b>{esc(game.tname(m))}</b> ⭐{m['level']} — {money(m['price'])}{mine}\n    🏴 {esc(m['gang'])}, "
                     f"🚧 {m['barricade_level']}, 🔧 {m['damage']}% zarar" + ("\n    ⏳ 00:00 dan keyin sotiladi" if m["seller"] in sold else ""))
        btn.append((f"{m['name']}: {money(m['price'])}", f"mv:{m['territory_id']}"))
    if not rows_:
        lines.append("Hozircha e'lon yo'q. Birinchi bo'ling!")
    rows = grid(btn) + [([("◀️", f"mk:{page - 1}")] if page else []) + ([("▶️", f"mk:{page + 1}")] if len(rows_) > PAGE else [])]
    rows.append([("🏷 Ko'chamni sotish", "terr"), BACK])
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data.startswith("mv:"))
async def cb_market_view(cb: CallbackQuery, player):
    m = await db.one(LISTING + "WHERE m.territory_id=?", int(cb.data[3:]))
    if not m:
        await alert(cb, "Bu e'lon endi yo'q — ko'cha sotilgan yoki qo'ldan ketgan.")
        return
    text = (f"🏷 <b>{esc(game.tname(m))}</b> sotiladi\n\n🏴 Sotuvchi: {esc(m['gang'])}\n{TIERS[m['tier']]['emoji']} {TIERS[m['tier']]['name']}\n⭐ Daraja: {m['level']} — soatiga "
            f"{int(game.rate(m))} ¥\n🚧 To'siq: {m['barricade_level']}-daraja\n🔧 Zarar: {m['damage']}%\n\n💰 Narxi: <b>{money(m['price'])}</b>\n\n"
            f"Ko'cha darajasi va to'sig'i bilan o'tadi. Sotuvchining qo'riqchilari ketadi — o'zingiznikini qo'yishni unutmang!\n🕊 Sotib olinsa, faqat shu ko'cha {MARKET_SHIELD_H} soat himoyada bo'ladi.")
    mine = m["seller"] == player["user_id"]
    if await game.traded(m["seller"], "seller"):
        text += f"\n\n⏳ Sotuvchi bugungi limitini ishlatgan (kuniga {MARKET_PER_DAY} ta). E'lon 00:00 dan keyin ochiladi."
    rows = [[("❌ E'lonni olib tashlash", f"mx:{m['territory_id']}")]] if mine else \
        [[(f"✅ Sotib olish — {money(m['price'])}", f"mb:{m['territory_id']}:{m['price']}")]]
    await show(cb, text, rows + [[("⬅️ Bozor", "mk:0"), BACK]])


@router.callback_query(F.data.startswith("mb:"))
async def cb_market_buy(cb: CallbackQuery, player):
    _, tid, price = cb.data.split(":")
    ok, text = await game.buy_listing(cb.bot, player["user_id"], int(tid), int(price))
    await alert(cb, text)
    if ok:
        from .territory import terr_view
        await terr_view(cb, player, await game.get_territory(int(tid)))


@router.callback_query(F.data.startswith("mx:"))
async def cb_market_cancel(cb: CallbackQuery, player):
    n = await db.change("DELETE FROM market WHERE territory_id=? AND seller=?", int(cb.data[3:]), player["user_id"])
    await alert(cb, "E'lon olib tashlandi." if n else "E'lon topilmadi.")
    await cb_market(cb, player, 0)


async def can_list(uid, tid):
    """(hudud, xato)"""
    t = await game.get_territory(tid)
    if not t or t["owner_id"] != uid:
        return None, "Bu hudud endi sizniki emas."
    if t["special"]:
        return None, "Don hududi sotilmaydi — u faqat jangda olinadi!"
    if await game.territory_count(uid) < 2:
        return None, "Oxirgi ko'changizni sotib bo'lmaydi — to'da ko'chasiz qoladi."
    if await game.seen_attack_on(tid):
        return None, "Hududga hujum kelyapti — hozir sotib bo'lmaydi."
    if await raiders.occupied(tid):
        return None, "Ko'chada bezorilar bor — avval ularni haydang!"
    return t, None


@router.callback_query(F.data.startswith("ts:"))
async def cb_sell(cb: CallbackQuery, player, state: FSMContext):
    t, err = await can_list(player["user_id"], int(cb.data[3:]))
    if err:
        await alert(cb, err)
        return
    v = game.territory_value(t)
    await state.set_state(Player.price)
    await state.update_data(tid=t["id"])
    await show(cb, f"🏷 <b>{esc(game.tname(t))}</b> ⭐{t['level']}\n\nTaxminiy qiymati: {money(v)}\n"
                   f"Narxni o'zingiz qo'ying: tugmani bosing yoki raqam yozing ({money(MARKET_MIN)} – {money(v * MARKET_MAX_RATIO)}).\n\n"
                   "E'lon kimdir sotib olguncha turadi. Shu vaqtda ko'cha sizniki: daromad ham keladi, himoya ham sizda."
                   + (f"\n\n⏳ Bugun {MARKET_PER_DAY} ta ko'cha sotib bo'lgansiz: bu e'lon 00:00 dan keyin ochiladi." if await game.traded(player["user_id"], "seller") else ""),
               [[(money(int(v * k)), f"tp:{t['id']}:{int(v * k)}") for k in (0.7, 1, 1.5)], [("❌ Bekor qilish", f"t:{t['id']}")]])


async def make_listing(bot, uid, tid, price):
    t, err = await can_list(uid, tid)
    if err:
        return "❌ " + err
    top = game.territory_value(t) * MARKET_MAX_RATIO
    if not MARKET_MIN <= price <= top:
        return f"❌ Narx {money(MARKET_MIN)} dan {money(top)} gacha bo'lsin."
    if price < game.territory_value(t) and await game.has_loan(uid):
        return f"❌ Bankdan qarzingiz bor: ko'chani qiymatidan ({money(game.territory_value(t))}) arzonga sotolmaysiz."
    new = not await db.val("SELECT 1 FROM market WHERE territory_id=?", tid)
    await db.run("INSERT OR REPLACE INTO market(territory_id, seller, price, created) VALUES(?,?,?,?)", tid, uid, price, game.now())
    if new:
        p = await game.get_player(uid)
        await msg_.group_post(bot, f"🏷 <b>{esc(p['gang'])}</b> {esc(game.tname(t))} ⭐{t['level']} ko'chasini {money(price)}ga sotuvga qo'ydi! "
                                   "Botda: 🏪 Hudud bozori", minor=True, kind="market")
    if await game.traded(uid, "seller"):
        return f"✅ E'lon qo'yildi: {game.tname(t)} — {money(price)}. Bugungi sotish limitingiz tugagan, 00:00 dan keyin sotiladi."
    return f"✅ E'lon qo'yildi: {game.tname(t)} — {money(price)}. Kimdir sotib olsa, pul darrov hisobingizga tushadi."


@router.callback_query(F.data.startswith("tp:"))
async def cb_sell_price(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    _, tid, price = cb.data.split(":")
    await alert(cb, await make_listing(cb.bot, player["user_id"], int(tid), int(price)))
    await cb_market(cb, player, 0)


@router.message(Player.price, F.text, ~F.text.startswith("/"))
async def msg_sell_price(msg: Message, player, state: FSMContext):
    digits = re.sub(r"[\s¥]", "", msg.text)
    if not re.fullmatch(r"[0-9]{1,9}", digits):
        await msg.answer("❗ Narxni raqam bilan yozing, masalan 2500", reply_markup=kb([[("❌ Bekor qilish", "terr")]]))
        return
    tid = (await state.get_data())["tid"]
    await state.clear()
    await msg.answer(esc(await make_listing(msg.bot, player["user_id"], tid, int(digits))),
                     reply_markup=kb([[("🏪 Bozor", "mk:0"), BACK]]))


# ------------------------------------------------------------------ Don
@router.callback_query(F.data == "don")
async def cb_don(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    hq = await game.get_hq()
    uid = player["user_id"]
    lines = ["🎩 <b>TOKIO DONI TAXTI</b>\n"]
    rows = []
    held = game.garrison(hq)
    if held:
        lines += [f"🐍 <b>{esc(hq['name'])}</b>ni <b>Kisaki</b> xiyonat bilan egalladi!" if held.get("kis") else f"🥷 <b>{esc(hq['name'])}</b>ni bosqinchi <b>{esc(held['don'])}</b> ({esc(held['city'])}) egallab turibdi!",
                  f"👥 Himoyasida: <b>{num(sum(held['units'].values()))} kishi</b>",
                  "\nTokioning Doni yo'q. Ularni yengib, chorrahani ozod qilgan sardor yangi Don bo'ladi.\n"
                  "Yiqilgani safdan chiqadi: navbatma-navbat hujum qilib charchatish" + (" yoki ittifoq bilan birga urish" if ALLIANCE_ON else "") + " mumkin."]
        war = await game.war_enabled()
        rows.append(([("⚔️ OZOD QILISH!", f"ac:{hq['id']}:0:0:0:0")] if war else []) + [("🕵️ Josus yuborish", f"spv:{hq['id']}")])
        if not war:
            lines.append("\n🕊 Hozir urush yopiq. Urush ochilganda hujum qilish mumkin.")
    elif not hq["owner_id"]:
        wait = int(await db.get_setting("don_from", 0) or 0) - game.now()
        lines.append("Taxt bo'sh! Eng kuchli to'da sardori Don bo'ladi" + (f" — {game.left(wait)}dan keyin aniqlanadi." if wait > 0 else ".")
                     + f"\nBuning uchun kamida {DON_MIN_PLAYERS} ta faol to'da kerak.")
    else:
        d = await game.get_player(hq["owner_id"])
        log_ = await db.one("SELECT since FROM don_log WHERE until IS NULL ORDER BY id DESC LIMIT 1")
        lines += [f"👑 <b>{esc(d['name'])}</b> — {esc(d['gang'])}",
                  f"⏳ Taxtda: {game.left(game.now() - (log_['since'] if log_ else game.now()))}",
                  f"💪 To'da kuchi: {num(await game.power(d['user_id']))}",
                  f"📍 Don hududi: <b>{esc(hq['name'])}</b> — Tokioning eng mashhur joyi",
                  f"💴 Daromadi: {int(game.rate(hq))} ¥/soat" + (f" (🔧 {hq['damage']}% zarar)" if hq["damage"] else "")]
        if d["user_id"] != uid:
            lines.append("🛡 Himoyasi sir — 🕵️ josus yuborib biling")
        if hq["shield_until"] > game.now():
            lines.append(f"🕊 Yana {game.left(hq['shield_until'] - game.now() + 59)} hujum qilib bo'lmaydi")
        lines += await don.page_lines()
        text = await db.get_setting("don_decree")
        if text:
            lines.append(f"\n📜 <b>Don farmoni:</b>\n<i>{esc(text)}</i>")
        if d["user_id"] == uid:
            lines.append("\n⚠️ Taxt sizniki — hamma uni xohlaydi. Qo'riqchi va to'siqni kuchaytiring!")
            rows.append([("🛡 Hududim", f"t:{hq['id']}"), ("📜 Farmon chiqarish", "decree")])
        elif await game.war_enabled():
            rows.append([("⚔️ TAXTGA HUJUM!", f"ac:{hq['id']}:0:0:0:0"), ("🕵️ Josus yuborish", f"spv:{hq['id']}")])
        else:
            rows.append([("🕵️ Josus yuborish", f"spv:{hq['id']}")])
            lines.append("\n🕊 Hozir urush yopiq. Urush ochilganda taxtga hujum qilish mumkin.")
    lines.append("\nQoida: Don hududini jangda egallagan sardor yangi Don bo'ladi. "
                 f"Don hududi {MAX_TERRITORIES} ta hudud chegarasiga kiradi: joy bo'lmasa, eng kuchsiz ko'cha egasiz qoladi. "
                 f"{DON_INACTIVE_DAYS} kun kirmagan Don taxtdan tushadi.\n\n"
                 f"👑 <b>Haqiqiy Don</b>: taxtni ketma-ket {REAL_DON_WARS} urush kunida va {REAL_DON_DAYS} sutkada bir daqiqaga ham boy bermagan sardor "
                 "(Toshkent vaqti; bir kunda necha marta urush ochilsa ham 1 kun). "
                 + (f"Unga har kuni {TRIBUTE_PEOPLE} tagacha odamning qo'lidagi pulidan {TRIBUTE:.0%} darbarlik keladi. Safedagi pulga tegilmaydi." if TRIBUTE else ""))
    rows += [[("📚 Donlar tarixi", "season:d"), BACK]]
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data == "decree")
async def cb_decree(cb: CallbackQuery, player, state: FSMContext):
    wait = int(await db.get_setting("don_decree_at", 0) or 0) + DON_DECREE_H * 3600 - game.now()
    if (await game.get_hq())["owner_id"] != player["user_id"]:
        await alert(cb, "Farmonni faqat Don chiqaradi.")
        return
    if wait > 0:
        await alert(cb, f"Keyingi farmon {game.left(wait)}dan keyin.")
        return
    await state.set_state(Player.decree)
    await show(cb, "📜 Butun shaharga farmoningizni yozing (200 belgigacha). U guruhga chiqadi va taxt sahifasida turadi:",
               [[("❌ Bekor qilish", "don")]])


@router.message(Player.decree, F.text, ~F.text.startswith("/"))
async def msg_decree(msg: Message, player, state: FSMContext):
    await state.clear()
    back = kb([[("🎩 Don", "don"), BACK]])
    if (await game.get_hq())["owner_id"] != player["user_id"]:
        await msg.answer("Siz endi Don emassiz.", reply_markup=back)
        return
    if int(await db.get_setting("don_decree_at", 0) or 0) + DON_DECREE_H * 3600 > game.now():
        await msg.answer("Bugungi farmon chiqarilgan.", reply_markup=back)
        return
    text = msg.text.strip()[:200]
    await db.set_setting("don_decree", text)
    await db.set_setting("don_decree_at", game.now())
    await book.add("decree", gang=player["gang"], text=text)
    await msg_.group_post(msg.bot, f"📜 <b>TOKIO DONI FARMONI</b>\n\n<i>{esc(text)}</i>\n\n— 🎩 {esc(player['name'])}, {esc(player['gang'])}")
    await msg.answer("📜 Farmon e'lon qilindi!", reply_markup=back)


# ------------------------------------------------------------------ mavsum
TABS = [("🏆 Toplar", "season"), ("📊 Rekordlar", "season:r"), ("🎩 Donlar", "season:d"), ("👑 Chempionlar", "season:h")]


def medal(i):
    return "🥇🥈🥉"[i - 1] if i <= 3 else f"{i}."


def season_kb(tab, extra=()):
    return [*extra, *grid([(("• " if d == tab else "") + t, d) for t, d in TABS] + [BACK])]


async def reading(n) -> list:
    """Tugagan mavsum kitobi tugmasi (kitob chiqqan bo'lsa)."""
    return [[(f"📖 {n}-mavsum kitobini o'qish", f"season:b:{n}")]] if await db.get_setting(f"book_file:{n}") else []


@router.callback_query(F.data == "season")
async def cb_season(cb: CallbackQuery, player):
    rows = await season.score_rows()
    start = int(await db.get_setting("season_start", 0) or 0)
    end = int(await db.get_setting("season_end", 0) or 0)
    n, now = await game.season_no(), game.now()
    if await season.closed():
        res = await db.all("SELECT * FROM season_results WHERE season=? AND kind='top' ORDER BY place", n)
        await show(cb, f"🏁 <b>{n}-MAVSUM YAKUNLANDI</b>\n\n👑 <b>Top 10 chempion</b>\n" + "\n".join(f"{medal(r['place'])} <b>{esc(r['gang'])}</b> — {esc(r['val'])}" for r in res)
                   + "\n\n" + await season.rest_line(), season_kb("season", await reading(n)))
        return
    lines = [f"🗓 <b>{n}-MAVSUM</b>\n⏳ O'tdi: <b>{season.span(now - start)}</b>\n⌛️ Qoldi: <b>{season.span(end - now)}</b>\n{bar(max(0, now - start), max(1, end - start), 12)}",
             "\n🏆 <b>Top 10</b>"]
    for i, r in enumerate(rows[:10], 1):
        lines.append(f"{medal(i)} {'🎩 ' if r['don'] else ''}<b>{esc(r['gang'])}</b>{badge(r)} — {num(r['score'])}")
    my = next((i for i, r in enumerate(rows, 1) if r["user_id"] == player["user_id"]), None)
    if my:
        r = rows[my - 1]
        lines.append(f"\nSiz: {my}-o'rin, <b>{num(r['score'])} ochko</b>\n= obro' {num(r['xp'])} + kuch {num(r['pw'] // SEASON_POWER_DIV)} "
                     f"+ ko'chalar {num(r['tc'] * SEASON_TERR)}" + (f" + Don {num(SEASON_DON)}" if r["don"] else ""))
    lines.append("\n🎩 Mavsum tugaganda Tokio Doni 1-o'rin bo'ladi, qolganlar ochko bo'yicha. Don bo'lmasa, hamma o'rin ochko bo'yicha.")
    lines.append(f"🎁 Mavsum oxirida: 1–2–3-o'ringa {', '.join(map(str, SEASON_VIP_DAYS))} kun VIP, 🏆 medal va abadiy tarixda nom.")
    await show(cb, "\n".join(lines), season_kb("season"))


@router.callback_query(F.data == "season:r")
async def cb_records(cb: CallbackQuery, player):
    lines = [f"📊 <b>{await game.season_no()}-mavsum rekordlari</b>\n"]
    for ev, title in (("kill", "☠️ Eng ko'p dushman yiqitgan"), ("dead", "🩸 Eng ko'p odam yo'qotgan"), ("capture", "🏴 Eng ko'p ko'cha olgan"),
                      ("defend", "🧱 Eng ko'p hujum qaytargan"), ("border", "🛡 Chegarada eng ko'p jang qilgan"),
                      ("mission", "💼 Eng mehnatkash"), ("earn", "💰 Eng boy daromad")):
        top = await season.record(ev, 3)
        if top:
            lines.append(f"{title}\n" + "\n".join(f"   {medal(i)} {esc(r['gang'])} — {num(r['n'])}" for i, r in enumerate(top, 1)))
    inv = {r["result"]: r["c"] for r in await db.all("SELECT result, COUNT(*) c FROM invasion WHERE done=1 GROUP BY result")}
    if inv:
        lines.append(f"🚨 Bosqinlar: qaytarildi {inv.get('win', 0)}, yengildik {inv.get('lose', 0)}")
    if len(lines) == 1:
        lines.append("Hali rekord yo'q — birinchi bo'ling!")
    await show(cb, "\n".join(lines), season_kb("season:r"))


@router.callback_query(F.data == "season:d")
async def cb_dons(cb: CallbackQuery, player):
    n = await game.season_no()
    lines = ["🎩 <b>Donlar tarixi</b>\n"]
    best = await season.reigns(n)
    if best:
        lines.append(f"<b>{n}-mavsumda taxtda eng uzoq:</b>")
        lines += [f"{medal(i)} {esc(r['gang'])} — {game.left(r['s'])}" + (f" ({r['c']} marta)" if r["c"] > 1 else "") for i, r in enumerate(best, 1)]
    last = await db.all("SELECT * FROM don_log ORDER BY id DESC LIMIT 10")
    if last:
        lines.append("\n<b>Oxirgi Donlar:</b>")
        for r in last:
            lines.append(f"• {progress.local(r['since']).strftime('%d.%m')} {esc(r['gang'])} — "
                         + (game.left(r["until"] - r["since"]) if r["until"] else "hozir taxtda 🎩"))
    if len(lines) == 1:
        lines.append("Hali hech kim taxtga o'tirmagan.")
    await show(cb, "\n".join(lines), season_kb("season:d", [[("🎩 Taxt", "don")]]))


KINDS = {"don": "🎩 Eng uzoq Don", "ally": "🤝 Eng kuchli ittifoq", "kill": "☠️ Eng ko'p yiqitgan", "capture": "🏴 Eng ko'p ko'cha olgan",
         "arena": "🥊 Arena chempioni"}
if not ALLIANCE_ON:
    del KINDS["ally"]


@router.callback_query(F.data.regexp(r"^season:h(:\d+)?$"))
async def cb_champions(cb: CallbackQuery, player):
    past = [r["season"] for r in await db.all("SELECT DISTINCT season FROM season_results ORDER BY season DESC")]
    if not past:
        await show(cb, "👑 <b>O'tgan mavsum chempionlari</b>\n\nHali birorta mavsum tugamagan. Birinchi chempion siz bo'lishingiz mumkin!",
                   season_kb("season:h"))
        return
    n = int(cb.data.split(":")[2]) if cb.data.count(":") == 2 else past[0]
    n = n if n in past else past[0]
    res = await db.all("SELECT * FROM season_results WHERE season=? ORDER BY place", n)
    lines = [f"👑 <b>{n}-mavsum chempionlari</b> ({progress.local(res[0]['ended']).strftime('%d.%m.%Y')})\n"]
    lines += [f"{medal(r['place'])} <b>{esc(r['gang'])}</b> — {esc(r['val'])}" for r in res if r["kind"] == "top"]
    lines.append("")
    lines += [f"{t}: <b>{esc(r['gang'])}</b> — {esc(r['val'])}" for k, t in KINDS.items() for r in res if r["kind"] == k]
    i = past.index(n)
    nav = ([(f"◀️ {past[i + 1]}-mavsum", f"season:h:{past[i + 1]}")] if i + 1 < len(past) else []) \
        + ([(f"{past[i - 1]}-mavsum ▶️", f"season:h:{past[i - 1]}")] if i else [])
    await show(cb, "\n".join(lines), season_kb("season:h", await reading(n) + ([nav] if nav else [])))


# ------------------------------------------------------------------ bosqin
STEPS = (1, 10, 100)


@router.callback_query(F.data.regexp(r"^inv(:\d+)?$"))
async def cb_invasion(cb: CallbackQuery, player, step=None):
    inv = await invasion.current()
    if not inv:
        last = await db.one("SELECT * FROM invasion WHERE done=1 AND result IN ('win','lose') ORDER BY id DESC LIMIT 1")
        await show(cb, "🚧 <b>Chegara</b>\n\nHozir shahar tinch. Boshqa shahar Doni bostirib kelsa, darrov xabar beramiz."
                   + (f"\n\nOxirgi bosqin: {esc(last['don'])} ({esc(last['city'])}) — "
                      + ("🏆 qaytardik" if last["result"] == "win" else "💀 yengildik") if last else ""), [[BACK]])
        return
    uid = player["user_id"]
    step = step or (int(cb.data[4:]) if ":" in cb.data else 1)
    step = step if step in STEPS else 1
    home, mine = await game.home_counts(uid), await invasion.defenders(inv["id"], uid)
    hs = await heroes.mine(uid)
    tr = await db.one("SELECT tr_atk, tr_def FROM players WHERE user_id=?", uid)
    lines = [f"🚨 <b>{esc(inv['don'])} ({esc(inv['city'])}) {'KELYAPTI!' if inv['arrive_at'] > game.now() else 'CHEGARADA!'}</b>\n{invasion.clock(inv)}\n",
             await invasion.summary(inv),
             f"Dushman tarkibi: {game.count_str(invasion.units_of(inv))}" + (f" · {BIKES[bike]['name']} bilan" if (bike := invasion.opts_of(inv)["bike"]) else "") + invasion.might_text(invasion.opts_of(inv))
             + "".join(f"\n{heroes.name({'key': k})}: 🔥 «{HERO_SKILLS[k][0]}»" for k in ([] if await invasion.left(inv) else invasion.opts_of(inv)["heroes"])) + "\n",
             f"🛡 Chegaradagi odamlaringiz: {game.count_str(mine)}" + "".join(f" va {heroes.name(h)}" for h in hs if h["status"] == "border"), f"🏠 Uyda: {game.count_str(home)}",
             f"🏋️ Mashg'ulot: {tr['tr_atk']}/{tr['tr_def']}\n",
             await invasion.top_senders(inv, uid) + "\n",
             "🚶 Mototsikl shart emas: uydagi va ko'chalarni qo'riqlayotgan hamma odamni yuborsa bo'ladi.\n🔒 Yuborilgan odamni qaytarib bo'lmaydi: jang tugaguncha chegarada turadi.\n",
             f"G'alabada o'lja bo'linadi: 80% yuborgan kuchga qarab, 20% teng. "
             "☠️ Chegarada kasalxona yo'q: yiqilgan odam halok bo'ladi va qaytmaydi! "
             f"Yutsak ham chegaradagilarning kamida {invasion.opts_of(inv)['dead']}% i halok bo'ladi, ko'p kuch yuborgan to'da ko'proq foizini yo'qotadi.", invasion.threat(invasion.opts_of(inv))]
    journal = [[("🗺 Jang xaritasi va jurnali", "invj:0")]] if inv["fight"] else []
    if invasion.shut_at(inv) <= game.now():
        await show(cb, "\n".join(lines), [*journal, [("🔄 Yangilash", f"inv:{step}"), BACK]])
        return
    rows = [[(("✅ " if s == step else "") + f"{s} tadan", f"inv:{s}") for s in STEPS]]
    for u in UNIT_ORDER:
        if home[u]:
            rows.append([(f"➕{step} {UNITS[u]['emoji']}", f"ib:{u}:{step}:{step}"), (f"Hamma {UNITS[u]['emoji']} ({home[u]})", f"ib:{u}:0:{step}")])
    if sum(home.values()):
        rows.append([("🚀 Uydagi hammani yuborish", f"ib:all:0:{step}")])
    guards = sum(sum(c.values()) for _, c in await invasion.posts(uid))
    if guards:
        rows.append([(f"🛡 Qo'riqchilardan yuborish ({guards})", "ibg")])
    if await heroes.border_free(uid, hs):
        rows.append([("🦸 Personaj yuborish", "ibh")])
    await show(cb, "\n".join(lines), rows + journal + [[("🔄 Yangilash", f"inv:{step}"), BACK]])


@router.callback_query(F.data.regexp(r"^invj:[0-9]{1,2}$"))
async def cb_journal(cb: CallbackQuery):
    inv, back = await invasion.current(), int(cb.data[5:])
    if not inv or not inv["fight"]:
        await alert(cb, "Hozir chegarada jang yo'q.")
        return
    text, more = await front.page(inv, back)
    rows = [([("⬅️ Oldingilari", f"invj:{back + 1}")] if more else []) + ([("Yangilari ➡️", f"invj:{back - 1}")] if back else [])]
    await show(cb, text, [r for r in rows if r] + [[("🔄 Yangilash", "invj:0"), ("🚧 Chegara", "inv")]])


@router.callback_query(F.data.startswith("ib:"))
async def cb_border_send(cb: CallbackQuery, player):
    _, u, n, step = cb.data.split(":")
    types = UNIT_ORDER if u == "all" else [u] if u in UNITS else []
    sent = 0
    for x in types:
        sent += await invasion.send(player["user_id"], x, max(0, int(n)))
    if sent:
        inv = await invasion.current()
        if inv:
            with msg_.about(inv["id"]):
                await msg_.group_post(cb.bot, f"🛡 <b>{esc(player['gang'])}</b> chegaraga {sent} kishi yubordi!\n\n" + await invasion.summary(inv), minor=True, kind=None)
    await alert(cb, f"🛡 {sent} kishi chegaraga yo'l oldi!" if sent else "Yuboradigan odam yo'q yoki chegara yopilgan.")
    await cb_invasion(cb, player, int(step))


async def guards_page(cb, player, tid=0, step=1):
    """Qo'riqchilarni chegaraga yuborish: ko'chalar ro'yxati (tid=0) yoki bitta ko'cha."""
    posts = await invasion.posts(player["user_id"])
    if not posts or not await invasion.current():
        await cb_invasion(cb, player, 1)
        return
    one = next(((t, c) for t, c in posts if t["id"] == tid), None)
    note = "\n\n⚠️ Odami ketgan ko'cha himoyasiz qoladi. Omon qolganlar jangdan keyin o'z postiga qaytadi, undan oldin qaytarib bo'lmaydi."
    if not one:
        await show(cb, "🛡 <b>Qo'riqchilarni chegaraga yuborish</b>\n\n" + "\n".join(f"• {esc(game.tname(t))}: {game.count_str(c)}" for t, c in posts) + note + "\n\nQaysi ko'chadan?",
                   grid([(cut(f"{game.tshort(t)} ({sum(c.values())})"), f"ibg:{t['id']}:1") for t, c in posts]) + [[("🚀 Hamma qo'riqchini yuborish", "ibs:0:all:0:1")], [("⬅️ Chegara", "inv"), BACK]])
        return
    t, c = one
    rows = [[(("✅ " if s == step else "") + f"{s} tadan", f"ibg:{tid}:{s}") for s in STEPS]]
    rows += [[(f"➕{step} {UNITS[u]['emoji']}", f"ibs:{tid}:{u}:{step}:{step}"), (f"Hamma {UNITS[u]['emoji']} ({c[u]})", f"ibs:{tid}:{u}:0:{step}")] for u in UNIT_ORDER if c[u]]
    await show(cb, f"🛡 <b>{esc(game.tname(t))}</b>\n\nQo'riqchilaringiz: {game.count_str(c)}" + note,
               rows + [[("🚀 Shu ko'chadagi hammasini", f"ibs:{tid}:all:0:{step}")], [("⬅️ Ko'chalar", "ibg"), ("⬅️ Chegara", "inv")]])


@router.callback_query(F.data.regexp(r"^ibg(:[0-9]{1,9}:[0-9]{1,3})?$"))
async def cb_border_guards(cb: CallbackQuery, player):
    _, tid, step = (cb.data.split(":") + ["0", "1"])[:3]
    await guards_page(cb, player, int(tid), int(step) if int(step) in STEPS else 1)


@router.callback_query(F.data.regexp(r"^ibs:[0-9]{1,9}:[a-z]{1,12}:[0-9]{1,3}:[0-9]{1,3}$"))
async def cb_border_from_street(cb: CallbackQuery, player):
    _, tid, u, n, step = cb.data.split(":")
    tid, sent = int(tid), 0
    for t, _ in await invasion.posts(player["user_id"]):
        if tid in (0, t["id"]):
            for x in UNIT_ORDER if u == "all" else [u] if u in UNITS else []:
                sent += await invasion.send_guards(player["user_id"], t["id"], x, int(n))
    inv = await invasion.current()
    if sent and inv:
        with msg_.about(inv["id"]):
            await msg_.group_post(cb.bot, f"🛡 <b>{esc(player['gang'])}</b> chegaraga {sent} kishi yubordi!\n\n" + await invasion.summary(inv), minor=True, kind=None)
    await alert(cb, f"🛡 {sent} qo'riqchi chegaraga yo'l oldi!" if sent else "Yuboradigan qo'riqchi yo'q yoki chegara yopilgan.")
    await guards_page(cb, player, tid, int(step) if int(step) in STEPS else 1)


@router.callback_query(F.data.regexp(r"^ibh(:[0-9]{1,12})?$"))
async def cb_border_hero(cb: CallbackQuery, player):
    uid = player["user_id"]
    if ":" in cb.data:
        ok, text = await invasion.send_hero(uid, int(cb.data[4:]))
        inv = await invasion.current()
        if ok and inv:
            with msg_.about(inv["id"]):
                await msg_.group_post(cb.bot, f"<b>{esc(player['gang'])}</b> chegaraga <b>{heroes.name(await heroes.get(uid, int(cb.data[4:])))}</b>ni yubordi!\n\n" + await invasion.summary(inv), minor=True, kind=None)
        await alert(cb, ("" if ok else "❗ ") + text)
        await cb_invasion(cb, player, 1)
        return
    inv = await invasion.current()
    free = await heroes.border_free(uid, await heroes.mine(uid))
    if not inv or not free:
        await cb_invasion(cb, player, 1)
        return
    if not sum((await invasion.defenders(inv["id"], uid)).values()):
        await alert(cb, "Avval chegaraga odam yuboring, personaj ularga yetakchi bo'ladi.")
        return
    ready = await heroes.border_free(uid, await invasion.hero_choice(uid))
    busy = len(free) - len(ready)
    await show(cb, "🦸 <b>Chegaraga qaysi personaj boradi?</b>\n\nU yigitlaringizni kuchaytiradi va o'zi ham jang qiladi. Har to'dadan bittadan (legendar qo'shimcha boradi), jang tugaguncha qaytmaydi.\n"
                   f"Yiqilsa, {HERO_REST_H} soat dam oladi." + ("\n\n" + "\n".join([heroes.danger() + "."] + [f"• {heroes.name(h)}: {w[2:]}" for h in ready if (w := heroes.wound(h))]) if INV_TRIO[0] in invasion.opts_of(inv)["heroes"] and heroes.danger() else "") + (f"\n\n⚠️ {busy} ta personajingiz hozir band, dam olyapti yoki och." if busy else ""),
               grid([(f"{heroes.name(h)} 💪{game.num(heroes.stats(h, raid=True)['pw'])}", f"ibh:{h['id']}") for h in ready])
               + [[("🦸 Personajlarim", "hx"), ("⬅️ Chegara", "inv")]])


@router.callback_query(F.data == "ibr")
async def cb_border_recall(cb: CallbackQuery, player):
    """Eski xabarlarda qolgan tugma."""
    await alert(cb, "🔒 Chegaraga yuborilgan odamni qaytarib bo'lmaydi.")
    await cb_invasion(cb, player, 1)
