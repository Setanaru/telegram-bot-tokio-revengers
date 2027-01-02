"""😡 Bezorilar qasosi: egasiz ko'chadan quvilgan mahalliy to'da guruhlarga bo'linib, ertasi kuni o'yinchilar ko'chasiga bosqin qiladi.

Ko'chani tortib olmaydi — yig'ilmagan daromadni talaydi. Urush yopiq kuni ham keladi.
Pastki qismi — admin yuboradigan mayda bezorilar (kind='adm'), qamalga kelgan to'da (kind='qamal', qamal.py) va Kisaki yuborganlar (kind='kis', schemes.py): ular haydalmasa, ko'cha egasiz qoladi."""
import json
import math
import random

from . import book, db, game
from .config import ATTACK_TRAVEL_MINUTES
from .data import *  # noqa: F401,F403
from .msg import group_post, notify
from . import heroes
from .progress import add_xp, track

now, esc, money = game.now, game.esc, game.money
HOUR, DAY = 3600, 86400


def midnight(ts) -> int:
    return ts - (ts + TZ_OFFSET) % DAY


def split(n, rng=random) -> list[int]:
    """Qochganlarni guruhlarga bo'ladi: kichik (4–5) yoki katta (10–12). Ortib qolgani guruhga yetmasa, tarqab ketadi."""
    out = []
    while n >= RAID_SMALL[0]:
        lo, hi = RAID_BIG if n >= RAID_BIG[0] and rng.random() < RAID_BIG_SHARE else RAID_SMALL
        out.append(min(n, rng.randint(lo, hi)))
        n -= out[-1]
    return out


def compose(k, rng=random) -> dict:
    units = {}
    if k >= RAID_BIG[0]:
        units["kaltakchi"] = 1          # katta guruhning boshlig'i
    for _ in range(k - sum(units.values())):
        u = rng.choices(["talaba", "bezori", "mopedchi"], RAID_MIX)[0]
        units[u] = units.get(u, 0) + 1
    return units


@db.whole
async def scatter(t, n, uid) -> int:
    """Ko'chasidan quvilgan n kishi ertaga qaytadi. Guruhlar sonini qaytaradi."""
    ts, groups = now(), split(n)
    for k in groups:
        at = midnight(ts) + DAY + random.randint(RAID_HOURS[0] * HOUR, RAID_HOURS[1] * HOUR)
        await db.run("INSERT INTO raids(units, home, by_uid, at, created) VALUES(?,?,?,?,?)", json.dumps(compose(k)), game.tname(t), uid, at, ts)
    return len(groups)


async def incoming(tid):
    return await db.one("SELECT * FROM raids WHERE territory_id=? AND done=0", tid)


async def pick_target(r):
    """Kimning ko'chasiga boradi: ko'pincha o'zini quvgan to'daga, aks holda tasodifiy o'yinchiga."""
    ts, size = now(), sum(json.loads(r["units"]).values())
    rows = await db.all(
        "SELECT t.id, t.owner_id FROM territories t JOIN players p ON p.user_id=t.owner_id WHERE t.special=0 AND p.banned=0 AND p.shield_until<=? "
        "AND p.last_seen>? AND t.shield_until<=? "
        "AND NOT EXISTS(SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) "
        "AND NOT EXISTS(SELECT 1 FROM raids x WHERE x.target=p.user_id AND x.done=0) "
        "AND (SELECT COUNT(*) FROM raids x WHERE x.target=p.user_id AND x.arrive_at>=?)<? "
        "AND (SELECT COUNT(*) FROM members m WHERE m.owner_id=p.user_id)>=?",
        ts, ts - RAID_ACTIVE_DAYS * DAY, ts, midnight(ts), RAID_PER_DAY, RAID_BIG_NEEDS if size >= RAID_BIG[0] else 0)
    by = {}
    for x in rows:
        by.setdefault(x["owner_id"], []).append(x["id"])
    if not by:
        return None, None
    uid = r["by_uid"] if r["by_uid"] in by and random.random() < RAID_REVENGE else random.choice(list(by))
    return uid, random.choice(by[uid])


@db.whole
async def set_out(bot, r):
    from .ui import kb
    ts = now()
    if ts - r["created"] > 3 * DAY:
        await db.run("UPDATE raids SET done=1, result='gone' WHERE id=?", r["id"])
        return
    day = midnight(ts)
    if not day + RAID_HOURS[0] * HOUR <= ts <= day + (RAID_HOURS[1] + 1) * HOUR:      # tunda kelmaydi (bot o'chib turgan bo'lsa)
        start = day + RAID_HOURS[0] * HOUR
        await db.run("UPDATE raids SET at=? WHERE id=?", (start if ts < start else start + DAY) + random.randint(0, 3 * HOUR), r["id"])
        return
    uid, tid = await pick_target(r)
    if not uid:
        await db.run("UPDATE raids SET at=? WHERE id=?", ts + 20 * 60, r["id"])
        return
    await db.run("UPDATE raids SET target=?, territory_id=?, arrive_at=? WHERE id=?", uid, tid, ts + ATTACK_TRAVEL_MINUTES * 60, r["id"])
    t, units = await game.get_territory(tid), json.loads(r["units"])
    guards = len(await game.guards_at(tid))
    why = "Kechagi mag'lubiyat uchun sizdan qasos olmoqchi!" if uid == r["by_uid"] else "Ko'chasidan quvilgan, endi o'ljani boshqalardan qidiryapti."
    await notify(bot, uid, f"😡 <b>BEZORILAR BOSQINI!</b>\n\n📍 {esc(game.tfull(t))}ga {esc(r['home'])} ko'chasidan quvilgan mahalliy bezorilar kelyapti: "
                           f"<b>{sum(units.values())} kishi</b> ({game.count_str(units)}).\n{why}\n\n"
                           f"⏱ {ATTACK_TRAVEL_MINUTES} daqiqadan keyin yetib keladi.\n🛡 Hozir qo'riqda: {guards} kishi\n\n"
                           "Yengsangiz — o'lja va obro', yengilsangiz — ko'chada yig'ilib turgan daromadni talab ketishadi. Ko'cha o'zingizda qoladi.",
                 kb([[("🛡 Qo'riqchi yuborish", f"g:{tid}"), ("🗺 Ko'chani ko'rish", f"t:{tid}")]]))


def who(r) -> tuple:
    """Kelganlar kim: (belgisi, nomi, «5 bezori» kabi yozuvchi). Qamalda raqib to'daning nomi yoziladi. Kisaki yuborganlar faqat qasosda o'zini tanitadi (home='Kisaki')."""
    if r["kind"] == "qamal":
        return "🏴", esc(r["home"]), lambda n: f"{esc(r['home'])}ning {n} yigiti"
    return ("🐍", "Kisaki yigitlari", lambda n: f"Kisakining {n} yigiti") if r["kind"] == "kis" and r["home"] else ("🥷", "Bezorilar", lambda n: f"{n} bezori")


async def battle(t, units, siege=True, icon="🥷", name="Bezorilar"):
    """Bezorilar qo'riqchilar bilan urishadi. (qo'riqchilar yutdimi, xabar satrlari, tirik bezorilar {tur: son}, yiqitilgan bezorilar, yo'qotishlar, qo'riqchilar egalari)"""
    uid = t["owner_id"]
    mine, guards, owners, leads = await game.defenders(t, weak=False)
    foes = [game.make_unit({"id": 0, "owner_id": 0, "type": u}) for u, n in units.items() for _ in range(n)]
    edge = game.matchup([foes, mine])
    foe_pw, my_pw = game.side_power(foes) * edge[0], game.side_power(mine) * edge[1]
    lines = [f"{icon} {name}: {len(foes)} kishi ({game.count_str(units)})",
             f"🛡 Qo'riqchilar: {len(guards)} kishi" + (f" ({game.count_str(game.count_members(guards))})" if guards else "")]
    if leads:
        lines.append("Yetakchi: " + " va ".join(f"<b>{heroes.name(h)}</b> ({heroes.level(h)}-daraja)" for h in leads))
    if mine:
        lines += ["", "📐 <b>Kuchlar hisobi</b> (hujum · chidam · kuch)", game.reckon(f"{icon} {name}", foes, edge[0]), game.reckon("🛡 Siz", mine, edge[1])]
        lines += [x for x in [game.buffs(mine, edge[1])] if x]          # bu xabar faqat ko'cha egasiga boradi
    lines.append("")
    won, lost = False, {}
    if siege and t["barricade_hp"] > 0:
        broken, dealt, k = game.siege(foes, t["barricade_hp"])
        for u in random.sample(foes, k):
            u["hp"] = 0
        await db.run("UPDATE territories SET barricade_hp=MAX(0, barricade_hp-?) WHERE id=?", dealt, t["id"])
        won = not broken
        lines.append(f"🚧 {name} to'siqni <b>buzib o'tdi</b>." if broken else f"🚧 {name} to'siqni <b>buza olmadi</b> va qochib ketdi!")
    if not won:
        if mine and any(u["hp"] > 0 for u in foes):
            w, st = game.simulate([foes, mine])
            won = w == 1
            lines += heroes.fired(st, [name, "Siz"])
            lines.append("⚔️ Qo'riqchilaringiz ularni <b>quvib yubordi</b>!" if won else "⚔️ Qo'riqchilaringiz ularni <b>to'xtata olmadi</b>.")
        elif not mine:
            lines.append("Ko'chada qo'riqchi yo'q edi.")
        else:
            won = True
    down = [u for u in mine if u["hp"] <= 0]
    if any(not u.get("hero") for u in down):
        lost = await game.handle_wounded(down, random.random() < DEATH_CHANCE, game.death_rate(my_pw, foe_pw, won))
        lines += [f"🩸 {x}" for x in ((f"{esc(owners[o]['gang'])}: " if o != uid else "") + game.loss_text(x) for o, x in lost.items())]
    lines += (await heroes.after_battle(mine)).values()
    lines.append("")
    alive = {}
    for u in foes:
        if u["hp"] > 0:
            alive[u["type"]] = alive.get(u["type"], 0) + 1
    return won, lines, alive, sum(1 for u in foes if u["hp"] <= 0), lost, owners


async def reward_win(bot, p, street, size, fell, lost, owners, name="Bezorilar") -> str:
    uid, loot = p["user_id"], size * NPC_LOOT
    await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", loot, uid)
    await add_xp(uid, RAID_XP)
    if fell:
        await track(uid, "kill", fell)
    for o in owners:
        if o != uid:
            await add_xp(o, RAID_XP)
            await notify(bot, o, f"🤝 Yigitlaringiz <b>{esc(p['gang'])}</b>ning {street} ko'chasini {'bezorilardan' if name == 'Bezorilar' else name + 'dan'} saqlab qoldi: +{RAID_XP} obro'"
                                 + (f"\n🩸 {game.loss_text(lost[o])}" if o in lost else ""))
    return f"🏆 <b>Ko'cha himoya qilindi!</b>\n💰 O'lja: {money(loot)}   ✨ +{RAID_XP} obro'"


@db.tagged("war")
@db.whole
async def fight(bot, r):
    if not await db.change("UPDATE raids SET done=1 WHERE id=? AND done=0", r["id"]):
        return
    t, p = await game.get_territory(r["territory_id"]), await game.get_player(r["target"])
    if not t or not p or t["owner_id"] != r["target"]:         # ko'cha bu orada boshqaga o'tgan
        await db.run("UPDATE raids SET result='gone' WHERE id=?", r["id"])
        return
    units = json.loads(r["units"])
    size = sum(units.values())
    won, body, _, fell, lost, owners = await battle(t, units)
    lines = ["😡 <b>BEZORILAR BOSQINI</b>", f"📍 {esc(game.tfull(t))}", ""] + body
    gang, street = esc(p["gang"]), esc(game.tname(t))
    if won:
        lines.append(await reward_win(bot, p, street, size, fell, lost, owners))
        short = f"🛡 <b>{gang}</b> {street}da {size} bezorining bosqinini qaytardi!"
    else:
        y, f = await game.grab_income(t)
        lines.append(f"😔 <b>Bezorilar ko'chani talab ketdi.</b>\n💸 Yo'qoldi: {money(y)} va {game.food_str(f)} yig'ilmagan daromad\n"
                     "🏠 Ko'cha o'zingizda qoldi. Qo'riqchi qo'ying va daromadni tez-tez yig'ib turing!")
        short = f"😡 {size} bezori <b>{gang}</b>ning {street} ko'chasini talab ketdi!"
    await db.run("UPDATE raids SET result=? WHERE id=?", "def" if won else "loot", r["id"])
    await notify(bot, p["user_id"], "\n".join(lines))
    await book.add("raid", gang=p["gang"], street=t["name"], size=size, win=bool(won))
    await group_post(bot, short, minor=True, kind="war")


# ------------------------------------------------------------------ admin yuboradigan mayda bezorilar 🥷
async def occupied(tid) -> bool:
    """Ko'chada haydash kerak bo'lgan bezorilar, qamalga kelganlar yoki Kisaki yigitlari bor (yoki kelyapti) — uni sotib yoki tashlab qutulib bo'lmaydi."""
    return bool(await db.val("SELECT 1 FROM raids WHERE territory_id=? AND kind!='npc' AND done=0", tid))


async def strong_targets(groups) -> list:
    """Kuch bo'yicha eng yuqori to'dalardan har biriga bitta ko'cha: [(uid, tid)]. Don hududi va oxirgi ko'chaga tegilmaydi."""
    ts = now()
    gangs = await db.all(
        f"SELECT p.user_id, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0) pw FROM players p "
        "WHERE p.banned=0 AND p.shield_until<=? AND (SELECT COUNT(*) FROM territories t WHERE t.owner_id=p.user_id)>=2 "
        "AND NOT EXISTS(SELECT 1 FROM raids x WHERE x.target=p.user_id AND x.done=0) ORDER BY pw DESC", ts)
    pool = gangs[:max(groups, math.ceil(len(gangs) * ROAM_TOP))]
    out = []
    for g in random.sample(pool, len(pool)):
        if len(out) >= groups:
            break
        t = await db.one("SELECT id FROM territories t WHERE owner_id=? AND special=0 AND shield_until<=? AND NOT EXISTS"
                         "(SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) ORDER BY RANDOM() LIMIT 1", g["user_id"], ts)
        if t:
            out.append((g["user_id"], t["id"]))
    return out


@db.whole
async def roam(bot, size, groups) -> int:
    """Bezorilarni ko'chaga chiqaradi va kanalda ogohlantiradi. Nechta guruh ketganini qaytaradi."""
    from .chats import CHATS
    from .festival import link
    from .ui import kb
    ts, targets = now(), await strong_targets(groups)
    for uid, tid in targets:
        await db.run("INSERT INTO raids(units, home, by_uid, at, target, territory_id, arrive_at, created, kind, stage) VALUES(?,?,?,?,?,?,?,?,'adm','go')",
                     json.dumps(compose(size)), "", 0, ts, uid, tid, ts + ATTACK_TRAVEL_MINUTES * 60, ts)
    if targets:
        text = ("🥷 <b>KO'CHALARDA MAYDA BEZORILAR YURIBDI!</b>\n\nHududingizni himoya qilishga tayyor turinglar!\n\n"
                "🛡 Qo'riqchisi yo'q ko'chani egallab olishadi. "
                f"{ROAM_HOLD_H} soat ichida haydamasangiz, ko'cha egasiz qoladi!")
        rows = kb([[("🏯 Botga o'tish", await link(bot, "go"))]])
        if CHATS["channel"]["id"]:
            await notify(bot, CHATS["channel"]["id"], text, rows)
        await group_post(bot, text, channel=False, markup=rows)
    return len(targets)


@db.whole
async def call_off() -> int:
    return await db.change("UPDATE raids SET done=1, result='gone' WHERE kind='adm' AND done=0")


@db.whole
async def hurt(t, span) -> int:
    """Ko'chaga zarar yetkazadi, yangi foizni qaytaradi."""
    await game.settle(t)            # shu paytgacha to'plangan daromad eski holatda hisoblansin
    d = min(MAX_DAMAGE, t["damage"] + random.randint(*span))
    await db.run("UPDATE territories SET damage=? WHERE id=?", d, t["id"])
    return d


@db.tagged("war")
@db.whole
async def roam_step(bot, r):
    from . import qamal
    from .ui import kb
    ts = now()
    t, p = await game.get_territory(r["territory_id"]), await game.get_player(r["target"])
    if not t or not p or t["owner_id"] != r["target"]:
        await db.run("UPDATE raids SET done=1, result='gone' WHERE id=?", r["id"])
        return
    uid, units, street = p["user_id"], json.loads(r["units"]), esc(game.tname(t))
    size, guards = sum(units.values()), len(await game.guards_at(t["id"])) + bool(await heroes.guards_of(t))
    (icon, name, them), sieged = who(r), r["kind"] == "qamal"
    send = kb([[("🛡 Qo'riqchi yuborish", f"g:{t['id']}"), ("🗺 Ko'chani ko'rish", f"t:{t['id']}")]])
    over = r["hold_until"] and ts >= r["hold_until"]

    if r["stage"] == "hold" and not over:
        if guards:
            await db.run("UPDATE raids SET stage='clash', until=? WHERE id=?", ts + ROAM_CLASH_MIN * 60, r["id"])
            await notify(bot, uid, f"⚔️ {street}: yigitlaringiz yetib keldi! {name} {size} kishi. Jang {ROAM_CLASH_MIN} daqiqadan keyin — "
                                   "yana kuch yuborishga ulgurasiz.", send)
        elif not r["warned"] and r["hold_until"] - ts <= 3600:
            await db.run("UPDATE raids SET warned=1 WHERE id=?", r["id"])
            await notify(bot, uid, f"⏰ <b>{street}ni yo'qotishingizga {game.left(r['hold_until'] - ts)} qoldi!</b>\nU yerda hali ham {them(size)} yuribdi "
                                   f"({game.count_str(units)}). Haydab yubormasangiz, ko'cha egasiz qoladi.", send)
        return

    first = r["stage"] == "go"
    if guards or (first and t["barricade_hp"] > 0):
        if sieged:
            await qamal.joined(r)
        won, body, alive, fell, lost, owners = await battle(t, units, first, icon, name)
        d = await hurt(t, ROAM_DAMAGE_WIN if won else ROAM_DAMAGE_LOSE)
        lines = [f"🏴 <b>QAMAL: {name.upper()}</b>" if sieged else "🐍 <b>KISAKI QASOSI</b>" if icon == "🐍" else "🥷 <b>MAYDA BEZORILAR HUJUMI</b>", f"📍 {esc(game.tfull(t))}", ""] + body
        if won:
            await db.run("UPDATE raids SET done=1, result='def' WHERE id=?", r["id"])
            lines.append(await reward_win(bot, p, street, size, fell, lost, owners, name))
            await notify(bot, uid, "\n".join(lines) + f"\n🏚 Ko'cha zarari: {d}%")
            await book.add("raid", gang=p["gang"], street=t["name"], size=size, win=True)
            await group_post(bot, f"🛡 <b>{esc(p['gang'])}</b> {street}dan {them(size)}ni haydab yubordi!", minor=True, kind="war")
            return
        await game.release_guards(t["id"])          # omon qolganlar uyga qochadi
        await db.run("UPDATE raids SET units=? WHERE id=?", json.dumps(alive), r["id"])
        if guards and not over:
            await db.run("UPDATE raids SET stage='clash', until=? WHERE id=?", ts + ROAM_HELP_MIN * 60, r["id"])
            await notify(bot, uid, "\n".join(lines) + "\n🚨 <b>HUDUDINGIZGA HUJUM BO'LDI!</b>\nQo'riqchilar qochishmoqda, dushman ustun!\n"
                                   f"{icon} Dushmandan qoldi: {sum(alive.values())} kishi ({game.count_str(alive)})\n🏚 Ko'cha zarari: {d}%\n\n"
                                   f"⏱ <b>{ROAM_HELP_MIN} daqiqa</b> ichida yordamchi kuch yuboring! Aks holda ular ko'chani egallab oladi.", send)
            if sieged:
                await qamal.alarm(bot, p, t, f"🚨 <b>{esc(p['gang'])}</b>ning {street} ko'chasi qulayapti! {name}dan {sum(alive.values())} kishi qoldi ({game.count_str(alive)}).\n⏱ <b>{ROAM_HELP_MIN} daqiqa</b> ichida yordam yuboring!")
            return
        units, size = alive, sum(alive.values())
    if over:
        await lose_street(bot, r, t, p)
        return
    # qo'riqchi yo'q — bezorilar ko'chani egallab yuradi
    until = r["hold_until"] or ts + ROAM_HOLD_H * 3600
    await db.run("UPDATE raids SET stage='hold', hold_until=? WHERE id=?", until, r["id"])
    d = await hurt(t, ROAM_DAMAGE_LOSE) if first and not guards else t["damage"]
    await notify(bot, uid, f"{icon} <b>{name.upper()} KO'CHANGIZDA YURIBDI!</b>\n\n📍 {esc(game.tfull(t))}\nQo'riqchi yo'q, {them(size)} ({game.count_str(units)}) "
                           f"bemalol yuribdi.\n🏚 Ko'cha zarari: {d}%\n\n⏳ {game.left(until - ts)} ichida haydab yubormasangiz, ko'cha <b>egasiz hududga aylanadi</b> "
                           "va siz undan ayrilasiz!", send)
    if sieged:
        await qamal.alarm(bot, p, t, f"🏴 {name} <b>{esc(p['gang'])}</b>ning {street} ko'chasini egalladi: {size} kishi ({game.count_str(units)}).\n⏳ {game.left(until - ts)} ichida birga haydab yubormasangiz, ko'cha egasiz qoladi!")


async def lose_street(bot, r, t, p):
    street, uid, name, by = esc(game.tname(t)), p["user_id"], (w := who(r)[1]), "bezorilardan" if w == "Bezorilar" else w + "dan"
    if await game.territory_count(uid) < 2:         # oxirgi ko'cha olinmaydi
        y, f = await game.grab_income(t)
        await db.run("UPDATE raids SET done=1, result='loot' WHERE id=?", r["id"])
        await notify(bot, uid, f"{who(r)[0]} {name} {street}ni talab ketdi: {money(y)} va {game.food_str(f)}. Bu oxirgi ko'changiz bo'lgani uchun o'zingizda qoldi.")
        return
    if not await db.change("UPDATE raids SET done=1, result='lost' WHERE id=? AND done=0", r["id"]):
        return
    await game.free_territory(t["id"])
    await db.run("UPDATE territories SET open=1 WHERE id=?", t["id"])
    await notify(bot, uid, f"💔 <b>{street} qo'lingizdan ketdi!</b>\n\n{name} {ROAM_HOLD_H} soat ko'chada yurdi va hech kim ularni haydamadi. "
                           "Endi bu egasiz hudud: urush ochilganda istagan to'da egallashi mumkin.")
    await book.add("raid", gang=p["gang"], street=t["name"], size=sum(json.loads(r["units"]).values()), win=False)
    await group_post(bot, f"💔 <b>{esc(p['gang'])}</b> {street}ni {by} himoya qila olmadi — ko'cha egasiz qoldi!", minor=True, kind="war")


async def gone(r):
    """Hisobi qayta-qayta xato bergan guruh tarqab ketadi: ko'chaga ham, odamlarga ham tegmaydi."""
    await db.run("UPDATE raids SET done=1, result='gone' WHERE id=?", r["id"])


async def tick(bot):
    ts = now()
    await db.each("bezorilar jangi", await db.all("SELECT * FROM raids WHERE done=0 AND kind='npc' AND arrive_at>0 AND arrive_at<=?", ts), lambda r: fight(bot, r), gone)
    await db.each("bezorilar yo'li", await db.all("SELECT * FROM raids WHERE done=0 AND kind='npc' AND arrive_at=0 AND at<=? ORDER BY at", ts), lambda r: set_out(bot, r), gone)
    await db.each("mayda bezorilar", await db.all("SELECT * FROM raids WHERE done=0 AND kind!='npc' AND "
                                                  "(stage='hold' OR (stage='go' AND arrive_at<=?) OR (stage='clash' AND until<=?))", ts, ts), lambda r: roam_step(bot, r), gone)
    await db.run("DELETE FROM raids WHERE done=1 AND created<?", ts - 7 * DAY)
