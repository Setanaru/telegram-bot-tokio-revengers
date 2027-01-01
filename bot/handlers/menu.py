"""Start, ro'yxatdan o'tish, bosh menyu, profil, daromad, ish, reyting, to'da, do'kon."""
import html
import random
import re
import sqlite3
import time

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import acts, bank, book, casino, db, discount, festival, game, girls, giveaway, heroes, invasion, kisaki, news, nights, premium, progress, qamal, staff, trouble
from .. import don as don_
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..middleware import ask_name, is_subscribed
from ..ui import BACK, Player, Reg, alert, bar, grid, kb, show, toast

router = Router()
esc = lambda s: html.escape(str(s), quote=False)
money = game.money
num = game.num
NAME_RE = re.compile(r"^[\w ʻʼ'`.\-]+$")


# ------------------------------------------------------------------ bosh menyu
async def menu_view(p):
    uid = p["user_id"]
    tcount = await game.territory_count(uid)
    war = await game.war_enabled()
    until = int(await db.get_setting("war_until", 0) or 0)
    ready = (await progress.overview(uid))["ready"]
    inv = await invasion.current()
    hq = await game.get_hq()
    don = await game.get_player(hq["owner_id"]) if hq["owner_id"] else None
    lvl = progress.level_of(p["xp"])
    lo, hi = progress.xp_for(lvl), progress.xp_for(lvl + 1)
    x2 = int(await db.get_setting("x2_until", 0) or 0) - game.now()
    war_s = "🔥 OCHIQ" + (f" ({game.left(until - game.now())} qoldi)" if until else "") if war else "🕊 yopiq"
    is_don = bool(don) and don["user_id"] == uid
    real = bool(don) and await don_.is_real(don["user_id"])
    text = (f"🏯 <b>TOKYO REVENGERS</b> — {await game.season_no()}-mavsum\n\n"
            f"👤 {esc(p['name'])}{badge(p)} — {('👑 HAQIQIY DON, ' if real else '🎩 TOKIO DONI, ') if is_don else ''}{ROLES[p['role']]}\n{title(p)}"
            f"🏴 To'da: <b>{esc(p['gang'])}</b>\n"
            f"✨ {lvl}-daraja, {progress.title_of(lvl)}" + (f"\n    🏆 Eng yuqori daraja! Obro': {game.num(p['xp'])}\n" if lvl >= MAX_PLAYER_LEVEL else f"\n    {bar(p['xp'] - lo, hi - lo)} {p['xp'] - lo}/{hi - lo}\n") +
            f"💴 {money(p['yuan'])}   🍙 {game.food_str(p['food'])}\n"
            f"🗺 {tcount}/{MAX_TERRITORIES} hudud\n"
            f"⚔️ Urush: {war_s}\n"
            f"{'👑 Haqiqiy Don' if real else '🎩 Tokio Doni'}: {'<b>' + esc(don['gang']) + '</b>' if don else ('''🐍 Kisaki qo'lida!''' if held.get('kis') else '''🥷 bosqinchi qo'lida!''') if (held := game.garrison(hq)) else '''taxt bo'sh'''}")
    loan = await bank.get(uid, "loan")
    if loan:
        text += (f"\n🚨 <b>QARZ MUDDATI O'TGAN: {money(loan['due'])}</b> — har topganingizni bank oladi!" if loan["late"] else
                 f"\n💳 Bankdan qarz: <b>{money(loan['due'])}</b> — {game.left(loan['until'] - game.now())} qoldi")
    if x2 > 0:
        text += f"\n💥 <b>x2 DAROMAD</b> — {game.left(x2)} qoldi!"
    if p["shield_until"] > game.now():
        text += f"\n{'🛡 Himoya' if game.pack_shield(p) else '🐣 Yangilar himoyasi'}: {game.left(p['shield_until'] - game.now())}"
    gift = p["streak_day"] != progress.day_key()
    sale = await discount.active()
    war_b, casino_b = ("⚔️ Urush 🔥" if war else "⚔️ Urush", "war"), [("🎰 Kazino", await casino.app(uid))] if await casino.enabled() else []
    rows = [        # eski rejim: hamma tugma shu yerda
        [quest_btn(ready), gift_btn(gift), ("💼 Ishlar", "miss")],
        [("👥 To'dam", "gang"), ("🗺 Hududlar", "terr"), ("💴 Daromad", "income")],
        [war_b, ("🕵️ Razvedka", "sp:0:0")] + ([("🤝 Ittifoq", "ally")] if ALLIANCE_ON else casino_b),
        [("🦸 Personajlar", "hx"), ("🏋️ Mashg'ulot", "train"), ("🥊 Arena", "arena")],
        [("🌃 Tungi ko'cha", "street"), ("🏪 Hudud bozori", "mk:0")],
        [("🛒 Do'kon", "shop"), ("🏦 Bank", "bank"), ("🎩 Don taxti", "don")],
        [("🏆 Reyting", "top"), ("🗓 Mavsum", "season"), ("👤 Profil", "profile")],
        *([casino_b] if ALLIANCE_ON and casino_b else []),
    ] if p["menu_old"] else [
        [war_b, ("👥 To'dam", "gang")] + ([("🤝 Ittifoq", "ally")] if ALLIANCE_ON else []),
        [("💰 Pul topish" + (f" 🎁{ready + gift}" if ready or gift else ""), "earn"), ("🏪 Savdo", "trade")],
        [("🏆 Reyting", "top"), ("👤 Profil", "profile")] + casino_b,
    ]
    rows += [
        [("💎 VIP" + (f" −{sale['pct']}%" if sale else " do'kon"), "vip"), ("⚙️ Yana", "more")] + ([("🛠 Admin panel", "adm")] if uid in ADMIN_IDS or uid in staff.STAFF else []),
    ]
    if sale:
        text += f"\n🏷 {esc(sale['name'] or 'Chegirma')}: packlar −{sale['pct']}% — {game.left(sale['until'] - game.now())} qoldi"
    fest = await festival.active()
    if fest and not await festival.joined(uid, fest):
        text += f"\n🏮 {FESTIVALS[fest][0]} ketyapti!"
        rows.insert(0, [(f"{FESTIVALS[fest][0]} — qatnashish", "fest")])
    if bad := await trouble.waiting(uid):
        text += f"\n🌩 <b>{bad}</b>: chorasini ko'ring!"
        rows.insert(0, [(f"🌩 {bad} — chorasi", "tb")])
    elif trouble.line(p):
        text += "\n" + trouble.line(p)
    if night := await nights.now_on():
        text += f"\n🎬 {nights.title(night['key'])} ketyapti!"
        rows.insert(0, [(f"{nights.title(night['key'])} — kirish", "nt")])
    if inv:
        text += f"\n\n🚨 <b>BOSQIN!</b> {esc(inv['don'])} ({esc(inv['city'])})\n{invasion.clock(inv)}!"
        rows.insert(0, [("🚨 BOSQIN! Chegaraga odam yuborish", "inv")])
    if s := await qamal.mine(p):
        text += f"\n\n🏴 <b>QAMAL!</b> {s['gang']} ittifoqingiz ko'chalariga " + (f"{game.left(max(60, s['at'] - game.now()))}dan keyin keladi!" if s["at"] > game.now() else "bostirib kirdi!")
        rows.insert(0, [("🏴 QAMAL! Ko'chalarni himoya qilish", "qm")])
    if tcount == 0:
        rows.append([("🔨 Ishga borish", "work")])
    return text, rows


def quest_btn(ready):
    return (f"📋 Vazifa 🎁{ready if ready < 10 else ''}" if ready else "📋 Vazifalar", "quests")


def gift_btn(gift):
    return ("🎁 Sovg'a ❗" if gift else "🎁 Sovg'a", "gift")


def badge(p) -> str:
    return " " + premium.badge_html(p.get("badge") or "👑") if game.is_vip(p) else ""


def title(p) -> str:
    return f"🎖 <b>{p['title']}</b>\n" if p["title"] and game.is_vip(p) else ""


async def send_menu(message: Message, p):
    text, rows = await menu_view(p)
    await message.answer(text, reply_markup=kb(rows))


@router.message(CommandStart())
@router.message(Command("menu"))
async def cmd_start(msg: Message, state: FSMContext, player):
    await state.clear()
    if player is None:  # ro'yxatdan o'tish jarayonida /start bosilsa — qaytadan boshlaymiz
        await state.set_state(Reg.name)
        await ask_name(msg)
        return
    if not await run_pending(msg, player["user_id"]):
        await send_menu(msg, player)


async def run_pending(msg: Message, uid) -> bool:
    """Kanaldagi tugma orqali kelgan bo'lsa (promokod yoki festival) — bonusni o'zi beradi."""
    r = await db.one("SELECT * FROM pending WHERE user_id=?", uid)
    if not r:
        return False
    await db.run("DELETE FROM pending WHERE user_id=?", uid)
    if r["payload"].startswith("promo_"):
        from .life import use_promo
        await use_promo(msg, uid, r["payload"][6:])
    elif r["payload"].startswith(("gift_", "gw")):
        won = r["payload"].startswith("gw")
        text = await (giveaway.win(msg.bot, uid, r["payload"]) if won else giveaway.offer(msg.bot, uid, int(r["payload"][5:])))
        if text:
            await msg.answer(text, reply_markup=kb([[BACK]]))
        if (msg.text or "").startswith("/start g"):         # chatda ortiqcha xabar qolmasin
            await giveaway.wipe(msg.bot, uid, [msg.message_id])
    elif r["payload"].startswith("sa"):         # yordamchilar hisobotidan (acts.py)
        text, rows = await acts.answer(msg.bot, uid, r["payload"])
        await msg.answer(text, reply_markup=kb(rows or [[BACK]]))
        if (msg.text or "").startswith("/start sa"):
            await giveaway.wipe(msg.bot, uid, [msg.message_id])
    elif r["payload"].startswith(("cz", "kazino")):
        from . import casino as pages
        p = await game.get_player(uid)
        text, rows = await (pages.answer(p, r["payload"], msg.bot) if r["payload"] != "kazino" else pages.main(p))
        await msg.answer(text, reply_markup=kb(rows))
        if (msg.text or "").startswith("/start cz"):
            await giveaway.wipe(msg.bot, uid, [msg.message_id])
    else:
        await msg.answer(await festival.join(uid), reply_markup=kb([[("🌃 Tungi ko'chalar", "street"), ("📋 Vazifalar", "quests")], [BACK]]))
    return True


# ------------------------------------------------------------------ bosh menyu bo'limlari (⚔️ Urush — handlers/war.py)
@router.callback_query(F.data == "earn")
async def cb_earn(cb: CallbackQuery, player):
    uid = player["user_id"]
    p, ready = await game.get_player(uid), (await progress.overview(uid))["ready"]
    gift, pend, food = p["streak_day"] != progress.day_key(), 0.0, 0.0
    for t in await game.territories_of(uid):
        pend += await game.settle(t)
        food += t["food_pending"]
    text = (f"💰 <b>Pul topish</b>\n\n💴 Pulingiz: {money(p['yuan'])}\n🗺 Hududlarda yig'ilgan: <b>{money(pend)}</b> va <b>{game.food_str(food)}</b>\n"
            f"📋 Tayyor mukofotlar: {ready} ta\n🎁 Kunlik sovg'a: {'<b>sizni kutyapti!</b>' if gift else 'bugun olingan ✅'}")
    await show(cb, text, [[("💴 Daromad", "income"), quest_btn(ready), gift_btn(gift)],
                          [("💼 Ishlar", "miss"), ("🥊 Arena", "arena")], [("🌃 Tungi ko'cha", "street")] + ([("🎰 Kazino", "cz")] if await casino.enabled() else []), [BACK]])


@router.callback_query(F.data == "trade")
async def cb_trade(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    await show(cb, f"🏪 <b>Savdo</b>\n\n💴 Pulingiz: {money(p['yuan'])}\n\n🛒 <b>Do'kon</b> — odam, mototsikl va oziq\n🏘 <b>Hudud bozori</b> — ko'cha olish va sotish\n🏦 <b>Bank</b> — safe, ombor, kredit va omonat",
               [[("🛒 Do'kon", "shop"), ("🏘 Hudud bozori", "mk:0")], [("🏦 Bank", "bank"), BACK]])


@router.callback_query(F.data == "menu")
async def cb_menu(cb: CallbackQuery, state: FSMContext, player):
    await state.clear()
    text, rows = await menu_view(player)
    await show(cb, text, rows)


@router.callback_query(F.data.in_({"mode:old", "mode:new"}))
async def cb_mode(cb: CallbackQuery, state: FSMContext, player):
    """⚙️ Yana → bosh menyu ko'rinishi. Har bir o'yinchi o'ziga tanlaydi."""
    await state.clear()
    old = int(cb.data == "mode:old")
    await db.run("UPDATE players SET menu_old=? WHERE user_id=?", old, player["user_id"])
    await toast(cb, "🗂 Eski rejim: hamma tugma bosh menyuda" if old else "✨ Yangi rejim: tugmalar bo'limlarga yig'ildi")
    text, rows = await menu_view(await game.get_player(player["user_id"]))
    await show(cb, text, rows)


@router.callback_query(F.data == "check_sub")
async def cb_check(cb: CallbackQuery, state: FSMContext, player):
    if not await is_subscribed(cb.bot, cb.from_user.id, fresh=True):
        await alert(cb, "❌ Hali hammasiga obuna bo'lmadingiz!")
        return
    await toast(cb, "✅ Rahmat!")
    if player:
        if not await run_pending(cb.message, player["user_id"]):
            await send_menu(cb.message, player)
    else:
        await state.set_state(Reg.name)
        await ask_name(cb.message)


# ------------------------------------------------------------------ ro'yxatdan o'tish
@router.message(Reg.name, F.text)
async def reg_name(msg: Message, state: FSMContext):
    name = " ".join(msg.text.split())
    if not (2 <= len(name) <= 20) or not NAME_RE.match(name):
        await msg.answer("❗ Ism 2–20 belgidan iborat bo'lsin (harf, raqam, probel). Qayta yozing:")
        return
    await state.update_data(name=name)
    await state.set_state(Reg.gang)
    await msg.answer(f"Zo'r, <b>{esc(name)}</b>!\n\n🏴 Endi to'dangiz nomi nima bo'ladi? (3–20 belgi)")


@router.message(Reg.gang, F.text)
async def reg_gang(msg: Message, state: FSMContext):
    gang = " ".join(msg.text.split())
    if not (3 <= len(gang) <= 20) or not NAME_RE.match(gang):
        await msg.answer("❗ To'da nomi 3–20 belgidan iborat bo'lsin. Qayta yozing:")
        return
    if await game.get_player_by_gang(gang):
        await msg.answer("❗ Bu nomdagi to'da allaqachon bor. Boshqa nom o'ylab toping:")
        return
    name = (await state.get_data())["name"]
    try:
        t = await game.create_player(msg.from_user.id, msg.from_user.username, name, gang)
    except sqlite3.IntegrityError:      # xuddi shu soniyada boshqa odam shu nomni oldi
        await msg.answer("❗ Bu nom hozirgina band bo'ldi. Boshqa nom o'ylab toping:")
        return
    await state.clear()
    await book.add("gang", gang=gang, name=name)
    await news.record("news", f"🏴 Shaharda yangi to'da: <b>{esc(gang)}</b>, sardori {esc(name)}.")
    text = (f"🎉 <b>{esc(gang)}</b> to'dasi tuzildi!\n\n"
            f"Siz {START_MEMBERS} nafar oddiy talaba yigit bilan birga <b>{esc(game.tfull(t))}</b>ni "
            f"nazoratingizga oldingiz!\n\n"
            f"{TIERS[t['tier']]['emoji']} Bu {TIERS[t['tier']]['name']}dagi ko'cha — soatiga <b>{money(game.rate(t))}</b> daromad keladi.\n"
            f"🛡 Yigitlaringiz hozir hududni qo'riqlamoqda ({GUARD_HOURS} soat), keyin dam olishga ketishadi.\n"
            f"💰 Boshlang'ich pul: {money(START_YUAN)}\n"
            f"🐣 {NEWBIE_SHIELD_H} soat himoyadasiz — hech kim hujum qila olmaydi.\n\n"
            "👉 O'yinni 🎁 Sovg'a va 📋 Vazifalardan boshlaysiz. Tushunmagan joyingiz bo'lsa: /help")
    await msg.answer(text)
    await run_pending(msg, msg.from_user.id)
    from .face import ask           # oxirgi qadam: komiks uchun rasm, undan keyin bosh menyu
    await ask(msg, state, gang)


@router.message(Reg.name)
@router.message(Reg.gang)
async def reg_other(msg: Message):
    await msg.answer("Iltimos, matn ko'rinishida yozing.")


# ------------------------------------------------------------------ profil va reyting
async def status_text(uid, public=False, secret=True):
    """Profil matni. public — guruhdagi /status: odamlar, hududlar, mashg'ulot, mototsikl va kuch raqiblarga ko'rinmaydi.
    secret — maxfiy bitim odamlari ham yoziladi (yordamchi admin ochgan kartada — yo'q)."""
    await game.consume_food(uid)
    p = await game.get_player(uid)
    st = await game.member_stats(p["user_id"])
    total = sum(sum(s.values()) for s in st.values())
    ally = "yo'q"
    if p["commander_id"]:
        ally = f"<b>{esc(await db.val('SELECT name FROM alliances WHERE cid=?', p['commander_id']) or '—')}</b>"
    lvl = progress.level_of(p["xp"])
    text = (f"👤 <b>{esc(p['name'])}</b>{badge(p) + ' VIP' if game.is_vip(p) else ''} {p['medals']}\n{title(p)}"
            f"✨ {lvl}-daraja — {progress.title_of(lvl)} ({game.num(p['xp'])} obro', bu hafta {game.num(p['week_xp'])})\n"
            + (f"Lavozim: {ROLES[p['role']]}\n" if ALLIANCE_ON else "") + f"🏴 To'da: <b>{esc(p['gang'])}</b>\n"
            + (f"🤝 Ittifoq: {ally}\n" if ALLIANCE_ON else "") +
            f"💴 Pul: {money(p['yuan'])}\n"
            f"🍙 Oziq: {game.food_str(p['food'])}" + ("\n" if public else f" (to'da kuniga {await game.daily_food(uid)} ta yeydi)\n"
            f"🗺 Hududlar: {await game.territory_count(p['user_id'])}/{MAX_TERRITORIES}\n"
            f"👥 A'zolar: {total} ta — {game.count_str({u: sum(st[u].values()) for u in UNIT_ORDER})}\n"
            + (f"{extra}\n" if secret and (extra := await kisaki.own_line(p["user_id"])) else "") +
            f"🏍 Mototsikllar: eski {p['bikes_eski']}, ko'cha {p['bikes_kocha']}, kuchli {p['bikes_kuchli']}\n"
            f"💪 Kuch: {await game.power(p['user_id'])}" + (f" (shundan 🦸 uydagi personajlar: {hp[1]})" if (hp := (await heroes.home_power(p["user_id"])).get(p["user_id"])) else "") + "\n"))
    w = await db.one("SELECT COALESCE(MAX(CASE event WHEN 'battle_win' THEN n END),0) b, "
                     "COALESCE(MAX(CASE event WHEN 'capture' THEN n END),0) c, COALESCE(MAX(CASE event WHEN 'kill' THEN n END),0) k, "
                     "COALESCE(MAX(CASE event WHEN 'dead' THEN n END),0) d FROM counters WHERE user_id=? AND period='all'", uid)
    text += (("" if public else f"🏋️ Mashg'ulot: zarba {p['tr_atk']}, chidam {p['tr_def']}\n") +
             f"⚔️ G'alabalar: {w['b']}   🏴 Egallangan: {w['c']}   🥊 Arena: {p['arena']}\n"
             f"☠️ Yiqitgan: {w['k']}   🩸 Yo'qotgan: {w['d']}")
    if (await game.get_hq())["owner_id"] == uid:
        text = ("👑 <b>HAQIQIY DON</b>\n" if await don_.is_real(uid) else "🎩 <b>TOKIO DONI</b>\n") + text
    champ = await db.all("SELECT season, place FROM season_results WHERE kind='top' AND place<=3 AND user_id=? ORDER BY season", uid)
    if champ:
        text += "\n🏆 " + ", ".join(f"{c['season']}-mavsum {'🥇🥈🥉'[c['place'] - 1]}" for c in champ[-5:])
    if p["betrayals"] and ALLIANCE_ON:
        text += f"\n🗡 Xiyonatlar: {p['betrayals']}"
    return text + (f"\n{cry}" if (cry := game.motto(p)) else "")


@router.message(Command("status"), F.chat.type.in_({"group", "supergroup"}))
async def group_status(msg: Message, player):
    who, r = msg.from_user, msg.reply_to_message
    # mavzuli (forum) guruhda har bir xabar mavzuga "javob" bo'lib keladi — u hisobga olinmaydi
    if r and not r.forum_topic_created:
        if r.sender_chat and r.sender_chat.id == msg.chat.id:
            await msg.reply("🕶 Bu odam anonim admin sifatida yozgan — kimligi ko'rinmaydi.")
            return
        if r.from_user and not r.from_user.is_bot and not r.sender_chat and r.from_user.id != who.id:
            who = r.from_user
            player = await game.get_player(who.id)
    if player is None:
        me = await msg.bot.me()
        name = esc(who.first_name)
        await msg.reply(f"{name}, siz hali o'yinda ro'yxatdan o'tmagansiz." if who.id == msg.from_user.id else f"<b>{name}</b> hali o'yinga qo'shilmagan. Uni ham chaqiring!",
                        reply_markup=kb([[("🏯 O'yinni boshlash", f"https://t.me/{me.username}?start=go")]]))
        return
    text = await status_text(player["user_id"], public=True)
    p = await game.get_player(player["user_id"])
    if game.is_vip(p) and not p["premium_off"]:
        text = premium.apply(text)      # guruhda ham VIP profili premium emoji bilan
    from .looks import send_profile
    if not await send_profile(msg, p, text):
        await msg.reply(text)


TOPS = {"p": "💪 Kuch", "l": "🎖 Daraja", "b": "💴 Boylik", "w": "✨ Hafta", "a": "🥊 Arena", "i": "🤝 Ittifoq"}
TOP_WORDS = {"kuch": "p", "daraja": "l", "obro": "l", "boylik": "b", "yen": "b", "pul": "b", "hafta": "w", "arena": "a", "ittifoq": "i"}      # guruhda: /top boylik
if not ALLIANCE_ON:
    del TOPS["i"], TOP_WORDS["ittifoq"]
_top_cache: dict[str, tuple[float, list]] = {}


async def top_rows(tab):
    """Reyting 60 soniya eslab qolinadi — 200 kishi bossa ham baza bir marta hisoblaydi."""
    at, rows = _top_cache.get(tab, (0, []))
    if at > time.monotonic():
        return rows
    pw = game.POWER_SQL
    if tab == "p":
        rows = await db.all(
            "SELECT p.user_id, p.gang, p.badge, p.vip_until, COALESCE(m.n,0) n, CAST(COALESCE(m.pw,0) AS INTEGER) pw FROM players p "
            f"LEFT JOIN (SELECT owner_id, COUNT(*) n, SUM({pw}) pw FROM members m WHERE status='home' AND secret=0 GROUP BY owner_id) m "
            "ON m.owner_id=p.user_id WHERE p.banned=0 AND p.boss=0")
        crew = await heroes.home_power()
        for r in rows:
            r["pw"] += crew.get(r["user_id"], (0, 0))[1]
            r["val"] = f"💪 {game.num(r['pw'])}, {r['n']} kishi"
        rows.sort(key=lambda r: (-r["pw"], -r["n"], r["user_id"]))
    elif tab == "i":
        rows = await db.all(
            f"SELECT c.user_id, COALESCE((SELECT name FROM alliances WHERE cid=c.user_id), c.gang) gang, c.badge, c.vip_until, (SELECT COUNT(*) FROM players k WHERE k.commander_id=c.user_id) n, "
            f"(SELECT COUNT(*) FROM territories t JOIN players k ON k.user_id=t.owner_id WHERE k.commander_id=c.user_id) tc, "
            f"(SELECT CAST(COALESCE(SUM({pw}),0) AS INTEGER) FROM members m JOIN players k ON k.user_id=m.owner_id "
            f"WHERE k.commander_id=c.user_id) pw FROM players c WHERE c.role='qomondon' AND c.boss=0 ORDER BY tc DESC, pw DESC")
        for r in rows:
            r["val"] = f"👥 {r['n']}  🗺 {r['tc']}  💪 {r['pw']}"
    elif tab == "b":
        rows = await db.all("SELECT p.user_id, gang, badge, vip_until, MAX(0, yuan-COALESCE(b.due,0)) yuan FROM players p LEFT JOIN bank b "
                            "ON b.user_id=p.user_id AND b.kind='loan' WHERE banned=0 AND boss=0 ORDER BY 5 DESC, p.user_id")
        for r in rows:
            r["val"] = money(r["yuan"])
    elif tab == "l":
        rows = await db.all("SELECT user_id, gang, badge, vip_until, xp FROM players WHERE banned=0 AND boss=0 ORDER BY xp DESC, user_id")
        for r in rows:
            lvl = progress.level_of(r["xp"])
            r["val"] = f"{lvl}-daraja, {progress.title_of(lvl)} ({game.num(r['xp'])} ✨)"
    else:
        col = "week_xp" if tab == "w" else "arena"
        rows = await db.all(f"SELECT user_id, gang, badge, vip_until, {col} v FROM players WHERE banned=0 AND boss=0 "
                            f"ORDER BY {col} DESC, user_id")
        for r in rows:
            r["val"] = f"{r['v']}{' ✨' if tab == 'w' else ''}"
    _top_cache[tab] = (time.monotonic() + 60, rows)
    return rows


async def top_text(tab, uid=None):
    rows = await top_rows(tab)
    lines = [f"🏆 <b>Reyting — {TOPS[tab]}</b>\n"]
    for i, r in enumerate(rows[:10]):
        mark = "🥇🥈🥉"[i] if i < 3 else f"{i + 1}."
        lines.append(f"{mark} <b>{esc(r['gang'])}</b>{badge(r)} — {r['val']}")
    if not rows:
        lines.append("Hozircha hech kim yo'q.")
    my = next((i for i, r in enumerate(rows) if r["user_id"] == uid), None)
    if my is not None and my >= 10:
        lines.append(f"\nSizning o'rningiz: {my + 1} — {rows[my]['val']}")
    if tab == "p":
        lines.append("\n<i>💪 Kuchi ko'p to'da yuqorida turadi, teng bo'lsa — odam soni hal qiladi. Faqat uyida turganlar sanaladi: qo'riq, ish, jang, chegara, kasalxona, qamoq va damdagilar kirmaydi.</i>")
    if tab == "l":
        lines.append("\n<i>✨ Obro' ishlar, janglar va vazifalardan yig'iladi. Daraja teng bo'lsa, obro'si ko'p to'da yuqorida.</i>")
    if tab == "b":
        lines.append("\n<i>Faqat qo'ldagi pul sanaladi, bankdan olingan qarz ayriladi. 🔐 Safedagi pul ko'rinmaydi.</i>")
    if tab == "w":
        lines.append(f"\n🎁 Dushanba 00:00 da mukofot: {', '.join(money(x) for x in WEEK_PRIZES[:3])}, 4–10-o'rin {money(WEEK_PRIZES[3])}")
    return "\n".join(lines)


@router.callback_query(F.data.in_({"top", "top:p", "top:l", "top:b", "top:w", "top:a", "top:i"}))
async def cb_top(cb: CallbackQuery, player):
    tab = cb.data.partition(":")[2]
    tab = tab if tab in TOPS else "p"
    tabs = [(("• " if k == tab else "") + v, f"top:{k}") for k, v in TOPS.items()]
    await show(cb, await top_text(tab, player["user_id"]), [tabs[:3], tabs[3:], [("🗓 Mavsum", "season"), ("🎩 Don taxti", "don"), BACK]])


@router.message(Command("top"), F.chat.type.in_({"group", "supergroup"}))
async def group_top(msg: Message):
    word = (msg.text or "").split()[1:2]
    tab = TOP_WORDS.get(word[0].lower(), "p") if word else "p"
    await msg.reply(await top_text(tab) + "\n\n<i>Boshqalari: /top daraja, /top boylik, /top hafta, /top arena" + (", /top ittifoq" if ALLIANCE_ON else "") + "</i>")


# ------------------------------------------------------------------ daromad va ish
@router.callback_query(F.data == "income")
async def cb_income(cb: CallbackQuery, player):
    uid = player["user_id"]
    ts = await game.territories_of(uid)
    p = await game.get_player(uid)
    mult = 1 + VIP_INCOME_BONUS if game.is_vip(p) else 1
    pend = food = 0.0
    x2 = await game.x2_left()
    lines = ["💴 <b>Daromad</b>\n"] + ([f"💥 <b>x2 DAROMAD yoniq</b>, {game.left(x2)} qoldi. Pastdagi sonlar ikki barobar hisoblangan.\n"] if x2 else [])
    mult *= 2 if x2 else 1
    her = await girls.boost(uid)
    if her and ts:
        lines.append(f"🎀 Support girl: hamma hudud daromadi +{her:.0%}\n")
    mult *= 1 + her
    for t in ts:
        pend += await game.settle(t)
        food += t["food_pending"]
        lines.append(f"{game.ticon(t)} {esc(game.tname(t))} ⭐{t['level']} — {int(game.rate(t) * mult)} ¥ va {int(game.food_rate(t) * mult)} 🍙 /soat"
                     + (f" (🔧 {t['damage']}% zarar)" if t["damage"] else ""))
    if not ts:
        lines.append("Sizda hudud yo'q, daromad kelmaydi.")
    lines.append(f"\n💰 Yig'ilgan: <b>{money(pend)}</b> va <b>{game.food_str(food)}</b>")
    if game.is_vip(p):
        lines.append(f"👑 VIP: +{int(VIP_INCOME_BONUS * 100)}% daromad, {VIP_CAP_HOURS} soatgacha to'planadi")
    else:
        lines.append(f"⏳ Daromad ko'pi bilan {INCOME_CAP_HOURS} soat to'planadi — vaqtida yig'ib turing! "
                     f"(👑 VIP'da {VIP_CAP_HOURS} soat va +{int(VIP_INCOME_BONUS * 100)}%)")
    if player["role"] == "kapitan":
        lines.append(f"🤝 Qo'mondonga {round(ALLIANCE_TAX * 100)}% ulush o'tadi.")
    await show(cb, "\n".join(lines), [[("💴 Yig'ish", "collect")], [BACK]])


@router.callback_query(F.data == "collect")
async def cb_collect(cb: CallbackQuery, player):
    gross, tax, food, ftax = await game.collect(player["user_id"])
    if gross <= 0 and food <= 0:
        await alert(cb, "Hozircha yig'adigan daromad yo'q.")
        return
    msg = f"💴 {money(gross)} va 🍙 {food} oziq yig'ildi!"
    if tax or ftax:
        msg += f"\n🤝 Qo'mondonga ulush: {money(tax)} va {ftax} oziq"
    await alert(cb, msg)
    p = await game.get_player(player["user_id"])
    text, rows = await menu_view(p)
    await show(cb, text, rows)


WORKS = ["yuk tashuvchi bo'lib ishladingiz", "ramen do'konida idish yuvdingiz", "avtoyuvishda mashina yuvdingiz",
         "gazeta tarqatdingiz", "ustaxonada mototsikl ta'mirladingiz", "qurilishda g'isht tashidingiz"]


@router.callback_query(F.data == "work")
async def cb_work(cb: CallbackQuery, player):
    uid = player["user_id"]
    if await game.territory_count(uid):
        await alert(cb, "Ishga faqat hududi yo'q to'dalar boradi — sizda daromad bor.")
        return
    wait = 0 if player["boss"] else player["last_work"] + WORK_COOLDOWN - game.now()
    if wait > 0:
        await alert(cb, f"😮‍💨 Charchadingiz. Yana {game.left(wait)}dan keyin ishlash mumkin.")
        return
    pay = random.randint(WORK_MIN, WORK_MAX)
    await db.run("UPDATE players SET yuan=yuan+?, last_work=? WHERE user_id=?", pay, game.now(), uid)
    await alert(cb, f"🔨 Siz {random.choice(WORKS)} va {money(pay)} topdingiz!")
    text, rows = await menu_view(await game.get_player(uid))
    await show(cb, text, rows)


# ------------------------------------------------------------------ to'da va kasalxona


@router.callback_query(F.data == "gang")
async def cb_gang(cb: CallbackQuery, player):
    uid = player["user_id"]
    st = await game.member_stats(uid)
    lines = [f"👥 <b>{esc(player['gang'])}</b> to'dasi a'zolari\n"]
    for u in UNIT_ORDER:
        total = sum(st[u].values())
        if not total:
            continue
        parts = ", ".join(f"{STATUS_NAMES[s]} {n}" for s, n in st[u].items() if n)
        lines.append(f"{UNITS[u]['emoji']} <b>{UNITS[u]['name']}</b> — {total} ta ({parts})")
    hosp = sum(st[u]["hospital"] for u in UNIT_ORDER)
    jail = sum(st[u]["jail"] for u in UNIT_ORDER)
    lines.append(f"\nJami: {await game.member_total(uid)} kishi")
    if extra := await kisaki.own_line(uid):
        lines.append(extra)
    await game.consume_food(uid)
    p = await game.get_player(uid)
    lines.append(f"🏥 Kasalxona: {hosp}/{p['beds']} palata band — joy yetmasa, yaradorlar o'ladi yoki ketadi")
    lines.append("☠️ Jangda kuchingiz ko'p bo'lsa kam odam o'ladi, kuchli raqibga qarshi esa yiqilganlarning 65% igacha halok bo'ladi")
    if jail:
        lines.append(f"⛓ Qamoqda: {jail} kishi ({JAIL_HOURS} soatdan keyin chiqadi)")
    daily = await game.daily_food(uid)
    lines.append(f"🍙 Oziq: {game.food_str(p['food'])} — to'da kuniga {daily} ta yeydi"
                 + (f" (~{game.left(p['food'] / daily * 86400)}ga yetadi)" if daily else ""))
    lines.append("\nℹ️ Qo'riqchilarni xohlagan payt yuborasiz, "
                 f"{GUARD_LOCK_HOURS} soatdan keyin chaqirib olsa bo'ladi (urushda istalgan payt). Qo'riqda hudud bo'ylab "
                 f"yurganlar to'liq, uydagilar {int(HOME_FOOD * 100)}% oziq yeydi. Oziq tugasa, odamlar ketadi! {GUARD_HOURS} soatdan keyin qo'riqchilar dam olishga uyiga ketadi.")
    btn = [("🛡 Qo'riqchilar", "terr"), ("🛒 Yollash", "shop_u")]
    if hosp:
        btn.append((f"🏥 Davolatish {money(hosp * game.less(p, HEAL_COST))}", "heal"))
    if p["beds"] < MAX_BEDS:
        btn.append((f"🛏 Palata +1: {money(game.less(p, game.bed_price(p['beds'])))}", "bed"))
    if jail:
        btn.append((f"💸 Garov {money(jail * game.less(p, BAIL_PRICE))}", "bail"))
    await show(cb, "\n".join(lines), grid(btn + [BACK]))


@router.callback_query(F.data == "bed")
async def cb_bed(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    if p["beds"] >= MAX_BEDS:
        await alert(cb, f"Ko'pi bilan {MAX_BEDS} ta palata.")
        return
    price = game.less(p, game.bed_price(p["beds"]))
    if not await game.pay(p["user_id"], price, ", beds=beds+1"):
        await alert(cb, f"Pul yetmaydi: {money(price)} kerak.")
        return
    await progress.track(p["user_id"], "build")
    await alert(cb, f"🛏 Yashirin kasalxonaga yangi palata qo'shildi! Endi {p['beds'] + 1} ta joy bor.")
    await cb_gang(cb, player)


@router.callback_query(F.data == "bail")
async def cb_bail(cb: CallbackQuery, player):
    uid = player["user_id"]
    n = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND status='jail'", uid)
    p = await game.get_player(uid)
    cost = n * game.less(p, BAIL_PRICE)
    if not n:
        await alert(cb, "Qamoqda hech kim yo'q.")
        return
    if not await game.pay(uid, cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await db.run("UPDATE members SET status='home', until=NULL WHERE owner_id=? AND status='jail'", uid)
    await alert(cb, f"💸 Garov to'landi — {n} kishi qamoqdan chiqdi!")
    await cb_gang(cb, player)


@router.callback_query(F.data == "heal")
async def cb_heal(cb: CallbackQuery, player):
    uid = player["user_id"]
    n = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND status='hospital'", uid)
    p = await game.get_player(uid)
    cost = n * game.less(p, HEAL_COST)
    if not n:
        await alert(cb, "Kasalxonada hech kim yo'q.")
        return
    if not await game.pay(uid, cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await db.run("UPDATE members SET status='home', until=NULL WHERE owner_id=? AND status='hospital'", uid)
    await alert(cb, f"🏥 {n} ta a'zo davolandi va uyga qaytdi!")
    await cb_gang(cb, player)


# ------------------------------------------------------------------ do'kon
@router.callback_query(F.data == "shop")
async def cb_shop(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    await show(cb, f"🛒 <b>Do'kon</b>\n\n💴 Pulingiz: {money(p['yuan'])}",
               [[("👥 Odamlar", "shop_u"), ("🏍 Mototsikl", "shop_b"), ("🍙 Oziq", "food")], [BACK]])


def unit_price(u, p) -> int:
    """Odam yollash narxi: tajribali sardorga (UNIT_HI_LEVEL dan baland) qimmatroq."""
    return game.less(p, UNITS[u]["price_hi" if progress.level_of(p["xp"]) > UNIT_HI_LEVEL else "price"])


def unit_line(u, p):
    d = UNITS[u]
    beats = UNITS[BEATS[u]]
    return (f"{d['emoji']} <b>{d['name']}</b> — {money(unit_price(u, p))}   💪 Kuchi: <b>{game.unit_power(u)}</b>\n"
            f"   ⚔️{d['atk']} ❤️{d['hp']} 🛡{d['def']} 💨{d['agi']} 🍙{d['food']}/kun | {beats['emoji']} {beats['name']}dan ustun")


@router.callback_query(F.data == "shop_u")
async def cb_shop_units(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    p = await game.get_player(player["user_id"])
    lines = [f"👥 <b>Odam yollash</b>\n💴 Pulingiz: {money(p['yuan'])}   "
             f"👥 {await game.member_total(p['user_id'])} kishi\n{game.saved(p)}"]
    lines += [unit_line(u, p) for u in UNIT_ORDER]
    lines.append("\n✍️ — istagan sonni o'zingiz yozasiz")
    lines.append("🔄 Aylanma ustunlik: 🎒 → 🏏 → 🛵 → 👊 → 🎒 (ustun tur +50% zarba beradi)\n"
                 "<i>💪 kuch = ⚔️ zarba, ❤️ jon, 🛡 himoya va 💨 chaqqonlik birga. Reytingdagi 💪 shundan yig'iladi.</i>")
    rows = [[(f"{UNITS[u]['emoji']} +1", f"buyu:{u}:1"), (f"{UNITS[u]['emoji']} +10", f"buyu:{u}:10"),
             (f"{UNITS[u]['emoji']} +50", f"buyu:{u}:50"), (f"✍️ {UNITS[u]['emoji']}", f"uq:{u}")] for u in UNIT_ORDER]
    rows.append([("⬅️ Do'kon", "shop"), BACK])
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data.startswith("buyu:"))
async def cb_buy_unit(cb: CallbackQuery, player, state: FSMContext):
    _, u, n = cb.data.split(":")
    n = int(n)
    if u not in UNITS or n not in (1, 5, 10, 50):
        return
    uid = player["user_id"]
    p = await game.get_player(uid)
    cost = unit_price(u, p) * n
    if not await game.pay(uid, cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await game.add_members(uid, u, n)
    await progress.track(uid, "recruit", n)
    await alert(cb, f"✅ {n} ta {UNITS[u]['name']} to'dangizga qo'shildi!")
    await cb_shop_units(cb, player, state)


@router.callback_query(F.data == "shop_b")
async def cb_shop_bikes(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    p = await game.get_player(player["user_id"])
    lines = [f"🏍 <b>Mototsikllar</b>\n💴 Pulingiz: {money(p['yuan'])}\n{game.saved(p)}",
             "Hujumga faqat mototsikli bor a'zolar chiqadi (🛵 Mopedchining o'z mopedi bor).\n"]
    for k in BIKE_ORDER:
        b = BIKES[k]
        bonus = int(round((b["bonus"] - 1) * 100))
        lines.append(f"{b['emoji']} <b>{b['name']}</b> — {money(game.less(p, b['price']))}"
                     f"{f' (+{bonus}% zarba)' if bonus else ''} — sizda: {p['bikes_' + k]}")
    rows = [[((BIKES[k]["name"].split()[0] + " " if n == 1 else "") + f"+{n}", f"buyb:{k}:{n}") for n in (1, 10, 50)] + [("✍️", f"bq:{k}")] for k in BIKE_ORDER]
    rows.append([("⬅️ Do'kon", "shop"), BACK])
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data.startswith("buyb:"))
async def cb_buy_bike(cb: CallbackQuery, player, state: FSMContext):
    parts = cb.data.split(":")
    k, n = parts[1], int(parts[2]) if len(parts) > 2 else 1
    if k not in BIKES or n not in (1, 10, 50):
        return
    p = await game.get_player(player["user_id"])
    cost = game.less(p, BIKES[k]["price"]) * n
    if not await game.pay(p["user_id"], cost, f", bikes_{k}=bikes_{k}+?", n):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await alert(cb, f"✅ {n} ta {BIKES[k]['name']} sotib olindi!")
    await cb_shop_bikes(cb, player, state)


@router.callback_query(F.data == "food")
async def cb_food(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    uid = player["user_id"]
    await game.consume_food(uid)
    p = await game.get_player(uid)
    text = (f"🍙 <b>Oziq bozori</b>\n\n💴 Pulingiz: {money(p['yuan'])}\n🍙 Oziq: {game.food_str(p['food'])}\n"
            f"👥 To'dangiz kuniga {await game.daily_food(uid)} ta oziq yeydi\n\n"
            f"🟢 Sotish: {FOOD_LOT} oziq → {money(FOOD_SELL_PRICE)}\n"
            f"🔵 Sotib olish: {FOOD_LOT} oziq ← {money(FOOD_BUY_PRICE)}\n\n"
            "Har hudud soatiga oziq beradi — uni «💴 Daromad» bo'limidan yig'asiz.")
    rows = [[(f"🟢 Sotish {FOOD_LOT}", "fs:1"), (f"🟢 {FOOD_LOT * 5}", "fs:5"), ("✍️ Sotish", "fq:s")],
            [(f"🔵 Olish {FOOD_LOT}", "fb:1"), (f"🔵 {FOOD_LOT * 5}", "fb:5"), ("✍️ Olish", "fq:b")],
            [("⬅️ Do'kon", "shop"), BACK]]
    await show(cb, text, rows)


@router.callback_query(F.data.startswith(("fs:", "fb:")))
async def cb_food_trade(cb: CallbackQuery, player, state: FSMContext):
    kind, n = cb.data.split(":")
    n = int(n)
    if n not in (1, 5):
        return
    uid = player["user_id"]
    await game.consume_food(uid)
    amount = FOOD_LOT * n
    if kind == "fs":
        if not await db.change("UPDATE players SET food=food-?, yuan=yuan+? WHERE user_id=? AND food>=?", amount, FOOD_SELL_PRICE * n, uid, amount):
            await alert(cb, f"Oziq yetmaydi: {amount} ta kerak.")
            return
        done = f"🟢 {amount} oziq sotildi: +{money(FOOD_SELL_PRICE * n)}"
    else:
        cost = FOOD_BUY_PRICE * n
        if not await game.pay(uid, cost, ", food=food+?", amount):
            await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
            return
        done = f"🔵 {amount} oziq sotib olindi: −{money(cost)}"
    await progress.track(uid, "trade")
    await alert(cb, done)
    await cb_food(cb, player, state)


# ------------------------------------------------------------------ sonini yozib olish va sotish
# op: uq:<tur> — odam, bq:<moto> — mototsikl, fq:s / fq:b — oziq sotish / olish
OPS = [f"uq:{u}" for u in UNITS] + [f"bq:{b}" for b in BIKES] + ["fq:s", "fq:b"]
QTY_BACK = {"uq": "shop_u", "bq": "shop_b", "fq": "food"}


def qty_name(op, n) -> str:
    head, what = op.split(":")
    return f"{num(n)} " + (f"ta {UNITS[what]['name']}" if head == "uq" else f"ta {BIKES[what]['name']}" if head == "bq" else "🍙 oziq")


def qty_sum(op, n, p) -> int:
    """Necha ¥: oziqda yaxlitlash hech qachon o'yinchi foydasiga emas (aylantirib pul ishlab bo'lmaydi)."""
    head, what = op.split(":")
    if head == "fq":
        return n * FOOD_SELL_PRICE // FOOD_LOT if what == "s" else -(-n * FOOD_BUY_PRICE // FOOD_LOT)
    return n * (unit_price(what, p) if head == "uq" else game.less(p, BIKES[what]["price"]))


def qty_range(op, p) -> tuple:
    """(eng kam, hozir imkoni yetadigan eng ko'p)"""
    if op == "fq:s":
        return FOOD_TYPE_MIN, min(FOOD_TYPE_MAX, int(p["food"]))
    if op == "fq:b":
        return FOOD_TYPE_MIN, min(FOOD_TYPE_MAX, max(0, p["yuan"]) * FOOD_LOT // FOOD_BUY_PRICE)
    return 1, min(QTY_MAX, max(0, p["yuan"]) // qty_sum(op, 1, p))


async def qty_player(uid, op):
    if op[0] == "f":
        await game.consume_food(uid)
    return await game.get_player(uid)


async def qty_confirm(op, n, p, state):
    """Tasdiqlash sahifasi. Kelishuv state'da turadi: tugma ikki marta bosilsa ham bir marta bajariladi."""
    cost = qty_sum(op, n, p)
    await state.set_state(Player.qty)
    await state.update_data(op=op, deal=[n, cost])
    sell = op == "fq:s"
    after = p["yuan"] + (cost if sell else -cost)
    return (f"🧾 <b>{qty_name(op, n)}</b>\n\n{'🟢 Olasiz' if sell else '💴 Narxi'}: <b>{money(cost)}</b>\nPulingiz: {money(p['yuan'])} → {money(after)}\n\n"
            "To'g'rimi? Boshqa son kerak bo'lsa, shunchaki yozing.",
            [[("✅ Sotish" if sell else "✅ Sotib olish", f"{op}:ok:{n}")], [("❌ Bekor qilish", QTY_BACK[op[:2]])]])


@router.callback_query(F.data.in_(OPS))
async def cb_qty(cb: CallbackQuery, player, state: FSMContext):
    op = cb.data
    p = await qty_player(player["user_id"], op)
    lo, hi = qty_range(op, p)
    if hi < lo:
        await alert(cb, f"Oziq yetmaydi: kamida {lo} ta kerak." if op == "fq:s" else f"Pul yetmaydi: kamida {money(qty_sum(op, lo, p))} kerak.")
        return
    await state.clear()
    await state.set_state(Player.qty)
    await state.update_data(op=op)
    what = "Nechta oziq sotasiz?" if op == "fq:s" else "Nechta oziq olasiz?" if op == "fq:b" else f"Nechta {UNITS[op[3:]]['name'] if op[0] == 'u' else BIKES[op[3:]]['name']} olasiz?"
    await show(cb, f"✍️ <b>{what}</b>\n\nSonini yozing: {num(lo)} dan {num(hi)} gacha.\n💴 Pulingiz: {money(p['yuan'])}" + (f"\n🍙 Oziq: {game.food_str(p['food'])}" if op[0] == "f" else ""),
               [[(f"Eng ko'pi: {num(hi)}", f"{op}:max")], [("❌ Bekor qilish", QTY_BACK[op[:2]])]])


@router.callback_query(F.data.regexp(r"^[ubf]q:\w+:max$"))
async def cb_qty_max(cb: CallbackQuery, player, state: FSMContext):
    op = cb.data[:-4]
    if op not in OPS:
        return
    p = await qty_player(player["user_id"], op)
    lo, hi = qty_range(op, p)
    if hi < lo:
        await alert(cb, "Oziq yetmaydi." if op == "fq:s" else "Pul yetmaydi.")
        return
    await show(cb, *await qty_confirm(op, hi, p, state))


@router.message(Player.qty, F.text, ~F.text.startswith("/"))
async def msg_qty(msg: Message, player, state: FSMContext):
    op = (await state.get_data()).get("op")
    if op not in OPS:
        await state.clear()
        return
    s = re.sub(r"[\s.,'’ʻ]", "", msg.text)
    p = await qty_player(player["user_id"], op)
    lo, hi = qty_range(op, p)
    err = "Faqat son yozing. Masalan: 100" if not re.fullmatch(r"[0-9]{1,9}", s) else \
        f"Kamida {num(lo)} bo'lsin." if int(s) < lo else f"{'Oziq' if op == 'fq:s' else 'Pul'} yetmaydi yoki juda ko'p: hozir ko'pi bilan {num(max(0, hi))}." if int(s) > hi else ""
    if err:
        await msg.answer("❗ " + err, reply_markup=kb([[("❌ Bekor qilish", QTY_BACK[op[:2]])]]))
        return
    text, rows = await qty_confirm(op, int(s), p, state)
    await msg.answer(text, reply_markup=kb(rows))


@router.callback_query(F.data.regexp(r"^[ubf]q:\w+:ok:\d{1,9}$"))
async def cb_qty_ok(cb: CallbackQuery, player, state: FSMContext):
    head, what, _, n = cb.data.split(":")
    op, n, uid = f"{head}:{what}", int(n), player["user_id"]
    data = await state.get_data()
    if op not in OPS:
        return
    back = {"uq": cb_shop_units, "bq": cb_shop_bikes, "fq": cb_food}[head]
    if data.get("op") != op or (data.get("deal") or [0])[0] != n:
        await alert(cb, "Bu so'rov bajarilgan yoki eskirgan. Kerak bo'lsa, sonini qaytadan yozing.")
        await back(cb, player, state)
        return
    p = await qty_player(uid, op)
    if op == "fq:s" and FOOD_TYPE_MIN <= int(p["food"]) < n <= p["food"] * 1.05 + 5:       # tasdiqlaguncha to'da ozgina yeb qo'ygan: borini sotamiz
        n = int(p["food"])
        data["deal"][1] = qty_sum(op, n, p)
    cost = qty_sum(op, n, p)
    if cost != data["deal"][1]:         # shu orada daraja oshib, narx o'zgargan
        await alert(cb, "Narx o'zgardi, qaytadan tasdiqlang.")
        await show(cb, *await qty_confirm(op, n, p, state))
        return
    await state.clear()
    if op == "fq:s":
        ok = await db.change("UPDATE players SET food=food-?, yuan=yuan+? WHERE user_id=? AND food>=?", n, cost, uid, n)
    else:
        ok = await game.pay(uid, cost, *((", food=food+?", n) if head == "fq" else (f", bikes_{what}=bikes_{what}+?", n) if head == "bq" else ()))
    if not ok:
        await alert(cb, f"{'Oziq' if op == 'fq:s' else 'Pul'} yetmaydi: {num(n) + ' ta' if op == 'fq:s' else money(cost)} kerak.")
    else:
        if head == "uq":
            await game.add_members(uid, what, n)
            await progress.track(uid, "recruit", n)
        elif head == "fq":
            await progress.track(uid, "trade")
        await alert(cb, f"✅ {qty_name(op, n)} {'sotildi: +' if op == 'fq:s' else 'olindi: −'}{money(cost)}")
    await back(cb, player, state)


@router.callback_query(F.data == "noop")
async def cb_noop(cb: CallbackQuery):
    await toast(cb)
