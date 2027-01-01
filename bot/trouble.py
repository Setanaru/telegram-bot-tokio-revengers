"""🌩 Kulfatlar: urushsiz kunlarda kunduzi hammaga bitta qiyinchilik keladi (data.TROUBLE_*).

O'yinchi kechgacha tanlaydi: pul to'lab oldini oladi, o'zi urinib ko'radi (omad) yoki indamaydi — unda zarar yetadi. Kuchsizlanish ertangi urush oxirigacha turadi.
settings.trouble = {"id": boshlanishi, "k": turi, "end": tanlov tugashi}; tanlovlar night_votes da (act=99): −1 — hali tanlamagan, 0 — to'lagan, 1 — o'zi urinadi.
players.nerf, nerf_until — to'daning vaqtinchalik kuchsizligi (game.make_unit, game.arm hisobga oladi)."""
import json
import random
from datetime import date, timedelta

from . import book, db, game, msg, warplan
from .data import *  # noqa: F401,F403
from .progress import local

esc, money = game.esc, game.money
ACT = 99
pct = lambda x: f"{round(x * 100)}%"
KINDS = {
    "flu": {"icon": "🤒", "title": "Ko'cha grippi", "art": "alley",
            "scene": "Ertalab bitta yigit yo'taldi. Tushga yaqin yarim shahar yo'talayapti. Dorixona oldida navbat uch ko'chaga cho'zildi, sotuvchi: «Kechgacha yetadi, ertaga yo'q», deyapti.\n\n— Boshliq, mushtim issiq, — dedi yigitlardan biri.\n— Mushting emas, o'zing issiqsan.",
            "pay": "💊 Hammaga dori olamiz", "try": "🍵 Zanjabil choy bilan o'tkazamiz", "effect": lambda: f"zarba va jon −{pct(TROUBLE_WEAK)}",
            "ok": "Zanjabil, limon va oshpazning maxfiy siropi. Achchiq ekan, lekin kechqurun hamma oyoqda.", "hit": "Yarim to'da adyol tagida. Qolgan yarmi ularga choy tashiyapti."},
    "bikes": {"icon": "⛽️", "title": "Suv qo'shilgan benzin", "art": "ride",
              "scene": "Kimdir shaharning hamma shoxobchasiga suv qo'shilgan benzin sotib ketibdi. Tushgacha qirqta motor yo'l o'rtasida yo'talib o'chdi.\n\nMexanik karbyuratorni ochib, ichidan bir qultum suv to'kdi: «Kechgacha tozalanmasa, ertaga tishlab yurasizlar».",
              "pay": "🔧 Ustaga beramiz", "try": "🧽 O'zimiz tozalaymiz", "effect": lambda: f"mototsikllar zarbaga {pct(1 - TROUBLE_BIKES)} kam qo'shadi",
              "ok": "Ikki vint ortib qoldi, lekin motorlar yuryapti. Vintlarni hech kim so'ramadi.", "hit": "Motorlar o't oladi, yuradi, yo'taladi va eng kerakli joyda o'chadi."},
    "heroes": {"icon": "🌀", "title": "Uyqusiz hafta", "art": "roof",
               "scene": "Uch kundan beri tomlarda kimdir baraban chalyapti. Topib bo'lmayapti: kelsang, jim. Ketsang, yana boshlaydi. Oddiy yigitlar bir amallab uxlayapti, <b>personajlar</b> esa yo'q: ular har tovushga turib ketadi.",
               "pay": "🏨 Tinch mehmonxona olamiz", "try": "🥁 Barabanchini o'zimiz topamiz", "effect": lambda: f"personajlar ko'rsatkichlari −{pct(STROLL_WEAK)}",
               "ok": "Barabanchi topildi: yetti yoshda, orkestrga tayyorlanayotgan ekan. Endi u yakshanba kunlari mashq qiladi.", "hit": "Personajlar ko'zi qizarib yuribdi. Bittasi devorga salom berdi."},
    "rats": {"icon": "🐀", "title": "Ombor mehmonlari", "art": "alley",
             "scene": "Bandargohdan yuk kemasi keldi. Yuki bilan birga <b>kalamushlar</b> ham tushdi. Ular guruchni yaxshi ko'radi, guruch esa sizda.\n\nRiku omborga qarab chiqdi: «Bittasi menga salom berdi. Rostdan».",
             "pay": "🐾 Kemiruvchi ovlovchini chaqiramiz", "try": "🪤 Qopqon qo'yamiz", "effect": lambda: f"oziqning {pct(TROUBLE_FOOD)} qismi yo'qoladi (omborxonadagisiga tegmaydi)",
             "ok": "O'n ikkita qopqon, o'n bitta kalamush va bitta barmoq. Barmoq tuzaladi.", "hit": "Ertalab guruch qoplari yengillashib qolgan edi. Kalamushlar esa og'irlashgan."},
    "toll": {"icon": "🧾", "title": "Kulrang kostyumlilar", "art": "face_off",
             "scene": "Uchta kulrang kostyumli odam ko'chama-ko'cha yuribdi. Papkasi bor, jilmayishi yo'q. «Hujjat tekshiruvi», deyishadi. Hujjatga qarashmaydi, <b>cho'ntakka</b> qarashadi.\n\nBozorchi chol pichirladi: «Seyfdagi pulni ko'rishmaydi. Qo'ldagini ko'rishadi».",
             "pay": "🤝 Oldindan kelishamiz", "try": "🫥 Do'konni yopib, jim o'tiramiz", "effect": lambda: f"qo'ldagi pulning {pct(TROUBLE_CASH)} qismi ketadi (ko'pi bilan {TROUBLE_CASH_MAX} ¥, seyf va bankdagisiga tegmaydi)",
             "ok": "Ular eshikni uch marta taqillatdi. Yigitlar nafasini ushlab turdi. Bittasi aksirib yubordi, lekin ketishgan ekan.", "hit": "Papka ochildi, pul sanaldi, papka yopildi. Kvitansiya berishmadi."},
    "fire": {"icon": "🔥", "title": "Kabel yondi", "art": "sirens",
             "scene": "Sovuqda hamma isitgichini yoqib qo'ydi, eski kabellar chidamayapti. Ikki tumanda allaqachon tutun. O't o'chiruvchilar: «Hamma joyga yetmaymiz, <b>o'z ko'changizga o'zingiz qarang</b>», dedi va ro'yxat osib ketdi. Ro'yxatda sizning ko'changiz ham bor.",
             "pay": "🧯 Elektrik va o't o'chirgich", "try": "🪣 Chelak bilan navbatchilik", "effect": lambda: f"bitta ko'changizga +{TROUBLE_FIRE}% zarar, u yerda yig'ilgan daromadning yarmi kuyadi",
             "ok": "Uchqun yarim soat oldin sezildi. Bitta chelak, bitta ho'l yigit, butun ko'cha.", "hit": "Do'konning yarmi qorayib qoldi. Tovuqxo'rda esa birinchi marta tovuq yaxshi pishdi."},
    "arrest": {"icon": "🚔", "title": "Katta reyd", "art": "sirens",
               "scene": "Yangi komissar keldi. Birinchi nutqi qisqa bo'ldi: «Kechgacha har bir to'dadan odam ushlanadi». Ikkinchisi yanada qisqa: «Boshlanglar».\n\nBurchaklarda furgonlar turibdi. Haydovchilari kutishga odatlangan.",
               "pay": "⚖️ Advokat yollaymiz", "try": "🤫 Yigitlarni yashiramiz", "effect": lambda: f"uydagi yigitlarning {pct(TROUBLE_JAIL)} qismi (ko'pi bilan {TROUBLE_JAIL_MAX} kishi) ertagacha qamoqda, garovga chiqarsa bo'ladi",
               "ok": "O'n besh yigit kutubxonada o'tirdi. Bittasi kitobni oxirigacha o'qib, qaytib kelgisi kelmayapti.", "hit": "Furgon eshigi yopildi. «Ertaga chiqamiz, boshliq!» dedi ichkaridan kimdir. Ovozi unchalik ishonchli emas edi."},
}


async def state():
    return json.loads(await db.get_setting("trouble") or "null")


async def enabled() -> bool:
    return await db.get_setting("trouble_off") != "1"


def price(n) -> int:
    """Oldini olish narxi: to'dadagi odam soniga qarab."""
    return min(TROUBLE_PRICE_MAX, TROUBLE_PRICE[0] + TROUBLE_PRICE[1] * n)


def until(ts=None) -> int:
    """Kuchsizlanish ertangi urush oxirigacha (22:00) turadi."""
    d = local(ts) + timedelta(days=1)
    return int(d.replace(hour=22, minute=0, second=0, microsecond=0).timestamp())


def line(p) -> str:
    """O'yinchining hozirgi kuchsizligi (bo'lmasa — '')."""
    k = p.get("nerf")
    if k not in KINDS or p["nerf_until"] <= game.now():
        return ""
    return f"📉 {KINDS[k]['title']}: {KINDS[k]['effect']()}, yana {game.left(p['nerf_until'] - game.now())}"


async def pick() -> str:
    """Oxirgilari takrorlanmaydi."""
    used = json.loads(await db.get_setting("trouble_used") or "[]")
    left = [k for k in KINDS if k not in used]
    if not left:
        used, left = used[-1:], [k for k in KINDS if k not in used[-1:]]
    k = random.choice(left)
    await db.set_setting("trouble_used", json.dumps(used + [k]))
    return k


@db.whole
async def begin(bot, end, kind="") -> str:
    """Kulfat keldi. Boshlanmasa, sababi qaytadi."""
    if await state():
        return "Hozir ham kulfat ketyapti."
    ts = game.now()
    who = await db.all("SELECT p.user_id, COUNT(*) n FROM players p JOIN members m ON m.owner_id=p.user_id AND m.secret=0 WHERE p.banned=0 AND p.last_seen>? "
                       "GROUP BY p.user_id HAVING n>=?", ts - TROUBLE_ACTIVE_DAYS * 86400, TROUBLE_MIN_MEN)
    if not who:
        return "Kulfat keladigan faol to'da yo'q."
    s = {"id": ts, "k": kind or await pick(), "end": end}
    await db.set_setting("trouble", json.dumps(s))
    await db.many("INSERT OR REPLACE INTO night_votes(night, act, user_id, opt) VALUES(?,?,?,-1)", [(ts, ACT, r["user_id"]) for r in who])
    k = KINDS[s["k"]]
    await msg.group_post(bot, f"🌩 <b>KULFAT: {k['title'].upper()}</b> {k['icon']}\n\n{k['scene']}\n\n📉 Chorasini ko'rmaganlarga: {k['effect']()}.\n⏱ Soat <b>{local(end):%H:%M}</b> gacha botda chorasini ko'ring!", channel=False)
    from .ui import kb
    for r in who:
        await msg.notify(bot, r["user_id"], card(s, r["n"]), kb(rows(s, r["n"])))
    return ""


def card(s, n) -> str:
    k = KINDS[s["k"]]
    return (f"🌩 <b>{k['title']}</b> {k['icon']}\n\n{k['scene']}\n\n📉 <b>Indamasangiz:</b> {k['effect']()}.\n\n"
            f"• {k['pay']}: {money(price(n))}, aniq qutulasiz\n• {k['try']}: tekin, omad {pct(TROUBLE_LUCK)}\n\n⏱ Soat {local(s['end']):%H:%M} gacha tanlang. Tanlov o'zgarmaydi.")


def rows(s, n) -> list:
    k = KINDS[s["k"]]
    return [[(f"{k['pay']} — {price(n)} ¥", f"tb:{s['id']}:0")], [(k["try"], f"tb:{s['id']}:1")]]


async def mine(uid, s):
    """O'yinchining tanlovi; None — kulfat unga tegishli emas."""
    return await db.val("SELECT opt FROM night_votes WHERE night=? AND act=? AND user_id=?", s["id"], ACT, uid) if s else None


async def waiting(uid) -> str:
    """Bosh menyu uchun: hali tanlamagan bo'lsa, kulfat nomi."""
    s = await state()
    return f"{KINDS[s['k']]['icon']} {KINDS[s['k']]['title']}" if s and await mine(uid, s) == -1 else ""


async def page(uid) -> tuple:
    s = await state()
    opt = await mine(uid, s)
    if opt is None:
        p = await game.get_player(uid)
        return "🌩 <b>Kulfat</b>\n\n" + (line(p) or "Hozir sizga tegishli kulfat yo'q. Tinch kunlarni qadrlang."), []
    n, k = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=0", uid), KINDS[s["k"]]
    if opt == -1:
        return card(s, n), rows(s, n)
    return f"🌩 <b>{k['title']}</b> {k['icon']}\n\n" + (f"✅ {k['pay'].split(' ', 1)[1]}: hammasi joyida, sizga zarar yetmaydi." if opt == 0 else
                                                         f"🤞 {k['try'].split(' ', 1)[1]}. Natija soat {local(s['end']):%H:%M} da ma'lum bo'ladi."), []


@db.tagged("night")
@db.whole
async def choose(uid, night, opt) -> str:
    s = await state()
    if not s or s["id"] != night or game.now() >= s["end"]:
        return "Kech bo'ldi: bu kulfat o'tib ketdi."
    have = await mine(uid, s)
    if have is None:
        return "Bu kulfat sizga tegmaydi."
    if have != -1:
        return "Siz allaqachon tanlagansiz."
    cost = price(await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=0", uid)) if opt == 0 else 0
    if cost and not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", cost, uid, cost):
        return f"Pul yetmaydi: {money(cost)} kerak. Tekin yo'lini sinab ko'rsangiz ham bo'ladi."
    if not await db.change("UPDATE night_votes SET opt=? WHERE night=? AND act=? AND user_id=? AND opt=-1", opt, night, ACT, uid):
        if cost:
            await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", cost, uid)
        return "Siz allaqachon tanlagansiz."
    return f"✅ −{money(cost)}. Sizga zarar yetmaydi." if cost else "🤞 Kelishdik. Endi omadga qoldi."


async def strike(uid, kind) -> str:
    """Zarar yetkazadi va nima bo'lganini aytadi. Zarar qiladigan narsa bo'lmasa — ''."""
    if uid in db.BOSS and kind in ("rats", "toll"):          # puli va ozig'i tugamaydi: foizi millionlab bo'lib chiqardi
        return ""
    end = until()
    if kind in ("flu", "bikes"):
        await db.run("UPDATE players SET nerf=?, nerf_until=? WHERE user_id=?", kind, end, uid)
        return f"📉 Ertaga 22:00 gacha: {KINDS[kind]['effect']()}."
    if kind == "heroes":
        n = await db.change("UPDATE heroes SET weak_until=MAX(weak_until, ?) WHERE user_id=?", end, uid)
        return f"📉 {n} ta personajingiz ertaga 22:00 gacha kuchsiz: ko'rsatkichlari −{pct(STROLL_WEAK)}." if n else ""
    if kind == "rats":
        await game.consume_food(uid)
        n = int((await game.get_player(uid))["food"] * TROUBLE_FOOD)
        await db.run("UPDATE players SET food=MAX(0, food-?) WHERE user_id=?", n, uid)
        return f"🍙 −{game.num(n)} oziq." if n else ""
    if kind == "toll":
        n = min(TROUBLE_CASH_MAX, int((await game.get_player(uid))["yuan"] * TROUBLE_CASH))
        return f"💴 −{money(n)}." if n > 0 and await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", n, uid, n) else ""
    if kind == "fire":
        t = next(iter(await db.all("SELECT * FROM territories WHERE owner_id=? AND special=0 ORDER BY RANDOM() LIMIT 1", uid)), None)
        if not t:
            return ""
        await game.settle(t)
        lost, add = int(t["pending"] / 2), max(0, min(TROUBLE_FIRE, TROUBLE_FIRE_MAX - t["damage"]))
        if not lost and not add:
            return ""
        await db.run("UPDATE territories SET damage=damage+?, pending=MAX(0, pending-?) WHERE id=? AND owner_id=?", add, lost, t["id"], uid)
        return f"🔥 {esc(game.tfull(t))}: " + ", ".join(([f"zarar +{add}%"] if add else []) + ([f"{money(lost)} kuydi"] if lost else [])) + (". Ko'chani ta'mirlasangiz, daromadi tiklanadi." if add else ".")
    home = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND status='home' AND secret=0", uid)
    n = min(TROUBLE_JAIL_MAX, max(1, int(home * TROUBLE_JAIL))) if home else 0
    n = n and await db.change("UPDATE members SET status='jail', until=? WHERE id IN (SELECT id FROM members WHERE owner_id=? AND status='home' AND secret=0 ORDER BY RANDOM() LIMIT ?)", end, uid, n)
    return f"🚔 {n} yigitingiz ertaga 22:00 gacha qamoqda. Garov: {money(BAIL_PRICE)} dan." if n else ""


@db.tagged("night")
@db.whole
async def finish(bot, s) -> None:
    """Vaqt tugadi: omad sinaladi, zarar yetadi, guruhga yakun chiqadi."""
    if (await state() or {}).get("id") != s["id"]:          # shu orada admin to'xtatgan
        return
    await db.set_setting("trouble", "")
    k = KINDS[s["k"]]
    n = {"pay": 0, "ok": 0, "hit": 0}
    for r in await db.all("SELECT v.user_id, v.opt FROM night_votes v JOIN players p ON p.user_id=v.user_id WHERE v.night=? AND v.act=? AND p.banned=0", s["id"], ACT):
        if r["opt"] == 0:
            n["pay"] += 1
            continue
        lucky = r["opt"] == 1 and random.random() < TROUBLE_LUCK
        harm = "" if lucky else await strike(r["user_id"], s["k"])
        n["hit" if harm else "ok"] += 1
        if lucky:
            await msg.notify(bot, r["user_id"], f"🍀 <b>{k['title']}: omad!</b>\n\n{k['ok']}")
        elif harm:
            await msg.notify(bot, r["user_id"], f"🌩 <b>{k['title']}</b>\n\n{k['hit']}\n\n{harm}")
    await book.add("night", head=k["title"], sub="Shahar kulfati", art=k["art"],
                   parts=[k["scene"], f"Kechga borib {n['pay'] + n['ok']} ta to'da bundan omon chiqdi, {n['hit']} tasi esa yo'q.", k["hit"] if n["hit"] >= n["pay"] + n["ok"] else k["ok"]])
    await msg.group_post(bot, f"🌩 <b>{k['title']}: yakun</b> {k['icon']}\n\n{k['hit'] if n['hit'] >= n['pay'] + n['ok'] else k['ok']}\n\n💴 Pul to'lab qutulganlar: {n['pay']}\n🍀 O'zi eplaganlar: {n['ok']}\n📉 Zarar ko'rganlar: {n['hit']}", channel=False)


async def due(d) -> bool:
    """Shu kuni (YYYY-MM-DD) kulfat kelishi kerakmi: urush, bosqin va mavsumning oxirgi kechasi yo'q kunlarda."""
    from . import nights
    return nights.plan().get(d, ("",))[0] not in ("inv", "final") and not warplan.on_day(await warplan.load(), date.fromisoformat(d))


async def tick(bot) -> None:
    s, ts, now = await state(), game.now(), local()
    if s:
        if ts >= s["end"]:
            await db.each("kulfat yakuni", [s], lambda _: finish(bot, s), lambda _: stop())
        return
    d = f"{now:%Y-%m-%d}"
    if not TROUBLE_AT[0] <= now.hour * 60 + now.minute < TROUBLE_AT[0] + 180 or await db.get_setting("trouble_day") == d \
            or await db.get_setting("season_closed") == str(await game.season_no()) or not await due(d):
        return

    async def start(_):
        await db.set_setting("trouble_day", d)
        if await enabled():
            await begin(bot, int(now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()) + TROUBLE_AT[1] * 60)
    await db.each("kulfat", [{"id": d}], start, lambda _: db.set_setting("trouble_day", d))


async def stop() -> None:
    """Admin to'xtatdi: hech kimga zarar yetmaydi."""
    await db.set_setting("trouble", "")
