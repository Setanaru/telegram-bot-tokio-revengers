"""Hududlar: ro'yxat, rivojlantirish, ta'mirlash, sotish, voz kechish, qo'riqchilar."""
import html
import json

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import db, game, girls, heroes, progress, raiders
from .. import msg as msg_
from ..data import *  # noqa: F401,F403
from ..ui import BACK, alert, cut, grid, show, toast

router = Router()
esc = lambda s: html.escape(str(s), quote=False)
money = game.money


async def own_territory(cb, player, tid):
    t = await game.get_territory(tid)
    if not t or t["owner_id"] != player["user_id"]:
        await alert(cb, "Bu hudud endi sizniki emas.")
        return None
    return t


@router.callback_query(F.data == "terr")
async def cb_terr(cb: CallbackQuery, player):
    uid = player["user_id"]
    ts = await game.territories_of(uid)
    x2, her = await game.x2_left(), 1 + await girls.boost(uid)
    lines = [f"🗺 <b>Hududlaringiz</b> ({len(ts)}/{MAX_TERRITORIES})\n"] + ([f"💥 x2 daromad yoniq: {game.left(x2)} qoldi\n"] if x2 else []) + ([f"🎀 Support girl: hamma hudud daromadi +{her - 1:.0%}\n"] if her > 1 and ts else [])
    rows, btn = [], []
    for t in ts:
        gs = await game.guards_at(t["id"])
        g, ally = len(gs), sum(m["owner_id"] != uid for m in gs)
        warn = " ⚠️" if not g else ""
        bar = f", 🚧{t['barricade_level']} ({int(t['barricade_hp'])} HP)" if t["barricade_level"] else ""
        lines.append(f"{game.ticon(t)} <b>{esc(game.tname(t))}</b> ⭐{t['level']} — {int(game.rate(t) * (2 if x2 else 1) * her)} ¥/soat, "
                     f"🛡 {g} qo'riqchi{f' ({ally} tasi ittifoqdan)' if ally else ''}{warn}{bar}" + (f", 🔧 {t['damage']}%" if t["damage"] else ""))
        btn.append((cut(game.tbtn(t) if g else "⚠️ " + game.tshort(t)), f"t:{t['id']}"))
    if not ts:
        lines.append("Sizda hudud yo'q. Hududni urushda egallang — "
                     "raqib hududiga yoki egasiz ko'chaga bikelarda boring. Yoki bozordan boshqa sardordan sotib oling.")
    away = await game.helping(uid)
    if away:
        lines.append("\n🤝 <b>Ittifoqdoshlarda turgan odamlaringiz</b>")
        for x in away:
            lines.append(f"• {esc(x['gang'])} — {esc(game.tname(x))}: {x['n']} kishi, {game.left(x['until'] - game.now())}dan keyin qaytadi")
            rows.append([(f"🤝 {x['name']}: {x['n']} kishi — qaytarish", f"g:{x['id']}")])
    due = (await game.get_player(uid))["street_pass"]
    if due:
        lines.append(f"\n💎 Packingizdan <b>{due} ta 1-toifa hudud</b> kutyapti." + ("" if await game.slots_used(uid) < MAX_TERRITORIES else " Avval joy bo'shating: ko'cha soting yoki voz keching."))
        rows.append([("💎 1-toifa hududni olish", "t1get")])
    rows = grid(btn) + rows + [[("🏴 To'dalar", "tl:o:0"), ("🏙 Egasizlar", "tl:f:0"), ("🌫 Noma'lum", "tl:u:0")]]
    rows += [([("⚖️ Teng taqsimlash", "gdist")] if ts else []) + [("🏪 Hudud bozori", "mk:0")], [BACK]]
    lines.append("\n" + ", ".join(f"{x['emoji']} {x['name']} ×{x['mult']}" for x in TIERS.values()) + " — toifa daromadni belgilaydi")
    lines.append("⚠️ — qo'riqchisiz hudud (to'sig'i bo'lmasa, hujumda jangsiz qo'ldan ketadi!)")
    lines.append("⚖️ — uydagi hamma yigitni ko'chalaringizga teng bo'lib qo'riqqa yuboradi" if ts else "")
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data == "t1get")
async def cb_top_street(cb: CallbackQuery, player):
    uid = player["user_id"]
    t = await game.claim_street(uid)
    if t:
        await alert(cb, f"💎 {game.tname(t)} endi sizniki! Qo'riqchi qo'yishni unutmang.")
    else:
        await alert(cb, f"Joy yo'q: hududlaringiz (yo'ldagi hujumlar bilan) {MAX_TERRITORIES} ta. Bittasini soting yoki voz keching." if (await game.get_player(uid))["street_pass"]
                    else "Kutayotgan hududingiz yo'q.")
    await cb_terr(cb, player)


LIST_PAGE = 10


@router.callback_query(F.data.startswith("tl:"))
async def cb_all_names(cb: CallbackQuery):
    """Tokio xaritasi: o — to'dalar hududlari (egasi bilan), f — egasiz ochiq ko'chalar, u — admin hali ochmaganlari."""
    kind, _, page = cb.data[3:].partition(":")
    if kind == "u":
        await show(cb, "🌫 <b>Hali o'rganilmagan hududlar</b>\n\nBu hududlar hali o'rganilmagan. U yerlar admin tomonidan kashf qilinadi.",
                   [[("⬅️ Hududlar", "terr"), BACK]])
        return
    if kind != "f":         # eski xabarlardagi «tl:3» tugmalari ham shu yerga keladi
        kind = "o"
    free = kind == "f"
    where = "t.owner_id IS NULL AND t.open=1 AND t.special=0" if free else "t.owner_id IS NOT NULL"
    n = await db.val(f"SELECT COUNT(*) FROM territories t WHERE {where}")
    pages = max(1, -(-n // LIST_PAGE))
    page = min(int(page) if page.isdigit() else 0, pages - 1)
    ts = await db.all(f"SELECT t.*, p.gang FROM territories t LEFT JOIN players p ON p.user_id=t.owner_id WHERE {where} "
                      f"ORDER BY {'t.tier, t.ward, t.name' if free else 'p.gang COLLATE NOCASE, t.special DESC, t.tier, t.name'}, t.id LIMIT ? OFFSET ?",
                      LIST_PAGE, page * LIST_PAGE)
    text = f"🏙 <b>Egasiz hududlar</b> — {n} ta\n\n" if free else f"🏴 <b>To'dalar hududlari</b> — {n} ta\n\n"
    for i, t in enumerate(ts, page * LIST_PAGE + 1):
        text += f"{i}. {game.ticon(t)} {esc(game.tname(t))}" + ((" 🥷" if game.npc_counts(t) else "") if free else f" — <b>{esc(t['gang'])}</b>") + "\n"
    text += "" if ts else "Hozircha bunday hudud yo'q.\n"
    if free and ts:
        text += "\n🥷 — mahalliy to'da qo'riqlaydi. Egasiz hududlarni urush ochilganda egallash mumkin.\n"
    text += f"\nSahifa: {page + 1}/{pages}" if pages > 1 else ""
    await show(cb, text, [([("◀️", f"tl:{kind}:{page - 1}")] if page else []) + ([("▶️", f"tl:{kind}:{page + 1}")] if page + 1 < pages else []),
                          [("⬅️ Hududlar", "terr"), BACK]])


async def terr_view(cb, player, t):
    await game.settle(t)
    x2, her = await game.x2_left(), 1 + await girls.boost(player["user_id"])
    p = await game.get_player(player["user_id"])
    guards = await game.guards_at(t["id"])
    mine = [m for m in guards if m["owner_id"] == player["user_id"]]
    ally = len(guards) - len(mine)
    lines = [f"📍 <b>{esc(game.tfull(t))}</b>\n",
             "🎩 Don hududi — kim olsa, o'sha Don!" if t["special"] else f"{TIERS[t['tier']]['emoji']} {TIERS[t['tier']]['name']}: {TIERS[t['tier']]['about']} (daromad ×{TIERS[t['tier']]['mult']})",
             f"⭐ Daraja: {t['level']}/{MAX_LEVEL}",
             f"💴 Daromad: {int(game.rate(t) * (2 if x2 else 1) * her)} ¥/soat{' (💥 x2 bilan)' if x2 else ''} (to'plangan: {money(t['pending'])})",
             (f"🔧 Zarar: {t['damage']}% — har soatda {int(game.rate(dict(t, damage=0)) - game.rate(t))} ¥ yo'qotyapsiz, ta'mirlang!"
              if t["damage"] else "🔧 Shikastlanmagan, yaxshi holatda"),
             f"🛡 Qo'riqchilar: {game.count_str(game.count_members(mine))}" + (f" + ittifoqdan {ally}: " + await helpers_text(guards, player["user_id"]) if ally else ""),
             f"🛡 Himoya bonusi: +{int(DEFENSE_BONUS_PER_LEVEL * 100 * (t['level'] - 1))}% zarba",
             (f"🚧 To'siq: {t['barricade_level']}-daraja — {int(t['barricade_hp'])}/"
              f"{BARRICADE[t['barricade_level']]['hp']} HP" if t["barricade_level"]
              else "🚧 To'siq yo'q — dushman to'g'ridan-to'g'ri kirib keladi")]
    for boss in await heroes.guards_of(t, hungry=True):
        lines.append(f"Yetakchi: <b>{heroes.name(boss)}</b>, {heroes.level(boss)}-daraja" + ("" if heroes.fit(boss) else " — ⚠️ och, jang qilmaydi!"))
    if her > 1:
        lines.append(f"🎀 Support girl: daromad +{her - 1:.0%} (hisobga qo'shilgan)")
    if game.weakness(t):
        lines.append(f"🧨 Razvedka himoyangizni {t['weak_pct']}% zaiflashtirdi: {game.left(t['weak_until'] - game.now() + 59)} qoldi")
    if t["shield_until"] > game.now():
        lines.append(f"🕊 Tinchlik: yana {game.left(t['shield_until'] - game.now() + 59)} hujum qilib bo'lmaydi")
    for a in await db.all("SELECT * FROM attacks WHERE territory_id=? AND done=0 AND kis!=2 ORDER BY arrive_at, id LIMIT 8", t["id"]):
        att = await game.attacker(a)
        lines.append(f"\n🚨 <b>{esc(att['gang'])}</b>: {game.attack_state(a, t)}")
    r = await raiders.incoming(t["id"])
    if r:
        who, ts_, (icon, name, _) = game.count_str(json.loads(r["units"])), game.now(), raiders.who(r)
        lines.append(f"\n{icon} <b>{name} ko'changizda yuribdi</b>: {who}!\n⏳ {game.left(max(60, r['hold_until'] - ts_))} ichida haydamasangiz, ko'cha egasiz qoladi" if r["stage"] == "hold"
                     else f"\n{icon} <b>{name}</b> bilan jang: {who}! ⏱ {game.left(max(0, r['until'] - ts_) + 59)}" if r["stage"] == "clash"
                     else f"\n{icon if icon != '🥷' else '😡'} <b>{name}</b> kelyapti: {who}! ⏱ {game.left(max(0, r['arrive_at'] - ts_) + 59)}")
    btn = [("🛡 Qo'riqchilar", f"g:{t['id']}")]
    cost = game.less(p, game.upgrade_cost(t))
    if cost:
        btn.append((f"⭐ {t['level'] + 1}-daraja: {money(cost)}", f"tup:{t['id']}"))
    if t["damage"]:
        btn.append((f"🔧 Ta'mirlash: {money(game.less(p, game.repair_cost(t)))}", f"trp:{t['id']}"))
    nxt = BARRICADE.get(t["barricade_level"] + 1)
    if nxt:
        btn.append((f"🚧 {t['barricade_level'] + 1}-to'siq: {money(game.less(p, nxt['cost']))}", f"bar:{t['id']}"))
    if t["barricade_level"] and t["barricade_hp"] < BARRICADE[t["barricade_level"]]["hp"]:
        btn.append((f"🔨 Tiklash: {money(game.less(p, barricade_repair_cost(t)))}", f"barr:{t['id']}"))
    rows = grid(btn)
    listed = await db.val("SELECT price FROM market WHERE territory_id=?", t["id"])
    if listed:
        lines.append(f"🏷 Sotuvda: {money(listed)} — xaridor kutilyapti")
        rows.append([("❌ E'lonni olish", f"mx:{t['id']}"), ("✏️ Narxi", f"ts:{t['id']}")])
    elif not t["special"]:
        rows.append([("🏷 Sotuvga qo'yish", f"ts:{t['id']}"), ("🏳 Voz kechish", f"ta:{t['id']}")])
    rows.append([("⬅️ Hududlar", "terr"), BACK])
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data.startswith("t:"))
async def cb_t(cb: CallbackQuery, player, state: FSMContext):
    await state.clear()
    t = await own_territory(cb, player, int(cb.data[2:]))
    if t:
        await terr_view(cb, player, t)


@router.callback_query(F.data.startswith("tup:"))
async def cb_upgrade(cb: CallbackQuery, player):
    t = await own_territory(cb, player, int(cb.data[4:]))
    if not t:
        return
    p = await game.get_player(player["user_id"])
    cost = game.less(p, game.upgrade_cost(t))
    if not cost:
        await alert(cb, "Hudud allaqachon maksimal darajada.")
        return
    await game.settle(t)
    if not await game.pay(p["user_id"], cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await db.run("UPDATE territories SET level=level+1 WHERE id=?", t["id"])
    await progress.track(player["user_id"], "build")
    await alert(cb, f"⬆️ Hudud ⭐{t['level'] + 1} darajaga ko'tarildi! Daromad: {int(game.rate(dict(t, level=t['level'] + 1)))} ¥/soat")
    await terr_view(cb, player, await game.get_territory(t["id"]))


@router.callback_query(F.data.startswith("trp:"))
async def cb_repair(cb: CallbackQuery, player):
    t = await own_territory(cb, player, int(cb.data[4:]))
    if not t or not t["damage"]:
        return
    p = await game.get_player(player["user_id"])
    cost = game.less(p, game.repair_cost(t))
    await game.settle(t)
    if not await game.pay(p["user_id"], cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await db.run("UPDATE territories SET damage=0 WHERE id=?", t["id"])
    await progress.track(player["user_id"], "build")
    await alert(cb, "🔧 Hudud to'liq ta'mirlandi!")
    await terr_view(cb, player, await game.get_territory(t["id"]))


def barricade_repair_cost(t) -> int:
    return int((BARRICADE[t["barricade_level"]]["hp"] - t["barricade_hp"]) * BARRICADE_REPAIR_PER_HP)


@router.callback_query(F.data.startswith("bar:"))
async def cb_barricade(cb: CallbackQuery, player):
    t = await own_territory(cb, player, int(cb.data[4:]))
    if not t:
        return
    nxt = BARRICADE.get(t["barricade_level"] + 1)
    if not nxt:
        await alert(cb, "To'siq allaqachon eng kuchli darajada.")
        return
    if await game.seen_attack_on(t["id"]):
        await alert(cb, "Dushman yo'lda — hozir qurilish qilib bo'lmaydi!")
        return
    p = await game.get_player(player["user_id"])
    cost = game.less(p, nxt["cost"])
    if not await game.pay(p["user_id"], cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await db.run("UPDATE territories SET barricade_level=barricade_level+1, barricade_hp=? WHERE id=?", nxt["hp"], t["id"])
    await progress.track(player["user_id"], "build")
    await alert(cb, f"🚧 Ko'chaga kirishda {t['barricade_level'] + 1}-darajali to'siq qurildi ({nxt['hp']} HP)!")
    await terr_view(cb, player, await game.get_territory(t["id"]))


@router.callback_query(F.data.startswith("barr:"))
async def cb_barricade_repair(cb: CallbackQuery, player):
    t = await own_territory(cb, player, int(cb.data[5:]))
    if not t or not t["barricade_level"]:
        return
    if await game.seen_attack_on(t["id"]):
        await alert(cb, "Dushman yo'lda — hozir ta'mirlab bo'lmaydi!")
        return
    p = await game.get_player(player["user_id"])
    cost = game.less(p, barricade_repair_cost(t))
    if not await game.pay(p["user_id"], cost):
        await alert(cb, f"Pul yetmaydi: {money(cost)} kerak.")
        return
    await db.run("UPDATE territories SET barricade_hp=? WHERE id=?", BARRICADE[t["barricade_level"]]["hp"], t["id"])
    await progress.track(player["user_id"], "build")
    await alert(cb, "🔨 To'siq to'liq tiklandi!")
    await terr_view(cb, player, await game.get_territory(t["id"]))


async def can_drop(cb, t):
    if t["special"]:
        await alert(cb, "Don hududidan voz kechib bo'lmaydi.")
        return False
    if await raiders.occupied(t["id"]):
        await alert(cb, "Ko'chada bezorilar bor — avval ularni haydang!")
        return False
    if await game.active_attack_on(t["id"]):
        await alert(cb, "Hududga hujum ketmoqda — hozir buni qilib bo'lmaydi!" if await game.seen_attack_on(t["id"]) else game.BUSY)
        return False
    return True


@router.callback_query(F.data.startswith("ta:"))
async def cb_abandon(cb: CallbackQuery, player):
    t = await own_territory(cb, player, int(cb.data[3:]))
    if t and await can_drop(cb, t):
        await show(cb, f"🏳 <b>{esc(game.tname(t))}</b> hududidan tekinga voz kechasizmi?\n"
                       "To'plangan daromad yig'ib olinadi, qo'riqchilar uyga qaytadi.",
                   [[("✅ Ha", f"tay:{t['id']}"), ("❌ Yo'q", f"t:{t['id']}")]])


@router.callback_query(F.data.startswith("tay:"))
async def cb_abandon_yes(cb: CallbackQuery, player):
    t = await own_territory(cb, player, int(cb.data[4:]))
    if not t or not await can_drop(cb, t):
        return
    await progress.reward(player["user_id"], *await game.grab_income(t))
    await game.free_territory(t["id"])
    await alert(cb, "🏳 Hududdan voz kechdingiz.")
    await cb_terr(cb, player)


# ------------------------------------------------------------------ qo'riqchilar
async def guard_access(player, t):
    """'own' — o'z hududi, 'ally' — ittifoqdoshga yordam (qo'mondon buyrug'i bilan, bezorilar yoki qamalga qarshi buyruqsiz ham), None — ruxsat yo'q."""
    if not t or not t["owner_id"]:
        return None
    if t["owner_id"] == player["user_id"]:
        return "own"
    owner = await game.get_player(t["owner_id"])
    if game.same_alliance(player, owner):
        a = await db.one("SELECT * FROM attacks WHERE territory_id=? AND done=0 AND help_ordered=1", t["id"])
        if a or await raiders.occupied(t["id"]) or await game.guards_at(t["id"], player["user_id"]):
            return "ally"
    return None


async def helpers_text(guards, owner) -> str:
    """Kimning nechta odami yordamda turibdi."""
    n = {}
    for m in guards:
        if m["owner_id"] != owner:
            n[m["owner_id"]] = n.get(m["owner_id"], 0) + 1
    return ", ".join([f"<b>{esc((await game.get_player(u))['gang'])}</b> {c} kishi" for u, c in n.items()])


async def guards_view(cb, player, tid, step=1):
    t = await game.get_territory(tid)
    p = await game.get_player(player["user_id"])
    access = await guard_access(p, t)
    if not access:
        await alert(cb, "Bu hududga odam yubora olmaysiz.")
        return
    uid = p["user_id"]
    await game.consume_food(uid)
    p = await game.get_player(uid)
    mine = await game.guards_at(tid, uid)
    on_guard = game.count_members(mine)
    home = await game.home_counts(uid)
    lines = [f"🛡 <b>{esc(game.tname(t))}</b> — qo'riqchilar\n"]
    if access == "ally":
        owner = await game.get_player(t["owner_id"])
        lines.append(f"🤝 Ittifoqdosh <b>{esc(owner['gang'])}</b> hududiga yordam\n")
    lines.append(f"🛡 Qo'riqda: {game.count_str(on_guard)} ({len(mine)} kishi)")
    if mine:
        soonest = min(m["until"] for m in mine)
        lines.append(f"⏳ Birinchi guruh {game.left(soonest - game.now())}dan keyin dam olishga ketadi")
    guests = await helpers_text(await game.guards_at(tid), uid) if access == "own" else ""
    if guests:
        lines.append(f"🤝 Ittifoqdoshlardan: {guests}")
    lines.append(f"🏠 Uyda: {game.count_str(home)}")
    daily = await game.daily_food(uid)
    lines.append(f"\n🍙 Oziq: {game.food_str(p['food'])} — to'dangiz kuniga {daily} ta yeydi (qo'riqdagilar 4 barobar ko'p)")
    war = await game.war_enabled() or access == "ally"       # yordamga borganlarga majburiy qo'riq yo'q
    free = on_guard if war else game.count_members([m for m in mine if not game.guard_locked(m)])
    wait = [x for m in mine if (x := game.guard_locked(m))]
    lines.append(f"\n➕ — qo'riqqa yuborish. Qo'riqchilar {GUARD_HOURS} soatdan keyin o'zlari dam olishga ketadi.\n"
                 + ("➖ — chaqirib olish: yordamga borganlar jang bo'lmasa istalgan payt qaytadi." if access == "ally" else "➖ — chaqirib olish: hozir urush payti, mumkin." if war else f"➖ — chaqirib olish: yuborilganiga {GUARD_LOCK_HOURS} soat bo'lganlarni (urushda istalgan payt)."
                    + (f"\n🔓 Hozir chaqirsa bo'ladi: {sum(free.values())} kishi" if mine else "")
                    + (f"\n🔒 Majburiy qo'riqda: {len(wait)} kishi, birinchisi {game.left(min(wait))}dan keyin bo'shaydi" if wait else "")))
    rows = [[(("✅ " if step == s_ else "") + f"{s_} tadan", f"g:{tid}:{s_}") for s_ in STEPS]]
    for u in UNIT_ORDER:
        if not (home[u] or on_guard[u]):
            continue
        e = UNITS[u]["emoji"]
        rows.append([(f"➖{step}{e}" if free[u] or not on_guard[u] else f"🔒{e}", f"gc:{tid}:{u}:{step}" if on_guard[u] else "noop"),
                     (f"{e} {on_guard[u]} | 🏠{home[u]}", "noop"),
                     (f"➕{step}{e}", f"gs:{tid}:{u}:{step}" if home[u] else "noop")])
    if guests:
        rows.append([("🤝 Ittifoqdoshlarni uyiga qaytarish", f"gh:{tid}")])
    rows += grid([("🛡 Hammani yuborish", f"ga:{tid}")] + ([("🏠 Hammani chaqirish", f"gr:{tid}")] if sum(free.values()) else [])
                 + ([("🦸 Personaj qo'yish", "hx"), ("⬅️ Hudud", f"t:{tid}")] if access == "own" else [BACK]))
    await show(cb, "\n".join(lines), rows)


STEPS = (1, 10, 100)


def parse_step(n) -> int:
    n = int(n)
    return n if n in STEPS else 1


@router.callback_query(F.data.startswith("g:"))
async def cb_guards(cb: CallbackQuery, player):
    parts = cb.data.split(":")
    await guards_view(cb, player, int(parts[1]), parse_step(parts[2]) if len(parts) > 2 else 1)


@router.callback_query(F.data == "gdist")
async def cb_distribute(cb: CallbackQuery, player):
    """Uydagi barcha a'zolarni o'z hududlari bo'ylab teng taqsimlaydi."""
    uid = player["user_id"]
    ts = await game.territories_of(uid)
    if not ts:
        return
    await game.consume_food(uid)
    if (await game.get_player(uid))["food"] <= 0:
        await alert(cb, "🍙 Oziq yo'q — och yigitlar qo'riqqa chiqmaydi.")
        return
    home = await db.all("SELECT id FROM members WHERE owner_id=? AND status='home' ORDER BY type, id", uid)
    if not home:
        await alert(cb, "Uyda hech kim yo'q.")
        return
    # avval qo'riqchisi eng kam hududlarga
    counts = {t["id"]: len(await game.guards_at(t["id"], uid)) for t in ts}
    until, plan = game.now() + GUARD_HOURS * 3600, []
    for m in home:
        tid = min(counts, key=counts.get)
        counts[tid] += 1
        plan.append((tid, until, m["id"]))
    await db.many("UPDATE members SET status='guard', territory_id=?, until=? WHERE id=? AND status='home'", plan)
    await progress.track(uid, "guard", len(plan))
    await alert(cb, f"⚖️ {len(plan)} kishi {len(ts)} ta hududga teng taqsimlandi.")
    await cb_terr(cb, player)


_told: dict[tuple, float] = {}         # (yordamchi, ko'cha): oxirgi e'lon vaqti


async def tell_help(bot, p, t):
    """Ittifoqdoshga yordam ketgani guruhga va ko'cha egasiga aytiladi. Odamlar bo'lib-bo'lib yuborilsa ham, bitta jangga bitta xabar. Soni aytilmaydi: raqib bilib qolmasin."""
    key, ts = (p["user_id"], t["id"]), game.now()
    if _told.get(key, 0) > ts - HELP_NEWS_MIN * 60:
        return
    for k in [k for k, v in _told.items() if v <= ts - HELP_NEWS_MIN * 60]:
        del _told[k]
    _told[key] = ts
    owner = await game.get_player(t["owner_id"])
    await msg_.group_post(bot, f"🤝 <b>ITTIFOQ YORDAMI</b>\n\n<b>{esc(p['gang'])}</b> to'dasidan ittifoqchi <b>{esc(owner['gang'])}</b> to'dasining 📍 {esc(game.tfull(t))} hududiga yordam yuborildi!", channel=False)
    await game.notify(bot, owner["user_id"], f"🤝 Ittifoqdoshingiz <b>{esc(p['gang'])}</b> {esc(game.tname(t))} hududingizga yordamga odam yubordi!")


async def do_send(cb, player, tid, types, n):
    t = await game.get_territory(tid)
    access = await guard_access(await game.get_player(player["user_id"]), t)
    if not access:
        await alert(cb, "Bu hududga odam yubora olmaysiz.")
        return
    await game.consume_food(player["user_id"])
    if (await game.get_player(player["user_id"]))["food"] <= 0:
        await alert(cb, "🍙 Oziq yo'q — och yigitlar qo'riqqa chiqmaydi. Oziq yig'ing yoki bozordan sotib oling.")
        return
    sent = 0
    for u in types:
        sent += await game.send_guards(player["user_id"], tid, u, n)
    if sent and access == "ally":
        await tell_help(cb.bot, await game.get_player(player["user_id"]), t)
    await toast(cb, f"🛡 {sent} ta a'zo qo'riqqa chiqdi")
    await guards_view(cb, player, tid, n if n in STEPS else 1)


@router.callback_query(F.data.startswith("gs:"))
async def cb_guard_send(cb: CallbackQuery, player):
    _, tid, u, n = cb.data.split(":")
    if u in UNITS:
        await do_send(cb, player, int(tid), [u], int(n))


@router.callback_query(F.data.startswith("ga:"))
async def cb_guard_send_all(cb: CallbackQuery, player):
    await do_send(cb, player, int(cb.data[3:]), UNIT_ORDER, 0)


async def stuck(cb, player, tid, utype=None, helpers=False) -> bool:
    """Qo'riqchini qaytarib bo'lmaydigan payt: ko'chada jang ketyapti yoki tinch paytda hammasining majburiy muddati tugamagan.
    helpers — ittifoqdan kelgan yordamchilar qaytarilyapti: ularga faqat jang to'sqinlik qiladi."""
    end = await game.fight_end(tid)
    if end and not await game.fight_end(tid, seen=True):
        await alert(cb, game.BUSY)
        return True
    if end:
        await alert(cb, f"⚔️ Bu ko'chada jang ketyapti! Tugashiga {game.mmss(end - game.now())}. Hozir odam chaqirib bo'lmaydi, faqat yordam yuborish mumkin.")
        return True
    if helpers or await game.war_enabled() or await game.helps(player["user_id"], tid):
        return False
    wait = [game.guard_locked(m) for m in await game.guards_at(tid, player["user_id"]) if utype in (None, m["type"])]
    if not wait or min(wait) == 0:
        return False
    await alert(cb, f"🔒 Qo'riqchini yuborilganidan {GUARD_LOCK_HOURS} soat keyin chaqirib olish mumkin (urushda istalgan payt). Birinchisi {game.left(min(wait))}dan keyin bo'shaydi.")
    return True


@router.callback_query(F.data.startswith("gc:"))
async def cb_guard_call(cb: CallbackQuery, player):
    _, tid, u, n = cb.data.split(":")
    if u not in UNITS:
        return
    if await stuck(cb, player, int(tid), u):
        return
    k = await game.recall_guards(player["user_id"], int(tid), u, int(n))
    await toast(cb, f"🏠 {k} ta a'zo chaqirib olindi")
    await guards_view(cb, player, int(tid), parse_step(n))


@router.callback_query(F.data.startswith("gr:"))
async def cb_guard_recall(cb: CallbackQuery, player):
    tid = int(cb.data[3:])
    if await stuck(cb, player, tid):
        return
    n = await game.recall_guards(player["user_id"], tid)
    if n:
        await toast(cb, f"🏠 {n} ta a'zo uyiga dam olishga ketdi")
    else:
        await alert(cb, "Bu hududda sizning qo'riqchingiz yo'q." + (
            " Turganlar ittifoqdoshlarniki: ularni «🤝 Ittifoqdoshlarni uyiga qaytarish» tugmasi qaytaradi." if await game.guards_at(tid) else ""))
    await guards_view(cb, player, tid)


@router.callback_query(F.data.startswith("gh:"))
async def cb_helpers_home(cb: CallbackQuery, player):
    """Hudud egasi yordamga kelgan ittifoqdoshlarni egalariga qaytaradi."""
    uid, tid = player["user_id"], int(cb.data[3:])
    t = await own_territory(cb, player, tid)
    if not t or await stuck(cb, player, tid, helpers=True):
        return
    back = {}
    for u in {m["owner_id"] for m in await game.guards_at(tid)} - {uid}:
        n = await game.recall_guards(u, tid)
        if n:
            back[u] = n
            await game.notify(cb.bot, u, f"🤝 <b>{esc(player['gang'])}</b> yordam uchun rahmat aytdi: {n} ta yigitingiz <b>{esc(game.tname(t))}</b>dan uyingizga qaytdi.")
    await alert(cb, f"🤝 {sum(back.values())} kishi o'z to'dasiga qaytdi." if back
                else "Yordamchilar allaqachon qaytib ketgan.")
    await guards_view(cb, player, tid)
