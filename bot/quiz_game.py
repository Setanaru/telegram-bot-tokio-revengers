"""🏯 Botimiz haqida yana 200 ta savol. Javoblar data.py dan olinadi: narx yoki son o'zgarsa, savol ham o'zi yangilanadi."""
import random

from .data import *  # noqa: F401,F403


def _n(q, right, *others, unit=""):
    """Sonli savol: noto'g'ri javoblar o'xshash sonlardan, takrorsiz."""
    wrong = [x for x in dict.fromkeys(others) if x != right]
    if len(wrong) > 3:
        wrong = random.Random(q).sample(wrong, 3)
    for k in range(1, 4 - len(wrong)):         # admin o'zgartirgan son boshqalari bilan bir xil bo'lib qolsa ham, uchta noto'g'ri javob chiqadi
        wrong.append(max([right, *wrong]) + max(1, right // 5) * k)
    return ("Botimizda " + q, f"{right}{unit}", *(f"{x}{unit}" for x in wrong))


def _w(q, right, pool):
    """So'zli savol: noto'g'ri javoblar shu turdagi boshqa nomlardan."""
    return ("Botimizda " + q, right, *random.Random(q).sample(sorted(set(pool) - {right}), 3))


_t = lambda x: x["title"].split(" ", 1)[1]
_col = lambda d, k: [x[k] for x in d.values()]
_h = lambda x: f"{x:g}"
Q = []

# jangchilar
for _k, _ask in (("atk", "zarbasi nechaga teng"), ("hp", "joni nechaga teng"), ("def", "himoyasi nechaga teng"), ("agi", "chaqqonligi nechaga teng")):
    Q += [_n(f"bitta {u['name'].lower()} {_ask}?", u[_k], *_col(UNITS, _k), 20 if _k == "agi" else 70) for u in UNITS.values()]
Q += [_n(f"{UNIT_HI_LEVEL}-darajadan oshgan sardorga 1 ta {u['name'].lower()} necha ¥ ga tushadi?", u["price_hi"], *_col(UNITS, "price_hi"), 500) for u in UNITS.values()]
# ko'cha va to'siqlar
Q += [_n(f"{lv}-darajali 3-toifa ko'cha soatiga necha ¥ beradi?", c, *LEVEL_INCOME.values()) for lv, c in LEVEL_INCOME.items()]
Q += [_w(f"qaysi toifadagi ko'cha «{t['about']}» deb ta'riflanadi?", t["name"], _col(TIERS, "name")) for t in TIERS.values()]
Q += [_n(f"egasiz {TIERS[k]['name']} ko'chani necha kishilik mahalliy to'da qo'riqlaydi?", sum(TIERS[k]["npc"].values()), 5, 10, 25, 42, 60) for k in (1, 2)]
Q += [_n(f"{lv}-darajali to'siq necha ¥ turadi?", b["cost"], *_col(BARRICADE, "cost")[3:], 12000) for lv, b in BARRICADE.items() if lv == 7]
# ishlar
Q += [_n(f"«{_t(m)}» ishi necha daqiqa davom etadi?", m["min"], *_col(MISSIONS, "min")) for m in MISSIONS.values()]
Q += [_n(f"«{_t(m)}» ishi necha obro' beradi?", m["xp"], *_col(MISSIONS, "xp")) for m in MISSIONS.values()]
Q += [_n(f"«{_t(m)}» ishidan ko'pi bilan necha ¥ olsa bo'ladi?", m["yuan"][1], *(x["yuan"][1] for x in MISSIONS.values())) for m in MISSIONS.values()]
# personajlar
_TEAMS = {"Yollanma uchlik": INV_TRIO} | {c["name"]: c["keys"] for c in INV_CREWS.values()}
_FOES = {k: INV_HEROES[k] for ks in _TEAMS.values() for k in ks}          # faqat o'yinda chiqadigan dushmanlar
_WHO = {k: h for k, h in (HEROES | _FOES).items() if k in HERO_SKILLS}
Q += [_w(f"«{HERO_SKILLS[k][0]}» skilli qaysi personajniki?", h["name"], _col(_WHO, "name")) for k, h in _WHO.items()]
Q += [_w(f"dushman personaji {INV_HEROES[k]['name']} qaysi safda jang qiladi?", t, [*_TEAMS, "Shibuya qo'riqchilari", "Mayda bezorilar"]) for t, ks in _TEAMS.items() for k in ks]
Q += [_w(f"{t} safining sardori kim?", INV_HEROES[ks[0]]["name"], _col(_FOES, "name")) for t, ks in _TEAMS.items()]
Q += [_w(f"personaj {h['name']} yigitlarning ko'proq nimasini oshiradi?", "Zarbasini" if h["base"] == "hit" else "Jonini", ["Zarbasini", "Jonini", "Maoshini", "Tezligini"]) for h in HEROES.values() if h["base"] in ("hit", "wall")]
Q += [_n(f"«{a['name']}» personajning {'zarbasini' if a['slot'] == 'weapon' else 'jonini'} necha foizga oshiradi?", round(a["bonus"] * 100), 5, 10, 20, 35, 50, unit="%") for a in ARTIFACTS.values() if a["slot"] != "charm"]
# bosqin
Q += [_w(f"{c} shahrining Doni kim?", d, [x for _, x in INVADERS]) for c, d in INVADERS]
# unvon, sovg'a, mukofot
Q += [_n(f"«{t}» unvoni nechanchi darajada beriladi?", lv, *(x for x, _ in TITLES)) for lv, t in TITLES if lv > 1]
Q += [_n(f"kunlik sovg'aning {i}-kunida necha ¥ beriladi?", y, *(x for x, _ in LOGIN_GIFTS)) for i, (y, _) in enumerate(LOGIN_GIFTS, 1)]
Q += [_n(f"tungi poygada {i}-o'rin necha ¥ oladi?", RACE_PRIZES[i - 1], 15, 45, 60, 75, 100) for i in (2, 3)]
Q += [_n(f"hafta reytingida {i}-o'rin necha ¥ oladi?", WEEK_PRIZES[i - 1], 200, 300, 600, 750, 1050, 1500) for i in (2, 3, 4)]
Q += [_n(f"mavsum oxirida {i}-o'rin necha kunlik VIP oladi?", d, 1, 3, 7, 14, 30) for i, d in enumerate(SEASON_VIP_DAYS, 1)]
# do'kon
Q += [_n(f"«{_t(p)}» narxi chegirmasiz necha so'm?", p["price"], *_col(VIP_PACKS, "price")) for p in VIP_PACKS.values()]
Q += [_n(f"«{_t(VIP_PACKS[k])}» ichida necha ¥ bor?", VIP_PACKS[k]["yuan"], *(p["yuan"] for p in VIP_PACKS.values() if p["yuan"])) for k in ("start", "bronza", "kumush", "oltin")]
Q += [_n(f"«{_t(VIP_PACKS[k])}» nechta palata beradi?", VIP_PACKS[k]["beds"], 1, 3, 5, 8, 18) for k in ("start", "bronza", "kumush", "oltin")]
Q += [_n(f"{b['name'].lower()} yo'lovchisiga qancha zarba qo'shadi?", round((b["bonus"] - 1) * 100), 0, 5, 10, 20, 30, unit="%") for b in BIKES.values() if b["bonus"] > 1]
# qoidalar
Q += [
    _n("bosqin paytida chegaradagi jang necha daqiqa davom etadi?", INV_FIGHT_SEC // 60, 5, 10, 30, 45),
    _n("bosqin jangi boshlangach, chegaraga necha daqiqa odam yuborsa bo'ladi?", INV_OPEN_SEC // 60, 3, 5, 15, 20),
    _n("chegarada yutilganda ham jangchilarning odatda kamida necha foizi halok bo'ladi?", round(INV_DEATH_MIN * 100), 5, 10, 25, 60, unit="%"),
    _n("urush yo'q paytda qo'riqchini kamida necha soat chaqirib olib bo'lmaydi?", GUARD_LOCK_HOURS, 1, 2, 8, 24),
    _n("bir sardor birdaniga ko'pi bilan nechta hujum yubora oladi?", ATTACKS_MAX, 1, 2, 5, 10),
    _n("jangda egallangan ko'chaga necha daqiqa tinchlik beriladi?", CAPTURE_SHIELD_MIN, 10, 30, 60, 120),
    _n("mavsum oxirida nechta eng yaxshi to'da chempionlar tarixiga yoziladi?", 10, 3, 5, 20, 50),
    _n("mavsum hisobida har bir ko'cha necha ochko beradi?", SEASON_TERR, 50, 100, 500, 1000),
    _n("mavsum hisobida Don taxti necha ochko beradi?", SEASON_DON, 100, 300, 500, 5000),
    _n("kunlik sandiqdan necha ¥ chiqadi?", CHEST[0], 50, 80, 200, 300),
    _n("kunlik oltin sandiqdan necha ¥ chiqadi?", CHEST2[0], 90, 120, 300, 500),
    _n("yangi sardor o'yinni nechta oziq bilan boshlaydi?", START_FOOD, 100, 200, 1000, 2000),
    _n(f"{FOOD_LOT} ta oziq sotib olish necha ¥?", FOOD_BUY_PRICE, 100, 120, 200, 250),
    _n("maxsus ko'cha josusini yollash necha ¥ turadi?", SPIES["pro"]["price"], 300, 500, 1500, 2000),
    _n("muvaffaqiyatli razvedkadan keyin himoya necha daqiqa zaif turadi?", SPY_WEAKEN_SEC // 60, 5, 15, 30, 120),
    _n("personajning maxsus skilli nechanchi darajada ochiladi?", HERO_SKILL_LEVEL, 2, 3, 8, 10),
    _n("premium personaj aylantirilganda Mikey yoki Draken chiqish ehtimoli jami necha foiz?", 2 * HERO_RARE_PCT, 1, 10, 20, 50, unit="%"),
    _n("eng kichik omonat necha ¥?", BANK_MIN, 10, 50, 500, 1000),
    _n("kredit kechiksa, har kuni necha foiz jarima qo'shiladi?", round(LOAN_FINE * 100), 1, 5, 20, 30, unit="%"),
    _n("VIP o'yinchi hududidan necha foiz ko'p daromad oladi?", round(VIP_INCOME_BONUS * 100), 5, 10, 30, 50, unit="%"),
    _n("VIP o'yinchi har kuni qo'shimcha necha ¥ sovg'a oladi?", VIP_DAILY_YUAN, 50, 100, 300, 500),
    _n("VIP o'yinchi necha soatda bir marta nomini bepul almashtiradi?", RENAME_VIP_HOURS, 1, 12, 48, 72),
    _n("profil videosi ko'pi bilan necha soniya bo'ladi?", MEDIA_VIDEO_SEC, 10, 15, 30, 120),
    _n(f"taklif qilingan do'st {REF_LEVEL}-darajaga chiqsa, uni chaqirgan sardor necha ¥ oladi?", REF_REWARD[0], 50, 100, 500, 1000),
    _n("taklif qilingan do'st nechanchi darajaga chiqsa, taklif qilgan odamga bonus beriladi?", REF_LEVEL, 1, 5, 7, 10),
    _n("kasalxonadagi 3-palata necha ¥ turadi?", BED_PRICE_BASE, 100, 150, 500, 1000),
    _n("Oltin pack egasini necha soat hujumdan himoya qiladi?", VIP_PACKS["oltin"]["shield_h"], 12, 24, 72, 96),
    _n("quizda bitta savolga necha soniya beriladi?", QUIZ_SEC, 5, 10, 30, 60),
    _n("yangi mavsumda birinchi Don necha soatdan keyin aniqlanadi?", DON_START_DELAY_H, 1, 12, 24, 72),
    _n("arenada yutqazgan sardor necha ¥ oladi?", ARENA_LOSE[0], 0, 5, 25, 38),
    ("Botimizda yollanma uchlik bosqinga kimning puliga keladi?", "Bosqinchi Donning", "Tokio Donining", "Mayda bezorilarning", "Politsiyaning"),
    ("Botimizda bosqinchilar chegarani yorib o'tsa, Shibuya chorrahasida kim bilan urishadi?", "Uning qo'riqchilari bilan", "Politsiya bilan", "Hech kim bilan", "Mayda bezorilar bilan"),
    ("Botimizda bosqin hikoyasining boblari qayerda chiqadi?", "Guruhda", "Kanalda", "Bankda", "Do'konda"),
    ("Botimizda mavsum oxirida 1-o'rinni kim oladi (taxt bo'sh bo'lmasa)?", "Tokio Doni", "Eng boy sardor", "Eng yangi o'yinchi", "Quizda eng ko'p yutgan"),
    ("Botimizda oziq qayerda sotiladi?", "Oziq bozorida", "Arenada", "Kasalxonada", "Chegarada"),
    ("Botimizda ko'cha zarar ko'rsa, nima qilish kerak?", "Ta'mirlash", "Josus yuborish", "Omonat qo'yish", "Quiz o'ynash"),
    ("Botimizda qamoqdagi yigitni muddatidan oldin qanday chiqarasiz?", "Garov to'lab", "Arenada yutib", "Oziq berib", "Festivalga borib"),
    ("Botimizda personajni kuchaytirish uchun nima kerak?", "Yuan", "Mototsikl", "Palata", "Josus"),
    ("Botimizda 🍙 belgisi nimani bildiradi?", "Oziqni", "Pulni", "Obro'ni", "Palatani"),
    ("Botimizda 🛵 belgisi qaysi jangchini bildiradi?", "Mopedchini", "Talabani", "Kaltakchini", "Ko'cha bezorisini"),
    ("Botimizda 👊 belgisi qaysi jangchini bildiradi?", "Ko'cha bezorisini", "Talabani", "Kaltakchini", "Mopedchini"),
]
