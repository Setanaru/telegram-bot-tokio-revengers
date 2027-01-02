"""O'yin sozlamalari: jangchilar, mototsikllar, hududlar va narxlar.
Raqamlarni shu yerda o'zgartirish kifoya."""
import os

# --- Jangchilar -----------------------------------------------------------
# Muvozanat: bir xil pulga olingan qo'shinlar taxminan teng, g'olibni ustunlik aylanasi hal qiladi (arzonini ko'paytirish foyda bermaydi)
UNITS = {
    "talaba":    {"name": "Talaba",          "emoji": "🎒", "atk": 20, "hp": 130, "def": 40, "agi": 25, "price": 125, "price_hi": 150, "food": 40},
    "bezori":    {"name": "Ko'cha bezorisi", "emoji": "👊", "atk": 30, "hp": 190, "def": 45, "agi": 15, "price": 200, "price_hi": 230, "food": 60},
    "mopedchi":  {"name": "Mopedchi",        "emoji": "🛵", "atk": 40, "hp": 260, "def": 30, "agi": 40, "price": 300, "price_hi": 330, "food": 80},
    "kaltakchi": {"name": "Kaltakchi",       "emoji": "🏏", "atk": 58, "hp": 350, "def": 50, "agi": 10, "price": 400, "price_hi": 440, "food": 100},
}
UNIT_HI_LEVEL = 10                # sardor darajasi shundan baland bo'lsa, odam "price_hi" narxida yollanadi
UNIT_ORDER = ["talaba", "bezori", "mopedchi", "kaltakchi"]

# Aylanma ustunlik: kalit -> kimdan ustun
BEATS = {"talaba": "kaltakchi", "kaltakchi": "mopedchi", "mopedchi": "bezori", "bezori": "talaba"}
ADV_MULT = 1.5            # ustun tur zarbasi +50%

# --- Mototsikllar ---------------------------------------------------------
BIKES = {
    "eski":   {"name": "Eski mototsikl",   "emoji": "🏍", "price": 300,  "bonus": 1.00},
    "kocha":  {"name": "Ko'cha mototsikli", "emoji": "🏍", "price": 800,  "bonus": 1.10},
    "kuchli": {"name": "Kuchli mototsikl",  "emoji": "🏍", "price": 2000, "bonus": 1.20},
}
BIKE_ORDER = ["eski", "kocha", "kuchli"]
BIKE_BEST_FIRST = ["kuchli", "kocha", "eski"]

# --- Hududlar -------------------------------------------------------------
# Pul muvozanati: eng qimmat pack (10 000 ¥) faol o'yinchining kamida 3-7 kunlik topganicha bo'lsin (hammasi shu yerda sozlanadi)
LEVEL_INCOME = {1: 36, 2: 46, 3: 54, 4: 70, 5: 82}         # ¥ / soat
UPGRADE_COST = {2: 150, 3: 250, 4: 500, 5: 800}        # shu darajaga ko'tarish narxi
MAX_LEVEL = 5
# Toifalar: 1 — eng mashhur ko'chalar, 4 — chekka mahallalar. mult — daromad (va qiymat) ko'paytmasi.
# npc — egasiz ko'chani qo'riqlaydigan mahalliy to'da: uni yengmaguncha ko'cha olinmaydi (kunda bir marta to'liq tiklanadi).
TIERS = {
    1: {"name": "1-toifa", "emoji": "💎", "mult": 1.6, "about": "Tokioning eng mashhur joyi", "npc": {"bezori": 20, "mopedchi": 10, "kaltakchi": 12}},
    2: {"name": "2-toifa", "emoji": "🥇", "mult": 1.25, "about": "gavjum savdo ko'chasi", "npc": {"talaba": 6, "bezori": 4}},
    3: {"name": "3-toifa", "emoji": "🥈", "mult": 1.0, "about": "oddiy mahalla", "npc": {}},
    4: {"name": "4-toifa", "emoji": "🥉", "mult": 0.8, "about": "shahar chekkasi", "npc": {}},
}
TIER_SHARE = (25, 62)             # har 100 oddiy ko'chadan: 25 tasi 2-toifa, 37 tasi 3-toifa, qolgani 4-toifa
TIER1_POOL = 0.15                 # egasiz ko'chalarning 15% i — 1-toifa
NPC_LOOT = 12                      # mahalliy to'daning har a'zosi uchun o'lja (¥)
# --- Bezorilar qasosi 😡: ko'chasidan quvilgan mahalliy to'da ertasi kuni o'yinchilarga bosqin qiladi --------
RAID_SMALL, RAID_BIG = (4, 5), (10, 12)      # guruh kattaligi
RAID_BIG_SHARE = 0.5               # odam yetsa, katta guruh bo'lish ehtimoli
RAID_BIG_NEEDS = 12                # katta guruh odami bundan kam to'daga bormaydi
RAID_MIX = (50, 40, 10)            # talaba, bezori, mopedchi ulushi
RAID_HOURS = (10, 22)              # Toshkent vaqti bilan shu soatlar orasida keladi
RAID_PER_DAY = 2                   # bitta o'yinchiga kuniga ko'pi bilan
RAID_REVENGE = 0.5                 # o'zini quvgan to'daga borish ehtimoli
RAID_ACTIVE_DAYS = 3               # shuncha kundan beri kirmagan o'yinchiga bormaydi
RAID_XP = 20
# Admin yuboradigan mayda bezorilar 🥷: kuchayib ketgan to'dalarga boradi, haydalmasa ko'chani egasiz qoldiradi
ROAM_MAX_SIZE, ROAM_MAX_GROUPS = 200, 20     # bitta guruhda ko'pi bilan, bir yuborishda nechta guruh
ROAM_TOP = 1 / 3                   # kuch bo'yicha eng yuqori shuncha ulush orasidan tanlanadi
ROAM_HOLD_H = 4                    # shuncha soat haydalmasa, ko'cha egasiz hududga aylanadi
ROAM_HELP_MIN = 10                 # qo'riqchilar yengilgach, yordam yuborish uchun vaqt
ROAM_CLASH_MIN = 2                 # egallangan ko'chaga odam yuborilsa, shuncha daqiqadan keyin jang
ROAM_DAMAGE_WIN, ROAM_DAMAGE_LOSE = (5, 10), (15, 30)      # ko'cha zarari, %
ATTACKS_MAX = 3                   # birdaniga shuncha hujum; keyingisi uchun yuborilganlardan biri uyga qaytishi kerak
MAX_TERRITORIES = 5
TERRITORY_BASE_VALUE = 1000       # ko'chaning taxminiy qiymati (bozorda narx taklif qilish uchun; narxni sotuvchi o'zi qo'yadi)
MARKET_MIN = 100                  # bozordagi eng past narx
MARKET_MAX_RATIO = 5              # eng baland narx = qiymat × 5
MARKET_PER_DAY = 1                # bir sardor kuniga nechta ko'cha sota oladi va nechta sotib ola oladi
MARKET_SHIELD_H = 24              # sotib olingan ko'chaning o'ziga (xaridorning boshqa ko'chalariga emas) himoya, soat
# shubhali savdo belgilari (admin signali)
SALE_HIGH, SALE_LOW = 2, 0.15     # bitta savdoda: qiymatidan shuncha barobar qimmat / shu ulushidan arzon
SALE_DAYS = 7                     # takror savdolar shuncha kun ichida qaraladi
SALE_PAIR = 3                     # o'sha ikki to'da orasida shuncha savdo
SALE_ACTIVE = 4                   # bitta sardor shuncha alohida kunda savdo qilsa
SALE_GAIN = 3                     # bitta sardor shuncha savdoda foyda ko'rsa (qiymatidan ancha qimmat sotib / arzon olib)
DAMAGE_BASE, DAMAGE_PER_FIGHTER, DAMAGE_BATTLE_MAX = 10, 0.25, 40   # jangdan keyingi zarar: 10% + har 4 jangchiga 1%, ko'pi bilan 40%
RUIN_DAMAGE = 60                  # egallangan ko'cha zarari shundan oshsa, darajasi 1 ga tushadi
MAX_DAMAGE = 90
REPAIR_COST_PER_PCT = 1           # 1% zararni ta'mirlash = 1 ¥ × daraja
DEFENSE_BONUS_PER_LEVEL = 0.05    # himoyachilarga har daraja uchun +5% zarba

# --- Oziq-ovqat 🍙 -------------------------------------------------------
# "food" (UNITS ichida) — qo'riqdagi bitta a'zo bir kunda yeydigan oziq. Uydagilar shuning HOME_FOOD qismini yeydi.
# Odam soniga chegara yo'q — qo'shinni oziq cheklaydi: ombor bo'shasa, odamlar keta boshlaydi.
HOME_FOOD = 0.25
STARVE_KEEP = 10                  # shuncha kishi och qolsa ham ketmaydi
STARVE_LEAVE = 0.10               # ortig'ining 10% i har kuni ketadi (oziq 0 bo'lsa)
# Muvozanat: 1 hudud kuniga 960 oziq beradi — bu ~24 talaba yoki ~10 kaltakchini boqadi.
# Ortiqcha oziqni sotish yuan daromadining yarmicha qo'shimcha beradi, katta qo'shin esa oziq sotib olishga majbur.
FOOD_INCOME = 40           # har hudud soatiga beradigan oziq (zarar bilan kamayadi)
START_FOOD = 500
FOOD_LOT = 200             # bozorda bir lot
FOOD_SELL_PRICE = 150       # 200 oziq sotilsa -> 150 ¥
QTY_MAX = 10000                # do'konda sonini yozib bir martada olinadigan eng ko'p odam yoki mototsikl
FOOD_TYPE_MIN, FOOD_TYPE_MAX = 10, 1_000_000   # sonini yozib sotiladigan yoki olinadigan oziq
FOOD_BUY_PRICE = 160       # 200 oziq sotib olish -> 160 ¥

# --- Himoya to'sig'i 🚧 -------------------------------------------------
# Hujumchilar avval to'siqni buzishi kerak (SIEGE_ROUNDS raund). Buzolmasa — hujum qaytariladi.
BARRICADE = {
    1: {"cost": 400,  "hp": 300},
    2: {"cost": 900,  "hp": 700},
    3: {"cost": 1800, "hp": 1200},
    4: {"cost": 3200, "hp": 2000},
    5: {"cost": 5000, "hp": 3000},
    6: {"cost": 9000, "hp": 6000},
    7: {"cost": 16000, "hp": 12000},
}
BARRICADE_REPAIR_PER_HP = 0.2     # 1 HP tiklash = 0.2 ¥
SIEGE_ROUNDS = 3
SIEGE_HP_PER_DOWN = 150           # to'siqning har 150 HP si hujumchilardan 1 kishini safdan chiqaradi
SIEGE_DOWN_MAX = 0.30             # ...lekin hujumchilarning 30% idan oshmaydi
SIEGE_BONUS = {"kaltakchi": 1.5}  # kaltakchilar to'siqni tezroq sindiradi

# --- Kasalxona 🏥 ---------------------------------------------------------
START_BEDS = 2                    # boshlang'ich palatalar
MAX_BEDS = 200
BED_PRICE_BASE = 300              # 3-palata narxi; har keyingisi +BED_PRICE_STEP
BED_PRICE_STEP = 150
BED_REFUND = 1000                 # palatasi to'lgan o'yinchiga packdagi har ortiqcha palata o'rniga (¥)
# Jang hisobi (battle.py): kuch = √(zarba × chidam); son, tur ustunligi va hamma bufflar shu orqali kiradi
BATTLE_LUCK = 0.02                # omad: har tomonning zarbasi ±2% — faqat deyarli teng jangda hal qiladi
ARENA_LUCK = 0.07                 # arenada omad ko'proq
BATTLE_REACH = 4                  # bitta raqibni bir vaqtda ko'pi bilan shuncha kishi ura oladi
BATTLE_CHASE = 0.6                # qochayotganlarning ko'pi bilan shuncha qismi quvib yetiladi (teng jangda — hech kim)
BATTLE_STEP = 0.015               # hisob aniqligi: bir qadamda saf jonining ko'pi bilan shuncha ulushi ketadi
HERO_WEIGHT = 4                   # personajga oddiy yigitdan shuncha barobar ko'p odam tashlanadi
# Yiqilganlarning halok bo'lish ulushi raqib kuchiga bog'liq: teng jangda ~25%, o'zidan 10 barobar kuchliga qarshi 65%
DEATH_BASE, DEATH_MIN, DEATH_MAX, DEATH_LOSER = 0.25, 0.05, 0.65, 0.10
WAR_TRAVEL_MIN = 5                # to'da hujumga necha daqiqada yetib boradi
FIGHT_SEC = 180                   # jang shuncha davom etadi: shu vaqtda yetib kelganlar ham qo'shiladi, keyingilari himoya tugashini kutadi
BATTLE_BREAK = 0.25               # safining 75% i yiqilgan tomon qochadi — qolgani tirik qaytadi
DEATH_CHANCE = 0.10               # joy yetmaganda: 10% janglarda o'lishadi, 90% da to'dadan ketishadi

# --- Politsiya 🚔 ---------------------------------------------------------
POLICE_BASE = 0.03                # kelish ehtimoli = 3% + har jangchi uchun 1.5% (ko'pi bilan 50%)
POLICE_PER_FIGHTER = 0.015
POLICE_MAX = 0.50
POLICE_FLEE_MINUTES = 3           # «Qochish» tugmasini bosishga vaqt
POLICE_CATCH = 0.50               # qochmaganlarning har biri 50% ehtimol bilan ushlanadi
POLICE_CATCH_FLED = 0.10          # qochganlarning har biri 10%
JAIL_HOURS = 12
BAIL_PRICE = 100                  # bitta a'zoni garov evaziga chiqarish

# --- Umumiy ---------------------------------------------------------------
START_YUAN = 500
START_MEMBERS = 4
INCOME_CAP_HOURS = 12
GUARD_HOURS = 12                 # navbat: shundan keyin qo'riqchi o'zi uyga ketadi
HELP_NEWS_MIN = 10               # bitta to'daning bitta ko'chaga yordami haqida guruhga necha daqiqada bir marta yoziladi
GUARD_LOCK_HOURS = 4             # majburiy qism: urush yo'q payt shu vaqtgacha chaqirib olib bo'lmaydi
HOSPITAL_HOURS = 3
HEAL_COST = 50
WORK_MIN, WORK_MAX = 15, 30
WORK_COOLDOWN = 3600
# 🤝 Ittifoqlar (handlers/alliance.py). TR_ALLIANCE=0 — menyu, reyting, qo'llanma va vazifalari bilan butunlay yopiladi
ALLIANCE_ON = os.environ.get("TR_ALLIANCE", "1") == "1"
ALLIANCE_LEVEL = 10               # shu darajadan boshlab ittifoq yaratiladi, undan pastdagilar ochiq ittifoqqa qo'shiladi
ALLIANCE_STREETS = 5              # ittifoq yaratish uchun kerakli hudud
ALLIANCE_PRICE = 5000             # ittifoq yaratish narxi, ¥
ALLIANCE_BACK_H = 24              # chiqqan yoki chiqarilgan kapitan shu ittifoqqa necha soatdan keyin qayta kira oladi
ALLIANCE_TAX = 0.05

STATUS_NAMES = {"home": "🏠 uyda", "guard": "🛡 qo'riqda", "attack": "🏍 hujumda",
                "hospital": "🏥 kasalxonada", "jail": "⛓ qamoqda", "mission": "💼 ishda", "border": "🚧 chegarada"}

ROLES = {"sardor": "🏴 Sardor", "kapitan": "🎖 Kapitan", "qomondon": "👑 Qo'mondon"}

# Tokio tumanlari va oddiy ko'chalar/mahallalar (100+ o'yinchiga yetadigan qilib)
STREETS = [
    ("Adachi", "Kitasenju"), ("Adachi", "Ayase"), ("Adachi", "Takenotsuka"), ("Adachi", "Nishiarai"), ("Adachi", "Umejima"), ("Adachi", "Senju-Ohashi"), ("Adachi", "Kohoku"), ("Adachi", "Rokucho"), ("Adachi", "Hanahata"), ("Adachi", "Iko"), ("Adachi", "Yazaike"), ("Adachi", "Ogi"), ("Adachi", "Toneri"), ("Adachi", "Hokima"), ("Adachi", "Gotanno"), ("Adachi", "Kosuge"),
    ("Katsushika", "Shibamata"), ("Katsushika", "Tateishi"), ("Katsushika", "Kanamachi"), ("Katsushika", "Horikiri"), ("Katsushika", "Aoto"), ("Katsushika", "Yotsugi"), ("Katsushika", "Kameari"), ("Katsushika", "Ohanajaya"), ("Katsushika", "Shinkoiwa"), ("Katsushika", "Mizumoto"), ("Katsushika", "Hosoda"), ("Katsushika", "Takasago"), ("Katsushika", "Okudo"),
    ("Arakawa", "Machiya"), ("Arakawa", "Nippori"), ("Arakawa", "Mikawashima"), ("Arakawa", "Odai"), ("Arakawa", "Minamisenju"), ("Arakawa", "Higashiogu"), ("Arakawa", "Nishiogu"), ("Arakawa", "Arakawa-yuenchi"),
    ("Kita", "Akabane"), ("Kita", "Oji"), ("Kita", "Jujo"), ("Kita", "Tabata"), ("Kita", "Ukima"), ("Kita", "Kamiya"), ("Kita", "Shimo"), ("Kita", "Iwabuchi"), ("Kita", "Kirigaoka"), ("Kita", "Takinogawa"), ("Kita", "Horifune"), ("Kita", "Nishigahara"),
    ("Edogawa", "Koiwa"), ("Edogawa", "Kasai"), ("Edogawa", "Hirai"), ("Edogawa", "Funabori"), ("Edogawa", "Mizue"), ("Edogawa", "Ichinoe"), ("Edogawa", "Nishikasai"), ("Edogawa", "Kitakasai"), ("Edogawa", "Shinozaki"), ("Edogawa", "Seishincho"), ("Edogawa", "Komatsugawa"), ("Edogawa", "Matsue"),
    ("Itabashi", "Oyama"), ("Itabashi", "Narimasu"), ("Itabashi", "Tokiwadai"), ("Itabashi", "Takashimadaira"), ("Itabashi", "Shimura"), ("Itabashi", "Itabashi-honcho"), ("Itabashi", "Nakaitabashi"), ("Itabashi", "Kamiitabashi"), ("Itabashi", "Hasune"), ("Itabashi", "Nishidai"), ("Itabashi", "Akatsuka"), ("Itabashi", "Tokumaru"),
    ("Ota", "Kamata"), ("Ota", "Omori"), ("Ota", "Ikegami"), ("Ota", "Yaguchi"), ("Ota", "Haginaka"), ("Ota", "Unoki"), ("Ota", "Shimomaruko"), ("Ota", "Rokugo"), ("Ota", "Heiwajima"), ("Ota", "Ontakesan"), ("Ota", "Kugahara"), ("Ota", "Senzoku-ike"), ("Ota", "Zoshiki"),
    ("Nerima", "Shakujii"), ("Nerima", "Oizumi"), ("Nerima", "Hikarigaoka"), ("Nerima", "Sakuradai"), ("Nerima", "Fujimidai"), ("Nerima", "Toyotamakita"), ("Nerima", "Heiwadai"), ("Nerima", "Hikawadai"), ("Nerima", "Kotake-mukaihara"), ("Nerima", "Sekimachi"), ("Nerima", "Kamishakujii"), ("Nerima", "Nerimakasugacho"),
    ("Sumida", "Kinshicho"), ("Sumida", "Mukojima"), ("Sumida", "Hikifune"), ("Sumida", "Kyojima"), ("Sumida", "Ryogoku"), ("Sumida", "Oshiage"), ("Sumida", "Yahiro"), ("Sumida", "Tachibana"), ("Sumida", "Bunka"), ("Sumida", "Midori"), ("Sumida", "Honjo"),
    ("Koto", "Kameido"), ("Koto", "Monzen-nakacho"), ("Koto", "Kiba"), ("Koto", "Ojima"), ("Koto", "Sunamachi"), ("Koto", "Shinonome"), ("Koto", "Kitasuna"), ("Koto", "Minamisuna"), ("Koto", "Morishita"), ("Koto", "Kiyosumi"), ("Koto", "Higashisuna"), ("Koto", "Edagawa"),
    ("Taito", "Iriya"), ("Taito", "Uguisudani"), ("Taito", "Kuramae"), ("Taito", "Okachimachi"), ("Taito", "Asakusabashi"), ("Taito", "Inaricho"), ("Taito", "Minowa"), ("Taito", "Senzoku"), ("Taito", "Negishi"), ("Taito", "Torigoe"), ("Taito", "Matsugaya"),
    ("Setagaya", "Sangenjaya"), ("Setagaya", "Shimokitazawa"), ("Setagaya", "Kyodo"), ("Setagaya", "Chitose-Funabashi"), ("Setagaya", "Sakura-shinmachi"), ("Setagaya", "Gotokuji"), ("Setagaya", "Umegaoka"), ("Setagaya", "Matsubara"), ("Setagaya", "Kamikitazawa"), ("Setagaya", "Sakurajosui"), ("Setagaya", "Komazawa"), ("Setagaya", "Ikejiri"), ("Setagaya", "Wakabayashi"),
    ("Shinjuku", "Okubo"), ("Shinjuku", "Takadanobaba"), ("Shinjuku", "Ochiai"), ("Shinjuku", "Nakai"), ("Shinjuku", "Wakamatsu-kawada"), ("Shinjuku", "Ushigome"), ("Shinjuku", "Akebonobashi"), ("Shinjuku", "Higashi-Shinjuku"), ("Shinjuku", "Kitashinjuku"),
    ("Nakano", "Nogata"), ("Nakano", "Arai"), ("Nakano", "Saginomiya"), ("Nakano", "Nakano-sakaue"), ("Nakano", "Shin-nakano"), ("Nakano", "Yayoicho"), ("Nakano", "Numabukuro"), ("Nakano", "Toritsukasei"), ("Nakano", "Ekoda"), ("Nakano", "Kamitakada"),
    ("Suginami", "Koenji"), ("Suginami", "Asagaya"), ("Suginami", "Ogikubo"), ("Suginami", "Nishiogikubo"), ("Suginami", "Kugayama"), ("Suginami", "Hamadayama"), ("Suginami", "Takaido"), ("Suginami", "Eifukucho"), ("Suginami", "Honancho"), ("Suginami", "Shimoigusa"), ("Suginami", "Iogi"), ("Suginami", "Amanuma"),
    ("Toshima", "Sugamo"), ("Toshima", "Otsuka"), ("Toshima", "Komagome"), ("Toshima", "Mejiro"), ("Toshima", "Higashi-Nagasaki"), ("Toshima", "Shiinamachi"), ("Toshima", "Senkawa"), ("Toshima", "Kanamecho"), ("Toshima", "Zoshigaya"), ("Toshima", "Minami-Otsuka"),
    ("Shibuya", "Hatagaya"), ("Shibuya", "Sasazuka"), ("Shibuya", "Hatsudai"), ("Shibuya", "Yoyogi-uehara"), ("Shibuya", "Tomigaya"), ("Shibuya", "Sendagaya"), ("Shibuya", "Uehara"),
    ("Meguro", "Gakugei-daigaku"), ("Meguro", "Yutenji"), ("Meguro", "Toritsudaigaku"), ("Meguro", "Kakinokizaka"), ("Meguro", "Himonya"), ("Meguro", "Komaba"), ("Meguro", "Ohashi"),
    ("Shinagawa", "Togoshi"), ("Shinagawa", "Musashi-Koyama"), ("Shinagawa", "Ebara"), ("Shinagawa", "Oimachi"), ("Shinagawa", "Osaki"), ("Shinagawa", "Nishikoyama"), ("Shinagawa", "Hatanodai"), ("Shinagawa", "Aomono-yokocho"), ("Shinagawa", "Tachiaigawa"), ("Shinagawa", "Nakanobu"), ("Shinagawa", "Shinbamba"),
    ("Bunkyo", "Hakusan"), ("Bunkyo", "Sendagi"), ("Bunkyo", "Nezu"), ("Bunkyo", "Yushima"), ("Bunkyo", "Myogadani"), ("Bunkyo", "Edogawabashi"), ("Bunkyo", "Hongo"), ("Bunkyo", "Gokokuji"), ("Bunkyo", "Hon-komagome"),
    ("Chuo", "Tsukishima"), ("Chuo", "Kachidoki"), ("Chuo", "Ningyocho"), ("Chuo", "Hatchobori"), ("Chuo", "Shinkawa"),
    ("Minato", "Shibaura"), ("Minato", "Mita"), ("Minato", "Tamachi"), ("Minato", "Shirokane"),
    ("Chiyoda", "Kanda"), ("Chiyoda", "Jimbocho"), ("Chiyoda", "Iidabashi"), ("Chiyoda", "Ochanomizu"),
    ("Musashino", "Kichijoji"), ("Musashino", "Musashi-sakai"),
    ("Mitaka", "Shimorenjaku"), ("Mitaka", "Inokashira"),
    ("Chofu", "Sengawa"), ("Chofu", "Kokuryo"), ("Chofu", "Fuda"),
    ("Fuchu", "Bubaigawara"), ("Fuchu", "Higashi-Fuchu"),
    ("Tachikawa", "Nishikunitachi"), ("Tachikawa", "Sunagawa"),
    ("Hachioji", "Mejirodai"), ("Hachioji", "Hachioji-Minamino"),
    # qo'shimcha 200 ta ko'cha: yopiq zaxiraga tushadi, admin panelidan ochiladi
    ("Adachi", "Senju-Asahicho"), ("Adachi", "Nakagawa"), ("Adachi", "Oyata"), ("Adachi", "Towa"), ("Adachi", "Yanaka"), ("Adachi", "Kahei"), ("Adachi", "Aoi"), ("Adachi", "Umeda"), ("Adachi", "Sekibara"),
    ("Katsushika", "Higashi-Yotsugi"), ("Katsushika", "Kamakura"), ("Katsushika", "Niijuku"), ("Katsushika", "Nishi-Mizumoto"), ("Katsushika", "Togasaki"), ("Katsushika", "Shiratori"),
    ("Arakawa", "Higashi-Nippori"), ("Arakawa", "Nishi-Nippori"), ("Arakawa", "Minowabashi"),
    ("Kita", "Toshima-machi"), ("Kita", "Higashi-Jujo"), ("Kita", "Nakajujo"), ("Kita", "Akabane-dai"), ("Kita", "Tabata-Shinmachi"), ("Kita", "Sakaecho"), ("Kita", "Nakazato"),
    ("Edogawa", "Kitakoiwa"), ("Edogawa", "Minamikoiwa"), ("Edogawa", "Kamishinozaki"), ("Edogawa", "Haruecho"), ("Edogawa", "Higashi-Kasai"), ("Edogawa", "Minamikasai"), ("Edogawa", "Rinkaicho"), ("Edogawa", "Nishi-Mizue"), ("Edogawa", "Chuo-machi"),
    ("Itabashi", "Maenocho"), ("Itabashi", "Sakashita"), ("Itabashi", "Funado"), ("Itabashi", "Shingashi"), ("Itabashi", "Tokumaru-dai"), ("Itabashi", "Komone"), ("Itabashi", "Mizuho"), ("Itabashi", "Yamatocho"), ("Itabashi", "Daitabashi"),
    ("Ota", "Den-en-chofu"), ("Ota", "Minami-Magome"), ("Ota", "Kitamagome"), ("Ota", "Nishimagome"), ("Ota", "Chuo-dori"), ("Ota", "Haneda"), ("Ota", "Kojiya"), ("Ota", "Nakaikegami"), ("Ota", "Chidori"),
    ("Nerima", "Nukui"), ("Nerima", "Koyama"), ("Nerima", "Tagara"), ("Nerima", "Kasugacho"), ("Nerima", "Hayamiya"), ("Nerima", "Asahigaoka"), ("Nerima", "Takamatsu"), ("Nerima", "Doshida"), ("Nerima", "Yahara"),
    ("Sumida", "Yokokawa"), ("Sumida", "Taihei"), ("Sumida", "Narihira"), ("Sumida", "Ishiwara"), ("Sumida", "Kamezawa"), ("Sumida", "Kikukawa"), ("Sumida", "Tatekawa"), ("Sumida", "Sumida-machi"), ("Sumida", "Chitose"),
    ("Koto", "Shirakawa"), ("Koto", "Hirano"), ("Koto", "Fukagawa"), ("Koto", "Furuishiba"), ("Koto", "Tomioka"), ("Koto", "Toyocho"), ("Koto", "Shiomi"), ("Koto", "Tatsumi"), ("Koto", "Ariake"),
    ("Taito", "Yanaka"), ("Taito", "Ryusen"), ("Taito", "Imado"), ("Taito", "Hashiba"), ("Taito", "Kaminarimon"), ("Taito", "Kotobuki"), ("Taito", "Komagata"), ("Taito", "Higashi-Ueno"),
    ("Setagaya", "Yoga"), ("Setagaya", "Futako-Tamagawa"), ("Setagaya", "Todoroki"), ("Setagaya", "Kaminoge"), ("Setagaya", "Okusawa"), ("Setagaya", "Seijo"), ("Setagaya", "Soshigaya"), ("Setagaya", "Kinuta"),
    ("Shinjuku", "Yotsuya"), ("Shinjuku", "Kagurazaka"), ("Shinjuku", "Ichigaya"), ("Shinjuku", "Waseda"), ("Shinjuku", "Hyakunincho"), ("Shinjuku", "Toyama"), ("Shinjuku", "Nishi-Ochiai"), ("Shinjuku", "Tomihisacho"),
    ("Nakano", "Egota"), ("Nakano", "Yamatocho"), ("Nakano", "Wakamiya"), ("Nakano", "Honcho"), ("Nakano", "Chuo-hon"), ("Nakano", "Shirasagi"), ("Nakano", "Maruyama"),
    ("Suginami", "Izumi"), ("Suginami", "Wada"), ("Suginami", "Umezato"), ("Suginami", "Narita"), ("Suginami", "Miyamae"), ("Suginami", "Shoan"), ("Suginami", "Zenpukuji"), ("Suginami", "Momoi"),
    ("Toshima", "Minami-Ikebukuro"), ("Toshima", "Nagasaki"), ("Toshima", "Takada"), ("Toshima", "Chihaya"), ("Toshima", "Takamatsu"), ("Toshima", "Nishi-Sugamo"), ("Toshima", "Kita-Otsuka"), ("Toshima", "Minaminagasaki"),
    ("Shibuya", "Hiroo"), ("Shibuya", "Shoto"), ("Shibuya", "Jinnan"), ("Shibuya", "Dogenzaka"), ("Shibuya", "Maruyamacho"), ("Shibuya", "Nampeidai"), ("Shibuya", "Sakuragaoka"), ("Shibuya", "Honmachi"),
    ("Meguro", "Jiyugaoka"), ("Meguro", "Nakameguro"), ("Meguro", "Aobadai"), ("Meguro", "Yakumo"), ("Meguro", "Midorigaoka"), ("Meguro", "Takaban"), ("Meguro", "Shimomeguro"), ("Meguro", "Senzoku"),
    ("Shinagawa", "Gotanda"), ("Shinagawa", "Higashi-Gotanda"), ("Shinagawa", "Kitashinagawa"), ("Shinagawa", "Minami-Shinagawa"), ("Shinagawa", "Yashio"), ("Shinagawa", "Futaba"), ("Shinagawa", "Yutakacho"), ("Shinagawa", "Nishi-Oi"),
    ("Bunkyo", "Kohinata"), ("Bunkyo", "Otowa"), ("Bunkyo", "Mukogaoka"), ("Bunkyo", "Nishikata"), ("Bunkyo", "Koishikawa"), ("Bunkyo", "Sengoku"), ("Bunkyo", "Kasuga"), ("Bunkyo", "Suido"),
    ("Chuo", "Harumi"), ("Chuo", "Nihonbashi-Bakurocho"), ("Chuo", "Hamacho"), ("Chuo", "Kayabacho"), ("Chuo", "Kyobashi"), ("Chuo", "Irifune"), ("Chuo", "Minato-machi"),
    ("Minato", "Takanawa"), ("Minato", "Konan"), ("Minato", "Hamamatsucho"), ("Minato", "Shibakoen"), ("Minato", "Akasaka"), ("Minato", "Nishi-Azabu"), ("Minato", "Toranomon"), ("Minato", "Kaigan"),
    ("Chiyoda", "Kojimachi"), ("Chiyoda", "Hirakawacho"), ("Chiyoda", "Fujimi"), ("Chiyoda", "Kudanshita"), ("Chiyoda", "Bancho"), ("Chiyoda", "Iwamotocho"),
    ("Musashino", "Sekimae"), ("Musashino", "Nakacho"), ("Musashino", "Sakaiminami"),
    ("Mitaka", "Osawa"), ("Mitaka", "Mure"), ("Mitaka", "Kamirenjaku"), ("Mitaka", "Shinkawa"),
    ("Chofu", "Jindaiji"), ("Chofu", "Tamagawa"), ("Chofu", "Shibasaki"), ("Chofu", "Tobitakyu"),
    ("Fuchu", "Koremasa"), ("Fuchu", "Tamacho"), ("Fuchu", "Asamacho"),
    ("Tachikawa", "Akebonocho"), ("Tachikawa", "Nishikicho"), ("Tachikawa", "Fujimicho"),
    ("Hachioji", "Takao"), ("Hachioji", "Kitano"), ("Hachioji", "Katakura"), ("Hachioji", "Yokoyamacho"),
    # yana 250 ta ko'cha (Tokio g'arbidagi shaharlar): ular ham yopiq zaxiraga tushadi
    ("Machida", "Haramachida"), ("Machida", "Naruse"), ("Machida", "Tsurukawa"), ("Machida", "Tamagawa"), ("Machida", "Aihara"), ("Machida", "Kiso"), ("Machida", "Yamazaki"), ("Machida", "Tadao"), ("Machida", "Oyamadai"), ("Machida", "Minami-Machida"), ("Machida", "Kanamori"), ("Machida", "Honmachida"), ("Machida", "Morino"), ("Machida", "Nakamachi"),
    ("Hachioji", "Nishi-Hachioji"), ("Hachioji", "Owada"), ("Hachioji", "Hiyodoriyama"), ("Hachioji", "Yokokawacho"), ("Hachioji", "Moto-Hachioji"), ("Hachioji", "Narahara"), ("Hachioji", "Kawaguchi"), ("Hachioji", "Utsuki"), ("Hachioji", "Ishikawacho"), ("Hachioji", "Hirao"), ("Hachioji", "Kitanodai"), ("Hachioji", "Minami-Osawa"), ("Hachioji", "Bessho"), ("Hachioji", "Horinouchi"),
    ("Tachikawa", "Shibasakicho"), ("Tachikawa", "Hagoromocho"), ("Tachikawa", "Takamatsucho"), ("Tachikawa", "Sakaecho"), ("Tachikawa", "Wakabacho"), ("Tachikawa", "Kashiwacho"), ("Tachikawa", "Saiwaicho"), ("Tachikawa", "Kamisunacho"), ("Tachikawa", "Ichibancho"), ("Tachikawa", "Izumicho"),
    ("Kunitachi", "Naka"), ("Kunitachi", "Higashi"), ("Kunitachi", "Nishi"), ("Kunitachi", "Fujimidai"), ("Kunitachi", "Yaho"), ("Kunitachi", "Aoyagi"), ("Kunitachi", "Izumi"), ("Kunitachi", "Kita"),
    ("Kokubunji", "Honcho"), ("Kokubunji", "Honda"), ("Kokubunji", "Koigakubo"), ("Kokubunji", "Nishi-Koigakubo"), ("Kokubunji", "Nishimachi"), ("Kokubunji", "Hiyoshicho"), ("Kokubunji", "Tokura"), ("Kokubunji", "Izumicho"), ("Kokubunji", "Minamicho"), ("Kokubunji", "Shinmachi"),
    ("Kodaira", "Gakuen-Nishi"), ("Kodaira", "Gakuen-Higashi"), ("Kodaira", "Ogawacho"), ("Kodaira", "Ogawa-Nishimachi"), ("Kodaira", "Ogawa-Higashicho"), ("Kodaira", "Misono"), ("Kodaira", "Hanakoganei"), ("Kodaira", "Tenjincho"), ("Kodaira", "Suzukicho"), ("Kodaira", "Kaicho"), ("Kodaira", "Josuihoncho"), ("Kodaira", "Josuiminami"), ("Kodaira", "Takanodai"),
    ("Koganei", "Maehara"), ("Koganei", "Nukui-Kita"), ("Koganei", "Nukui-Minami"), ("Koganei", "Midoricho"), ("Koganei", "Sekino"), ("Koganei", "Kajino"), ("Koganei", "Sakuracho"), ("Koganei", "Higashicho"), ("Koganei", "Nakacho"), ("Koganei", "Honcho"),
    ("Higashimurayama", "Kumegawa"), ("Higashimurayama", "Akitsu"), ("Higashimurayama", "Hagiyama"), ("Higashimurayama", "Misumi"), ("Higashimurayama", "Noguchi"), ("Higashimurayama", "Honcho"), ("Higashimurayama", "Sakaecho"), ("Higashimurayama", "Fujimicho"), ("Higashimurayama", "Onta"), ("Higashimurayama", "Tamahanacho"),
    ("Nishitokyo", "Tanashi"), ("Nishitokyo", "Hoya"), ("Nishitokyo", "Hibarigaoka"), ("Nishitokyo", "Yato"), ("Nishitokyo", "Shibakubo"), ("Nishitokyo", "Izumicho"), ("Nishitokyo", "Nakamachi"), ("Nishitokyo", "Fujimachi"), ("Nishitokyo", "Yagisawa"), ("Nishitokyo", "Sumiyoshi"), ("Nishitokyo", "Kitahara"),
    ("Hino", "Toyoda"), ("Hino", "Takahatafudo"), ("Hino", "Hodokubo"), ("Hino", "Asahigaoka"), ("Hino", "Tamadaira"), ("Hino", "Ochikawa"), ("Hino", "Mogusa"), ("Hino", "Minamidaira"), ("Hino", "Hirayama"), ("Hino", "Shinmei"), ("Hino", "Ishida"), ("Hino", "Manganji"),
    ("Tama", "Sakuragaoka"), ("Tama", "Nagayama"), ("Tama", "Ochiai"), ("Tama", "Tsurumaki"), ("Tama", "Suwa"), ("Tama", "Kaitori"), ("Tama", "Toyogaoka"), ("Tama", "Ichinomiya"), ("Tama", "Renkoji"), ("Tama", "Wada"), ("Tama", "Karakida"),
    ("Inagi", "Yanokuchi"), ("Inagi", "Naganuma"), ("Inagi", "Omaru"), ("Inagi", "Hyakumura"), ("Inagi", "Sakahama"), ("Inagi", "Hirao"), ("Inagi", "Wakabadai"), ("Inagi", "Koyodai"), ("Inagi", "Nagamine"),
    ("Komae", "Izumi-Honcho"), ("Komae", "Iwado"), ("Komae", "Izumi"), ("Komae", "Nakaizumi"), ("Komae", "Nishi-Nogawa"), ("Komae", "Higashi-Izumi"), ("Komae", "Inogata"), ("Komae", "Komai"),
    ("Akishima", "Haijima"), ("Akishima", "Nakagami"), ("Akishima", "Showa"), ("Akishima", "Tanakacho"), ("Akishima", "Asahicho"), ("Akishima", "Mihori"), ("Akishima", "Tsutsujigaoka"), ("Akishima", "Matsubara"), ("Akishima", "Fukushima"), ("Akishima", "Miyazawa"),
    ("Fussa", "Kumagawa"), ("Fussa", "Ushihama"), ("Fussa", "Honcho"), ("Fussa", "Kamidaira"), ("Fussa", "Minamidenen"), ("Fussa", "Kitadenen"), ("Fussa", "Shimei"), ("Fussa", "Musashinodai"),
    ("Hamura", "Ozaku"), ("Hamura", "Gonokami"), ("Hamura", "Hane"), ("Hamura", "Midorigaoka"), ("Hamura", "Kawasaki"), ("Hamura", "Fujimidaira"), ("Hamura", "Sakaecho"),
    ("Ome", "Kabe"), ("Ome", "Higashi-Ome"), ("Ome", "Kawabe"), ("Ome", "Hinatawada"), ("Ome", "Ikusabata"), ("Ome", "Mitake"), ("Ome", "Sawai"), ("Ome", "Nagabuchi"), ("Ome", "Shinmachi"), ("Ome", "Imai"), ("Ome", "Morooka"), ("Ome", "Senganze"),
    ("Akiruno", "Akigawa"), ("Akiruno", "Itsukaichi"), ("Akiruno", "Akishiro"), ("Akiruno", "Higashi-Akiru"), ("Akiruno", "Masuko"), ("Akiruno", "Amema"), ("Akiruno", "Hikita"), ("Akiruno", "Kusabana"), ("Akiruno", "Sugao"), ("Akiruno", "Ina"),
    ("Higashikurume", "Honcho"), ("Higashikurume", "Takiyama"), ("Higashikurume", "Maezawa"), ("Higashikurume", "Minamisawa"), ("Higashikurume", "Gakuencho"), ("Higashikurume", "Hikawadai"), ("Higashikurume", "Kanayama"), ("Higashikurume", "Nobidome"), ("Higashikurume", "Yanakubo"), ("Higashikurume", "Shinkawacho"),
    ("Kiyose", "Matsuyama"), ("Kiyose", "Takeoka"), ("Kiyose", "Umezono"), ("Kiyose", "Kamikiyoto"), ("Kiyose", "Nakakiyoto"), ("Kiyose", "Shimokiyoto"), ("Kiyose", "Nakazato"), ("Kiyose", "Noshio"), ("Kiyose", "Moto-machi"),
    ("Higashiyamato", "Nangai"), ("Higashiyamato", "Imokubo"), ("Higashiyamato", "Kiyohara"), ("Higashiyamato", "Shimizu"), ("Higashiyamato", "Sayama"), ("Higashiyamato", "Zoshiki"), ("Higashiyamato", "Narahashi"), ("Higashiyamato", "Tamagawajosui"), ("Higashiyamato", "Sakuragaoka"), ("Higashiyamato", "Tateno"),
    ("Musashimurayama", "Mitsugi"), ("Musashimurayama", "Mitsufuji"), ("Musashimurayama", "Enoki"), ("Musashimurayama", "Gakuen"), ("Musashimurayama", "Ominami"), ("Musashimurayama", "Honmachi"), ("Musashimurayama", "Nakafuji"), ("Musashimurayama", "Kishi"), ("Musashimurayama", "Inadaira"),
    ("Fuchu", "Fuchu-Honmachi"), ("Fuchu", "Shiraitodai"), ("Fuchu", "Koyanagicho"), ("Fuchu", "Musashidai"), ("Fuchu", "Shinmachi"), ("Fuchu", "Yotsuya"), ("Fuchu", "Nishihara"), ("Fuchu", "Wakamatsucho"), ("Fuchu", "Oshitate"),
    ("Chofu", "Tsutsujigaoka"), ("Chofu", "Kikunodai"), ("Chofu", "Nishi-Chofu"), ("Chofu", "Somechi"), ("Chofu", "Fujimidai"), ("Chofu", "Irima"),
    ("Mitaka", "Iguchi"), ("Mitaka", "Nozaki"), ("Mitaka", "Jindaiji-machi"), ("Mitaka", "Kitano"), ("Mitaka", "Nakahara"),
    ("Musashino", "Gotenyama"), ("Musashino", "Nishikubo"), ("Musashino", "Yahatacho"), ("Musashino", "Midoricho"), ("Musashino", "Sakuradzutsumi"),
]
# 1-toifa: Tokioning eng mashhur joylari
FAMOUS = [("Shinjuku", "Kabukicho"), ("Chuo", "Ginza"), ("Chiyoda", "Akihabara"), ("Minato", "Roppongi"), ("Shibuya", "Harajuku"),
          ("Taito", "Asakusa"), ("Toshima", "Ikebukuro"), ("Taito", "Ueno"), ("Minato", "Odaiba"), ("Shibuya", "Ebisu"),
          ("Shibuya", "Daikanyama"), ("Chuo", "Nihonbashi"), ("Chiyoda", "Marunouchi"), ("Minato", "Azabu"), ("Chuo", "Tsukiji"),
          ("Shinjuku", "Nishi-Shinjuku"), ("Minato", "Aoyama"), ("Chiyoda", "Nagatacho"), ("Sumida", "Skytree"), ("Minato", "Shinbashi")]

# --- 100-200 kishilik server muvozanati ----------------------------------
FREE_POOL = 20                    # egasiz ochiq ko'chalar soni (boshlang'ich; admin panelda o'zgartiriladi)
FREE_POOL_MAX = 350
NEWBIE_SHIELD_H = 48              # yangi o'yinchi himoyasi (o'zi hujum qilsa tugaydi)
CAPTURE_SHIELD_MIN = 2           # qo'lga olingan ko'cha tinchligi
SERIOUS_ATTACK = 0.3              # himoya kuchining 30% idan zaif hujum qaytarilsa, tinchlik va obro' berilmaydi
DEFENDED_SHIELD_MIN = 2          # qaytarilgan hujumdan keyingi tinchlik
COMEBACK_WAIT_H = 24              # hududsiz qolgan to'da shuncha soatdan keyin yangi ko'cha oladi
COMEBACK_COOLDOWN_H = 72
CAPTAINS_MAX = 4                  # qo'mondon oladigan eng ko'p kapitan
TZ_OFFSET = 5 * 3600              # Toshkent vaqti

# --- Razvedka 🕵️ ----------------------------------------------------------
# ok — ma'lumot olish ehtimoli (himoyasiz ko'chada), qolgani — ushlanish. Himoya kuchaygan sari ok kamayadi (SPY_SHIFT gacha).
SPIES = {
    "own": {"title": "🎒 O'z odamim", "btn": "🎒 O'z odamim", "price": 500, "ok": 60},
    "pro": {"title": "🥷 Maxsus ko'cha josusi", "btn": "🥷 Maxsus", "price": 1000, "ok": 80},
}
SPY_SHIFT = 35                    # eng kuchli himoyada ehtimol shuncha foizga kamayadi
SPY_HALF = 4000                   # himoya kuchi shuncha bo'lsa, SPY_SHIFT ning yarmi
SPY_WEAKEN = {"own": (10, 40), "pro": (40, 80)}   # muvaffaqiyatli razvedka: egasi himoyasini shuncha foizga zaiflashtiradi
SPY_WEAKEN_SEC = 3600             # zaiflashish 1 soat davom etadi
SPY_DEATH = 0.65                  # ushlangan o'z odamingiz o'ladi; qolganida jarohatlanib qochadi

# --- Festivallar 🏮 (kuniga 3 marta, Toshkent vaqti) -----------------------
FESTIVALS = {"m": ("🌅 Tonggi bozor festivali", 8, 9), "d": ("🍜 Tushlik festivali", 13, 14), "e": ("🏮 Kechki chiroqlar festivali", 19, 20)}
FEST_YUAN, FEST_FOOD, FEST_XP = (30, 68), (40, 90), 10

# --- Ko'cha sarguzashti 🌃 va tungi poyga 🏁 -------------------------------
STREET_PAY = 1.5                  # sarguzasht pul mukofoti ko'paytmasi (jarimaga tegmaydi)
ENERGY_MAX = 12
ENERGY_MIN = 8                    # har 8 daqiqada 1 ta kuch tiklanadi
RACE_DAILY = 5
RACE_FEE = 30
RACE_PRIZES = (135, 75, 45, 0)     # 1–4-o'rin

# --- Mashg'ulot -----------------------------------------------------------
TRAIN_COST = {1: 250, 2: 1000, 3: 3000, 4: 7500, 5: 15000}
TRAIN_BONUS = {0: 0, 1: 3, 2: 6, 3: 9, 4: 12, 5: 15}      # darajadagi jami qo'shimcha, % (ko'pi bilan 15)
TRAINS = {"atk": ("👊 Zarba", "a'zolar zarbasi"), "def": ("🛡 Chidam", "a'zolar sog'lig'i")}

# --- Ishlar (sardor yigitlarini ishga jo'natadi) --------------------------
MISSIONS = {      # btn — tugmadagi qisqa nomi (uchtasi yonma-yon sig'ishi uchun)
    "kuryer":  {"title": "📦 Kuryerlik", "btn": "📦 Kuryerlik", "n": 2, "min": 30,  "yuan": (15, 23),   "food": 0,   "xp": 5,  "level": 1},
    "ramen":   {"title": "🍜 Ramenxonada yordam", "btn": "🍜 Ramen", "n": 3, "min": 60,  "yuan": (23, 30),   "food": 60,  "xp": 8,  "level": 1},
    "ombor":   {"title": "🏭 Omborni qo'riqlash", "btn": "🏭 Ombor", "n": 4, "min": 120, "yuan": (45, 60), "food": 50,  "xp": 14, "level": 2},
    "ustaxona": {"title": "🔧 Moto ustaxona", "btn": "🔧 Ustaxona", "n": 4, "min": 180, "yuan": (75, 90), "food": 0,   "xp": 18, "level": 4},
    "karvon":  {"title": "🚚 Yuk karvoni", "btn": "🚚 Karvon", "n": 6, "min": 240, "yuan": (105, 135), "food": 100, "xp": 26, "level": 6},
    "baliq":   {"title": "🐟 Baliq bozori", "btn": "🐟 Baliq", "n": 3, "min": 45,  "yuan": (15, 30),   "food": 40,  "xp": 7,  "level": 2},
    "konsert": {"title": "🎤 Konsert qo'riqchisi", "btn": "🎤 Konsert", "n": 5, "min": 90, "yuan": (45, 60), "food": 0,   "xp": 14, "level": 5},
    "mehmon":  {"title": "🏨 Mehmonxona", "btn": "🏨 Mehmon", "n": 5, "min": 150, "yuan": (75, 90), "food": 80,  "xp": 20, "level": 8},
    "port":    {"title": "⚓️ Port yuklari", "btn": "⚓️ Port", "n": 8, "min": 300, "yuan": (150, 188), "food": 150, "xp": 34, "level": 10},
    "film":    {"title": "🎬 Kinoda kaskadyorlik", "btn": "🎬 Kino", "n": 6, "min": 120, "yuan": (90, 120), "food": 0,  "xp": 22, "level": 13},
    "tungi":   {"title": "🌙 Tungi smena", "btn": "🌙 Smena", "n": 6, "min": 480, "yuan": (158, 195), "food": 200, "xp": 40, "level": 3},
}
MISSION_ORDER = ["kuryer", "ramen", "baliq", "ombor", "tungi", "ustaxona", "konsert", "karvon", "mehmon", "port", "film"]
MISSION_DAILY = 5                 # har bir ish turidan kuniga (Toshkent vaqti) ko'pi bilan shuncha marta
MISSION_SUCCESS = 0.90            # omadsizlikda haqning 40% i beriladi
MISSION_SLOTS = [(1, 1), (5, 2), (12, 3), (25, 4)]   # (daraja, nechta ish bir vaqtda)

# --- Arena (urush yopiq paytda ham, yo'qotishsiz) ------------------------
ARENA_DAILY = 6
ARENA_SQUAD = 10
ARENA_WIN = (38, 15)              # (yuan, obro')
ARENA_LOSE = (12, 5)

# --- Tokio Doni -----------------------------------------------------------
DON_STREET = ("Shibuya", "Shibuya chorrahasi")   # Tokioning eng mashhur joyi — Don hududi
DON_INCOME = 270                  # Don hududining soatlik daromadi (¥)
DON_MIN_PLAYERS = 3               # shuncha faol to'da bo'lsa, birinchi Don tayinlanadi
DON_INACTIVE_DAYS = 3             # Don shuncha kun kirmasa, taxt eng kuchli to'daga o'tadi
DON_START_DELAY_H = 48            # yangi mavsumda birinchi Don shuncha soatdan keyin aniqlanadi
DON_DECREE_H = 24                 # farmon chiqarish oralig'i
# Haqiqiy Don: Don hududini ketma-ket shuncha urush kunida va shuncha sutkada bir daqiqaga ham boy bermagan sardor (Toshkent vaqti)
REAL_DON_WARS = 3                 # bir kunda necha marta ochilsa ham bitta urush kuni
REAL_DON_DAYS = 6
TRIBUTE = 0                       # darbarlik: har kuni 1 marta qo'ldagi pulning shuncha ulushi (0 — olinmaydi, 0.01 — 1%)
TRIBUTE_PEOPLE = 100              # ko'pi bilan shuncha odamdan
TRIBUTE_ACTIVE_DAYS = 7           # shuncha kundan beri kirmaganlardan olinmaydi
TRIBUTE_HOUR = 12                 # Toshkent vaqti bilan soat

# --- Bosqin (boshqa shahar Doni Tokioga bostirib keladi) ------------------
INVADERS = [("Kioto", "Don Murasame"), ("Osaka", "Don Gorohachi"), ("Nagoya", "Don Takeshiro"), ("Sapporo", "Don Yukimaru"),
            ("Fukuoka", "Don Hayabusa"), ("Yokohama", "Don Isonami"), ("Kobe", "Don Kagetora"), ("Xirosima", "Don Homura")]
INV_FIGHT_SEC = 3600              # chegaradagi jang shuncha davom etadi (📖 saga.py hikoyasi bilan)
INV_OPEN_SEC = 1800               # shundan birinchi shuncha soniyasida odam yuborsa bo'ladi, keyin chegara yopilib, hal qiluvchi jang boshlanadi
# dushman odamlarining kuchi = faol to'dalar kuchining ulushi (uchlikdan tashqari, qiyinlik 130% da yana × 1.3). Haqiqiy qatnashuvga moslangan: 76 ta to'da odamining yarmini
# yuborsa, o'rtachada shahar taxminan teng urishadi; ko'proq yuborilsa yutadi
INV_LEVELS = {"1": ("🟢 Oson", 0.10), "2": ("🟡 O'rtacha", 0.14), "3": ("🔴 Og'ir", 0.19)}
INV_AUTO = (3, "2")               # shanba kungi avtomatik bosqin (admin yoqsa): necha soat yig'ilish, qaysi daraja
INV_MIN = 20                      # dushman soni kamida
INV_MAX = 5000                    # admin bitta turdan ko'pi bilan shuncha yubora oladi
INV_HOURS = (10 / 60, 0.5, 1, 2, 3, 6, 12, 24)                 # yig'ilish vaqti tanlovi, soat
INV_STREET_PICK = (-1, -10, -25, -75, -100, 0)                      # ko'chalarga hujum: -1 — INV_STREETS bo'yicha, -75 — 75% iga, 0 — tegilmaydi
INV_HOME_PART = 0.7               # chegarani yorib o'tgan dushmanning shuncha qismi uylarga, qolgani ko'chalarga boradi
INV_HQ_PART = 0.3                 # chegarani yorib o'tgan dushmanning shuncha qismi Don hududiga boradi va qo'riqchilari bilan urishadi
INV_SURPRISE = 0.5                # uyda o'tirganlar jangga tayyor emas: kuchining shuncha qismi bilan urishadi
INV_HELPED = 0.5                  # chegaraga odam yuborgan to'daning uyiga shuncha baravar kam dushman boradi
INV_XP = (60, 20)                 # bosqinda chegarada turganlarga obro': yutsa, yutqazsa
INV_UNDO_DAYS = 10                # shuncha kungacha bo'lgan oxirgi bosqin oqibatini qaytarish mumkin
INV_KEEP = 4                      # uylarga hujumda to'dada kamida shuncha odam qoladi
INV_MIX = {"talaba": 0.35, "bezori": 0.30, "mopedchi": 0.15, "kaltakchi": 0.20}
INV_DEATH_MIN = 0.40              # chegarada yutganda ham kamida shuncha ulush halok bo'ladi
INV_DEATH_BIG = 0.35              # ko'p kuch yuborganning yo'qotish foizi qanchalik yuqori (0 — hammada bir xil)
INV_DEATH_CAP = 0.70              # talofat shundan kam bo'lsa, bitta to'da ko'pi bilan shuncha ulushini yo'qotadi
INV_POOL_PER_POWER = 1.5          # g'alaba o'ljasi (¥) = dushman kuchi × 1.5, lekin
INV_POOL_MAX = 400_000            # hammaga jami ko'pi bilan shuncha: shaharda pul qadri tushib ketmasin
INV_LOOT = 0.15                   # mag'lubiyatda har to'daning naqd pulidan
INV_DAMAGE = (20, 40)             # mag'lubiyatda ko'chalar zarari: (yordam berganlar, bermaganlar)
INV_GARRISON = 0.30               # yengilsak, bosqinchi Don Shibuya chorrahasiga shahardagi hamma odamning shuncha qismicha qo'riqchi qo'yadi
# admin har bosqinda o'zgartira oladigan foizlar: (nomi, odatdagisi, eng kami, eng ko'pi, qadami, izohi)
INV_TUNE = {
    "atk": ("⚔️ Zarbasi", 100, 25, 400, 25, "har bir dushmanning zarbasi, odatdagiga nisbatan"),
    "hp": ("❤️ Chidami", 100, 25, 400, 25, "har bir dushmanning joni, odatdagiga nisbatan"),
    "dead": ("☠️ Talofat", round(INV_DEATH_MIN * 100), 10, 90, 10, "chegaradagi odamlarimizning kamida shuncha qismi halok bo'ladi, yutsak ham"),
    "cut": ("💸 Talash", round(INV_LOOT * 100), 5, 100, 5, "har kimning qo'lidagi pulidan (seyf va bankdagiga tegmaydi)"),
    "dmg": ("🏚 Vayrona", INV_DAMAGE[1], 0, 100, 10, "har bir ko'chaga yetadigan zarar, yordam berganlarnikiga yarmi"),
    "homep": ("🏠 Uylarga", round(INV_HOME_PART * 100), 10, 90, 10, "yorib o'tganlarning uylarga boradigan qismi, qolgani ko'chalarga"),
    "hqp": ("🎩 Taxtga", round(INV_HQ_PART * 100), 10, 90, 10, "yorib o'tganlarning avval Shibuyaga boradigan qismi"),
    "gar": ("🛡 Garnizon", round(INV_GARRISON * 100), 5, 100, 5, "taxtni olsa qo'yadigan qo'riqchisi, shahar odamlariga nisbatan"),
}
INV_STREETS = 0.50                # mag'lubiyatda hujum qilinadigan ko'chalarning odatdagi ulushi (bitta ko'chasi borlarga tegilmaydi)

# --- yordamchi admin ochadigan promokod (bosh adminda chegara yo'q)
PROMO_HELPER = (1000, 1000, 100)  # bitta kodda ko'pi bilan: bir kishiga yuan, oziq va necha kishiga
PROMO_HELPER_DAY = 2              # 24 soatda nechta kod
GIFT_HELPER = (3000, 3000, 20)    # «Sovg'a berish» vazifasidagi yordamchi 24 soatda ko'pi bilan: yuan, oziq, odam
# --- kazino (casino.py)
CASINO_DAILY = 5                 # kuniga necha marta tikish mumkin
CASINO_STAKES = (100, 200, 300, 500, 700, 1000)
# --- o'yinli sovg'a (giveaway.py)
GIFT_HOURS = (6, 12, 24, 46)      # muddati; 47 soatdan oshsa, Telegram xabarni o'chirishga ruxsat bermaydi
GIFT_ALIKE_MAX = 3               # ko'rinishi bir xil telefon shundan ko'p odamda bo'lsa, shubha qilinmaydi: keng tarqalgan model
GIFT_MAIN_GAP = 0.7                # ikkinchi akkaunt obro'si birinchisinikining shuncha qismidan ko'p bo'lsa, qaysi biri asosiyligi aytilmaydi
# --- Kisaki 🐍 (kisaki.py): kuchlilarga yashirin yordam, Donga fitna va xiyonat ------
KIS_ACTIVE_DAYS = 3               # shuncha kundan beri kirmaganlarga taklif bormaydi
KIS_OFFER_H = 12                  # taklif shuncha soat turadi, keyin navbatdagi kuchliga yuboriladi
KIS_GATHER_H = 24                 # sherik to'lmasa ham shuncha soatdan keyin borlari bilan boshlaydi
KIS_PARTS, KIS_GAP_H = 3, 4       # odam va pul necha marta va necha soat oralatib beriladi
KIS_BIKE = "eski"                 # har yuk bilan mopedchidan boshqa har odamga bittadan shu mototsikl sovg'a. Hikoya tugaganda olib ketadi
KIS_PREP_MIN = 10                 # reja tarqatilgach, zarbagacha
KIS_HQ_MIN, KIS_WAVE_MIN = 10, 9  # ko'chalardan keyin Shibuyaga birinchi to'lqin va to'lqinlar orasi (yo'l 5 + jang 3 daqiqa: sheriklar bir-biri bilan urishib qolmasin)
KIS_SEEN_DAYS = 28                # shuncha kun ichida taklif olganlar navbatning oxirida turadi: har hafta boshqa odamlar
KIS_HOURS = (10, 22)              # haftalik hikoyada takliflar Toshkent vaqti bilan shu soatlar orasida boradi
KIS_SLOW_GAP_H = (2, 5)           # haftalik hikoyada takliflar bittadan, shuncha soat oralatib yuboriladi
KIS_SLOW_H, KIS_SLOW_MAX_H = 60, 120    # haftalik hikoyada sherik to'lmasa ham boshlash va hech kim rozi bo'lmasa to'xtash vaqti
KIS_BYE_SEC = 60                  # javobdan keyin taklif xabari shuncha soniyada o'chadi
KIS_KEEP_MIN = 30                 # boshqa maxfiy xabarlar shuncha daqiqa turadi
KIS_PAY_MIN = 11                  # avval rad etganlarga zarba, shuncha daqiqadan keyin Donga (yo'l 5 + jang 3 daqiqa, 2 daqiqa javob)
KIS_BLUFF = 2                     # aldoq hujumda egasiga odam soni shuncha barobar qilib aytiladi (bitta ko'cha), qolgan hujumlar sukutda
KIS_PAY_PART = 1 / 3              # rad etganga sherikning uydagi odamlaridan shuncha qismi boradi
KIS_FORCE_MIN, KIS_RETRY_MIN = 2, 10    # signaldan keyin shuncha kutib, sherik o'rniga Kisaki o'zi hujum boshlaydi; odam bo'shamasa, shuncha urinib ko'radi
KIS_LAST_MIN = 25                 # oxirgi signaldan keyin shuncha kutiladi
KIS_MASKS = ("Qora Niqob", "Tungi Qarg'alar", "Kumush Ilon", "Qizil Chayon", "Kulrang Tuman", "Sovuq Po'lat", "Soyasizlar", "Tosh Mushtlar", "Jim Ko'cha", "Yarim Tun",
             "Temir Zanjir", "Qora Yomg'ir", "Singan Oyna", "Ko'k Alanga", "Begona Izlar", "Oxirgi Bekat")      # Donga hujumda sherikning haqiqiy to'da nomi o'rniga
KIS_TRIES = 3                     # Don shuncha urushda turib bersa, Kisaki qochadi
KIS_BETRAY_MIN = 10               # yangi Don taxtda shuncha o'tiradi
KIS_TURN = 0.25                   # xiyonatda har sherikning o'z odamlaridan shuncha qismi Kisaki tomonga o'tib, chorrahani qo'riqlaydi
# rejalari (schemes.py)
KIS_POWER = 1.0                   # sheriklarga beradigan va taxtga yig'adigan odamlari soni shuncha barobar (🎛 Qoidalar → Qiyinlik)
KIS_DAYS = (0, 1, 2, 3)           # haftalik hikoya shu kunlardan birida boshlanadi (0 — dushanba): taxt uchun kurash ham, uni qaytarib olish ham shu haftaga sig'adi
KIS_EDGE, KIS_HOPE = 1.3, 0.9     # taxtga himoyadan shuncha barobar kuchli guruh boradi; hammasi birga ham shunga yetmasa, taxtga tegmaydi
KIS_STREET_EDGE, KIS_WALL = 1.25, 1.5       # ko'chaga shuncha barobar ustun guruh yuboriladi; to'siqning bitta HP si qancha kuchga teng
KIS_SHARES = (0.15, 0.25, 0.35, 0.5, 0.65, 0.8, 1)       # bitta vazifaga sherikning uydagi odamidan qancha ulushi boradi
KIS_FEINT, KIS_FEINT_MIN = 0.15, 6       # aldoq ko'chaga boradigan ulush; taxtga zarba undan shuncha daqiqa keyin: Don odamini o'sha yerga jo'natib ulgursin
KIS_STRIKE_MIN = 45               # zarba urush tugashiga kamida shuncha daqiqa qolganda boshlanadi
KIS_AGAIN_MIN, KIS_AGAIN_PREP, KIS_AGAIN = 22, 2, 1.0      # ikkinchi zarba: kamida shuncha daqiqa qolsa; tayyorgarligi; har sherikka ko'pi bilan qo'shimcha odam (bergan odamining ulushi)
KIS_EXTRA = 0.5                   # taxtga kuch yetmasa, zarba oldidan har sherikka bergan odamining shuncha ulushigacha qo'shadi (har urinishda chegara shuncha oshadi)
KIS_BRIBES, KIS_BRIBE_H, KIS_BRIBE = 2, 3, (1500, 5000)      # nechta ittifoqdoshga pora; yarmi — uning shuncha soatlik daromadi, lekin shu oraliqda
KIS_BRIBE_MIN, KIS_LOYAL_XP = 5, 30       # pora olgan sardor urush boshidan shuncha daqiqada Donning hududidan yigitlarini qaytaradi; poraxo'rni Donga aytganga obro'
KIS_BAITS, KIS_TIES = 2, 3        # Donning nechta ko'chasiga aldamchi bezorilar chiqadi; nechta ittifoqdoshi band qilinadi
KIS_RAID, KIS_RAID_EDGE = (12, 120), 1.25     # bitta guruhda necha kishi; qo'riqchilardan shuncha barobar kuchli
KIS_WEAK, KIS_AWAY, KIS_ASLEEP_MIN = 0.7, 0.5, 15     # qulay payt: taxt himoyasi shunchasiga tushdi, Don odamining shunchasi uyida yo'q yoki Don shuncha daqiqa kirmadi
KIS_BACK, KIS_BACK_MAX = 0.3, 6          # taxtdagi Kisakining qasosi: hujumchi yuborgan kuchning shuncha qismi uning ko'chasiga boradi; bir urushda ko'pi bilan
KIS_ADD = {"kaltakchi": 0.6, "mopedchi": 0.4}         # admin taxtdagi Kisakiga qo'shadigan odam qaysi turdan
# taxtdagi Kisakining hiylasi (pawns.py): urush kuni o'rtancha sardorlarni aldaydi. Takliflar urushdan necha soat oldin boshlanadi va yopiladi, hammasi urush boshidan necha soatda tugaydi
PAWN_LEAD_H, PAWN_STOP_H, PAWN_END_H = 6, 2, 2
PAWN_OFFERS, PAWN_MOST = 10, 5    # nechta odamga yozadi va ko'pi bilan nechtasi kiradi
PAWN_LAST_MIN = 30                # oxirgi taklif yopilishdan shuncha oldin boradi
PAWN_ACTIVE_H = 24                # shuncha soat ichida kirganlar orasidan
PAWN_RANK = (0.15, 0.45)          # kuch bo'yicha o'rni: eng kuchli 15% ham, quyi yarmi ham emas
PAWN_UNITS = {"mopedchi": 50, "kaltakchi": 20}        # har kaltakchiga bittadan kuchli mototsikl ham
PAWN_MIN = 10                     # uyda shundan kam Kisaki odami qolsa, buyruq bormaydi
PAWN_FORCE_MIN, PAWN_IDLE_MIN, PAWN_BETRAY_MIN = 3, 45, 85      # buyruqqa qancha kutadi; taxtga hech kim hujum qilmasa, urush boshidan shuncha daqiqada kuchlilarga yuboradi; qachon aldaydi
PAWN_FOE_MAX = 2                  # bitta dushmanga ko'pi bilan shuncha zarba
PAWN_LOCALS = {"bezori": 50}      # sherik egallagan ko'cha egasiz bo'lib, shu mahalliy to'da qo'riqiga o'tadi
KIS_THRONE_PART, KIS_THRONE_MIN = 0.15, 60      # o'z odamlariga qo'shimcha yig'adigani: shahar odamlarining shuncha ulushicha, kamida shuncha

# --- Mavsum ---------------------------------------------------------------
SEASON_DAYS = 30                  # admin boshqacha belgilamagan mavsum necha kun davom etadi (tugagach top 10 o'zi aniqlanadi)
SEASON_NEXT_DAYS = 45             # keyingi mavsumni rejalash sahifasidagi boshlang'ich taklif
SEASON_AHEAD = 60                 # yangi mavsum boshlanishini ko'pi bilan shuncha kun oldinga belgilasa bo'ladi
SEASON_TERR = 200                 # mavsum ochkosi = obro' + kuch/5 + har ko'cha uchun 200 + Don uchun 1000
SEASON_POWER_DIV = 5
SEASON_DON = 1000
SEASON_VIP_DAYS = (14, 7, 3)      # 1-2-3-o'rin chempionlariga VIP kunlar

# --- Daraja (obro') -------------------------------------------------------
TITLES = [(1, "Yangi bola"), (3, "Ko'cha bolasi"), (5, "Mahalla jangchisi"), (8, "Tun chavandozi"),
          (12, "Tuman qo'rqinchi"), (16, "Shahar soyasi"), (20, "Temir sardor"), (30, "Tokio afsonasi"),
          (45, "Yer osti hukmdori"), (60, "Tokio imperatori")]
MAX_PLAYER_LEVEL = 60             # o'yinchi darajasining yuqori chegarasi
LEVEL_STEEP_FROM = 20             # shu darajadan keyin har daraja uchun obro' tezroq talab qilinadi
LEVEL_REWARD = 20                 # yangi daraja mukofoti = 20 ¥ × daraja (ko'pi bilan 300)
LEVEL_REWARD_MAX = 300

# --- Kunlik sovg'a (7 kunlik halqa) ---------------------------------------
LOGIN_GIFTS = [(45, 50), (60, 60), (75, 80), (90, 100), (113, 120), (135, 150), (225, 250)]

# --- Vazifalar ------------------------------------------------------------
# kalit: (hodisa, maqsad, matn, yuan, oziq, obro')
DAILY_EASY = {
    "collect2": ("collect", 2, "💴 Daromadni 2 marta yig'ing", 38, 40, 15),
    "guard5": ("guard", 5, "🛡 Qo'riqqa 5 kishi yuboring", 38, 40, 15),
    "mission1": ("mission", 1, "💼 1 ta ishni yakunlang", 38, 40, 15),
    "arena2": ("arena", 2, "🥊 Arenada 2 marta jang qiling", 38, 40, 15),
    "trade1": ("trade", 1, "🍙 Oziq bozorida savdo qiling", 30, 40, 10),
    "gift1": ("gift", 1, "🎁 Kunlik sovg'ani oling", 23, 40, 10),
    "street5": ("street", 5, "🌃 5 ta ko'cha sarguzashtiga chiqing", 38, 40, 15),
    "race1": ("race", 1, "🏁 1 ta tungi poygada qatnashing", 38, 40, 15),
    "fest1": ("festival", 1, "🏮 Festivalga boring (ertalab, tushda yoki kechqurun)", 30, 60, 15),
}
DAILY_MID = {
    "earn500": ("earn", 60, "💰 Hududlardan 60 ¥ yig'ing", 60, 60, 25),
    "mission3": ("mission", 3, "💼 3 ta ishni yakunlang", 75, 60, 25),
    "recruit2": ("recruit", 2, "👥 To'daga 2 kishi yollang", 68, 60, 25),
    "awin2": ("arena_win", 2, "🥊 Arenada 2 marta yuting", 68, 60, 25),
    "street12": ("street", 12, "🌃 12 ta ko'cha sarguzashtiga chiqing", 68, 60, 25),
    "race3": ("race", 3, "🏁 3 ta tungi poygada qatnashing", 68, 60, 25),
    "spy1": ("spy", 1, "🕵️ Razvedkaga josus yuboring", 90, 60, 25),
    "fest2": ("festival", 2, "🏮 Bugun 2 ta festivalda bo'ling", 60, 80, 25),
    "build1": ("build", 1, "🏗 Biror narsa quring: ko'cha, to'siq, palata, ta'mir yoki mashg'ulot", 75, 60, 25),
}
DAILY_HARD = {
    "mission5": ("mission", 5, "💼 5 ta ishni yakunlang", 120, 100, 40),
    "earn1000": ("earn", 120, "💰 Hududlardan 120 ¥ yig'ing", 105, 100, 40),
    "awin4": ("arena_win", 4, "🥊 Arenada 4 marta yuting", 120, 100, 40),
    "recruit4": ("recruit", 4, "👥 To'daga 4 kishi yollang", 120, 100, 40),
    "street25": ("street", 25, "🌃 25 ta ko'cha sarguzashtiga chiqing", 120, 100, 40),
    "rwin2": ("race_win", 2, "🏁 2 ta poygada 1-o'rinni oling", 120, 100, 40),
    "fest3": ("festival", 3, "🏮 Bugungi 3 ta festivalning hammasida bo'ling", 105, 120, 40),
    "guard20": ("guard", 20, "🛡 Qo'riqqa 20 kishi yuboring", 98, 150, 40),
}
DAILY_WAR = {
    "attack1": ("attack", 1, "🏍 Urushda hujumga chiqing", 90, 100, 40),
    "bwin1": ("battle_win", 1, "🏆 Bitta jangda yuting", 135, 100, 60),
}
DAILY_PICK = (2, 3, 3)            # har kuni: qiyin, o'rtacha, oson vazifalar soni
CHEST_NEED = 5                    # 8 vazifadan nechtasi bajarilsa kunlik sandiq ochiladi
CHEST = (120, 150, 50)            # yuan, oziq, obro'
CHEST2 = (180, 250, 80)           # 8 tasining hammasi — oltin sandiq
WEEKLY = {
    "collect10": ("collect", 10, "💴 Daromadni 10 marta yig'ing", 135, 150, 60),
    "mission12": ("mission", 12, "💼 12 ta ishni yakunlang", 180, 200, 80),
    "quest20": ("quest", 20, "📋 20 ta kunlik vazifani bajaring", 270, 300, 120),
    "awin10": ("arena_win", 10, "🥊 Arenada 10 marta yuting", 180, 150, 80),
    "guard30": ("guard", 30, "🛡 Qo'riqqa 30 kishi yuboring", 135, 300, 60),
    "attack3": ("attack", 3, "🏍 Urushda 3 marta hujumga chiqing", 180, 200, 80),
    "bwin2": ("battle_win", 2, "🏆 2 ta jangda yuting", 225, 200, 100),
    "street80": ("street", 80, "🌃 80 ta ko'cha sarguzashti", 225, 200, 100),
    "race12": ("race", 12, "🏁 12 ta tungi poyga", 180, 150, 80),
    "spy4": ("spy", 4, "🕵️ 4 marta razvedka qiling", 225, 150, 70),
    "fest10": ("festival", 10, "🏮 10 ta festivalda bo'ling", 158, 250, 70),
    "build5": ("build", 5, "🏗 5 marta quring yoki ta'mirlang", 180, 150, 70),
}
# Umrbod vazifalar: hodisa -> (nom, 4 bosqich maqsadi)
CAREER = {
    "collect": ("💴 G'aznachi — daromad yig'ish", (10, 50, 200, 500)),
    "earn": ("💰 Boyvachcha — hududlardan ¥ yig'ish", (2000, 10000, 50000, 200000)),
    "mission": ("💼 Mehnatkash — ishlarni yakunlash", (5, 25, 100, 300)),
    "recruit": ("👥 Yetakchi — odam yollash", (5, 20, 60, 150)),
    "guard": ("🛡 Posbon — qo'riqqa odam yuborish", (20, 100, 500, 1500)),
    "build": ("🏗 Quruvchi — qurish va ta'mirlash", (3, 15, 40, 80)),
    "train": ("🏋️ Murabbiy — mashg'ulot darajalari", (1, 4, 7, 10)),
    "attack": ("🏍 Bosqinchi — hujumga chiqish", (1, 10, 50, 150)),
    "battle_win": ("🏆 G'olib — jangda yutish", (1, 10, 40, 120)),
    "capture": ("🏴 Istilochi — ko'cha egallash", (1, 5, 20, 60)),
    "defend": ("🧱 Qal'a — hujumni qaytarish", (1, 10, 30, 80)),
    "help": ("🤝 Sodiq do'st — ittifoqdoshni himoya qilish", (1, 5, 20, 50)),
    "arena_win": ("🥊 Arena sheri — arenada yutish", (5, 30, 120, 400)),
    "border": ("🛡 Chegara posboni — bosqinga qarshi jang", (1, 5, 15, 40)),
    "kill": ("☠️ Qahr — jangda dushmanni safdan chiqarish", (10, 100, 500, 2000)),
    "street": ("🌃 Tun bolasi — ko'cha sarguzashtlari", (20, 150, 600, 2000)),
    "race_win": ("🏁 Chavandoz — poygada 1-o'rin", (3, 20, 80, 250)),
    "spy": ("🕵️ Soya — razvedkaga josus yuborish", (3, 20, 60, 150)),
    "spy_caught": ("🔦 Sergak — begona josusni ushlash", (1, 8, 30, 80)),
    "festival": ("🏮 Bayram ishqibozi — festivallar", (5, 30, 120, 300)),
    "quiz": ("🧠 Bilimdon — quizda to'g'ri javob", (5, 40, 150, 500)),
    "quest": ("📋 Vazifachi — kunlik vazifalar", (10, 60, 200, 600)),
    "invite": ("📨 Elchi — do'st taklif qilish", (1, 3, 10, 25)),
}
if not ALLIANCE_ON:
    CAREER.pop("help")
CAREER_REWARDS = [(150, 100, 50), (450, 300, 120), (1200, 700, 300), (3000, 1500, 800)]

# --- Taklif ---------------------------------------------------------------
REF_LEVEL = 3                     # do'st shu darajaga chiqqach mukofot beriladi (soxta akkauntlarga qarshi)
REF_REWARD = (300, 150)
REF_WELCOME = 300
REF_ACTIVE_DAYS = 3               # admin sahifasida: shuncha kun ichida o'ynagan do'st faol hisoblanadi

# --- Haftalik reyting mukofoti (dushanba 00:00) ---------------------------
WEEK_PRIZES = [1500, 1050, 750] + [300] * 7

# ---------------------------------------------------------------- VIP (kartaga to'lov + admin tasdig'i)
# Yigit, 1-toifa ko'cha va himoya faqat Oltin packda.
VIP_INCOME_BONUS = 0.15   # VIP: hududlardan +15% yuan va oziq
VIP_CAP_HOURS = 24        # VIP: daromad 12 emas, 24 soatgacha to'planadi
VIP_DAILY_YUAN = 200      # VIP: kunlik sovg'a
VIP_DAILY_FOOD = 200
VIP_TITLES = ["🐉 Ajdaho", "🌑 Tun hukmdori", "⚡ Chaqmoq", "🐺 Yolg'iz bo'ri", "👹 Iblis", "🗡 Soya qotili",
              "🔥 Olovli musht", "🌸 Sakura egasi", "🏍 Yo'l qiroli", "🦅 Osmon lochini", "💀 O'lim elchisi", "💎 Oltin afsona"]
MEDIA_VIDEO_SEC = 60     # profil videosi ko'pi bilan shuncha soniya
RENAME_PRICE = 500       # nom almashtirish narxi (VIP obunada bepul, packlarda 1 martalik)
MOTTO_LEN = (3, 80)      # sardor shiorining uzunligi, belgi
RENAME_VIP_HOURS = 24    # VIP obunada bepul almashtirish oralig'i
# Boshlang'ich profil belgilari. Keyin ro'yxatni admin yuritadi: /admin → 🎭 Profil belgilari
VIP_BADGES = ["👑", "🔥", "⚡", "🐉", "🐺", "🦅", "🌸", "💀", "🗡", "🎭"]

# VIP kun faqat VIP obunada; media_days — profil rasmi/videosi necha kun turadi
# Qoida: qimmatroq pack shu pulga olinadigan arzonlarining har qanday to'plamidan ko'proq beradi (yen, oziq, palata).
# Tarkibni o'zgartirsangiz, shu qoida buzilmasin: 2 ta Kumush + Boshlang'ich < Oltin, 2 ta Bronza + Boshlang'ich < Kumush.
VIP_PACKS = {
    "start": {"title": "🎒 Boshlang'ich pack", "btn": "🎒 Boshlang'ich", "price": 5000, "about": "yangi boshlaganlar uchun", "once": True,
              "yuan": 1800, "food": 1200, "units": {}, "bikes": {"eski": 3}, "beds": 1, "vip_days": 0,
              "media": None, "renames": 2},
    "bronza": {"title": "🥉 Bronza pack", "btn": "🥉 Bronza", "price": 15000, "about": "pul, oziq va palata",
               "yuan": 3800, "food": 2000, "units": {}, "bikes": {"kocha": 1}, "beds": 3, "vip_days": 0,
               "media": None, "renames": 2},
    "kumush": {"title": "🥈 Kumush pack", "btn": "🥈 Kumush", "price": 35000, "about": "ko'proq pul, mototsikl, profilga rasm",
               "yuan": 9800, "food": 5500, "units": {}, "bikes": {"kocha": 4}, "beds": 8, "vip_days": 0,
               "media": "photo", "media_days": 30, "renames": 3},
    "oltin": {"title": "🥇 Oltin pack", "btn": "🥇 Oltin", "price": 75000, "about": "eng to'lasi: odam, 1-toifa hudud, himoya",
              "yuan": 22000, "food": 12800, "units": {"talaba": 5, "bezori": 5, "mopedchi": 5, "kaltakchi": 5}, "bikes": {"kuchli": 5}, "beds": 18, "vip_days": 0,
              "media": "video", "media_days": 30, "renames": 5, "streets": 1, "shield_h": 48},     # streets — 1-toifa ko'cha
    "vip30": {"title": "👑 VIP obuna — 30 kun", "btn": "👑 VIP obuna", "price": 25000, "about": "ko'proq daromad, kunlik sovg'a, premium emoji",
              "yuan": 3200, "food": 2500, "units": {}, "bikes": {}, "beds": 0, "vip_days": 30,
              "media": "video", "renames": 0, "sub": True},
    "josus": {"title": "🕵️ Josuslar ustasi", "btn": "🕵️ Josuslar", "price": 12000, "about": "maxsus ko'cha josuslari",
              "yuan": 0, "food": 0, "units": {}, "bikes": {}, "beds": 0, "vip_days": 0,
              "media": None, "renames": 0, "spies": 30},      # maxsus ko'cha josusidan shuncha marta bepul yuborish
    "qahramon": {"title": "🎴 Personaj pack", "btn": "🎴 Personaj", "price": 20000, "about": "jangchi personaj, random",
                 "yuan": 0, "food": 2000, "units": {}, "bikes": {}, "beds": 0, "vip_days": 0,
                 "media": None, "renames": 0, "heroes": 1},     # premium personajni shuncha marta aylantirish
    "support": {"title": "🎀 Support girl pack", "btn": "🎀 Support girl", "price": 20000, "about": "yordamchi qiz, random",
                "yuan": 0, "food": 0, "units": {}, "bikes": {}, "beds": 0, "vip_days": 0,
                "media": None, "renames": 0, "girls": 1},      # support girl'ni shuncha marta aylantirish
}
# ♾ cheksiz rejim (boss.py): bosh admin hisobidagi yuan va oziq doim shuncha turadi
BOSS_FULL = 999_999_999
BOSS_PASS = 9999                 # maxsus josus va nom almashtirish
# do'kon sahifasidagi bo'limlar (VIP obuna alohida turadi)
PACK_SHELVES = ("🎁 <b>To'da packlari</b>", ("start", "bronza", "kumush", "oltin")), ("🎯 <b>Maxsus packlar</b>", ("josus", "qahramon", "support"))
# sotuvdan olingan, lekin to'lovi hali tasdiqlanmagan buyurtma bo'lishi mumkin
OLD_PACKS = {
    "qahramon3": {"title": "🎴 Personaj pack ×3", "price": 50000,
                  "yuan": 0, "food": 0, "units": {}, "bikes": {}, "beds": 0, "vip_days": 0,
                  "media": None, "renames": 0, "heroes": 3},
}
ALL_PACKS = VIP_PACKS | OLD_PACKS
# ------------------------------------------------------------------ personajlar 🦸
# unit — qaysi turdagi yigitlarni kuchaytiradi (rare — hamma turni); buffi HERO_BUFF da "base" bo'yicha
# Har personajning emojisi botda boshqa hech qayerda ishlatilmaydi: premium emoji emoji belgisi bo'yicha almashadi (em_t shuni tekshiradi)
HEROES = {
    "takuya": {"name": "Takuya", "emoji": "📘", "pro": False, "rare": False, "base": "student", "unit": "talaba", "line": "Do'stini hech qachon yolg'iz tashlamaydi."},
    "makoto": {"name": "Makoto", "emoji": "🧢", "pro": False, "rare": False, "base": "free", "unit": "bezori", "line": "Ko'p gapiradi, lekin orqaga qaytmaydi."},
    "yamagishi": {"name": "Yamagishi", "emoji": "👓", "pro": False, "rare": False, "base": "free", "unit": "mopedchi", "line": "Tokiodagi hamma to'dani yoddan biladi."},
    "akkun": {"name": "Akkun", "emoji": "✂️", "pro": False, "rare": False, "base": "free", "unit": "kaltakchi", "line": "Do'stlari uchun hammasiga tayyor."},
    "izana": {"name": "Izana", "emoji": "🌘", "pro": True, "rare": False, "base": "hit", "unit": "talaba", "line": "Qo'l ostidagi eng kuchsizni ham askarga aylantiradi."},
    "taiju": {"name": "Taiju", "emoji": "🦍", "pro": True, "rare": False, "base": "wall", "unit": "talaba", "line": "Devordek gavda, temirdek intizom."},
    "baji": {"name": "Baji", "emoji": "🐆", "pro": True, "rare": False, "base": "hit", "unit": "bezori", "line": "Avval uradi, keyin savol beradi."},
    "mitsuya": {"name": "Mitsuya", "emoji": "🧵", "pro": True, "rare": False, "base": "wall", "unit": "bezori", "line": "Sovuqqon va ishonchli: safni ushlab turadi."},
    "hanma": {"name": "Hanma", "emoji": "🃏", "pro": True, "rare": False, "base": "hit", "unit": "mopedchi", "line": "Jang unga o'yin, zerikish esa jazo."},
    "chifuyu": {"name": "Chifuyu", "emoji": "🐈", "pro": True, "rare": False, "base": "wall", "unit": "mopedchi", "line": "Sadoqati po'latdan mustahkam."},
    "kazutora": {"name": "Kazutora", "emoji": "🐅", "pro": True, "rare": False, "base": "hit", "unit": "kaltakchi", "line": "Qo'ng'irog'i jiringlasa, qochishga kech."},
    "kakucho": {"name": "Kakucho", "emoji": "🗿", "pro": True, "rare": False, "base": "wall", "unit": "kaltakchi", "line": "Bergan so'zi uchun oxirigacha turadi."},
    "mikey": {"name": "Mikey", "emoji": "🦁", "pro": True, "rare": True, "base": "rare", "unit": "kaltakchi", "line": "Yengilmas. Bitta tepkisi jangni tugatadi."},
    "draken": {"name": "Draken", "emoji": "🐲", "pro": True, "rare": True, "base": "rare", "unit": "kaltakchi", "line": "To'daning yuragi. Uni yiqitish deyarli imkonsiz."},
    # legendar: o'zi kuchsiz, lekin hamma turdagi yigitlarga eng katta buffni beradi va boshqa personaj yoniga qo'shimcha bo'lib boradi (heroes.legend)
    "takemichi": {"name": "Takemichi", "emoji": "🥹", "pro": True, "rare": False, "legend": True, "base": "legend", "unit": "talaba", "line": "Yig'loq, urisholmaydi. Lekin u turganda hech kim yiqilib qolmaydi."},
}
# 🎀 Support girl'lar (girls.py): jang qilmaydi. Hech biri hududga qo'yilmaydi, butun to'daga ishlaydi, bir turdagilari qo'shiladi.
# income — hamma hududlar daromadi +pct%, save — to'da xarajatlari −pct%, food — to'da yeydigan oziq −pct%.
# pct — eng yuqori darajadagi foizi: 1-darajada uning 1/GIRL_MAX qismidan boshlanadi (girls.pct), shuning uchun pct GIRL_MAX ga bo'linsin.
# w — tushish ulushi (kuchlisi kamroq tushadi). Emojisi botda boshqa hech qayerda ishlatilmaydi: premium emoji qo'yish uchun (em_t tekshiradi)
GIRLS = {
    "hinata": {"name": "Hinata", "emoji": "🌻", "kind": "income", "pct": 5, "w": 30, "line": "Kulib tursa, butun ko'cha jonlanadi."},
    "yuzuha": {"name": "Yuzuha", "emoji": "🍊", "kind": "income", "pct": 10, "w": 20, "line": "Qarzdorlar uni ko'rsa, pulni o'zi olib chiqadi."},
    "emma": {"name": "Emma", "emoji": "💄", "kind": "income", "pct": 15, "w": 10, "line": "Toman qizi: u bor joyda savdo to'xtamaydi."},
    "akane": {"name": "Akane", "emoji": "📒", "kind": "save", "pct": 5, "w": 25, "line": "Har bir yuanni daftarga yozib boradi."},
    "sakurako": {"name": "Sakurako", "emoji": "🧺", "kind": "save", "pct": 10, "w": 15, "line": "Katta oilani kam pul bilan ham to'q tutadi."},
    "yasuda": {"name": "Yasuda", "emoji": "🥟", "kind": "food", "pct": 5, "w": 15, "line": "Oshxonasida bitta guruch donasi ham isrof bo'lmaydi."},
    "haruka": {"name": "Haruka", "emoji": "🍛", "kind": "food", "pct": 10, "w": 10, "line": "Bitta qozon bilan butun ko'chani to'ydiradi."},
    "mio": {"name": "Mio", "emoji": "🥘", "kind": "food", "pct": 15, "w": 5, "line": "Uning ovqatidan keyin hech kim ikkinchi kosa so'ramaydi."},
}
GIRL_SAVES = ("Arzonlashadi: odam yollash, mototsikl, palata, davolash, garov, mashg'ulot, hudud darajasi, ta'mir va to'siq, personaj va support girl kuchaytirish, artefakt.")
GIRL_MAX = 5                            # support girl'ning eng yuqori darajasi
GIRL_UP = 20                            # keyingi daraja narxi = shu × pct × daraja raqami
GIRL_TWIN_YUAN = 5000                   # packdan bor qiz yana tushsa, o'rniga shuncha yuan
# Bosqinchi Donlarning personajlari: faqat bosqinda dushman safida chiqadi, o'yinchiga tushmaydi. Maydonlari HEROES bilan bir xil
INV_HEROES = {
    "zankuro": {"name": "Zankuro", "emoji": "🦂", "rare": True, "base": "rare", "unit": "kaltakchi"},
    "tatsuomi": {"name": "Tatsuomi", "emoji": "🦈", "rare": True, "base": "rare", "unit": "kaltakchi"},
    "ganzo": {"name": "Ganzo", "emoji": "🪨", "rare": False, "base": "wall", "unit": "talaba"},
    "shigure": {"name": "Shigure", "emoji": "☔", "rare": False, "base": "hit", "unit": "bezori"},
    "dogen": {"name": "Dogen", "emoji": "🦏", "rare": True, "base": "rare", "unit": "bezori"},
    "hayate": {"name": "Hayate", "emoji": "🌪", "rare": False, "base": "hit", "unit": "mopedchi"},
    "kirihito": {"name": "Kirihito", "emoji": "❄️", "rare": False, "base": "hit", "unit": "kaltakchi"},
    "kurogane": {"name": "Kurogane", "emoji": "🦾", "rare": True, "base": "rare", "unit": "kaltakchi"},
    # 4-fasl qahramonlari: INV_CREWS dagi shahar jamoalari
    "south": {"name": "South", "emoji": "🦬", "rare": True, "base": "rare", "unit": "kaltakchi"},
    "ran": {"name": "Ran", "emoji": "🪄", "rare": False, "base": "hit", "unit": "bezori"},
    "rindo": {"name": "Rindo", "emoji": "🎧", "rare": False, "base": "wall", "unit": "kaltakchi"},
    "senju": {"name": "Senju", "emoji": "🌺", "rare": True, "base": "rare", "unit": "kaltakchi"},
    "wakasa": {"name": "Wakasa", "emoji": "🦊", "rare": False, "base": "hit", "unit": "mopedchi"},
    "benkei": {"name": "Benkei", "emoji": "🐗", "rare": False, "base": "wall", "unit": "kaltakchi"},
}
# 🔥 Skillar: jang qizigach (biror tomon safining HERO_SKILL_AT qismini yo'qotgach) yonadi va personaj yiqilmaguncha turadi. Butun safiga ta'sir qiladi.
# (nomi, safi zarbasi +%, safi ko'radigan zarar −%, personajning o'z zarbasi necha barobar). O'yinchi personajiniki HERO_SKILL_LEVEL-darajada ochiladi
# Taxtdagi Kisakining o'zi: qo'li kuchsiz, aqli o'tkir, hamma odamini kuchaytiradi. O'yinchiga tushmaydi, statistikasi o'yinda hech qayerda ko'rsatilmaydi
KIS_HERO = {"name": "Kisaki", "emoji": "🐍", "rare": True, "base": "mind", "unit": "kaltakchi"}
HERO_SKILL_AT, HERO_SKILL_LEVEL = 0.05, 5
HERO_SKILLS = {
    "izana": ("Tun hukmi", 10, 3, 2), "baji": ("Qoplon hamlasi", 10, 3, 2), "hanma": ("Telba raqs", 10, 3, 2), "kazutora": ("Yo'lbars changali", 10, 3, 2),
    "taiju": ("Zanjirli devor", 3, 10, 2), "mitsuya": ("Ipak qalqon", 3, 10, 2), "chifuyu": ("Sadoqat qalqoni", 3, 10, 2), "kakucho": ("So'nggi qasam", 3, 10, 2),
    "mikey": ("Yengilmas tepki", 20, 10, 3), "draken": ("Ajdar yuragi", 10, 20, 3),
    "takemichi": ("Taslim bo'lma!", 15, 15, 2),
    # bosqinchilar: skilli butun qo'shiniga ta'sir qiladi, shuning uchun foizi kichikroq (uchtasi birga Tokiodan ~15% ko'p kuch talab qiladi)
    "zankuro": ("Chayon nishi", 9, 3, 3), "tatsuomi": ("Qonli to'lqin", 9, 3, 3), "dogen": ("Temir qo'rg'on", 3, 9, 3), "kurogane": ("Po'lat aura", 6, 6, 3),
    "ganzo": ("Tosh to'siq", 2, 6, 2), "shigure": ("Jala zarbasi", 6, 2, 2), "hayate": ("Bo'ron hamlasi", 6, 2, 2), "kirihito": ("Muz tig'i", 6, 2, 2),
    "south": ("Vahshiy musiqa", 9, 3, 3), "ran": ("Tungi tayoq", 5, 5, 2), "rindo": ("Temir qisqich", 3, 7, 2),
    "senju": ("Chaqmoq sakrash", 9, 3, 3), "wakasa": ("Oq qoplon izi", 5, 5, 2), "benkei": ("Qizil qoya", 3, 7, 2),
}
INV_HERO_STAT = 3                        # ularning har bir ko'rsatkichi shu darajada (eng yuqorisi HERO_STAT_MAX)
INV_TRIO = ("zankuro", "dogen", "kurogane")      # hamma shahar Donlari pulga yollaydigan uchlik: har bosqinda shular keladi
# admin tanlasa, uchlik o'rniga shu shaharning o'z jamoasi keladi (birinchisi — sardori). Ular yollanma emas va yengilmas ham emas
INV_CREWS = {"osaka": {"name": "Osaka jamoasi", "who": 1, "keys": ("south", "ran", "rindo")}, "yokohama": {"name": "Yokohama jamoasi", "who": 5, "keys": ("senju", "wakasa", "benkei")}}
# Uchlik qaysi shart bilan yollangan: admin bosqin tuzayotganda tanlaydi. O'yinchilarga oldindan aytilmaydi: buni jang ko'rsatadi
INV_PACTS = {"border": ("🚧 Faqat chegara", "chegarada oxirigacha urishadi, yutsa ham, yutqazsa ham shaharga kirmay qaytadi, Don uchliksiz davom etadi"),
             "time": ("⏱ Vaqti cheklangan", "jangning yarmida vaqti tugab ketadi, Don chegarada ham, shaharda ham uchliksiz davom etadi"),
             "end": ("🔥 Oxirigacha", "chegaradan o'tsa, Don bilan shaharga kiradi va kuchi yetganicha Don hududigacha urishadi, jarohati har jangda o'zi bilan ketadi")}
INV_WAY = 3                              # «oxirigacha»: chorrahagacha yo'lda eng qattiq qo'riqlangan shuncha ko'chada urishadi
INV_LEADS = (INV_TRIO[0],) + tuple(c["keys"][0] for c in INV_CREWS.values())      # darajasini admin tanlaydigan sardorlar
ZAN_MIGHT = 1.15                         # uchlik sardorining o'z zarbasi va joni shuncha barobar: katta bosqinda o'zi 300 dan ortiq odamni yiqitadi. Buni o'yinchilarga aytmaymiz: botda uning kuchi hech qayerda yozilmaydi
ZAN_RIVALS = ("mikey", "draken")         # faqat shu ikkisi birga, ikkalasining darajasi ham yetsa, uni to'xtata oladi
# base -> (zarba buffi, jon buffi), har biri (boshida %, eng yuqorida %). Eng yuqorisi — yetakchilik to'liq va eng zo'r tumor bilan
HERO_BUFF = {"student": ((2, 6), (2, 6)), "free": ((2, 6), (1, 3)), "hit": ((5, 15), (3, 8)), "wall": ((3, 8), (5, 15)), "rare": ((10, 20), (10, 20)), "legend": ((15, 25), (15, 25))}
HERO_BUFF["mind"] = ((10, 10), (10, 10))
HERO_LEAD_SHARE = 0.60                   # buff o'sishining shuncha qismi yetakchilikdan, qolgani tumordan
HERO_RARE_PCT, HERO_LEGEND_PCT = 2, 1    # har bir rare va legendar personajning tushish ehtimoli, %
HERO_TWIN_YUAN = 10000                   # packdan bor personaj yana tushsa, o'rniga shuncha yuan
# Har personajning o'z ko'rsatkichlari (1-darajada). Bir toifadagilarning umumiy kuchi teng (bepul, premium ≈ 5 ta bepul, rare boshida premiumdan sal kuchli, bosqinda oxirgi darajalarda HERO_PEAK qo'shiladi; bosqinchilarniki alohida), xarakteri har xil (Zankuro bundan mustasno: hammasi hammanikidan baland): biri tez, biri chidamli, biri aqlli
HERO_SELF = {
    "takuya": {"atk": 81, "hp": 960, "def": 55, "agi": 22, "iq": 105},
    "makoto": {"atk": 94, "hp": 900, "def": 45, "agi": 18, "iq": 75},
    "yamagishi": {"atk": 76, "hp": 1080, "def": 45, "agi": 24, "iq": 120},
    "akkun": {"atk": 99, "hp": 820, "def": 50, "agi": 20, "iq": 85},
    "izana": {"atk": 478, "hp": 3320, "def": 70, "agi": 32, "iq": 120},
    "taiju": {"atk": 392, "hp": 4000, "def": 100, "agi": 5, "iq": 90},
    "baji": {"atk": 500, "hp": 3120, "def": 70, "agi": 35, "iq": 80},
    "mitsuya": {"atk": 310, "hp": 5130, "def": 80, "agi": 22, "iq": 125},
    "hanma": {"atk": 455, "hp": 3640, "def": 65, "agi": 30, "iq": 115},
    "chifuyu": {"atk": 293, "hp": 5040, "def": 85, "agi": 30, "iq": 110},
    "kazutora": {"atk": 520, "hp": 3220, "def": 65, "agi": 28, "iq": 85},
    "kakucho": {"atk": 342, "hp": 4600, "def": 90, "agi": 14, "iq": 105},
    "mikey": {"atk": 480, "hp": 4060, "def": 85, "agi": 45, "iq": 115},
    "draken": {"atk": 437, "hp": 4800, "def": 105, "agi": 15, "iq": 120},
    "kisaki": {"atk": 120, "hp": 1600, "def": 50, "agi": 20, "iq": 140},         # KIS_HERO
    "takemichi": {"atk": 140, "hp": 2900, "def": 60, "agi": 15, "iq": 100},      # kuchi bepullardan ~2.3 barobar, premiumning yarmicha: joni ko'p, chidamli
    "zankuro": {"atk": 3500, "hp": 13000, "def": 130, "agi": 80, "iq": 160},
    "tatsuomi": {"atk": 182, "hp": 1730, "def": 60, "agi": 25, "iq": 125},
    "ganzo": {"atk": 119, "hp": 1830, "def": 85, "agi": 5, "iq": 85},
    "shigure": {"atk": 165, "hp": 1410, "def": 50, "agi": 30, "iq": 115},
    "dogen": {"atk": 165, "hp": 1760, "def": 90, "agi": 8, "iq": 105},
    "hayate": {"atk": 165, "hp": 1330, "def": 45, "agi": 45, "iq": 95},
    "kirihito": {"atk": 182, "hp": 1310, "def": 50, "agi": 25, "iq": 130},
    "kurogane": {"atk": 182, "hp": 1620, "def": 70, "agi": 25, "iq": 138},
    "south": {"atk": 198, "hp": 1630, "def": 65, "agi": 15, "iq": 90},
    "ran": {"atk": 173, "hp": 1310, "def": 55, "agi": 28, "iq": 120},
    "rindo": {"atk": 125, "hp": 1750, "def": 70, "agi": 20, "iq": 105},
    "senju": {"atk": 173, "hp": 1660, "def": 55, "agi": 45, "iq": 110},
    "wakasa": {"atk": 165, "hp": 1320, "def": 50, "agi": 40, "iq": 120},
    "benkei": {"atk": 138, "hp": 1610, "def": 80, "agi": 6, "iq": 90},
}
HERO_STATS = {"atk": "⚔️ Zarba", "def": "🛡 Himoya", "hp": "❤️ Chidamlilik", "agi": "💨 Tezlik", "iq": "🧠 IQ", "lead": "📣 Yetakchilik"}
HERO_STAT_MAX = 10
HERO_STEP, HERO_DEF_STEP = 0.08, 6       # har darajada: zarba va chidamlilik +8%, himoya +6
HERO_PEAK = {"mikey": 2, "draken": 2}      # faqat bosqinda (heroes.join raid=True) va o'sgan sari ochiladi: eng yuqori darajada zarbasi va joni yana (1 + shu) barobar. Oddiy urushda ishlamaydi
HERO_AGI_STEP, HERO_IQ_STEP = 3, 3       # har darajada: tezlik va IQ +3. Tezlik — zarbadan qochish: ko'rsatkichning yarmi foizda
# 🧠 IQ: kuchi kam tomonning personaji yutish yo'lini topishi mumkin. Ehtimoli = (o'z IQ si − raqibniki) × HERO_IQ_CHANCE %, ko'pi bilan HERO_IQ_MAX %
HERO_IQ_PLAIN = 80                       # personajsiz safning IQ si
HERO_IQ_CHANCE, HERO_IQ_MAX = 0.7, 35
HERO_IQ_REACH = 0.6                      # kuchi raqibnikining kamida shuncha qismi bo'lsagina
HERO_IQ_WIN, HERO_IQ_BOOST = 1.15, 1.6   # yo'l topilsa, safi raqibdan shuncha barobar kuchli bo'lguncha oshadi, lekin ko'pi bilan 1.6 barobar
HERO_COST, HERO_COST_PRO, HERO_COST_RARE = 200, 1000, 2000      # bepul, premium, rare (legendar ham): keyingi daraja narxi = shu × daraja raqami
HERO_FOOD = 500                          # 0% dan 100% gacha to'ydirish; 100% dan 0% gacha 24 soatda tushadi
HERO_MIN_FOOD = 35                       # qorni shu foizdan kam bo'lsa, hujum va himoyaga yaramaydi
HERO_REST_H = 4                          # yiqilgan personaj shuncha soat dam oladi
ZAN_KILL = 3                             # Zankuro bilan jangda shuncha marta yiqilgan personaj halok bo'ladi (0 — o'lmaydi). Yarasi mavsum oxirigacha tuzalmaydi
ZAN_SLAY = (-1, 0, 1, 2, 3, 5)           # admin tanlovi: Zankuro bosqinda nechta personajni o'ldirsin (-1 — odatdagi qoida, chegaradagi personajlarning yarmidan oshmaydi)
ZAN_MONSTER = 40                         # Zankuroning darajasi shundan yuqori bo'lsa, yiqilgan personaj bir zarbada halok bo'ladi
# --- mavsum ssenariysi (nights.py): urush kunora, orasidagi kechalarda voqea. Vaqtlar Toshkent bo'yicha
WAR_ALT = ("2026-12-30", 20 * 60, 120)        # birinchi urush kuni, kun boshidan daqiqa, davomiyligi; keyin har ikkinchi kun
SEASON_NIGHTS = {"2026-12-31": ("yangiyil", "22:20"), "2027-01-02": ("poyezd", "20:00"), "2027-01-04": ("inv", "08:00"), "2027-01-06": ("xoin", "20:00"), "2027-01-08": ("cup", "20:00"),
                 "2027-01-10": ("stroll", "20:00"), "2027-01-12": ("poyga", "20:00"), "2027-01-14": ("chiroq", "20:00"), "2027-01-16": ("cup", "20:00"), "2027-01-18": ("inv", "08:00"),
                 "2027-01-20": ("oxirgi", "20:00"), "2027-01-22": ("final", "20:00")}
NIGHT_STEP_MIN, NIGHT_LATE_MIN, NIGHT_TEASE_H = 20, 45, 12      # sahna davomiyligi; server o'chib tursa, shuncha kechikib ham boshlanadi; kunduzgi xabar soati
NIGHT_YUAN, NIGHT_XP, NIGHT_END = 40, 5, (0, 100, 200)          # har ziyraklik ochkosiga yuan va obro'; shahar qanday tugatganiga qarab hammaga
NIGHT_AT, NIGHT_INV_AT = "20:00", "08:00"       # admin panelda avtomatik to'ldirilgan kecha va bosqin vaqti
NIGHT_INV_H, NIGHT_INV_TO = 2, 20               # bosqin: e'londan shuncha soatda chegarada bo'ladi; kunduzi chiqqani esa kechqurun shu soatda yetib keladi
CUP_REG_MIN, CUP_STEP_MIN, CUP_MAX, CUP_EDGE = 20, 15, 16, 1.2  # turnir: yozilish, davralar orasi, eng ko'p ishtirokchi, kuch farqining ta'siri
CUP_PRIZES, CUP_GUESS = (1500, 800, 400), 80
# --- kulfatlar (trouble.py): bosqin va oxirgi kundan boshqa urushsiz kunlarda
TROUBLE_HAND_H = 3                            # admin qo'lda boshlasa, tanlovga shuncha soat
TROUBLE_AT = (12 * 60 + 30, 19 * 60)          # kelishi va tanlov tugashi (kun boshidan daqiqa)
TROUBLE_LUCK, TROUBLE_PRICE, TROUBLE_PRICE_MAX = 0.5, (40, 2), 500      # o'zi eplash ehtimoli; oldini olish narxi: (asos, har odamga), ko'pi bilan
TROUBLE_ACTIVE_DAYS, TROUBLE_MIN_MEN = 2, 6   # shuncha kun kirmaganlarga va bundan kichik to'dalarga tegmaydi
TROUBLE_WEAK, TROUBLE_BIKES = 0.10, 0.5       # gripp: zarba va jon; benzin: mototsikl buffining qoladigan qismi
TROUBLE_FOOD, TROUBLE_CASH, TROUBLE_CASH_MAX = 0.20, 0.10, 800
TROUBLE_FIRE, TROUBLE_FIRE_MAX, TROUBLE_JAIL, TROUBLE_JAIL_MAX = 20, 60, 0.08, 12
# --- qamal (qamal.py): urush kuni raqib to'da eng kuchli ittifoqlarning bir nechta ko'chasiga birdan keladi
QAMAL_LEAD, QAMAL_BEFORE, QAMAL_LATE = 2, 2, 60       # xabar kelishidan necha soat oldin; urushdan necha soat oldin keladi; bot o'chib tursa, shuncha daqiqa kechikib ham boshlanadi
QAMAL_MANY, QAMAL_REST_D = 2, 3                 # bir kunda ko'pi bilan shuncha ittifoqqa; o'sha ittifoqqa shuncha kun qayta kelmaydi
QAMAL_GANGS, QAMAL_FRONTS = 2, 5                # ittifoqda kamida shuncha faol to'da bo'lsin; birdan ko'pi bilan shuncha ko'chaga (har to'daning bittasiga)
QAMAL_PART, QAMAL_MAIN = 0.35, 0.7              # ittifoqning uyda va qo'riqdagi kuchidan shuncha qismi keladi; har ko'chada bitta tur shuncha ulush
QAMAL_SIZE = (8, 300)                           # bitta ko'chaga keladigan odam
QAMAL_POT, QAMAL_XP, QAMAL_MEN, QAMAL_FULL = 15, 30, 3, 2     # har dushman uchun yuan (qatnashganlarga bo'linadi), kamida QAMAL_MEN yigit yuborganga obro'; hammasi saqlansa shuncha barobar
QAMAL_REMIND_MIN = 20                           # yetib kelishidan shuncha daqiqa oldin eslatma
# --- urush ichidagi burilishlar (twist.py): hammaga bir xil ta'sir qiladi
TWIST_AT = ((0.28, 0.42), (0.62, 0.72))       # urush davomiyligining qaysi qismida chiqadi
TWIST_MIN, TWIST_WAR_MIN = 20, 100            # burilish davomi (daqiqa); shundan qisqa urushda burilish bo'lmaydi
TWIST_PRIZE, TWIST_XP = 1500, 50              # nishon ko'chani urush oxirida ushlab turgan to'daga
# 🚶 Uchlik shaharda (stroll.py): bir soat davomida har necha daqiqada bitta to'da personaji bilan mushtlashadi
STROLL_MIN, STROLL_EVERY = 60, 5
STROLL_REST_H, STROLL_WEAK_DAYS, STROLL_WEAK = 24, 3, 0.10      # yaralangani shuncha soat dam oladi, shuncha kun ko'rsatkichlari shuncha pasayadi
STROLL_AUTO = (1798560000, 1798563600)                          # bir martalik: 2026-12-29 21:00–22:00 (Toshkent)
HERO_SLOTS = {"weapon": "🗡 Qurol", "armor": "🧥 Kiyim", "charm": "📿 Tumor"}
HERO_SLOT_INFO = {"weapon": "o'z zarbasi", "armor": "o'z joni", "charm": "yigitlarga buff"}
ARTIFACTS = {      # tumor bonusi — buff o'sishining ulushi (HERO_LEAD_SHARE bilan birga 1.0 dan oshmasin)
    "w1": {"slot": "weapon", "name": "Temir kastet", "btn": "Kastet", "price": 5000, "bonus": 0.10},
    "w2": {"slot": "weapon", "name": "Po'lat zanjir", "btn": "Zanjir", "price": 9000, "bonus": 0.20},
    "w3": {"slot": "weapon", "name": "Usta katanasi", "btn": "Katana", "price": 15000, "bonus": 0.35},
    "a1": {"slot": "armor", "name": "Charm kurtka", "btn": "Kurtka", "price": 5000, "bonus": 0.10},
    "a2": {"slot": "armor", "name": "To'da formasi", "btn": "Forma", "price": 9000, "bonus": 0.20},
    "a3": {"slot": "armor", "name": "Sardor plashi", "btn": "Plash", "price": 15000, "bonus": 0.35},
    "c1": {"slot": "charm", "name": "Ibodatxona tumori", "btn": "Tumor", "price": 5000, "bonus": 0.15},
    "c2": {"slot": "charm", "name": "Kumush sirg'a", "btn": "Sirg'a", "price": 9000, "bonus": 0.25},
    "c3": {"slot": "charm", "name": "Ajdaho uzugi", "btn": "Uzuk", "price": 15000, "bonus": 0.40},
}
# ------------------------------------------------------------------ bank
BANK_MIN = 100                                  # eng kichik kredit va omonat (¥)
LOANS = {1: 0.05, 3: 0.12, 7: 0.25}             # kun: foiz (omonatnikidan yuqori — bankdan tekin foyda chiqmaydi)
LOAN_LEVEL, LOAN_PER_LEVEL, LOAN_MAX = 2, 200, 4000
LOAN_FINE, LOAN_FINE_MAX = 0.10, 0.5            # kechikkan har kun uchun jarima; jami — kreditning yarmigacha
LOAN_REMIND_H = (24, 3)                         # muddatga shuncha soat qolganda eslatiladi
# Muddat o'tsa va pul yetmasa, bank mulkni shu narxda (asl narxning ulushi) olib qo'yadi: oziq, moto, yigitlar, ko'chalar.
# START_MEMBERS yigit, 1 ko'cha va bir kunlik oziq qoldiriladi — o'yinchi o'yindan chiqib ketmasin.
LOAN_SEIZE_RATE = 0.5
LOAN_BAN_DAYS = 14                              # mulki olingan qarzdorga shuncha kun kredit berilmaydi
DEPOSITS = {1: 0.01, 3: 0.03, 7: 0.08}
DEPOSIT_MAX = 10000

PAY_CURRENCY = "so'm"
# Chegirma 🏷: admin yoqadi, muddati tugasa o'zi o'chadi
DISCOUNT_MIN, DISCOUNT_MAX = 5, 90
DISCOUNT_DAYS = (1, 2, 3, 7)
DISCOUNT_HOLD_H = 3       # chegirmali narxni ko'rib pul o'tkazgan odamga chegirma tugagach ham shuncha soat o'sha narx qoladi
ORDER_LIMIT_PER_DAY = 5   # bir o'yinchi kuniga ko'pi bilan nechta buyurtma yubora oladi (spamga qarshi, tasdiqlangani sanalmaydi)

# ------------------------------------------------------------------ quiz va kanal yangiliklari
QUIZ_PRIZES = (500, 300, 200) + (50,) * 7   # 1-, 2-, 3-o'rin, keyin 4–10-o'rin (¥)
QUIZ_PRIZE_MAX = 20000           # admin bitta o'ringa ko'pi bilan shuncha ¥ qo'ya oladi
QUIZ_PLACES = (3, 20)            # nechanchi o'ringacha mukofot berish mumkin
QUIZ_SEC = 20                    # bitta savolga soniya
QUIZ_MAX = 50                    # bitta quizdagi eng ko'p savol
NEWS_MIN = 180                   # mayda yangiliklar jamlanmasi (daqiqa)
