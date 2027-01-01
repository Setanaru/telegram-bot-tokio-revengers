"""Urush: nishon tanlash, hujum tarkibi, yordam so'rash va qo'mondon buyrug'i."""
import html
from contextlib import suppress

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, heroes, trouble, twist, warplan
from ..data import *  # noqa: F401,F403
from ..ui import BACK, WarSearch, alert, cut, grid, kb, show
from . import hero

router = Router()
esc = lambda s: html.escape(str(s), quote=False)
num = game.num
PAGE = 8


@router.callback_query(F.data == "war")
async def cb_war(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    on = await game.war_enabled()
    home = await game.home_counts(p["user_id"])
    fb = await game.free_bikes(p)
    lines = ["⚔️ <b>To'dalar urushi</b>\n",
             f"Holat: {'🔥 <b>OCHIQ</b>' if on else '''🕊 yopiq — boshlanganda e'lon qilinadi'''}",
             f"🏠 Hujumga tayyor (uyda): {game.count_str(home)}",
             f"🏍 Bo'sh mototsikllar: {sum(fb.values())} ta (🛵 mopedchilarga kerak emas)",
             f"⚔️ Yuborilgan hujumlar: {await game.attacks_out(p['user_id'])}/{twist.attacks_max()}",
             f"🗺 Hududlar + yo'ldagi hujumlar: {await game.slots_used(p['user_id'])}/{MAX_TERRITORIES}"]
    if trouble.line(p):
        lines.append(trouble.line(p))
    if on and twist.line():
        lines.insert(2, f"⚡️ <b>{twist.line()}</b>")
    mine = await db.all("SELECT * FROM attacks WHERE attacker_id=? AND done=0", p["user_id"])
    if mine:
        lines.append("\n🏍 <b>Yo'ldagi hujumlaringiz:</b>")
        for a in mine:
            t = await game.get_territory(a["territory_id"])
            lines.append("• 🤫 Manzili noma'lum: odamlaringiz hali qaytmadi" if a["kis"] else f"• {esc(game.tname(t))} — {game.attack_state(a, t)}")
    if on:
        until = int(await db.get_setting("war_until", 0) or 0)
        if until:
            lines.insert(2, f"⏱ Tugashiga: {game.left(until - game.now())}")
        lines.append(f"🏙 Ochiq egasiz ko'chalar: {await game.open_count()} ta")
    else:
        if nxt := await warplan.next_line():
            lines.append(f"🗓 Keyingi urush: <b>{nxt}</b>")
        lines.append("\n🥊 Kutib o'tirmang — " + ("" if p["menu_old"] else "«💰 Pul topish» ichidagi ") + "Arena doim ochiq!")
    if p["shield_until"] > game.now():
        lines.append(shield_warn(p))
    if p["menu_old"]:       # eski rejimda qolgan bo'limlar bosh menyuning o'zida turadi
        await show(cb, "\n".join(lines), [[("🎯 Nishon", "wt:0"), ("🏙 Egasizlar", "wf"), ("🎩 Don taxti", "don")], [("🕵️ Razvedka", "sp:0:0"), BACK]] if on
                   else [[("🕵️ Razvedka", "sp:0:0"), ("🥊 Arena", "arena")], [("🌃 Tungi ko'cha", "street"), BACK]])
        return
    await show(cb, "\n".join(lines), ([[("🎯 Nishon", "wt:0"), ("🏙 Egasizlar", "wf")]] if on else [])
               + [[("🗺 Hududlar", "terr"), ("🕵️ Razvedka", "sp:0:0")], [("🏋️ Mashg'ulot", "train"), ("🦸 Personajlar", "hx")], [("🎩 Don taxti", "don"), BACK]])


@router.callback_query(F.data.startswith("wt:"))
async def cb_targets(cb: CallbackQuery, player):
    page = max(0, int(cb.data[3:]))
    p = await game.get_player(player["user_id"])
    gangs = await db.all("SELECT p.*, (SELECT COUNT(*) FROM territories t WHERE t.owner_id=p.user_id ) tc "
                         "FROM players p WHERE p.user_id!=? AND p.banned=0 ORDER BY tc DESC, p.gang", p["user_id"])
    gangs = [g for g in gangs if g["tc"] and not game.same_alliance(p, g)]
    chunk = gangs[page * PAGE:(page + 1) * PAGE]
    ts = game.now()
    some = list(enumerate(chunk, page * PAGE + 1))
    rows = grid([(cut(f"{i}. {g['gang']}"), f"wg:{g['user_id']}") for i, g in some])
    rows.append(([("◀️", f"wt:{page - 1}")] if page else []) + [("🔎 Qidirish", "wsearch")] + ([("▶️", f"wt:{page + 1}")] if (page + 1) * PAGE < len(gangs) else []))
    rows.append([("🏙 Egasizlar", "wf"), ("⬅️ Urush", "war"), BACK])
    text = "🎯 <b>Qaysi to'daga hujum qilamiz?</b>\n\n" if gangs else "Hujum qilsa bo'ladigan to'da yo'q.\n"
    text += "\n".join(f"{i}. {'🐣' if g['shield_until'] > ts else '🏴'} {esc(g['gang'])} — {g['tc']} hudud" for i, g in some)
    text += "\n\n🐣 — himoyada, hozircha hujum qilib bo'lmaydi" if any(g["shield_until"] > ts for g in chunk) else ""
    text += "\n\n🏙 Egasiz ko'chalarni ham faqat urush paytida, bikelarda borib egallash mumkin."
    await show(cb, text, rows)


FREE = "owner_id IS NULL AND open=1 AND special=0"
FREE_PAGE = 12


@router.callback_query(F.data == "wf")
async def cb_free_tiers(cb: CallbackQuery, player):
    """Egasiz ko'chalar: avval toifa tanlanadi."""
    n = {r["tier"]: r["c"] for r in await db.all(f"SELECT tier, COUNT(*) c FROM territories WHERE {FREE} GROUP BY tier")}
    free, guarded = sum(n.values()), " 🥷"
    rows = grid([(f"{x['emoji']} {x['name']} — {n.get(k, 0)} ta", f"wf:{k}:0") for k, x in TIERS.items()], 2) if free else []
    rows += [[("🔄 Yangilash", "wf"), ("🕵️ Razvedka", "sp:0:0"), ("⬅️ To'dalar", "wt:0")], [BACK]]
    text = (f"🏙 <b>Egasiz ko'chalar — {free} ta</b>\n\nQaysi toifadan ko'cha olamiz?\n\n" + "\n".join(
                f"{x['emoji']} <b>{x['name']}</b> — {x['about']}, daromad ×{x['mult']}{guarded if x['npc'] else ''}" for x in TIERS.values())
            + "\n\n🥷 — ko'chani <b>mahalliy to'da</b> qo'riqlaydi: avval ularni yengish kerak (💎 1-toifada ular juda kuchli!). "
            f"Qolganlarida {FIGHT_SEC // 60} daqiqa ichida boshqa to'da kelmasa, jangsiz sizniki bo'ladi, kelsa — jang. "
            f"Hududlaringiz {MAX_TERRITORIES} taga yetguncha olasiz, birdaniga ko'pi bilan {ATTACKS_MAX} ta hujum."
            if free else "Egasiz ko'cha qolmadi. Yangilarini admin kashf qiladi — hozircha raqiblar ko'chalari qoldi!")
    if not await game.war_enabled():
        text += "\n\n🕊 Hozir urush yopiq — ko'chalarni urush ochilganda egallash mumkin."
    await show(cb, text, rows)


@router.callback_query(F.data.regexp(r"^wf:[1-4]:\d+$"))
async def cb_free_streets(cb: CallbackQuery, player):
    """Tanlangan toifadagi egasiz ko'chalar."""
    _, tier, page = cb.data.split(":")
    x = TIERS[int(tier)]
    free = await db.all(f"SELECT * FROM territories WHERE {FREE} AND tier=? ORDER BY ward, name, id", int(tier))
    if not free:
        await alert(cb, f"{x['emoji']} {x['name']}da hozir egasiz ko'cha yo'q.")
        await cb_free_tiers(cb, player)
        return
    last = (len(free) - 1) // FREE_PAGE
    page = min(int(page), last)
    npc = {t["id"]: "🥷 " if game.npc_counts(t) else "" for t in free}
    if len(set(npc.values())) == 1:     # hammasi bir xil bo'lsa, belgi kerak emas: matnda yozilgan
        npc = dict.fromkeys(npc, "")
    btn = [(cut(npc[t["id"]] + t["name"]), f"ac:{t['id']}:0:0:0:0") for t in free[page * FREE_PAGE:(page + 1) * FREE_PAGE]]
    rows = grid(btn)
    if last:
        rows.append([("◀️" if page else "·", f"wf:{tier}:{page - 1}" if page else "noop"), (f"{page + 1}/{last + 1}", "noop"),
                     ("▶️" if page < last else "·", f"wf:{tier}:{page + 1}" if page < last else "noop")])
    rows.append([("⬅️ Toifalar", "wf"), BACK])
    text = (f"{x['emoji']} <b>{x['name']} — {len(free)} ta egasiz ko'cha</b>\n{x['about'].capitalize()}, daromad ×{x['mult']}\n\n"
            + ("🥷 Bu ko'chalarni mahalliy to'da qo'riqlaydi, avval ularni yengish kerak.\n" if x["npc"] else "Qo'riqlanmaydi" + (", faqat 🥷 belgilisida mahalliy to'da bor" if any(game.npc_counts(t) for t in free) else "") + ".\n") + "\n👇 Hujum qilish uchun ko'chani tanlang")
    if not await game.war_enabled():
        text += "\n\n🕊 Hozir urush yopiq — ko'chalarni urush ochilganda egallash mumkin."
    await show(cb, text, rows)


async def free_page(t) -> str:
    """Ko'cha ro'yxatning qaysi sahifasida turgani — «Orqaga» o'sha joyga qaytaradi."""
    n = await db.val(f"SELECT COUNT(*) FROM territories WHERE {FREE} AND tier=? AND (ward, name, id)<(?, ?, ?)", t["tier"], t["ward"], t["name"], t["id"])
    return f"wf:{t['tier']}:{n // FREE_PAGE}"


@router.callback_query(F.data.startswith("wg:"))
async def cb_target_gang(cb: CallbackQuery, player):
    g = await game.get_player(int(cb.data[3:]))
    if not g:
        return
    ts = await game.territories_of(g["user_id"])
    me = await game.get_player(player["user_id"])
    lines = [f"🏴 <b>{esc(g['gang'])}</b> ({esc(g['name'])})" + (f" — {ROLES[g['role']]}" if ALLIANCE_ON else "") + "\n"]
    rows = []
    for t in ts:
        lines.append(f"{game.ticon(t)} {esc(game.tname(t))} ⭐{t['level']}" + (f", 🔧 {t['damage']}% zarar" if t["damage"] else ""))
        if t["shield_until"] > game.now():
            lines.append(f"    🕊 {game.left(t['shield_until'] - game.now() + 59)} tinchlik")
        rows.append([(cut(f"⚔️ {game.tshort(t)}"), f"ac:{t['id']}:0:0:0:0"), ("🕵️ Josus", f"spv:{t['id']}")])
    if ts:
        plain = [t for t in ts if not t["special"]]
        why = await game.attack_block(me, dict(plain[0], shield_until=0), g) if plain else None
        if why:
            lines.append(f"\n⛔ {why}")
            rows = []
    lines.append("\nℹ️ Qo'riqchilar soni va turini faqat 🕵️ josus aniqlaydi. Son ustunligi hal qiluvchi: kuchingiz ko'p bo'lsa, kam odam yo'qotasiz.\n"
                 "🚧 To'siqni avval buzish kerak (🏏 kaltakchilar tezroq buzadi). Katta janglarda politsiya kelishi ehtimoli oshadi!")
    rows.append([("⬅️ To'dalar", "wt:0"), BACK])
    await show(cb, "\n".join(lines), rows)


def shield_warn(p) -> str:
    left = game.left(p["shield_until"] - game.now())
    if game.pack_shield(p):
        return f"🛡 Himoyangiz bor ({left}). Birovga yoki egasiz ko'chaga hujum qilsangiz, u yechiladi!"
    return f"🐣 Himoyangiz bor ({left}). Birovga hujum qilsangiz, u tugaydi (egasiz ko'chaga ruxsat)."


def parse_counts(parts):
    return {u: max(0, int(x)) for u, x in zip(UNIT_ORDER, parts)}


STEPS = (1, 10, 100)


def fit(c, home, bikes):
    """Tanlovni uydagi odam va mototsikl soniga moslaydi (kuchlilar oldin minadi)."""
    out = {"mopedchi": min(c["mopedchi"], home["mopedchi"])}
    for u in ("kaltakchi", "bezori", "talaba"):
        out[u] = max(0, min(c[u], home[u], bikes))
        bikes -= out[u]
    return {u: out[u] for u in UNIT_ORDER}


def enc(tid, c, step=1):
    return f"ac:{tid}:" + ":".join(str(c[u]) for u in UNIT_ORDER) + f":{step}"


@router.callback_query(F.data.startswith("ac:"))
async def cb_compose(cb: CallbackQuery, player):
    parts = cb.data.split(":")
    tid = int(parts[1])
    c = parse_counts(parts[2:6])
    p = await game.get_player(player["user_id"])
    t = await game.get_territory(tid)
    if not t:
        await alert(cb, "Hudud topilmadi.")
        return
    owner = await game.get_player(t["owner_id"]) if t["owner_id"] else None
    home = await game.home_counts(p["user_id"])
    fb = sum((await game.free_bikes(p)).values())
    c = fit(c, home, fb)
    step = int(parts[6]) if len(parts) > 6 and int(parts[6]) in STEPS else 1
    riders = sum(c[u] for u in UNIT_ORDER if u != "mopedchi")
    npc = game.npc_counts(t)
    seen = await db.one("SELECT id, at FROM spies WHERE user_id=? AND territory_id=? AND text!='' ORDER BY id DESC LIMIT 1", p["user_id"], tid)
    lines = ["⚔️ <b>Hujum tarkibi</b>",
             f"🎯 {esc(game.tfull(t))} {game.ticon(t)} ⭐{t['level']}",
             (f"🏴 Egasi: <b>{esc(owner['gang'])}</b>\n" if owner else f"🥷 {esc(game.npc_name(t))} qo'riqlaydi — avval ularni yengish kerak\n" if npc
              else f"🏙 Egasiz va qo'riqlanmaydi — {FIGHT_SEC // 60} daqiqa ichida boshqa to'da kelmasa, jangsiz sizniki\n")
             + ("" if not (owner or npc) else f"🕵️ Hisobotingiz bor: {game.left(game.now() - seen['at'])} oldin\n" if seen else "🛡 Himoyasi noma'lum — avval josus yuboring\n"),
             f"Tanlandi: {game.count_str(c)} ({num(sum(c.values()))} kishi)",
             f"🏍 Mototsikl: {riders}/{fb} (🛵 mopedchilar o'z mopedida)",
             f"💪 Tanlanganlar kuchi: {num(game.force(p, c))}",
             f"🚓 Politsiya kelish ehtimoli: kamida {int(game.police_chance(sum(c.values())) * 100)}%",
             f"⏱ Yo'lda: {WAR_TRAVEL_MIN} daqiqa, jang: {FIGHT_SEC // 60} daqiqa"
             + (" — raqib bu vaqtda yordam chaqira oladi!" if owner else "")]
    why, end = await game.attack_block(p, t, owner), await game.fight_end(tid, seen=True)
    if not why and await game.attacks_out(p["user_id"]) >= twist.attacks_max():
        why = game.attacks_full()
    if why:
        lines.append(f"\n⛔ {why}")
    elif end:
        lines.append(f"\n⚔️ Bu ko'chada hozir jang ketyapti, tugashiga {game.mmss(end - game.now())}. Siz yetib borguncha u tugaydi — kim yutsa, o'sha bilan urishasiz.")
    rows = []
    if p["shield_until"] > game.now() and not why and (owner or game.pack_shield(p)):
        lines.append("\n" + shield_warn(p))
    if t["special"]:
        lines.append("\n🎩 G'alaba qilsangiz — TOKIO DONI bo'lasiz!"
                     + (f" Hududlaringiz {MAX_TERRITORIES} ta — eng kuchsiz bittasi egasiz qoladi." if await game.territory_count(p["user_id"]) >= MAX_TERRITORIES else ""))
    rows.append([(("✅ " if s_ == step else "") + f"{s_} tadan", enc(tid, c, s_)) for s_ in STEPS])
    for u in UNIT_ORDER:
        e = UNITS[u]["emoji"]
        if not home[u]:
            continue
        minus = dict(c, **{u: max(0, c[u] - step)})
        plus = fit(dict(c, **{u: c[u] + step}), home, fb)
        plus = plus if plus[u] > c[u] else c
        rows.append([(f"➖{step}{e}", enc(tid, minus, step) if c[u] else "noop"), (f"{e} {c[u]}/{home[u]}", "noop"),
                     (f"➕{step}{e}", enc(tid, plus, step) if plus != c else "noop")])
    rows.append([("⚡ Hammasi", enc(tid, fit(home, home, fb), step)), ("♻️ Tozalash", f"ac:{tid}:0:0:0:0:{step}")]
                + ([("🕵️ Josus", f"spv:{tid}")] if owner or npc else []))
    if sum(c.values()) and not why:
        rows.append([("🚀 HUJUMGA!", "go:" + enc(tid, c)[3:])])
    rows.append(([("📂 Hisobot", f"spr:{seen['id']}")] if seen and (owner or npc) else []) + [("⬅️ Orqaga", "don" if t["special"] else f"wg:{owner['user_id']}" if owner else await free_page(t)), BACK])
    await show(cb, "\n".join(lines), rows)


@router.callback_query(F.data.startswith("go:"))
async def cb_go(cb: CallbackQuery, player):
    parts = cb.data.split(":")
    tid = int(parts[1])
    c = parse_counts(parts[2:6])
    p = await game.get_player(player["user_id"])
    if await game.war_enabled() and await game.attacks_out(p["user_id"]) >= twist.attacks_max():
        await alert(cb, "❌ " + game.attacks_full())
        return
    hs = await heroes.ready(p["user_id"])
    if (len(parts) < 8 or parts[7] == "p") and hs and sum(c.values()):          # kim yetaklashi hali tanlanmagan
        await hero.pick(cb, enc(tid, c)[3:], hs, parts[8:] != ["0"])
        return
    hid = int(parts[7]) if len(parts) > 7 and parts[7].isdigit() else 0
    extra = next((h["id"] for h in hs if heroes.legend(h) and h["id"] != hid), 0) if parts[8:] == ["1"] else 0
    ok, msg, aid = await game.launch_attack(p, tid, c, hid, extra=extra)
    if not ok:
        await alert(cb, "❌ " + msg)
        return
    t = await game.get_territory(tid)
    fake = await db.val("SELECT alias FROM attacks WHERE id=?", aid)
    await game.alarm(cb.bot, p, t, aid)
    await show(cb, f"🏍💨 <b>{esc(p['gang'])}</b> to'dasi yo'lga chiqdi!\n\n" + (f"🎭 Don va boshqalar sizni <b>«{esc(fake)}»</b> deb ko'radi.\n" if fake else "") +
                   f"🎯 {esc(game.tfull(t))}\n👥 {game.count_str(c)}\n"
                   + (f"Yetakchi: {' va '.join(heroes.name(h) for h in hs if h['id'] in (hid, extra))}\n" if hid or extra else "") +
                   f"⏱ {WAR_TRAVEL_MIN} daqiqada yetib boradi, jang {FIGHT_SEC // 60} daqiqa davom etadi.\n"
                   "⚠️ Jang tugaguncha yetib kelgan boshqa to'dalar ham qo'shiladi: hamma hammaga qarshi!",
               [[("⚔️ Urush", "war"), BACK]])


# ------------------------------------------------------------------ ittifoqdan yordam
async def get_live_attack(cb, aid):
    a = await db.one("SELECT * FROM attacks WHERE id=?", aid)
    if not a or a["done"]:
        await alert(cb, "Bu jang allaqachon tugagan.")
        return None
    return a


@router.callback_query(F.data.startswith("hr:"))
async def cb_help_request(cb: CallbackQuery, player):
    a = await get_live_attack(cb, int(cb.data[3:]))
    if not a:
        return
    p = await game.get_player(player["user_id"])
    t = await game.get_territory(a["territory_id"])
    if t["owner_id"] != p["user_id"] or p["role"] != "kapitan":
        await alert(cb, "Yordam so'ray olmaysiz.")
        return
    if a["help_requested"]:
        await alert(cb, "Qo'mondonga allaqachon xabar yuborilgan.")
        return
    await db.run("UPDATE attacks SET help_requested=1 WHERE id=?", a["id"])
    att = await game.attacker(a)
    await game.notify(cb.bot, p["commander_id"],
                      f"📣 <b>Kapitan {esc(p['name'])}</b> ({esc(p['gang'])}) yordam so'ramoqda!\n\n"
                      f"🚨 <b>{esc(att['gang'])}</b> to'dasi {esc(game.tname(t))} hududiga hujumga kelmoqda.\n"
                      f"{game.attack_state(a, t)}.",
                      kb([[("✅ Yordamga borish buyrug'i", f"ho:{a['id']}")], [("❌ Rad etish", f"hn:{a['id']}")]]))
    await alert(cb, "📣 Qo'mondonga xabar yuborildi!")


@router.callback_query(F.data.startswith("ho:"))
async def cb_help_order(cb: CallbackQuery, player):
    a = await get_live_attack(cb, int(cb.data[3:]))
    if not a:
        return
    p = await game.get_player(player["user_id"])
    t = await game.get_territory(a["territory_id"])
    owner = await game.get_player(t["owner_id"]) if t["owner_id"] else None
    if p["role"] != "qomondon" or not game.same_alliance(p, owner):
        await alert(cb, "Faqat qo'mondon buyruq bera oladi.")
        return
    if a["help_ordered"]:
        await alert(cb, "Buyruq allaqachon berilgan.")
        return
    await db.run("UPDATE attacks SET help_ordered=1 WHERE id=?", a["id"])
    att = await game.attacker(a)
    text = (f"⚔️ <b>Qo'mondon buyrug'i!</b>\n\n"
            f"Ittifoqdoshimiz <b>{esc(owner['gang'])}</b>ning {esc(game.tname(t))} hududiga "
            f"<b>{esc(att['gang'])}</b> hujum qilmoqda!\n"
            f"{game.attack_state(a, t)}.\nKo'ngillilar, odam yuboring!")
    for m in await game.alliance_members(p["commander_id"]):
        if m["user_id"] not in (owner["user_id"], p["user_id"]):
            await game.notify(cb.bot, m["user_id"], text, kb([[("🤝 Ko'ngilli: odam yuborish", f"g:{t['id']}")]]))
    if owner["user_id"] != p["user_id"]:
        await game.notify(cb.bot, owner["user_id"], "✅ Qo'mondon yordamga borishga buyruq berdi! Ko'ngillilar yo'lda.")
    await show(cb, text.replace("Ko'ngillilar, odam yuboring!", "Buyruq barcha kapitanlarga yuborildi.")
               + ("\n\nSiz ham odam yuborishingiz mumkin:" if owner["user_id"] != p["user_id"] else ""),
               [[("🛡 Odam yuborish", f"g:{t['id']}")], [BACK]])


@router.callback_query(F.data.startswith("hn:"))
async def cb_help_no(cb: CallbackQuery, player):
    a = await get_live_attack(cb, int(cb.data[3:]))
    if not a:
        return
    t = await game.get_territory(a["territory_id"])
    owner = await game.get_player(t["owner_id"]) if t["owner_id"] else None
    if player["role"] != "qomondon" or not game.same_alliance(player, owner):
        await alert(cb, "Bu ko'cha endi ittifoqingizniki emas.")
        return
    await game.notify(cb.bot, owner["user_id"], "❌ Qo'mondon yordam yuborishni rad etdi. O'z kuchingizga tayaning!")
    await show(cb, "❌ Yordam rad etildi.", [[BACK]])


@router.callback_query(F.data.startswith("sc:"))
async def cb_scout_old(cb: CallbackQuery, player):
    """Eski xabarlardagi razvedka tugmasi yangi bo'limga olib boradi."""
    from .spy import cb_view
    await cb_view(cb.model_copy(update={"data": "spv:" + cb.data[3:]}).as_(cb.bot), player)


@router.callback_query(F.data == "wsearch")
async def cb_search(cb: CallbackQuery, player, state: FSMContext):
    await state.set_state(WarSearch.query)
    await show(cb, "🔎 To'da yoki sardor nomini (yoki uning bir qismini) yozing:", [[("❌ Bekor qilish", "wt:0")]])


@router.message(WarSearch.query, F.text, ~F.text.startswith("/"))
async def msg_search(msg: Message, player, state: FSMContext):
    await state.clear()
    q = msg.text.strip()[:30].replace("%", "").replace("_", "")
    p = await game.get_player(player["user_id"])
    found = await db.all(
        "SELECT p.*, (SELECT COUNT(*) FROM territories t WHERE t.owner_id=p.user_id ) tc FROM players p "
        "WHERE p.user_id!=? AND p.banned=0 AND (p.gang LIKE ? OR p.name LIKE ?) ORDER BY tc DESC LIMIT 10",
        p["user_id"], f"%{q}%", f"%{q}%")
    rows = grid([(cut(f"{i}. {g['gang']}"), f"wg:{g['user_id']}") for i, g in enumerate(found, 1)])
    rows.append([("🔎 Yana qidirish", "wsearch"), ("⬅️ To'dalar", "wt:0")])
    text = (f"🔎 «{esc(q)}» bo'yicha {len(found)} ta to'da topildi:\n\n" + "\n".join(
                f"{i}. 🏴 {esc(g['gang'])} ({esc(g['name'])}) — {g['tc']} hudud" + (" 🤝 ittifoqdosh" if game.same_alliance(p, g) else "") for i, g in enumerate(found, 1))
            if found else f"🔎 «{esc(q)}» — hech narsa topilmadi.")
    await msg.answer(text, reply_markup=kb(rows))


@router.callback_query(F.data.startswith("pf:"))
async def cb_police_flee(cb: CallbackQuery, player):
    text = await game.police_flee(cb.bot, int(cb.data[3:]), player["user_id"])
    await alert(cb, text)
    with suppress(Exception):
        await cb.message.edit_reply_markup(reply_markup=None)
