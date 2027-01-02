"""🕵️ Razvedka: hudud tanlash, josus yuborish, hisobotlar."""
import random

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, heroes, progress, twist
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Player, alert, cut, grid, kb, show

router = Router()
esc, money, num = game.esc, game.money, game.num
PAGE = 12
KEEP = 10           # har o'yinchining oxirgi hisobotlari


def visible(p) -> tuple:
    """Josus yuborsa bo'ladigan hududlar: begona to'dalar (Don ham) va mahalliy to'da qo'riqlayotgan egasiz ko'chalar."""
    return ("FROM territories t LEFT JOIN players o ON o.user_id=t.owner_id WHERE "
            "((t.owner_id IS NOT NULL AND t.owner_id!=? AND o.banned=0 AND (o.commander_id IS NULL OR o.commander_id!=?)) "
            "OR (t.owner_id IS NULL AND t.open=1 AND t.special=0 AND t.tier<=2) OR (t.owner_id IS NULL AND (t.open=1 OR t.special=1) AND t.garrison!=''))", (p["user_id"], p["commander_id"] or 0))


@router.callback_query(F.data.regexp(r"^sp:\d+:[0-4]$"))
async def cb_spy(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    _, page, tier = cb.data.split(":")
    page, tier = int(page), int(tier)
    q, args = visible(player)
    if tier:
        q += f" AND t.tier={tier}"
    rows_ = await db.all(f"SELECT t.* {q} ORDER BY t.special DESC, t.tier, t.name LIMIT ? OFFSET ?", *args, PAGE + 1, page * PAGE)
    btn = [(cut((game.tshort if tier else game.tbtn)(t)), f"spv:{t['id']}") for t in rows_[:PAGE]]        # bitta toifa tanlansa, belgisi kerak emas
    rows = [[(("• " if tier == k else "") + ("Bari" if not k else TIERS[k]["emoji"]), f"sp:0:{k}") for k in range(5)]] + grid(btn)
    rows.append(([("◀️", f"sp:{page - 1}:{tier}")] if page else []) + [("🔎 Qidirish", "spf")] + ([("▶️", f"sp:{page + 1}:{tier}")] if len(rows_) > PAGE else []))
    left = (await game.get_player(player["user_id"]))["spy_pass"]
    if not left and VIP_PACKS["josus"]["spies"]:
        rows.append([(f"💎 {VIP_PACKS['josus']['spies']} ta josus — Josuslar ustasi", "vi:josus")])
    rows.append([("📂 Hisobotlar", "spl"), ("⚔️ Urush", "war"), BACK])
    text = ("🕵️ <b>RAZVEDKA BO'LIMI</b>\n\nHududni tanlang va u yerga josus yuboring. Josus qo'riqchilar soni va turini, to'siqni va "
            "himoya qanchalik kuchli ekanini aniqlab keladi.\n\n"
            f"{SPIES['own']['title']} — {SPIES['own']['price']} ¥, ma'lumot olish ~{SPIES['own']['ok']}%\n"
            f"{SPIES['pro']['title']} — {SPIES['pro']['price']} ¥, ma'lumot olish ~{SPIES['pro']['ok']}%\n"
            "🛡 Himoya qancha kuchli bo'lsa, josusning omadi shuncha kamayadi.\n"
            + (f"🥷 Sizda <b>{left} ta</b> tayyor maxsus josus bor — yen olinmaydi.\n" if left else "") + "\n"
            + ("📍 Qaysi hudud?" if btn else "Bu bo'limda hudud yo'q."))
    await show(cb, text, rows)


@router.callback_query(F.data == "spf")
async def cb_find(cb: CallbackQuery, state: FSMContext, player):
    await state.set_state(Player.spy)
    await show(cb, "🔎 Hudud, tuman yoki to'da nomini (bir qismini) yozing:", [[("❌ Bekor qilish", "sp:0:0")]])


@router.message(Player.spy, F.text, ~F.text.startswith("/"))
async def msg_find(msg: Message, player, state: FSMContext):
    await state.clear()
    s = msg.text.strip()[:30].replace("%", "").replace("_", "")
    q, args = visible(player)
    found = await db.all(f"SELECT t.*, o.gang {q} AND (t.name LIKE ? OR t.ward LIKE ? OR o.gang LIKE ?) ORDER BY t.tier, t.name LIMIT 12",
                         *args, *[f"%{s}%"] * 3)
    rows = grid([(game.tbtn(t) + (f" — {t['gang']}" if t["gang"] else ""), f"spv:{t['id']}") for t in found])
    await msg.answer(f"🔎 «{esc(s)}»: {len(found)} ta hudud" if found else f"🔎 «{esc(s)}» — topilmadi.",
                     reply_markup=kb(rows + [[("🔎 Yana qidirish", "spf"), ("🕵️ Razvedka", "sp:0:0")]]))


async def target(cb, player, tid):
    """Josus yuborsa bo'ladigan hudud va egasi (bo'lmasa — None)."""
    t = await game.get_territory(tid)
    owner = await game.get_player(t["owner_id"]) if t and t["owner_id"] else None
    if t and owner and owner["user_id"] != player["user_id"] and not game.same_alliance(player, owner):
        return t, owner
    if t and not owner and (t["open"] or t["special"]) and game.npc_counts(t):
        return t, None
    await alert(cb, "Bu hududga josus yuborib bo'lmaydi: u sizniki" + (", ittifoqdoshniki" if ALLIANCE_ON else "") + " yoki hech kim qo'riqlamaydi.")
    return None, None


@router.callback_query(F.data.startswith("spv:"))
async def cb_view(cb: CallbackQuery, player):
    t, owner = await target(cb, player, int(cb.data[4:]))
    if not t:
        return
    p = await game.get_player(player["user_id"])
    tier = TIERS[t["tier"]]
    old = await db.one("SELECT at FROM spies WHERE user_id=? AND territory_id=? AND text!='' ORDER BY id DESC LIMIT 1", p["user_id"], t["id"])
    text = (f"🕵️ <b>{esc(game.tfull(t))}</b>\n{tier['emoji']} {tier['name']} — {tier['about']}, ⭐{t['level']}\n"
            + (f"🏴 Egasi: <b>{esc(owner['gang'])}</b>" if owner else f"🥷 {esc(game.npc_name(t))} qo'riqlaydi")
            + (f"\n📂 Oxirgi hisobotingiz: {game.left(game.now() - old['at'])} oldin" if old else "")
            + f"\n💴 Pulingiz: {money(p['yuan'])}\n\n<b>Kimni yuboramiz?</b>\n\n"
            f"{SPIES['own']['title']} — {SPIES['own']['price']} ¥\n"
            f"✅ ma'lumot ~{SPIES['own']['ok']}%, 🚨 ushlanish ~{100 - SPIES['own']['ok']}%. Ushlansa: {int(SPY_DEATH * 100)}% — o'ladi, "
            f"{100 - int(SPY_DEATH * 100)}% — jarohatlanib qochadi (palata band bo'lsa, o'ladi). To'dangiz <b>fosh bo'ladi</b>!\n\n"
            f"{SPIES['pro']['title']} — " + (f"tayyor: <b>{p['spy_pass']} ta</b>, bepul" if p["spy_pass"] else f"{SPIES['pro']['price']} ¥") + "\n"
            f"✅ ma'lumot ~{SPIES['pro']['ok']}%, 🚨 ushlanish ~{100 - SPIES['pro']['ok']}%. Ushlansa, faqat {'shu josus' if p['spy_pass'] else 'pulingiz'} ketadi — "
            "kim yuborganini <b>hech kim bilmaydi</b>.\n\n"
            f"🛡 Himoya kuchli bo'lsa, omad {SPY_SHIFT}% gacha kamayadi.")
    await show(cb, text, grid([(f"{s['btn']}: " + (f"{p['spy_pass']} ta bor" if k == "pro" and p["spy_pass"] else f"{s['price']}¥"), f"spg:{t['id']}:{k}") for k, s in SPIES.items()])
               + [[("⬅️ Hududlar", "sp:0:0"), BACK]])


async def defence(t, owner):
    """(qo'riqchilar turlari, kuch — to'siq va daraja bonusi bilan, qo'riqchilar qatorlari)"""
    units, g, _, _ = await game.defenders(t)
    return game.count_members(g) if owner else game.npc_counts(t), game.side_power(units) + t["barricade_hp"] * 0.5, g


def chance(kind, power) -> int:
    """Ma'lumot olib kelish ehtimoli (%). Himoya kuchaygan sari kamayadi."""
    return round(SPIES[kind]["ok"] - SPY_SHIFT * power / (power + SPY_HALF))


GRADES = [(0, "⚪️ himoyasiz"), (1, "🟢 zaif"), (1200, "🟡 o'rtacha"), (4000, "🟠 kuchli"), (10000, "🔴 juda kuchli — qal'a")]


async def make_report(p, t, owner, counts, power, g) -> str:
    n = sum(counts.values())
    lines = [f"📍 <b>{esc(game.tfull(t))}</b>", f"{TIERS[t['tier']]['emoji']} {TIERS[t['tier']]['name']}, ⭐{t['level']}, 🔧 zarar {t['damage']}%",
             f"🏴 Egasi: {esc(owner['gang'])}" if owner else f"🥷 {esc(game.npc_name(t))} qo'riqlaydi", "",
             f"🛡 Qo'riqchilar: <b>{n} kishi</b>"]
    lines += [f"    {UNITS[u]['emoji']} {UNITS[u]['name']} — {counts[u]}" for u in UNIT_ORDER if counts.get(u)]
    if g:
        lines.append(f"    ⏳ navbati tugashiga eng kam {game.left(min(m['until'] for m in g) - game.now())}")
        ally = sum(m["owner_id"] != owner["user_id"] for m in g)
        if ally:
            lines.append(f"    🤝 {ally} tasi ittifoqdoshlardan")
    for boss in await heroes.guards_of(t):
        lines.append(f"Yetakchi: <b>{heroes.name(boss)}</b>, {heroes.level(boss)}-daraja")
    lines.append(f"🚧 To'siq: {t['barricade_level']}-daraja, {int(t['barricade_hp'])} HP" if t["barricade_level"] else "🚧 To'siq yo'q")
    if owner:
        lines.append(f"🏋️ Mashg'ulot: zarba {owner['tr_atk']}, chidam {owner['tr_def']}")
        await game.settle(t)
        lines.append(f"💰 O'lja: ~{money(t['pending'])}")
        if t["shield_until"] > game.now():
            lines.append(f"🕊 Yana {game.left(t['shield_until'] - game.now() + 59)} hujum qilib bo'lmaydi")
    grade = [g_ for x, g_ in GRADES if power >= x][-1]
    lines.append(f"\n💪 Himoya kuchi: " + (f"<b>noma'lum</b> — {grade}" if (game.garrison(t) or {}).get("kis") else f"<b>{num(power)}</b> — {grade}"))
    home = await game.home_counts(p["user_id"])
    lines.append(f"🏠 Uydagi kuchingiz: {num(game.force(p, home))}")
    foe = max(counts, key=lambda u: counts[u]) if n else None
    if foe:
        good = next(u for u, x in BEATS.items() if x == foe)
        lines.append(f"💡 Ularga qarshi {UNITS[good]['emoji']} {UNITS[good]['name']} yaxshi ishlaydi")
    return "\n".join(lines)


@router.callback_query(F.data.regexp(r"^spg:\d+:(own|pro)$"))
async def cb_go(cb: CallbackQuery, player):
    _, tid, kind = cb.data.split(":")
    t, owner = await target(cb, player, int(tid))
    if not t:
        return
    if twist.on("fog"):
        await alert(cb, f"🌫 Tuman: josus hech narsa ko'rmaydi. Yana {game.left(twist.NOW['until'] - game.now())} kuting.")
        return
    uid, spy = player["user_id"], SPIES[kind]
    man = None
    if kind == "own":       # eng arzon yigit boradi
        home = await db.all("SELECT id, type FROM members WHERE owner_id=? AND status='home'", uid)
        if not home:
            await alert(cb, "Uyda bo'sh odam yo'q. Qo'riqdagilar qaytishini kuting yoki maxsus josus yollang.")
            return
        man = min(home, key=lambda m: UNITS[m["type"]]["price"])
    # «Josuslar ustasi» packidagi tayyor josus bo'lsa, avval o'sha ketadi
    ready = kind == "pro" and await db.change("UPDATE players SET spy_pass=spy_pass-1 WHERE user_id=? AND spy_pass>0", uid)
    if not ready and not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", spy["price"], uid, spy["price"]):
        await alert(cb, f"Pul yetmaydi: {money(spy['price'])} kerak.")
        return
    counts, power, g = await defence(t, owner)
    ok = random.random() * 100 < chance(kind, power)
    await progress.track(uid, "spy")
    await progress.add_xp(uid, 8 if ok else 3)
    again = [("🔁 Yana yuborish", f"spv:{t['id']}"), ("🕵️ Razvedka", "sp:0:0"), ("📂 Hisobotlar", "spl"), BACK]
    weak_line = ""
    if ok and owner:       # himoyani zaiflashtiradi (aktiv zaiflashuv bo'lsa — kattasi qoladi)
        pct = random.randint(*SPY_WEAKEN[kind])
        await db.run("UPDATE territories SET weak_pct=CASE WHEN weak_until>? THEN MAX(weak_pct, ?) ELSE ? END, weak_until=? WHERE id=?",
                     game.now(), pct, pct, game.now() + SPY_WEAKEN_SEC, t["id"])
        now_pct = await db.val("SELECT weak_pct FROM territories WHERE id=?", t["id"])
        weak_line = f"\n\n🧨 Himoyasi <b>{now_pct}%</b> zaiflashdi — 1 soat davomida! Yuqoridagi kuch shu bilan hisoblangan."
        t = await game.get_territory(t["id"])
        counts, power, g = await defence(t, owner)
    report = await make_report(await game.get_player(uid), t, owner, counts, power, g) if ok else ""
    await db.run("INSERT INTO spies(user_id, territory_id, kind, text, at) VALUES(?,?,?,?,?)", uid, t["id"], kind, report, game.now())
    await db.run("DELETE FROM spies WHERE user_id=? AND id NOT IN (SELECT id FROM spies WHERE user_id=? ORDER BY id DESC LIMIT ?)", uid, uid, KEEP)
    if ok:
        head = "Yigitingiz sezdirmay kirib chiqdi" if man else "Josus soyadek kirib, soyadek chiqdi"
        await show(cb, f"🕵️ <b>MA'LUMOT KELDI!</b>\n<i>{head}.</i>\n\n{report}{weak_line}",
                   grid(([("⚔️ Hujum qilish", f"ac:{t['id']}:0:0:0:0")] if await game.war_enabled() else []) + again))
        return
    if man:
        fate = "dead"
        if random.random() >= SPY_DEATH:
            beds = (await game.get_player(uid))["beds"]
            fate = "bed" if await game.hospital_used(uid) < beds else "full"
        if fate == "bed":
            await db.run("UPDATE members SET status='hospital', until=? WHERE id=? AND status='home'", game.now() + HOSPITAL_HOURS * 3600, man["id"])
        else:
            await db.run("DELETE FROM members WHERE id=? AND status='home'", man["id"])
            await progress.track(uid, "dead")
        text = {"dead": "☠️ Uni tirik qo'yishmadi.", "bed": "🩹 U jarohatlanib qochib keldi va palataga yotdi.",
                "full": "🩸 U jarohatlanib qochib keldi, lekin palatalar band edi — qutqarib bo'lmadi."}[fate]
        text = f"{UNITS[man['type']]['emoji']} {UNITS[man['type']]['name']} qo'riqchilarga tutilib qoldi.\n{text}\n\n" \
               + ("⚠️ Uni kim yuborganini bilib olishdi — <b>to'dangiz fosh bo'ldi!</b>" if owner else f"{esc(game.npc_name(t))} endi hushyor.")
    else:
        text = f"🥷 Josus ushlandi, lekin og'zidan bir so'z ham chiqmadi — sizdan hech kim shubha qilmaydi.\n" + (
            f"🥷 Tayyor josuslar qoldi: {(await game.get_player(uid))['spy_pass']} ta." if ready else f"💸 {money(spy['price'])} kuydi.")
    if owner:
        await progress.track(owner["user_id"], "spy_caught")
        await progress.add_xp(owner["user_id"], 5)
        await game.notify(cb.bot, owner["user_id"], f"🚨 <b>JOSUS USHLANDI!</b>\n\n📍 {esc(game.tname(t))} qo'riqchilari josusni tutib olishdi.\n" + (
            f"U <b>{esc(player['gang'])}</b> to'dasidan yuborilgan" + (" va joyida jazolandi." if fate == "dead" else ", ammo jarohatlanib qochib qutuldi.")
            + "\n⚠️ Hujum tayyorlanayotgan bo'lishi mumkin!" if man else
            "Bu yollangan ko'cha josusi — kim yuborganini aytmadi.\n⚠️ Kimdir hududingizga ko'z tikkan!"),
            kb([[("🛡 Himoyani kuchaytirish", f"t:{t['id']}")]]))
    await show(cb, f"🚨 <b>JOSUS USHLANDI!</b>\n\n📍 {esc(game.tname(t))}\n{text}", grid(again))


@router.callback_query(F.data == "spl")
async def cb_reports(cb: CallbackQuery, player):
    rows_ = await db.all("SELECT s.*, t.name, t.special, t.tier FROM spies s JOIN territories t ON t.id=s.territory_id "
                         "WHERE s.user_id=? ORDER BY s.id DESC", player["user_id"])
    lines = [f"{i}. {'✅' if r['text'] else '🚨'} {game.tbtn(r)} — {game.left(game.now() - r['at'])} oldin" for i, r in enumerate(rows_, 1)]
    await show(cb, "📂 <b>Oxirgi razvedka hisobotlari</b>\n\n" + ("\n".join(lines) + "\n\n✅ — ma'lumot bor, 🚨 — josus ushlangan" if rows_ else "Hali josus yubormagansiz."),
               grid([(cut(f"{i}. {'✅' if r['text'] else '🚨'} {game.tshort(r)}"), f"spr:{r['id']}" if r["text"] else f"spv:{r['territory_id']}") for i, r in enumerate(rows_, 1)])
               + [[("🕵️ Razvedka", "sp:0:0"), BACK]])


@router.callback_query(F.data.startswith("spr:"))
async def cb_report(cb: CallbackQuery, player):
    r = await db.one("SELECT * FROM spies WHERE id=? AND user_id=?", int(cb.data[4:]), player["user_id"])
    if not r or not r["text"]:
        await alert(cb, "Hisobot topilmadi.")
        return
    await show(cb, f"📂 <b>Hisobot</b> — {game.left(game.now() - r['at'])} oldin (hozir o'zgargan bo'lishi mumkin)\n\n{r['text']}",
               [[("🔁 Yana josus", f"spv:{r['territory_id']}"), ("📂 Hisobotlar", "spl"), BACK]])
