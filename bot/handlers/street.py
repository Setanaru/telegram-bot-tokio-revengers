"""🌃 Ko'cha sarguzashtlari (kuch bilan, cheksiz takror), 🏁 tungi poyga va 🏮 festival."""
import random

from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import db, festival, game, keep, progress
from ..data import *  # noqa: F401,F403
from ..ui import BACK, alert, bar, show

router = Router()
money = game.money

# (voqea, [(tugma, omad %, (¥, 🍙, ✨), yutuq matni, zarar ¥, omadsizlik matni)])
SCENES = [
    ("🌧 Yomg'irda bir qiz soyabonsiz bekatda turibdi, uch bezori uni o'rab olgan.", [
        ("👊 Aralashish", 60, (35, 0, 6), "Bezorilar qochdi. Qizning akasi rahmat aytib, choychaqa berdi.", 12, "Bezorilar ko'pchilik ekan — ko'zingiz ko'kardi."),
        ("📞 Politsiya deb baqirish", 88, (14, 0, 4), "Bezorilar tarqab ketdi. Qiz sizga shirinlik berdi.", 0, "Hech kim ishonmadi, lekin qiz qochib ulgurdi.")]),
    ("🍜 Ramenxona egasi: «Bir o'tirishda 5 kosa yesang, pul to'layman» deydi.", [
        ("🍜 Bellashuv", 50, (45, 30, 4), "Beshinchi kosa ham bo'shadi! Butun oshxona qarsak chaldi.", 20, "To'rtinchi kosada taslim bo'ldingiz. Hisobni to'lang."),
        ("🧽 Idish yuvish", 95, (12, 20, 2), "Bir soat idish yuvdingiz — haqi va bir kosa ramen.", 0, "Bitta kosa sindi, haq berilmadi.")]),
    ("🏍 Garajda tashlandiq mototsikl turibdi. Egasi yo'qdek.", [
        ("🔧 Tuzatib sotish", 55, (50, 0, 5), "Ikki soat kuy — motor o'kirdi. Yaxshi pulga ketdi!", 18, "Ehtiyot qismga pul ketdi, motor yonmadi."),
        ("🔎 Egasini topish", 85, (18, 0, 6), "Egasi keksa usta ekan — ko'zi yoshlandi va sovg'a berdi.", 0, "Egasini topa olmadingiz.")]),
    ("🎴 Xiyobonda chol sizga uchta stakan o'yinini taklif qilyapti.", [
        ("👀 Diqqat bilan kuzatish", 45, (40, 0, 3), "Chol hayron: «Ko'zing o'tkir ekan!»", 15, "Uchala stakan ham bo'sh edi..."),
        ("🚶 O'tib ketish", 100, (5, 0, 3), "Yo'lda 5 yen topib oldingiz. Aqlli qaror.", 0, "")]),
    ("🐕 Ko'chada yo'qolgan it — bo'ynida manzil yozilgan.", [
        ("🏠 Uyiga olib borish", 90, (22, 15, 5), "Egasi boy oila ekan — itni quchib yig'ladi.", 0, "It yo'lda qochib ketdi."),
        ("🍖 Boqib olish", 70, (0, 0, 9), "It endi to'dangiz bilan yuradi — mahalla sizni yaxshi ko'rib qoldi.", 8, "It hamma oziqni yeb, g'oyib bo'ldi.")]),
    ("🥊 Yer osti zalida notanish jangchi: «Bitta raund, kim yiqilsa — to'laydi».", [
        ("🥊 Chiqish", 50, (55, 0, 8), "Bitta aniq zarba — zal jim qoldi.", 25, "U sobiq bokschi ekan."),
        ("🎟 Tomosha qilish", 90, (10, 0, 3), "Jangdan foydali usul o'rgandingiz.", 0, "Zalni politsiya yopib qo'ydi.")]),
    ("📦 Bir odam «shu qutini manzilga yetkaz, savol berma» deydi.", [
        ("🏃 Yetkazish", 58, (48, 0, 4), "Qutida eski vazalar ekan. Haqi yaxshi.", 20, "Yo'lda qutini tushirib yubordingiz — zararini to'ladingiz."),
        ("❓ Ichini so'rash", 80, (15, 0, 5), "Odam kulib yubordi va halol ish taklif qildi.", 0, "U boshqasini topdi.")]),
    ("🚇 Metroda cho'ntakkesar bir kampirning hamyonini oldi.", [
        ("🏃 Quvish", 62, (32, 0, 8), "Tutdingiz! Kampir hamyondan sizga ulush berdi.", 5, "U olomonda g'oyib bo'ldi."),
        ("👁 Yo'lini to'sish", 78, (16, 0, 5), "Cho'ntakkesar hamyonni tashlab qochdi.", 0, "Boshqa eshikdan chiqib ketdi.")]),
    ("🎤 Karaoke bar bo'sh qolgan, egasi: «Mijoz olib kelsang, foizi seniki».", [
        ("📣 Olomon yig'ish", 60, (42, 0, 4), "Bar to'ldi! Egasi va'dasida turdi.", 8, "Yomg'ir yog'di, hech kim kelmadi."),
        ("🎶 O'zi kuylash", 55, (28, 10, 6), "Ovozingiz yoqdi — choychaqa yog'ildi.", 0, "Mikrofon ham chidamadi...")]),
    ("🧒 Mahalla bolalari: «Aka, bizga himoyalanishni o'rgating!»", [
        ("🥋 O'rgatish", 92, (6, 10, 10), "Bolalar sizni ustoz deb chaqiryapti.", 0, "Ota-onalari chaqirib olib ketdi."),
        ("🍡 Shirinlik olib berish", 85, (0, 0, 8), "Mahalla sizni hurmat qila boshladi.", 6, "Shirinlik yetmay qoldi, janjal chiqdi.")]),
    ("🚚 Yuk mashinasi g'ildiragi teshilib, yo'lni to'sib qo'ygan.", [
        ("🛞 Almashtirish", 82, (24, 10, 4), "Haydovchi rahmat aytib, bir quti mahsulot berdi.", 0, "Domkrat sindi."),
        ("📦 Yukni tashish", 65, (36, 20, 4), "Belingiz og'ridi, lekin haqi yaxshi.", 6, "Bitta quti yorilib ketdi.")]),
    ("🗺 Eski kitob ichidan qo'lda chizilgan xarita chiqdi: «Ko'prik ostida».", [
        ("⛏ Qazish", 40, (70, 0, 6), "Zanglagan qutida eski tangalar!", 10, "Faqat konserva bankasi chiqdi."),
        ("💰 Xaritani sotish", 90, (16, 0, 2), "Kolleksioner darrov oldi.", 0, "Hech kim qiziqmadi.")]),
    ("🏀 Raqib mahalla bolalari basketbolga chaqiryapti.", [
        ("🏀 O'ynash", 55, (34, 0, 7), "Oxirgi soniyada g'alaba to'pi!", 12, "Bir ochko yetmadi."),
        ("🤝 Do'stona o'yin", 90, (8, 15, 5), "Hammangiz birga limonad ichdingiz.", 0, "Yomg'ir o'yinni to'xtatdi.")]),
    ("👻 Tashlandiq kasalxonadan yorug'lik ko'rinyapti.", [
        ("🔦 Kirish", 48, (58, 0, 8), "Ichkarida o'g'irlangan mol ombori — mukofot sizga!", 15, "Qochayotib telefoningizni sindirdingiz."),
        ("📸 Tashqaridan suratga olish", 85, (15, 0, 4), "Surat gazetada chiqdi.", 0, "Surat xira chiqdi.")]),
    ("🍣 Baliq bozorida egasi: «Tunchani 3 daqiqada kes!»", [
        ("🔪 Sinab ko'rish", 52, (40, 35, 4), "Qo'lingiz oltin ekan!", 14, "Tuncha isrof bo'ldi, puli sizdan."),
        ("🧊 Muz tashish", 94, (12, 20, 2), "Muzlab ketdingiz, ammo haqi berildi.", 0, "Muz erib ketdi.")]),
    ("🎭 Kinochilar ko'cha jangi sahnasiga odam qidiryapti.", [
        ("🎬 Kaskadyor bo'lish", 63, (44, 0, 5), "Rejissyor: «Mana bu haqiqiy zarba!»", 6, "Noto'g'ri yiqildingiz — dublni buzdingiz."),
        ("🧍 Olomonda turish", 96, (13, 10, 2), "Uch soat turdingiz, tushlik ham berishdi.", 0, "Sahna bekor bo'ldi.")]),
    ("🧓 Keksa yakka ustoz sizga sirli zarba o'rgatmoqchi, lekin sinov bor.", [
        ("🧘 Sinovdan o'tish", 57, (0, 0, 16), "Ustoz bosh irg'adi: «Sen tayyorsan».", 0, "Sabr yetmadi. Ustoz kulib qo'ydi."),
        ("🍵 Choy damlab berish", 90, (10, 0, 7), "Suhbatdan ko'p narsa o'rgandingiz.", 0, "Choy to'kildi.")]),
    ("🚓 Politsiya sizni to'xtatdi: «Hujjat!»", [
        ("😎 Xotirjam gaplashish", 80, (10, 0, 6), "Ofitser eski sinfdoshingiz ekan.", 15, "Jarima yozishdi."),
        ("🏃 Qochish", 45, (0, 0, 14), "Uch mahalla nariga yetib oldingiz. Afsona!", 25, "Tutishdi. Jarima ikki barobar.")]),
    ("💐 Gul do'koni egasi: «Yetkazib beruvchi kelmadi, yordam ber!»", [
        ("🚲 20 ta guldasta", 75, (30, 0, 4), "Hammasi o'z vaqtida yetdi.", 4, "Ikkitasi so'lib qoldi."),
        ("🌹 Bittasini o'ziga so'rash", 70, (12, 0, 7), "Kimgadir berdingiz — u kuldi.", 0, "Egasi rozi bo'lmadi.")]),
    ("🎰 O'yin avtomatlari zalida rekord 9 990 ochko turibdi.", [
        ("🕹 Rekordni urish", 42, (52, 0, 7), "10 000! Ismingiz ekranda!", 12, "Yetmadi. Yana bir tanga ketdi."),
        ("🧸 Qo'g'irchoq olish", 60, (20, 0, 4), "Ushladi! Bir bolaga sotdingiz.", 6, "Changal bo'sh ko'tarildi.")]),
    ("🌉 Ko'prikda raqib to'daning yolg'iz a'zosi yig'lab o'tiribdi.", [
        ("🤝 Gaplashish", 82, (8, 0, 12), "Do'st orttirdingiz. Ko'cha hammani dushman qilmaydi.", 0, "U gaplashishni istamadi."),
        ("🍺 Limonad olib berish", 88, (0, 0, 9), "Jim o'tirdingiz. Ba'zan shu yetarli.", 4, "U ketib qoldi.")]),
    ("🔥 Kichik do'kondan tutun chiqyapti, ichkarida kimdir bor!", [
        ("🧯 Ichkariga kirish", 58, (40, 20, 14), "Qutqardingiz! Butun ko'cha sizni olqishladi.", 10, "Tutundan nafasingiz qisdi, lekin o't o'chiruvchilar yetib keldi."),
        ("📣 Odam chaqirish", 90, (12, 10, 7), "Chelak zanjiri bilan o'chirdingiz.", 0, "Kech qoldi, lekin hech kim zarar ko'rmadi.")]),
    ("♟ Bog'da qariyalar shogi o'ynayapti, bittasi sizga joy bo'shatdi.", [
        ("♟ Garovga o'ynash", 47, (38, 0, 5), "Uch yurishda mot!", 14, "Buva 50 yildan beri o'ynar ekan."),
        ("👂 Maslahat tinglash", 95, (5, 0, 8), "«Podshohni emas, yo'lni qo'riqla» — esda qoldi.", 0, "Hammasi uxlab qoldi.")]),
    ("📱 Yerda qimmat telefon yotibdi, qo'ng'iroq kelyapti.", [
        ("📞 Javob berish", 87, (26, 0, 7), "Egasi yugurib keldi va mukofot berdi.", 0, "Batareya tugadi."),
        ("🏪 Do'konga topshirish", 93, (10, 0, 6), "Sotuvchi: «Halol yigit ekansan».", 0, "Do'kon yopiq edi.")]),
]
# pul mukofoti va jarimasi muvozanat uchun uchdan biri olinadi (5 ¥ gacha bo'lgani o'zicha)
_cut = lambda n: n if n <= 5 else max(5, round(n / 3))
SCENES = [(t, [(b, ok, (int(_cut(y) * STREET_PAY + .5), f, x), win, _cut(loss), fail) for b, ok, (y, f, x), win, loss, fail in o]) for t, o in SCENES]


async def energy(p):
    """(kuch, keyingi kuchgacha soniya)"""
    if p["boss"]:
        return ENERGY_MAX, 0
    ts, step = game.now(), ENERGY_MIN * 60
    e, at = p["energy"], p["energy_at"] or ts
    got = max(0, ts - at) // step
    if e + got >= ENERGY_MAX:
        return ENERGY_MAX, 0
    return e + got, step - (ts - at) % step


async def spend_energy(uid) -> bool:
    p = await game.get_player(uid)
    e, wait = await energy(p)
    if e < 1:
        return False
    ts, step = game.now(), ENERGY_MIN * 60
    await db.run("UPDATE players SET energy=?, energy_at=? WHERE user_id=?", e - 1, ts - (step - wait if wait else 0), uid)
    return True


@router.callback_query(F.data == "street")
async def cb_street(cb: CallbackQuery, player, note=""):
    p = await game.get_player(player["user_id"])
    e, wait = await energy(p)
    races = await progress.today(p["user_id"], "race")
    slot = await festival.active()
    text = (note + "🌃 <b>TUNGI KO'CHALAR</b>\n\nTokio uxlamaydi. Ko'chaga chiqing — har safar boshqa voqea, qaror esa sizniki: "
            "tavakkal ko'proq beradi, ehtiyotkorlik ishonchliroq.\n\n"
            f"⚡️ Kuch: {bar(e, ENERGY_MAX, 12)} {e}/{ENERGY_MAX}" + (f" (+1 — {wait // 60 + 1} daqiqada)" if wait else "")
            + f"\n🏁 Bugungi poygalar: {races}/{RACE_DAILY}\n🌃 Bugungi sarguzashtlar: {await progress.today(p['user_id'], 'street')}\n"
            f"💴 {money(p['yuan'])}   🍙 {game.food_str(p['food'])}")
    rows = [[("🚶 Ko'chaga chiqish (1⚡️)", "st:go")], [("🏁 Poyga", "race"), ("🥊 Arena", "arena")] + ([] if slot else [("🏮 Festival", "fest")])]
    if slot:
        rows.insert(0, [(f"{FESTIVALS[slot][0]}" + (" ✅" if await festival.joined(p["user_id"], slot) else " ❗"), "fest")])
    await show(cb, text, rows + [[("📋 Vazifalar", "quests"), BACK]])


@router.callback_query(F.data == "st:go")
async def cb_go(cb: CallbackQuery, player):
    uid = player["user_id"]
    sid = await keep.get(uid, "scene")      # bitta voqeaga bir marta javob
    if sid is None or sid >= len(SCENES):   # javobsiz qolgan voqea bo'lsa, o'sha qayta ko'rsatiladi
        if not await spend_energy(uid):
            _, wait = await energy(await game.get_player(uid))
            await alert(cb, f"⚡️ Kuch tugadi. Keyingisi {wait // 60 + 1} daqiqadan keyin. Shu orada arena, poyga yoki ishlar bor!")
            return
        last = await db.val("SELECT n FROM counters WHERE user_id=? AND period='all' AND event='street'", uid) or 0
        rng = random.Random(f"{uid}:{last // len(SCENES)}")       # hamma voqea chiqib bo'lmaguncha takrorlanmaydi
        sid = rng.sample(range(len(SCENES)), len(SCENES))[last % len(SCENES)]
        await keep.put(uid, "scene", sid)
    text, opts = SCENES[sid]
    lines = [f"{b} — omad ~{ok}%" for b, ok, *_ in opts]
    await show(cb, f"🌃 <b>Ko'cha voqeasi</b>\n\n{text}\n\n" + "\n".join(lines) + "\n\nNima qilasiz?",
               [[(o[0], f"st:{sid}:{i}")] for i, o in enumerate(opts)])


@router.callback_query(F.data.regexp(r"^st:\d+:\d$"))
async def cb_choice(cb: CallbackQuery, player):
    uid = player["user_id"]
    _, sid, i = cb.data.split(":")
    if await keep.get(uid, "scene") != int(sid) or int(sid) >= len(SCENES) or int(i) >= len(SCENES[int(sid)][1]):
        await alert(cb, "Bu voqea o'tib ketdi. Yana ko'chaga chiqing!")
        return
    await keep.put(uid, "scene", None)
    _, ok, (y, f, x), win, loss, fail = SCENES[int(sid)][1][int(i)]
    await progress.track(uid, "street")
    if random.random() * 100 < ok:
        await progress.reward(uid, y, f, x)
        text = f"✅ {win}\n\n" + " ".join(([f"+{y} ¥"] if y else []) + ([f"+{f} 🍙"] if f else []) + [f"+{x} ✨"])
    else:
        paid = min(loss, (await game.get_player(uid))["yuan"])
        if paid:
            await db.run("UPDATE players SET yuan=MAX(0, yuan-?) WHERE user_id=?", paid, uid)
        await progress.add_xp(uid, 1)
        text = f"❌ {fail}\n\n" + (f"−{paid} ¥ " if paid else "") + "+1 ✨"
    e, _ = await energy(await game.get_player(uid))
    more = [("🚶 Yana chiqish (1⚡️)", "st:go")] if e else [("🏁 Tungi poyga", "race")]
    await show(cb, f"🌃 {text}\n\n⚡️ Kuch: {e}/{ENERGY_MAX}", [more, [("🌃 Ko'cha", "street"), BACK]])


# ------------------------------------------------------------------ tungi poyga
RIVALS = ["Qora Lochin", "Neon Kenta", "Tezkor Aoi", "Bo'ron Riku", "Shamol Yuna", "Temir Goro", "Kumush Ran", "Chaqmoq Sho"]
STAGES = ["🚦 <b>START!</b> Motorlar o'kirdi, oldinda uzun tekis yo'l.", "🌀 <b>KESKIN BURILISH.</b> Asfalt nam, raqiblar yoningizda.",
          "🌉 <b>OXIRGI KO'PRIK.</b> Marra chirog'i ko'rindi!"]
MOVES = {"s": ("🐢 Ehtiyotkor", "ishonchli, lekin sekin"), "m": ("🏍 Me'yorida", "tezlik va xavf teng"), "g": ("🔥 To'liq gaz", "yo zo'r tezlik, yo sirpanish")}


async def best_bike(p):
    return next((k for k in BIKE_BEST_FIRST if p["bikes_" + k]), None)


@router.callback_query(F.data == "race")
async def cb_race(cb: CallbackQuery, player):
    p = await game.get_player(player["user_id"])
    used, bike = await progress.today(p["user_id"], "race"), await best_bike(p)
    text = ("🏁 <b>TUNGI POYGA</b>\n\nTo'rt chavandoz, uch bosqich. Har bosqichda tezlikni o'zingiz tanlaysiz.\n\n"
            f"🏍 Mototsiklingiz: {BIKES[bike]['name'] if bike else '''yo'q — mahalladan ijaraga olasiz (sekinroq)'''}\n"
            f"🎟 Bugun: {used}/{RACE_DAILY}, qatnashish {RACE_FEE} ¥\n"
            f"🥇 {RACE_PRIZES[0]} ¥   🥈 {RACE_PRIZES[1]} ¥   🥉 {RACE_PRIZES[2]} ¥\n💴 Pulingiz: {money(p['yuan'])}")
    await show(cb, text, ([[("🏁 Startga!", "rc:start")]] if used < RACE_DAILY else [[(f"Ertaga yana {RACE_DAILY} ta poyga", "noop")]]) + [[("🌃 Ko'cha", "street"), BACK]])


def race_view(r):
    board = sorted([["🏍 Siz", r["me"]], *r["foes"]], key=lambda x: -x[1])
    lines = "\n".join(f"{i}. {n}" for i, (n, _) in enumerate(board, 1))
    return (f"🏁 {r['log']}{STAGES[r['stage']]}\n\n{lines}\n\n" + "\n".join(f"{a} — {b}" for a, b in MOVES.values()),
            [[(a, f"rc:{r['stage']}:{k}") for k, (a, _) in MOVES.items()]])


@router.callback_query(F.data.startswith("rc:"))
async def cb_race_move(cb: CallbackQuery, player):
    uid, act = player["user_id"], cb.data[3:]
    r = await keep.get(uid, "race")
    if act == "start":
        if not r:
            if await progress.today(uid, "race") >= RACE_DAILY:
                await alert(cb, "Bugungi poygalar tugadi. Ertaga keling!")
                return
            if not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", RACE_FEE, uid, RACE_FEE):
                await alert(cb, f"Qatnashish {RACE_FEE} ¥ turadi.")
                return
            await progress.track(uid, "race")
            bike = await best_bike(await game.get_player(uid))
            r = {"stage": 0, "me": 0.0, "log": "", "bonus": {None: -.4, "eski": 0, "kocha": .4, "kuchli": .8}[bike],
                 "foes": [(n, 0.0) for n in random.sample(RIVALS, 3)]}
            await keep.put(uid, "race", r)
        await show(cb, *race_view(r))
        return
    stage, _, move = act.partition(":")
    if not r or move not in MOVES or stage != str(r["stage"]):
        await alert(cb, "Bu poyga tugagan. Yangisini boshlang!")
        return
    if move == "s":
        gain, log = random.uniform(1.8, 2.6), "Toza o'tdingiz."
    elif move == "m":
        gain, log = (random.uniform(2.6, 3.6), "Ritmni topdingiz!") if random.random() < .8 else (random.uniform(.8, 1.6), "Raqib yo'lingizni kesdi.")
    else:
        gain, log = (random.uniform(4, 5.2), "🔥 Shamoldek uchdingiz!") if random.random() < .55 else (random.uniform(0, .8), "💥 G'ildirak sirpandi, tezlikni yo'qotdingiz!")
    r["me"] += max(0, gain + r["bonus"])
    r["foes"] = [(n, s + random.uniform(1.5, 4.2)) for n, s in r["foes"]]
    r["stage"] += 1
    r["log"] = f"<i>{log}</i>\n\n"
    if r["stage"] < len(STAGES):
        await keep.put(uid, "race", r)
        await show(cb, *race_view(r))
        return
    await keep.put(uid, "race", None)
    board = sorted([["🏍 Siz", r["me"]], *r["foes"]], key=lambda x: -x[1])
    place = [n for n, _ in board].index("🏍 Siz")
    prize, xp = RACE_PRIZES[place], (14, 9, 6, 3)[place]
    await progress.reward(uid, prize, 0, xp)
    if not place:
        await progress.track(uid, "race_win")
    lines = "\n".join(f"{'🥇🥈🥉🏳'[i]} {n}" for i, (n, _) in enumerate(board))
    left = RACE_DAILY - await progress.today(uid, "race")
    await show(cb, f"🏁 <i>{log}</i>\n\n<b>MARRA!</b> Siz {place + 1}-o'rindasiz{' 🎉' if not place else ''}\n\n{lines}\n\n"
                   f"{f'+{prize} ¥ ' if prize else ''}+{xp} ✨", ([[(f"🔁 Yana poyga ({left} ta qoldi)", "rc:start")]] if left > 0 else [])
               + [[("🌃 Ko'cha", "street"), BACK]])


# ------------------------------------------------------------------ festival
@router.callback_query(F.data == "fest")
async def cb_fest(cb: CallbackQuery, player):
    await show(cb, await festival.join(player["user_id"]), [[("🌃 Tungi ko'chalar", "street"), ("📋 Vazifalar", "quests")], [BACK]])
