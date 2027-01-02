"""🦸 Personajlar menyusi: olish, kuchaytirish, to'ydirish, artefakt, himoyaga qo'yish; admin uchun rasmlari."""
from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import game, heroes
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Admin, alert, bar, grid, kb, show, show_photo

router = Router()
is_admin = F.from_user.id.in_(ADMIN_IDS)
esc, money, num = game.esc, game.money, game.num
pc = lambda x: f"{round(x * 100, 1):g}%"


def unit(h) -> str:
    u = UNITS[heroes.info(h)["unit"]]
    if heroes.wide(h):
        return "🌟 Hamma tur"
    return f"{u['emoji']} {u['name']}"


def many(u) -> str:
    return "Bezorilar" if u == "bezori" else UNITS[u]["name"] + "lar"


def whom(x) -> str:
    return "🌟 Hamma yigitlarga" if x["rare"] or x.get("legend") else f"{UNITS[x['unit']]['emoji']} {many(x['unit'])}ga"


def mark(x) -> str:
    return " ⚜️ LEGENDAR" if x.get("legend") else " 🌟 RARE" if x["rare"] else " 💎" if x["pro"] else ""


def about(key) -> str:
    x = HEROES[key]
    a, d = HERO_BUFF[x["base"]]
    return f"{whom(x)} zarba +{a[0]}–{a[1]}%, jon +{d[0]}–{d[1]}%"


def sheet(h) -> str:
    """Beshta ko'rsatkichi: hozirgi qiymati va kuchaytirilgani."""
    s = heroes.stats(h)
    return "\n".join(f"{HERO_STATS[k]}: <b>{num(round(s[k]))}</b>" + (f"  ⬆️ {h[k]}/{HERO_STAT_MAX}" if "id" in h else "") for k in ("atk", "def", "hp", "agi", "iq"))


def fresh(key) -> dict:
    """Hali kuchaytirilmagan personaj (ko'rsatish uchun)."""
    return {"key": key} | dict.fromkeys(HERO_STATS, 0) | dict.fromkeys(HERO_SLOTS, "")


async def state(h) -> str:
    if h["status"] == "guard":
        t = await game.get_territory(h["territory_id"])
        return f"🛡 {esc(t['name'])}ni qo'riqlayapti"
    if h["status"] == "attack":
        return "⚔️ hujumda"
    if h["status"] == "border":
        return "🚧 chegarada"
    if h["status"] == "rest":
        return f"🤕 dam olyapti ({game.left(h['until'] - game.now() + 59)})"
    return "🏠 uyda"


async def menu(cb, uid):
    p, hs = await game.get_player(uid), await heroes.mine(uid)
    pro, left = sum(x["pro"] for x in HEROES.values()), len(await heroes.missing(uid))
    has_free = any(not heroes.info(h)["pro"] for h in hs)
    lines = ["🦸 <b>Personajlar</b>\n"]
    btn, top = [], []
    if not hs:
        lines.append("Sizda hali personaj yo'q. «🎲 Random (bepul)»ni bosing — birinchisi tekin!")
    for h in hs:
        food = heroes.satiety(h)
        lines.append(f"<b>{heroes.name(h)}</b>{mark(heroes.info(h))} — {heroes.level(h)}-daraja\n"
                     f"    {unit(h)}, {await state(h)}, 🍙 {food}%" + ("" if heroes.fit(h) else " ⚠️ och!")
                     + (f"\n    {w}" if (w := heroes.wound(h)) else ""))
        btn.append((heroes.name(h) + ("" if heroes.fit(h) else " ⚠️"), f"hx:v:{h['id']}"))
    if left < pro:
        lines.append(f"\n📚 Premium to'plam: {pro - left}/{pro}")
    if p["hero_rolls"]:
        lines.append(f"\n🎴 Premium aylantirish: <b>{p['hero_rolls']} ta</b> tayyor!")
        top.append((f"🎴 Premium ({p['hero_rolls']} ta)", "hx:pro"))
    if not has_free:
        top.append(("🎲 Random (bepul)", "hx:free"))
    lines.append(f"\nPersonaj hujumga yetakchilik qiladi yoki ko'changizni qo'riqlaydi: yigitlarni kuchaytiradi va o'zi ham jang qiladi. "
                 "Har hujumga va har ko'chaga bittadan, ⚜️ legendar esa ularning yoniga qo'shimcha boradi.")
    await show(cb, "\n".join(lines), grid(top) + grid(btn) + [[("🎀 Support girl" + (f" ({p['girl_rolls']} ta)" if p["girl_rolls"] else ""), "sg")], [("📖 Hammasi", "hx:all")] + [("💎 Premium", "vi:qahramon")] + [BACK]])


async def view(cb, uid, h):
    (a, d), chance, p = heroes.aura(h), heroes.wits(h), await game.get_player(uid)
    food = heroes.satiety(h)
    lines = [f"<b>{heroes.name(h)}</b>{mark(heroes.info(h))}\n<i>{heroes.info(h)['line']}</i>\n",
             f"🎖 {heroes.level(h)}-daraja — {await state(h)}",
             f"🍙 Qorni: {bar(food, 100)} {food}%" + ("" if heroes.fit(h) else f" — och! Jang uchun kamida {HERO_MIN_FOOD}% kerak") + "\n",
             *([f"📉 Vaqtincha kuchsiz: ko'rsatkichlari −{round(STROLL_WEAK * 100)}%, yana {game.left(h['weak_until'] - game.now() + 59)}\n"] if h["weak_until"] > game.now() else []),
             *([w + "\n"] if (w := heroes.wound(h)) else []),
             "<b>Ko'rsatkichlari</b>\n" + sheet(h) + f"\n📣 Yetakchilik: {h['lead']}/{HERO_STAT_MAX}\n💪 Kuchi: <b>{num(heroes.stats(h)['pw'])}</b>"
             + (f"\n🚨 Bosqinda: <b>{num(up)}</b> 🔥" if (up := heroes.stats(h, raid=True)["pw"]) > 1.02 * heroes.stats(h)["pw"] else "") + "\n",
             "🧠 <b>IQ nima beradi</b>\n" + (f"Safingiz kuchsizroq bo'lsa ham, <b>{chance}%</b> ehtimol bilan yutish yo'lini topadi. Raqib personajining IQ si baland bo'lsa, ehtimol kamayadi.\n" if chance else
                                            f"IQ {HERO_IQ_PLAIN} dan oshsa, kuchsizroq safda ham yutish yo'lini topa boshlaydi.\n"),
             f"<b>Yetakchiligi</b>\n{whom(heroes.info(h))}: zarba +{pc(a)}, jon +{pc(d)}\n",
             *filter(None, [heroes.skill_line(h)]),
             "<b>Artefaktlar</b>\n" + "\n".join(f"{t}: " + (ARTIFACTS[h[k]]["name"] if h[k] else "yo'q") for k, t in HERO_SLOTS.items()),
             f"\n{game.saved(p)}💴 Pulingiz: {money(p['yuan'])}"]
    stat = {k: t.replace("Yetakchilik", "Yetakchi").replace("Chidamlilik", "Chidam") for k, t in HERO_STATS.items()}
    rows = grid([(f"{t} ⬆️ {heroes.cost(h, k, p)}¥" if h[k] < HERO_STAT_MAX else f"{t} ✅", f"hx:u:{h['id']}:{k}") for k, t in stat.items()], 2)
    if food < 100:
        rows.append([(f"🍙 To'ydirish ({heroes.feed_cost(h)} 🍙)", f"hx:e:{h['id']}")])
    act = {"guard": [("🏠 Uyga", f"hx:h:{h['id']}"), ("🛡 Ko'chirish", f"hx:g:{h['id']}")],
           "home": [("🛡 Himoyaga", f"hx:g:{h['id']}"), ("⚔️ Hujumga", "war")], "border": [("🚧 Chegara", "inv")]}
    rows.append([("💍 Artefaktlar", f"hx:a:{h['id']}")] + act.get(h["status"], []))
    rows.append([("⬅️ Personajlar", "hx"), BACK])
    await show_photo(cb, await heroes.pic(h["key"]), "\n".join(lines), rows)


async def shop(cb, uid, h):
    have, p = await heroes.bag(uid), await game.get_player(uid)
    grow = max(hi - lo for lo, hi in HERO_BUFF[heroes.info(h)["base"]]) / 100       # tumor shu personajning buffini qanchaga oshiradi
    lines = [f"💍 <b>Artefaktlar — {heroes.name(h)}</b>\n", "Har turidan bittasi taqiladi. Yechilgani sumkada saqlanadi va boshqa personajga ham bo'ladi.\n"]
    rows = []
    for slot, title in HERO_SLOTS.items():
        lines.append(f"<b>{title}</b> — {HERO_SLOT_INFO[slot]}")
        rows.append([])         # har turi bitta qatorda: arzonidan qimmatiga
        for k, a in ARTIFACTS.items():
            if a["slot"] != slot:
                continue
            on = h[slot] == k
            lines.append(f"    {a['name']}: +{pc(a['bonus'] * grow if slot == 'charm' else a['bonus'])}, {money(game.less(p, a['price']))}" + (" ✅" if on else "") + (f" (sumkada {have[k]})" if have.get(k) else ""))
            rows[-1].append((f"✅ {a['btn']}", f"hx:o:{h['id']}:{slot}") if on else
                            (f"🎒 {a['btn']}" if have.get(k) else f"{a['btn']} {game.less(p, a['price'])}", f"hx:b:{h['id']}:{k}"))
    lines.append(f"\n👇 Narxi yozilgani — sotib olib taqish, 🎒 — sumkadagini taqish, ✅ — yechish\n{game.saved(p)}💴 Pulingiz: {money(p['yuan'])}")
    rows.append([("⬅️ Personaj", f"hx:v:{h['id']}"), BACK])
    await show(cb, "\n".join(lines), rows)


async def opened(cb, key, uid, twin=False):
    h = next(h for h in await heroes.mine(uid) if h["key"] == key)
    x = HEROES[key]
    if twin:
        await show_photo(cb, await heroes.pic(key), f"🎲 Aylanyapti...\n\n🔁 <b>{x['emoji']} {x['name'].upper()} YANA CHIQDI!</b>{mark(x)}\n<i>U allaqachon sizning safingizda.</i>\n\n💴 O'rniga <b>+{money(HERO_TWIN_YUAN)}</b> berildi!",
                         [[("⬅️ Personajlar", "hx"), BACK]])
        return
    await show_photo(cb, await heroes.pic(key), f"🎲 Aylanyapti...\n\n🎉 <b>SIZGA {x['emoji']} {x['name'].upper()} CHIQDI!</b>{mark(x)}\n<i>{x['line']}</i>\n\n{sheet(fresh(key))}\n\n{about(key)}",
               [[("🦸 Ko'rish va kuchaytirish", f"hx:v:{h['id']}")], [("⬅️ Personajlar", "hx"), BACK]])


@router.callback_query(F.data == "hx")
async def cb_menu(cb: CallbackQuery, player):
    await menu(cb, player["user_id"])


@router.callback_query(F.data == "hx:all")
async def cb_all(cb: CallbackQuery, player):
    text = ["📖 <b>Hamma personajlar</b>"]
    odds = heroes.chances()
    for head, ok in (("🎲 Bepul</b> — ehtimoli teng", lambda x: not x["pro"]),
                     (f"💎 Premium</b> — har biri {min(odds.values(), key=lambda v: v <= HERO_RARE_PCT):g}%", lambda x: x["pro"] and not x["rare"] and not x.get("legend")),
                     (f"🌟 Rare</b> — har biri {HERO_RARE_PCT}%", lambda x: x["rare"]),
                     (f"⚜️ Legendar</b> — {HERO_LEGEND_PCT}%", lambda x: x.get("legend"))):
        text.append(f"\n<b>{head}")
        text += [f"{x['emoji']} <b>{x['name']}</b>: {about(k)}\n    " + " ".join(f"{HERO_STATS[s].split()[0]}{HERO_SELF[k][s]}" for s in ("atk", "def", "hp", "agi", "iq")) for k, x in HEROES.items() if ok(x)]
    text.append("\n⚔️ zarba, 🛡 himoya, ❤️ chidamlilik, 💨 tezlik, 🧠 IQ. Birinchi foiz — boshida, ikkinchisi — yetakchilik to'liq va eng zo'r tumor bilan.\n"
                f"🔁 Ehtimollar doim bir xil. Sizda bor premium yana tushsa, o'rniga {money(HERO_TWIN_YUAN)} beriladi.\n"
                "⚜️ Legendar o'zi kuchsiz, lekin safga eng katta buffni beradi va bitta personaj chegarasiga kirmaydi: hujum, himoya va chegaraga boshqa personaj yoniga qo'shimcha boradi.\n"
                f"🔥 Har premium personajda yashirin skill bor: {HERO_SKILL_LEVEL}-darajada ochiladi, rare va legendarniki kuchliroq.\n"
                "♻️ Yangi mavsumda hamma personaj va artefaktlar o'chadi.")
    have = await heroes.pics()
    btn = [(f"{x['emoji']} {x['name']}", f"hx:pic:{k}") for k, x in HEROES.items() if k in have]
    await show(cb, "\n".join(text) + ("\n\n🖼 Rasmini ko'rish uchun ismini bosing:" if btn else ""), grid(btn) + [[("⬅️ Personajlar", "hx"), BACK]])


@router.callback_query(F.data.startswith("hx:pic:"))
async def cb_pic(cb: CallbackQuery):
    key = cb.data[7:]
    if key not in HEROES:
        await alert(cb, "Bunday personaj yo'q.")
        return
    x = HEROES[key]
    await show_photo(cb, await heroes.pic(key), f"{x['emoji']} <b>{x['name']}</b>{mark(x)}\n<i>{x['line']}</i>\n\n{sheet(fresh(key))}\n\n{about(key)}",
                     [[("⬅️ Hammasi", "hx:all"), BACK]])


@router.callback_query(F.data.in_({"hx:free", "hx:pro"}))
async def cb_roll(cb: CallbackQuery, player):
    uid = player["user_id"]
    had = {h["key"] for h in await heroes.mine(uid)}
    key = await (heroes.roll_free if cb.data == "hx:free" else heroes.roll_pro)(uid)
    if key:
        await opened(cb, key, uid, key in had)
        return
    await alert(cb, "Bepul personajni allaqachon olgansiz." if cb.data == "hx:free" else "Tayyor premium aylantirish yo'q. U personaj packidan keladi.")
    await menu(cb, uid)


@router.callback_query(F.data.regexp(r"^hx:[vuehagbo]:\d+(:\w+)?$"))
async def cb_hero(cb: CallbackQuery, player):
    _, act, hid, *arg = cb.data.split(":")
    uid, arg = player["user_id"], arg[0] if arg else ""
    h = await heroes.get(uid, int(hid))
    if not h:
        await alert(cb, "Bu personaj sizda yo'q.")
        return
    err = ""
    if act == "u" and arg in HERO_STATS:
        err = await heroes.upgrade(uid, h, arg)
    elif act == "e":
        err = await heroes.feed(uid, h)
    elif act == "h" and h["status"] == "guard":
        if await game.fight_end(h["territory_id"]):
            err = "U hozir jang qilyapti. Jang tugashini kuting." if await game.fight_end(h["territory_id"], seen=True) else game.BUSY
        else:
            await heroes.send_home("id=?", h["id"])
    elif act == "b" and arg in ARTIFACTS:
        err = await heroes.equip(uid, h, arg)
    elif act == "o" and arg in HERO_SLOTS:
        await heroes.unequip(uid, h, arg)
    elif act == "g" and arg.isdigit():
        err = await heroes.set_guard(uid, h, int(arg))
    elif act == "g":
        busy = {x["territory_id"]: x for x in await heroes.mine(uid) if x["status"] == "guard" and heroes.legend(x) == heroes.legend(h)}
        ts = await game.territories_of(uid)
        rows = grid([(game.tbtn(t) + (f" — {heroes.name(busy[t['id']])}" if t["id"] in busy else ""), f"hx:g:{h['id']}:{t['id']}") for t in ts])
        await show(cb, f"🛡 <b>{heroes.name(h)}</b> qaysi ko'chani qo'riqlasin?" if ts else "Sizda ko'cha yo'q.",
                   rows + [[("⬅️ Personaj", f"hx:v:{h['id']}"), BACK]])
        return
    if err:
        await alert(cb, err)
    h = await heroes.get(uid, h["id"])
    await (shop if act in "abo" else view)(cb, uid, h)


async def pick(cb, tail, hs, extra=True):
    """Hujum oldidan: kim yetaklaydi. tail — «go:» tugmasidagi odamlar tanlovi, extra — legendar ham qo'shimcha boradimi."""
    aide = next((h for h in hs if heroes.legend(h)), None)
    lead, on = [h for h in hs if not heroes.legend(h)], int(bool(aide and extra))
    await show(cb, "🦸 <b>Hujumni kim yetaklaydi?</b>\n\nHar hujumga bitta personaj boradi." + (f" {heroes.name(aide)} esa qo'shimcha: u boshqa personaj bilan ham, yolg'iz o'zi ham boraveradi." if aide else "") + "\n\n" + "\n".join(
        f"<b>{heroes.name(h)}</b> ({heroes.level(h)}-daraja): {whom(heroes.info(h))} zarba +{pc(heroes.aura(h)[0])}, jon +{pc(heroes.aura(h)[1])}, 🧠 IQ {heroes.stats(h)['iq']}" for h in hs),
        grid([(f"{heroes.name(h)} 💪{num(heroes.stats(h)['pw'])}", f"go:{tail}:{h['id']}:{on}") for h in lead])
        + ([[(f"{'✅' if on else '⬜️'} {heroes.name(aide)} ham borsin", f"go:{tail}:p:{1 - on}")]] if aide else [])
        + [[(f"{heroes.name(aide)} yolg'iz" if on else "🚫 Personajsiz", f"go:{tail}:0:{on}")], [("⬅️ Orqaga", f"ac:{tail}"), BACK]])


# ------------------------------------------------------------------ admin: personaj rasmlari
FACES = HEROES | GIRLS


async def pic_list():
    have = await heroes.pics()
    btn = [(f"{'✅' if k in have else x['emoji']} {x['name']}", f"adm_hp:{k}") for k, x in FACES.items()]
    return (f"🖼 <b>Personaj rasmlari</b>\n\nRasmi bor: {len(have)}/{len(FACES)}\n\nPersonajni tanlang va rasmini yuboring. "
            "Rasm uning sahifasida, random chiqqanda va «📖 Hammasi»da ko'rinadi. ✅ — rasmi bor.",
            grid(btn) + [[("🛠 Admin panel", "adm")]])


@router.callback_query(is_admin, F.data == "adm_hp")
async def cb_pics(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await show(cb, *await pic_list())


@router.callback_query(is_admin, F.data.regexp(r"^adm_hpx?:\w+$"))
async def cb_pic_edit(cb: CallbackQuery, state: FSMContext):
    act, key = cb.data.split(":")
    if key not in FACES:
        await alert(cb, "Bunday personaj yo'q.")
        return
    if act == "adm_hpx":
        await heroes.set_pic(key, "")
        await state.clear()
        await alert(cb, "🗑 Rasm olib tashlandi.")
        await show(cb, *await pic_list())
        return
    await state.set_state(Admin.hero_pic)
    await state.update_data(hero=key)
    old, x = await heroes.pic(key), FACES[key]
    await show_photo(cb, old, f"🖼 <b>{x['emoji']} {x['name']}</b>\n\n" + ("Hozirgi rasmi shu. Almashtirish uchun yangisini yuboring." if old else "Rasmini yuboring (fayl emas, oddiy rasm qilib)."),
                     ([[("🗑 Rasmni olib tashlash", f"adm_hpx:{key}")]] if old else []) + [[("⬅️ Rasmlar", "adm_hp")]])


@router.message(is_admin, Admin.hero_pic, F.photo)
async def msg_pic(msg: Message, state: FSMContext):
    key = (await state.get_data()).get("hero")
    await state.clear()
    if key not in FACES:
        return
    await heroes.set_pic(key, msg.photo[-1].file_id)
    have = await heroes.pics()
    left = next((k for k in FACES if k not in have), None)
    await msg.answer(f"✅ {FACES[key]['emoji']} <b>{FACES[key]['name']}</b> rasmi saqlandi. Rasmi bor: {len(have)}/{len(FACES)}",
                     reply_markup=kb(([[(f"➡️ Keyingisi: {FACES[left]['emoji']} {FACES[left]['name']}", f"adm_hp:{left}")]] if left else [])
                                     + [[("👁 Ko'rish", f"hx:pic:{key}" if key in HEROES else f"adm_hp:{key}"), ("⬅️ Rasmlar", "adm_hp")]]))


@router.message(is_admin, Admin.hero_pic, ~F.text.startswith("/"))
async def msg_pic_wrong(msg: Message):
    await msg.answer("🖼 Oddiy rasm yuboring (fayl, video yoki stiker emas).", reply_markup=kb([[("⬅️ Rasmlar", "adm_hp")]]))
