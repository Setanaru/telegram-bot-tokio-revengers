"""Kundalik o'yin: vazifalar, ishlar, arena, mashg'ulot, sovg'a, promokod, taklif, qo'llanma, sozlama."""
import html

from aiogram import F, Router
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, guide, progress, tune, world
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Player, alert, bar, grid, kb, show

router = Router()
esc = lambda s: html.escape(str(s), quote=False)
money = game.money


def reward_str(r) -> str:
    y, f, x = r
    return " ".join(([f"{y}¥"] if y else []) + ([f"{f}🍙"] if f else []) + ([f"{x}✨"] if x else []))


# ------------------------------------------------------------------ vazifalar
@router.callback_query(F.data.in_({"quests", "quests:w", "quests:c"}))
async def cb_quests(cb: CallbackQuery, player, tab=None):
    ov = await progress.overview(player["user_id"])
    tab = tab or cb.data.partition(":")[2] or "d"

    def line(t):
        mark = "✅" if t["claimed"] else "🎁" if t["ready"] else "▫️"
        star = f" ({'★' * t['stage']}{'☆' * (4 - t['stage'])})" if "stage" in t else ""
        out = f"{mark} {t['text']}{star}"
        if not t["claimed"]:
            out += f"\n    {bar(t['n'], t['goal'])} {t['n']}/{t['goal']} → {reward_str(t['reward'])}"
        return out

    if tab == "d":
        c = ov["chest"]
        lines = ["📋 <b>Kunlik vazifalar</b> (har kuni 00:00 da yangilanadi)\n", *map(line, ov["daily"]),
                 f"\n🧰 <b>Kunlik sandiq</b>: {min(c['n'], CHEST_NEED)}/{CHEST_NEED} vazifa → {reward_str(CHEST)}"
                 + (" ✅" if c["claimed"] else " 🎁" if c["ready"] else "")]
        c = ov["chest2"]
        lines.append(f"👑 <b>Oltin sandiq</b>: {min(c['n'], c['need'])}/{c['need']} vazifa → {reward_str(CHEST2)}"
                     + (" ✅" if c["claimed"] else " 🎁" if c["ready"] else ""))
    elif tab == "w":
        lines = ["🗓 <b>Haftalik vazifalar</b> (dushanba 00:00 da yangilanadi)\n", *map(line, ov["weekly"])]
    else:
        lines = ["🏅 <b>Umrbod yutuqlar</b> — har birida 4 bosqich\n", *map(line, ov["career"])]
    rows = []
    if ov["ready"]:
        rows.append([(f"🎁 Mukofotlarni olish ({ov['ready']})", "qclaim:" + tab)])
    rows.append([(("• " if tab == k else "") + name, data) for k, name, data in
                 (("d", "Kunlik", "quests"), ("w", "Haftalik", "quests:w"), ("c", "Yutuqlar", "quests:c"))])
    rows.append([BACK])
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data.startswith("qclaim:"))
async def cb_claim(cb: CallbackQuery, player):
    n, y, f, x = await progress.claim_all(player["user_id"])
    await alert(cb, f"🎁 {n} ta mukofot olindi!\n+{money(y)}, +{f} 🍙, +{x} obro'" if n else "Hozircha tayyor mukofot yo'q.")
    await cb_quests(cb, player, tab=cb.data[7:])


@router.callback_query(F.data == "gift")
async def cb_gift(cb: CallbackQuery, player):
    ok, streak, y, f = await progress.login_gift(player["user_id"])
    days = "\n".join(("✅" if i < (streak - 1) % 7 + 1 else "▫️") + f" {i + 1}-kun: {a}¥ va {b}🍙"
                     for i, (a, b) in enumerate(LOGIN_GIFTS))
    if ok:
        await alert(cb, f"🎁 {streak}-kun ketma-ket! +{y} ¥ va +{f} 🍙")
    text = (f"🎁 <b>Kunlik sovg'a</b>\n\n🔥 Ketma-ket: <b>{streak} kun</b>\n\n{days}\n\n"
            + ("Bugungi sovg'a berildi. " if ok else "Bugungi sovg'ani oldingiz. ")
            + f"Ertaga ham keling: {y if not ok else LOGIN_GIFTS[streak % 7][0]} ¥ kutyapti. "
              "Bir kun qoldirsangiz, 1-kundan boshlanadi.")
    await show(cb, text, [[("📋 Vazifalar", "quests"), BACK]])


# ------------------------------------------------------------------ ishlar
@router.callback_query(F.data == "miss")
async def cb_missions(cb: CallbackQuery, player):
    uid = player["user_id"]
    p = await game.get_player(uid)
    lvl = progress.level_of(p["xp"])
    act, done = await world.active_missions(uid), await world.missions_today(uid)
    home = sum((await game.home_counts(uid)).values())
    lines = ["💼 <b>Ishlar</b>\n\nUydagi yigitlaringiz ishlab pul va obro' topadi. Ish paytida ular qo'riqqa va jangga chiqolmaydi.\n"
             f"📅 Har bir ishga kuniga {MISSION_DAILY} marta borish mumkin (00:00 da yangilanadi).\n",
             f"🏠 Uyda bo'sh: {home} kishi   📌 Band: {len(act)}/{world.mission_slots(lvl)}\n"]
    for a in act:
        lines.append(f"⏳ {MISSIONS[a['key']]['title']} — {game.left(a['until'] - game.now() + 59)} qoldi")
    if act:
        lines.append("")
    btn = []
    for k in MISSION_ORDER:
        m = MISSIONS[k]
        info = (f"👥{m['n']} ⏱{game.left(m['min'] * 60)} → {m['yuan'][0]}–{m['yuan'][1]}¥"
                + (f" {m['food']}🍙" if m["food"] else "") + f" {m['xp']}✨")
        if lvl < m["level"]:
            lines.append(f"🔒 {m['title']} — {m['level']}-darajada ochiladi")
        else:
            n = done.get(k, 0)
            lines.append(f"{m['title']} — bugun {n}/{MISSION_DAILY}{' ✅' if n >= MISSION_DAILY else ''}\n    {info}")
            if n < MISSION_DAILY:
                btn.append((m["btn"], f"ms:{k}"))
    await show(cb, "\n".join(lines), grid(btn + [BACK]))


@router.callback_query(F.data.startswith("ms:"))
async def cb_mission_start(cb: CallbackQuery, player):
    key = cb.data[3:]
    if key not in MISSIONS:
        return
    p = await game.get_player(player["user_id"])
    ok, text = await world.start_mission(p["user_id"], key, progress.level_of(p["xp"]))
    await alert(cb, ("✅ " if ok else "❌ ") + text)
    if ok:
        await cb_missions(cb, player)


# ------------------------------------------------------------------ arena
@router.callback_query(F.data == "arena")
async def cb_arena(cb: CallbackQuery, player, note=""):
    p = await game.get_player(player["user_id"])
    used = await progress.today(p["user_id"], "arena")
    rank = await db.val("SELECT COUNT(*)+1 FROM players WHERE arena>? AND banned=0 AND boss=0", p["arena"])
    place = "reytingda ko'rinmaydi" if p["boss"] else f"{rank}-o'rin"
    text = ("🥊 <b>Arena</b>\n\nUrush bo'lmasa ham jang bor! Eng kuchli "
            f"{ARENA_SQUAD} yigitingiz o'zingizga teng raqib bilan sinashadi. Hech kim o'lmaydi va yaralanmaydi.\n\n"
            f"📈 Reyting: <b>{p['arena']}</b> ({place})\n🎟 Bugun: {used}/{ARENA_DAILY}\n"
            f"🏆 G'alaba: {ARENA_WIN[0]}¥ {ARENA_WIN[1]}✨   Mag'lubiyat: {ARENA_LOSE[0]}¥ {ARENA_LOSE[1]}✨" + note)
    rows = [[("🥊 Jang!", "arenago")]] if used < ARENA_DAILY else []
    await show(cb, text, rows + [[("🏆 Arena reytingi", "top:a"), BACK]])


@router.callback_query(F.data == "arenago")
async def cb_arena_go(cb: CallbackQuery, player):
    r = await world.arena_fight(player["user_id"])
    if isinstance(r, str):
        await alert(cb, r)
        return
    note = (f"\n\n{'🏆 <b>YUTDINGIZ!</b>' if r['won'] else '😤 <b>Yutqazdingiz.</b>'} Raqib: <b>{esc(r['foe'])}</b>\n"
            f"Siz: {game.count_str(r['mine'])}\nRaqib: {game.count_str(r['theirs'])}\n"
            f"Raund {r['st']['rounds']}, zarba {r['st']['hits']}, ustun zarba {r['st']['adv']}\n"
            f"📈 {r['delta']:+d}   💴 +{r['yuan']}   ✨ +{r['xp']}")
    await cb_arena(cb, player, note)


# ------------------------------------------------------------------ mashg'ulot
@router.callback_query(F.data == "train")
async def cb_train(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    lines = [f"🏋️ <b>Mashg'ulot zali</b>\n💴 Pulingiz: {money(p['yuan'])}\n{game.saved(p)}",
             "Butun to'dangizni doimiy kuchaytiradi — urushda, arenada va bosqinda ishlaydi.\n"]
    btn = []
    for k, (name, what) in TRAINS.items():
        lvl = p["tr_" + k]
        lines.append(f"{name}: {lvl}/{len(TRAIN_COST)} — {what} <b>+{TRAIN_BONUS[lvl]}%</b>"
                     + (f" (keyingi daraja: +{TRAIN_BONUS[lvl + 1]}%)" if lvl < len(TRAIN_COST) else " ✅ eng yuqori"))
        if lvl < len(TRAIN_COST):
            btn.append((f"{name} ⬆️ {money(game.less(p, TRAIN_COST[lvl + 1]))}", f"tr:{k}:{lvl + 1}"))
    await show(cb, "\n".join(lines), grid(btn) + [[BACK]])


@router.callback_query(F.data.startswith("tr:"))
async def cb_train_buy(cb: CallbackQuery, player):
    k, _, want = cb.data[3:].partition(":")
    if k not in TRAINS:
        return
    p = await game.get_player(player["user_id"])
    if want and want != str(p["tr_" + k] + 1):      # eski tugma yoki ikki marta bosish: bilmasdan qimmat keyingi daraja olinmasin
        await cb_train(cb, player)
        return
    cost = game.less(p, TRAIN_COST.get(p["tr_" + k] + 1))
    if not cost:
        await alert(cb, "Bu mashg'ulot eng yuqori darajada.")
        return
    if not await game.pay(p["user_id"], cost, f", tr_{k}=tr_{k}+1"):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await progress.track(p["user_id"], "train")
    await progress.track(p["user_id"], "build")
    await alert(cb, f"🏋️ {TRAINS[k][0]} {p['tr_' + k] + 1}-darajaga chiqdi!")
    await cb_train(cb, player)


# ------------------------------------------------------------------ yana: taklif, promokod, sozlama
@router.callback_query(F.data == "more")
async def cb_more(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    p = await game.get_player(player["user_id"])
    old = p["menu_old"]
    await show(cb, "⚙️ <b>Yana</b>\n\n📱 <b>Bosh menyu ko'rinishi</b>\n🗂 Eski rejim — hamma tugma bosh menyuning o'zida\n✨ Yangi rejim — tugmalar bo'limlarga yig'ilgan, menyu ixcham", [
        [("📖 Qo'llanma", "help:0"), ("📨 Do'stlar", "ref"), ("🎟 Promokod", "promo")],
        [("✏️ Nom almashtirish", "rename"), ("🔕 Mayda xabarlar ⏸" if p["mute"] else "🔔 Mayda xabarlar ✅", "mute")],
        [("🗂 Eski rejim" + " ✅" * old, "mode:old"), ("✨ Yangi rejim" + " ✅" * (not old), "mode:new")], [BACK]])


@router.callback_query(F.data == "mute")
async def cb_mute(cb: CallbackQuery, player, state: FSMContext):
    await db.run("UPDATE players SET mute=1-mute WHERE user_id=?", player["user_id"])
    await alert(cb, "Ish tugashi, kasalxona va qamoq xabarlari shu sozlamaga bog'liq. Hujum haqidagi xabarlar doim keladi.")
    await cb_more(cb, player, state)


@router.callback_query(F.data == "ref")
async def cb_ref(cb: CallbackQuery, player):
    uid = player["user_id"]
    me = await cb.bot.me()
    r = await db.one("SELECT COUNT(*) link, COUNT(p.user_id) joined, COALESCE(SUM(r.rewarded),0) grown FROM referrals r "
                     "LEFT JOIN players p ON p.user_id=r.user_id WHERE r.inviter=?", uid)
    await show(cb, f"📨 <b>Do'st taklif qilish</b>\n\nHavolangiz:\n<code>https://t.me/{me.username}?start=r{uid}</code>\n\n"
                   f"🎁 Do'stingiz darrov +{REF_WELCOME} ¥ oladi.\n"
                   f"🎁 U {REF_LEVEL}-darajaga chiqqach, siz +{REF_REWARD[0]} ¥ va +{REF_REWARD[1]} 🍙 olasiz. Cheklov yo'q: har bir do'st uchun beriladi!\n"
                   + (f"🤝 Ittifoq yaratsangiz, havolangiz bilan kelgan do'st darajasidan qat'i nazar unga qo'shila oladi.\n" if ALLIANCE_ON else "") + "\n"
                   + f"📊 <b>Natijangiz</b>\n🔗 Havolangizdan kirgan: <b>{r['link']} kishi</b>\n✅ Ro'yxatdan o'tgan: <b>{r['joined']}</b>\n"
                   f"⭐ {REF_LEVEL}-darajaga chiqqan: <b>{r['grown']}</b> (hammasi uchun bonus berilgan)", [[("⚙️ Yana", "more"), BACK]])


@router.callback_query(F.data == "promo")
async def cb_promo(cb: CallbackQuery, state: FSMContext):
    await state.set_state(Player.promo)
    await show(cb, "🎟 Promokodni yozing:", [[("❌ Bekor qilish", "more")]])


@db.tagged("promo")
async def use_promo(msg: Message, uid, code):
    pr = await db.one("SELECT * FROM promo WHERE code=?", code.strip()[:30])
    back = kb([[BACK]])
    if not pr:
        await msg.answer("❌ Bunday promokod yo'q.", reply_markup=back)
        return
    key = "promo:" + pr["code"].lower() + f":{pr['created']}"
    if await db.val("SELECT 1 FROM claims WHERE user_id=? AND key=?", uid, key):
        await msg.answer("Bu promokodni allaqachon ishlatgansiz.", reply_markup=back)
        return
    if not await db.change("UPDATE promo SET uses_left=uses_left-1 WHERE code=? AND uses_left>0", pr["code"]):
        await msg.answer("😔 Promokod tugab qolgan.", reply_markup=back)
        return
    await progress.claim(uid, key)
    await progress.reward(uid, pr["yuan"], pr["food"])
    await msg.answer(f"🎉 Promokod qabul qilindi! +{money(pr['yuan'])}, +{pr['food']} 🍙", reply_markup=back)


@router.message(Command("promo"))
async def cmd_promo(msg: Message, player, command: CommandObject, state: FSMContext):
    if player is None:
        return
    if command.args:
        await state.clear()
        await use_promo(msg, player["user_id"], command.args)
    else:
        await state.set_state(Player.promo)
        await msg.answer("🎟 Promokodni yozing:")


@router.message(Player.promo, F.text, ~F.text.startswith("/"))
async def msg_promo(msg: Message, player, state: FSMContext):
    await state.clear()
    await use_promo(msg, player["user_id"], msg.text)


# ------------------------------------------------------------------ qo'llanma
@router.callback_query(F.data.startswith("help:"))
async def cb_help(cb: CallbackQuery):
    tune.fresh()
    await show(cb, *guide.view(cb.data[5:]))


@router.message(Command("help"))
async def cmd_help(msg: Message):
    tune.fresh()
    text, rows = guide.view("")
    await msg.answer(text, reply_markup=kb(rows))
