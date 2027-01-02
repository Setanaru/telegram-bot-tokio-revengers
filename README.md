# 🏯 Tokyo Revengers — Telegram o'yin bot

Do'stlar uchun to'dalar urushi o'yini: to'da tuzing, Tokio ko'chalarini egallang, hududlarni rivojlantiring,
ittifoq tuzing va admin urushni yoqqanda bikelaringizni minib jangga chiqing.

## Ishga tushirish

1. Python 3.10+ o'rnating.
2. Kutubxonalarni o'rnating:
   ```bash
   pip install -r requirements.txt
   ```
3. Papkadagi tayyor `.env` faylini oching va to'ldiring:
   - `BOT_TOKEN` — @BotFather'dan olingan token
   - `CHANNEL_ID`, `GROUP_ID` — rasmiy kanal va guruh (`@nom` yoki `-100...` raqami)
   - `ADMIN_IDS` — sizning Telegram ID raqamingiz (@userinfobot orqali bilib olasiz)
4. **Botni kanalga ham, guruhga ham admin qilib qo'shing**, aks holda obunani tekshira olmaydi.
5. Ishga tushiring:
   ```bash
   python main.py
   ```

## Hostingda (Pterodactyl va shunga o'xshash panellar)

Papka tuzilishini **o'zgartirmang** — `bot/` papkasi butunligicha turishi kerak:
```
/home/container/
├── main.py           ← panel shu faylni ishga tushiradi
├── app.py            ← xuddi shu fayl (panel app.py ni ishga tushirsa)
├── requirements.txt
├── .env
└── bot/
    ├── main.py, db.py, game.py, ...
    └── handlers/ ...
```
Panelning *Startup* bo'limida ishga tushiriladigan faylni (`PY_FILE` / *App py file*) **`main.py`** qiling.
`bot/` ichidagi fayllarni tashqariga chiqarmang (tashqi `main.py` va `bot/main.py` — ikki xil fayl!), aks holda
`ImportError: attempted relative import with no known parent package` xatosi chiqadi.

### Noldan o'rnatish

1. Zipni serverga yuklab, `/home/container/` ichiga oching (Unarchive).
2. Botni bir marta yoqing — `.env` fayli o'zi paydo bo'ladi. Uni oching va to'ldiring: `BOT_TOKEN`, `ADMIN_IDS`, `CHANNEL_ID`, `GROUP_ID`, `PAY_CARD`, `PAY_CARD_OWNER`.
3. Bazani (`tokyo.db`) bot o'zi yaratadi. Unga tegmang.
4. Botni yoqing. Sozlamada xato bo'lsa, bot konsolda va adminga o'zbekcha yozib beradi.

### Eski versiyadan yangilash

Zipda `.env` va `tokyo.db` yo'q, shuning uchun ustidan ochsangiz ham sozlama va o'yinchilar o'chmaydi.

1. Admin tasdig'ini kutayotgan to'lovlarni avval hal qiling (packlar tarkibi o'zgargan).
2. Botni to'xtating, `tokyo.db` ni kompyuteringizga yuklab oling (ehtiyot nusxa).
3. Eski `bot/` papkasini o'chirib, yangi `bot/` va `main.py` ni yuklang. **`.env` va `tokyo.db` ga tegmang.**
4. Botni yoqing — baza o'zi yangilanadi, o'yinchilar saqlanadi, hududi yo'qlarga bir marta ko'cha beriladi.

## Fayllar

| Fayl | Nima bor |
|---|---|
| `bot/data.py` | **Barcha raqamlar**: jangchilar, narxlar, daromad, ko'chalar — o'zgartirish shu yerda |
| `bot/game.py` | O'yin mantiqi: daromad, jang algoritmi, hujum natijasi, fon vazifalari |
| `bot/world.py` | Ishlar, arena, urush jadvali, haftalik mukofot |
| `bot/season.py`, `bot/handlers/seasons.py` | 🎩 Don taxti, mavsum ochkolari, chempionlar tarixi, mavsumni yangilash va rejalash |
| `bot/saga.py` | 📖 Bosqin hikoyasi: 1 soatlik jang (18 bob va epilog, hammasi guruh va jonli xabarda, kanalga chiqmaydi), chang qoplaguncha haqiqiy yo'qotishlar (`SEEN`), chegara yopilishi, yashirin natija (`INV_FIGHT_SEC`, `INV_OPEN_SEC`) |
| `bot/front.py` | 📡 Jang jurnali va xaritasi: chegaradagi 5 joyda har daqiqada nima bo'layotgani, kelganlar va haqiqiy yo'qotishlar |
| `bot/nights.py`, `bot/nights_text.py` | 🎬 Mavsum ssenariysi: urushsiz kechalarda voqea (`SEASON_NIGHTS`): 5 sahnali tanlovli hikoyalar, personajlar turniri, Uchlik, bosqin. Admin panel → Voqealar → Mavsum taqvimi |
| `bot/trouble.py` | 🌩 Kulfatlar: urushsiz kunlarda qiyinchilik, vaqtida chorasi ko'rilmasa zarar yoki ertagacha kuchsizlanish (`TROUBLE_*`). Admin panel → Voqealar → Mavsum taqvimi → Kulfatlar |
| `bot/twist.py` | ⚡️ Urush ichidagi burilishlar: tuman, jala, qo'shimcha hujum, nishon ko'cha (`TWIST_*`) |
| `bot/girls.py`, `bot/handlers/girl.py` | 🎀 Support girl'lar (`GIRLS`): hududga qo'yilmaydi, butun to'daga ishlaydi: biri hamma hududlar daromadini oshiradi, biri to'da xarajatlarini, biri to'da yeydigan oziqni kamaytiradi. 1-darajada keladi, yuanga `GIRL_MAX` gacha oshiriladi. Tushish ulushi `w`, emojisi va foizi `bot/data.py` da |
| `bot/stroll.py` | 🚶 Uchlik shaharda: bir soat davomida har 5 daqiqada bitta to'daning personaji bilan mushtlashadi, avval oxirgi bosqinda ko'ziga tushganlarni topadi, u 24 soat dam oladi va 3 kun kuchsizlanadi (`STROLL_*`). Admin panel → Voqealar → Uchlik |
| `bot/plots.py`, `bot/plots_*.txt` | 🎬 106 ta bosqin ssenariysi: har bosqinda ikkitasi tushadi, hammasi chiqib bo'lmaguncha takrorlanmaydi. Yangisini shu fayllarga qo'shsa bo'ladi (`@ Nomi`, keyin beshta `# Bob sarlavhasi` va matni) |
| `bot/invasion.py`, `bot/handlers/invade.py` | 🚨 Bosqin: boshqa shahar Doni, chegara, uylarga hujum, bekor qilish; admin nazorati |
| `bot/progress.py` | Obro', daraja, kunlik/haftalik/umrbod vazifalar |
| `bot/msg.py` | Xabarlar navbati (Telegram limitlari uchun) |
| `bot/middleware.py` | Navbat, obuna, blok va ro'yxatdan o'tish tekshiruvi |
| `bot/handlers/city.py` | Hudud bozori, Don, mavsum va bosqin sahifalari |
| `bot/news.py`, `bot/quiz.py`, `bot/quiz_data.py`, `bot/quiz_more.py`, `bot/quiz_game.py`, `bot/quiz_city.py`, `bot/handlers/events.py` | 📰 Kanal yangiliklari, 📜 urush solnomasi, 🧠 quiz va savollar |
| `bot/premium.py`, `bot/handlers/looks.py` | ✨ Premium emoji, profil rasmi/videosi, unvon, nom almashtirish |
| `bot/handlers/life.py` | Vazifalar, ishlar, arena, mashg'ulot, promokod, taklif, qo'llanma |
| `bot/raiders.py` | 😡 Egasiz ko'chadan quvilgan bezorilar ertasi kuni o'yinchilarga bosqin qiladi (`RAID_*` sozlamalari) |
| `bot/qamal.py`, `bot/handlers/qamal.py` | 🏴 Qamal: urush kuni raqib to'da eng kuchli ittifoqlarning bir nechta ko'chasiga birdan bostirib keladi, ittifoqdoshlar birga himoya qiladi (`QAMAL_*`). Admin panel → Voqealar → Qamal |
| `bot/book.py`, `handlers/book.py` | 📖 Mavsum kitobi: voqealar `book` jadvaliga yoziladi, admin yuklab oladi, mavsum oxirida hammaga PDF boradi |
| `bot/tale.py`, `tale_text.py` | Kitob yozuvchisi (boblar, sahna tartibi) va uning gaplari |
| `bot/faces.py`, `handlers/face.py` | 📸 Sardorning rasmi: ro'yxatdan o'tishda va o'yindagilardan so'raladi, komiksda sardor shu rasm bilan chiqadi. Profil → 📖 Komiks |
| `bot/comic.py`, `pdf.py`, `fonts/` | Komiks rasmlari, sahifa tartibi, PDF yozuvchi va ochiq litsenziyali shriftlar (qo'shimcha kutubxona kerak emas) |
| `bot/kisaki.py` | Maxfiy hikoya (`KIS_*` sozlamalari, matnlari `bot/kisaki_text.py`) |
| `bot/casino.py`, `docs/kazino.html` | 🎰 Kazino: 8 ta o'yin va cheksiz demo, kuniga 5 marta 100–1000 ¥ (`CASINO_*`). Natijani bot chiqaradi va hisoblaydi, mini ilova faqat ko'rsatadi. Yopish: Admin panel → Voqealar → Kazino |
| `bot/giveaway.py`, `docs/index.html` | 🎮 O'yinli sovg'a: admin nomini va miqdorini yozadi, tugma mini ilovadagi kichik o'yinni ochadi, yutgan oladi. Sahifa GitHub Pages'da turadi (Settings → Pages → main, `/docs`); boshqa manzil bo'lsa, `.env` da `GIFT_URL` |
| `bot/demote.py` | 📉 Admin kartasidan o'yinchini 10–50% pasaytirish |
| `bot/guide.py` | 📖 Qo'llanma mavzulari (raqamlar `data.py` dan o'zi olinadi) |
| `bot/handlers/menu.py` | Start, ro'yxatdan o'tish, menyu, profil, to'da, do'kon, reyting, ish |
| `bot/handlers/territory.py` | Hududlar, rivojlantirish, ta'mirlash, sotish, qo'riqchilar |
| `bot/handlers/war.py` | Urush, hujum tarkibi, yordam so'rash, qo'mondon buyrug'i |
| `bot/handlers/vip.py` | 💎 VIP do'kon: kartaga to'lov, chek, admin tasdig'i, kunlik VIP sovg'a, /paysupport |
| `bot/handlers/alliance.py` | Ittifoq: yaratish, qo'shilish, sozlash, chiqish, xiyonat |
| `bot/watch.py`, `bot/handlers/live.py` | 📡 Real-time view game: kuzatuv, signallar, avto-tuzatish |
| `bot/handlers/admin.py`, `people.py`, `promos.py`, `orders.py`, `unions.py` | Admin panel (`/admin`): bosh sahifa va voqealar; o'yinchi kartasi va berish; promokodlar; to'lovlar; ittifoqlar |
| `bot/bans.py`, `bot/handlers/bans.py` | ⛔ Bloklash: sababi, muddati (o'zi ochiladi) va bloklanganlar ro'yxati |
| `bot/tune.py`, `bot/handlers/rules.py` | 🎛 Qoidalar va qiyinlik: asosiy sonlarni admin paneldan o'zgartirish (`RULES`), standart qiyinlik `HARD` |
| `bot/acts.py`, `docs/hisobot.html` | 📱 Yordamchilar ishlarining hisoboti (mini ilova) va har birini bekor qilish |
| `bot/staff.py`, `bot/sure.py`, `bot/handlers/staff.py` | 👮 Yordamchi adminlar: 23 ta vazifa (`ROLES`), har biri «o'zi bajaradi» yoki «ruxsat bilan» (`sure.py` so'rovni bosh adminga olib keladi) |

## O'yin qoidalari (qisqacha)

- Ro'yxatdan o'tganda: 500 ¥, 500 🍙 oziq, 4 ta 🎒 Talaba va **har doim 1 ta ko'cha**. 48 soat hech kim hujum qila olmaydi (o'zi birovga hujum qilsa, himoya tugaydi).
- Shundan tashqari **20 ta egasiz ko'cha** ochiq turadi; olinganlari o'rniga bot o'zi yangisini ochmaydi, admin panelda (🏙 Egasizlar) qo'shiladi. ⚔️ Urush → 🏙 Egasiz ko'chalar ichida 1–4-toifa bo'limlari bor. 3 daqiqa ichida boshqa to'da kelmasa, borgan to'da oladi (jami 5 ta hududgacha).
- Hamma ko'chasini yo'qotgan to'daga 24 soatdan keyin yangi ko'cha beriladi (72 soatda bir marta).
- **Odam soniga chegara yo'q**: na to'dada, na hujumda, na qo'riqda. Kuchli istagan kuchsizga hujum qila oladi, hech kimga bonus yo'q. Yagona istisno — yangi o'yinchining 48 soatlik himoyasi (`NEWBIE_SHIELD_H`).
- ☠️ **Talofat**: yiqilganlarning ~35% i joyida halok bo'ladi, qolgani palataga yotadi. Safining 75% i yiqilgan tomon qochadi.
- 🎩 **Tokio Doni**: birinchi Don — eng kuchli to'da sardori (yangi mavsumda 48 soatdan keyin). Keyin taxt faqat jangda olinadi: Don qarorgohini egallagan yangi Don bo'ladi.  3 kun kirmagan Don taxtdan tushadi.
- 🚨 **Bosqin** (admin chaqirganda; shanba 18:00 avtomatigi standart holatda o'chiq): boshqa shahar Doni bostirib keladi, hamma chegaraga odam (uydagilar yoki to'g'ridan-to'g'ri ko'cha qo'riqchilari) va bittadan personaj yuboradi. Dushman safida ham o'z personajlari bor (`INV_HEROES`: yollangan uchlik yoki shahar jamoasi, admin tanlaydi). Uchlikning shartini ham admin tanlaydi (`INV_PACTS`): faqat chegara (yutsa ham, yutqazsa ham shaharga kirmaydi), vaqti cheklangan (jang yarmida ketadi, Don uchliksiz davom etadi) yoki oxirigacha (qolgan kuchi bilan yo'ldagi eng qattiq qo'riqlangan `INV_WAY` ta ko'chada va Don hududida urishadi). Kuchlar, foizlar, dushman personajining darajasi va kim uni to'xtata olishi o'yinchilarga ko'rsatilmaydi: bu faqat admin oynasida bor, natija jang oxirigacha sir. Yuborilgan odam jang tugaguncha qaytarilmaydi, sahifada eng ko'p kuch yuborgan 10 ta to'da ko'rinadi. Chegarada kasalxona yo'q: yiqilganlarning hammasi halok bo'ladi, yutganda ham kamida 40% (`INV_DEATH_*`), ko'p yuborgan to'da ko'proq foizini yo'qotadi. G'alabada o'lja bo'linadi; mag'lubiyatda 15% naqd pul ketadi, omon qolgan dushman ko'chalarga (qo'riqchi to'xtata oladi) va uydagi odamlarga hujum qiladi (`INV_*`). Bosqinchi Don Shibuya chorrahasini egallab, shahar odamlarining 30% i qadar qo'riqchi qo'yadi (`INV_GARRISON`); urushda ozod qilgan sardor yangi Don bo'ladi.
- 🏪 **Hudud bozori**: ko'chani faqat boshqa o'yinchiga sotish mumkin. E'lon kimdir sotib olguncha turadi, narxni sotuvchi qo'yadi. Oxirgi ko'cha va Don qarorgohi sotilmaydi. Bir sardor kuniga 1 ta sotadi va 1 ta oladi (`MARKET_PER_DAY`). Sotib olingan ko'chaning o'zi 24 soat himoyada turadi (`MARKET_SHIELD_H`), xaridorning boshqa ko'chalari emas. Juda qimmat (2×), juda arzon, o'zaro takroriy va kunma-kun savdolar «📡 Real-time» bo'limiga signal bo'lib chiqadi (`SALE_*`).
- 🗓 **Mavsum**: muddat tugaganda top 10 avtomatik yoziladi (taxtdagi Don 1-o'rin, qolganlar ochko bo'yicha), yangisi qachon boshlanib necha kun davom etishini admin belgilaydi. ochko = obro' + kuch/5 + har ko'cha 200 + Don 1000. Tugaganda top-10, Don va rekordlar abadiy tarixga yoziladi, 1–3-o'rin 14/7/3 kun VIP oladi.
- Jangdan keyin ko'chada 2 daqiqa tinchlik. Bitta ittifoqda ko'pi bilan 5 to'da.
- 📋 Har kuni 5 ta (urush kuni 7 ta) vazifa, 4 tasiga sandiq; 7 ta haftalik; 16 yo'nalishda 64 bosqich umrbod yutuq.
- 💼 Ishlar (har turidan kuniga 5 marta, `MISSION_DAILY`), 🥊 Arena (kuniga 6 jang, yo'qotishsiz), 🏋️ Mashg'ulot, 🎁 kunlik sovg'a, 📨 taklif, 🎟 promokod.
- ✨ Obro' darajani oshiradi; dushanba 00:00 da haftaning eng faol 10 to'dasi pul oladi. Vaqtlar — Toshkent bo'yicha.
- Har hudud soatiga yuan va 40 🍙 oziq beradi (zarar bilan kamayadi), «💴 Daromad»dan yig'iladi.
- Hamma yeydi: qo'riqda 🎒 40, 👊 60, 🛵 80, 🏏 100 oziq/kun, uyda shuning 25% i. Oziq tugasa qo'riqchilar uyga ketadi va har kuni odamlarning ~10% i to'dani tashlaydi.
- 🍙 Oziq bozori: 200 oziq sotish → 150 ¥, 200 oziq sotib olish → 160 ¥.
- Sardor qo'riqchilarni xohlagan payt yuboradi (➕). Chaqirib olish (➖) yuborilganidan 4 soat keyin mumkin, urush paytida istalgan payt.
- Guruhda `/status` yozilsa, bot yozgan odamning ma'lumotlarini chiqaradi; kimningdir xabariga javob (reply) qilib yozilsa — o'sha odamnikini (bot guruhda admin bo'lishi kerak). Guruhda odamlar soni va turlari, hududlar, mashg'ulot, mototsikllar va kuch ko'rsatilmaydi.
- Odam narxi: 🎒 125, 👊 200, 🛵 300, 🏏 400 ¥; sardor darajasi 10 dan baland bo'lsa 150, 230, 330, 440 ¥.
- Jangchilar: 🎒 Talaba → 🏏 Kaltakchi → 🛵 Mopedchi → 👊 Bezori → 🎒 (ustun tur +50% zarba).
- Hudud 1–5 darajagacha rivojlanadi; har hujumda zarar ko'radi va daromadi pasayadi — ta'mirlash kerak.
- Sardorda ko'pi bilan 5 ta hudud bo'ladi. Hudud urushda olinadi (raqibdan yoki egasiz ko'cha) yoki bozorda boshqa sardordan sotib olinadi.
- Qo'riqchilar 12 soatdan keyin dam olishga uyga ketadi. Qo'riqchisiz hudud jangsiz qo'ldan ketadi.
- Birdaniga ko'pi bilan 3 ta hujum (`ATTACKS_MAX`): keyingisi uchun yuborilganlardan biri uyga qaytishi kerak.
- Hujumga faqat mototsikli bor a'zolar chiqadi (mopedchining o'z mopedi bor); hujumchilar 5 daqiqa yo'lda yuradi (`WAR_TRAVEL_MIN`), jang 3 daqiqa davom etadi (`FIGHT_SEC`), keyin ko'chada 2 daqiqa himoya yonadi.
- 🤝 Ittifoqlar ochiq (`ALLIANCE_ON` — `bot/data.py`; `.env` da `TR_ALLIANCE=0` butunlay yopadi). 10-daraja va undan yuqori, 5 ta hududi bor sardor 5000 ¥ ga ittifoq yaratadi (`ALLIANCE_LEVEL`, `ALLIANCE_PRICE`): nomi, rasmi, shiori bilan.
- Ochiq ittifoqqa 10-darajaga yetmaganlar qo'shiladi; egasining taklif havolasi bilan kirgan do'st istalgan darajada, yopiq bo'lsa ham qo'shiladi. Ko'pi bilan **4 ta kapitan** (`CAPTAINS_MAX`), ular daromadining 5% qo'mondonga o'tadi.
- Kapitan hujum paytida qo'mondondan yordam so'raydi → qo'mondon buyruq beradi → ko'ngillilar odam yuboradi (guruhga xabar chiqadi). Yordamchilar jang bo'lmasa istalgan payt qaytadi.
- Qo'mondon roziligisiz chiqish — xiyonat, butun ittifoqqa xabar boradi.
- Hududsiz to'da «Ishga borish» orqali pul topadi.
- 🚧 **To'siq**: ko'chaga kirishga 1–7 darajali to'siq qurish mumkin (400 ¥/300 HP … 16000 ¥/12000 HP). Hujumchilar uni 3 urinishda buzishi kerak (🏏 kaltakchi 1.5× tez buzadi), buzolmasa hujum qaytariladi. To'siq ustida hujumchilardan ham odam yiqiladi. Shikastlangan to'siq 1 HP = 0.2 ¥ dan tiklanadi.
- 🏥 **Palatalar**: boshida 2 ta. Yangisi 300 ¥ dan boshlanadi, har biri +150 ¥ qimmatlashadi (ko'pi bilan 200). Jangda yiqilganlarga joy yetmasa: 10% janglarda ular vafot etadi, 90% da to'dani tashlab ketadi.
- 🚔 **Politsiya**: jangda kelish ehtimoli 3% + har bir jangchi uchun 1.5% (ko'pi bilan 50%). Kelsa, sardorga «🏃 QOCHISH!» tugmasi boradi: 3 daqiqada bossa har yigit 10% ehtimol bilan, bosmasa 50% ehtimol bilan 12 soatga qamaladi. Garov — 100 ¥/kishi. Qochgan qo'riqchilar postni tashlab ketadi.
- Qo'riqchilarni 1/10/100 tadan yuborish/chaqirish, «⚖️ teng taqsimlash» va urushda «🔎 To'da qidirish» — ko'p o'yinchi uchun.

- 🏙 **Toifalar**: 💎 ×1.6, 🥇 ×1.25, 🥈 ×1, 🥉 ×0.8 daromad. Yangi o'yinchiga 2–4-toifa beriladi. Egasiz 💎/🥇 ko'chalarni mahalliy to'da (🥷) qo'riqlaydi.
- 🕵️ **Razvedka**: o'z odami 500 ¥ (60/40), maxsus josus 1 000 ¥ (80/20). Kuchli himoya omadni 35% gacha kamaytiradi.
- ⚔️ **Jang** (`bot/battle.py`): kuch = √(hujum × chidam) × son. Tur ustunligi, mashg'ulot, mototsikl, ko'cha darajasi, personaj va razvedka hisobga kiradi, omad ±2% (`BATTLE_*`). O'lim kuchlar nisbatiga bog'liq (5–65%). Jang ketayotgan 3 daqiqada yetib kelgan to'dalar ham qo'shiladi (hamma hammaga qarshi, bir ittifoqdagilar birga). Himoya yonguncha yo'lga chiqqanlar himoya tugashini kutib, ko'chaning hozirgi egasi bilan urishadi.
- 🎩 **Don hududi** — Shibuya chorrahasi, 270 ¥/soat, 5 ta hudud chegarasiga kiradi.
- 👑 **Haqiqiy Don**: taxtni ketma-ket 3 urush kunida (bir kunda necha marta ochilsa ham 1 kun, Toshkent vaqti) va 6 sutkada bir daqiqaga ham boy bermagan sardor. Darbarlik (kunlik 1%) o'chirilgan, `TRIBUTE = 0.01` qilinsa qaytadi; taxt ketsa hisob 0 dan boshlanadi. Sozlamalar: `REAL_DON_*`, `TRIBUTE*` (`bot/data.py`), kod `bot/don.py`.
- 💴 **Pul muvozanati**: hudud daromadi `LEVEL_INCOME`, vazifa, ish va boshqa mukofotlar `bot/data.py` da.
- 🌃 **Tungi ko'cha**, 🏁 **poyga** (kuniga 5), 🏮 **festival** (1 soatdan: 8–9, 13–14, 19–20; e'lon faqat kanalga): har kuni qiladigan ishlar. Kunlik 8 vazifa, 2 ta sandiq.
- 🏦 **Bank**: 🔐 safe (reytingda ko'rinmaydi, talanmaydi), 📦 oziq ombori (yeyilmaydi), 💳 kredit (daraja × 200 ¥, ko'pi bilan 4 000 ¥; 1/3/7 kunga +5/12/25%), 📈 omonat (ko'pi bilan 10 000 ¥; +1/3/8%). Kredit qaytmasa bank o'zi undiradi: qo'l, safe, omonat → ko'chalardagi daromad → oziq → mototsikl → yigitlar → ko'chalar (yarim narxda; 4 yigit va 1 ko'cha qoladi), qarz yopilguncha har topilgan pul olinadi, kuniga +10% jarima, 14 kun kredit yo'q. Qarzdor bozorda ko'chani qiymatidan qimmat ololmaydi va arzon sotolmaydi. Sozlamalar `bot/data.py` da.

## 💎 VIP packlar (kartaga to'lov + admin tasdig'i)

1. `.env` faylida `PAY_CARD` (karta raqami) va `PAY_CARD_OWNER` (karta egasi) ni yozing.
2. O'yinchi «💎 VIP do'kon»da packni tanlaydi → bot summani va karta raqamini ko'rsatadi.
3. O'yinchi pulni o'tkazib, «📸 To'ladim — chek yuborish»ni bosadi va chek rasmini (yoki PDF) yuboradi.
4. Chek barcha adminlarga «✅ Tasdiqlash / ❌ Rad etish» tugmalari bilan keladi.
5. Admin kartaga pul tushganini tekshirib tasdiqlasa — pack darhol beriladi va o'yinchiga xabar boradi.
6. 🏷 Chegirma: admin panel → «🏷 Packlarga chegirma» (5–90%, 1–7 kun, bayram nomi, qaysi packlarga). Muddati tugasa o'zi o'chadi.

| Pack | Narx | Ichida |
|---|---|---|
| 🎒 Boshlang'ich (bir martalik) | 5 000 so'm | 1 800 ¥, 1 200 🍙, 3 eski moto, +1 palata, 2 marta nom almashtirish |
| 🥉 Bronza | 15 000 so'm | 3 800 ¥, 2 000 🍙, 1 ko'cha mototsikli, +3 palata, 2 marta nom |
| 🥈 Kumush | 35 000 so'm | 9 800 ¥, 5 500 🍙, 4 ko'cha mototsikli, +8 palata, 3 marta nom, profilga **rasm** (30 kun) |
| 🥇 Oltin | 75 000 so'm | 22 000 ¥, 12 800 🍙, 💎 1-toifa hudud, 🛡 48 soat himoya, har turdan 5 tadan yigit, 5 kuchli moto, +18 palata, 5 marta nom, profilga **rasm va video** (30 kun) |
| 👑 VIP obuna | 25 000 so'm | 3 200 ¥, 2 500 🍙, VIP 30 kun, nomni har kuni bepul almashtirish, profilga **rasm va video** |
| 🕵️ Josuslar ustasi | 12 000 so'm | 🥷 maxsus ko'cha josusi 30 marta |
| 🎴 Personaj pack | 20 000 so'm | 1 ta premium personaj (random, mavsum oxirigacha; bori yana tushsa, o'rniga 10 000 ¥), 2 000 🍙 |
| 🎀 Support girl pack | 20 000 so'm | 1 ta support girl (random, mavsum oxirigacha; bori yana tushsa — 5 000 ¥) |

VIP (faqat 👑 VIP obunada): hududlardan +15% yuan va oziq, daromad 24 soatgacha to'planadi, har kuni 200 ¥ + 200 🍙, ✨ premium emojilar, 🎖 unvonlar, 🎭 belgi, 🗣 sardor shiori (`MOTTO_LEN`; /status ostida va jangda yutganda; admin o'chira oladi).
Kuchaytirish narxi (`HERO_COST*`): bepul 200 ¥, premium 1 000 ¥, rare va legendar 2 000 ¥ × daraja raqami.
🔥 Skillar (`HERO_SKILLS`, `HERO_SKILL_*`): premium personajniki 5-darajada ochiladi, bosqinchilarniki doim ochiq; jang qizigach yonadi, personaj yiqilsa o'chadi. Skill ko'rsatilgan quvvatga qo'shilmaydi.

🩸 Zankuro bilan jangda yiqilgan personaj og'ir yara oladi, `ZAN_KILL` (3) marta yiqilgani halok bo'ladi (darajasi `ZAN_MONSTER` (40) dan yuqori bo'lsa, birinchi yiqilishdayoq): o'zi ketadi, artefaktlari sumkaga qaytadi. Yaralari soni sahifasida ko'rinadi, mavsum oxirigacha tuzalmaydi. Bosqin bekor qilinsa, yara ham, halok bo'lgan personaj ham qaytadi.

🧠 Ko'rsatkichlar (`HERO_SELF`): har personajda zarba, himoya, chidamlilik, tezlik va IQ bor, bir toifadagilarning umumiy kuchi teng. Mikey va Drakenning kuchi faqat bosqinda, darajasi oshgan sari keskin ochiladi (`HERO_PEAK`). IQ si raqib personajinikidan baland bo'lsa, kuchsizroq saf (raqibning kamida 60%) ham 35% gacha ehtimol bilan yutish yo'lini topadi (`HERO_IQ_*`, `battle.outwit`).

Personajlar ro'yxati, ismlari, kuchi, artefaktlar va narxlar `bot/data.py` dagi `HEROES`, `HERO_*`, `ARTIFACTS` da. Kalitlarni (masalan `mikey`) o'zgartirmang, `name` ni o'zgartirish mumkin. Rasmlari: `/admin` → 🖼 Personaj rasmlari.
Oltin pack himoyasi birovga yoki egasiz ko'chaga hujum qilinsa yechiladi. Hududi 5 ta bo'lgan odamga 1-toifa ko'cha joy bo'shaguncha kutib turadi. Boshlang'ich packdan boshqasi cheklovsiz qayta olinadi; muddati tugamagan pack qayta olinsa, faqat mukofotlari beriladi, muddat uzaytirilmaydi.
Qoida: qimmatroq pack shu pulga olinadigan arzonlarining har qanday to'plamidan ko'proq beradi. `VIP_PACKS` ni o'zgartirganda shuni saqlang.

### 🧠 Quiz

Admin guruhda `/quiz 10` yozadi (1–50 savol), `/quiz stop` to'xtatadi. Har savolga 20 soniya. Javoblar tartibi har bir odamda boshqacha. Quiz davomida guruhda yozilgan hamma xabar (adminlarniki ham) o'chiriladi: botda «Xabarlarni o'chirish» huquqi bo'lsin. Oxirida natijalar guruhga chiqadi:
1-o'rin 500 ¥, 2-o'rin 300 ¥, 3-o'rin 200 ¥, 4–10-o'rin 50 ¥ dan (botda ro'yxatdan o'tganlarga). Ball teng bo'lsa, tezroq javob bergan yutadi.
Mavzular va mukofot miqdori: `/admin` → 🧠 Quiz → 📚 Mavzular / 🎁 Mukofot.
O'z savolingizni qo'shish: `/admin` → 🧠 Quiz → ➕.

### 📰 Kanal

Bot kanalga e'lonlar, 📜 urush solnomasi va yangiliklar jamlanmasini yozadi. Kanalda botga «Xabar joylash» huquqi kerak.
Boshqarish: `/admin` → 📰 Yangiliklar.

### ✨ Premium emoji

1. Botni @BotFather'da ochgan akkauntda **Telegram Premium** bo'lishi kerak (Telegram qoidasi). Bo'lmasa, oddiy emoji chiqadi.
2. `/admin` → ✨ Emoji → emojini, `t.me/addemoji/Nomi` havolasini yoki «oddiy + premium» juftligini yuboring.
3. «👁 Sinab ko'rish» Telegram qabul qilganini tekshiradi.
4. VIP o'yinchining botida va botning kanal/guruhga o'zi yozgan xabarlarida chiqadi. Oddiy a'zoga `/status`, `/top` va shaxsiy chat oddiy emojida. Kanalda Telegram ruxsat bermasa, xabar oddiy emoji bilan chiqadi; holati shu sahifada ko'rinadi.

### 🎭 Profil belgilari

VIP o'yinchi ismi yonidagi belgini faqat admin tuzgan ro'yxatdan tanlaydi (✨ Premium emoji ro'yxati bunga aralashmaydi).
`/admin` → 🎭 Belgilar → premium yoki oddiy emojini yuboring; o'chirish uchun belgini bosing. O'chirilgan belgini taqqanlarda 👑 chiqadi.

- Bir o'yinchida bir vaqtda faqat bitta tasdiq kutayotgan buyurtma bo'ladi; kuniga ko'pi bilan 5 ta buyurtma.
- Ikki admin bir vaqtda bossa ham pack faqat bir marta beriladi.
- Admin paneldagi «🧾 To'lovlar» — tasdiq kutayotgan cheklarni qayta yuboradi; «💎 VIP pack berish» — to'lovsiz sovg'a.
- Statistikada sotilgan packlar soni va jami summa ko'rinadi. Barcha buyurtmalar `orders` jadvalida saqlanadi.
- Palata (200) chegarasidan oshgan qismi yuanga aylantirib beriladi.
- Narxlar va tarkib `bot/data.py` dagi `VIP_PACKS` da.

## 📡 Real-time view game (kuzatuv)

`/admin` → 📡 Real-time view game (yoki `/live`). O'yindagi har bir pul, oziq va odam harakati qayerdan kelgani bilan yozib boriladi.

- **Jonli sahifa** — 5 soniyada bir o'zi yangilanadi: kim o'ynayapti, pul qayerdan kelyapti, so'nggi harakatlar.
- **📈 O'sish** — 1 soat, 24 soat, 7 kun bo'yicha; har bir o'yinchining pul manbalari.
- **💹 Iqtisod** — kuniga qancha pul paydo bo'ldi va sarflandi.
- **🚨 Signal** — 🔴 xato yoki hiyla, 🟠 shubhali, 📈 jadal o'sish, 🔧 avtomatik tuzatilgan.
- **🔒 Bo'limlar** — xato chiqqan bo'limni tuzatilguncha hammaga yopish.
- **Avto-tuzatish** — mukofot qoidadan ko'p olinsa, ortiqchasi qaytariladi va bo'lim o'yinchiga 24 soat yopiladi. «↩️ Xato emas» hammasini tiklaydi.

Bot o'z kodini o'zgartirmaydi: «📄 Xatoning to'liq matni»ni dasturchiga yuboring. Chegaralar `bot/watch.py` boshida. Yangi mukofot qo'shsangiz, `GAINS` ga ham yozing.

## 🛠 Admin panel

Bosh sahifada holat, urush tugmasi va 6 ta bo'lim bor: ⚔️ Voqealar, 👥 O'yinchilar, 💎 To'lovlar, 📢 E'lonlar, 📡 Kuzatuv, ⚙️ Sozlamalar (`SECTIONS`, bot/handlers/admin.py).

- **Urush**: 1/2/3 soatlik (o'zi tugaydi) yoki cheksiz; «🗓 Urush jadvali» — haftaning har kuniga alohida vaqt va davomiylik, bir martalik urushlar ham (`bot/warplan.py`). Tugaganda guruhga hisobot.
- Kanaldagi har bir post ostida bot havolasi turadi (`BOT_LINK`, `bot/config.py`).
- **Voqealar**: 💥 x2 daromad (2/6/24 soat), 🚨 bosqin nazorati (dushman soni, turi, mototsikli, vaqti va oqibatlarini tanlash, zarbasi, chidami, talofat va talash foizlari, taqvimdagi bosqinga qo'llash, yo'ldagisini o'zgartirish, yo'ldagisini yoki bo'lib o'tgan oxirgi 3 tasidan istaganini bekor qilish: zarar qaytadi, mukofot (pul, obro') olib qo'yiladi, kitobdagi boblari va 2 kunlik xabarlari o'chadi — `tokyo.db.undo` bekor qilishdan oldingi nusxa), 🎁 hammaga sovg'a (kimga va qanchaligini ko'rib, tasdiqlaysiz), 🎟 promokod — kanalga tugma bilan avtomatik chiqadi (`/promos`, `/delpromo KOD`).
- **📢 Xabar** — istalgan turdagi pochta (matn, rasm, video, fayl, ovoz, stiker, albom, so'rovnoma) havolali va o'yin tugmalari bilan; kimga borishi tanlanadi, kanal va guruhga ham chiqarsa bo'ladi (`bot/handlers/mail.py`).
- **O'yinchi kartasi**: pul, oziq, odam, pack va ko'cha berish-olish, hududlari, tarixi, taklif qilganlari, ittifoqi, xabar yozish, pasaytirish, bloklash.
- **📅 Reja** (📢 E'lonlar ichida) — promokod va quizni oldindan belgilash: kuni, soati, miqdori, bir marta, har kuni, kunora yoki har hafta. Vaqti kelganda o'zi chiqadi (`bot/agenda.py`).
- **⛔ Bloklanganlar** — kim, qachon, kim tomonidan, nima uchun va qachongacha bloklangani; qidirish, sabab bo'yicha saralash, blokdan chiqarish. Muddatli blok (1–30 kun) o'zi ochiladi (`bot/bans.py`).
- **🤝 Ittifoqlar** — hamma ittifoq, a'zolari va kuchi; a'zoni chiqarish, egalikni o'tkazish, rasm va shiorini o'chirish, tarqatish.
- **🎛 Qoidalar va qiyinlik** (⚙️ Sozlamalar ichida) — umumiy qiyinlik (Oson 70% … Dahshat 200%, standart 130%) va 50 ga yaqin qoida: daromad, narxlar, mototsikl va mashg'ulot, limitlar, urush, ittifoq, yordamchilar chegarasi. 💎 Packlar bo'limida har packning narxi va ichidagi hamma miqdor (yuan, oziq, yigitlar, mototsikl, palata, josus, personaj, muddat …), VIP imtiyozlari ham o'zgaradi. O'zgarish darrov hamma joyga (qo'llanma va quizga ham) tushadi, «↩️ Asliga» qaytaradi.
- **👮 Yordamchi adminlar** — har biriga 23 ta vazifadan keraklisini berasiz: ✅ o'zi bajaradi yoki 🙋 avval sizdan ruxsat so'raydi. Tayyor to'plamlar ham bor. Hamma ishi 📱 hisobotda turadi va bittadan bekor qilinadi.
- **🏙 Egasizlar** — egasiz ko'chalar soni (0–150) va **🏮 Festival** (yoqish/o'chirish, qayta e'lon).
- **🤖 AI yordamchi (ixtiyoriy)** — `GEMINI_API_KEY` yozilsa, admin botga shaxsiy chatda `/ai` bilan savol beradi, `/aiexit` bilan chiqadi. Fon tekshiruvi yangi xatolarni adminga xabar qiladi. Modelga token, email, karta, ID va o'yinchi ismlari yuborilmaydi. Bepul limit: `AI_DAILY_LIMIT`.
- **🥷 Bezorilar** — mayda bezorilar yuborish: necha kishi va nechta guruh ekanini tanlaysiz. Kuchli to'dalarning ko'chasiga boradi; 4 soat haydalmasa, ko'cha egasiz qoladi (`ROAM_*` sozlamalari).
- **🏴 Qamal** — keyingi qamal vaqti, mos ittifoqlar ro'yxati, qo'lda boshlash, bekor qilish va yoqib-o'chirish. Kuchi **🎛 Qoidalar → Qiyinlik**da o'zgaradi.
- **🐍 Kisaki** — maxfiy hikoyani boshqarish, faqat admin ko'radi.
- **🏠 Hududsizga ko'cha** — hududi yo'q hammaga bittadan.
- **📢 Obuna** — majburiy obuna: kanal va guruhni `.env` siz ulash: botni admin qilib qo'shing yoki `@nomi` ni yozing (yopiq guruhda `/ulash`).
- **📊 Statistika** — bugun kechaga nisbatan, xulosa va 5 sahifa: umumiy, o'yinchilar, o'yin, o'yin puli, savdo (`bot/handlers/stats.py`).
- **💾 Baza** — nusxasi faqat admin shaxsiy chatiga keladi; server ham har kuni `tokyo.db.backup` ni yangilaydi.
- **📜 Jurnal** — qaysi admin nima qilgani, admin bo'yicha saralanadi. Xavfli tugmalar avval «❓ Rostdanmi?» deb so'raydi. **🔧 Texnik** — botni vaqtincha yopish.
- **👥 O'yinchilar → 📨 Takliflar** — kim nechta do'st taklif qilgani, do'stlarining darajasi, faol (oxirgi `REF_ACTIVE_DAYS` = 3 kunda o'ynagan) va nofaollari.
- **📡 Kuzatuv → 📖 Kitob → 📸 Sardorlar rasmi** — komiks uchun yuborilgan rasmlar: ko'rib chiqish, odobsizini o'chirish, rasm qo'ymaganlardan qayta so'rash. Rasm darrov komiksga tushadi, admin esa keyin ko'radi.
- **📡 Kuzatuv → 📖 Kitob** — shu paytgacha yozilgan komiks-kitobni butunlay yoki bitta bobini PDF qilib yuklash. Mavsum tugaganda kitob guruh, kanal va hamma o'yinchiga o'zi yuboriladi (keyin shu yerdan qayta yuborsa ham bo'ladi). Bo'lib o'tgan hamma bosqin kitobga kiradi (bekor qilingani kirmaydi), kitobdan oldingilari bazadagi izlardan tiklanadi. Niqobli to'da soxta nomi bilan yoziladi.
- **♻️ Mavsum** — muddatni o'zgartirish (kun sonini yozing) yoki «🏁 Mavsumni yangilash»: hozirgisi yakunlanadi, natijalar tarixga yoziladi, yangisining boshlanish vaqti va davomiyligi tanlanadi. Vaqti kelganda u o'zi ochiladi va hamma noldan boshlaydi (oldin nusxa yuboriladi, serverda ham `tokyo.db.mavsum` bo'lib qoladi). Xohlasangiz, «▶️ Hozir boshlash» ham bor. Ism, VIP va to'lovlar saqlanadi.

🔴 **Jonli jang**: jang davomida qatnashchilarga ikki tomon kuchi chiziqda ko'rinib turadi, yakunida jang qanday kechgani chiqadi. Himoyachilar soni hujumchiga ko'rsatilmaydi. Bosqinda ham ishlaydi: dushman yetib kelgach chegarada 3 daqiqa jang bo'ladi, chegaraga odam yuborganlar va guruh uni jonli kuzatadi, shu paytda ham yordam yuborsa bo'ladi. «Mayda xabarlar»ni o'chirgan o'yinchiga bormaydi. Admin panelda o'chirib-yoqiladi.

🎨 **Tugma ranglari**: yashil — olish va rozilik, qizil — hujum, rad etish va o'chirish (`tone`, bot/ui.py).

🔵 **Tugma effekti**: bosilgan tugma bir lahza ko'k bo'lib, yana o'z holiga qaytadi. Admin paneldagi «🔵 Effekt» tugmasi bilan o'chirib-yoqiladi. Yuklama oshsa, effekt o'zi o'tkazib yuboriladi.
