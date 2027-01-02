"""🎛 Qoidalar va qiyinlik: data.py dagi tanlangan sonlarni bosh admin botning o'zidan o'zgartiradi (settings.rules).

Faqat asl qiymatdan farqi saqlanadi, shuning uchun data.py keyin o'zgarsa ham, tegilmagan qoidalar yangisiga o'tadi. Yangi qiymat hamma modulga darrov yoziladi,
qo'llanma va quiz savollari birinchi ochilishida qayta tuziladi (fresh). Qiyinlik — bitta foiz (HARD), xohlasa har bir xavfga alohida foiz qo'yiladi."""
import copy
import importlib
import json
import sys
from typing import Callable, NamedTuple

from . import data, db

DAY = 86400


class Rule(NamedTuple):
    group: str
    name: str
    unit: str               # ekranda sondan keyin yoziladi
    steps: tuple            # tugmalardagi kichik va katta qadam
    lo: int
    hi: int
    base: int               # asl qiymati, ekrandagi birlikda
    do: Callable            # do(qiymatlar, son): data nomlarining yangi qiymatini yozadi
    note: str = ""
    land: bool = False      # ko'chalarda yig'ilib turgan daromad avval eski stavkada hisoblab qo'yiladi
    see: Callable = None    # foizning hozirgi natijasini ko'rsatadigan satr


GROUPS = {"hard": "🔥 Qiyinlik", "eco": "💴 Daromad va narx", "lim": "⏳ Kunlik limitlar", "war": "⚔️ Jang va himoya", "ally": "🤝 Ittifoq", "pack": "💎 Packlar", "help": "👮 Yordamchilar"}
PACKS = {f"k_{k}": p["btn"] for k, p in data.VIP_PACKS.items()}         # «💎 Packlar» ichidagi sahifalar: har pack narxi va tarkibi
LEVELS = {70: "🟢 Oson", 100: "🟡 Oddiy", 130: "🟠 Qiyin", 160: "🔴 Juda qiyin", 200: "☠️ Dahshat"}
HARD = 130                  # ittifoqlar qaytgach oddiydan bir pog'ona qiyin: endi yolg'iz emas, birga himoyalanadi


def num(name, k=1):
    """Oddiy son. k — ekrandagi 1 birlik qancha (foizlar uchun 0.01)."""
    def do(vals, v):
        vals[name] = v if k == 1 else round(v * k, 4)
    return round(getattr(data, name) / k), do


def item(name, i):
    """Qatorning (tuple) bitta soni."""
    def do(vals, v):
        vals[name] = (*vals[name][:i], v, *vals[name][i + 1:])
    return getattr(data, name)[i], do


def pct(*names, fix=None):
    """Foiz: 100 — asl holati. Lug'at, qator va sonlarning hammasini shuncha barobar qiladi. fix(ichki kalit, son) — qaysi ichki sonlarga tegishli."""
    def scale(x, v, key=""):
        if isinstance(x, dict):
            return {k: scale(y, v, k) for k, y in x.items()}
        if isinstance(x, tuple):
            return tuple(scale(y, v, key) for y in x)
        if isinstance(x, bool) or not isinstance(x, (int, float)) or fix and not fix(key):
            return x
        return max(1, round(x * v / 100)) if isinstance(x, int) else round(x * v / 100, 4)

    def do(vals, v):
        for n in names:
            vals[n] = scale(vals[n], v)
    return 100, do


def _price(key):
    def do(vals, v):
        vals["VIP_PACKS"][key]["price"] = v
    return data.VIP_PACKS[key]["price"], do


def _goods(key, f, sub=""):
    """Packdan chiqadigan bitta narsa miqdori. sub — odam turi yoki mototsikl. Yo'q (0) narsa tarkibda umuman turmaydi."""
    def do(vals, v):
        pk = vals["VIP_PACKS"][key]
        if sub:
            box, order = pk[f], data.UNITS if f == "units" else data.BIKES
            pk[f] = {k: n for k in order if (n := v if k == sub else box.get(k, 0))}
        else:
            pk[f] = v
        if f == "vip_days":
            pk["title"] = f"{pk['btn']} — {v} kun"
        if base and not v:          # izohi endi yo'q narsani va'da qilmasin
            pk["about"] = "tarkibi yangilangan"
    base = data.VIP_PACKS[key].get(f, 0)
    base = base.get(sub, 0) if sub else base
    return base, do


def _pack_rules() -> dict:
    """Har packning narxi va ichidagi har bir narsasi alohida qoida: p_oltin — narxi, c_oltin_food — ozig'i."""
    out, late = {}, "Hali tasdiqlanmagan buyurtmalar ham yangi tarkib bilan beriladi. Oldin olinganlariga tegmaydi."
    things = [("yuan", "💴 Yuan", " ¥", (100, 1000), 0, 500_000), ("food", "🍙 Oziq", " 🍙", (100, 1000), 0, 500_000), ("beds", "🛏 Palata", " ta", (1, 5), 0, 100),
              ("streets", "🗺 1-toifa hudud", " ta", (1, 2), 0, 3), ("shield_h", "🛡 Himoya", " soat", (6, 24), 0, 240), ("spies", "🥷 Maxsus josus", " ta", (1, 10), 0, 500),
              ("heroes", "🦸 Premium personaj", " ta", (1, 2), 0, 10), ("girls", "🎀 Support girl", " ta", (1, 2), 0, 5), ("renames", "✏️ Nom almashtirish", " marta", (1, 5), 0, 50)]
    for k, p in data.VIP_PACKS.items():
        g = f"k_{k}"
        out[f"p_{k}"] = Rule(g, "💰 Narxi", f" {data.PAY_CURRENCY}", (1000, 5000), 1000, 5_000_000, *_price(k))
        if p["vip_days"]:
            out[f"c_{k}_days"] = Rule(g, "👑 VIP muddati", " kun", (1, 10), 1, 365, *_goods(k, "vip_days"), late)
        elif p["media"]:
            out[f"c_{k}_days"] = Rule(g, "🖼 Profil rasmi", " kun", (1, 10), 1, 365, *_goods(k, "media_days"), late)
        for f, name, unit, steps, lo, hi in things:
            out[f"c_{k}_{f}"] = Rule(g, name, unit, steps, lo, hi, *_goods(k, f), late)
        for u, x in data.UNITS.items():
            out[f"c_{k}_{u}"] = Rule(g, f"{x['emoji']} {x['name']}", " ta", (1, 10), 0, 500, *_goods(k, "units", u), late)
        for b, x in data.BIKES.items():
            out[f"c_{k}_{b}"] = Rule(g, f"🏍 {x['name']}", " ta", (1, 5), 0, 100, *_goods(k, "bikes", b), late)
    now_ = "Hozir VIP'i bor hammaga darrov tegishli."
    out |= {"v_inc": Rule("k_vip30", "📈 Ko'cha daromadi", "%", (1, 5), 0, 200, *num("VIP_INCOME_BONUS", 0.01), "VIP vaqtida hududlardan shuncha ko'p yuan va oziq. " + now_, True),
            "v_cap": Rule("k_vip30", "⏳ Yig'ilish vaqti", " soat", (1, 6), data.INCOME_CAP_HOURS, 168, *num("VIP_CAP_HOURS"), "VIP'da daromad shuncha soatgacha to'planadi. " + now_, True),
            "v_y": Rule("k_vip30", "🎁 Kunlik yuan", " ¥", (50, 200), 0, 50_000, *num("VIP_DAILY_YUAN"), now_),
            "v_f": Rule("k_vip30", "🎁 Kunlik oziq", " 🍙", (50, 200), 0, 50_000, *num("VIP_DAILY_FOOD"), now_)}
    return out


def _foes(vals, v):
    """Bosqin kuchi: tayyor qiyinliklarning shahar kuchiga nisbati."""
    vals["INV_LEVELS"] = {k: (name, round(part * v / 100, 3)) for k, (name, part) in vals["INV_LEVELS"].items()}


def _locals(vals, v):
    for t in vals["TIERS"].values():
        t["npc"] = {u: max(1, round(n * v / 100)) for u, n in t["npc"].items()}


def _trouble(vals, v):
    pct("TROUBLE_WEAK", "TROUBLE_FOOD", "TROUBLE_CASH", "TROUBLE_CASH_MAX", "TROUBLE_FIRE", "TROUBLE_JAIL", "TROUBLE_JAIL_MAX")[1](vals, v)
    vals["TROUBLE_BIKES"] = round(max(0.1, 1 - (1 - vals["TROUBLE_BIKES"]) * v / 100), 2)


prices = lambda name, *keys: lambda: ", ".join(f"{x['emoji']} " + "–".join(str(x[k]) for k in keys) for x in getattr(data, name).values()) + " ¥"
RULES = {
    "h_inv": Rule("hard", "🚨 Bosqin kuchi", "%", (10, 50), 30, 300, 100, _foes, "Taqvimdagi va tayyor qiyinlikdagi bosqinda dushman soni. O'zingiz yozgan qo'shinga tegmaydi.",
                  see=lambda: "Dushman kuchi shahar kuchiga nisbatan: " + ", ".join(f"{t} {round(p * 100)}%" for t, p in data.INV_LEVELS.values())),
    "h_npc": Rule("hard", "🥷 Ko'cha qo'riqchilari", "%", (10, 50), 30, 300, 100, _locals, "Egasiz 1- va 2-toifa ko'chalarni qo'riqlaydigan mahalliy to'dalar soni.",
                  see=lambda: ", ".join(f"{t['emoji']} {t['name']}: {sum(t['npc'].values())} kishi" for t in data.TIERS.values() if t["npc"])),
    "h_raid": Rule("hard", "😡 Bezorilar qasosi", "%", (10, 50), 30, 300, *pct("RAID_SMALL", "RAID_BIG", "RAID_BIG_NEEDS"), "Ko'chasidan quvilgan bezorilar guruhining kattaligi.",
                   see=lambda: f"Kichik guruh {data.RAID_SMALL[0]}–{data.RAID_SMALL[1]}, katta guruh {data.RAID_BIG[0]}–{data.RAID_BIG[1]} kishi"),
    "h_tb": Rule("hard", "🌩 Kulfat zarari", "%", (10, 50), 30, 300, 100, _trouble, "Kunduzgi kulfatlarning zarari. Oldini olish narxi o'zgarmaydi.",
                 see=lambda: f"Gripp −{round(data.TROUBLE_WEAK * 100)}%, oziq −{round(data.TROUBLE_FOOD * 100)}%, pul −{round(data.TROUBLE_CASH * 100)}%, yong'in +{data.TROUBLE_FIRE}%"),
    "h_qm": Rule("hard", "🏴 Qamal kuchi", "%", (10, 50), 30, 300, *pct("QAMAL_PART"), "Urush kuni ittifoq ko'chalariga bostirib keladigan to'daning kuchi.",
                 see=lambda: f"Dushman kuchi ittifoq kuchining {round(data.QAMAL_PART * 100)}%iga teng"),
    "h_kis": Rule("hard", "🐍 Kisaki kuchi", "%", (10, 50), 30, 300, *pct("KIS_POWER", "KIS_THRONE_PART", "KIS_THRONE_MIN"), "Sheriklariga beradigan va taxtga yig'adigan odamlari soni. Faqat siz ko'rasiz.",
                  see=lambda: f"Sheriklariga tanlangan sondan {data.KIS_POWER:g} barobar, taxtga shahar odamining {round(data.KIS_THRONE_PART * 100)}%i (kamida {data.KIS_THRONE_MIN} kishi)"),
    "inc": Rule("eco", "🏙 Ko'cha daromadi", "%", (10, 50), 20, 400, *pct("LEVEL_INCOME"), "Hamma ko'chalarning soatlik yuan daromadi (Don hududidan tashqari).", True,
                lambda: "3-toifa, soatiga: " + ", ".join(f"⭐{k} {v} ¥" for k, v in data.LEVEL_INCOME.items())),
    "don": Rule("eco", "🎩 Don hududi daromadi", " ¥/soat", (10, 50), 0, 5000, *num("DON_INCOME"), land=True),
    "food": Rule("eco", "🍙 Ko'cha ozig'i", " 🍙/soat", (5, 20), 5, 400, *num("FOOD_INCOME"), "Har bir ko'cha bir soatda beradigan oziq.", True),
    "unit": Rule("eco", "👥 Odam narxi", "%", (5, 25), 20, 400, *pct("UNITS", fix=lambda k: k in ("price", "price_hi")), "Do'kondagi to'rt turdagi yigitlarning narxi.", see=prices("UNITS", "price", "price_hi")),
    "bike": Rule("eco", "🏍 Mototsikl narxi", "%", (5, 25), 20, 400, *pct("BIKES", fix=lambda k: k == "price"), see=lambda: ", ".join(f"{x['name']} {x['price']} ¥" for x in data.BIKES.values())),
    "buy": Rule("eco", "🛒 200 oziq olish", " ¥", (10, 50), 20, 2000, *num("FOOD_BUY_PRICE"), "Oziq bozorida sotib olish narxi. Sotish narxidan arzon bo'lolmaydi."),
    "sell": Rule("eco", "💰 200 oziq sotish", " ¥", (10, 50), 10, 2000, *num("FOOD_SELL_PRICE"), "Oziq bozorida sotish narxi. Olish narxidan qimmat bo'lolmaydi."),
    "train": Rule("eco", "🏋️ Mashg'ulot narxi", "%", (10, 50), 20, 400, *pct("TRAIN_COST"), see=lambda: ", ".join(f"{k}-daraja {v} ¥" for k, v in data.TRAIN_COST.items())),
    "spy": Rule("eco", "🕵️ Josus narxi", "%", (10, 50), 20, 400, *pct("SPIES", fix=lambda k: k == "price"), see=lambda: ", ".join(f"{x['btn']} {x['price']} ¥" for x in data.SPIES.values())),
    "miss": Rule("lim", "💼 Har bir ish turi", " marta", (1, 5), 1, 30, *num("MISSION_DAILY"), "Bitta ish turiga kuniga necha marta borsa bo'ladi."),
    "arena": Rule("lim", "🥊 Arena", " jang", (1, 5), 1, 50, *num("ARENA_DAILY")),
    "race": Rule("lim", "🏁 Tungi poyga", " marta", (1, 5), 1, 50, *num("RACE_DAILY")),
    "cas": Rule("lim", "🎰 Kazino", " marta", (1, 5), 1, 50, *num("CASINO_DAILY"), "Kuniga necha marta pul tiksa bo'ladi."),
    "mark": Rule("lim", "🏘 Ko'cha savdosi", " ta", (1, 2), 1, 10, *num("MARKET_PER_DAY"), "Bir sardor kuniga nechta ko'cha sotadi va nechta sotib oladi."),
    "loan": Rule("lim", "💳 Kredit chegarasi", " ¥", (500, 2000), 500, 50000, *num("LOAN_MAX"), "Bitta kredit ko'pi bilan qancha bo'ladi."),
    "dep": Rule("lim", "📈 Omonat chegarasi", " ¥", (1000, 5000), 1000, 200000, *num("DEPOSIT_MAX")),
    "ref_y": Rule("lim", "📨 Do'st uchun yuan", " ¥", (50, 200), 0, 5000, *item("REF_REWARD", 0), "Taklif qilgan do'sti belgilangan darajaga chiqqach beriladi."),
    "ref_f": Rule("lim", "📨 Do'st uchun oziq", " 🍙", (50, 200), 0, 5000, *item("REF_REWARD", 1)),
    "att": Rule("war", "🏍 Birdaniga hujum", " ta", (1, 2), 1, 10, *num("ATTACKS_MAX"), "Bitta to'da bir vaqtda nechta hujum yubora oladi."),
    "terr": Rule("war", "🗺 Hudud chegarasi", " ta", (1, 2), 3, 15, *num("MAX_TERRITORIES"), "Kamaytirilsa, ortiqcha ko'chalar olib qo'yilmaydi, lekin yangisi qo'shilmaydi."),
    "way": Rule("war", "🛣 Hujum yo'li", " daqiqa", (1, 5), 1, 30, *num("WAR_TRAVEL_MIN")),
    "guard": Rule("war", "🛡 Qo'riq navbati", " soat", (1, 6), 2, 48, *num("GUARD_HOURS"), "Shundan keyin qo'riqchi o'zi uyiga qaytadi."),
    "lock": Rule("war", "🔒 Majburiy qo'riq", " soat", (1, 2), 0, 24, *num("GUARD_LOCK_HOURS"), "Urush yo'q payt qo'riqchini shuncha vaqt chaqirib olib bo'lmaydi."),
    "new": Rule("war", "🐣 Yangilar himoyasi", " soat", (6, 24), 0, 240, *num("NEWBIE_SHIELD_H"), "Endi ro'yxatdan o'tadiganlarga tegishli."),
    "back": Rule("war", "🏚 Ko'chasizga kutish", " soat", (1, 12), 1, 96, *num("COMEBACK_WAIT_H"), "Hamma ko'chasini yo'qotgan to'da shuncha soatda yangisini oladi."),
    "msh": Rule("war", "🏘 Xarid himoyasi", " soat", (1, 12), 0, 96, *num("MARKET_SHIELD_H"), "Bozordan olingan ko'chaga shuncha soat hujum qilib bo'lmaydi."),
    "cop": Rule("war", "🚔 Politsiya ehtimoli", "%", (5, 20), 0, 90, *num("POLICE_MAX", 0.01), "Katta jangga politsiya kelish ehtimolining eng yuqorisi."),
    "zan": Rule("war", "🩸 Zankuro yarasi", " marta", (1, 2), 0, 10, *num("ZAN_KILL"), f"Zankuro bilan jangda shuncha marta yiqilgan personaj halok bo'ladi. Darajasi {data.ZAN_MONSTER} dan yuqori bo'lsa, birinchisidayoq o'ldiradi. 0 — hech qachon o'lmaydi, faqat dam oladi."),
    "hosp": Rule("war", "🏥 Kasalxona", " soat", (1, 3), 1, 24, *num("HOSPITAL_HOURS"), "Yaralangan yigit shuncha vaqt yotadi."),
    "a_lvl": Rule("ally", "👑 Ochish darajasi", "-daraja", (1, 5), 1, 50, *num("ALLIANCE_LEVEL"), "Shu darajadan ittifoq ochiladi, undan pastdagilar ochiq ittifoqqa qo'shiladi."),
    "a_str": Rule("ally", "🗺 Ochish uchun hudud", " ta", (1, 2), 0, 15, *num("ALLIANCE_STREETS"), "Ittifoq ochish uchun nechta hudud kerak. Hudud chegarasidan oshmasin."),
    "a_yen": Rule("ally", "💴 Ochish narxi", " ¥", (500, 2000), 0, 100000, *num("ALLIANCE_PRICE")),
    "a_cap": Rule("ally", "🎖 Kapitanlar soni", " ta", (1, 2), 1, 20, *num("CAPTAINS_MAX"), "Kamaytirilsa, hozirgi kapitanlar qoladi, lekin yangisi qo'shilmaydi."),
    "a_tax": Rule("ally", "💰 Qo'mondon ulushi", "%", (1, 5), 0, 30, *num("ALLIANCE_TAX", 0.01), "Kapitan daromadining qo'mondonga o'tadigan qismi."),
    "a_back": Rule("ally", "🚪 Qayta kirish", " soat", (1, 12), 0, 240, *num("ALLIANCE_BACK_H"), "Chiqqan kapitan o'sha ittifoqqa shuncha soatdan keyin qaytadi."),
    **_pack_rules(),
    "s_y": Rule("help", "🎟 Kodda yuan", " ¥", (100, 500), 0, 50000, *item("PROMO_HELPER", 0), "Yordamchi promokodida bir kishiga ko'pi bilan."),
    "s_f": Rule("help", "🎟 Kodda oziq", " 🍙", (100, 500), 0, 50000, *item("PROMO_HELPER", 1), "Yordamchi promokodida bir kishiga ko'pi bilan."),
    "s_n": Rule("help", "🎟 Kodda kishi", " kishi", (10, 50), 1, 1000, *item("PROMO_HELPER", 2), "Yordamchi promokodi ko'pi bilan necha kishiga."),
    "s_d": Rule("help", "🎟 24 soatda kod", " ta", (1, 3), 1, 50, *num("PROMO_HELPER_DAY"), "Yordamchi 24 soatda nechta promokod ocha oladi."),
    "s_gy": Rule("help", "🎁 24 soatda yuan", " ¥", (500, 2000), 0, 200000, *item("GIFT_HELPER", 0), "Sovg'a beradigan yordamchi hammaga jami shuncha bera oladi."),
    "s_gf": Rule("help", "🎁 24 soatda oziq", " 🍙", (500, 2000), 0, 200000, *item("GIFT_HELPER", 1), "Sovg'a beradigan yordamchi hammaga jami shuncha bera oladi."),
    "s_gm": Rule("help", "🎁 24 soatda odam", " ta", (5, 20), 0, 1000, *item("GIFT_HELPER", 2), "Sovg'a beradigan yordamchi hammaga jami shuncha bera oladi."),
}
USES = {"INV_LEVELS", "TIERS", "TROUBLE_WEAK", "TROUBLE_FOOD", "TROUBLE_CASH", "TROUBLE_CASH_MAX", "TROUBLE_FIRE", "TROUBLE_JAIL", "TROUBLE_JAIL_MAX", "TROUBLE_BIKES", "RAID_SMALL", "RAID_BIG",
        "RAID_BIG_NEEDS", "QAMAL_PART", "KIS_POWER", "KIS_THRONE_PART", "KIS_THRONE_MIN", "LEVEL_INCOME", "DON_INCOME", "FOOD_INCOME", "UNITS", "BIKES", "FOOD_BUY_PRICE", "FOOD_SELL_PRICE", "TRAIN_COST", "SPIES", "MISSION_DAILY", "ARENA_DAILY", "RACE_DAILY",
        "CASINO_DAILY", "MARKET_PER_DAY", "LOAN_MAX", "DEPOSIT_MAX", "REF_REWARD", "ATTACKS_MAX", "MAX_TERRITORIES", "WAR_TRAVEL_MIN", "GUARD_HOURS", "GUARD_LOCK_HOURS", "NEWBIE_SHIELD_H",
        "COMEBACK_WAIT_H", "MARKET_SHIELD_H", "POLICE_MAX", "HOSPITAL_HOURS", "ALLIANCE_LEVEL", "ALLIANCE_STREETS", "ALLIANCE_PRICE", "CAPTAINS_MAX", "ALLIANCE_TAX", "ALLIANCE_BACK_H", "VIP_PACKS",
        "PROMO_HELPER", "PROMO_HELPER_DAY", "GIFT_HELPER", "VIP_INCOME_BONUS", "VIP_CAP_HOURS", "VIP_DAILY_YUAN", "VIP_DAILY_FOOD", "ZAN_KILL"}
BASE = {n: copy.deepcopy(getattr(data, n)) for n in USES}       # data.py dagi asl qiymatlar
TEXTS = ("quiz_game", "quiz_city", "quiz_data", "guide")        # matnlari sonlardan import paytida tuziladigan modullar, bog'liqlik tartibida
OVER: dict = {}             # o'zgartirilganlari: kalit -> son; "hard" — umumiy qiyinlik
WAS: dict = {}              # kuzatuv uchun: data nomi -> [oldingi qiymati, qachon o'zgargan]
_stale = False              # matnlar eskirgan: birinchi ochilishda qayta tuziladi


def value(key) -> int:
    r = RULES[key]
    return OVER.get(key, hard() if r.group == "hard" else r.base)


def hard() -> int:
    return OVER.get("hard", HARD)


def peak(name):
    """Kuzatuv uchun kunlik chegara: bugun kamaytirilgan bo'lsa, ertagacha eskisi hisobga olinadi."""
    was, at = WAS.get(name, (0, 0))
    from .game import now
    return max(getattr(data, name), was if at > now() - DAY else 0)


def most(name):
    """Shu paytgacha bo'lgan eng katta qiymati: chegara kamaytirilsa, oldin olingan ortiqcha ko'chalar xato hisoblanmaydi."""
    return max(getattr(data, name), WAS.get(name, (0, 0))[0])


def _merge(old, new) -> None:
    """Ichki lug'atlar ham o'z o'rnida qoladi: ALL_PACKS kabi umumiy ro'yxatlar ham yangi narxni ko'radi. Yangisida yo'q narsa olib tashlanadi."""
    box = {}
    for k, v in new.items():
        if isinstance(v, dict) and isinstance(old.get(k), dict):
            _merge(old[k], v)
            v = old[k]
        box[k] = v
    old.clear()
    old.update(box)


def _put(name, new) -> bool:
    """data va uning nomlarini olgan hamma modulga yozadi. Lug'atlar joyida yangilanadi."""
    old = getattr(data, name)
    if old == new:
        return False
    if isinstance(old, dict):
        _merge(old, new)
        return True
    for k, m in list(sys.modules.items()):
        if k.startswith("bot.") and m is not sys.modules[__name__] and name in getattr(m, "__dict__", ()):
            setattr(m, name, new)
    return True


def apply(over, was=None) -> None:
    """O'zgartirishlarni o'yinga qo'llaydi."""
    global _stale
    for box, new in ((OVER, over), (WAS, was)):
        if new is not None and new is not box:
            box.clear()
            box.update(new)
    vals = copy.deepcopy(BASE)
    for k, r in RULES.items():
        if (v := value(k)) != r.base:
            r.do(vals, v)
    if any([_put(n, v) for n, v in vals.items()]):
        _stale = True


def fresh() -> None:
    """Qo'llanma va quiz savollaridagi sonlar hozirgi qoidalarga to'g'rilanadi."""
    global _stale
    if _stale:
        _stale = False
        for m in TEXTS:
            importlib.reload(importlib.import_module(f"{__package__}.{m}"))


async def load() -> None:
    saved = json.loads(await db.get_setting("rules") or "{}")
    was = saved.pop("_was", {})
    apply({k: v for k, v in saved.items() if k == "hard" or k in RULES}, was)


def fit(key, v) -> int:
    """Chegaradan chiqmaydi, qoidalar bir-biriga zid bo'lmaydi."""
    r = RULES[key]
    lo, hi = r.lo, r.hi
    if key == "buy":
        lo = max(lo, value("sell"))
    elif key == "sell":
        hi = min(hi, value("buy"))
    elif key == "a_str":
        hi = min(hi, value("terr"))
    elif key == "terr":
        lo = max(lo, value("a_str"))
    elif key == "lock":
        hi = min(hi, value("guard"))
    elif key == "guard":
        lo = max(lo, value("lock"))
    return max(lo, min(hi, v))


@db.whole
async def change(new: dict) -> None:
    """Qoidalarni o'zgartiradi: {kalit: son yoki None (asliga)}."""
    from . import game
    over = dict(OVER)
    for k, v in new.items():
        if v is None or k in RULES and v == RULES[k].base and RULES[k].group != "hard" or k == "hard" and v == HARD:
            over.pop(k, None)
        else:
            over[k] = v
    if any(RULES[k].land for k in new if k in RULES):
        for t in await db.all("SELECT * FROM territories WHERE owner_id IS NOT NULL"):
            await game.settle(t)
    was = dict(WAS)
    for n, k in {"MISSION_DAILY": "miss", "ARENA_DAILY": "arena", "RACE_DAILY": "race", "CASINO_DAILY": "cas", "MAX_TERRITORIES": "terr", "VIP_DAILY_YUAN": "v_y", "VIP_DAILY_FOOD": "v_f", "VIP_CAP_HOURS": "v_cap", "VIP_INCOME_BONUS": "v_inc"}.items():
        if over.get(k, RULES[k].base) * (0.01 if k == "v_inc" else 1) < getattr(data, n):
            was[n] = [most(n) if k == "terr" else peak(n), game.now()]
    await db.set_setting("rules", json.dumps(over | ({"_was": was} if was else {})))
    await db.after(apply, over, was)
