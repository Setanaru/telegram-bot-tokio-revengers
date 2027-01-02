"""📖 Qo'llanma: mavzular tugma bilan tanlanadi. Hamma raqam data.py dan olinadi — sozlama o'zgarsa, matn ham o'zgaradi."""
from . import game, girls, heroes
from .config import ATTACK_TRAVEL_MINUTES
from .data import *  # noqa: F401,F403
from .handlers.street import SCENES
from .progress import xp_for
from .ui import BACK, grid

money = game.money
ACTIVE_H = 10           # «faol kun»: ishlar bo'yicha hisob shuncha soatga qilinadi
pct = lambda x: f"{round(x * 100)}%"
mid = lambda r: (r[0] + r[1]) / 2


def dur(minutes) -> str:
    h, m = divmod(minutes, 60)
    return " ".join(([f"{h} soat"] if h else []) + ([f"{m} daqiqa"] if m else []))


# ------------------------------------------------------------------ hisoblar
KEEP = MISSION_SUCCESS + (1 - MISSION_SUCCESS) * 0.4      # omadsiz ishda haqning 40% i beriladi


def job_runs(m) -> int:
    return min(MISSION_DAILY, ACTIVE_H * 60 // m["min"])


def job_day(m) -> int:
    """Shu ishni kunlik chegarasigacha qilsa, o'rtacha necha ¥."""
    return round(job_runs(m) * mid(m["yuan"]) * KEEP)


def jobs_day(level) -> int:
    """Hamma joyni ACTIVE_H soat eng foydali ishlar bilan to'ldirsa, o'rtacha necha ¥ (har ish kuniga MISSION_DAILY marta)."""
    best = sorted((m for m in MISSIONS.values() if m["level"] <= level), key=lambda m: -mid(m["yuan"]) / m["min"])
    left, total = {m["title"]: MISSION_DAILY for m in best}, 0
    for _ in range([n for lv, n in MISSION_SLOTS if level >= lv][-1]):
        t = ACTIVE_H * 60
        for m in best:
            k = min(left[m["title"]], t // m["min"])
            left[m["title"]] -= k
            t -= k * m["min"]
            total += k * mid(m["yuan"]) * KEEP
    return round(total)


def street_avg(pick) -> float:
    """Bitta sarguzashtdan o'rtacha sof ¥ (pick: 0 — tavakkal tugma, 1 — ehtiyotkor)."""
    return sum(o[pick][1] / 100 * o[pick][2][0] - (1 - o[pick][1] / 100) * o[pick][4] for _, o in SCENES) / len(SCENES)


def quests_day() -> int:
    """8 ta kunlik vazifa va ikkala sandiq — o'rtacha ¥."""
    avg = lambda box: sum(t[3] for t in box.values()) / len(box)
    return round(sum(n * avg(b) for n, b in zip(DAILY_PICK, (DAILY_HARD, DAILY_MID, DAILY_EASY))) + CHEST[0] + CHEST2[0])


def land_day(level, tier=3) -> int:
    return round(LEVEL_INCOME[level] * TIERS[tier]["mult"] * 24)


def jobs_text() -> str:
    out = []
    for k in MISSION_ORDER:
        m = MISSIONS[k]
        out.append(f"{m['title']} — {m['level']}-darajadan\n    👥 {m['n']} kishi, ⏱ {dur(m['min'])} → {m['yuan'][0]}–{m['yuan'][1]} ¥"
                   + (f", {m['food']} 🍙" if m["food"] else "") + f", {m['xp']} ✨\n    📅 kuniga {job_runs(m)} marta ≈ <b>{money(job_day(m))}</b>")
    return "\n".join(out)


def slots_text() -> str:
    return "\n".join(f"• {lvl}-daraja: {n} ta ish → kuniga ≈ <b>{money(jobs_day(lvl))}</b>" for lvl, n in MISSION_SLOTS)


def pack_text() -> str:
    out = []
    for p in VIP_PACKS.values():
        has = ([money(p["yuan"])] if p["yuan"] else []) + ([f"{game.num(p['food'])} 🍙"] if p["food"] else []) \
            + ([f"{p['streets']} ta 💎 1-toifa hudud"] if p.get("streets") else []) + ([f"🛡 {p['shield_h']} soat himoya"] if p.get("shield_h") else []) \
            + [f"{n} ta {UNITS[k]['name'].lower()}" for k, n in p["units"].items()] + [f"{n} ta {BIKES[k]['name'].lower()}" for k, n in p["bikes"].items()] \
            + ([f"+{p['beds']} palata"] if p["beds"] else []) + ([f"{p['vip_days']} kun VIP"] if p["vip_days"] else []) \
            + ([f"{p['renames']} marta nom almashtirish"] if p["renames"] else []) \
            + ({"photo": [f"profilga rasm ({p['vip_days'] or p.get('media_days')} kun)"], "video": [f"profilga rasm va video ({p['vip_days'] or p.get('media_days')} kun)"]}.get(p["media"], [])) \
            + ([f"{p['spies']} ta maxsus josus"] if p.get("spies") else []) + ([f"{p['heroes']} ta premium personaj (random)"] if p.get("heroes") else []) + ([f"{p['girls']} ta support girl (random)"] if p.get("girls") else [])
        out.append(f"{p['title']} — {game.num(p['price'])} {PAY_CURRENCY}" + (" (1 marta)" if p.get("once") else "") + "\n    " + ", ".join(has))
    return "\n".join(out)


# ------------------------------------------------------------------ mavzular: kalit -> (tugma, matn, bo'limga o'tish tugmalari)
TOPICS = {
    "start": ("🚀 Boshlash",
        f"Siz Tokiodagi to'da sardorisiz. Boshida {START_MEMBERS} yigit, 1 ta ko'cha, {START_YUAN} ¥ va {START_FOOD} 🍙 bor. Maqsad: to'dani kuchaytirish, ko'chalarni olish va 🎩 Tokio Doni bo'lish.\n\n"
        "<b>Birinchi kun</b>\n1. 🎁 Kunlik sovg'ani oling\n2. 💼 Yigitlarni ishga jo'nating\n3. 🥊 Arenada va 🌃 tungi ko'chada pul ishlang\n4. 📋 Tayyor vazifalar mukofotini oling\n"
        f"5. 💴 Daromadni {INCOME_CAP_HOURS} soatda kamida bir marta yig'ing\n6. 👥 Yangi yigit yollang, ko'changizga 🛡 qo'riqchi qo'ying\n\n"
        "<b>Tugmalar qayerda</b>\n⚔️ Urush — hujum, hududlar, razvedka, mashg'ulot, personajlar, Don taxti\n💰 Pul topish — daromad, vazifalar, sovg'a, ishlar, arena, tungi ko'cha\n"
        "🏪 Savdo — do'kon, hudud bozori, bank\n🏆 Reyting — reytinglar va mavsum\n🗂 Hamma tugma bosh menyuning o'zida tursin desangiz: ⚙️ Yana → Eski rejim\n\n"
        f"🐣 <b>Himoya</b>: birinchi {NEWBIE_SHIELD_H} soat sizga hech kim hujum qila olmaydi. O'zingiz birovga hujum qilsangiz, himoya tugaydi.\n\n"
        f"🏚 Hamma ko'changizni yo'qotsangiz ham o'yin tugamaydi: bosh menyuda «🔨 Ishga borish» chiqadi (soatiga {WORK_MIN}–{WORK_MAX} ¥), {COMEBACK_WAIT_H} soatdan keyin esa yangi ko'cha beriladi "
        f"({COMEBACK_COOLDOWN_H} soatda bir marta).",
        [("🎁 Sovg'a", "gift"), ("📋 Vazifalar", "quests")]),
    "money": ("💰 Kuniga qancha topsa bo'ladi",
        "Pul topish yo'llari va kunlik o'rtacha hisob:\n\n"
        f"🗺 <b>Ko'cha</b> (bittasi, 3-toifa): 1-daraja ≈ {land_day(1)} ¥, {MAX_LEVEL}-daraja ≈ {land_day(MAX_LEVEL)} ¥\n"
        f"💼 <b>Ishlar</b> ({ACTIVE_H} soat ishlatsa): 1-darajada ≈ {jobs_day(1)} ¥, {MISSION_SLOTS[-1][0]}-darajada ≈ {money(jobs_day(MISSION_SLOTS[-1][0]))}\n"
        f"📋 <b>Vazifalar</b>: {sum(DAILY_PICK)} tasi va 2 ta sandiq ≈ {quests_day()} ¥\n"
        f"🥊 <b>Arena</b>: {ARENA_DAILY} jang, {ARENA_DAILY * ARENA_LOSE[0]}–{ARENA_DAILY * ARENA_WIN[0]} ¥\n"
        f"🌃 <b>Tungi ko'cha</b>: har chiqish o'rtacha ≈ {max(street_avg(0), street_avg(1)):.0f} ¥\n"
        f"🏁 <b>Poyga</b>: 1-o'rin {RACE_PRIZES[0]} ¥ (qatnashish {RACE_FEE} ¥), kuniga {RACE_DAILY} ta\n"
        f"🏮 <b>Festival</b>: {len(FESTIVALS)} marta, har biri {FEST_YUAN[0]}–{FEST_YUAN[1]} ¥\n"
        f"🎁 <b>Kunlik sovg'a</b>: {LOGIN_GIFTS[0][0]}–{LOGIN_GIFTS[-1][0]} ¥\n"
        f"🍙 <b>Ortiqcha oziq</b>: {FOOD_LOT} tasi {FOOD_SELL_PRICE} ¥\n⚔️ <b>Urush</b>: raqib ko'chasida yig'ilib turgan pul va oziq g'olibniki\n\n"
        "Hisob o'rtacha: omad, daraja va qancha o'ynashingizga qarab o'zgaradi.",
        [("💼 Ishlar", "miss"), ("💴 Daromad", "income")]),
    "work": ("💼 Ishlar",
        "Uydagi yigitlarni ishga yuborasiz, vaqt o'tgach pul, oziq va obro' bilan qaytadi. Ishdagilar qo'riqqa va jangga chiqolmaydi.\n\n"
        + jobs_text() + f"\n\n<b>Bir vaqtda nechta ish va kuniga qancha</b> ({ACTIVE_H} soat ishlatsa, eng foydalilarini tanlab)\n" + slots_text()
        + f"\n\n• 📅 Har bir ishga kuniga {MISSION_DAILY} marta borish mumkin, 00:00 da yangilanadi. Tugasa, boshqa ishni tanlang.\n• Omad {pct(MISSION_SUCCESS)}. Omadsiz bo'lsa haqning 40% i beriladi, odam yo'qolmaydi.\n• Eng arzon yigitlar birinchi ketadi, kuchlilar jangga qoladi.\n"
        "• 🌙 Tungi smenani uxlashdan oldin yuboring.\n• Qaytgach «🔁 Yana jo'natish» tugmasi keladi.",
        [("💼 Ishlar", "miss")]),
    "casino": ("🎰 Kazino",
        f"Bosh menyu → 🎰 Kazino. Kuniga {CASINO_DAILY} marta, har safar {CASINO_STAKES[0]}–{CASINO_STAKES[-1]} ¥ tikish mumkin, 00:00 da yangilanadi.\n\n"
        "<b>O'yinlar</b> (yutuq ×5 gacha)\n🎰 Uch belgi, 🎡 Ruletka, 🪙 Tanga, 🎲 Ikki zar, 🚀 Raketa, 💣 Mina, 🏍 Tungi poyga, ♠️ Katta karta\n\n"
        "🕹 <b>Demo</b>: xohlagancha o'ynang, pul ketmaydi va yutuq berilmaydi\n\n"
        "🏆 <b>Top</b>: kim nechta o'ynagani, qancha tikkani va yutgani ilovaning o'zida turadi (demo hisoblanmaydi)\n\n"
        "<b>Yuan tikish</b>\n1. Ilovada «💴 Yuan tikish»ni yoqing, o'yin, tanlov va pulni tanlang\n2. «Tikish»ni, keyin chatda START ni bosing: pul yechiladi\n3. «🎮 O'yinni ochish» natijani ko'rsatadi, yutuq o'zi hisobingizga tushadi\n\n"
        "• 🎲 Natija tasodifiy, uni bot chiqaradi: ilovani yopib yoki qayta ochib o'zgartirib bo'lmaydi.\n• 💎 Packdan kelgan yuan tikilmaydi.\n"
        "• ⚠️ Tikilgan pulning o'rtacha 96% i qaytadi, ya'ni uzoq o'ynagan odam yutqazadi. Faqat yo'qotishga tayyor pulingizni tiking.",
        [("🎰 Kazino", "cz")]),
    "land": ("🗺 Hududlar va daromad",
        f"Ko'cha har soat pul va {FOOD_INCOME} 🍙 oziq beradi. Bir sardorda ko'pi bilan {MAX_TERRITORIES} ta bo'ladi (Don hududi ham kiradi).\n\n"
        "<b>Daraja</b> (3-toifa, soatiga / kuniga)\n" + "\n".join(f"⭐{lv}: {LEVEL_INCOME[lv]} ¥ / {land_day(lv)} ¥" + (f" — ko'tarish {UPGRADE_COST[lv]} ¥" if lv in UPGRADE_COST else "") for lv in LEVEL_INCOME)
        + "\n\n<b>Toifa</b> (daromad ko'paytmasi)\n" + "\n".join(f"{x['emoji']} {x['name']} — {x['about']}, ×{x['mult']}" for x in TIERS.values())
        + f"\nYangi to'daga 2–4-toifa beriladi, 💎 1-toifa faqat jangda yoki bozorda olinadi.\n\n"
        f"• 💴 Daromad {INCOME_CAP_HOURS} soatgacha to'planadi (VIP'da {VIP_CAP_HOURS}), keyin to'xtaydi. Vaqtida yig'ing.\n"
        f"• 🔧 Jangdan keyin ko'cha zararlanadi va kam pul beradi. Ta'mirlash: 1% uchun {REPAIR_COST_PER_PCT} ¥ × daraja.\n"
        f"• Har daraja himoyachilarga +{pct(DEFENSE_BONUS_PER_LEVEL)} zarba beradi.\n• 🏳 Keraksiz ko'chadan voz kechish mumkin.",
        [("🗺 Hududlarim", "terr"), ("💴 Daromad", "income")]),
    "hero": ("🦸 Personajlar",
        "Personaj hujumni yoki ko'cha himoyasini boshqaradi: yigitlarni kuchaytiradi va o'zi ham jang qiladi.\n\n"
        f"<b>Olish</b>\n• 🎲 Birinchisi bepul: 4 tadan bittasi random chiqadi\n• 🎴 Personaj packi {sum(x['pro'] for x in HEROES.values())} ta premium personajdan birini ochadi. Sizda bori yana tushsa, o'rniga {game.num(HERO_TWIN_YUAN)} ¥ beriladi\n• 🌟 Mikey va Draken juda kam tushadi: har biri {HERO_RARE_PCT}%\n• ⚜️ Legendar Takemichi: {HERO_LEGEND_PCT}%\n\n<b>Buff</b> (boshida va eng yuqorida)\n• Bepul: 2–6%, premium: 5–15%, faqat o'z turiga\n• 🌟 Rare: 10–20%, hamma turga teng\n• ⚜️ Legendar: 15–25%, hamma turga teng\n• 📣 Yetakchilik va 📿 tumor buffni oshiradi\n\n"
        f"<b>🔥 Yashirin skill</b>\n• Faqat premium personajlarda, {HERO_SKILL_LEVEL}-darajada ochiladi. Rare'niki kuchliroq\n"
        "• Jang qizigach yonadi: butun safi qattiqroq uradi va kamroq zarar ko'radi, personajning o'zi esa ultimativ zarbalar beradi\n• Personaj yiqilsa, skilli o'chadi. 🚨 Bosqinchi personajlarda ham skill bor\n\n"
        "<b>Ishlatish</b>\n• ⚔️ Hujum yuborayotganda yetakchini tanlaysiz, har hujumga bittadan\n• 🛡 Himoyaga qo'ysangiz, chaqirmaguningizcha ko'chada turadi, har ko'chaga bittadan\n"
        "• ⚜️ Takemichi o'zi kuchsiz, lekin chegaraga kirmaydi: hujumga ham, himoyaga ham, bosqinga ham boshqa personaj yoniga qo'shimcha boradi\n• Bir nechta bo'lsa, birini hujumga, birini himoyaga qo'yish mumkin\n\n"
        f"<b>Kuchaytirish</b>\n• {', '.join(HERO_STATS.values())}: har biri {HERO_STAT_MAX} darajagacha. Narxi {HERO_COST} ¥ × daraja (premium {game.num(HERO_COST_PRO)} ¥, 🌟 rare va ⚜️ legendar {game.num(HERO_COST_RARE)} ¥)\n"
        "• 💍 Artefakt: qurol, kiyim va tumor\n\n"
        f"<b>Ko'rsatkichlari</b>\n• Har personajniki har xil: biri tez, biri chidamli, biri aqlli\n• 💨 Tezlik: zarbadan qochadi\n• 🧠 IQ: safingiz kuchsizroq bo'lsa ham yutish yo'lini topishi mumkin (ko'pi bilan {HERO_IQ_MAX}%). Buning uchun kuchingiz raqibnikining kamida {pct(HERO_IQ_REACH)} bo'lsin va IQ raqib personajinikidan baland bo'lsin\n\n"
        f"<b>Qorni</b>\n• 0% dan 100% gacha to'ydirish {HERO_FOOD} 🍙, yarmi bo'sh bo'lsa yarmicha. To'la qorin 24 soatda 0% ga tushadi\n• Qorni {HERO_MIN_FOOD}% dan kam bo'lsa, hujumga ham, himoyaga ham chiqolmaydi\n• 🤕 Jangda yiqilsa, {HERO_REST_H} soat dam oladi" + (f"\n• {heroes.danger()}. Yarasi mavsum oxirigacha tuzalmaydi, nechtaligi personaj sahifasida ko'rinadi" if heroes.danger() else "") + "\n\n"
        "Arenada personaj qatnashmaydi. 🚨 Bosqinda chegaraga har to'dadan bitta personaj (va Takemichi) borishi mumkin. ♻️ Yangi mavsumda hamma personaj va artefaktlar o'chadi, premiumlar ham.",
        [("🦸 Personajlar", "hx")]),
    "girl": ("🎀 Support girl",
        "Support girl'lar jang qilmaydi, butun to'dangizga yordam beradi.\n\n<b>Kim nima qiladi</b>\n" + "\n".join(f"• {x['emoji']} {x['name']}: " + (f"hamma hududlaringiz {girls.pct(k, 1)}–{x['pct']}% ko'proq yuan va oziq beradi" if x["kind"] == "income" else f"butun to'da {girls.pct(k, 1)}–{x['pct']}% kam oziq yeydi" if x["kind"] == "food" else f"to'da xarajatlarini {girls.pct(k, 1)}–{x['pct']}% kamaytiradi") for k, x in GIRLS.items())
        + f"\n\n<b>Olish</b>\n• {VIP_PACKS['support']['title']} — {game.num(VIP_PACKS['support']['price'])} {PAY_CURRENCY}: bittasi random chiqadi. Kuchlisi kamroq tushadi, ehtimoli bo'limda yozilgan\n• Sizda bori yana tushsa, o'rniga {game.num(GIRL_TWIN_YUAN)} ¥ beriladi\n\n"
        f"<b>Ishlatish</b>\n• Hech narsa qilish shart emas: qiz ochilishi bilan butun to'daga ishlaydi, hududga qo'yilmaydi\n• Yangi qiz 1-darajada keladi. Kartasidagi tugma bilan {GIRL_MAX}-darajagacha yuanga oshirasiz, har darajada foizi ko'payadi. Narxi: eng yuqori foizi × {GIRL_UP} ¥ × daraja raqami\n• Bir xil yordam beradiganlarining foizi qo'shiladi\n• {GIRL_SAVES}\n\n♻️ Yangi mavsumda o'chadi.",
        [("🎀 Support girl", "sg")]),
    "market": ("🏪 Hudud bozori",
        "Ko'chani boshqa sardorga sotish yoki undan sotib olish mumkin.\n\n<b>Sotish</b>\n1. 🗺 Hududlar → ko'chani tanlang → 🏷 Sotuvga qo'yish\n"
        f"2. Narxni o'zingiz qo'yasiz: {money(MARKET_MIN)} dan ko'cha qiymatining {MARKET_MAX_RATIO} barobarigacha\n3. Kimdir olguncha turadi, pul darrov hisobingizga tushadi\n\n"
        f"<b>Sotib olish</b>\n• Kim birinchi bossa, o'shaniki. Hududingiz {MAX_TERRITORIES} tadan kam bo'lishi kerak.\n• Ko'cha darajasi va to'sig'i bilan o'tadi, sotuvchining qo'riqchilari ketadi. Darrov o'zingiznikini qo'ying!\n• 🕊 Sotib olingan ko'chaning o'ziga {MARKET_SHIELD_H} soat hech kim hujum qila olmaydi. Boshqa ko'chalaringizga bu himoya o'tmaydi.\n\n"
        f"• Bir sardor kuniga {MARKET_PER_DAY} ta ko'cha sotadi va {MARKET_PER_DAY} ta sotib oladi, 00:00 da yangilanadi.\n"
        "• Bir odamning bir necha akkaunti orasidagi savdolarni bot adminga bildiradi.\n"
        "• Oxirgi ko'cha va Don hududi sotilmaydi.\n• Bankdan qarzi bor odam ko'chani qiymatidan qimmat ololmaydi va arzon sotolmaydi.",
        [("🏪 Bozor", "mk:0"), ("🗺 Hududlarim", "terr")]),
    "gang": ("👥 To'da va jangchilar",
        "Odam soniga chegara yo'q, faqat hammani boqish kerak.\n\n" + "\n".join(
            f"{u['emoji']} <b>{u['name']}</b> — {u['price']}–{u['price_hi']} ¥, 💪 kuchi <b>{game.unit_power(k)}</b>\n    ⚔️ {u['atk']}  ❤️ {u['hp']}  🛡 {u['def']}  💨 {u['agi']}  🍙 {u['food']}/kun\n    {UNITS[BEATS[k]]['emoji']} {UNITS[BEATS[k]]['name']}dan ustun" for k, u in UNITS.items())
        + f"\n\nUstun tur +{pct(ADV_MULT - 1)} zarba beradi: 🎒 → 🏏 → 🛵 → 👊 → 🎒. Aralash qo'shin xavfsizroq.\n💪 Kuch zarba, jon, himoya va chaqqonlikdan hisoblanadi, kuch reytingida faqat uyda turgan odamlar va 🦸 personajlar sanaladi.\n\n"
        "<b>Mototsikllar</b> (hujumga faqat mototsikli borlar chiqadi, 🛵 Mopedchiniki o'zida)\n"
        + "\n".join(f"🏍 {b['name']} — {b['price']} ¥" + (f", +{pct(b['bonus'] - 1)} zarba" if b["bonus"] > 1 else "") for b in BIKES.values())
        + "\n\n<b>🏋️ Mashg'ulot</b> — butun to'dani doimiy kuchaytiradi\n" + "\n".join(f"{n} — {w} +{max(TRAIN_BONUS.values())}% gacha" for n, w in TRAINS.values())
        + "\nDaraja: qo'shimcha, narxi\n" + "\n".join(f"{lv}: +{TRAIN_BONUS[lv]}%, {game.num(c)} ¥" for lv, c in TRAIN_COST.items()),
        [("👥 To'dam", "gang"), ("🛒 Do'kon", "shop"), ("🏋️ Mashg'ulot", "train")]),
    "food": ("🍙 Oziq",
        f"Hamma har kuni yeydi: qo'riqdagilar to'liq, qolganlar shuning {pct(HOME_FOOD)} ini.\n\n<b>Bir kishi kuniga</b> (qo'riqda / uyda)\n"
        + "\n".join(f"{u['emoji']} {u['name']}: {u['food']} / {u['food'] * HOME_FOOD:g}" for u in UNITS.values())
        + f"\n\nBitta sog' ko'cha kuniga {FOOD_INCOME * 24} 🍙 beradi. Bu qo'riqdagi {FOOD_INCOME * 24 // UNITS['talaba']['food']} talabaga yoki {FOOD_INCOME * 24 // UNITS['kaltakchi']['food']} kaltakchiga yetadi.\n\n"
        f"<b>Oziq bozori</b> ({FOOD_LOT} tadan): sotish {FOOD_SELL_PRICE} ¥, olish {FOOD_BUY_PRICE} ¥\n\n"
        f"⚠️ <b>Oziq tugasa</b>: qo'riqchilar postni tashlaydi, {STARVE_KEEP} kishidan ortig'ining {pct(STARVE_LEAVE)} i har kuni to'dadan ketadi.\n"
        "📦 Bank omboridagi oziqni hech kim yemaydi, lekin och qolganda o'zi ham chiqmaydi, qo'lda olib qo'ying.",
        [("🍙 Oziq bozori", "food"), ("📦 Ombor", "bank")]),
    "guard": ("🛡 Himoya: qo'riqchi va to'siq",
        "Qo'riqchisi ham, to'sig'i ham yo'q ko'cha jangsiz qo'ldan ketadi.\n\n<b>🛡 Qo'riqchilar</b>\n• 🗺 Hududlar → ko'cha → 🛡 Qo'riqchilar: ➕ yuborish\n"
        f"• {GUARD_HOURS} soat turadi, keyin o'zi uyga dam olishga ketadi. Muddatini kuzating.\n• Chaqirib olish (➖): yuborilganiga {GUARD_LOCK_HOURS} soat bo'lgach mumkin. Urush paytida kutish shart emas.\n• «⚖️ Teng taqsimlash» uydagilarni hamma ko'changizga bo'lib beradi.\n\n"
        "<b>🚧 To'siq</b> — dushman avval uni buzishi kerak\n" + "\n".join(f"{lv}-daraja: {game.num(b['cost'])} ¥, {game.num(b['hp'])} HP" for lv, b in BARRICADE.items())
        + f"\n\n• {SIEGE_ROUNDS} urinishda buzolmasa, hujum qaytariladi.\n• To'siq hujumchilarning {pct(SIEGE_DOWN_MAX)} igachasini safdan chiqaradi. 🏏 Kaltakchi uni {SIEGE_BONUS['kaltakchi']:g} barobar tez buzadi.\n"
        f"• Tiklash: 1 HP uchun {BARRICADE_REPAIR_PER_HP} ¥. Dushman yo'lda bo'lsa, qurib va tiklab bo'lmaydi." + ("\n\n🤝 Ittifoqda bo'lsangiz, hujum paytida yordam so'rang." if ALLIANCE_ON else ""),
        [("🗺 Hududlarim", "terr")]),
    "war": ("⚔️ Urush",
        f"Urush belgilangan vaqtda ochiladi, keyingisi «⚔️ Urush» sahifasida yoziladi.\n⚡️ Urush o'rtasida kutilmagan burilishlar bo'ladi, hammaga bir xil ta'sir qiladi. Urushsiz kechalarda esa guruhda voqealar bo'ladi: tugma bilan yo'l tanlaysiz.\n🌩 Urushsiz kunlarda kunduzi kulfat keladi (gripp, yong'in, reyd...): vaqtida chorasini ko'rmasangiz, zarar ko'rasiz yoki ertagacha kuchsizlanasiz.\n\n<b>Vaqtlar</b>\n• 🏍 Yo'l {WAR_TRAVEL_MIN} daqiqa, shu vaqtda raqib tayyorlanib oladi\n• ⚔️ Jang {FIGHT_SEC // 60} daqiqa. Shu vaqtda yetib kelgan boshqa to'dalar ham qo'shiladi: hamma hammaga qarshi{', ittifoqdoshlar bir tomonda' if ALLIANCE_ON else ''}\n• 🕊 Jangdan keyin {CAPTURE_SHIELD_MIN} daqiqa himoya, yangi hujum boshlab bo'lmaydi\n• Himoya yonguncha yo'lga chiqqanlar qaytmaydi: himoya tugagach, ko'cha kimda bo'lsa, o'sha bilan jang qiladi\n\n<b>Hujum qilish</b>\n1. ⚔️ Urush → nishonni tanlang\n2. Kimni yuborishni belgilang (har biriga mototsikl kerak)\n3. Birdaniga ko'pi bilan {ATTACKS_MAX} ta hujum yuborasiz. Keyingisi uchun ulardan biri qaytishini kuting\n4. Jang boshlangach 🔴 jonli xabarda ikki tomon kuchi ko'rinib turadi: himoyachi vaqtida odam qo'shsa, chiziq o'zgaradi\n5. Natija jangdan keyin keladi\n\n"
        "<b>Jang qanday hisoblanadi</b>\n• ⚔️ Hujum = zarba + mashg'ulot, mototsikl, ko'cha darajasi, personaj\n• ❤️ Chidam = jon, himoya va chaqqonlik\n• 💪 Kuch shu ikkalasidan chiqadi va odam soniga ko'payadi\n"
        f"• 🎯 Ustun tur +{pct(ADV_MULT - 1)} zarba beradi: raqibda u ura oladigan tur qancha ko'p bo'lsa, foydasi shuncha katta\n• 🎲 Omad atigi ±{pct(BATTLE_LUCK)}: kuchi aniq ko'proq tomon yutadi\n\n"
        "<b>Talofat</b>\n• Teng jangda ikkala tomon ham safining 3/4 qismini yo'qotadi. 1,5 baravar kuchli tomon ≈24%, 2 baravar ≈13%, 3 baravar ≈7% yo'qotadi\n"
        f"• Safining {pct(1 - BATTLE_BREAK)} i yiqilgan tomon qochadi. G'olib ancha kuchli bo'lsa, qochganlarning bir qismini quvib yetadi\n• ☠️ Yiqilganlarning {pct(DEATH_MIN)} dan {pct(DEATH_MAX)} gachasi halok bo'ladi (raqib qancha kuchli bo'lsa, shuncha ko'p), qolgani palataga yotadi.\n• Jang ketayotganda qo'riqchini chaqirib olib bo'lmaydi, yordam yuborsa bo'ladi.\n\n"
        f"<b>G'olib oladi</b>: ko'chani, unda yig'ilib turgan pul va oziqni, 50 obro'. Hududi {MAX_TERRITORIES} ta bo'lsa, faqat o'ljani oladi.\n"
        f"<b>Himoyachi yutsa</b>: 40 obro' va ko'cha o'zida qoladi.\n\n🏙 <b>Egasiz ko'chalar</b>: 🥷 belgilisini mahalliy to'da qo'riqlaydi (har biri uchun {NPC_LOOT} ¥ o'lja), qolganida {FIGHT_SEC // 60} daqiqa ichida boshqa to'da kelmasa, jangsiz sizniki.",
        [("⚔️ Urush", "war"), ("🕵️ Razvedka", "sp:0:0")]),
    "raid": ("😡 Bezorilar bosqini",
        "Egasiz ko'chani 🥷 mahalliy to'dadan tortib olsangiz, ular butunlay ketmaydi. Ertasi kuni guruh-guruh bo'lib qaytadi va to'dalar ko'chalariga bosqin qiladi.\n\n"
        f"<b>Kimlar keladi</b>\n• Kichik guruh {RAID_SMALL[0]}–{RAID_SMALL[1]} kishi, katta guruh {RAID_BIG[0]}–{RAID_BIG[1]} kishi (boshlig'i 🏏 kaltakchi)\n"
        f"• Har kuni {RAID_HOURS[0]}:00–{RAID_HOURS[1]}:00 orasida, urush yopiq bo'lsa ham\n• {pct(RAID_REVENGE)} ehtimol bilan o'zini quvgan to'daga, aks holda tasodifiy to'daga boradi\n"
        f"• Bitta to'daga kuniga ko'pi bilan {RAID_PER_DAY} marta\n\n"
        f"<b>Nima qilish kerak</b>\n1. {ATTACK_TRAVEL_MINUTES} daqiqa oldin xabar keladi: nechta kishi va qaysi ko'chaga\n2. «🛡 Qo'riqchi yuborish»ni bosing. 🚧 To'siq ham yordam beradi\n\n"
        f"🏆 <b>Yengsangiz</b>: har bezori uchun {NPC_LOOT} ¥ ({RAID_SMALL[0] * NPC_LOOT}–{RAID_BIG[1] * NPC_LOOT} ¥) va +{RAID_XP} obro'\n"
        "😔 <b>Yengilsangiz</b>: ko'chada yig'ilib turgan pul va oziqni olib ketishadi. Ko'cha o'zingizda qoladi, lekin qo'riqchilar yaralanishi yoki o'lishi mumkin.\n\n"
        f"🐣 Yangilar himoyasidagi va {RAID_ACTIVE_DAYS} kundan beri kirmagan to'dalarga tegmaydi. Odami {RAID_BIG_NEEDS} tadan kam to'daga katta guruh bormaydi.\n\n"
        f"🥷 <b>Mayda bezorilar</b>\nKanalda «Ko'chalarda mayda bezorilar yuribdi» e'loni chiqsa, hushyor bo'ling: ular asosan kuchli to'dalar ko'chasiga boradi va talash bilan cheklanmaydi.\n"
        f"• Qo'riqchi bo'lmasa, ko'chani egallab yuradi. {ROAM_HOLD_H} soatda haydamasangiz, <b>ko'cha egasiz qoladi</b>\n"
        f"• Qo'riqchilar yengilsa, yordam yuborishga {ROAM_HELP_MIN} daqiqa bor\n• Har hujumda ko'cha zarar ko'radi\n• Oxirgi ko'chaga va Don hududiga tegilmaydi",
        [("🗺 Hududlarim", "terr")]),
    "hosp": ("🏥 Kasalxona va politsiya",
        f"<b>🏥 Palatalar</b>\n• Boshida {START_BEDS} ta, ko'pi bilan {MAX_BEDS} ta. Keyingisi {BED_PRICE_BASE} ¥ dan boshlanadi, har biri +{BED_PRICE_STEP} ¥.\n"
        f"• Yarador {HOSPITAL_HOURS} soatda o'zi tuzaladi yoki {HEAL_COST} ¥ ga darrov davolanadi.\n• Palata yetmasa, yaradorlar o'ladi yoki to'dadan ketadi. Katta urushdan oldin palata ko'paytiring!\n\n"
        f"<b>🚔 Politsiya</b>\n• Kelish ehtimoli: {pct(POLICE_BASE)} + har jangchi uchun {POLICE_PER_FIGHTER:.1%}, ko'pi bilan {pct(POLICE_MAX)}.\n"
        f"• Kelsa «🏃 QOCHISH!» tugmasi chiqadi, {POLICE_FLEE_MINUTES} daqiqada bosing: har yigit {pct(POLICE_CATCH_FLED)} ehtimol bilan ushlanadi. Bosmasangiz {pct(POLICE_CATCH)}.\n"
        f"• Ushlangan {JAIL_HOURS} soat qamoqda o'tiradi. Garov: {BAIL_PRICE} ¥/kishi.",
        [("👥 To'dam", "gang")]),
    "spy": ("🕵️ Razvedka",
        "Raqib ko'chasida nechta va qanday qo'riqchi borligini faqat josus biladi. Hujumdan oldin yuboring.\n\n"
        f"<b>{SPIES['own']['title']}</b> — {SPIES['own']['price']} ¥, omad ~{SPIES['own']['ok']}%\nUshlansa {pct(SPY_DEATH)} ehtimol bilan o'ladi, qolganida jarohat bilan qochadi. To'dangiz ham fosh bo'ladi.\n\n"
        f"<b>{SPIES['pro']['title']}</b> — {SPIES['pro']['price']} ¥, omad ~{SPIES['pro']['ok']}%\nKim yuborganini hech kim bilmaydi. «{VIP_PACKS['josus']['title']}» packi {VIP_PACKS['josus']['spies']} tasini beradi.\n\n"
        f"🛡 Himoya kuchli bo'lsa, omad {SPY_SHIFT}% gacha kamayadi.",
        [("🕵️ Razvedka", "sp:0:0")]),
    "ally": ("🤝 Ittifoq",
        f"<b>Kimlar bor</b>\n• 👑 <b>Qo'mondon</b> — ittifoqni yaratgan sardor.\n• 🎖 <b>Kapitan</b> — ittifoqqa qo'shilgan sardor, ko'pi bilan {CAPTAINS_MAX} ta. To'dasini o'zi boshqaradi.\n• 🎩 <b>Don</b> hech kimga bo'ysunmaydi: kapitan bo'lolmaydi, faqat o'z ittifoqini yaratadi. Kapitan Don bo'lsa, ittifoqdan tinch chiqadi.\n\n"
        f"<b>Yaratish</b>\n{ALLIANCE_LEVEL}-daraja va undan yuqori, {ALLIANCE_STREETS} ta hududi bor sardor {ALLIANCE_PRICE} ¥ ga yaratadi: nom beradi, rasm va shior qo'yadi. ✏️ Sozlashda ularni o'zgartirish, ittifoqni ochiq yoki yopiq qilish mumkin.\n\n"
        f"<b>Qo'shilish</b>\n• {ALLIANCE_LEVEL}-darajaga yetmaganlar 🤝 Ittifoq sahifasidagi ochiq ittifoqlardan birini tanlaydi\n• Sizni o'yinga taklif qilgan do'stingiz ittifoq yaratgan bo'lsa, istalgan darajada «🤝 Do'st ittifoqiga qo'shilish»ni bosasiz, u yopiq bo'lsa ham\n• Ittifoqdan chiqqan odam o'sha ittifoqqa {ALLIANCE_BACK_H} soatdan keyin qayta kira oladi\n\n"
        f"<b>Imkoniyatlari</b>\n• Ittifoqdoshlar bir-biriga hujum qilmaydi\n• 💴 Qo'mondon har kapitan yig'gan pul va oziqning {pct(ALLIANCE_TAX)} ini oladi\n• 📣 Butun ittifoqqa xabar yozish\n"
        f"• ⚔️ Bitta ko'chaga hujumni {FIGHT_SEC // 60} daqiqadan kam farq bilan yuborsangiz, bir tomonda urishasiz\n• 🏆 Ittifoqlar reytingi\n\n"
        f"<b>📣 Hujumda yordam</b>\n1. Ko'changizga hujum chiqsa xabar keladi. Kapitan «Qo'mondondan yordam so'rash»ni bosadi\n2. Qo'mondon buyruq beradi yoki rad etadi. O'z ko'chasi bo'lsa, kapitanlarni o'zi chaqiradi\n"
        f"3. Ittifoqdoshlar uydagi odamlarini yuboradi. Kim va qancha — o'zi hal qiladi\n4. Jang tugaguncha ulgurish kerak: yo'l {WAR_TRAVEL_MIN} daqiqa, jang {FIGHT_SEC // 60} daqiqa. Himoya jiddiy hujumni qaytarsa, yordamchi +30 obro' oladi\n"
        f"⚠️ Yordamga borganlar ham o'lishi yoki yaralanishi mumkin. Ular {GUARD_HOURS} soatgacha turadi. O'sha ko'chada jang ketmayotgan bo'lsa, istalgan payt qaytarsa bo'ladi: yordamchi o'zi 🗺 Hududlar sahifasidan chaqiradi yoki ko'cha egasi 🛡 Qo'riqchilar → «🤝 Ittifoqdoshlarni uyiga qaytarish»ni bosadi.\n\n"
        f"<b>🏴 Qamal</b>\nUrush kunlari raqib to'da kuchli ittifoqning bir nechta ko'chasiga birdan bostirib kelishi mumkin. Xabari {QAMAL_LEAD} soat oldin chiqadi: qaysi ko'chaga kimlar kelishi ko'rinadi.\n"
        f"• Har bir ittifoqdosh shu ko'chalarga buyruqsiz ham qo'riqchi yuboradi\n• Himoyasiz ko'cha {ROAM_HOLD_H} soatda egasiz qoladi\n• Saqlangan ko'cha uchun qatnashganlarga pul va {QAMAL_XP} obro', hammasi saqlansa {QAMAL_FULL} barobar\n\n"
        "<b>Chiqish</b>\n• 🤝 Tinch — qo'mondon ruxsati bilan\n• 🗡 Xiyonat — ruxsatsiz. Hammaga xabar boradi va profilda belgi qoladi\n• Qo'mondon kapitanni chiqarishi mumkin. Ittifoqni faqat qo'mondonning o'zi tarqatadi.",
        [("🤝 Ittifoq", "ally"), ("🏆 Reyting", "top:i")]),
    "night": ("🌃 Tungi ko'cha, poyga, festival",
        f"<b>🌃 Tungi ko'cha</b>\n• Har chiqish 1 ⚡️. {ENERGY_MAX} tagacha to'planadi, har {ENERGY_MIN} daqiqada 1 ta tiklanadi (0 dan to'lguncha {dur(ENERGY_MAX * ENERGY_MIN)}).\n"
        f"• Har voqeada ikki yo'l bor. Tavakkal: o'rtacha ≈ {street_avg(0):.0f} ¥, lekin zarar ham bo'ladi. Ehtiyotkor: ≈ {street_avg(1):.0f} ¥, deyarli zararsiz.\n"
        f"• To'la ⚡️ bilan {ENERGY_MAX} chiqish ≈ {ENERGY_MAX * max(street_avg(0), street_avg(1)):.0f} ¥.\n\n"
        f"<b>🏁 Tungi poyga</b>\n• Kuniga {RACE_DAILY} ta, qatnashish {RACE_FEE} ¥. Mukofot: 🥇 {RACE_PRIZES[0]}, 🥈 {RACE_PRIZES[1]}, 🥉 {RACE_PRIZES[2]} ¥.\n• 3 bosqichda tezlikni tanlaysiz: 🐢 ishonchli, 🏍 o'rtacha, 🔥 xavfli. Yaxshi mototsikl tezlik qo'shadi.\n\n"
        "<b>🏮 Festivallar</b> (har kuni, Toshkent vaqti)\n" + "\n".join(f"• {t}: {a}:00–{b}:00" for t, a, b in FESTIVALS.values())
        + f"\nHar birida {FEST_YUAN[0]}–{FEST_YUAN[1]} ¥, {FEST_FOOD[0]}–{FEST_FOOD[1]} 🍙 va {FEST_XP} ✨.",
        [("🌃 Tungi ko'cha", "street"), ("🏁 Poyga", "race")]),
    "arena": ("🥊 Arena",
        f"Urush yopiq bo'lsa ham jang bor. Eng kuchli {ARENA_SQUAD} yigitingiz reytingi yaqin raqib bilan urishadi. Hech kim o'lmaydi va yaralanmaydi.\n\n"
        f"• Kuniga {ARENA_DAILY} jang\n• G'alaba: {ARENA_WIN[0]} ¥ va {ARENA_WIN[1]} ✨\n• Mag'lubiyat: {ARENA_LOSE[0]} ¥ va {ARENA_LOSE[1]} ✨\n"
        f"• Kuniga jami {ARENA_DAILY * ARENA_LOSE[0]}–{ARENA_DAILY * ARENA_WIN[0]} ¥\n\n📈 Reyting 1000 dan boshlanadi. Kuchliroq raqibni yengsangiz, ko'proq ochko olasiz.\n"
        "💡 Kasalxona va qamoqdagilar chiqmaydi. Bir nechta kuchli yigit va 🏋️ mashg'ulot katta farq qiladi.",
        [("🥊 Arena", "arena"), ("🏆 Reyting", "top:a")]),
    "quest": ("📋 Vazifa, sovg'a, daraja",
        f"<b>📋 Kunlik vazifalar</b> — {sum(DAILY_PICK)} ta, 00:00 da yangilanadi (urush kuni yana {len(DAILY_WAR)} ta)\n• {CHEST_NEED} tasi — 🧰 sandiq: {CHEST[0]} ¥, {CHEST[1]} 🍙\n• {sum(DAILY_PICK)} tasi — 👑 oltin sandiq: {CHEST2[0]} ¥, {CHEST2[1]} 🍙\n"
        f"• Hammasini bajarsangiz kuniga ≈ {quests_day()} ¥\n\n<b>🗓 Haftalik</b> vazifalar dushanba yangilanadi, <b>🏅 umrbod yutuqlar</b> 4 bosqichli ({CAREER_REWARDS[0][0]} ¥ dan {money(CAREER_REWARDS[-1][0])} gacha).\n⚠️ Mukofotni o'zingiz olasiz: «🎁 Mukofotlarni olish».\n\n"
        "<b>🎁 Kunlik sovg'a</b> (ketma-ket kirsangiz ortadi)\n" + ", ".join(f"{i}-kun {y} ¥" for i, (y, _) in enumerate(LOGIN_GIFTS, 1))
        + f"\nBir kun qoldirsangiz, 1-kundan boshlanadi.\n\n<b>✨ Obro' va daraja</b>\nHamma ish obro' beradi. Yangi darajada {LEVEL_REWARD} ¥ × daraja (ko'pi bilan {money(LEVEL_REWARD_MAX)}) olasiz va yangi ishlar ochiladi.\n"
        + "Kerakli obro': " + ", ".join(f"{lv}-daraja {game.num(xp_for(lv))}" for lv in (2, 5, 10, 25, 40, MAX_PLAYER_LEVEL)) + f". Eng yuqori daraja — {MAX_PLAYER_LEVEL}, obro' esa undan keyin ham ko'payaveradi.\n\n"
        "<b>Unvonlar</b>: " + ", ".join(f"{lv} — {t}" for lv, t in TITLES),
        [("📋 Vazifalar", "quests"), ("🎁 Sovg'a", "gift")]),
    "bank": ("🏦 Bank va ombor",
        "🔐 <b>Safe</b> — pul reytingda ko'rinmaydi, bosqinda talanmaydi" + (", darbarlik ham olinmaydi" if TRIBUTE else "") + ".\n📦 <b>Oziq ombori</b> — undagi oziq yeyilmaydi.\n\n"
        f"📈 <b>Omonat</b> ({money(BANK_MIN)} – {money(DEPOSIT_MAX)})\n" + "\n".join(f"• {d} kun: +{r:.0%}, masalan 1 000 ¥ → {game.num(round(1000 * (1 + r)))} ¥" for d, r in DEPOSITS.items())
        + f"\nMuddatidan oldin olsangiz, foiz berilmaydi.\n\n💳 <b>Kredit</b> ({LOAN_LEVEL}-darajadan)\n• Har daraja uchun {LOAN_PER_LEVEL} ¥, ko'pi bilan {money(LOAN_MAX)}\n"
        + "\n".join(f"• {d} kun: +{r:.0%}, masalan 1 000 ¥ olsangiz {game.num(round(1000 * (1 + r)))} ¥ qaytarasiz" for d, r in LOANS.items())
        + f"\n\n🚨 <b>Qaytarmasangiz</b> bank o'zi undiradi: avval qo'l, safe va omonatdagi pul, keyin ko'cha daromadi, oziq, mototsikl, yigit va ko'chalar ({pct(LOAN_SEIZE_RATE)} narxda). "
        f"{START_MEMBERS} yigit va 1 ko'cha qoladi. Kechikkan har kunga +{LOAN_FINE:.0%} jarima, mulki olinganga {LOAN_BAN_DAYS} kun kredit yo'q.\nQarz boylik reytingidan ayiriladi.",
        [("🏦 Bank", "bank")]),
    "don": ("🎩 Tokio Doni",
        f"Don — Tokioning eng mashhur joyi, <b>{DON_STREET[1]}</b> egasi. Birinchisi eng kuchli to'da sardori bo'ladi, keyin taxt faqat jangda almashadi.\n\n"
        f"• 💴 Don hududi soatiga {DON_INCOME} ¥ (kuniga ≈ {game.num(DON_INCOME * 24)} ¥) beradi\n• 📜 {DON_DECREE_H} soatda bir marta butun shaharga farmon\n• 🗓 Mavsum hisobida +{game.num(SEASON_DON)} ochko\n"
        f"• Taxtni urush paytida istagan sardor hujum qilib oladi\n• {DON_INACTIVE_DAYS} kun kirmagan Don taxtdan tushadi\n• Don hududi {MAX_TERRITORIES} ta chegaraga kiradi: joy bo'lmasa, eng kuchsiz ko'changiz egasiz qoladi\n\n"
        f"👑 <b>Haqiqiy Don</b>\nTaxtni ketma-ket {REAL_DON_WARS} urush kunida va {REAL_DON_DAYS} sutkada bir daqiqaga ham boy bermasangiz bo'lasiz. "
        + (f"Har kuni {TRIBUTE_PEOPLE} tagacha faol odamning qo'lidagi pulidan {TRIBUTE:.0%} darbarlik keladi. 🔐 Safedagi pulga tegilmaydi." if TRIBUTE else "Bu unvon profilingizda ko'rinib turadi."),
        [("🎩 Don taxti", "don")]),
    "inv": ("🚨 Bosqin",
        "Boshqa shahar Doni Tokioga bostirib keladi (admin chaqirganda). Buni butun shahar birga qaytaradi.\n\n"
        f"1. Bosh menyuda «🚨 BOSQIN!» tugmasi chiqadi\n2. Chegaraga uydagi yoki ko'cha qo'riqlayotgan odamlarni yuboring, mototsikl shart emas. Qo'riqchi jangdan keyin postiga qaytadi. Ularga bitta 🦸 personaj ham qo'shsangiz bo'ladi. Dushman Doni yoniga pulga yollangan uchlikni oladi (o'yinchilar ularni yollay olmaydi): {', '.join(INV_HEROES[k]['emoji'] + ' ' + INV_HEROES[k]['name'] for k in INV_TRIO)}. Ular qanchalik kuchli ekanini hech kim aniq bilmaydi: buni faqat jangda ko'rasiz. Don bilan kelishuvi ham har safar har xil va oldindan aytilmaydi: ba'zan faqat chegarada urishadi, ba'zan vaqti tugab jang yarmida ketadi, ba'zan esa Don bilan shaharga kirib, {DON_STREET[1]}gacha boradi. Ba'zan uchlik o'rniga shahar o'z jamoasi bilan keladi: {'; '.join(INVADERS[c['who']][0] + ' — ' + ', '.join(INV_HEROES[k]['emoji'] + ' ' + INV_HEROES[k]['name'] for k in c['keys']) for c in INV_CREWS.values())}. Ular oxirigacha urishadi\n"
        f"3. 🔒 Yuborilgan odam va personajni qaytarib bo'lmaydi, jang tugaguncha chegarada turadi. Sahifada eng ko'p kuch yuborgan 10 ta to'da ko'rinadi\n4. Dushman yetib kelgach, jang {INV_FIGHT_SEC // 60} daqiqa davom etadi va 📖 boblarga bo'lingan hikoya bo'lib jonli xabarda hammaga ko'rinadi. Birinchi {INV_OPEN_SEC // 60} daqiqada hali odam yuborsa bo'ladi, keyin chegara yopiladi va hal qiluvchi jang ketadi. Natija oxirida ma'lum bo'ladi\n\n🏆 <b>Yengsak</b>: o'ljaning 80% i yuborgan kuchga qarab, 20% i teng bo'linadi.\n"
        f"💀 <b>Yengilsak</b>: hammaning qo'lidagi pulidan odatda {pct(INV_LOOT)} ketadi, ko'chalar odatda {INV_DAMAGE[0]}% (yordam bermaganlarda {INV_DAMAGE[1]}%) zararlanadi. Har bosqin har xil: aniq foizlari bosqin sahifasida yoziladi.\n\n"
        f"Chegarani yorib o'tgan dushman ikkiga bo'linadi:\n• 🏙 <b>Ko'chalarga</b> hujum qiladi: shahar ko'chalarining odatda {pct(INV_STREETS)} iga, avval yordam bermaganlarning qo'riqchisiz ko'chalariga. Qo'riqchi yengsa, ko'cha saqlanib qoladi, bo'lmasa egasiz qoladi. Bitta ko'chasi borlarga hujum bo'lmaydi, qolganlarda ham kamida bitta ko'cha qoladi\n"
        f"• 🏠 <b>Uylarga</b> bostirib kiradi: uyda berkinganlar jangga tayyor emas, kuchining {pct(INV_SURPRISE)} i bilan urishadi va ko'p odam yo'qotadi. Chegaraga odam yuborganlarnikiga {1 / INV_HELPED:g} baravar kam dushman boradi\n"
        f"• 🎩 Bosqinchi Don <b>{DON_STREET[1]}</b>ga ham boradi va qo'riqchilari bilan urishadi. Qo'riqchilar yengsa, taxt saqlanadi. Yengilsa yoki qo'riqchi bo'lmasa, uni egallaydi va shahardagi hamma odamning odatda {pct(INV_GARRISON)} i qadar o'z qo'riqchisini qo'yadi. Tokio Doni taxtdan tushadi. Urush paytida chorrahani ozod qilgan sardor yangi Don bo'ladi, yiqilgan bosqinchilar o'rni to'lmaydi\n\n"
        "⚠️ Chegarada kasalxona yo'q: jangda yiqilgan odam halok bo'ladi va qaytmaydi. Yutganda ham odatda kamida 40% halok bo'ladi, ko'p kuch yuborgan to'da ko'proq foizini yo'qotadi. Ko'cha va uylardagi janglarda yaradorlar palataga yotadi. 🔐 Safedagi pul talanmaydi.",
        [("🚧 Chegara", "inv"), ("🏦 Bank", "bank")]),
    "top": ("🏆 Reyting va mavsum",
        "<b>🏆 Reytinglar</b>: 💪 kuch (faqat uyda turgan odamlar va 🦸 personajlar), 🎖 daraja, 💴 boylik (qarz ayiriladi), ✨ hafta, 🥊 arena" + (", 🤝 ittifoq" if ALLIANCE_ON else "") + ".\n\n"
        f"<b>✨ Hafta mukofoti</b> — dushanba 00:00, eng ko'p obro' yig'gan {len(WEEK_PRIZES)} to'da:\n🥇 {game.num(WEEK_PRIZES[0])} ¥, 🥈 {WEEK_PRIZES[1]} ¥, 🥉 {WEEK_PRIZES[2]} ¥, 4–{len(WEEK_PRIZES)}-o'rin {WEEK_PRIZES[3]} ¥\n\n"
        f"<b>🗓 Mavsum ochkosi</b> = obro' + kuch/{SEASON_POWER_DIV} + har ko'cha {SEASON_TERR} + Don {game.num(SEASON_DON)}\nMavsum tugashiga qancha qolgani 🗓 Mavsum bo'limida ko'rinadi. Tugaganda top 10 o'zi aniqlanadi: Tokio Doni 1-o'rin, qolganlar ochko bo'yicha. Don bo'lmasa, hamma o'rin ochko bo'yicha. 1–2–3-o'rin {', '.join(map(str, SEASON_VIP_DAYS))} kun VIP oladi va nomi chempionlar tarixida qoladi. Janglar 📖 komiks-kitobga yozib boriladi: mavsum oxirida PDF hammaga keladi. Yangi mavsumda hamma noldan boshlaydi.",
        [("🏆 Reyting", "top"), ("🗓 Mavsum", "season")]),
    "vip": ("💎 VIP va packlar",
        "To'lov kartaga qilinadi: 💎 VIP do'kon → pack → pulni o'tkazing → chek rasmini yuboring. Admin tasdiqlagach, pack o'zi keladi.\n\n" + pack_text()
        + f"\n\nBoshlang'ich packdan boshqasini xohlagancha qayta olsa bo'ladi. Muddati tugamagan packni qayta olsangiz, faqat mukofotlari beriladi, muddat uzaytirilmaydi. 1-toifa hudud uchun joyingiz bo'lmasa, u 🗺 Hududlar sahifasida kutib turadi. Pack himoyasi birovga yoki egasiz ko'chaga hujum qilsangiz yechiladi, Don hududini saqlamaydi.\n\n<b>👑 VIP obuna imkoniyatlari</b>\n• Ko'chalardan +{pct(VIP_INCOME_BONUS)} pul va oziq\n• Daromad {VIP_CAP_HOURS} soatgacha to'planadi (oddiy: {INCOME_CAP_HOURS})\n"
        f"• Har kuni {VIP_DAILY_YUAN} ¥ va {VIP_DAILY_FOOD} 🍙\n• ✨ Premium emojilar, 🎖 unvon, 🎭 belgi\n• 🗣 Sardor shiori: /status da turadi, jangda yutsangiz, to'dangiz uni hayqiradi\n• ✏️ Nomni {RENAME_VIP_HOURS} soatda bir marta bepul almashtirish",
        [("💎 VIP do'kon", "vip")]),
    "prof": ("👤 Profil va guruh",
        "<b>👤 Profil</b>\n• 🖼 Rasm yoki video: 🥈 Kumush pack — rasm, 🥇 Oltin va 👑 VIP obuna — rasm va video "
        f"({MEDIA_VIDEO_SEC} soniyagacha)\n• 📖 Komiks: yuborgan rasmingiz mavsum komiksida sardoringizning yuzi bo'ladi. Bepul, istagan payt almashtirasiz\n• 🎖 Unvon, 🎭 belgi va 🗣 shior — VIP obunada\n• ✏️ Ism yoki to'da nomini almashtirish: {RENAME_PRICE} ¥, packlarda bepul almashtirish bor\n\n"
        "<b>💬 Guruhda</b>\n• /status — profilingiz. Birovning xabariga javob qilib yozsangiz, uning profili chiqadi. Guruhda odamlaringiz, hududlaringiz, mashg'ulotingiz, mototsikl va kuchingiz ko'rinmaydi\n• /top — reyting. Masalan: <code>/top daraja</code>, <code>/top boylik</code>, <code>/top kuch</code>\n\n"
        "<b>🤖 Botda</b>\n• /menu — bosh menyu\n• /help — shu qo'llanma\n• /promo KOD — promokod\n\n🔔 Mayda xabarlarni ⚙️ Yana bo'limida o'chirish mumkin. Hujum xabari doim keladi.",
        [("👤 Profil", "profile"), ("⚙️ Yana", "more")]),
    "bonus": ("🎟 Do'st, promokod, quiz",
        f"<b>📨 Do'st taklif qilish</b>\n• ⚙️ Yana → 📨 orqali havolangizni oling\n• Do'stingiz darrov +{REF_WELCOME} ¥ oladi\n• U {REF_LEVEL}-darajaga chiqsa, sizga {REF_REWARD[0]} ¥ va {REF_REWARD[1]} 🍙, do'stlar soniga cheklov yo'q\n\n"
        "<b>🎟 Promokod</b>\nKanalda e'lon qilinadi. Tugmasini bosing yoki ⚙️ Yana → 🎟 Promokodga yozing. Soni cheklangan!\n\n"
        f"<b>🧠 Quiz</b>\nAdmin guruhda boshlaydi, har savolga {QUIZ_SEC} soniya. Javoblar tartibi har kimda boshqacha. Quiz tugaguncha guruhda yozilgan xabarlar o'chiriladi. Mavzusi va mukofoti quiz boshida e'lon qilinadi, odatda:\n🥇 {QUIZ_PRIZES[0]} ¥, 🥈 {QUIZ_PRIZES[1]} ¥, 🥉 {QUIZ_PRIZES[2]} ¥, 4–{len(QUIZ_PRIZES)}-o'rin {QUIZ_PRIZES[-1]} ¥ dan\nBall teng bo'lsa, tezroq javob bergan yutadi. Mukofot faqat botda ro'yxatdan o'tganlarga beriladi.",
        [("📨 Taklif qilish", "ref"), ("🎟 Promokod", "promo")]),
}
if not ALLIANCE_ON:
    del TOPICS["ally"]


# mavzuning tugmadagi qisqa nomi: uchtasi yonma-yon sig'adi
BTN = {"start": "🚀 Boshlash", "money": "💰 Kunlik pul", "casino": "🎰 Kazino", "land": "🗺 Hududlar", "market": "🏪 Bozor", "gang": "👥 To'da", "guard": "🛡 Himoya", "raid": "😡 Bezorilar",
       "hosp": "🏥 Kasalxona", "night": "🌃 Tunda", "quest": "📋 Vazifalar", "bank": "🏦 Bank", "don": "🎩 Tokio Doni", "top": "🏆 Reyting", "vip": "💎 VIP", "prof": "👤 Profil", "bonus": "🎟 Bonuslar"}


def index():
    return ("📖 <b>QO'LLANMA</b>\n\nQaysi mavzu kerak? Tugmani bosing: qoidalar, imkoniyatlar va aniq raqamlar chiqadi.\n\n"
            "🐣 Yangi bo'lsangiz, «🚀 Boshlash»dan boshlang."), grid([(BTN.get(k, t[0]), f"help:{k}") for k, t in TOPICS.items()]) + [[BACK]]


def view(key):
    """(matn, tugmalar). Eski xabarlardagi «help:3» kabi tugmalar mavzular ro'yxatini ochadi."""
    if key not in TOPICS:
        return index()
    title, text, links = TOPICS[key]
    return f"<b>{title}</b>\n\n{text}", grid(links) + [[("📖 Mavzular", "help:0"), BACK]]
