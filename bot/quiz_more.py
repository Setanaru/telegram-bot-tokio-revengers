"""🧠 Quizning katta savollar bazasi. Jadvallarda «narsa: to'g'ri javob», noto'g'ri variantlar shu jadvalning boshqa javoblaridan olinadi."""
import random


def _table(ask, text):
    """ask — savol qolipi ({} o'rniga narsa), text — «narsa: javob; narsa: javob»."""
    pairs = [tuple(x.strip() for x in p.split(":", 1)) for p in text.replace("\n", " ").split(";") if p.strip()]
    answers, out = sorted({b for _, b in pairs}), []
    for a, b in pairs:
        wrong = random.Random(ask + a).sample([x for x in answers if x != b], 3)
        out.append((ask.format(a), b, *wrong))
    return out


def _list(text):
    """Har qatorda: savol | to'g'ri | noto'g'ri | noto'g'ri | noto'g'ri"""
    return [tuple(x.strip() for x in line.split("|")) for line in text.strip().split("\n")]


CAPITAL = "{} poytaxti qaysi shahar?"
CAPITALS = _table(CAPITAL, """Fransiya: Parij; Germaniya: Berlin; Italiya: Rim; Ispaniya: Madrid; Portugaliya: Lissabon; Buyuk Britaniya: London; Irlandiya: Dublin;
Avstriya: Vena; Chexiya: Praga; Polsha: Varshava; Vengriya: Budapesht; Ruminiya: Buxarest; Bolgariya: Sofiya; Gretsiya: Afina; Serbiya: Belgrad; Xorvatiya: Zagreb;
Shvetsiya: Stokgolm; Norvegiya: Oslo; Finlandiya: Xelsinki; Daniya: Kopengagen; Islandiya: Reykyavik; Belgiya: Bryussel; Niderlandiya: Amsterdam; Shveysariya: Bern;
Ukraina: Kiyev; Belarus: Minsk; Moldova: Kishinyov; Latviya: Riga; Litva: Vilnyus; Estoniya: Tallin; Slovakiya: Bratislava; Rossiya: Moskva""") \
    + _table(CAPITAL, """Qozog'iston: Ostona; Qirg'iziston: Bishkek; Tojikiston: Dushanbe; Turkmaniston: Ashxobod; Afg'oniston: Kobul; Pokiston: Islomobod; Hindiston: Nyu-Dehli;
Eron: Tehron; Iroq: Bag'dod; Saudiya Arabistoni: Ar-Riyod; Qatar: Doha; Quvayt: Al-Quvayt; BAA: Abu-Dabi; Ummon: Masqat; Iordaniya: Ammon; Suriya: Damashq; Livan: Bayrut;
Ozarbayjon: Boku; Gruziya: Tbilisi; Armaniston: Yerevan; Mongoliya: Ulan-Bator; Shimoliy Koreya: Pxenyan; Vetnam: Xanoy; Tailand: Bangkok; Filippin: Manila;
Malayziya: Kuala-Lumpur; Bangladesh: Dakka; Nepal: Katmandu""") \
    + _table(CAPITAL, """Misr: Qohira; Marokash: Rabot; Jazoir: Jazoir; Tunis: Tunis; Liviya: Tripoli; Sudan: Xartum; Efiopiya: Addis-Abeba; Keniya: Nayrobi; Somali: Mogadisho; Senegal: Dakar; Gana: Akkra""") \
    + _table(CAPITAL, """AQSh: Vashington; Meksika: Mexiko; Kuba: Gavana; Argentina: Buenos-Ayres; Chili: Santyago; Peru: Lima; Kolumbiya: Bogota; Venesuela: Karakas; Urugvay: Montevideo; Ekvador: Kito; Yangi Zelandiya: Vellington""")
CAPITALS = [q for q in CAPITALS if not q[0].startswith(q[1] + " ")]        # Tunis va Jazoirning poytaxti savolning o'zida turibdi

FLAGS = _table("{} — bu qaysi davlat bayrog'i?", """🇺🇿: O'zbekiston; 🇰🇿: Qozog'iston; 🇰🇬: Qirg'iziston; 🇹🇯: Tojikiston; 🇹🇲: Turkmaniston; 🇹🇷: Turkiya; 🇦🇿: Ozarbayjon; 🇯🇵: Yaponiya; 🇰🇷: Janubiy Koreya;
🇨🇳: Xitoy; 🇮🇳: Hindiston; 🇵🇰: Pokiston; 🇸🇦: Saudiya Arabistoni; 🇧🇷: Braziliya; 🇦🇷: Argentina; 🇨🇦: Kanada; 🇲🇽: Meksika; 🇪🇬: Misr; 🇲🇦: Marokash; 🇿🇦: Janubiy Afrika; 🇬🇷: Gretsiya; 🇪🇸: Ispaniya;
🇵🇹: Portugaliya; 🇮🇹: Italiya; 🇫🇷: Fransiya; 🇩🇪: Germaniya; 🇸🇪: Shvetsiya; 🇨🇭: Shveysariya; 🇺🇦: Ukraina; 🇳🇵: Nepal""")

MONEY = _table("{}ning pul birligi nima?", """O'zbekiston: So'm; Qozog'iston: Tenge; Tojikiston: Somoniy; Turkmaniston: Manat; Turkiya: Lira; Hindiston: Rupiya; Xitoy: Yuan; Janubiy Koreya: Von;
Buyuk Britaniya: Funt sterling; Germaniya: Yevro; Ukraina: Grivna; Polsha: Zlotiy; Gruziya: Lari; Armaniston: Dram; Tailand: Bat; Vetnam: Dong; Saudiya Arabistoni: Riyol; Mongoliya: Tugrik; Vengriya: Forint; Braziliya: Real""")

PLACES = _table("{} qaysi mamlakatda joylashgan?", """Piza minorasi: Italiya; Big Ben soati: Buyuk Britaniya; Akropol: Gretsiya; Machu-Pikchu: Peru; Petra shahri: Iordaniya; Burj Xalifa: BAA; Niagara sharsharasining Ontario tomoni: Kanada;
Ayasofya: Turkiya; Angkor-Vat: Kambodja; Kreml: Rossiya; Marakana stadioni: Braziliya; Sidney opera teatri: Avstraliya; Sagrada Familiya: Ispaniya; Brandenburg darvozasi: Germaniya;
Luvr muzeyi: Fransiya; Petronas egizak minoralari: Malayziya; Sfinks haykali: Misr; Buyuk devor: Xitoy; Oq uy: AQSh; Kilimanjaro tog'i: Tanzaniya""")

CONTINENT = [(f"{c} qaysi qit'ada joylashgan?", b, *[x for x in ("Osiyo", "Yevropa", "Afrika", "Janubiy Amerika", "Shimoliy Amerika") if x != b][:3]) for b, cs in {
    "Osiyo": ("Vetnam", "Nepal", "Mongoliya", "Shri-Lanka"), "Yevropa": ("Shvetsiya", "Portugaliya", "Chexiya", "Islandiya"), "Afrika": ("Keniya", "Nigeriya", "Madagaskar", "Senegal"),
    "Janubiy Amerika": ("Peru", "Chili", "Urugvay", "Paragvay"), "Shimoliy Amerika": ("Meksika", "Kanada", "Kuba")}.items() for c in cs]

UZ_REGIONS = _table("{} viloyatining markazi qaysi shahar?", "Xorazm: Urganch; Surxondaryo: Termiz; Qashqadaryo: Qarshi; Sirdaryo: Guliston; Toshkent: Nurafshon")

CHEMISTRY = _table("Kimyoda «{}» belgisi qaysi elementni bildiradi?", """H: Vodorod; O: Kislorod; N: Azot; C: Uglerod; Fe: Temir; Ag: Kumush; Cu: Mis; Pb: Qo'rg'oshin; Hg: Simob; Na: Natriy; K: Kaliy; Ca: Kalsiy; He: Geliy; Al: Alyuminiy;
Zn: Rux; S: Oltingugurt; Sn: Qalay; Cl: Xlor; I: Yod; P: Fosfor""")

UNITS_OF = _table("{} qaysi birlikda o'lchanadi?", """Kuch (fizikada): Nyuton; Elektr kuchlanishi: Volt; Elektr qarshiligi: Om; Quvvat: Vatt; Energiya: Joul; Bosim: Paskal; Chastota: Gers; Tovush balandligi: Detsibel""")

STUDIES = _table("{} fani nimani o'rganadi?", """Zoologiya: Hayvonlarni; Botanika: O'simliklarni; Geologiya: Yer qobig'ini; Astronomiya: Osmon jismlarini; Psixologiya: Inson ruhiyatini; Arxeologiya: Qadimiy buyumlarni; Entomologiya: Hasharotlarni;
Ornitologiya: Qushlarni; Ixtiologiya: Baliqlarni; Kardiologiya: Yurakni; Meteorologiya: Ob-havoni; Seysmologiya: Zilzilalarni""")

INVENTORS = _table("{} kim nomi bilan bog'liq?", """Butun olam tortishish qonuni: Isaak Nyuton; Davriy jadval: Dmitriy Mendeleyev; Penitsillinning kashf etilishi: Aleksandr Fleming; Telefon ixtirosi: Aleksandr Bell; Dinamit ixtirosi: Alfred Nobel;
Evolyutsiya nazariyasi: Charlz Darvin; Rentgen nurlari: Vilgelm Rentgen; Radioaktivlik va radiy: Mariya Kyuri; Birinchi samolyot parvozi: Aka-uka Raytlar; Quturishga qarshi emlash: Lui Paster; Kitob bosish dastgohi (Yevropada): Iogann Gutenberg;
Amerikaning 1492-yilda ochilishi: Xristofor Kolumb; «Facebook»: Mark Sukerberg; «Amazon» kompaniyasi: Jeff Bezos; «SpaceX» kompaniyasi: Ilon Mask""")

BOOKS = _table("{} asarining muallifi kim?", """«Romeo va Juletta»: Uilyam Shekspir; «Urush va tinchlik»: Lev Tolstoy; «Jinoyat va jazo»: Fyodor Dostoyevskiy; «Kichkina shahzoda»: Antuan de Sent-Ekzyuperi; «Garri Potter»: Joan Rouling;
«Sherlok Xolms»: Artur Konan Doyl; «Robinzon Kruzo»: Daniel Defo; «Don Kixot»: Migel de Servantes; «Uch mushketyor»: Aleksandr Dyuma; «Oq kema»: Chingiz Aytmatov; «Tom Soyerning sarguzashtlari»: Mark Tven;
«Alkimyogar»: Paulo Koelo; «Chol va dengiz»: Ernest Xeminguey; «O'n besh yoshli kapitan»: Jyul Vern; «Gulliverning sayohatlari»: Jonatan Svift""")
UZ_BOOKS = _table("{} asarini qaysi adib yozgan?", """«Kecha va kunduz»: Cho'lpon; «Navoiy» romani: Oybek; «Sarob»: Abdulla Qahhor; «Yulduzli tunlar»: Pirimqul Qodirov; «Ikki eshik orasi»: O'tkir Hoshimov; «Dunyoning ishlari»: O'tkir Hoshimov;
«Sariq devni minib»: Xudoyberdi To'xtaboyev; «Shaytanat»: Tohir Malik; «Ufq» trilogiyasi: Said Ahmad; «Kelinlar qo'zg'oloni»: Said Ahmad; «Zaynab va Omon»: Hamid Olimjon; «Mehrobdan chayon»: Abdulla Qodiriy;
«Qutadg'u bilig»: Yusuf Xos Hojib; «Devonu lug'otit turk»: Mahmud Koshg'ariy; «Devoni hikmat»: Ahmad Yassaviy; «Layli va Majnun» (o'zbek tilida, XV asr): Alisher Navoiy""")

ENGLISH = _table("Inglizcha «{}» so'zi nima degani?", """apple: Olma; book: Kitob; water: Suv; friend: Do'st; street: Ko'cha; war: Urush; peace: Tinchlik; knowledge: Bilim; brave: Jasur; bridge: Ko'prik; winter: Qish; spring: Bahor; kitchen: Oshxona;
heart: Yurak; dream: Orzu; victory: G'alaba; enemy: Dushman; moon: Oy; star: Yulduz; bird: Qush; horse: Ot; money: Pul; market: Bozor; mountain: Tog'; river: Daryo; school: Maktab; teacher: O'qituvchi; bread: Non; key: Kalit; window: Deraza""")

JAPANESE = _table("Yaponcha «{}» so'zi nima degani?", """neko: Mushuk; inu: It; mizu: Suv; yama: Tog'; hana: Gul; tomodachi: Do'st; sensei: Ustoz; kawa: Daryo; sora: Osmon; tsuki: Oy; hoshi: Yulduz; ramen: Ugrali sho'rva; konnichiwa: Salom; hai: Ha; iie: Yo'q;
kuruma: Mashina; hon: Kitob; tori: Qush; sakana: Baliq; yuki: Qor""") + _table("Yaponcha «{}» qaysi son?", "ichi: 1; ni: 2; san: 3; go: 5; roku: 6; hachi: 8; ju: 10; hyaku: 100")

PROVERBS = _table("Maqolni davom ettiring: «{}...»", """Yetti o'lchab: bir kes; Mehnat qilsang: rohat ko'rasan; Ko'rpangga qarab: oyoq uzat; Bilagi zo'r birni yengar: bilimi zo'r mingni; Do'st achitib gapirar: dushman kuldirib; Tomchi-tomchi: ko'l bo'lur;
Daryo suvini bahor toshirar: odam qadrini mehnat oshirar; Birlashgan o'zar: birlashmagan to'zar; Ona yurting: oltin beshiging; Bugungi ishni: ertaga qo'yma; Aytilgan so'z: otilgan o'q; Yaxshi topib gapirar: yomon qopib;
Olmaning tagiga: olma tushadi; Qush uyasida: ko'rganini qiladi; Sabrning tagi: sariq oltin; Kattaga hurmatda: kichikka izzatda; Oz-oz o'rganib dono bo'lur: qatra-qatra yig'ilib daryo bo'lur; Bo'riga rahm qilish: qo'yga zulm qilish""")

CLUBS = _table("«{}» futbol klubi qaysi mamlakatniki?", """Real Madrid: Ispaniya; Barselona: Ispaniya; Manchester Siti: Angliya; Liverpul: Angliya; Arsenal: Angliya; Bavariya: Germaniya; Borussiya Dortmund: Germaniya; Yuventus: Italiya; Milan: Italiya; Inter: Italiya; PSJ: Fransiya;
Ayaks: Niderlandiya; Portu: Portugaliya; Benfika: Portugaliya; Galatasaroy: Turkiya; Fenerbaxche: Turkiya; Paxtakor: O'zbekiston; Nasaf: O'zbekiston; Al-Hilol: Saudiya Arabistoni; Boka Xuniors: Argentina; Seltik: Shotlandiya; Santos: Braziliya""")

PLAYERS = _table("Futbolchi {} qaysi terma jamoa vakili?", """Kilian Mbappe: Fransiya; Neymar: Braziliya; Pele: Braziliya; Diyego Maradona: Argentina; Zinedin Zidan: Fransiya; Luka Modrich: Xorvatiya; Garri Keyn: Angliya; Erling Holand: Norvegiya; Muhammad Saloh: Misr;
Robert Levandovski: Polsha; Kevin De Bryuyne: Belgiya; Virjil van Deyk: Niderlandiya; Manuel Noyer: Germaniya; Andres Inyesta: Ispaniya; Lamin Yamal: Ispaniya; Janluidji Buffon: Italiya; Zlatan Ibrahimovich: Shvetsiya; Luis Suares: Urugvay;
Eldor Shomurodov: O'zbekiston; Abduqodir Husanov: O'zbekiston; Son Xin Min: Janubiy Koreya; Sadio Mane: Senegal; Ashraf Hakimi: Marokash""")

CARS = _table("«{}» avtomobil brendi qaysi mamlakatda paydo bo'lgan?", """BMW: Germaniya; Mercedes-Benz: Germaniya; Ferrari: Italiya; Lamborghini: Italiya; Ford: AQSh; Chevrolet: AQSh; Tesla: AQSh; Hyundai: Janubiy Koreya; Kia: Janubiy Koreya; BYD: Xitoy; Renault: Fransiya; Volvo: Shvetsiya; Škoda: Chexiya;
Nissan: Yaponiya; Lada: Rossiya; Rolls-Royce: Buyuk Britaniya""")
MOTO = _table("«{}» mototsikl brendi qaysi mamlakatda paydo bo'lgan?", "Harley-Davidson: AQSh; Ducati: Italiya; Kawasaki: Yaponiya; Yamaha: Yaponiya; Suzuki: Yaponiya; KTM: Avstriya; Triumph: Buyuk Britaniya; Royal Enfield: Buyuk Britaniya")

HISTORY = _table("{} qaysi yilda bo'lgan?", """Ikkinchi jahon urushining boshlanishi: 1939; Ikkinchi jahon urushining tugashi: 1945; Birinchi jahon urushining boshlanishi: 1914; Birinchi jahon urushining tugashi: 1918; Kolumbning Amerikaga yetib borishi: 1492;
Birinchi odamning kosmosga uchishi: 1961; Berlin devorining qulashi: 1989; «Titanik» kemasining cho'kishi: 1912; Fransuz inqilobining boshlanishi: 1789; AQSh mustaqilligining e'lon qilinishi: 1776; Birinchi sun'iy yo'ldoshning uchirilishi: 1957;
Toshkentdagi kuchli zilzila: 1966; Konstantinopolning usmonlilar tomonidan olinishi: 1453; Yaponiyadagi Meydzi davrining boshlanishi: 1868; Birinchi iPhone chiqishi: 2007; YouTube'ning ishga tushishi: 2005; Telegram'ning ishga tushishi: 2013""")

ANIME_FROM = _table("{} qaysi animening qahramoni?", """Naruto Uzumaki: Naruto; Roronoa Zoro: One Piece; Livay Akkerman: Attack on Titan; Tanjiro Kamado: Demon Slayer; Satoru Gojo: Jujutsu Kaisen; Itadori Yudji: Jujutsu Kaisen; Ichigo Kurosaki: Bleach; Son Goku: Dragon Ball;
Gon Friks: Hunter x Hunter; Killua Zoldik: Hunter x Hunter; Edvard Elrik: Fullmetal Alchemist; Izuku Midoriya: My Hero Academia; Saytama: One Punch Man; Ken Kaneki: Tokyo Ghoul; L (detektiv): Death Note; Pikachu: Pokémon; Denji: Chainsaw Man; Itachi Uchiha: Naruto;
Lelush: Code Geass; Kagome: Inuyasha; Natsu Dragnil: Fairy Tail; Usagi Tsukino: Sailor Moon; Hanamichi Sakuragi: Slam Dunk; Shoyo Hinata: Haikyuu!!; Manjiro Sano: Tokyo Revengers""")

ANIME = _list("""
«Tokyo Revengers»da Toman to'dasining boshlig'i kim? | Mikey | Draken | Baji | Mitsuya
«Tokyo Revengers»da Tomanning boshliq o'rinbosari kim? | Draken | Mitsuya | Pa-chin | Smiley
«Tokyo Revengers»da Tomanning 2-divizioni kapitani kim? | Mitsuya | Baji | Draken | Chifuyu
«Tokyo Revengers»da qo'lida «Gunoh» va «Jazo» tatuirovkasi bor qahramon kim? | Hanma | Mikey | Naoto | Hakkai
«Tokyo Revengers»da bo'ynida yo'lbars tatuirovkasi bor qahramon kim? | Kazutora | Mitsuya | Takuya | Naoto
«Tokyo Revengers»da «Qora ajdaho» to'dasiga kim asos solgan? | Shinichiro Sano | Taiju Shiba | Tetta Kisaki | Shuji Hanma
«Tokyo Revengers»da Hakkai va Yuzuhaning akasi kim? | Taiju Shiba | Izana Kurokava | Ken Ryuguji | Shuji Hanma
«Tokyo Revengers»da Naoto kelajakda kim bo'lib ishlaydi? | Politsiyachi | Shifokor | O'qituvchi | Oshpaz
«Tokyo Revengers»da «Tenjiku» to'dasining boshlig'i kim? | Izana Kurokava | Taiju Shiba | Shuji Hanma | Chifuyu Matsuno
«Tokyo Revengers»da egizak aka-uka Smiley va Angryning familiyasi nima? | Kavata | Haytani | Shiba | Sano
«Naruto»da Konoxa qishlog'ining rahbari qanday ataladi? | Xokage | Kazekage | Shogun | Sensey
«Naruto»da Sharingan ko'zi qaysi urug'ga xos? | Uchiha | Hyuga | Uzumaki | Nara
«One Piece»da Luffi qaysi mevani yegan? | Rezina mevasi | Olov mevasi | Muz mevasi | Tutun mevasi
«One Piece»da Zoro nechta qilich bilan jang qiladi? | 3 | 1 | 2 | 4
«Death Note»da Layt yonida yuradigan shinigami kim? | Ryuk | L | Nir | Mello
«Dragon Ball»da nechta ajdaho shari yig'iladi? | 7 | 5 | 9 | 12
Yaponiyada chizilgan komikslar qanday ataladi? | Manga | Anime | Kanji | Kabuki
«Qo'shnim Totoro» multfilmining rejissori kim? | Xayao Miyadzaki | Makoto Sinkay | Akira Toriyama | Osamu Tedzuka
«Dragon Ball» muallifi kim? | Akira Toriyama | Eyichiro Oda | Tite Kubo | Xayao Miyadzaki
«One Piece» muallifi kim? | Eyichiro Oda | Masashi Kishimoto | Akira Toriyama | Ken Vakui
«Naruto» muallifi kim? | Masashi Kishimoto | Eyichiro Oda | Tite Kubo | Gege Akutami
«Sizning ismingiz» (Your Name) animesining rejissori kim? | Makoto Sinkay | Xayao Miyadzaki | Osamu Tedzuka | Akira Toriyama
""")

JAPAN = _list("""
Yaponiya qaysi okean bo'yida joylashgan? | Tinch okeani | Hind okeani | Atlantika okeani | Shimoliy Muz okeani
Yaponiyaning Tokiodan oldingi poytaxti qaysi shahar edi? | Kioto | Osaka | Hirosima | Sapporo
Qadimgi Yaponiyaning josus-jangchilari kim deb atalgan? | Nindzya | Samuray | Ronin | Geysha
Xo'jayinsiz qolgan samuray qanday ataladi? | Ronin | Nindzya | Shogun | Sensey
Yaponiyada guruch va baliqdan tayyorlanadigan mashhur taom qaysi? | Sushi | Kimchi | Pitsa | Tako
Yaponlarning an'anaviy kiyimi qanday ataladi? | Kimono | Hanbok | Sari | Atlas
Yaponiya davlat boshlig'i qanday unvonga ega? | Imperator | Prezident | Qirol | Sulton
Tokiodagi 634 metrlik minora qanday ataladi? | Tokyo Skytree | Tokyo Tower | Burj Xalifa | Eyfel
Tokiodagi eng mashhur ko'p yo'nalishli piyodalar chorrahasi qaysi tumanda? | Shibuya | Adachi | Nerima | Edogawa
Hirosimaga atom bombasi qaysi yilda tashlangan? | 1945 | 1941 | 1939 | 1950
«PlayStation»ni qaysi kompaniya ishlab chiqaradi? | Sony | Nintendo | Microsoft | Sega
«Mario» o'yinini qaysi kompaniya yaratgan? | Nintendo | Sony | Sega | Atari
Yaponiyaning milliy jang san'ati, qilich bilan mashq qilinadigan turi qaysi? | Kendo | Aykido | Karate | Sumo
""")

UZBEKISTAN = _list("""
O'zbekistonning poytaxti qaysi shahar? | Toshkent | Samarqand | Buxoro | Namangan
O'zbekiston Mustaqillik kuni qachon? | 1-sentabr | 8-dekabr | 21-mart | 9-may
O'zbekiston Konstitutsiyasi qachon qabul qilingan? | 1992-yil 8-dekabr | 1991-yil 1-sentabr | 1994-yil 1-iyul | 1995-yil 21-mart
O'zbekiston milliy valyutasi so'm qaysi yilda muomalaga kiritilgan? | 1994 | 1991 | 1997 | 2000
O'zbekiston bilan chegaradosh BO'LMAGAN davlat qaysi? | Eron | Qozog'iston | Afg'oniston | Turkmaniston
Hududi bo'yicha O'zbekistonning eng katta viloyati qaysi? | Navoiy | Toshkent | Andijon | Sirdaryo
Aral dengiziga quyilgan ikki daryo qaysilar? | Amudaryo va Sirdaryo | Zarafshon va Chirchiq | Volga va Ural | Dajla va Frot
Go'ri Amir maqbarasi qaysi shaharda? | Samarqand | Buxoro | Xiva | Termiz
Minorai Kalon qaysi shaharda? | Buxoro | Xiva | Samarqand | Qo'qon
Oqsaroy qoldiqlari qaysi shaharda? | Shahrisabz | Buxoro | Urganch | Jizzax
Boburiylar davlatiga kim asos solgan? | Zahiriddin Muhammad Bobur | Amir Temur | Husayn Boyqaro | Akbarshoh
Jaloliddin Manguberdi qaysi hukmdorga qarshi kurashgan? | Chingizxon | Iskandar Zulqarnayn | Temur | Napoleon
Alisher Navoiy qaysi yilda tug'ilgan? | 1441 | 1336 | 1483 | 1501
O'zbekistonning milliy kurash turi qanday ataladi? | Kurash | Sumo | Sambo | Dzyudo
O'zbek shaxmatchilari Butunjahon shaxmat olimpiadasida qaysi yilda oltin medal olgan? | 2022 | 2014 | 2018 | 2010
O'zbekiston futbol terma jamoasi ilk bor qaysi yilgi jahon chempionatiga yo'llanma oldi? | 2026 | 2022 | 2018 | 2014
Rio Olimpiadasida oltin medal olgan o'zbek bokschisi kim? | Hasanboy Do'smatov | Rufat Risqiyev | Artur Grigoryan | Oleg Saitov
Palovning asosiy donli mahsuloti nima? | Guruch | Bug'doy | Grechka | No'xat
Sumalak asosan nimadan tayyorlanadi? | Undirilgan bug'doydan | Guruchdan | Makkajo'xoridan | Loviyadan
""")

SCIENCE = _list("""
Yer Quyoshdan nechanchi sayyora? | 3-chi | 2-chi | 4-chi | 5-chi
Quyosh tizimida nechta sayyora bor? | 8 | 7 | 9 | 10
Yerning tabiiy yo'ldoshi nima? | Oy | Quyosh | Mars | Venera
Halqalari bilan mashhur sayyora qaysi? | Saturn | Mars | Merkuriy | Venera
Quyosh aslida nima? | Yulduz | Sayyora | Kometa | Yo'ldosh
Yer Quyosh atrofini taxminan necha kunda aylanib chiqadi? | 365 | 30 | 180 | 400
Suv necha gradusda muzlaydi? | 0 °C | 10 °C | −10 °C | 4 °C
Yorug'lik tezligi sekundiga taxminan qancha? | 300 000 km | 30 000 km | 3 000 km | 340 km
Tabiatdagi eng qattiq mineral qaysi? | Olmos | Oltin | Marmar | Kvars
Odam qonining qizil rangi qaysi moddadan? | Gemoglobin | Melanin | Insulin | Keratin
Qonda qand miqdorini boshqaradigan gormon qaysi? | Insulin | Adrenalin | Melatonin | Testosteron
Quyosh nuri ta'sirida terida qaysi vitamin hosil bo'ladi? | D vitamini | C vitamini | A vitamini | B12 vitamini
Limon va na'matakda qaysi vitamin ko'p? | C vitamini | D vitamini | K vitamini | B12 vitamini
Katta yoshli odamda aql tishlari bilan nechta tish bo'ladi? | 32 | 28 | 30 | 36
Odam tanasidagi eng kichik suyak qayerda? | Quloqda | Barmoqda | Burunda | Tizzada
Odam tanasidagi eng uzun suyak qaysi? | Son suyagi | Yelka suyagi | Boldir suyagi | Bilak suyagi
Odamda nechta buyrak bo'ladi? | 2 | 1 | 3 | 4
DNK qayerda saqlanadi? | Hujayra yadrosida | Sochda | Tomoqda | Terlarda
Dunyodagi eng baland bo'yli hayvon qaysi? | Jirafa | Fil | Tuya | Tuyaqush
Dunyodagi eng katta qush qaysi? | Tuyaqush | Burgut | Pingvin | Oqqush
Eng kichik qush qaysi? | Kolibri | Chumchuq | Qaldirg'och | Jiblajibon
Qaysi hayvon rangini muhitga qarab o'zgartiradi? | Xameleon | Timsoh | Toshbaqa | Ilon
Ko'rshapalak qaysi sinfga kiradi? | Sutemizuvchilar | Qushlar | Sudraluvchilar | Hasharotlar
Delfin qaysi sinfga kiradi? | Sutemizuvchilar | Baliqlar | Sudraluvchilar | Amfibiyalar
Asalarilar nimadan asal tayyorlaydi? | Gul nektaridan | Barglardan | Mevadan | Suvdan
Kenguru qaysi mamlakatning ramziy hayvoni? | Avstraliya | Hindiston | Kanada | Misr
Panda asosan nima yeydi? | Bambuk | Go'sht | Baliq | Olma
Tuyaning o'rkachida nima to'planadi? | Yog' | Suv | Sut | Havo
Qaysi hayvon qishda uyquga ketadi? | Ayiq | Bo'ri | Tulki | Quyon
Qurbaqaning bolasi (lichinkasi) qanday ataladi? | Itbaliq | Tirtil | Jo'ja | Kuchukcha
""")

WORLD = _list("""
Afrikadagi eng uzun daryo qaysi? | Nil | Kongo | Niger | Zambezi
Suvi eng ko'p daryo qaysi? | Amazonka | Nil | Volga | Missisipi
Janubiy qutb qaysi qit'ada? | Antarktida | Avstraliya | Afrika | Janubiy Amerika
Aholisi eng ko'p ikki davlat qaysilar? | Hindiston va Xitoy | AQSh va Rossiya | Braziliya va Meksika | Yaponiya va Indoneziya
Qaysi mamlakat shakli etikka o'xshaydi? | Italiya | Gretsiya | Ispaniya | Norvegiya
Dunyodagi eng katta orol qaysi? | Grenlandiya | Madagaskar | Islandiya | Kuba
Yevropadagi eng uzun daryo qaysi? | Volga | Dunay | Reyn | Sena
Londondan oqib o'tadigan daryo qaysi? | Temza | Sena | Dunay | Reyn
Parijdan oqib o'tadigan daryo qaysi? | Sena | Temza | Reyn | Volga
Afrika bilan Yevropani qaysi bo'g'oz ajratadi? | Gibraltar | Bering | Bosfor | La-Mansh
Osiyo bilan Amerikani qaysi bo'g'oz ajratadi? | Bering | Gibraltar | Bosfor | Malakka
Qizil dengiz bilan O'rta yer dengizini qaysi kanal bog'laydi? | Suvaysh | Panama | Kil | Volga-Don
""")

ART = _list("""
«Mona Liza» asarini kim chizgan? | Leonardo da Vinchi | Vinsent van Gog | Pablo Pikasso | Rafael
«Yulduzli tun» asarini kim chizgan? | Vinsent van Gog | Leonardo da Vinchi | Pablo Pikasso | Klod Mone
«Oy sonatasi»ni kim yaratgan? | Lyudvig van Betxoven | Motsart | Bax | Shopen
Oddiy gitarada nechta tor bor? | 6 | 4 | 5 | 8
Pianinoda odatda nechta klavish bo'ladi? | 88 | 66 | 72 | 100
Dutorda nechta tor bor? | 2 | 3 | 4 | 6
Kamalakda nechta rang ajratiladi? | 7 | 5 | 6 | 8
Sariq va ko'k bo'yoq aralashsa qaysi rang chiqadi? | Yashil | Binafsha | To'q sariq | Jigarrang
Qizil va sariq bo'yoq aralashsa qaysi rang chiqadi? | To'q sariq | Yashil | Binafsha | Pushti
""")

SPORT = _list("""
Futbolda bir o'yinchining bitta o'yinda 3 ta gol urishi nima deyiladi? | Xet-trik | Dubl | Poker | Penalti
Futbol o'yini qo'shimcha vaqtsiz necha daqiqa davom etadi? | 90 | 80 | 60 | 100
Futbolda penalti nuqtasi darvozadan taxminan necha metr? | 11 | 9 | 13 | 16
Futbolda qizil kartochka nimani anglatadi? | Maydondan chetlatish | Ogohlantirish | Almashtirish | Gol
Olimpiada o'yinlari necha yilda bir marta o'tkaziladi? | 4 | 2 | 3 | 5
Marafon masofasi taxminan necha kilometr? | 42 | 21 | 30 | 50
Boksdagi mashhur laqabi «Temir» bo'lgan bokschi kim? | Mayk Tayson | Muhammad Ali | Floyd Meyvezer | Roy Jons
«Kapalakdek uchaman, aridek chaqaman» shiori qaysi bokschiniki? | Muhammad Ali | Mayk Tayson | Evander Xolifild | Jo Freyzer
Tennisda «Katta dubulg'a» turnirlari yiliga nechta? | 4 | 2 | 3 | 5
Uimbldon turniri qaysi sport turi bo'yicha? | Tennis | Golf | Kriket | Regbi
Basketbolchi Maykl Jordan qaysi klubda dong taratgan? | Chikago Bulls | Los-Anjeles Leykers | Boston Seltiks | Mayami Hit
Shaxmatda eng kuchli dona qaysi? | Farzin | Rux | Ot | Fil
Shaxmatda o'yin boshida bitta tomonda nechta piyoda bo'ladi? | 8 | 6 | 10 | 16
UFC qaysi sport turi bo'yicha tashkilot? | Aralash yakkakurash (MMA) | Futbol | Tennis | Suzish
Futbol bo'yicha 2014-yilgi jahon chempioni kim? | Germaniya | Argentina | Ispaniya | Braziliya
Futbol bo'yicha 2010-yilgi jahon chempioni kim? | Ispaniya | Niderlandiya | Germaniya | Italiya
Jahon chempionligini eng ko'p qo'lga kiritgan futbol terma jamoasi qaysi? | Braziliya | Germaniya | Italiya | Argentina
""")

TECH = _list("""
Kompyuterning «miyasi» qaysi qism? | Protsessor | Monitor | Klaviatura | Quloqchin
«WWW» qisqartmasi nimani bildiradi? | World Wide Web | World Web Work | Wide World Wire | Web World Win
«Android» tizimini qaysi kompaniya rivojlantiradi? | Google | Apple | Microsoft | Nokia
«Instagram» va «WhatsApp» qaysi kompaniyaniki? | Meta | Google | Amazon | Apple
1 kilobaytda necha bayt bor (ikkilik hisobda)? | 1024 | 1000 | 512 | 2048
Python nima? | Dasturlash tili | Brauzer | Operatsion tizim | O'yin konsoli
Windows klaviaturasida nusxa olish qaysi tugmalar bilan bajariladi? | Ctrl + C | Ctrl + V | Ctrl + X | Ctrl + Z
Windows klaviaturasida oxirgi amalni bekor qilish qaysi tugmalar bilan bajariladi? | Ctrl + Z | Ctrl + C | Ctrl + P | Ctrl + A
«Minecraft»da o'yinchi asosan nima bilan quradi? | Bloklar bilan | Kartalar bilan | Mashinalar bilan | Sehr bilan
«GTA: San Andreas» bosh qahramoni kim? | CJ | Niko Bellik | Tommi Versetti | Trevor
Eng ko'p sotilgan video o'yin qaysi? | Minecraft | Tetris 99 | FIFA 10 | Among Us
""")

MIND = _list("""
Bir asr necha yil? | 100 | 10 | 50 | 1000
Bir haftada necha soat bor? | 168 | 144 | 172 | 156
Bir yilda necha hafta bor (taxminan)? | 52 | 48 | 50 | 56
Yilning qaysi oyi eng qisqa? | Fevral | Aprel | Iyun | Noyabr
Bir gektar necha kvadrat metr? | 10 000 | 1 000 | 100 | 100 000
Bir tonna necha kilogramm? | 1000 | 100 | 500 | 10 000
Kvadratning nechta diagonali bor? | 2 | 1 | 4 | 0
Kubning nechta yog'i (tomoni) bor? | 6 | 4 | 8 | 12
To'g'ri burchak necha gradus? | 90 | 45 | 60 | 180
Rimcha «X» qaysi son? | 10 | 5 | 50 | 100
Rimcha «L» qaysi son? | 50 | 10 | 100 | 500
Rimcha «IX» qaysi son? | 9 | 11 | 4 | 6
Eng kichik tub son qaysi? | 2 | 0 | 1 | 3
Pi soni taxminan nechaga teng? | 3,14 | 2,71 | 1,62 | 4,13
Yarim soatda necha soniya bor? | 1800 | 180 | 3600 | 900
Qanday narsa quritgan sari o'zi ho'l bo'ladi? | Sochiq | Quyosh | Shamol | Dazmol
Qancha ko'p olsangiz, shuncha kattalashadigan narsa nima? | Chuqur | Hamyon | Shar | Daftar
Doim keladi, lekin hech qachon yetib kelmaydi. Bu nima? | Ertaga | Poyezd | Qish | Mehmon
Savatda 5 ta olma bor edi, 2 tasini oldingiz. Sizda nechta olma bor? | 2 | 3 | 5 | 7
Otaning yoshi 40 da, o'g'li 10 da. Necha yildan keyin ota o'g'lidan 2 baravar katta bo'ladi? | 20 | 10 | 15 | 30
Shifokor 3 ta dori berib, har yarim soatda bittadan iching dedi. Dorilar qancha vaqtga yetadi? | 1 soat | 1,5 soat | 2 soat | 3 soat
3 ta tovuq 3 kunda 3 ta tuxum qo'ysa, 6 ta tovuq 6 kunda nechta tuxum qo'yadi? | 12 | 6 | 9 | 18
Qaysi oyda 28 kun bor? | Hamma oylarda | Faqat fevralda | Faqat aprelda | Hech qaysisida
""")


def _math() -> list:
    out = []
    for a, b in ((6, 7), (8, 9), (9, 7), (6, 9), (12, 5), (11, 11), (13, 4), (15, 6), (14, 7), (16, 5), (25, 4), (18, 3), (15, 15), (19, 5), (22, 6)):
        r = a * b
        out.append((f"{a} × {b} nechaga teng?", *map(str, (r, r + a, r - b, r + 10))))
    for a, b in ((48, 27), (125, 75), (99, 86), (340, 160), (77, 58), (250, 185)):
        r = a + b
        out.append((f"{a} + {b} nechaga teng?", *map(str, (r, r + 10, r - 10, r + 1))))
    for a, b in ((100, 37), (250, 85), (1000, 1), (81, 18), (500, 125), (143, 67)):
        r = a - b
        out.append((f"{a} − {b} nechaga teng?", *map(str, (r, r + 10, r - 10, r + 1))))
    for p, n in ((10, 350), (20, 150), (50, 86), (25, 200), (30, 90), (15, 200), (75, 40), (5, 500)):
        r = p * n // 100
        out.append((f"{n} ning {p} foizi nechaga teng?", *map(str, (r, r + 5, r * 2, r + 12))))
    for n in (9, 11, 13, 15, 20, 25):
        out.append((f"{n * n} ning kvadrat ildizi nechaga teng?", *map(str, (n, n + 1, n - 2, n + 4))))
    for row, r, *w in (("3, 6, 9, 12", 15, 14, 16, 18), ("1, 4, 9, 16", 25, 20, 24, 36), ("81, 27, 9, 3", 1, 0, 2, 6), ("5, 10, 20, 40", 80, 50, 60, 100), ("100, 90, 81, 73", 66, 64, 65, 63),
                       ("2, 3, 5, 7, 11", 13, 12, 14, 15), ("1, 2, 6, 24", 120, 48, 72, 96)):
        out.append((f"Ketma-ketlikni davom ettiring: {row}, ...", *map(str, (r, *w))))
    return out


MIND += _math()
