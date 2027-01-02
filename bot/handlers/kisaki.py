"""🐍 Kisaki: o'yinchi javobi va admin sahifalari (hikoya, reja va qadamlari, nomzodlar, kuni, sheriklarga odam, taxt)."""
import json
import re
from contextlib import suppress

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import db, game, kisaki, pawns, schemes, warplan
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import alert, cut, grid, kb, show, toast
from .admin import log

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)
esc = game.esc
STAGES = {"offer": "🤝 taklif va odam yig'ish", "ready": "🗺 urushga tayyorgarlik", "strike": "⚔️ Donga zarba", "crowned": "🎩 Don yiqildi, xiyonatga oz qoldi", "throne": "🐍 Kisaki taxtda"}
NAMES = {"most": "🤝 Sherik", "men": "🥷 Odam", "yuan": "💴 Pul"}


@router.callback_query(F.data.in_({"kis:yes", "kis:no", "kis:why"}))
async def cb_answer(cb: CallbackQuery, player):
    if not player:
        return
    uid, act, m = player["user_id"], cb.data[4:], cb.message
    s, d = await kisaki.state(), await kisaki.deal(uid)
    if act == "why" and s and s["stage"] == "offer" and d and d["state"] == "offer":
        await reply(cb, f"{kisaki.label(s)}\n\n{kisaki.face(s)['why']}", kisaki.buttons(s, why=False))
        return
    text = await kisaki.answer(cb.bot, uid, act == "yes")
    await kisaki.fade(m.chat.id, m.message_id, KIS_BYE_SEC)
    await db.run("UPDATE kisaki_msgs SET del_at=MIN(del_at, ?) WHERE user_id=? AND offer=1", game.now() + KIS_BYE_SEC, uid)
    await reply(cb, f"{text}\n\n<i>⏳ Bu suhbat {KIS_BYE_SEC // 60} daqiqadan keyin o'chadi.</i>")


@router.callback_query(F.data.in_({"kp:yes", "kp:no", "kp:why", "kp:go"}))
async def cb_pawn(cb: CallbackQuery, player):
    """Taxtdagi Kisakining «seni Don qilaman» degan taklifi va buyrug'i (pawns.py)."""
    if not player:
        return
    uid, act, m = player["user_id"], cb.data[3:], cb.message
    if act == "go":
        text, again = await pawns.go(cb.bot, uid)
        if again:
            await alert(cb, re.sub(r"<[^>]+>", "", text.split("\n\n", 1)[-1])[:200])
            return
        await kisaki.fade(m.chat.id, m.message_id, KIS_KEEP_MIN * 60)
        await reply(cb, text)
        return
    text, rows = await pawns.answer(cb.bot, uid, act)
    if not rows:
        await db.run("UPDATE kisaki_msgs SET offer=0 WHERE user_id=? AND msg_id=?", uid, m.message_id)
        await kisaki.fade(m.chat.id, m.message_id, KIS_KEEP_MIN * 60)
    await reply(cb, text, rows or ())


@router.callback_query(F.data.in_({"kb:yes", "kb:no", "kb:tell"}))
async def cb_bribe(cb: CallbackQuery, player):
    """Donning ittifoqdoshiga notanish raqamdan taklif (schemes.py)."""
    if not player:
        return
    text, m = await schemes.bribed(cb.bot, player["user_id"], cb.data[3:]), cb.message
    await db.run("UPDATE kisaki_msgs SET offer=0 WHERE user_id=? AND msg_id=?", player["user_id"], m.message_id)
    await kisaki.fade(m.chat.id, m.message_id, KIS_KEEP_MIN * 60)
    await reply(cb, text)


@router.callback_query(F.data.startswith("kis:do:"))
async def cb_do(cb: CallbackQuery, player):
    if not player or not cb.data[7:].isdigit():
        return
    text, again = await kisaki.obey(cb.bot, player["user_id"], int(cb.data[7:]))
    if again:           # sabab ko'rinadi, tugma joyida qoladi
        await alert(cb, re.sub(r"<[^>]+>", "", text.split("\n\n", 1)[-1])[:200])
        return
    await kisaki.fade(cb.message.chat.id, cb.message.message_id, KIS_KEEP_MIN * 60)
    await reply(cb, text)


async def reply(cb, text, rows=()):
    """Maxfiy xabarning o'zini yangilaydi. Yangilanmasa, yangi (himoyasiz) xabar yubormaydi."""
    with suppress(TelegramBadRequest):
        await cb.bot.edit_message_text(text, chat_id=cb.message.chat.id, message_id=cb.message.message_id, reply_markup=kb(rows) if rows else None)
    await toast(cb)


# ------------------------------------------------------------------ admin sahifalari
END = [("🐍 Kisaki", "adm_kis"), ("🛠 Admin panel", "adm")]


async def view() -> tuple:
    s, end = await kisaki.state(), [("🛠 Admin panel", "adm")]
    if not s:
        d = await kisaki.opts()
        who, f = await kisaki.candidates(2 * d["most"]), kisaki.FACES[await kisaki.next_face()]
        on, key = await kisaki.auto(), await db.get_setting("kisaki_plan")
        at = await kisaki.coming() if on else 0
        name = schemes.PLANS[key].name if key in schemes.PLANS else "o'zi tanlaydi"
        text = ("🐍 <b>Kisaki hikoyasi</b> — boshlanmagan\n\n"
                "1. Dondan tashqari eng kuchlilarga shaxsiy taklif yuboradi.\n"
                f"2. Rozi bo'lganlarga {KIS_PARTS} marta odam, mototsikl va pul beradi. Ular reytingda ko'rinmaydi.\n"
                f"3. Urushga {len(schemes.PLANS)} xil rejadan birini tuzadi: razvedka qiladi, Donni chalg'itadi, ittifoqini band qiladi, keyin hamma sherikni birga taxtga tashlaydi. Kuchi ortsa, rad etganlardan ham qasos oladi.\n"
                f"🎲 Sherik nishonni bilmaydi: unga bahona va tugma boradi. {KIS_FORCE_MIN} daqiqada bosmasa, Kisaki uning hamma odamini o'zi olib chiqadi. Hujumda hammasi soxta nom bilan ko'rinadi.\n"
                f"4. Don yiqilsa, {KIS_BETRAY_MIN} daqiqadan keyin bergan odam va mototsikllarini qaytarib oladi, har sherikning o'z odamlaridan {KIS_TURN:.0%} ini ham og'dirib, taxtni o'zi egallaydi.\n\n"
                f"🤝 Sheriklar: <b>{d['most']} tagacha</b>\n🥷 Har biriga: <b>{kisaki.gift(d | {'face': kisaki.key_of(f)})} odam</b> (tanlangani {d['men']}, niqobi ×{f['mul'][0]:g}, 🔥 qiyinlik ×{KIS_POWER:g})\n💴 Har biriga: <b>{game.money(round(d['yuan'] * f['mul'][1]))}</b>\n\n"
                f"🎭 Keyingi niqobi: <b>{f['icon']} {f['name']}</b>. Har safar almashadi, asl ismi oxirida ochiladi.\n🗺 Birinchi rejasi: <b>{name}</b>\n"
                f"🗓 Haftalik o'zi kelishi: " + ("o'chiq" if not on else f"<b>{warplan.when(at)}</b>, takliflar bittadan boradi" if at else "kuni hali tanlanmagan") + "\n\n"
                "📨 Taklif oladiganlar:\n" + ("\n".join(f"{i}. {esc(p['gang'])} — 💪 {game.num(int(p['pw']))}" for i, p in enumerate(who, 1)) or "hozircha hech kim"))
        return text, [[(("✅ " if d[k] == v else "") + f"{NAMES[k].split()[0]} {v}", f"adm_kis:o:{k}:{v}") for v in vs] for k, vs in kisaki.OPTS.items()] + [
            [("🎲 Boshqa niqob", "adm_kis:face"), ("🗺 Rejasi", "adm_kis:plan")], [("🗓 Kuni", "adm_kis:day"), ("👥 Nomzodlar", "adm_kis:cand")],
            [("⏸ Haftalik: o'chirish" if on else "▶️ Haftalik: yoqish", "adm_kis:auto"), ("🚀 Hozir boshlash", "adm_kis:go")], end]
    crew = await kisaki.partners()
    have = {r["state"]: r["c"] for r in await db.all("SELECT state, COUNT(*) c FROM kisaki_deals GROUP BY state")}
    left = {r["owner_id"]: r["c"] for r in await db.all("SELECT owner_id, COUNT(*) c FROM members WHERE secret=1 GROUP BY owner_id")}
    text = (f"🐍 <b>Kisaki hikoyasi</b>\n\n🎭 Niqobi: {kisaki.label(s)}\nBosqich: <b>{STAGES[s['stage']]}</b>\n🤝 Sheriklar: {len(crew)}/{s['most']} · kutilyapti {have.get('offer', 0)} · rad etgan {have.get('no', 0)}\n"
            f"⚔️ Donga urinish: {s['tries']}/{KIS_TRIES}" + ("\n" if crew else "") + "".join(f"\n• {esc(d['gang'])}: yuk {d['got']}/{KIS_PARTS}, 🥷 {left.get(d['user_id'], 0)} kishi" for d in crew))
    more = [("🗺 Reja", "adm_kis:plan")]
    if s["stage"] == "offer":
        rows = [[("👥 Nomzodlar", "adm_kis:cand"), ("➕ Odam berish", "adm_kis:men")], [("⏩ Yig'ishni tugatish", "adm_kis:fast")]]
    elif s["stage"] == "ready":
        rows = [[("➕ Odam berish", "adm_kis:men"), ("⚔️ Zarbani boshlash", "adm_kis:hit")]]
        p = schemes.plan_of(s)
        text += (f"\n\n🗺 Reja: <b>{p.name}</b>, urush {warplan.when(s['scheme']['war'])}" if p else "\n\n🗺 Urush rejalashtirilmagan. Urush ochilsa yoki jadvalga qo'yilsa, reja o'zi tuziladi.")
    elif s["stage"] == "strike":
        rows = [[("➕ Odam berish", "adm_kis:men")]]
    elif s["stage"] == "crowned":
        text += f"\n\n⏱ Xiyonatgacha: {game.left(max(0, s['at'] - game.now()) + 1)}"
        rows = [[("🎭 Hozir xiyonat qilsin", "adm_kis:now")]]
    else:
        if held := game.garrison(await game.get_hq()):
            text += f"\n\n🎩 {DON_STREET[1]}da: {game.count_str(held['units'])}"
        text += await pawns.lines()
        rows, more = [[("🎩 Taxtni boshqarish", "adm_kis:th")]], []
    return text, [[("🤝 Bitim tuzganlar", "adm_kis:who"), *more]] + rows + [[("🔄 Yangilash", "adm_kis"), ("🛑 To'xtatish", "adm_kis:stop")], end]


async def plan_page() -> tuple:
    """Urushga tuzilgan reja va qadamlari. Hali tuzilmagan bo'lsa — navbatdagisini tanlash."""
    s = await kisaki.state()
    p = schemes.plan_of(s)
    if not p:
        return await plans_page()
    don, x = (await game.get_hq())["owner_id"], s["scheme"]
    text = f"🗺 <b>Kisakining rejasi: {p.name}</b>\n\n{p.about}\n\n{schemes.lines(s)}" + (f"\n\n{await schemes.balance(don)}" if don and s["stage"] in ("ready", "strike") else "")
    rows = [[(cut(f"{schemes.STEPS[y['k']][0]}" + (f" · {schemes.clock(y['at'])}" if y["at"] else ""), 1), f"adm_kis:st:{i}")] for i, y in enumerate(x["steps"])]
    return text + "\n\n<i>Qadamni bossangiz, vaqtini surasiz, o'chirasiz yoki darhol bajarasiz.</i>", rows + [[("🔀 Boshqa reja", "adm_kis:plans"), ("🔄 Yangilash", "adm_kis:plan")], END]


async def plans_page() -> tuple:
    """Rejani tanlash."""
    s = await kisaki.state()
    now_, want = schemes.plan_of(s), await db.get_setting("kisaki_plan")
    key = s["scheme"]["key"] if now_ and s["stage"] == "ready" else want
    text = ("🗺 <b>Kisaki qaysi reja bilan ursin?</b>\n\n" + "\n\n".join(f"<b>{p.name}</b>\n{p.about}" for p in schemes.PLANS.values())
            + "\n\n" + ("Tanlasangiz, hozirgi reja o'rniga yangisi boshidan tuziladi." if now_ and s["stage"] == "ready" else "Tanlangani eng yaqin zarbada ishlaydi.") + " Tanlamasangiz, har safar boshqasini o'zi oladi.")
    return text, grid([(("✅ " if k == key else "") + p.name, f"adm_kis:pl:{k}") for k, p in schemes.PLANS.items()], 2) + [
        [(("✅ " if key not in schemes.PLANS else "") + "🎲 O'zi tanlasin", "adm_kis:pl:")]] + ([[("🗺 Hozirgi reja", "adm_kis:plan")]] if now_ else []) + [END]


async def step_page(i) -> tuple:
    s = await kisaki.state()
    x = s["scheme"]
    y = x["steps"][i]
    name, about = schemes.STEPS[y["k"]]
    state = {"wait": "⏳ navbatini kutyapti", "done": "✅ bajarildi", "skip": "➖ bajarilmadi", "off": "🚫 o'chirilgan"}[y["st"]]
    live = s["stage"] in ("ready", "strike")
    text = (f"{name}\n\n{about}\n\n" + (f"🕐 Vaqti: <b>{warplan.when(y['at'])}</b>" + (f", eng kechi {schemes.clock(y['till'])}" if y.get("till") else "") if y["at"] else "🕐 Birinchi zarba tugagach o'zi hal qiladi")
            + f"\nHolati: <b>{state}</b>" + (f"\n<i>{y['say']}</i>" if y.get("say") else ""))
    rows = []
    if live and y["st"] == "wait" and y["at"]:
        rows += [[(f"{m:+d} daq".replace("-", "−"), f"adm_kis:mv:{i}:{m}") for m in (-30, -10, 10, 30)], [("▶️ Hozir bajarilsin", f"adm_kis:run:{i}")]]
    if live and y["st"] != "done":
        rows.append([("🚫 Bu qadam bo'lmasin" if y["st"] == "wait" else "↩️ Qadamni qaytarish", f"adm_kis:sw:{i}")])
    return text, rows + [[("🗺 Reja", "adm_kis:plan"), ("🐍 Kisaki", "adm_kis")]]


async def cand_page() -> tuple:
    """Kimga yozadi, kimga hech qachon yozmaydi."""
    s, skip = await kisaki.state(), await kisaki.skipped()
    who, live = await kisaki.candidates(8), bool(s and s["stage"] == "offer")
    off = [p for u in skip if (p := await game.get_player(u))]
    text = ("👥 <b>Kisaki nomzodlari</b>\n\nDondan tashqari eng kuchli faol sardorlar. Yaqinda taklif olganlar navbat oxirida turadi.\n\n"
            + ("\n".join(f"{i}. {esc(p['gang'])} — 💪 {game.num(int(p['pw']))}" for i, p in enumerate(who, 1)) or "Hozircha mos sardor yo'q.")
            + ("\n\n🚫 <b>Hech qachon yozilmaydi:</b> " + ", ".join(esc(p["gang"]) for p in off) if off else "")
            + "\n\n" + ("📨 — hozir taklif yuborish, " if live else "") + "🚫 — bu sardorga hech qachon yozilmasin.")
    rows = [[(cut(f"👤 {p['gang']}", 3 if live else 2), f"ap:{p['user_id']}:view")] + ([("📨", f"adm_kis:wr:{p['user_id']}")] if live else []) + [("🚫", f"adm_kis:sk:{p['user_id']}")] for p in who]
    return text, rows + grid([(cut(f"↩️ {p['gang']}"), f"adm_kis:sk:{p['user_id']}") for p in off], 2) + [END]


async def day_page() -> tuple:
    """Haftalik hikoya qaysi kuni boshlansin."""
    from datetime import timedelta
    at, plan = await kisaki.coming(), await warplan.load()
    today = kisaki.local().date()
    days = [today + timedelta(days=i) for i in range(9)]
    if kisaki.local().hour >= KIS_HOURS[1]:
        days = days[1:]
    label = lambda d: ("✅ " if at and kisaki.local(at).date() == d else "") + f"{warplan.DAYS[d.weekday()][:3]} {d:%d.%m}" + (" ⚔️" if warplan.on_day(plan, d) else "")
    text = ("🗓 <b>Kisaki qaysi kuni ish boshlasin?</b>\n\n" + (f"Hozir: <b>{warplan.when(at)}</b>\n\n" if at else "")
            + f"Takliflar o'sha kuni {KIS_HOURS[0]}:00–{KIS_HOURS[1]}:00 orasida boshlanib, {KIS_SLOW_H // 24}–{KIS_SLOW_H // 24 + 1} kun davom etadi. Sheriklar yig'ilgach, eng yaqin urushda uradi.\n⚔️ — urush bor kunlar.\n\n"
            "Tanlamasangiz, har hafta " + ", ".join(warplan.DAYS[d].lower() for d in KIS_DAYS) + " kunlaridan birida tasodifiy keladi.")
    return text, grid([(label(d), f"adm_kis:day:{d:%Y%m%d}") for d in days]) + [[("🎲 Tasodifiy kun", "adm_kis:day:x")], END]


async def men_page() -> tuple:
    """Sheriklarga qo'shimcha odam."""
    s, don = await kisaki.state(), (await game.get_hq())["owner_id"]
    crew = await kisaki.partners()
    main = await schemes.main_type()
    text = (f"➕ <b>Sheriklarga odam berish</b>\n\n🤝 Sheriklar: {len(crew)} ta\n" + (f"{await schemes.balance(don)}\n" if don and crew else "")
            + "\nHar bir sherikka nechtadan qo'shilsin? " + (f"Ko'pi {UNITS[main]['emoji']} {UNITS[main]['name'].lower()} bo'ladi: taxt qo'riqchilaridan ustun tur." if main else "") + "\nSheriklar yigit kelganini biladi, boshqalar bilmaydi.")
    return text, ([[(f"+{n}", f"adm_kis:add:{n}") for n in (10, 20, 50, 100)]] if crew else []) + [END]


async def throne_page() -> tuple:
    """Kisaki taxtda: himoyasi va hiylalari."""
    g, h = game.garrison(await game.get_hq()) or {}, await kisaki.hourly()
    s, off = await kisaki.state(), json.loads(await db.get_setting("kisaki_off") or "[]")
    b = s.get("back") or {}
    text = (f"🎩 <b>Kisaki taxtda</b>\n\n{DON_STREET[1]}da: <b>{game.num(sum(g.get('units', {}).values()))} kishi</b> ({game.count_str(g.get('units', {}))})\n🕐 {game.left(max(60, game.now() - s['at']))} beri o'tiribdi\n"
            f"⏱ Har soat boshida: " + (f"<b>+{h['n']} kishi</b>, keyingisi {schemes.clock(h['at'])} da" if h else "odam qo'shilmaydi")
            + "\n\n♟ <b>Yolg'on va'da</b>: urush kuni o'rtancha sardorlarni aldab, taxtga hujum qilganlarning ko'chasiga yuboradi.\n"
            f"🔥 <b>Qasos</b>: taxtga hujum qilganning ko'chasiga yigitlarini chiqaradi (har urushda bir marta, ko'pi bilan {KIS_BACK_MAX} to'daga)." + (f" Oxirgi urushda: {len(b['who'])} ta." if b.get("who") else "")
            + "\n\n<i>Odam qo'shilgani o'yinchilarga aytilmaydi.</i>" + await pawns.lines())
    rows = [[(f"+{n}", f"adm_kis:tha:{n}") for n in (20, 50, 100, 200)], [(("✅ " if h.get("n", 0) == n else "") + (f"⏱ +{n}/soat" if n else "⏱ 0"), f"adm_kis:thh:{n}") for n in (0, 10, 20, 40)],
            [(f"{name}: {'o‘chiq' if k in off else 'yoniq'}", f"adm_kis:tht:{k}") for k, name in schemes.TRICKS.items()]]
    if (await pawns.state()).get("stage") in ("offer", "war"):
        rows.append([("♟ Hozirgi hiylani to'xtatish", "adm_kis:pawn0")])
    return text, rows + [[("🔄 Yangilash", "adm_kis:th"), ("🐍 Kisaki", "adm_kis")], [("🛠 Admin panel", "adm")]]


async def crew_page() -> tuple:
    """Faqat admin uchun: kim rozi bo'lgan, soxta nomi, vazifasi va kim rad etgan."""
    s, crew = await kisaki.state(), await kisaki.partners()
    lines = [f"🤝 <b>Kisaki bilan bitim tuzganlar: {len(crew)}/{s['most']}</b>", "<i>Buni faqat adminlar ko'radi.</i>"]
    men = {r["owner_id"]: r["c"] for r in await db.all("SELECT owner_id, COUNT(*) c FROM members WHERE secret=1 GROUP BY owner_id")}
    tag = lambda p: f"<b>{esc(p['gang'])}</b> ({esc(p['name'])}" + (f", @{esc(p['username'])}" if p["username"] else "") + ")"
    for i, d in enumerate(crew, 1):
        lines += ["", f"{i}. {tag(d)}", f"🥷 Kisaki odamlari: {men.get(d['user_id'], 0)} · 💪 uydagi kuchi: {game.num(int(d['pw']))}", f"🕐 {game.left(max(60, game.now() - d['at']))} oldin rozi bo'lgan · yuk {d['got']}/{KIS_PARTS}"]
        if d["alias"]:
            lines.append(f"🎭 Hujumdagi soxta nomi: <b>«{esc(d['alias'])}»</b>")
        for j in await db.all("SELECT j.*, t.name street, t.special FROM kisaki_jobs j JOIN territories t ON t.id=j.territory_id WHERE j.user_id=? ORDER BY j.at", d["user_id"]):
            a = await db.one("SELECT done, result FROM attacks WHERE attacker_id=? AND territory_id=? AND created>=? ORDER BY id DESC LIMIT 1", d["user_id"], j["territory_id"], kisaki.began(s))
            how = ("⚔️ hujumda" if not a["done"] else "🏆 yutdi" if a["result"] in ("att", "free") else "🏁 jang tugadi") if a else "📣 bahona yuborildi, hali bosmadi" if j["sent"] == 1 else "🚫 hujum bo'lmadi" if j["sent"] else f"⏳ {game.left(max(0, j['at'] - game.now()) + 59)}dan keyin"
            lines.append(f"🎯 {'🎩 Don taxti' if j['special'] else esc(j['street'])}{' (rad etganniki)' if j['foe'] else ''}: {how}" + (" (🐍 Kisaki majburladi)" if j["sent"] == 3 else " (🎲 aldanib bosdi)" if j["sent"] == 4 else ""))
    if not crew:
        lines += ["", "Hali hech kim rozi bo'lmagan."]
    for state, title in (("offer", "⏳ Javobi kutilyapti"), ("no", "✋ Rad etganlar"), ("late", "⌛ Ulgurmaganlar")):
        got = await db.all("SELECT p.gang, p.name, p.username FROM kisaki_deals d JOIN players p ON p.user_id=d.user_id WHERE d.state=? ORDER BY d.at DESC", state)
        if got:
            lines += ["", f"<b>{title}</b>: " + ", ".join(esc(p["gang"]) for p in got[:20]) + (f" va yana {len(got) - 20} ta" if len(got) > 20 else "")]
    return "\n".join(lines), grid([(cut(f"👤 {d['gang']}"), f"ap:{d['user_id']}:view") for d in crew]) + [[("🔄 Yangilash", "adm_kis:who"), ("🐍 Kisaki", "adm_kis")], [("🛠 Admin panel", "adm")]]


PAGES = {"plan": plan_page, "plans": plans_page, "cand": cand_page, "day": day_page, "men": men_page, "th": throne_page, "who": crew_page}


async def page(cb, name, *args):
    """Kichik sahifa. Hikoya bu orada o'zgargan bo'lsa (masalan, reja eskirgan) — bosh sahifa."""
    s = await kisaki.state()
    fit = {"who": bool(s), "th": bool(s) and s["stage"] == "throne", "men": bool(s) and s["stage"] in ("offer", "ready", "strike"), "cand": not s or s["stage"] == "offer", "day": not s}.get(name, True)
    await show(cb, *await (PAGES[name](*args) if fit else view()))


@router.callback_query(owner, F.data.startswith("adm_kis"))
async def cb_admin(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    s, act, rest = await kisaki.state(), *(cb.data.split(":", 2) + ["", ""])[1:3]
    note, back, me = "", "", cb.from_user.id
    stage, x = (s or {}).get("stage"), (s or {}).get("scheme") or {}
    if act == "day" and rest and not s:
        from datetime import datetime
        at = await kisaki.appoint(datetime.strptime(rest, "%Y%m%d").date() if rest.isdigit() else None)
        note, back = f"🗓 Kisaki {warplan.when(at)} da ish boshlaydi.", "day"
        await log(me, "Kisaki kuni: " + warplan.when(at))
    elif act in PAGES:
        await page(cb, act)
        return
    elif act == "o" and not s:
        k, v = rest.split(":")
        if k in kisaki.OPTS and int(v) in kisaki.OPTS[k]:
            await db.set_setting("kisaki_set", json.dumps(await kisaki.opts() | {k: int(v)}))
    elif act == "face" and not s:
        await kisaki.next_face(new=True)
    elif act == "auto" and not s:
        await db.set_setting("kisaki_auto", "0" if await kisaki.auto() else "1")
    elif act == "go":
        note = await kisaki.start(cb.bot) or "🐍 Takliflar yuborildi."
        await log(me, "Kisaki: " + note)
    elif act == "fast" and stage == "offer":
        if await kisaki.partners():
            await kisaki.gather(cb.bot, s, rush=True)
            await log(me, "Kisaki: yig'ish tugatildi")
        else:
            note = "Hali hech kim rozi bo'lmagan."
    elif act == "hit" and stage == "ready":
        note = await schemes.hit(cb.bot) or "⚔️ Sheriklarga tayyorgarlik xabari bordi."
        await log(me, "Kisaki: " + note)
    elif act == "now" and stage == "crowned":
        note = "🎭 Kisaki taxtni egalladi." if await kisaki.betray(cb.bot, s) else "Chorrahada jang ketyapti, tugashini kuting."
        await log(me, "Kisaki: " + note)
    elif act == "pawn0":
        n = await pawns.finish(cb.bot, "stop")
        note, back = f"♟ To'xtatildi: {n} ta sherikdan odam va mototsikllar qaytarib olindi.", "th"
        await log(me, "Kisaki: " + note)
    elif act in ("stop", "off") and s:
        n = await kisaki.stop(cb.bot)
        note = f"🛑 To'xtatildi: {n} kishi qaytarib olindi."
        await log(me, "Kisaki: " + note)
    elif act == "pl" and (not rest or rest in schemes.PLANS):
        done = await schemes.switch(cb.bot, rest)
        name, back = schemes.PLANS[rest].name if rest else "🎲 o'zi tanlaydi", "plan" if done else "plans"
        note = f"🗺 Yangi reja: {name}" if done else f"🗺 Keyingi zarbada: {name}"
        await log(me, "Kisaki rejasi: " + name)
    elif act in ("st", "mv", "sw", "run"):
        i, _, m = rest.partition(":")
        if not i.isdigit() or int(i) >= len(x.get("steps", ())):
            note, back = "Reja bu orada yangilangan.", "plan"
        else:
            i, k = int(i), x["steps"][int(i)]["k"]
            live = stage in ("ready", "strike") and x["steps"][i]["st"] != "done"
            if act == "mv" and live and m.lstrip("-").isdigit():
                await schemes.shift(i, int(m))
            elif act == "sw" and live:
                await schemes.flip(i)
            elif act == "run" and live and k != "again":
                note = re.sub(r"<[^>]+>", "", f"{schemes.STEPS[k][0]}: {await schemes.run(cb.bot, i)}.") if k != "strike" or stage == "ready" else "Zarba allaqachon ketyapti."
                await log(me, "Kisaki: " + note)
            if note:
                await alert(cb, note if len(note) < 200 else note[:190].rstrip() + "…")
            await show(cb, *await step_page(i))
            return
    elif act == "sk" and rest.isdigit():
        u, skip = int(rest), await kisaki.skipped()
        await db.set_setting("kisaki_skip", json.dumps([v for v in skip if v != u] if u in skip else skip + [u]))
        back = "cand"
    elif act == "wr" and rest.isdigit() and stage == "offer":
        p, back = await game.get_player(int(rest)), "cand"
        ok = p and not p["banned"] and p["user_id"] != (await game.get_hq())["owner_id"] and await kisaki.propose(cb.bot, s, p)
        note = f"📨 {p['gang']} taklif oldi." if ok else "Bu sardorga taklif yuborib bo'lmaydi yoki u allaqachon olgan."
        if ok:
            await log(me, f"Kisaki taklifi: {p['gang']}")
    elif act == "add" and rest in ("10", "20", "50", "100") and stage in ("offer", "ready", "strike"):
        units, back = await kisaki.gift_all(cb.bot, int(rest)), "men"
        note = f"➕ Har sherikka {rest} kishi berildi: {game.count_str(units)}"
        await log(me, "Kisaki: " + note)
    elif act == "tha" and rest in ("20", "50", "100", "200") and stage == "throne":
        n, back = await kisaki.reinforce(int(rest)), "th"
        note = f"➕ Taxtda endi {n} kishi."
        await log(me, f"Kisaki taxtiga +{rest} kishi")
    elif act == "thh" and rest in ("0", "10", "20", "40") and stage == "throne":
        await kisaki.set_hourly(int(rest))
        back = "th"
        await log(me, f"Kisaki taxtiga har soat +{rest}")
    elif act == "tht" and rest in schemes.TRICKS:
        off = json.loads(await db.get_setting("kisaki_off") or "[]")
        await db.set_setting("kisaki_off", json.dumps([k for k in off if k != rest] if rest in off else off + [rest]))
        back = "th"
    if note:
        await alert(cb, note)
    if back:
        await page(cb, back)
        return
    await show(cb, *await view())
