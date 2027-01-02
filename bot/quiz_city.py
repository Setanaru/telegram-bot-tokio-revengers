"""🏙 Botimiz haqida uchinchi to'plam: hisob-kitob, tungi ko'cha, xarita, tugmalar va qoidalar. Sonlar data.py dan olinadi.

Maxfiy narsalar bu yerga yozilmaydi: yashirin hikoyalar va bosqinchilarning kuchi haqida savol yo'q."""
from .data import *  # noqa: F401,F403
from .progress import xp_for
from .quiz_game import _col, _n, _t, _w

Q = []


def _near(q, right, unit=""):
    """Hisob savoli: noto'g'ri javoblar to'g'risiga yaqin sonlar."""
    step = next((s for s in (1000, 500, 100, 50, 10, 5) if right >= s * 4), 1)
    return _n(q, right, *(x for x in (right - 2 * step, right - step, right + step, right + 2 * step) if x > 0), unit=unit)


def _yn(text):
    """Har qatorda: savol | to'g'ri | noto'g'ri | noto'g'ri | noto'g'ri"""
    return [("Botimizda " + a, *rest) for a, *rest in ([x.strip() for x in line.split("|")] for line in text.strip().split("\n"))]


# ------------------------------------------------------------------ hisob-kitob
for _u in UNITS.values():
    _name = _u["name"].lower()
    Q += [_near(f"{k} ta {_name} (boshlang'ich narxda) jami necha ¥ turadi?", _u["price"] * k) for k in (5, 10)]
    Q += [_n(f"uyda o'tirgan 4 ta {_name} kuniga nechta oziq yeydi?", round(_u["food"] * HOME_FOOD * 4), *(round(u["food"] * HOME_FOOD * 4) for u in UNITS.values()), 20, 120)]
    Q += [_near(f"qo'riqda turgan 10 ta {_name} kuniga jami nechta oziq yeydi?", _u["food"] * 10)]
Q += [_near(f"3 ta {b['name'].lower()} jami necha ¥ turadi?", b["price"] * 3) for b in BIKES.values()]
Q += [_near(f"{lv}-darajali 3-toifa ko'cha bir sutkada necha ¥ beradi (zarar bo'lmasa)?", c * 24) for lv, c in LEVEL_INCOME.items()]
Q += [
    _near("Don hududi bir sutkada necha ¥ beradi?", DON_INCOME * 24),
    _near("bitta zararsiz ko'cha bir sutkada nechta oziq beradi?", FOOD_INCOME * 24),
    _near("bitta ko'cha beradigan oziq qo'riqdagi nechta talabaga yetadi?", FOOD_INCOME * 24 // UNITS["talaba"]["food"]),
    _near("bitta ko'cha beradigan oziq qo'riqdagi nechta kaltakchiga yetadi?", FOOD_INCOME * 24 // UNITS["kaltakchi"]["food"]),
    _near("ko'chani 1-darajadan 5-darajagacha ko'tarish jami necha ¥?", sum(UPGRADE_COST.values())),
    _near("to'siqni noldan 3-darajagacha qurish jami necha ¥?", sum(BARRICADE[i]["cost"] for i in (1, 2, 3))),
    _near("to'siqni noldan 5-darajagacha qurish jami necha ¥?", sum(BARRICADE[i]["cost"] for i in range(1, 6))),
    _near("mashg'ulotning bitta turini 5-darajagacha ko'tarish jami necha ¥?", sum(TRAIN_COST.values())),
    _near("5 ta yaradorni darrov davolash jami necha ¥?", HEAL_COST * 5),
    _near("4 ta yigitni qamoqdan garovga chiqarish jami necha ¥?", BAIL_PRICE * 4),
    _near("kasalxonadagi 4-palata necha ¥ turadi?", BED_PRICE_BASE + BED_PRICE_STEP),
    _near("kasalxonadagi 5-palata necha ¥ turadi?", BED_PRICE_BASE + 2 * BED_PRICE_STEP),
    _near("har yangi palata oldingisidan necha ¥ qimmatroq?", BED_PRICE_STEP),
    _near(f"{FOOD_LOT * 5} ta oziqni sotsangiz necha ¥ olasiz?", FOOD_SELL_PRICE * 5),
    _near(f"{FOOD_LOT * 5} ta oziqni bozordan olish necha ¥ turadi?", FOOD_BUY_PRICE * 5),
    _near("arenadagi hamma kunlik janglarda yutsangiz, jami necha ¥ olasiz?", ARENA_DAILY * ARENA_WIN[0]),
    _near("arenadagi hamma kunlik janglarda yutqazsangiz ham jami necha ¥ olasiz?", ARENA_DAILY * ARENA_LOSE[0]),
    _near("tungi poygada 1-o'rin olsangiz, qatnashish puli chiqib ketgach necha ¥ foyda qoladi?", RACE_PRIZES[0] - RACE_FEE),
    _near("⚡️ kuch 0 dan to'lguncha necha daqiqa ketadi?", ENERGY_MAX * ENERGY_MIN),
    _near("kunlik sovg'ani 7 kun ketma-ket olsangiz, jami necha ¥ yig'iladi?", sum(y for y, _ in LOGIN_GIFTS)),
    _near("1-toifa ko'chani qo'riqlayotgan mahalliy to'da yengilsa, jami necha ¥ o'lja chiqadi?", sum(TIERS[1]["npc"].values()) * NPC_LOOT),
    _near("2-toifa ko'chani qo'riqlayotgan mahalliy to'da yengilsa, jami necha ¥ o'lja chiqadi?", sum(TIERS[2]["npc"].values()) * NPC_LOOT),
    _near("Oltin packdagi yigitlar jami nechta?", sum(VIP_PACKS["oltin"]["units"].values())),
    _near("bitta sardor bir kunda «Kuryerlik»dan ko'pi bilan necha ¥ topadi?", MISSIONS["kuryer"]["yuan"][1] * MISSION_DAILY),
]
Q += [_n(f"1000 ¥ kreditni {d} kunga olsangiz, necha ¥ qaytarasiz?", round(1000 * (1 + r)), 1010, 1050, 1120, 1250, 1400) for d, r in LOANS.items()]
Q += [_n(f"1000 ¥ omonat {d} kundan keyin necha ¥ bo'ladi?", round(1000 * (1 + r)), 1010, 1030, 1080, 1150, 1200) for d, r in DEPOSITS.items()]
Q += [_near(f"{lv}-darajali sardorga bank ko'pi bilan necha ¥ kredit beradi?", min(LOAN_MAX, (lv - 1) * LOAN_PER_LEVEL)) for lv in (6, 11, 16)]
Q += [_near(f"{lv}-darajaga chiqqanda necha ¥ mukofot beriladi?", min(LEVEL_REWARD_MAX, LEVEL_REWARD * lv)) for lv in (4, 7, 10, 15)]
Q += [_near(f"{lv}-darajaga chiqish uchun jami nechta obro' kerak?", xp_for(lv)) for lv in (2, 3, 5, 10)]
Q += [_n(f"mashg'ulotning {lv}-darajasi jami necha foiz qo'shadi?", v, *TRAIN_BONUS.values(), unit="%") for lv, v in TRAIN_BONUS.items() if 0 < lv < 5]

# ------------------------------------------------------------------ ishlar, sovg'a va mukofotlar
Q += [_n(f"«{_t(m)}» ishidan yigitlar nechta oziq olib qaytadi?", m["food"], *(x["food"] for x in MISSIONS.values())) for m in MISSIONS.values() if m["food"]]
Q += [_n(f"kunlik sovg'aning {i}-kunida nechta oziq beriladi?", f, *(x for _, x in LOGIN_GIFTS)) for i, (_, f) in enumerate(LOGIN_GIFTS, 1)]
_ASK = {"collect": "necha marta daromad yig'ish", "earn": "hududlardan necha ¥ yig'ish", "mission": "nechta ishni yakunlash", "recruit": "necha kishi yollash",
        "guard": "qo'riqqa necha kishi yuborish", "build": "necha marta qurish yoki ta'mirlash", "train": "mashg'ulotni necha daraja ko'tarish", "attack": "necha marta hujumga chiqish",
        "battle_win": "nechta jangda yutish", "capture": "nechta ko'cha egallash", "defend": "nechta hujumni qaytarish", "arena_win": "arenada necha marta yutish",
        "border": "necha marta bosqinga qarshi chiqish", "kill": "nechta dushmanni safdan chiqarish", "street": "necha marta tungi ko'chaga chiqish", "race_win": "poygada necha marta 1-o'rin olish",
        "spy": "necha marta josus yuborish", "spy_caught": "nechta begona josusni ushlash", "festival": "nechta festivalda bo'lish", "quiz": "quizda nechta to'g'ri javob berish",
        "quest": "nechta kunlik vazifa bajarish", "invite": "nechta do'st taklif qilish"}
for _k, (_title, _goals) in CAREER.items():
    if _k in _ASK:
        _name = _t({"title": _title.split(" — ")[0]})
        Q += [_n(f"«{_name}» yutug'ining oxirgi bosqichi uchun {_ASK[_k]} kerak?", _goals[3], *_goals[:3], _goals[3] * 2)]
Q += [_n(f"umrbod yutuqning {i}-bosqichi necha ¥ beradi?", r[0], *(x[0] for x in CAREER_REWARDS), 2000) for i, r in enumerate(CAREER_REWARDS, 1)]
_WEEK = {"collect10": "daromad necha marta yig'iladi", "mission12": "nechta ish yakunlanadi", "quest20": "nechta kunlik vazifa bajariladi", "awin10": "arenada necha marta yutiladi",
         "guard30": "qo'riqqa necha kishi yuboriladi", "attack3": "necha marta hujumga chiqiladi", "bwin2": "nechta jangda yutiladi", "street80": "nechta ko'cha sarguzashti bo'ladi",
         "race12": "nechta tungi poygada qatnashiladi", "spy4": "necha marta razvedka qilinadi", "fest10": "nechta festivalda bo'linadi", "build5": "necha marta quriladi yoki ta'mirlanadi"}
Q += [_n(f"haftalik vazifani bajarish uchun {a}?", WEEKLY[k][1], *{1, 2, 4, 6, 10, 15, 20, 30, 50, 80, 100}) for k, a in _WEEK.items()]
Q += [
    _n("kunlik sandiqdan nechta oziq chiqadi?", CHEST[1], 50, 100, 200, 300),
    _n("kunlik oltin sandiqdan nechta oziq chiqadi?", CHEST2[1], 100, 150, 350, 500),
    _n("oltin sandiq nechta kunlik vazifadan keyin ochiladi?", sum(DAILY_PICK), 5, 6, 10, 12),
    _n("urush kuni nechta qo'shimcha urush vazifasi beriladi?", len(DAILY_WAR), 1, 3, 4, 5),
    _n("har kuni nechta qiyin vazifa beriladi?", DAILY_PICK[0], 1, 3, 4, 5),
    _n("yangi daraja mukofoti ko'pi bilan necha ¥ bo'ladi?", LEVEL_REWARD_MAX, 100, 200, 500, 1000),
    _n("umrbod yutuq necha bosqichli?", len(CAREER_REWARDS), 2, 3, 5, 10),
    _n("bitta festivalga borgan nechta obro' oladi?", FEST_XP, 5, 20, 30, 50),
    _n("arenada g'alaba nechta obro' beradi?", ARENA_WIN[1], 5, 10, 25, 40),
    _n(f"taklif qilingan do'st {REF_LEVEL}-darajaga chiqsa, sizga puldan tashqari nechta oziq beriladi?", REF_REWARD[1], 50, 100, 300, 500),
]

# ------------------------------------------------------------------ jang, bosqin, bezorilar, politsiya
Q += [
    _n("safining necha foizi yiqilgan tomon qochadi?", round((1 - BATTLE_BREAK) * 100), 25, 50, 60, 90, unit="%"),
    _n("jangda omad ko'pi bilan necha foizga o'ynaydi?", round(BATTLE_LUCK * 100), 5, 10, 20, 50, unit="%"),
    _n("kaltakchi to'siqni oddiy yigitdan necha barobar tez buzadi?", f"{SIEGE_BONUS['kaltakchi']:g}", 2, 3, 1.2, 5),
    _n("hujumchilar to'siqni necha urinishda buzishi kerak?", SIEGE_ROUNDS, 1, 2, 5, 7),
    _n("to'siq hujumchilarning ko'pi bilan necha foizini safdan chiqaradi?", round(SIEGE_DOWN_MAX * 100), 10, 20, 50, 70, unit="%"),
    _n("ko'chaning har darajasi himoyachilar zarbasiga necha foiz qo'shadi?", round(DEFENSE_BONUS_PER_LEVEL * 100), 1, 10, 15, 25, unit="%"),
    _n("bosqin o'ljasining necha foizi yuborilgan kuchga qarab bo'linadi?", 80, 50, 60, 90, 100, unit="%"),
    _n("bosqin o'ljasining necha foizi hammaga teng bo'linadi?", 20, 5, 10, 40, 50, unit="%"),
    _n("bosqin yutqazilsa, yordam bermaganlarning ko'chasi odatda necha foiz zararlanadi?", INV_DAMAGE[1], 10, 20, 60, 80, unit="%"),
    _n("bosqin yutqazilsa, yordam berganlarning ko'chasi odatda necha foiz zararlanadi?", INV_DAMAGE[0], 5, 10, 40, 60, unit="%"),
    _n("uyda berkingan yigitlar bosqinchilarga qarshi kuchining necha foizi bilan urishadi?", round(INV_SURPRISE * 100), 10, 25, 75, 100, unit="%"),
    _n("chegaraga odam yuborgan to'daning uyiga necha barobar kam dushman boradi?", f"{1 / INV_HELPED:g}", 3, 4, 5, 10),
    _n("bosqin paytida chegaraga har to'dadan nechta personaj borishi mumkin?", 1, 2, 3, 4, 5),
    _n("chegara sahifasida eng ko'p kuch yuborgan nechta to'da ko'rinadi?", 10, 3, 5, 20, 50),
    _n("bosqinga keladigan shahar Donlari nechta?", len(INVADERS), 4, 5, 10, 12),
    _n("quvilgan bezorilarning kichik guruhida ko'pi bilan necha kishi bo'ladi?", RAID_SMALL[1], 3, 8, 10, 15),
    _n("quvilgan bezorilarning katta guruhida ko'pi bilan necha kishi bo'ladi?", RAID_BIG[1], 5, 8, 20, 30),
    _n("bezorilar bitta to'daga kuniga ko'pi bilan necha marta boradi?", RAID_PER_DAY, 1, 3, 5, 10),
    _n("bezorilarni yenggan sardor qo'shimcha nechta obro' oladi?", RAID_XP, 5, 10, 50, 100),
    _n("bezorilar o'zini quvgan to'daga necha foiz ehtimol bilan qaytadi?", round(RAID_REVENGE * 100), 10, 25, 75, 100, unit="%"),
    _n("bezorilar kuniga soat nechadan yura boshlaydi?", f"{RAID_HOURS[0]}:00", "6:00", "8:00", "12:00", "15:00"),
    _n("bezorilar kechqurun soat nechada to'xtaydi?", f"{RAID_HOURS[1]}:00", "18:00", "20:00", "23:00", "00:00"),
    _n("mayda bezorilar qo'riqchilarni yengsa, yordam yuborishga necha daqiqa bor?", ROAM_HELP_MIN, 2, 5, 30, 60),
    _n("bezorilar necha kundan beri kirmagan to'daga tegmaydi?", RAID_ACTIVE_DAYS, 1, 7, 10, 14),
    _n("politsiya kelsa, qochish tugmasini bosgan yigit necha foiz ehtimol bilan ushlanadi?", round(POLICE_CATCH_FLED * 100), 1, 25, 50, 75, unit="%"),
    _n("politsiyadan qochmagan yigit necha foiz ehtimol bilan ushlanadi?", round(POLICE_CATCH * 100), 10, 25, 75, 100, unit="%"),
    _n("oddiy josus (o'z odamingiz) omadi taxminan necha foiz?", SPIES["own"]["ok"], 20, 40, 80, 95, unit="%"),
    _n("ushlangan o'z odamingiz necha foiz ehtimol bilan halok bo'ladi?", round(SPY_DEATH * 100), 10, 30, 90, 100, unit="%"),
    _n("oziq tugasa, ortiqcha odamlarning necha foizi har kuni to'dadan ketadi?", round(STARVE_LEAVE * 100), 1, 5, 25, 50, unit="%"),
    _n("hamma och qolsa ham kamida nechta yigit to'dada qoladi?", STARVE_KEEP, 1, 4, 5, 20),
    _n("uydagi yigit qo'riqdagiga nisbatan necha foiz ovqat yeydi?", round(HOME_FOOD * 100), 10, 50, 75, 100, unit="%"),
]

# ------------------------------------------------------------------ hudud, bozor, Don, mavsum, bank, packlar
Q += [
    _n("bozorda ko'cha narxi qiymatining ko'pi bilan necha barobari bo'ladi?", MARKET_MAX_RATIO, 2, 3, 10, 20),
    _n("bozordan sotib olingan ko'cha necha soat himoyada turadi?", MARKET_SHIELD_H, 2, 6, 12, 48),
    _n("bir sardor bozordan kuniga nechta ko'cha sotib ola oladi?", MARKET_PER_DAY, 2, 3, 5, 10),
    _n("ko'chasiz qolgan sardorga necha soatdan keyin yangi ko'cha beriladi?", COMEBACK_WAIT_H, 1, 6, 12, 48),
    _n("ko'chasiz sardor «Ishga borish»dan bir martada kamida necha ¥ oladi?", WORK_MIN, 5, 10, 25, 50),
    _n("ko'chasiz sardor «Ishga borish»dan bir martada ko'pi bilan necha ¥ oladi?", WORK_MAX, 20, 50, 100, 200),
    _n("Haqiqiy Don bo'lish uchun taxtni kamida necha sutka boy bermaslik kerak?", REAL_DON_DAYS, 1, 3, 10, 30),
    _n("mavsum ochkosini hisoblashda to'da kuchi nechaga bo'linadi?", SEASON_POWER_DIV, 2, 3, 10, 100),
    _n("mavsum tugagach, eng yaxshi nechta to'da e'lon qilinadi?", 10, 3, 5, 20, 50),
    _n("undiruvda bank mulkni asl narxining necha foizida oladi?", round(LOAN_SEIZE_RATE * 100), 10, 25, 75, 100, unit="%"),
    _n("mulki undirilgan qarzdorda nechta yigit qoladi?", START_MEMBERS, 0, 1, 2, 10),
    _n("kredit limiti har darajada necha ¥ ga oshadi?", LOAN_PER_LEVEL, 50, 100, 300, 500),
    _n("«Josuslar ustasi» packi nechta maxsus josus beradi?", VIP_PACKS["josus"]["spies"], 5, 10, 20, 50),
    _n("«Personaj pack» nechta premium personaj beradi?", VIP_PACKS["qahramon"]["heroes"], 2, 3, 5, 10),
    _n("Oltin pack nechta 1-toifa ko'cha beradi?", VIP_PACKS["oltin"]["streets"], 2, 3, 5, 10),
    _n("VIP o'yinchi har kuni nechta oziq sovg'a oladi?", VIP_DAILY_FOOD, 50, 100, 400, 500),
    _n("profil rasmi packda necha kun turadi?", VIP_PACKS["kumush"]["media_days"], 3, 7, 14, 60),
    _n("bepul personaj ko'rsatkichining narxi: daraja raqami × necha ¥?", HERO_COST, 50, 100, 500, 1000),
    _n("premium personaj ko'rsatkichining narxi: daraja raqami × necha ¥?", HERO_COST_PRO, 200, 500, 2000, 5000),
    _n("rare personaj ko'rsatkichining narxi: daraja raqami × necha ¥?", HERO_COST_RARE, 200, 500, 1000, 5000),
    _n("to'yib ovqatlangan personajning qorni necha soatda butunlay bo'shaydi?", 24, 6, 12, 48, 72),
    _n("nechta personaj bepul olinadiganlar orasida?", sum(not h["pro"] for h in HEROES.values()), 2, 3, 6, 10),
    _n("premium personajlar nechta?", sum(h["pro"] for h in HEROES.values()), 4, 6, 8, 14),
    _n("rare personajlar (o'yinchilar uchun) nechta?", sum(h["rare"] for h in HEROES.values()), 1, 3, 4, 5),
    _n("jang uchun nechta turdagi yigit bor?", len(UNITS), 2, 3, 5, 6),
    _n("mototsiklning necha turi bor?", len(BIKES), 2, 4, 5, 6),
    _n("yigitlarni ishga yuborish uchun nechta ish turi bor?", len(MISSIONS), 5, 8, 15, 20),
    _n("to'siq ko'pi bilan nechanchi darajagacha quriladi?", len(BARRICADE), 3, 5, 10, 12),
    _n("mashg'ulot necha darajagacha boradi?", len(TRAIN_COST), 3, 7, 10, 15),
    _n("personajning jami nechta ko'rsatkichi bor?", len(HERO_STATS), 3, 4, 5, 8),
    _n("jami nechta artefakt bor?", len(ARTIFACTS), 3, 6, 12, 15),
]
_BIKES = {"start": "nechta eski mototsikl", "bronza": "nechta ko'cha mototsikli", "kumush": "nechta ko'cha mototsikli", "oltin": "nechta kuchli mototsikl"}
Q += [_n(f"«{_t(VIP_PACKS[k])}» ichida {a} bor?", sum(VIP_PACKS[k]["bikes"].values()), 1, 2, 3, 4, 5, 8) for k, a in _BIKES.items()]
Q += [_n(f"«{_t(VIP_PACKS[k])}» ichida nechta oziq bor?", VIP_PACKS[k]["food"], *(p["food"] for p in VIP_PACKS.values() if p["food"])) for k in ("start", "bronza", "kumush", "oltin", "vip30")]
Q += [_w(f"daromadga ×{x['mult']} ko'paytma qaysi toifaniki?", x["name"], _col(TIERS, "name")) for x in TIERS.values()]
Q += [_w(f"{x['emoji']} belgisi qaysi toifani bildiradi?", x["name"], _col(TIERS, "name")) for x in TIERS.values()]

# ------------------------------------------------------------------ personaj va ish belgilari
_FACES = HEROES | {k: INV_HEROES[k] for k in INV_TRIO + tuple(k for c in INV_CREWS.values() for k in c["keys"])}
Q += [_w(f"{h['emoji']} belgisi qaysi personajniki?", h["name"], _col(_FACES, "name")) for h in _FACES.values()]
Q += [_w(f"{m['title'].split(' ')[0]} belgisi qaysi ishniki?", _t(m), [_t(x) for x in MISSIONS.values()]) for m in MISSIONS.values()]

# ------------------------------------------------------------------ xarita: mashhur ko'chalar qaysi tumanda
_WARDS = {n: w for w, n in STREETS}
_MANY = [n for _, n in STREETS + FAMOUS]
Q += [_w(f"{n} ko'chasi Tokioning qaysi tumanida?", _WARDS[n], [w for w, _ in STREETS[:300]]) for n in (
    "Shimokitazawa", "Sangenjaya", "Koenji", "Asagaya", "Ogikubo", "Takadanobaba", "Kagurazaka", "Waseda", "Nakameguro", "Jiyugaoka", "Ryogoku", "Kinshicho", "Kameido",
    "Kanda", "Jimbocho", "Kichijoji", "Inokashira", "Sugamo", "Akabane", "Shibamata", "Koiwa", "Kamata", "Haneda", "Gotanda", "Osaki", "Akasaka", "Toranomon", "Hiroo",
    "Dogenzaka", "Tsukishima", "Harumi", "Ariake", "Toyocho", "Yushima", "Nezu", "Kitasenju", "Futako-Tamagawa", "Den-en-chofu", "Hikarigaoka", "Takao") if _MANY.count(n) == 1]

# ------------------------------------------------------------------ tungi ko'cha sarguzashtlari
Q += _yn("""
tungi ko'chada bekatdagi qizga yordam bersangiz, kim rahmat aytadi? | Qizning akasi | Politsiya boshlig'i | Bekat qorovuli | Taksi haydovchisi
tungi ko'chada ramenxona egasi bir o'tirishda necha kosa yeyishni taklif qiladi? | 5 kosa | 2 kosa | 10 kosa | 20 kosa
ramenxonadagi bellashuvda yutqazsangiz, nechanchi kosada taslim bo'lasiz? | To'rtinchi | Birinchi | Ikkinchi | O'ninchi
tungi ko'chada garajdan nima topib olasiz? | Tashlandiq mototsikl | Oltin sandiq | Yo'qolgan it | Eski gitara
garajdagi tashlandiq mototsiklning egasi kim bo'lib chiqadi? | Keksa usta | Politsiyachi | Kino yulduzi | Maktab direktori
xiyobondagi chol sizga qaysi o'yinni taklif qiladi? | Uchta stakan | Shaxmat | Domino | Tanga tashlash
yo'qolgan itning manzili qayerda yozilgan bo'ladi? | Bo'ynida | Qulog'ida | Devorda | Qog'oz xatda
yo'qolgan itni boqib olsangiz, u nima qiladi? | To'dangiz bilan yuradi | Qo'riqchi bo'lib yollanadi | Kinoga tushadi | Bankni qo'riqlaydi
yer osti zalidagi notanish jangchiga yutqazsangiz, u kim ekan? | Sobiq bokschi | Politsiyachi | Sirk polvoni | Raqib sardor
«savol berma» deb berilgan qutining ichida nima bor ekan? | Eski vazalar | Bomba | Oltin quyma | Kitoblar
metroda cho'ntakkesar kimning hamyonini o'g'irlaydi? | Bir kampirning | Talabaning | Politsiyachining | Sayyohning
karaoke bar egasi mijoz olib kelganga nima va'da qiladi? | Foiz | Mototsikl | Bepul uy | Ko'cha
mahalla bolalari sizdan nimani o'rgatishni so'raydi? | Himoyalanishni | Raqsga tushishni | Ovqat pishirishni | Rasm chizishni
tungi ko'chadagi yuk mashinasi nega yo'lni to'sib qo'ygan? | G'ildiragi teshilgan | Benzini tugagan | Haydovchisi uxlagan | Yo'l yopiq
eski kitob ichidan chiqqan xaritada qaysi joy ko'rsatilgan? | Ko'prik osti | Tog' cho'qqisi | Metro bekati | Maktab hovlisi
xaritadagi joyni qazisangiz, omad kelsa nima topiladi? | Eski tangalar | Olmos uzuk | Qadimgi qilich | Televizor
raqib mahalla bolalari sizni qaysi o'yinga chaqiradi? | Basketbol | Futbol | Tennis | Voleybol
tashlandiq kasalxonadagi yorug'lik ortida nima bor ekan? | O'g'irlangan mol ombori | Haqiqiy arvoh | Yashirin arena | Politsiya bo'limi
baliq bozorida tunchani necha daqiqada kesish kerak? | 3 daqiqada | 1 daqiqada | 10 daqiqada | 30 daqiqada
baliq bozoridagi tinchroq ish qaysi? | Muz tashish | Baliq ovlash | Pul sanash | Qayiq haydash
kinochilar ko'chada qaysi sahnaga odam qidiradi? | Ko'cha jangiga | To'y marosimiga | Futbol o'yiniga | Raqs kechasiga
keksa ustoz sizga nimani o'rgatmoqchi bo'ladi? | Sirli zarbani | Choy damlashni | Baliq tutishni | She'r yozishni
hujjat so'ragan ofitser omad kelsa kim bo'lib chiqadi? | Eski sinfdoshingiz | Amakingiz | Raqib sardor | Kino aktyori
gul do'koni egasi sizdan nechta guldasta yetkazishni so'raydi? | 20 ta | 5 ta | 50 ta | 100 ta
o'yin avtomatlari zalidagi rekord necha ochko? | 9 990 | 1 000 | 5 555 | 100 000
ko'prikda yig'lab o'tirgan odam kim? | Raqib to'da a'zosi | Yo'qolgan bola | Eski qo'shningiz | Taksi haydovchisi
bog'dagi qariyalar qaysi o'yinni o'ynayapti? | Shogi | Domino | Karta | Tennis
bog'dagi qariyalarning maslahati qanday tugaydi: «Podshohni emas, ...»? | yo'lni qo'riqla | otni ol | pulni sana | uyni sot
yerdan topilgan telefonni do'konga topshirsangiz, sotuvchi nima deydi? | «Halol yigit ekansan» | «Bu mening telefonim» | «Chekini ko'rsat» | «Kech qolding»
kichik do'kondan tutun chiqsa, ehtiyotkor yo'l qaysi? | Odam chaqirish | Suratga olish | O'tib ketish | Eshikni yopish
tungi poygada eng ishonchli, lekin sekin yurish qaysi? | 🐢 Ehtiyotkor | 🏍 Me'yorida | 🔥 To'liq gaz | 🚲 Velosipedda
tungi poygada «to'liq gaz»ning xavfi nimada? | Sirpanib ketish mumkin | Politsiya keladi | Benzin tugaydi | Yigit halok bo'ladi
tungi ko'chaga har chiqish nima sarflaydi? | 1 ta ⚡️ kuch | 1 ta mototsikl | 100 oziq | 1 ta josus
""")

# ------------------------------------------------------------------ tugmalar: qaysi narsa qayerda
Q += _yn("""
🥊 Arena yangi rejimda qaysi bo'limda turadi? | 💰 Pul topish | 🏪 Savdo | 🏆 Reyting | 👤 Profil
🏦 Bank yangi rejimda qaysi bo'limda turadi? | 🏪 Savdo | 💰 Pul topish | ⚔️ Urush | 🏆 Reyting
🕵️ Razvedka yangi rejimda qaysi bo'limda turadi? | ⚔️ Urush | 🏪 Savdo | 💰 Pul topish | ⚙️ Yana
🏋️ Mashg'ulotni qaysi bo'limdan topasiz? | ⚔️ Urush | 🏪 Savdo | 🏆 Reyting | 💎 VIP do'kon
🦸 Personajlar yangi rejimda qaysi bo'limda turadi? | ⚔️ Urush | 💰 Pul topish | 🏪 Savdo | ⚙️ Yana
🎁 Kunlik sovg'a yangi rejimda qaysi bo'limda turadi? | 💰 Pul topish | 🏪 Savdo | ⚔️ Urush | 👤 Profil
💼 Ishlar yangi rejimda qaysi bo'limda turadi? | 💰 Pul topish | 👥 To'dam | 🏪 Savdo | ⚔️ Urush
mototsikl qaysi joydan sotib olinadi? | 🛒 Do'kon | 🏦 Bank | 🥊 Arena | 🏘 Hudud bozori
🎩 Don taxti sahifasi yangi rejimda qaysi bo'limda? | ⚔️ Urush | 🏪 Savdo | 👤 Profil | 💰 Pul topish
keyingi urush vaqti qaysi sahifada yoziladi? | ⚔️ Urush | 🏦 Bank | 🛒 Do'kon | 👤 Profil
bosqin boshlansa, bosh menyuda qaysi tugma paydo bo'ladi? | 🚨 BOSQIN! | 🎁 Sovg'a | 🏮 Festival | 🔨 Ishga borish
hamma ko'chasini yo'qotgan sardorning bosh menyusida qaysi tugma chiqadi? | 🔨 Ishga borish | 🚨 BOSQIN! | 🎩 Don taxti | 💳 Kredit
do'st taklif qilish havolasi qaysi bo'limda? | ⚙️ Yana | ⚔️ Urush | 🏪 Savdo | 🏆 Reyting
qo'llanmani ochadigan buyruq qaysi? | /help | /top | /status | /stop
bosh menyuni ochadigan buyruq qaysi? | /menu | /war | /home | /game
promokodni qo'lda kiritish buyrug'i qaysi? | /promo | /code | /gift | /bonus
«⚖️ Teng taqsimlash» tugmasi nima qiladi? | Qo'riqchilarni ko'chalarga bo'ladi | Pulni do'stlarga bo'ladi | Oziqni sotadi | O'ljani teng bo'ladi
«🔁 Yana jo'natish» tugmasi qachon keladi? | Yigitlar ishdan qaytganda | Urush tugaganda | Quiz tugaganda | Personaj yiqilganda
""")

# ------------------------------------------------------------------ qoidalar
Q += _yn(f"""
kuch reytingida qaysi yigitlar sanaladi? | Faqat uyda turganlar | Hammasi | Faqat qo'riqdagilar | Faqat kasalxonadagilar
boylik reytingidan nima ayiriladi? | Bankdan qarz | Safedagi pul | Oziq | Mototsikllar narxi
haftalik reyting qaysi kuni yangilanadi? | Dushanba | Chorshanba | Juma | Yakshanba
haftalik reyting nimaga qarab tuziladi? | Yig'ilgan obro'ga | Pul miqdoriga | Odam soniga | Mototsikllar soniga
kunlik vazifalar soat nechada yangilanadi? | 00:00 | 06:00 | 12:00 | 18:00
quizda ballar teng bo'lsa, kim yutadi? | Tezroq javob bergan | Darajasi baland | Puli ko'p | Birinchi yozilgan
quiz mukofoti kimga beriladi? | Botda ro'yxatdan o'tganlarga | Guruhdagi hammaga | Faqat VIPlarga | Faqat adminlarga
Boshlang'ich packni necha marta olsa bo'ladi? | 1 marta | 2 marta | 5 marta | Cheksiz
pack uchun to'lov qanday tasdiqlanadi? | Admin chekni tekshiradi | O'zi darrov tasdiqlanadi | Don ruxsat beradi | Guruh ovoz beradi
bank omboriga qo'yilgan oziqqa nima bo'ladi? | Hech kim yemaydi | Ikki barobar oshadi | Har kuni kamayadi | Bozorga chiqadi
reytingda ko'rinmasligi uchun pulni qayerga qo'yish kerak? | 🔐 Safega | 🥊 Arenaga | 🚧 Chegaraga | 🏥 Kasalxonaga
Tokio Doni taxti qanday almashadi? | Jangda | Sotuvda | Quizda | Ovoz berishda
bosqinchi Don Shibuyani egallab olsa, taxtni kim oladi? | Chorrahani ozod qilgan sardor | Eng boy sardor | Quiz g'olibi | Eng yangi o'yinchi
Don hududi {MAX_TERRITORIES} ta hudud chegarasiga kiradimi? | Ha, kiradi | Yo'q, alohida | Faqat VIPda | Faqat urushda
g'olibning hududi to'lib bo'lgan bo'lsa, jangda nima oladi? | Faqat o'ljani | Ko'chani ham, o'ljani ham | Hech narsa | Raqib personajini
egasiz ko'chada mahalliy to'da bo'lmasa va hech kim kelmasa nima bo'ladi? | Jangsiz sizniki bo'ladi | Yo'qolib qoladi | Politsiya oladi | Donga o'tadi
himoya yonguncha yo'lga chiqqan hujumchilar nima qiladi? | Himoya tugagach jang qiladi | Uyiga qaytadi | Qamoqqa tushadi | Yo'lda adashadi
bir ko'chada bir vaqtda bir nechta to'da urishsa, kim kimga qarshi? | Hamma hammaga | Ikkita jamoa | Faqat Donga | Faqat egasiga
qo'riqchisi ham, to'sig'i ham yo'q ko'chaga hujum bo'lsa nima bo'ladi? | Jangsiz qo'ldan ketadi | Politsiya himoya qiladi | Hujum bekor bo'ladi | Ko'cha yopiladi
dushman yo'lda bo'lsa, nima qilib bo'lmaydi? | To'siq qurib bo'lmaydi | Qo'riqchi yuborib bo'lmaydi | Bankka kirib bo'lmaydi | Sovg'a olib bo'lmaydi
chegarada yiqilgan yigitlarga nima bo'ladi? | Halok bo'ladi | Palataga yotadi | Uyiga qaytadi | Qamoqqa tushadi
chegaraga odam yuborish uchun mototsikl kerakmi? | Yo'q, shart emas | Ha, har biriga | Faqat kuchlisi | Faqat bittasi
bosqindagi chegara jangiga qo'riqdagi yigitni yuborsa bo'ladimi? | Ha, keyin postiga qaytadi | Yo'q, bo'lmaydi | Faqat Don yubora oladi | Faqat 1 ta
palata yetmasa, yaradorlar bilan nima bo'ladi? | O'ladi yoki to'dadan ketadi | Uyda davolanadi | Navbat kutadi | Arenaga chiqadi
personaj hujumga nechtadan boradi? | Har hujumga bittadan | Hammasi birga | Ikkitadan | Umuman bormaydi
arenada personaj qatnashadimi? | Yo'q | Ha, bittasi | Ha, hammasi | Faqat rare
personajning 🔥 skilli qachon o'chadi? | Personaj yiqilsa | Oziq tugasa | 1 daqiqada | Hech qachon
personajning 💨 tezligi nimaga yordam beradi? | Zarbadan qochishga | Ko'proq pul topishga | Tezroq davolanishga | Uzoqroq yashashga
personajning 🧠 IQ si nimaga yordam beradi? | Kam kuch bilan yutish yo'lini topishga | Quizda yutishga | Arzon narxda sotib olishga | Tezroq yetib borishga
personajning 📣 yetakchiligi nimani oshiradi? | Yigitlarga beradigan buffni | O'z jonini | Daromadni | Oziqni
📿 tumor artefakti nimani oshiradi? | Yigitlarga buffni | Mototsikl tezligini | Ko'cha darajasini | Palatalar sonini
🗡 qurol artefakti nimani oshiradi? | Personajning zarbasini | Personajning jonini | To'siq mustahkamligini | Ko'cha daromadini
personaj packidan bir xil personaj ikki marta chiqadimi? | Ha, o'rniga yuan beriladi | Yo'q, hech qachon | Faqat Mikey | Faqat Draken
maxsus josusning oddiy josusdan yana bir afzalligi nima? | Kim yuborgani bilinmaydi | Bepul | Hech qachon ushlanmaydi | Ko'chani egallaydi
oddiy josusingiz ushlansa, raqib nimani biladi? | To'dangiz nomini | Parolingizni | Pulingizni | Personajingizni
mahalliy to'dani ko'chadan quvsangiz, ertasi kuni nima bo'ladi? | Guruh bo'lib qaytib keladi | Sizga qo'shiladi | Politsiyaga ketadi | Hech narsa
bezorilar bosqinida yutqazsangiz, ko'cha nima bo'ladi? | O'zingizda qoladi | Bezorilarga o'tadi | Donga o'tadi | Yonib ketadi
katta bezorilar guruhining boshlig'i kim? | Kaltakchi | Talaba | Mopedchi | Politsiyachi
ishga yuborilganda qaysi yigitlar birinchi ketadi? | Eng arzonlari | Eng kuchlilari | Yaradorlar | Qo'riqdagilar
ishi omadsiz chiqqan yigitlar nima oladi? | Haqning bir qismini | Hech narsa | Ikki barobar haq | Jarima
eng uzoq davom etadigan ish qaysi? | Tungi smena | Kuryerlik | Port yuklari | Mehmonxona
uxlashdan oldin yuborish uchun eng qulay ish qaysi? | Tungi smena | Kuryerlik | Baliq bozori | Ramenxonada yordam
eng ko'p yigit talab qiladigan ish qaysi? | Port yuklari | Tungi smena | Yuk karvoni | Kuryerlik
eng ko'p obro' beradigan ish qaysi? | Tungi smena | Port yuklari | Yuk karvoni | Kinoda kaskadyorlik
ko'cha ko'p zarar ko'rsa, daromadi nima bo'ladi? | Kamayadi | Oshadi | O'zgarmaydi | Donga o'tadi
bozorda sotilgan ko'cha bilan nima birga o'tadi? | Darajasi va to'sig'i | Qo'riqchilari | Sotuvchining puli | Mototsikllari
bozorda sotib olingan ko'chaga darrov nima qilish kerak? | Qo'riqchi qo'yish | Josus yuborish | Politsiya chaqirish | Nomini o'zgartirish
1-toifa ko'cha yangi o'yinchiga bepul beriladimi? | Yo'q, hech qachon | Ha, har doim | Faqat dushanba | Faqat kechasi
mopedchining boshqalardan qulay tomoni nima? | Mototsikli o'zida | Ovqat yemaydi | Bepul yollanadi | O'lmaydi
nega bir xil turdagi yigitlardan iborat qo'shin xavfli? | Unga ustun tur bor | Ovqat yemaydi | Ishga bormaydi | Mototsikli yo'q
mavsum kitobi qaysi ko'rinishda keladi? | Komiks PDF | Audio kitob | Video film | Oddiy rasm
mavsum komiks-kitobi nimalar haqida? | O'yindagi haqiqiy janglar haqida | Yaponiya tarixi haqida | Oshpazlik haqida | Futbol haqida
yangi mavsumda chempionlarning nomi qayerda qoladi? | Chempionlar tarixida | Hech qayerda | Do'konda | Bezorilar ro'yxatida
Tokio Doni {DON_DECREE_H} soatda bir marta nima chiqara oladi? | Farmon | Pul | Mototsikl | Personaj
Tokio Doni bo'lgan sardor necha hudud egasi bo'la oladi? | Boshqalar kabi {MAX_TERRITORIES} ta | Cheksiz | 10 ta | Faqat 1 ta
guruhda birovning xabariga javob qilib /status yozsangiz nima chiqadi? | O'sha odamning profili | O'zingizning profilingiz | Reyting | Qo'llanma
guruhdagi /status da nima ko'rsatilmaydi? | Odamlar soni va kuch | To'da nomi | Daraja | Ism
bir kishining bir nechta akkaunti orasidagi savdoni bot nima qiladi? | Adminga bildiradi | Mukofotlaydi | E'tiborsiz qoldiradi | Donga sotadi
festival tugmasini qayerdan bossa bo'ladi? | Kanal va bosh menyudan | Faqat bankdan | Faqat arenadan | Faqat kasalxonadan
guruhdagi /top kuch buyrug'i nimani ko'rsatadi? | Kuch bo'yicha reytingni | O'z kuchingizni | Personajlarni | Elektr narxini
""")
