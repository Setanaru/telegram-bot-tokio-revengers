"""⚡️ Urush ichidagi kutilmagan burilishlar: har urushda ikkita, hammaga bir xil ta'sir qiladi (data.TWIST_*).

fog — josuslik ishlamaydi, rain — mototsikl zarbaga qo'shmaydi, plus — bitta ortiq hujum, mark — nishon ko'cha: urush oxirida kimda bo'lsa, mukofot o'shaniki.
settings.twist = {"war": urush boshlanishi, "at": [vaqtlar], "seq": [turlari], "k": hozirgisi, "until": tugashi, "tid": nishon ko'cha}."""
import json
import random

from . import book, db, game, msg
from .data import *  # noqa: F401,F403
from .progress import reward

esc = game.esc
KINDS = ("fog", "rain", "plus", "mark")
NOW = {"k": "", "until": 0}         # jang hisobi bazaga qaramay biladi
TEXT = {
    "fog": ("🌫 TUMAN TUSHDI", ["Dengizdan tuman kirdi va o'n daqiqada butun Tokioni yutdi. Fonarlar ham bir-birini ko'rmayapti.\n\nTom ustidagi hamma josus bitta gapni aytdi: «Hech narsa ko'rinmayapti, boshliq».",
                                  "Avval ko'prik yo'qoldi. Keyin minora. Keyin ro'paradagi uy.\n\n— Kim turibdi u yerda? — so'radi qo'riqchi.\n— Men ham shuni so'ramoqchi edim, — javob keldi tumandan."],
            "🕵️ {m} daqiqa <b>hech kim josus yubora olmaydi</b>. Eski ma'lumotingiz bormi? Bo'lmasa, ko'r-ko'rona urasiz."),
    "rain": ("🌧 JALA QUYDI", ["Osmon yorildi. Uch daqiqada ko'chalar daryoga aylandi, motorlar bittadan o'chdi.\n\nKimdir motorini itarib ketyapti. Kimdir tashlab, yugurib ketyapti. Bugun g'ildirak emas, oyoq hal qiladi.",
                                "— Motorlar ho'l, boshliq!\n— Mushtlaring-chi?\n— Mushtlar ham ho'l.\n— Unda teng ekanmiz, — dedi sardor va piyoda yo'lga tushdi."],
             "🏍 {m} daqiqa <b>mototsikllar zarbaga hech narsa qo'shmaydi</b>. Motori ko'plarning ustunligi yo'q."),
    "plus": ("🔥 SHAHAR ALANGALANDI", ["Bir ko'chadan tutun, ikkinchisidan baqiriq. Politsiya radiosi: «Hamma ekipajlar Shinjukuga!» Demak, qolgan ko'chalarda hech kim yo'q.\n\nSardorlar bir vaqtda bitta gapni o'yladi: hozir yoki hech qachon.",
                                        "Kimdir bosh ko'chadagi signal qo'ng'irog'ini chalib yubordi. Uxlayotgan yigitlar ham uyg'ondi.\n\n— Yana bir guruh yig'ildi, boshliq!\n— Qayerdan?\n— O'zlari keldi."],
             "⚔️ {m} daqiqa hamma <b>birdaniga {n} ta hujum</b> yubora oladi (odatda {k} ta)."),
    "mark": ("🎯 NISHON", ["Hamma telefonga bir vaqtda bitta surat keldi: ko'cha yozuvi va tagida qizil doira.\n\n«Urush tugaganda shu yerda kim tursa, sovg'a o'shaniki», deb yozilgan. Imzo yo'q.",
                             "Bir bola devorga katta qizil doira chizib qochdi. Doiraning ichida raqam: mukofot. Tagida soat: urush tugaydigan vaqt.\n\nBeshta to'da bir vaqtda xaritani ochdi."],
             "📍 <b>{t}</b>{o}\n🎁 Urush tugaganda bu ko'cha kimda bo'lsa, o'shanga <b>{p}</b> va {x} obro'."),
}


async def state() -> dict:
    return json.loads(await db.get_setting("twist") or "{}")


async def save(s) -> None:
    await db.set_setting("twist", json.dumps(s))
    await db.after(remember, s)


def remember(s) -> None:
    NOW.update(k=s.get("k", ""), until=s.get("until", 0))


def on(kind) -> bool:
    return NOW["k"] == kind and NOW["until"] > game.now()


def attacks_max() -> int:
    return ATTACKS_MAX + on("plus")


async def enabled() -> bool:
    return await db.get_setting("twist_off") != "1"


def line() -> str:
    """Urush sahifasida: hozir qaysi burilish ketyapti."""
    if NOW["k"] == "mark" or NOW["until"] <= game.now():
        return ""
    name = {"fog": "🌫 Tuman: josus yuborib bo'lmaydi", "rain": "🌧 Jala: mototsikl zarbaga qo'shmaydi", "plus": f"🔥 Birdaniga {ATTACKS_MAX + 1} ta hujum mumkin"}[NOW["k"]]
    return f"{name} — yana {game.left(NOW['until'] - game.now())}"


@db.whole
async def fire(bot, s, kind) -> None:
    head, scenes, rule = TEXT[kind]
    t = None
    if kind == "mark":
        t = await db.one("SELECT * FROM territories WHERE special=0 AND owner_id IS NULL AND open=1 ORDER BY RANDOM() LIMIT 1") \
            or await db.one("SELECT t.* FROM territories t JOIN players p ON p.user_id=t.owner_id WHERE t.special=0 AND p.banned=0 AND t.shield_until<=? "
                            "ORDER BY RANDOM() LIMIT 1", game.now())
        if not t:
            kind, (head, scenes, rule) = "plus", TEXT["plus"]
    own = await game.get_player(t["owner_id"]) if t and t["owner_id"] else None
    scene = random.choice(scenes)
    rule = rule.format(m=TWIST_MIN, n=ATTACKS_MAX + 1, k=ATTACKS_MAX, p=game.money(TWIST_PRIZE), x=TWIST_XP, t=esc(game.tfull(t)) if t else "", o=(f" — hozir {esc(own['gang'])}niki" if own else " — hozir egasiz") if t else "")
    if t:
        s["tid"] = t["id"]
    await save(s | {"k": kind, "until": game.now() + TWIST_MIN * 60})
    text = f"⚡️ <b>{head}!</b>\n\n{scene}\n\n{rule}"
    await book.add("night", head=head.split(" ", 1)[1].capitalize(), sub="Urush o'rtasida", art="ruin" if kind == "rain" else "alley" if kind == "fog" else "ride", parts=[scene])
    from .ui import kb
    await msg.group_post(bot, text, channel=False)
    await msg.broadcast(bot, text, kb([[("⚔️ Urush", "war")]]))


async def close(bot, s) -> None:
    """Urush yopildi. Hisobda xato chiqsa, keyingi safar yana uriniladi."""
    await db.each("burilish yakuni", [{"id": s["war"]}], lambda r: finish(bot, s), lambda r: save(s | {"done": 1, "k": "", "until": 0}))


async def tick(bot) -> None:
    ts, s = game.now(), await state()
    if not await game.war_enabled():
        if s.get("war") and not s.get("done"):
            await close(bot, s)
        return
    war, until = int(await db.get_setting("war_start", 0) or 0), int(await db.get_setting("war_until", 0) or 0)
    if s.get("war") != war:
        if s.get("war") and not s.get("done"):      # oldingi urush yopilib, darrov yangisi ochilgan
            await close(bot, s)
        long = until - war
        seq = random.sample(KINDS, len(KINDS))
        last = s.get("seq", [])[:2]                 # o'tgan urushdagilar oxirga
        seq.sort(key=lambda k: k in last)
        s = {"war": war, "seq": seq, "i": 0, "at": [war + int(long * random.uniform(*x)) for x in TWIST_AT] if long >= TWIST_WAR_MIN * 60 and await enabled() else []}
        await save(s)
    if s["i"] < len(s["at"]) and ts >= s["at"][s["i"]]:
        i, s["i"] = s["i"], s["i"] + 1
        await save(s)
        if until - ts > TWIST_MIN * 30:             # tugashiga oz qolgan bo'lsa, endi chiqmaydi
            await fire(bot, s, s["seq"][i])


async def by_hand(bot, kind) -> str:
    """Admin burilishni o'zi chiqaradi. Bo'lmasa — sababi."""
    s = await state()
    if not await game.war_enabled() or s.get("war") != int(await db.get_setting("war_start", 0) or 0) or s.get("done"):
        return "Burilish faqat urush paytida chiqadi."
    if NOW["until"] > game.now():
        return f"Hozir boshqasi ketyapti, yana {game.left(NOW['until'] - game.now())}."
    await fire(bot, s, kind)
    return ""


@db.whole
async def finish(bot, s) -> None:
    """Urush yopildi: nishon ko'cha kimda qolgani."""
    await save(s | {"done": 1, "k": "", "until": 0})
    if not s.get("tid"):
        return
    t = await game.get_territory(s["tid"])
    p = await game.get_player(t["owner_id"]) if t and t["owner_id"] else None
    if not p:
        await msg.group_post(bot, f"🎯 Nishon ko'cha <b>{esc(game.tfull(t))}</b> egasiz qoldi. Sovg'a yuborilgan joyiga qaytib ketdi." if t else "🎯 Nishon ko'cha yo'qoldi.", channel=False)
        return
    with db.source("night"):
        await reward(p["user_id"], TWIST_PRIZE, 0, TWIST_XP)
    await msg.group_post(bot, f"🎯 <b>NISHON EGASINI TOPDI!</b>\n\n<b>{esc(game.tfull(t))}</b> urush oxirida <b>{esc(p['gang'])}</b> qo'lida qoldi.\n🎁 {game.money(TWIST_PRIZE)} va {TWIST_XP} obro'.", channel=False)
    await msg.notify(bot, p["user_id"], f"🎯 Nishon ko'cha siznikida qoldi: +{game.money(TWIST_PRIZE)}, +{TWIST_XP} obro'!")


async def startup(bot) -> None:
    remember(await state())
