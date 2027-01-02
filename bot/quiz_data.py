"""🧠 Quiz savollari. Har qatorda: savol, TO'G'RI javob, keyin noto'g'rilari (o'yinda aralashtiriladi)."""
import random
import re

from . import quiz_city, quiz_game, quiz_more
from .data import *  # noqa: F401,F403


def _num(q, right, *others, unit=""):
    wrong = [o for o in others if o != right][:3]
    return (q, f"{right}{unit}", *(f"{o}{unit}" for o in wrong))


GAME = [
    _num("Botimizda bitta to'da ko'pi bilan nechta hududga ega bo'la oladi?", MAX_TERRITORIES, 3, 5, 7, 10),
    _num("Botimizda qo'riqchilar bir marta necha soatga qo'yiladi?", GUARD_HOURS, 6, 12, 24, 48),
    _num("Botimizda har bir to'da nechta yigit bilan boshlaydi?", START_MEMBERS, 2, 4, 6, 10),
    _num("Botimizda VIP bo'lmagan o'yinchining daromadi necha soatgacha to'planadi?", INCOME_CAP_HOURS, 6, 12, 24, 36),
    _num("Botimizda qo'mondon o'ziga ko'pi bilan nechta kapitan oladi?", CAPTAINS_MAX, 2, 7, 10, 15),
    _num("Botimizda ko'cha darajasi ko'pi bilan nechaga yetadi?", MAX_LEVEL, 3, 5, 7, 10),
    _num("Botimizda Don hududi soatiga necha ¥ daromad beradi?", DON_INCOME, 20, 100, 200, 500),
    ("Botimizdagi eng kuchli to'da sardori qanday ataladi?", "Tokio Doni", "Tokio Qiroli", "Bosh Kapitan", "Shogun"),
    _num("Botimizda nechta hudud toifasi bor?", len(TIERS), 3, 5, 6, 2),
    ("Tokioning qaysi joyi Don hududi?", DON_STREET[1], "Ginza", "Akihabara", "Kabukicho"),
    _num("Botimizda maxsus ko'cha josusi necha ¥ turadi?", SPIES["pro"]["price"], 300, 600, 1500, 2000),
    ("Botimizda jarohatlangan yigitlar qayerda davolanadi?", "Palatada", "Bozorda", "Arenada", "Qarorgohda"),
]

ANIME = [
    ("«Tokyo Revengers» mangasining muallifi kim?", "Ken Vakui", "Eyichiro Oda", "Masashi Kishimoto", "Gege Akutami"),
    ("«Tokyo Revengers» bosh qahramonining ismi nima?", "Takemichi Hanagaki", "Manjiro Sano", "Ken Ryuguji", "Keysuke Baji"),
    ("Maykining haqiqiy ismi nima?", "Manjiro Sano", "Ken Ryuguji", "Takashi Mitsuya", "Chifuyu Matsuno"),
    ("Drakenning haqiqiy ismi nima?", "Ken Ryuguji", "Manjiro Sano", "Keysuke Baji", "Naoto Tachibana"),
    ("Takemichi kimni qutqarish uchun o'tmishga qaytadi?", "Hinata Tachibana", "Emma Sano", "Yuzuha Shiba", "Senju Kavaragi"),
    ("Hinataning ukasi kim?", "Naoto", "Takuya", "Chifuyu", "Hakkay"),
    ("«Toman» to'dasining to'liq nomi nima?", "Tokyo Manji", "Tokyo Majima", "Toyama Mandala", "Tokyo Manga"),
    ("Takemichi birinchi marta necha yil orqaga qaytadi?", "12 yil", "5 yil", "10 yil", "20 yil"),
    ("Drakenning boshida qanday tatuirovka bor?", "Ajdaho", "Yo'lbars", "Ilon", "Burgut"),
    ("Tomanda 1-divizion kapitani kim edi?", "Keysuke Baji", "Takashi Mitsuya", "Nahoya Kavata", "Tetta Kisaki"),
    ("Baji kapitan bo'lgan 1-divizionda uning o'rinbosari kim edi?", "Chifuyu Matsuno", "Hakkay Shiba", "Kazutora Hanemiya", "Takuya Yamamoto"),
    ("Maykining akasi kim?", "Shinichiro Sano", "Izana Kurokava", "Taiju Shiba", "Ran Haytani"),
    ("Takemichi o'tmishga qaytishi uchun Naoto bilan nima qiladi?", "Qo'l berib ko'rishadi", "Quchoqlashadi", "Soatni aylantiradi", "Uxlab qoladi"),
    ("«Naruto»da Narutoning ichida qaysi maxluq yashaydi?", "To'qqiz dumli tulki", "Bir dumli yenot", "Ajdaho", "Sakkiz dumli sakkizoyoq"),
    ("«One Piece» bosh qahramoni kim?", "Monki D. Luffi", "Roronoa Zoro", "Portgas D. Eys", "Sanji"),
    ("«Death Note»da daftarni topib olgan o'quvchi kim?", "Layt Yagami", "L", "Ryuk", "Nir"),
    ("«Attack on Titan» bosh qahramoni kim?", "Eren Yeger", "Livay Akkerman", "Armin Arlert", "Jan Kirshtayn"),
    ("«Demon Slayer»da Tanjironing singlisi kim?", "Nezuko", "Shinobu", "Mitsuri", "Kanao"),
    ("«Dragon Ball» bosh qahramoni kim?", "Goku", "Vegeta", "Pikkolo", "Kuririn"),
]

JAPAN = [
    ("Yaponiyaning poytaxti qaysi shahar?", "Tokio", "Kioto", "Osaka", "Nagoya"),
    ("Yaponiyaning pul birligi nima?", "Iyena", "Yuan", "Von", "Dong"),
    ("Yaponiyadagi eng baland tog' qaysi?", "Fudzi", "Everest", "Elbrus", "Ararat"),
    ("Tokioning qadimgi nomi nima edi?", "Edo", "Nara", "Heyan", "Kobe"),
    ("Yaponiya bayrog'idagi qizil doira nimani bildiradi?", "Quyoshni", "Oyni", "Gulni", "Qonni"),
    ("Yaponiyada bahorda qaysi daraxt gullashi bayram qilinadi?", "Sakura", "Olma", "Zaytun", "Magnoliya"),
    ("Yaponcha «arigato» nima degani?", "Rahmat", "Salom", "Xayr", "Kechirasiz"),
    ("Yaponcha «sayonara» nima degani?", "Xayr", "Salom", "Rahmat", "Ha"),
    ("Yaponiyaning tezyurar poyezdi qanday ataladi?", "Sinkansen", "Afrosiyob", "Yevrostar", "Sapsan"),
    ("Sumo qaysi mamlakatning milliy kurashi?", "Yaponiya", "Koreya", "Xitoy", "Mongoliya"),
    ("Yaponiyaning mashhur uch misrali she'ri qanday ataladi?", "Xokku", "Ruboiy", "Sonet", "G'azal"),
    ("Yaponiyada qog'oz buklash san'ati qanday ataladi?", "Origami", "Ikebana", "Kabuki", "Bonsay"),
    ("Yaponiyaning gul terish (guldasta tuzish) san'ati nima deyiladi?", "Ikebana", "Origami", "Karaoke", "Judo"),
    ("Yaponiyaning eng katta oroli qaysi?", "Xonsyu", "Xokkaydo", "Kyusyu", "Okinava"),
    ("Samuraylarning uzun egma qilichi qanday ataladi?", "Katana", "Shamshir", "Rapira", "Nayza"),
    ("«Toyota» qaysi mamlakat kompaniyasi?", "Yaponiya", "Janubiy Koreya", "Germaniya", "AQSh"),
]

UZBEKISTAN = [
    ("O'zbekiston mustaqilligi qaysi yilda e'lon qilingan?", "1991", "1989", "1992", "1995"),
    ("O'zbekiston nechta viloyatdan iborat (Qoraqalpog'iston va Toshkent shahrisiz)?", "12", "10", "13", "14"),
    ("Registon maydoni qaysi shaharda?", "Samarqand", "Buxoro", "Xiva", "Toshkent"),
    ("Ichan qal'a qaysi shaharda joylashgan?", "Xiva", "Buxoro", "Termiz", "Qo'qon"),
    ("Amir Temur qaysi yilda tug'ilgan?", "1336", "1370", "1405", "1441"),
    ("Amir Temur davlatining poytaxti qaysi shahar edi?", "Samarqand", "Buxoro", "Hirot", "Shahrisabz"),
    ("«O'tkan kunlar» romanining muallifi kim?", "Abdulla Qodiriy", "Cho'lpon", "Oybek", "G'afur G'ulom"),
    ("«Shum bola» asarini kim yozgan?", "G'afur G'ulom", "Abdulla Qahhor", "Oybek", "Abdulla Oripov"),
    ("Alisher Navoiyning besh dostondan iborat asari qanday ataladi?", "Xamsa", "Boburnoma", "Devoni hikmat", "Qutadg'u bilig"),
    ("«Boburnoma» muallifi kim?", "Zahiriddin Muhammad Bobur", "Alisher Navoiy", "Mirzo Ulug'bek", "Husayn Boyqaro"),
    ("Mirzo Ulug'bek ko'proq qaysi fan bilan mashhur?", "Astronomiya", "Tibbiyot", "Kimyo", "Biologiya"),
    ("«Tib qonunlari» asarining muallifi kim?", "Ibn Sino", "Beruniy", "Al-Xorazmiy", "Forobiy"),
    ("«Algebra» atamasi qaysi olimning asaridan kelib chiqqan?", "Al-Xorazmiy", "Ibn Sino", "Beruniy", "Farg'oniy"),
    ("O'zbekiston davlat madhiyasi so'zlarini kim yozgan?", "Abdulla Oripov", "Erkin Vohidov", "Muhammad Yusuf", "Hamid Olimjon"),
    ("O'zbekiston bayrog'ida nechta yulduz bor?", "12", "10", "5", "15"),
    ("Navro'z bayrami qaysi kuni nishonlanadi?", "21-mart", "1-mart", "9-may", "1-sentabr"),
    ("O'zbekistondagi tezyurar poyezd nomi nima?", "Afrosiyob", "Sinkansen", "Talgo Star", "Registon"),
    ("Qoraqalpog'istonning poytaxti qaysi shahar?", "Nukus", "Urganch", "Mo'ynoq", "Beruniy"),
]

WORLD = [
    ("Dunyodagi eng katta okean qaysi?", "Tinch okeani", "Atlantika okeani", "Hind okeani", "Shimoliy Muz okeani"),
    ("Hududi bo'yicha dunyodagi eng katta davlat qaysi?", "Rossiya", "Kanada", "Xitoy", "AQSh"),
    ("Dunyodagi eng kichik davlat qaysi?", "Vatikan", "Monako", "San-Marino", "Malta"),
    ("Dunyodagi eng baland cho'qqi qaysi?", "Everest", "K2", "Elbrus", "Kilimanjaro"),
    ("Avstraliyaning poytaxti qaysi shahar?", "Kanberra", "Sidney", "Melburn", "Pert"),
    ("Kanadaning poytaxti qaysi shahar?", "Ottava", "Toronto", "Vankuver", "Monreal"),
    ("Turkiyaning poytaxti qaysi shahar?", "Anqara", "Istanbul", "Izmir", "Antaliya"),
    ("Braziliyaning poytaxti qaysi shahar?", "Brazilia", "Rio-de-Janeyro", "San-Paulu", "Salvador"),
    ("Misr piramidalari qaysi qit'ada?", "Afrika", "Osiyo", "Yevropa", "Janubiy Amerika"),
    ("Eyfel minorasi qaysi shaharda?", "Parij", "London", "Rim", "Berlin"),
    ("Kolizey qaysi shaharda joylashgan?", "Rim", "Afina", "Parij", "Madrid"),
    ("Dunyodagi eng katta issiq cho'l qaysi?", "Sahroi Kabir", "Gobi", "Qizilqum", "Kalahari"),
    ("Yevropa va Osiyoni bo'lib turadigan shahar qaysi?", "Istanbul", "Moskva", "Afina", "Boku"),
    ("Ozodlik haykali qaysi shaharda?", "Nyu-York", "Vashington", "Los-Anjeles", "Chikago"),
    ("Dunyodagi eng chuqur ko'l qaysi?", "Baykal", "Kaspiy", "Viktoriya", "Issiqko'l"),
    ("Taj Mahal qaysi mamlakatda?", "Hindiston", "Pokiston", "Eron", "Bangladesh"),
    ("Xitoyning poytaxti qaysi shahar?", "Pekin", "Shanxay", "Gonkong", "Guanchjou"),
    ("Janubiy Koreyaning poytaxti qaysi shahar?", "Seul", "Pusan", "Pxenyan", "Inchxon"),
]

SCIENCE = [
    ("Quyosh tizimidagi eng katta sayyora qaysi?", "Yupiter", "Saturn", "Yer", "Neptun"),
    ("Quyoshga eng yaqin sayyora qaysi?", "Merkuriy", "Venera", "Mars", "Yer"),
    ("«Qizil sayyora» deb qaysi sayyora ataladi?", "Mars", "Venera", "Yupiter", "Merkuriy"),
    ("Suvning kimyoviy formulasi qanday?", "H₂O", "CO₂", "O₂", "NaCl"),
    ("Osh tuzining kimyoviy formulasi qanday?", "NaCl", "H₂O", "KCl", "CO₂"),
    ("Oltinning kimyoviy belgisi qaysi?", "Au", "Ag", "Fe", "Cu"),
    ("Katta yoshli odamda odatda nechta suyak bo'ladi?", "206", "186", "226", "300"),
    ("Odam yuragi nechta kameradan iborat?", "4", "2", "3", "5"),
    ("O'simliklar fotosintezda qaysi gazni yutadi?", "Karbonat angidrid", "Kislorod", "Azot", "Geliy"),
    ("Havoning eng ko'p qismini qaysi gaz tashkil qiladi?", "Azot", "Kislorod", "Karbonat angidrid", "Argon"),
    ("Dunyodagi eng katta hayvon qaysi?", "Ko'k kit", "Afrika fili", "Kosatka", "Jirafa"),
    ("Quruqlikdagi eng tez yuguruvchi hayvon qaysi?", "Gepard", "Sher", "Ot", "Kiyik"),
    ("O'rgimchakning nechta oyog'i bor?", "8", "6", "10", "12"),
    ("Hasharotlarning nechta oyog'i bo'ladi?", "6", "8", "4", "10"),
    ("Sakkizoyoqning nechta yuragi bor?", "3", "1", "2", "8"),
    ("Kosmosga chiqqan birinchi inson kim?", "Yuriy Gagarin", "Nil Armstrong", "Bazz Oldrin", "German Titov"),
    ("Oyga birinchi bo'lib kim qadam qo'ygan?", "Nil Armstrong", "Yuriy Gagarin", "Bazz Oldrin", "Maykl Kollinz"),
    ("Oyga odam birinchi marta qaysi yilda tushgan?", "1969", "1957", "1961", "1975"),
    ("Nisbiylik nazariyasini kim yaratgan?", "Albert Eynshteyn", "Isaak Nyuton", "Nikola Tesla", "Galileo Galiley"),
    ("Elektr tok kuchi qaysi birlikda o'lchanadi?", "Amper", "Volt", "Vatt", "Om"),
    ("Suv dengiz sathida necha gradusda qaynaydi?", "100 °C", "90 °C", "80 °C", "120 °C"),
    ("Odam tanasidagi eng katta organ qaysi?", "Teri", "Jigar", "O'pka", "Yurak"),
    ("Qaysi qush ucha olmaydi?", "Pingvin", "Burgut", "Laylak", "Lochin"),
]

SPORT = [
    ("Futbolda maydonda bitta jamoadan nechta o'yinchi bo'ladi?", "11", "10", "9", "12"),
    ("Futbol bo'yicha 2022-yilgi jahon chempioni qaysi terma jamoa?", "Argentina", "Fransiya", "Xorvatiya", "Braziliya"),
    ("Futbol bo'yicha 2018-yilgi jahon chempioni qaysi terma jamoa?", "Fransiya", "Xorvatiya", "Germaniya", "Belgiya"),
    ("Futbol bo'yicha 2022-yilgi jahon chempionati qayerda o'tgan?", "Qatar", "Rossiya", "Braziliya", "BAA"),
    ("Basketbolda maydonda bitta jamoadan nechta o'yinchi bo'ladi?", "5", "6", "7", "11"),
    ("Voleybolda maydonda bitta jamoadan nechta o'yinchi bo'ladi?", "6", "5", "7", "8"),
    ("Olimpiada bayrog'ida nechta halqa bor?", "5", "4", "6", "7"),
    ("Shaxmat taxtasida nechta katak bor?", "64", "36", "81", "100"),
    ("Shaxmatda faqat «G» harfi shaklida yuradigan dona qaysi?", "Ot", "Fil", "Rux", "Farzin"),
    ("Dzyudo qaysi mamlakatda paydo bo'lgan?", "Yaponiya", "Koreya", "Xitoy", "Rossiya"),
    ("Taekvondo qaysi mamlakatda paydo bo'lgan?", "Koreya", "Yaponiya", "Tailand", "Xitoy"),
    ("100 metrga yugurish bo'yicha 9.58 soniyalik rekord kimga tegishli?", "Useyn Bolt", "Karl Lyuis", "Tayson Gey", "Yohan Bleyk"),
    ("Krishtianu Ronaldu qaysi mamlakat terma jamoasida o'ynaydi?", "Portugaliya", "Ispaniya", "Braziliya", "Italiya"),
    ("Lionel Messi qaysi mamlakat terma jamoasida o'ynaydi?", "Argentina", "Ispaniya", "Braziliya", "Urugvay"),
    ("2024-yilgi yozgi Olimpiada qaysi shaharda o'tgan?", "Parij", "Tokio", "London", "Los-Anjeles"),
]

MIND = [
    ("7 × 8 nechaga teng?", "56", "54", "64", "48"),
    ("12 × 12 nechaga teng?", "144", "124", "132", "154"),
    ("2 + 2 × 2 nechaga teng?", "6", "8", "4", "10"),
    ("100 ning 25 foizi nechaga teng?", "25", "20", "30", "50"),
    ("Uchburchak ichki burchaklari yig'indisi necha gradus?", "180", "90", "270", "360"),
    ("Bir sutkada necha daqiqa bor?", "1440", "1240", "3600", "1560"),
    ("Qaysi son tub son?", "17", "15", "21", "27"),
    ("144 ning kvadrat ildizi nechaga teng?", "12", "14", "11", "16"),
    ("Ketma-ketlikni davom ettiring: 2, 4, 8, 16, ...", "32", "24", "20", "30"),
    ("Ketma-ketlikni davom ettiring: 1, 1, 2, 3, 5, 8, ...", "13", "11", "12", "16"),
    ("Kabisa yilida fevralda necha kun bor?", "29", "28", "30", "31"),
    ("Qaysi og'irroq: 1 kg temirmi yoki 1 kg paxta?", "Ikkalasi teng", "Temir", "Paxta", "Aniqlab bo'lmaydi"),
    ("Bir uyda 5 opa-singil bor, har birining bitta akasi bor. Uyda nechta farzand bor?", "6", "10", "5", "11"),
    ("9 ta mushuk 9 kunda 9 ta sichqon tutsa, 1 ta mushuk 1 ta sichqonni necha kunda tutadi?", "9 kunda", "1 kunda", "3 kunda", "81 kunda"),
    ("Poygada 2-o'rindagi yuguruvchidan o'zib ketdingiz. Endi nechanchisiz?", "2-o'rin", "1-o'rin", "3-o'rin", "Oxirgi"),
    ("1 baytda necha bit bor?", "8", "4", "10", "16"),
    ("«Telegram»ga kim asos solgan?", "Pavel Durov", "Mark Sukerberg", "Ilon Mask", "Bill Geyts"),
    ("«Microsoft» asoschilaridan biri kim?", "Bill Geyts", "Stiv Jobs", "Jeff Bezos", "Larri Peyj"),
    ("«iPhone»ni qaysi kompaniya ishlab chiqaradi?", "Apple", "Samsung", "Google", "Xiaomi"),
]



def _names(q, right, pool):
    """Javobi nomlar ro'yxatidan bo'lgan savol."""
    return (q, right, *[x for x in pool if x != right][:3])


_U = [u["name"] for u in UNITS.values()]
_P = [p["title"] for p in VIP_PACKS.values()]
_H = [h["name"] for h in HEROES.values() if h["pro"]]
_LVL = [t for _, t in TITLES]
GAME += [_names(f"Botimizda {UNITS[a]['name']} jangda kimdan ustun?", UNITS[b]["name"], [n for n in _U if n != UNITS[a]["name"]] + ["Hech kimdan"]) for a, b in BEATS.items()]
GAME += [_num(f"Botimizda 1 ta {u['name']} narxi necha ¥ dan boshlanadi?", u["price"], *[x["price"] for x in UNITS.values()], 250) for u in UNITS.values()]
GAME += [_num(f"Botimizda {b['name']} necha ¥ turadi?", b["price"], 500, *[x["price"] for x in BIKES.values()], 1500) for b in BIKES.values()]
GAME += [_num(f"Botimizda ko'chani {lv}-darajaga ko'tarish necha ¥?", c, *[x for x in UPGRADE_COST.values()], 1000) for lv, c in UPGRADE_COST.items()]
GAME += [_num(f"Botimizda {lv}-darajali to'siqning mustahkamligi necha HP?", b["hp"], *[x["hp"] for x in BARRICADE.values()]) for lv, b in BARRICADE.items()]
GAME += [_num(f"Botimizda bankdan {d} kunga olingan kredit foizi qancha?", round(r * 100), 5, 12, 25, 40, unit="%") for d, r in LOANS.items()]
GAME += [_num(f"Botimizda {d} kunlik omonat necha foiz foyda beradi?", round(r * 100), 1, 3, 8, 20, unit="%") for d, r in DEPOSITS.items()]
GAME += [_names(f"Botimizda {lv}-darajada qaysi unvon beriladi?", t, _LVL[i + 1:] + _LVL[:i]) for i, (lv, t) in enumerate(TITLES)]
GAME += [_names(f"Botimizda personaj {h['name']} qaysi turdagi yigitlarni kuchaytiradi?", "Hammasini" if h["rare"] or h.get("legend") else UNITS[h["unit"]]["name"], _U[:3] if h["rare"] or h.get("legend") else _U) for h in HEROES.values()]
GAME += [_num(f"Botimizda artefakt «{a['name']}» necha ¥ turadi?", a["price"], 5000, 9000, 15000, 20000) for a in ARTIFACTS.values()]
GAME += [_num(f"Botimizda «{m['title'].split(' ', 1)[1]}» ishi nechanchi darajadan ochiladi?", m["level"], 1, 3, 7, 11, 15) for m in MISSIONS.values() if m["level"] > 1]
GAME += [
    _num("Botimizda o'yinchi darajasi ko'pi bilan nechaga yetadi?", MAX_PLAYER_LEVEL, 50, 100, 80, 40),
    _num("Botimizda yangi o'yinchi necha ¥ bilan boshlaydi?", START_YUAN, 100, 300, 1000, 2000),
    _num("Botimizda yangi o'yinchini himoya necha soat saqlaydi?", NEWBIE_SHIELD_H, 12, 24, 72, 96),
    _num("Botimizda VIP o'yinchining daromadi necha soatgacha to'planadi?", VIP_CAP_HOURS, 12, 18, 36, 48),
    _num("Botimizda to'da hujumga necha daqiqada yetib boradi?", WAR_TRAVEL_MIN, 1, 10, 15, 30),
    _num("Botimizda jang necha daqiqa davom etadi?", FIGHT_SEC // 60, 1, 5, 10, 15),
    ("Botimizda ittifoqqa darajasidan qat'i nazar kim qo'shila oladi?", "Egasi o'yinga taklif qilgan do'st", "Har qanday VIP o'yinchi", "Faqat Tokio Doni", "Hech kim"),
    _num("Botimizda ittifoq yaratish uchun nechta hudud kerak?", ALLIANCE_STREETS, 1, 2, 3, 4),
    _num("Botimizda ittifoq nechanchi darajadan boshlab yaratiladi?", ALLIANCE_LEVEL, 3, 5, 20, 30),
    _num("Botimizda ustun turdagi yigit zarbasi necha foizga oshadi?", round((ADV_MULT - 1) * 100), 10, 25, 75, 100, unit="%"),
    _num("Botimizda arenada kuniga necha marta jang qilsa bo'ladi?", ARENA_DAILY, 3, 4, 10, 12),
    _num("Botimizda kuniga nechta tungi poygada qatnashsa bo'ladi?", RACE_DAILY, 2, 3, 8, 10),
    _num("Botimizda tungi poyga kirish narxi necha ¥?", RACE_FEE, 10, 20, 50, 100),
    _num("Botimizda qamoqqa tushgan yigit necha soat o'tiradi?", JAIL_HOURS, 3, 6, 24, 48),
    _num("Botimizda bitta yigitni qamoqdan garovga chiqarish necha ¥?", BAIL_PRICE, 50, 200, 300, 500),
    _num("Botimizda jarohatlangan yigit kasalxonada necha soat yotadi?", HOSPITAL_HOURS, 1, 6, 8, 12),
    _num("Botimizda har ko'cha soatiga nechta oziq beradi (zarar bo'lmasa)?", FOOD_INCOME, 20, 30, 60, 100),
    _num("Botimizda personajni ishlatish uchun qorni kamida necha foiz to'q bo'lishi kerak?", HERO_MIN_FOOD, 10, 20, 50, 70, unit="%"),
    _num("Botimizda jangda yiqilgan personaj necha soat dam oladi?", HERO_REST_H, 1, 2, 8, 12),
    _num("Botimizda personajning nechta artefakt joyi bor?", len(HERO_SLOTS), 1, 2, 5, 6),
    _num("Botimizda mashg'ulot eng yuqori darajada necha foiz qo'shadi?", max(TRAIN_BONUS.values()), 5, 10, 25, 50, unit="%"),
    _num("Botimizda omonatga ko'pi bilan necha ¥ qo'yiladi?", DEPOSIT_MAX, 5000, 15000, 20000, 50000),
    _num("Botimizda bankdan ko'pi bilan necha ¥ kredit olsa bo'ladi?", LOAN_MAX, 1000, 2000, 6000, 10000),
    _num("Botimizda bir sardor kuniga nechta hudud sota oladi?", MARKET_PER_DAY, 2, 3, 5, 10),
    _num("Botimizda Haqiqiy Don bo'lish uchun taxtni ketma-ket necha urush kuni ushlash kerak?", REAL_DON_WARS, 1, 2, 5, 7),
    _num("Botimizda Don necha kun kirmasa, taxtidan ayriladi?", DON_INACTIVE_DAYS, 1, 2, 5, 7),
    _num("Botimizda bosqin yutqazilsa, odatda hammaning qo'lidagi pulidan necha foizi talanadi?", round(INV_LOOT * 100), 5, 10, 25, 50, unit="%"),
    _num("Botimizda bosqin yutqazilsa, odatda ko'chalarning necha foiziga hujum bo'ladi?", round(INV_STREETS * 100), 10, 20, 30, 40, unit="%"),
    _num("Botimizda kuniga nechta festival bo'ladi?", len(FESTIVALS), 1, 2, 4, 5),
    _num("Botimizda har kuni nechta kunlik vazifa beriladi?", sum(DAILY_PICK), 3, 5, 6, 10),
    _num("Botimizda kunlik sandiq nechta vazifadan keyin ochiladi?", CHEST_NEED, 2, 3, 4, 7),
    _num("Botimizda kunlik sovg'a halqasi necha kunlik?", len(LOGIN_GIFTS), 3, 5, 10, 14),
    _num("Botimizda nom almashtirish necha ¥ turadi (VIP bo'lmasa)?", RENAME_PRICE, 100, 200, 1000, 2000),
    _num("Botimizda ko'chaning zarari ko'pi bilan necha foizga yetadi?", MAX_DAMAGE, 50, 60, 75, 100, unit="%"),
    _num("Botimizda ittifoq qo'mondoni kapitanlar daromadidan necha foiz soliq oladi?", round(ALLIANCE_TAX * 100), 1, 10, 15, 20, unit="%"),
    ("Botimizda bosqin paytida qayerdagi pul talanmaydi?", "Safedagi", "Qo'ldagi", "Hamma joydagi talanadi", "Faqat VIPlarniki"),
    ("Botimizda ko'cha qo'riqchisiz qolmasligi uchun nima qilish kerak?", "Qo'riqqa odam yuborish", "Poygada qatnashish", "Oziq sotish", "Quiz o'ynash"),
    ("Botimizda hujumchilarni birinchi bo'lib nima to'xtatadi?", "To'siq", "Politsiya", "Bank", "Don"),
    ("Botimizda to'dadagi yigitlar nima bilan oziqlanadi?", "Oziq (🍙)", "Yuan", "Obro'", "Mototsikl"),
    ("Botimizda raqib ko'chasidagi himoyani qanday bilib olish mumkin?", "Josus yuborib", "Bankdan so'rab", "Arenada yutib", "Festivalga borib"),
    ("Botimizda bosqinchilarga qarshi odamlar qayerga yuboriladi?", "Chegaraga", "Bankka", "Arenaga", "Bozorga"),
    ("Botimizda uchta to'da lavozimi qaysilar?", "Sardor, kapitan, qo'mondon", "Askar, serjant, general", "Shogun, samuray, ronin", "Ustoz, shogird, posbon"),
    ("Botimizda reytingda ko'rinmaydigan pul qayerda saqlanadi?", "Safeda", "Bozorda", "Kasalxonada", "Do'konda"),
]

_pick = lambda q, right, pool: (q, right, *random.Random(q).sample(sorted(set(pool) - {right}), 3))
_CAREER = {k: t.split(" ", 1)[1].split(" — ") for k, (t, _) in CAREER.items()}
_CITY = {c: d for c, d in INVADERS}
GAME += [_pick(f"Botimizda «{n}» umrbod yutug'i nima uchun beriladi?", why, [w for _, w in _CAREER.values()]) for n, why in _CAREER.values()]
GAME += [_pick(f"Botimizdagi 1-toifa joy — {s} Tokioning qaysi tumanida?", w, [x for x, _ in FAMOUS]) for w, s in FAMOUS]
GAME += [_pick(f"Botimizda bu gap qaysi personaj haqida: «{h['line']}»", h["name"], [x["name"] for x in HEROES.values()]) for h in HEROES.values()]
GAME += [_pick(f"Botimizda bosqinga keladigan {d} qaysi shahardan?", c, _CITY) for c, d in _CITY.items()]
GAME += [_num(f"Botimizda «{m['title'].split(' ', 1)[1]}» ishiga nechta yigit kerak?", m["n"], 2, 5, 7, 10) for m in MISSIONS.values()]
GAME += [_num(f"Botimizda {lv}-darajali to'siq necha ¥ turadi?", b["cost"], *[x["cost"] for x in BARRICADE.values()][max(0, lv - 3):]) for lv, b in list(BARRICADE.items())[:6]]
GAME += [_num(f"Botimizda mashg'ulotning {lv}-darajasi necha ¥?", c, *TRAIN_COST.values()) for lv, c in TRAIN_COST.items()]
GAME += [_num(f"Botimizda qo'riqdagi bitta {u['name'].lower()} kuniga nechta oziq yeydi?", u["food"], *[x["food"] for x in UNITS.values()]) for u in UNITS.values()]
GAME += [_num(f"Botimizda «{t.split(' ', 1)[1]}» soat nechada boshlanadi?", f"{a}:00", "8:00", "10:00", "13:00", "16:00", "19:00") for t, a, _ in FESTIVALS.values()]
GAME += [_num(f"Botimizda {p}-daraja sardor bir vaqtda ko'pi bilan nechta ishga odam yubora oladi?", n, 1, 2, 3, 4, 5) for p, n in MISSION_SLOTS]
GAME += [_pick(f"Botimizda «{x['name']}» artefakti qaysi joyga taqiladi?", HERO_SLOTS[x["slot"]].split(" ")[1], [v.split(" ")[1] for v in HERO_SLOTS.values()] + ["Mototsikl"]) for x in ARTIFACTS.values()]
GAME += [
    _names("Botimizda qaysi jangchining zarbasi eng kuchli?", max(UNITS.values(), key=lambda u: u["atk"])["name"], _U),
    _names("Botimizda eng chaqqon jangchi qaysi?", max(UNITS.values(), key=lambda u: u["agi"])["name"], _U),
    _names("Botimizda eng arzon jangchi qaysi?", min(UNITS.values(), key=lambda u: u["price"])["name"], _U),
    _names("Botimizda to'siqni boshqalardan tezroq buzadigan jangchi qaysi?", "Kaltakchi", _U),
    _names("Botimizda qaysi jangchiga hujum uchun alohida mototsikl kerak emas?", "Mopedchi", _U),
    ("Botimizda hamma turdagi yigitlarni kuchaytiradigan rare personajlar qaysilar?", "Mikey va Draken", "Baji va Chifuyu", "Hanma va Izana", "Takuya va Akkun"),
    _num("Botimizda eng ko'p daromad beradigan ko'cha toifasi qaysi?", 1, 2, 3, 4, unit="-toifa"),
    _num("Botimizda eng kam daromad beradigan ko'cha toifasi qaysi?", 4, 1, 2, 3, unit="-toifa"),
    _num("Botimizda ittifoq yaratish necha ¥ turadi?", ALLIANCE_PRICE, 500, 1000, 10000, 20000),
    _num("Botimizda politsiya kelsa, qochish tugmasini bosishga necha daqiqa bor?", POLICE_FLEE_MINUTES, 1, 2, 5, 10),
    _num("Botimizda politsiya kelish ehtimoli ko'pi bilan necha foizga yetadi?", round(POLICE_MAX * 100), 10, 25, 75, 90, unit="%"),
    _num("Botimizda yangi sardorda nechta palata bo'ladi?", START_BEDS, 1, 4, 5, 10),
    _num("Botimizda palatalar soni ko'pi bilan nechaga yetadi?", MAX_BEDS, 50, 100, 150, 500),
    _num("Botimizda bitta yaradorni darrov davolash necha ¥?", HEAL_COST, 10, 25, 100, 200),
    _num("Botimizda arenada necha kishilik saf jang qiladi?", ARENA_SQUAD, 4, 5, 15, 20),
    _num("Botimizda arenada g'alaba necha ¥ beradi?", ARENA_WIN[0], 10, 20, 75, 100),
    _num("Botimizda arena reytingi nechadan boshlanadi?", 1000, 0, 100, 500, 1500),
    _num("Botimizda ko'cha sarguzashti uchun ko'pi bilan nechta ⚡️ kuch to'planadi?", ENERGY_MAX, 5, 8, 20, 30),
    _num("Botimizda 1 ta ⚡️ kuch necha daqiqada tiklanadi?", ENERGY_MIN, 3, 5, 15, 30),
    _num("Botimizda tungi poygada 1-o'rin necha ¥ oladi?", RACE_PRIZES[0], 50, 100, 200, 300),
    _num("Botimizda tungi poyga necha bosqichdan iborat?", 3, 1, 2, 5, 7),
    _num("Botimizda oziq bozorida bir lotda nechta oziq bor?", FOOD_LOT, 50, 100, 500, 1000),
    _num("Botimizda bitta lot oziq necha ¥ ga sotiladi?", FOOD_SELL_PRICE, 50, 100, 200, 300),
    _num("Botimizda har bir ish turiga kuniga necha marta borsa bo'ladi?", MISSION_DAILY, 1, 3, 8, 10),
    _num("Botimizda ishning muvaffaqiyatli tugash ehtimoli necha foiz?", round(MISSION_SUCCESS * 100), 50, 60, 75, 100, unit="%"),
    _num("Botimizda do'st taklif qilgan sardor mukofot olishi uchun do'sti nechanchi darajaga chiqishi kerak?", REF_LEVEL, 1, 2, 5, 10),
    _num("Botimizda taklif havolasi orqali kelgan yangi o'yinchi darrov necha ¥ oladi?", REF_WELCOME, 50, 100, 500, 1000),
    _num("Botimizda haftaning eng yaxshi nechta to'dasi mukofot oladi?", len(WEEK_PRIZES), 3, 5, 15, 20),
    _num("Botimizda hafta reytingida 1-o'rin necha ¥ oladi?", WEEK_PRIZES[0], 500, 1000, 2000, 5000),
    _num("Botimizda maxsus josusning omad ehtimoli taxminan necha foiz?", SPIES["pro"]["ok"], 30, 50, 60, 95, unit="%"),
    _num("Botimizda o'z odamini josuslikka yuborish necha ¥ turadi?", SPIES["own"]["price"], 100, 250, 750, 1200),
    _num("Botimizda kredit nechanchi darajadan beriladi?", LOAN_LEVEL, 1, 5, 7, 10),
    _num("Botimizda mulki undirilgan qarzdorga necha kun kredit berilmaydi?", LOAN_BAN_DAYS, 1, 3, 7, 30),
    _num("Botimizda personajni 0% dan 100% gacha to'ydirishga nechta oziq ketadi?", HERO_FOOD, 100, 200, 300, 1000),
    _num("Botimizda personajning har bir ko'rsatkichi ko'pi bilan nechanchi darajaga yetadi?", HERO_STAT_MAX, 3, 5, 7, 20),
    _num("Botimizda har bir rare personajning tushish ehtimoli necha foiz?", HERO_RARE_PCT, 5, 10, 15, 25, unit="%"),
    _num("Botimizda Don necha soatda bir marta farmon chiqara oladi?", DON_DECREE_H, 6, 12, 48, 72),
    ("Botimizda bosqin paytida chegaraga yuborilgan odam qachon qaytadi?", "Jang tugagach", "Istagan paytda", "1 soatdan keyin", "Hech qachon"),
    _num("Botimizda bosqinchi Don Shibuyaga odatda shahar odamlarining necha foizicha qo'riqchi qo'yadi?", round(INV_GARRISON * 100), 10, 20, 50, 75, unit="%"),
    _num("Botimizda bozordagi eng past ko'cha narxi necha ¥?", MARKET_MIN, 10, 50, 500, 1000),
    _num("Botimizda mayda bezorilar necha soat haydalmasa, ko'cha egasiz qoladi?", ROAM_HOLD_H, 1, 2, 8, 12),
    _num("Botimizda mahalliy to'daning har a'zosi uchun necha ¥ o'lja beriladi?", NPC_LOOT, 5, 20, 30, 50),
    ("Botimizda ittifoqdoshlar bir-biriga nima qila olmaydi?", "Hujum qila olmaydi", "Xabar yoza olmaydi", "Yordam bera olmaydi", "Reytingini ko'ra olmaydi"),
    ("Botimizda ittifoqdan ruxsatsiz chiqish nima deb ataladi?", "Xiyonat", "Ta'til", "Qochish", "Sotilish"),
    ("Botimizda birinchi personaj qanday olinadi?", "Bepul, random chiqadi", "Faqat urushda", "Bozordan sotib olib", "Arenada yutib"),
    ("Botimizda personaj jangda yiqilsa nima bo'ladi?", "Bir necha soat dam oladi", "Butunlay o'ladi", "Raqibga o'tadi", "Qamoqqa tushadi"),
    ("Botimizda oziq tugab qolsa, qo'riqchilar nima qiladi?", "Postni tashlaydi", "Kuchliroq bo'ladi", "Raqibga hujum qiladi", "Hech narsa o'zgarmaydi"),
    ("Botimizda omonatni muddatidan oldin olsangiz nima bo'ladi?", "Foiz berilmaydi", "Foiz ikki barobar bo'ladi", "Pul kuyib ketadi", "Jarima to'laysiz"),
    ("Botimizda qaysi hududni bozorda sotib bo'lmaydi?", "Don hududini", "1-toifa ko'chani", "4-toifa ko'chani", "5-darajali ko'chani"),
    ("Botimizda arenada yutqazgan yigitlarga nima bo'ladi?", "Hech narsa, zarar ko'rmaydi", "Halok bo'ladi", "Qamoqqa tushadi", "Kasalxonaga yotadi"),
    ("Botimizda yangi o'yinchining himoyasi nima qilsa tugaydi?", "Birovga hujum qilsa", "Ishga borsa", "Bankka kirsa", "Sovg'a olsa"),
    ("Botimizda kunlik sovg'ani bir kun olmasangiz nima bo'ladi?", "1-kundan boshlanadi", "Ikki barobar bo'ladi", "O'zgarmaydi", "Butunlay yopiladi"),
    ("Botimizda kapitan Don bo'lib qolsa nima bo'ladi?", "Ittifoqdan tinch chiqadi", "Qo'mondonga aylanadi", "To'dasi tarqaladi", "Taxtni qaytarib beradi"),
    ("Botimizda yangi mavsum boshlansa, personajlarga nima bo'ladi?", "Hammasi o'chadi", "Kuchayadi", "Saqlanib qoladi", "Sotuvga chiqadi"),
    ("Botimizda 🎒 belgisi qaysi jangchini bildiradi?", "Talaba", "Kaltakchi", "Mopedchi", "Ko'cha bezorisi"),
    ("Botimizda 🏏 belgisi qaysi jangchini bildiradi?", "Kaltakchi", "Talaba", "Mopedchi", "Ko'cha bezorisi"),
    ("Botimizda ✨ belgisi nimani bildiradi?", "Obro'", "Yuan", "Oziq", "Omad"),
    ("Botimizda 🎩 belgisi kimga tegishli?", "Tokio Doniga", "Kapitanga", "Politsiyaga", "Josusga"),
    ("Botimizda guruhda reytingni ko'rish buyrug'i qaysi?", "/top", "/war", "/bank", "/don"),
    ("Botimizda guruhda o'z profilini ko'rish buyrug'i qaysi?", "/status", "/gang", "/hero", "/shop"),
    ("Botimizda promokod qayerda e'lon qilinadi?", "Kanalda", "Arenada", "Kasalxonada", "Bozorda"),
    ("Botimizda hamma ko'chasini yo'qotgan sardor nima qila oladi?", "Ishga borib pul topadi", "Faqat kutadi", "O'yindan chiqariladi", "Don bo'ladi"),
]

GAME += quiz_game.Q + quiz_city.Q
if not ALLIANCE_ON:
    GAME = [q for q in GAME if not (q[0].startswith("Botimiz") and re.search("ittifoq|kapitan|qo'mondon", f"{q[0]} {q[1]}", re.I))]

# mavzu kaliti: (nomi, savollar). Admin quizdan oldin shulardan tanlaydi.
M = quiz_more
TOPICS = {
    "game": ("🏯 Botimiz haqida", GAME),
    "anime": ("🎌 Anime", ANIME + M.ANIME + M.ANIME_FROM),
    "japan": ("🗾 Yaponiya", JAPAN + M.JAPAN),
    "uz": ("🇺🇿 O'zbekiston", UZBEKISTAN + M.UZBEKISTAN + M.UZ_REGIONS),
    "world": ("🌍 Geografiya", WORLD + M.WORLD + M.CAPITALS + M.FLAGS + M.MONEY + M.PLACES + M.CONTINENT),
    "sci": ("🔬 Fan va tabiat", SCIENCE + M.SCIENCE + M.CHEMISTRY + M.UNITS_OF + M.STUDIES),
    "hist": ("📜 Tarix va ixtirolar", M.HISTORY + M.INVENTORS),
    "art": ("📚 Kitob, san'at, maqol", M.BOOKS + M.UZ_BOOKS + M.ART + M.PROVERBS),
    "sport": ("⚽ Sport", SPORT + M.SPORT + M.CLUBS + M.PLAYERS),
    "lang": ("🗣 Inglizcha va yaponcha", M.ENGLISH + M.JAPANESE),
    "tech": ("💻 Texnika va avto", MIND[-4:] + M.TECH + M.CARS + M.MOTO),
    "mind": ("🧮 Matematika va mantiq", MIND[:-4] + M.MIND),
}
ALL = [q for _, qs in TOPICS.values() for q in qs]
