"""Admin: 🚨 bosqin nazorati — tarkibini tuzish, yo'ldagisini va bo'lib o'tganini bekor qilish."""
import json
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import acts, db, game, invasion, progress
from ..acts import log
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..staff import Can
from ..ui import Admin, alert, kb, show
from .people import esc, find_player

router = Router()
router.message.filter(Can("inv"))
router.callback_query.filter(Can("inv"))
owner = F.from_user.id.in_(ADMIN_IDS)       # bo'lib o'tganini bekor qilish, chorrahani bo'shatish va avtomatikani faqat bosh admin boshqaradi
num, money = game.num, game.money
NO = "yo'q"
STEPS_INV = (1, 10, 50, 100, 500)
BACK_INV = [("⬅️ Bosqin", "adm_inv"), ("🛠 Admin panel", "adm")]
START = {"units": {}, "who": -1, "hours": 3, "step": 10, "cal": 0} | invasion.OPTS | {"heroes": -1}


async def draft() -> dict:
    """Tuzilayotgan bosqin: bot qayta yonsa ham saqlanib turadi."""
    d = START | json.loads(await db.get_setting("inv_draft") or "{}")
    d["units"] = {u: int(d["units"].get(u, 0)) for u in UNIT_ORDER}
    if d["streets"] not in INV_STREET_PICK:     # eski qoralamadagi aniq son
        d["streets"] = -1
    if d["zm"] not in INV_PACTS:
        d["zm"] = invasion.OPTS["zm"]
    if d["kill"] not in ZAN_SLAY:
        d["kill"] = -1
    for k, (_, usual, low, top, *_) in INV_TUNE.items():
        d[k] = max(low, min(top, d[k])) if isinstance(d[k], int) else usual
    d["heroes"] = -1            # personajlar har bosqinda keladi: uchlik yoki tanlangan shahar jamoasi
    if INV_CREWS.get(d.get("crew"), {}).get("who") != d["who"]:
        d["crew"] = ""
    return d


async def keep(d):
    await db.set_setting("inv_draft", json.dumps(d))


def turn(options, now_):
    """Tugma bosilganda keyingi variant."""
    options = list(options)
    return options[(options.index(now_) + 1) % len(options)] if now_ in options else options[0]


def streets_text(n) -> str:
    return "tegilmaydi" if not n else f"{invasion.street_part(n):.0%} iga hujum" if n < 0 else f"ko'pi bilan {n} tasiga hujum"


def pact_line(zm, alone=0, real="") -> str:
    """Uchlik sharti va u amalda nimani anglatishi. alone — uchliksiz qolgan kuch, real — sozlama sabab boshqacha bo'lsa, amaldagi shart."""
    name, what = INV_PACTS[zm]
    return (f"📜 Uchlik sharti: <b>{name}</b> — {what}" + (f". Uchliksiz kuchi: <b>{num(alone)}</b>" if alone and zm != "end" else "")
            + ("\n⚠️ Ko'chalarga ham, Shibuyaga ham hujum o'chiq: uchlikning shaharda boradigan joyi yo'q, chegaradan qaytadi." if real and real != zm else ""))


async def coming() -> str:
    """Taqvimdagi bosqin qanday tarkibda keladi."""
    d = await invasion.planned()
    c = d["units"] if d else await invasion.level_units("2")
    return "📅 Taqvimdagi bosqin: " + ("<b>siz tuzgan tarkib</b>, " if d else "<b>avtomatik</b>, hozirgi hisobda ") + f"{num(sum(c.values()))} kishi ({game.count_str(c)})"


def when(inv) -> str:
    return progress.local(inv["arrive_at"]).strftime("%d.%m %H:%M")


async def pick(iid):
    """(bosqin, yozuvi) — bekor qilish mumkin bo'lsa, aks holda (None, None)."""
    inv = next(iter(await invasion.undoable(iid)), None)
    return inv, await invasion.record(inv) if inv else None


# ------------------------------------------------------------------ bosh sahifa
@router.callback_query(F.data == "adm_inv")
async def cb_inv(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    auto = await db.get_setting("inv_auto", "0") == "1"
    boss = cb.from_user.id in ADMIN_IDS
    inv, past = await invasion.current(), await invasion.undoable() if boss else []
    rows = []
    if inv:
        text = (f"Hozir: <b>{esc(inv['don'])}</b> ({esc(inv['city'])})\n{invasion.clock(inv)}\n"
                f"Tarkibi: {game.count_str(invasion.units_of(inv))}\n" + (pact_line(zm) + "\n" if (zm := invasion.pact(inv)) else "") + "\n" + await invasion.summary(inv))
        rows += [[("❌ Bosqinni bekor qilish", "adm_inv:off?")], [("⚔️ Jangni boshlash", "adm_inv:now?"), ("🔄 Yangilash", "adm_inv")]]
        if boss and inv["arrive_at"] > game.now():
            rows.insert(0, [("✏️ Tarkibi va kuchini o'zgartirish", "adm_ic:load")])
    else:
        text = "Hozir bosqin yo'q.\n\n" + await coming()
        rows.append([("🛠 Bosqinni sozlash", "adm_ic")])
    if past:
        text += "\n\n📜 Oxirgi bosqinlar — bekor qilish mumkin:\n" + "\n".join(
            f"• {when(x)} — {esc(x['don'])} ({esc(x['city'])}): " + ("🏆 qaytarilgan" if x["result"] == "win" else "💀 yengilganmiz") for x in past)
        rows += [[(f"↩️ {when(x)} bosqinini bekor qilish", f"adm_iu:{x['id']}")] for x in past]
    held = game.garrison(await game.get_hq())
    if held and boss:
        text += f"\n\n🎩 {DON_STREET[1]} <b>{esc(held['don'])}</b> qo'lida: {game.count_str(held['units'])}"
        rows.append([("🐍 Kisaki", "adm_kis") if held.get("kis") else ("🎩 Bosqinchini chorrahadan chiqarish", "adm_ifree")])
    rows += ([[("⏸ Shanba avtomatikni o'chirish" if auto else "▶️ Shanba avtomatikni yoqish", "adm_inv:auto")]] if boss else []) + [[("🛠 Admin panel", "adm")]]
    await show(cb, f"🚨 <b>Bosqin nazorati</b>\n\n{text}\n\n🗓 Har shanba 18:00 da avtomatik bosqin: <b>" + ("yoniq" if auto else "o'chiq") + "</b>", rows)


@router.callback_query(F.data.in_({"adm_inv:auto", "adm_inv:now", "adm_inv:off", "adm_inv:now?", "adm_inv:off?"}))
async def cb_inv_act(cb: CallbackQuery, state: FSMContext):
    act = cb.data[8:]
    inv = await invasion.current()
    if act == "auto":
        if cb.from_user.id not in ADMIN_IDS:
            return
        auto = await db.get_setting("inv_auto", "0") == "1"
        await db.set_setting("inv_auto", "0" if auto else "1")
        await log(cb.from_user.id, "Shanba avtomatik bosqin: " + ("o'chirildi" if auto else "yoqildi"))
    elif not inv:
        await alert(cb, "Hozir bosqin yo'q.")
    elif act in ("now", "now?") and inv["arrive_at"] <= game.now():
        await alert(cb, "Jang allaqachon ketyapti.")
    elif act == "off?":
        await show(cb, f"❌ <b>{esc(inv['don'])} ({esc(inv['city'])}) bosqini bekor qilinsinmi?</b>\n\nChegaradagi hamma odam qaytadi, bosqin hikoyasi va xabarlari o'chadi. Uni davom ettirib bo'lmaydi.",
                   [[("✅ Ha, bekor qilinsin", "adm_inv:off"), ("❌ Yo'q", "adm_inv")]])
        return
    elif act == "now?":
        await show(cb, f"⚔️ <b>Jang hozir boshlansinmi?</b>\n\nDushman yetib kelishiga {game.left(inv['arrive_at'] - game.now())} bor edi. Hozir boshlansa, chegaraga odam yuborish uchun atigi {INV_OPEN_SEC // 60} daqiqa qoladi.",
                   [[("✅ Ha, boshlansin", "adm_inv:now"), ("❌ Yo'q", "adm_inv")]])
        return
    elif act == "now":
        await log(cb.from_user.id, "Bosqin jangi muddatidan oldin boshlandi")
        await db.run("UPDATE invasion SET arrive_at=? WHERE id=? AND done=0 AND arrive_at>?", game.now(), inv["id"], game.now())
        await acts.did(cb.bot, cb.from_user.id, "now", inv["don"], inv["id"], "⚔️ bosqin jangini muddatidan oldin boshladi.")
        await alert(cb, "Jang yarim daqiqa ichida boshlanadi.")
    else:
        n = await invasion.cancel(cb.bot)
        if n is None:
            await alert(cb, "Kech: jang tugab bo'lgan. Endi uni «↩️» tugmasi bilan bekor qiling.")
        else:
            await log(cb.from_user.id, f"Bosqin bekor qilindi: {inv['don']} ({inv['city']})")
            await acts.did(cb.bot, cb.from_user.id, "off", inv["don"], inv["id"], "❌ bosqinni bekor qildi.")
            await alert(cb, f"❌ Bosqin bekor qilindi. Chegaradan {n} kishi uyga qaytdi, xabarlari o'chirilyapti.")
    await cb_inv(cb, state)


@router.callback_query(owner, F.data.in_({"adm_ifree", "adm_ifree:yes"}))
async def cb_free_hq(cb: CallbackQuery, state: FSMContext):
    held = game.garrison(await game.get_hq())
    if not held or held.get("kis"):
        await alert(cb, "Chorrahada bosqinchi yo'q.")
    elif cb.data == "adm_ifree":
        await show(cb, f"🎩 <b>{esc(held['don'])}</b> odamlari {DON_STREET[1]}dan chiqarilsinmi?\n\nTaxtga hozirgi eng kuchli faol sardor o'tiradi. "
                       "Eski Donni qaytarmoqchi bo'lsangiz, buning o'rniga bosqinni bekor qiling.",
                   [[("✅ Ha, chiqarilsin", "adm_ifree:yes"), ("❌ Yo'q", "adm_inv")]])
        return
    else:
        await invasion.liberate(cb.bot)
        await log(cb.from_user.id, f"Bosqinchi chorrahadan chiqarildi: {held['don']}")
        await alert(cb, "✅ Chorraha bo'shatildi.")
    await cb_inv(cb, state)


# ------------------------------------------------------------------ bosqin tuzish
def verdict(part) -> str:
    """Uchliksiz kuchi shahar kuchining qanchasi bo'lsa, jang qanday kechishi (haqiqiy bazadagi sinov janglariga qarab)."""
    for top, text in ((.15, "🟢 Shahar odamining yarmi chiqsa ham yengadi"), (.21, "🟡 Teng jang: yarmi chiqsa bilinmaydi, ko'proq chiqsa yengadi"), (.3, "🔴 Og'ir: deyarli hamma chiqishi kerak")):
        if part <= top:
            return text
    return "☠️ Shahar deyarli yenga olmaydi"


def slays(k) -> str:
    """Zankuro nechta personajni o'ldiradi."""
    return "odatdagidek" if k < 0 else "o'ldirmaydi" if not k else f"{k} personajni o'ldiradi"


async def power_line(d) -> str:
    n = sum(d["units"].values())
    crew = INV_CREWS.get(d.get("crew"))
    team = crew["keys"] if crew else INV_TRIO
    keys = team if n else ()
    p, city = invasion.foe_power(d["units"], d["bike"], keys, d["zl"], invasion.might(d)), await invasion.city_power()
    alone = invasion.counts_power(d["units"], d["bike"], invasion.might(d))
    ratio = f" — shahar kuchining <b>{p / city:.0%}</b> i\n{verdict(alone / city)} (taxmin)" if city and n else ""
    note = "yengsa bo'ladi, lekin oxirigacha urishadi" if crew else f"faqat {invasion.hero_names(ZAN_RIVALS)} birga, shu darajada to'xtata oladi"
    monster = "\n☠️ Monster: yiqitgan personajini <b>bir zarbada o'ldiradi</b>" if ZAN_KILL and invasion.zan_level(d["zl"]) > ZAN_MONSTER else ""
    return f"🦸 {crew['name'] if crew else 'Yollangan uchlik'}: <b>{invasion.hero_names(team)}</b>\n🎚 Sardorining darajasi: <b>{invasion.zan_level(d['zl'])}</b> ({note})\n💪 Kuchi: <b>{num(p)}</b>" + ratio + ("" if crew else monster + "\n" + pact_line(d["zm"], invasion.foe_power(d["units"], d["bike"], power=invasion.might(d)), invasion.deal(d)))


async def view(cb, d):
    units, k = d["units"], d["step"]
    who = "tasodifiy" if d["who"] < 0 else f"{INVADERS[d['who']][1]} ({INVADERS[d['who']][0]})"
    text = ("🛠 <b>Bosqin tayyorlash</b>\n\n"
            f"🎩 Kim keladi: <b>{who}</b>\n👥 Dushman: <b>{num(sum(units.values()))} kishi</b>\n"
            + "\n".join(f"    {UNITS[u]['emoji']} {UNITS[u]['name']}: <b>{num(n)}</b>" for u, n in units.items())
            + f"\n{await power_line(d)}\n🏍 Mototsikl: <b>{BIKES[d['bike']]['name'] + ' (zarba +%d%%)' % round((BIKES[d['bike']]['bonus'] - 1) * 100) if d['bike'] else NO}</b>\n"
            f"⚔️ Zarbasi <b>{d['atk']}%</b>, ❤️ chidami <b>{d['hp']}%</b>, ☠️ bizdan kamida <b>{d['dead']}%</b> halok\n"
            f"⏱ Yetib kelishi: <b>{game.left(d['hours'] * 3600 + 1)}</b>\n\n"
            "<b>Chegara yorilsa</b>\n"
            f"🏠 Uylarga hujum (ommaviy qirg'in): <b>{'ha' if d['home'] else NO}</b>\n"
            f"🏙 Ko'chalar: <b>{streets_text(d['streets'])}</b>\n"
            f"💸 Naqd pulning {d['cut']}% ini talash: <b>{'ha' if d['loot'] else NO}</b>\n"
            f"🎩 {DON_STREET[1]}ni egallash (shahar odamlarining {d['gar']}% i qadar himoya): <b>{'ha' if d['hq'] else NO}</b>\n\n"
            f"📅 Taqvimdagi bosqin: <b>{'shu tarkib bilan keladi' if d['cal'] else 'avtomatik, soni shahar kuchiga qarab'}</b>")
    rows = [[(("✅ " if s == k else "") + str(s), f"adm_ic:s:{s}") for s in STEPS_INV]]
    rows += [[(f"➖{k} {UNITS[u]['emoji']}", f"adm_ic:u:{u}:-{k}"), (f"{UNITS[u]['emoji']} {n}", "noop"), (f"➕{k} {UNITS[u]['emoji']}", f"adm_ic:u:{u}:{k}")] for u, n in units.items()]
    rows += [[("✍️ Aniq sonini yozish", "adm_ic:t"), ("♻️ Tozalash", "adm_ic:x")],
             [(name, f"adm_ic:l:{lv}") for lv, (name, _) in INV_LEVELS.items()],
             [("🎩 Kim keladi", "adm_ic:w"), ("🏍 Mototsikl", "adm_ic:b"), ("⏱ Vaqti", "adm_ic:h")],
             [("🏠 Uylar", "adm_ic:o:home"), ("🏙 Ko'chalar", "adm_ic:o:streets"), ("💸 Talash", "adm_ic:o:loot")], [("🎩 Shibuya", "adm_ic:o:hq"), ("🦸 Kim bilan", "adm_ic:c"), ("🎚 Darajasi", "adm_ic:p")]] + ([] if d["crew"] else [[(f"📜 Uchlik sharti: {INV_PACTS[d['zm']][0]}", "adm_ic:m")]])
    if cb.from_user.id in ADMIN_IDS and not d["crew"]:       # yordamchilar bilmaydi: ular ham o'yinchi
        rows.append([(f"☠️ Zankuro: {slays(d['kill'])}", "adm_ic:n")])
    rows.append([("🎛 Kuchi va zarari (foizlar)", "adm_ic:z")])
    inv = await invasion.current()
    if cb.from_user.id in ADMIN_IDS:
        rows.append([("📅 Taqvimdagisi: " + ("✅ shu tarkib" if d["cal"] else "avtomatik"), "adm_ic:cal")])
        if inv and inv["arrive_at"] > game.now() and sum(units.values()):
            rows.append([("♻️ Yo'ldagi bosqinga qo'llash", "adm_ic:set")])
    if sum(units.values()) and not inv:
        rows.append([("🚀 Bosqinni boshlash", "adm_ic:go")])
    await show(cb, text, rows + [BACK_INV])


async def percents(d) -> tuple:
    """Dushman nima qila olishi: har bir foiz alohida."""
    off = {"cut": not d["loot"], "dmg": not d["streets"], "homep": not d["home"] or not d["streets"], "hqp": not d["hq"] or not (d["home"] or d["streets"]), "gar": not d["hq"]}
    text = "🎛 <b>Dushman kuchi va zarari</b>\n\n" + "\n".join(f"{name}: <b>{d[k]}%</b>" + (f" (odatda {usual}%)" if d[k] != usual else "") + (" — hozir ishlamaydi, hujumi o'chiq" if off.get(k) else "") + f"\n      <i>{why}</i>"
                                                                    for k, (name, usual, *_, why) in INV_TUNE.items())
    return (text + f"\n\n{await power_line(d)}",
            [[(f"➖{v[4]}", f"adm_ic:k:{k}:-"), (f"{v[0].split()[0]} {d[k]}%", "noop"), (f"➕{v[4]}", f"adm_ic:k:{k}:+")] for k, v in INV_TUNE.items()]
            + [[("♻️ Odatdagi", "adm_ic:d"), ("⬅️ Tarkibi", "adm_ic")], BACK_INV])


@router.callback_query(F.data == "adm_ic")
async def cb_draft(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    d = await draft()
    if not sum(d["units"].values()):
        d["units"] = await invasion.level_units("2")
        await keep(d)
    await view(cb, d)


@router.callback_query(F.data.startswith("adm_ic:"))
async def cb_edit(cb: CallbackQuery, state: FSMContext):
    act, *arg = cb.data[7:].split(":")
    d = await draft()
    if act in ("cal", "load", "set", "n") and cb.from_user.id not in ADMIN_IDS:
        return
    if act == "cal":
        d["cal"] = 0 if d["cal"] else 1
        await log(cb.from_user.id, "Taqvimdagi bosqin: " + ("admin tuzgan tarkib bilan" if d["cal"] else "soni avtomatik"))
        await alert(cb, "📅 Endi taqvimdagi va shanba bosqini aynan shu tarkib va sozlama bilan keladi. Vaqti taqvimdagidek qoladi." if d["cal"] else
                    "📅 Endi taqvimdagi bosqin soni shahar kuchiga qarab o'zi hisoblanadi, foizlari odatdagidek.")
    elif act == "load":
        if not (inv := await invasion.current()):
            await alert(cb, "Hozir bosqin yo'q.")
            return
        o = invasion.opts_of(inv)
        d |= {k: o[k] for k in invasion.OPTS if k not in ("heroes", "kill")} | {"units": invasion.units_of(inv)}
        d["crew"] = next((k for k, c in INV_CREWS.items() if set(c["keys"]) == set(o["heroes"])), "")
        d["who"] = INV_CREWS[d["crew"]]["who"] if d["crew"] else -1
    elif act == "set":
        if inv := await invasion.change(cb.bot, d):
            await keep(d | {"kill": -1})
            await log(cb.from_user.id, f"Yo'ldagi bosqin o'zgartirildi: {inv['don']}, {sum(d['units'].values())} kishi")
            await alert(cb, "♻️ Yo'ldagi bosqin o'zgardi, shaharga razvedka xabari ketdi.")
        else:
            await alert(cb, "Kech: dushman chegaraga yetib kelgan yoki bosqin yo'q.")
        await cb_inv(cb, state)
        return
    elif act in ("z", "k", "d"):
        if act == "k" and arg[0] in INV_TUNE and arg[1] in ("-", "+"):
            _, _, low, top, step, _ = INV_TUNE[arg[0]]
            d[arg[0]] = max(low, min(top, d[arg[0]] + (step if arg[1] == "+" else -step)))
        elif act == "d":
            d |= {k: v[1] for k, v in INV_TUNE.items()}
        await keep(d)
        await show(cb, *await percents(d))
        return
    elif act == "s" and arg[0].isdigit() and int(arg[0]) in STEPS_INV:
        d["step"] = int(arg[0])
    elif act == "u" and arg[0] in UNITS and re.fullmatch(r"-?[0-9]{1,4}", arg[1]):
        d["units"][arg[0]] = max(0, min(INV_MAX, d["units"][arg[0]] + int(arg[1])))
    elif act == "l" and arg[0] in INV_LEVELS:
        d["units"] = await invasion.level_units(arg[0])
    elif act == "x":
        d["units"] = dict.fromkeys(UNIT_ORDER, 0)
    elif act == "w":
        d["who"], d["crew"] = turn(range(-1, len(INVADERS)), d["who"]), ""
    elif act == "c":            # uchlik → shahar jamoalari: jamoa faqat o'z shahri bilan keladi
        d["crew"] = turn(("", *INV_CREWS), d["crew"])
        d["who"] = INV_CREWS[d["crew"]]["who"] if d["crew"] else -1
    elif act == "b":
        d["bike"] = turn(("", "kocha", "kuchli"), d["bike"])
    elif act == "p":
        d["zl"] = turn(range(INV_HERO_STAT, HERO_STAT_MAX + 1), d["zl"])
    elif act == "m":
        d["zm"] = turn(INV_PACTS, d["zm"])
    elif act == "n":
        d["kill"] = turn(ZAN_SLAY, d["kill"])
        if d["kill"] >= 0:
            await cb.answer("Keyingi bitta bosqinga. Faqat siz bilasiz, o'yinchilar jangda ko'radi.")
    elif act == "h":
        d["hours"] = turn(INV_HOURS, d["hours"])
    elif act == "o" and arg[0] in ("home", "loot", "hq"):
        d[arg[0]] = 0 if d[arg[0]] else 1
    elif act == "o" and arg[0] == "streets":
        d["streets"] = turn(INV_STREET_PICK, d["streets"])
    elif act == "t":
        await state.set_state(Admin.inv_units)
        await show(cb, "✍️ <b>Nechta dushman kelsin?</b>\n\nTo'rtta sonni shu tartibda yozing:\n"
                   + " · ".join(f"{UNITS[u]['emoji']} {UNITS[u]['name']}" for u in UNIT_ORDER)
                   + f"\n\nMasalan: <code>120 80 40 60</code>\nBirortasi kerak bo'lmasa 0 yozing. Ko'pi bilan {num(INV_MAX)} tadan.", [[("❌ Bekor qilish", "adm_ic")]])
        return
    elif act in ("go", "yes"):
        if await invasion.current():
            await alert(cb, "Bosqin allaqachon ketyapti. Avval uni bekor qiling.")
            await cb_inv(cb, state)
            return
        if not sum(d["units"].values()):
            await alert(cb, "Dushman soni 0. Avval tarkibini tanlang.")
        elif act == "go":
            await show(cb, f"⚠️ <b>Bosqin boshlansinmi?</b>\n\n👥 {num(sum(d['units'].values()))} kishi: {game.count_str(d['units'])}\n{await power_line(d)}\n"
                           f"⏱ {game.left(d['hours'] * 3600 + 1)}dan keyin yetib keladi\n\n{invasion.threat(d) or 'Yengilsak ham shaharga zarar yetmaydi.'}\n\n"
                           "Hamma o'yinchi va guruhga darrov xabar ketadi.",
                       [[("✅ Ha, boshlansin", "adm_ic:yes"), ("❌ Yo'q", "adm_ic")]])
            return
        else:
            inv = await invasion.spawn(cb.bot, d["hours"], plan=d)
            if inv:
                await log(cb.from_user.id, f"Bosqin: {inv['don']} ({inv['city']}), {sum(d['units'].values())} kishi" + (f", uchlik: {INV_PACTS[zm][0]}" if (zm := invasion.pact(inv)) else ""))
                await acts.did(cb.bot, cb.from_user.id, "inv", inv["don"], inv["id"], f"🚨 bosqin boshladi: {esc(inv['don'])} ({esc(inv['city'])}), {num(sum(d['units'].values()))} kishi, {game.left(d['hours'] * 3600 + 1)}dan keyin.",
                               [[("🚨 Bosqin nazorati", "adm_inv")]])
                await alert(cb, "🚨 Bosqin boshlandi, hammaga xabar ketdi.")
            await cb_inv(cb, state)
            return
    await keep(d)
    await view(cb, d)


@router.message(Admin.inv_units, F.text, ~F.text.startswith("/"))
async def msg_units(msg: Message, state: FSMContext):
    n = re.findall(r"[0-9]+", msg.text.replace("'", ""))
    if len(n) != len(UNIT_ORDER) or any(len(x) > 6 or int(x) > INV_MAX for x in n):
        await msg.answer(f"❗ To'rtta son yozing, har biri 0 dan {num(INV_MAX)} gacha. Masalan: <code>120 80 40 60</code>", reply_markup=kb([[("❌ Bekor qilish", "adm_ic")]]))
        return
    await state.clear()
    d = await draft()
    d["units"] = dict(zip(UNIT_ORDER, map(int, n)))
    await keep(d)
    await msg.answer(f"✅ Dushman: {game.count_str(d['units'])}\n{await power_line(d)}", reply_markup=kb([[("🛠 Bosqinga qaytish", "adm_ic")]]))


# ------------------------------------------------------------------ bo'lib o'tgan bosqinni bekor qilish
@router.callback_query(owner, F.data.regexp(r"^adm_iu(:[0-9]{1,9}(:take)?)?$"))
async def cb_undo(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _, iid, take = (cb.data.split(":") + ["", ""])[:3]
    inv, rec = await pick(int(iid) if iid else None)
    if not rec:
        await alert(cb, "Qaytariladigan bosqin yo'q.")
        await cb_inv(cb, state)
        return
    iid, plan = inv["id"], await invasion.plan(rec, bool(take))
    lines, rows, held, full = [], [], 0, 0
    for s, t, p, why in plan["streets"]:
        rival = await game.get_player(t["owner_id"]) if t["owner_id"] and t["owner_id"] != s["owner_id"] else None
        held += bool(rival)
        full += "to'la" in why
        lines.append(f"• {esc(game.tname(t))} ⭐{s['level']} → " + (f"<b>{esc(p['gang'])}</b>" if p else "<b>egasi noma'lum</b>") + ("" if s["sure"] or not p else " ❓")
                     + (f" (hozir {esc(rival['gang'])}da)" if rival else "") + (" (hududlari to'la)" if "to'la" in why else ""))
        if not s["sure"] and len(rows) < 12:
            rows.append([(f"✏️ {t['name']} egasini ko'rsatish", f"adm_io:{iid}:{t['id']}")])
    for s in rec["streets"]:
        if s.get("hand") and not s["owner_id"]:
            lines.append(f"• {esc(game.tname(await game.get_territory(s['tid'])))} → egasiz qoladi")
    total = {box: [sum(x[k] for x in plan[box].values()) for k in (0, 1)] for box in ("income", "fix", "heal", "value")}
    lost, prize = -sum(y for y in rec["yuan"].values() if y < 0), sum(y for y in rec["yuan"].values() if y > 0)
    worn = sum([bool((await game.get_territory(tid))["damage"]) for tid in rec["damage"]])
    about = " (taxminan)" if rec["src"] != "live" else ""
    text = (f"↩️ <b>Bosqinni bekor qilish</b>\n\n{esc(inv['don'])} ({esc(inv['city'])}), {when(inv)}\n\n"
            f"🏙 <b>Ko'chalar: {len(lines)} ta</b>\n" + "\n".join(lines[:25] + ([f"… yana {len(lines) - 25} ta"] if len(lines) > 25 else [])) + ("\n" if lines else "")
            + f"\n💸 Talangan pul: <b>{money(lost)}</b>" + (f"\n🎁 Qaytarib olinadigan mukofot: <b>{money(prize)}</b> va <b>{num(sum(rec['xp'].values()))} obro'</b>" if prize or rec["xp"] else "")
            + f"\n💴 Ko'chalar bermay qolgan daromad: <b>{money(total['income'][0])}</b> va {game.food_str(total['income'][1])}"
            + f"\n🔧 Ko'chalar zarari tuzatiladi: {worn} ta, ta'mirlagan va qayta qurganlarga <b>{money(total['fix'][0])}</b>"
            + f"\n👥 Halok bo'lganlar tiriladi: <b>{num(len(rec['dead']))}</b> kishi{about}"
            + f"\n🏥 Yaradorlar tuzaladi: {num(len(rec['hurt']))} kishi, davolatganlarga <b>{money(total['heal'][0])}</b>"
            + (f"\n🛡 Qo'riqchilar postiga qaytadi: {num(len(rec['guards']))} kishi" if rec["guards"] else ""))
    text += "\n\n🧹 Bosqinning kitobdagi boblari va oxirgi 2 kunda yuborilgan hamma xabarlari o'chadi."
    if rec["src"] == "hist":
        text += ("\n\n⚠️ Bosqindan oldingi baza nusxasi topilmadi, egalar janglar tarixidan taxmin qilindi. Nusxangiz bo'lsa, uni serverda "
                 "<code>eski.db</code> nomi bilan <code>tokyo.db</code> yoniga qo'ying va bu sahifani qayta oching.")
    if any(not s["sure"] for s in rec["streets"]):
        text += "\n\n❓ — ishonchim komil emas, egasini tekshirib ko'ring."
        have = {}
        for s in rec["streets"]:
            have[s["owner_id"]] = have.get(s["owner_id"], 0) + 1
        less = [(await game.get_player(u), d - have.get(u, 0)) for u, d in rec.get("drops", []) if d > have.get(u, 0)]
        if less:
            text += "\n📉 O'sha soatda ko'cha yo'qotgan, lekin bu ro'yxatda yetishmayotganlar: " + ", ".join(f"{esc(p['gang'])} ({n})" for p, n in less[:15] if p)
    if held:
        text += f"\n\n🏴 {held} ta ko'chani bosqindan keyin boshqalar olgan: " + ("<b>ularni ham qaytarib olaman.</b>" if take else "ular hozirgi egasida qoladi.")
        rows.append([("🏴 Olinganlariga tegmaslik" if take else "🏴 Olinganlarini ham qaytarish", f"adm_iu:{iid}" if take else f"adm_iu:{iid}:take")])
    if total["value"][0]:
        text += f"\n💰 Qaytmaydigan ko'chalar egasiga qiymati (to'sig'i bilan) pul bilan beriladi: <b>{money(total['value'][0])}</b>"
    rows.append([("✅ Ha, bekor qilinsin", f"adm_iy:{iid}:{int(bool(take))}")])
    await show(cb, text, rows + [BACK_INV])


@router.callback_query(owner, F.data.regexp(r"^adm_io:[0-9]{1,9}:[0-9]{1,9}$"))
async def cb_owner(cb: CallbackQuery, state: FSMContext):
    iid, tid = map(int, cb.data.split(":")[1:])
    t = await game.get_territory(tid)
    if not t:
        await alert(cb, "Bunday ko'cha yo'q.")
        return
    await state.set_state(Admin.inv_owner)
    await state.update_data(tid=tid, iid=iid)
    await show(cb, f"✏️ <b>{esc(game.tname(t))}</b> bosqingacha kimniki edi?\n\nTo'da nomini yoki o'yinchi ID raqamini yozing. Hech kimniki bo'lmasa: <code>0</code>",
               [[("❌ Bekor qilish", f"adm_iu:{iid}")]])


@router.message(owner, Admin.inv_owner, F.text, ~F.text.startswith("/"))
async def msg_owner(msg: Message, state: FSMContext):
    data = await state.get_data()
    tid, iid = data.get("tid"), data.get("iid")
    back = kb([[("↩️ Qaytarish sahifasi", f"adm_iu:{iid}")]])
    nobody = msg.text.strip() == "0"
    p = None if nobody else await find_player(msg.text)
    if not p and not nobody:
        await msg.answer("❗ O'yinchi topilmadi. To'da nomini to'liq yozing.", reply_markup=back)
        return
    await state.clear()
    inv, rec = await pick(iid)
    for s in rec["streets"] if rec else []:
        if s["tid"] == tid:
            s.update(owner_id=p["user_id"] if p else None, sure=1, hand=1)
            if rec["src"] != "live":
                s["pending"], s["food_pending"] = await invasion.unpaid(s, inv["arrive_at"])
            await invasion.save(inv["id"], rec)
            await msg.answer(f"✅ {esc(game.tname(await game.get_territory(tid)))} → {'<b>' + esc(p['gang']) + '</b>' if p else 'egasiz qoladi'}", reply_markup=back)
            return
    await msg.answer("Bu ko'cha ro'yxatda yo'q.", reply_markup=back)


@router.callback_query(owner, F.data.regexp(r"^adm_iy:[0-9]{1,9}:[01]$"))
async def cb_undo_yes(cb: CallbackQuery, state: FSMContext):
    iid, take = map(int, cb.data.split(":")[1:])
    out = await invasion.undo(cb.bot, iid, bool(take))
    if not out:
        await alert(cb, "Qaytariladigan bosqin yo'q yoki u allaqachon qaytarilgan.")
        await cb_inv(cb, state)
        return
    await log(cb.from_user.id, f"Bosqin bekor qilindi: {out['streets']} ko'cha, {out['yuan']} ¥, {out['men']} kishi qaytdi, {out['took']} ¥ va {out['xp']} obro' olindi")
    await show(cb, f"✅ <b>Bosqin bekor qilindi!</b>\n\n🏙 Ko'chalar: {out['streets']}\n💴 Pul: {money(out['yuan'])}\n🍙 Oziq: {game.food_str(out['food'])}\n👥 Safga qaytdi: {num(out['men'])} kishi"
               + (f"\n🎁 Qaytarib olindi: {money(out['took'])} va {num(out['xp'])} obro'" if out["took"] or out["xp"] else "")
               + ("\n\n💸 <b>Mukofotni sarflab yuborganlar</b> (yetmagan pul): " + ", ".join(f"{esc(g)} — {money(n)}" for g, n in out["short"][:15])
                  + (f" va yana {len(out['short']) - 15} ta" if len(out["short"]) > 15 else "") if out["short"] else "")
               + ("\n\n⚠️ <b>Qaytmagan ko'chalar:</b>\n" + "\n".join(f"• {x}" for x in out["skipped"][:25]) if out["skipped"] else "")
               + "\n\n🧹 Bosqin xabarlari o'chirilyapti. O'yinchilarga shaxsiy xabar, guruhga umumiy xabar ketdi.", [BACK_INV])
