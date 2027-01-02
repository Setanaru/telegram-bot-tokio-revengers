"""🎭 Kisakining niqoblari: har hikoyada boshqa nom, boshqa gap va boshqa usul. Ismi faqat oxirida ochiladi.

mul — odam va pul nechaga ko'paytiriladi; way — zarba usuli: birdan (hamma ko'cha bir vaqtda, keyin taxt), aldov (ko'chalar ikki to'lqinda, keyin taxt),
taxt (birinchi zarba to'g'ri taxtga). Har birida rozilikdan oldin (why) va keyin (yes) bitimdan qaytib bo'lmasligi aytiladi. {gang} — to'da nomi.
prep — zarbadan oldin; ask — (bahona, tugma): qayerga hujum ketayotgani aytilmaydi; go — bosgach (nishon aytilmaydi); done — jang tugagach, haqiqiy nishon ochiladi. siz — hurmat bilan gapiradi."""

FACES = {
    "kisaki": {
        "icon": "🐍", "name": "Kisaki", "mul": (1, 1), "way": "birdan", "btn": ("🤝 Roziman", "🤔 Evaziga nima?", "✋ Yo'q"),
        "offer": "<i>Notanish raqamdan xabar keldi.</i>\n\n— <b>{gang}</b>... Seni anchadan beri kuzataman. Tokiodagi <b>eng kuchli</b> bo'lishni istaysanmi?\n\nMen senga yordam beraman: odam ham, pul ham topiladi. Lekin bu gap ikkimizning oramizda qoladi. <b>Hech kimga aytma.</b>",
        "why": "— Evaziga? Hozircha hech narsa. Vaqti kelganda <b>bitta ish</b> buyuraman, xolos. Lekin rozi bo'lsang, <b>ortga yo'l yo'q</b>: buyruqni o'zing bajarmasang, odamlaringni men olib chiqaman.\n\nO'ylab ko'r: men seni tanladim. Rad etsang, boshqasini tanlayman. Ertaga u senga tepadan qaraydi.",
        "yes": "— To'g'ri tanlov. Ko'chadagi mayda bezorilar mening gapimni eshitadi, endi ular senga ishlaydi. Birinchi guruh yo'lga chiqdi.\n\nEsingda tut: <b>bitimdan qaytish yo'q.</b> Vaqti kelganda buyruqni bajarmasang, odamlaringni o'zim olib chiqaman.\n\nUlarni men boqaman, reytingda ham ko'rinmaydi: <b>hech kim kuchingni bilmasin</b>. Yana yozaman.",
        "no": "— Afsus. Demak, boshqa birov eng kuchli bo'ladi. Bu suhbat bo'lmagan.",
        "late": "— Kech qolding. Men ikki marta taklif qilmayman.",
        "ship": ("Mana birinchi guruh. Yaxshi kiyinmagan, lekin yaxshi urishadi.", "Yana odam topdim. Don esa hech narsani sezmayapti.", "Oxirgi guruh ham yetib bordi. Endi sen kuchlisan. Tayyor tur: yaqinda <b>nima qilishni</b> aytaman."),
        "ready": "— Hammasi tayyor. <b>Keyingi urush ochilganda</b> yozaman. Odamlarni uyda ushlab tur va boshqa joyga sochib yuborma.",
        "siz": 0, "prep": "— Bugun zerikarli kun bo'lmaydi. Yigitlaringni <b>uyga yig'</b>, yo'lda-yo'lakay yurishmasin. Birozdan keyin yozaman.",
        "ask": (("— Kel, bir <b>o'yin</b> o'ynaymiz. Qoidasi oddiy: tugmani bosasan, yigitlaring yuguradi. Qayerga borishini oxirida ko'rasan.\n\nYutqazgan choy qo'yadi.", "🎲 O'ynaymiz"),
                ("— Menga kimdir bitta narsani tashlab ketgan. O'zim borsam, tanib qolishadi. Yigitlaring <b>olib kelib bersin</b>. Manzil ularga aytilgan.", "📦 Olib kelishsin"),
                ("— Shaxmat o'ynaymiz. Donalar — <b>yigitlaring</b>, yurish sendan. Bosaver, <b>keyin tushuntiraman</b>.", "♟ Yuraman")),
        "go": "— Yaxshi yurish. Yigitlaring yo'lda. <b>Qolganini keyin aytaman</b>, hozircha savol berma.",
        "done": "— Yaxshi yurish. Endi qayerga yurganingni ham ko'r:"},
    "homiy": {
        "icon": "💼", "name": "Homiy Ogata", "mul": (0.6, 2), "way": "taxt", "btn": ("🖋 Imzolayman", "📄 Shartlarni o'qish", "🗑 Kerak emas"),
        "offer": "Hurmatli <b>{gang}</b> sardori!\n\nBizning kompaniya istiqbolli to'dalarni <b>moliyaviy qo'llab-quvvatlaydi</b>. Siz tanlovdan o'tdingiz: uch bo'lib pul va bir necha ishchi yigit ajratamiz. Foizsiz, qaytarish shart emas.\n\nIltimos, shartnoma tafsilotlarini boshqalarga oshkor qilmang: joylar soni cheklangan.",
        "why": "Uch banddan iborat:\n\n1. Mablag' qaytarilmaydi, u sizniki.\n2. Kompaniya bir marta <b>jangovar xizmat</b> so'raydi.\n3. Imzodan keyin shartnoma <b>bekor qilinmaydi</b>. Xizmatni o'zingiz bajarmasangiz, odamlaringizni bizning menejer olib chiqadi.\n\nHurmat bilan, Ogata.",
        "yes": "Tabriklayman, shartnoma kuchga kirdi! Birinchi to'lov yo'lda.\n\nEslatma: 3-bandga ko'ra shartnoma <b>bekor qilinmaydi</b>. Xizmat vaqti kelganda bajarmasangiz, odamlaringizni o'zimiz olib chiqamiz. Yigitlarning oylik va ovqati bizdan, hisobotda ham ko'rinmaydi.\n\nHurmat bilan, Ogata.",
        "no": "Tushunarli. Arizangiz arxivga topshirildi. Omad tilaymiz.",
        "late": "Afsuski, bu taklifning muddati tugagan.",
        "ship": ("Birinchi to'lov amalga oshirildi. Tilxat shart emas.", "Ikkinchi to'lov. Investorlar sizdan juda mamnun.", "Yakuniy to'lov. Endi navbat sizniki: <b>xizmat sanasi</b> yaqinda ma'lum qilinadi."),
        "ready": "Loyiha tayyorgarlik bosqichini tugatdi. Xizmat <b>keyingi urush ochilganda</b> bo'ladi. Odamlaringizni uyda saqlashingizni so'raymiz.",
        "siz": 1, "prep": "Hurmatli hamkor!\n\nBugun kichik bir <b>xizmat</b> rejalashtirilgan. Iltimos, odamlaringizni uyga yig'ib turing, topshiriq birozdan keyin yetkaziladi.\n\nHurmat bilan, Ogata.",
        "ask": (("Kompaniyaning yuki yo'lda qolib ketdi. Yigitlaringiz uni <b>kuzatib borsa</b>, ish bitadi. Marshrut haydovchida.\n\nQabul qilish uchun imzo kerak.", "🚚 Yukni kuzatamiz"),
                ("Omborda <b>inventarizatsiya</b> bor, qo'l yetishmayapti. Yigitlaringizni yuborsangiz, manzilni joyida ko'rsatishadi.", "📑 Yuboraman"),
                ("Investorlar jamoangizni <b>ish ustida</b> ko'rmoqchi. Yigitlaringiz boradigan joy tayyor, faqat tasdiqlash qoldi.", "📈 Tasdiqlayman")),
        "go": "Tasdiqlandi, rahmat. Yigitlaringiz yo'lga chiqdi, <b>hisobot ish tugagach</b> yuboriladi.\n\nHurmat bilan, Ogata.",
        "done": "Tasdiqlandi, rahmat. Ish manzili shartnomaning mayda harflarida yozilgan edi:"},
    "oshpaz": {
        "icon": "🍜", "name": "Usta Genji", "mul": (1.2, 0.6), "way": "aldov", "btn": ("🍲 Yordam beraman", "🥢 Mendan nima kerak?", "🚪 Vaqtim yo'q"),
        "offer": "<i>Oshxona chekining orqasiga qo'lda yozilgan xat:</i>\n\n— O'g'lim, <b>{gang}</b>, sen menda ko'p ovqat yegansan. Endi menga yordaming kerak. Donning odamlari har hafta kassamni bo'shatib ketyapti.\n\nOshxonamda ishlaydigan yigitlar bor, hammasi baquvvat. Ularni senga beraman, ozgina pulim ham bor. Faqat <b>birovga aytma</b>, oshxonamni yoqib yuborishadi.",
        "why": "— Bitta narsa: vaqti kelganda bir marta men uchun chiqasan.\n\nLekin va'da bersang, <b>qaytib olmaysan</b>. Men qariman, ikkinchi imkonim yo'q. O'zing chiqmasang, yigitlaring bilan o'zim chiqaman, xafa bo'lmaysan.",
        "yes": "— Rahmat, o'g'lim. Bilardim. Birinchi yigitlar orqa eshikdan chiqdi.\n\nLekin gapimiz gap: <b>va'dadan qaytish yo'q</b>. Vaqti kelganda chiqmasang, odamlaringni o'zim olib chiqaman.\n\nUlarning qornini men to'ydiraman. Reytingda ham ko'rinmaydi, bezovta bo'lma.",
        "no": "— Mayli, o'g'lim. Yoshlar band bo'ladi. Xatni yoqib tashla.",
        "late": "— Kech kelding, o'g'lim. Oshxona yopildi.",
        "ship": ("Mana, idish yuvuvchilarim. Mushtlari yumshoq emas.", "Yetkazib beruvchi yigitlar ham rozi bo'ldi. Ovqatlari yonida.", "Bo'ldi, oshxonada o'zim qoldim. Endi <b>xabarimni kut</b>."),
        "ready": "— Qozon qaynadi. <b>Keyingi urush ochilganda</b> chaqiraman. Yigitlarni uyda ushlab tur, och qolishmasin.",
        "siz": 0, "prep": "— O'g'lim, bugun oshxonada ish ko'p. Yigitlaringni <b>uyga yig'ib</b>, ovqatlantirib qo'y. Birozdan keyin chaqiraman.",
        "ask": (("— Buyurtma tushdi, yigirma kosa ramen! <b>Tayyorlashib yubor</b>, yigitlaring yetkazib bersin. Manzil idishning tagida yozilgan.", "🍱 Yetkazamiz"),
                ("— Mening ko'chamda <b>mayda bezorilar</b> paydo bo'lib qoldi, mijozlarni qo'rqitishyapti. Yigitlaring haydab bersin, xo'pmi?", "🧹 Haydab beramiz"),
                ("— Qarzdorlarim bor, idishimni qaytarishmayapti. Yigitlaring borib, <b>qozonimni olib kelsin</b>.", "🍳 Olib kelamiz")),
        "go": "— Rahmat, o'g'lim. Yigitlaring chiqib ketdi. <b>Qaytishgach</b>, hammasini aytib beraman.",
        "done": "— Voy, o'g'lim... Manzilni ko'zoynaksiz yozgan ekanman. Shu yerga borishibdi:"},
    "radio": {
        "icon": "📻", "name": "99.9 to'lqini", "mul": (1, 1), "way": "aldov", "btn": ("🎙 Eshityapman", "📡 Sen kimsan?", "🔇 O'chirish"),
        "offer": "<i>Tungi radio birdan musiqani to'xtatdi.</i>\n\n— Bu qo'shiq faqat bitta tinglovchi uchun. <b>{gang}</b>, ovozni pasaytir.\n\nMen shahardagi hamma gapni eshitaman. Don kimning ko'chasini qachon olmoqchiligini ham. Senga odam va pul yuboraman, sen esa <b>efirdan keyin jim bo'lasan</b>. Kelishdikmi?",
        "why": "— Men shunchaki ovozman. Ovozning qo'li yo'q, shuning uchun bir kun kelib <b>sening qo'ling</b> kerak bo'ladi, bir marta.\n\nBu to'lqinga ulangan odam <b>uzila olmaydi</b>. Signalni eshitib, o'zing chiqmasang, odamlaringni men chaqiraman. Ular ham meni eshitadi.",
        "yes": "— Signal qabul qilindi. Birinchi guruh chiqdi, eshigingni uch marta taqillatadi.\n\nEsingda bo'lsin: bu to'lqindan <b>uzilib bo'lmaydi</b>. Buyruqni bajarmasang, odamlaringni o'zim olib chiqaman.\n\nOvqati o'zimdan, reytingda ham ko'rinmaydi. Musiqaga qaytamiz...",
        "no": "— Signal uzildi. Tinglovchi esa ko'p. Xayrli tun.",
        "late": "— Bu efir allaqachon tugagan.",
        "ship": ("Birinchi qo'shiq sen uchun. Eshikni och.", "Efirda ikkinchi qo'shiq. Don hozir uxlayapti.", "Oxirgi qo'shiq. Keyingi eshitadiganing <b>buyruq</b> bo'ladi."),
        "ready": "— Ob-havo ma'lumoti: <b>keyingi urush ochilganda</b> bo'ron kutilyapti. Odamlaringni uydan chiqarma.",
        "siz": 0, "prep": "— Bugun efirda <b>sehrli o'yin</b> bo'ladi. Tinglovchi, yigitlaringni uyga yig' va ovozni balandlat. Birozdan keyin boshlaymiz.",
        "ask": (("— Efirda o'yin! Birinchi bo'lib tugmani bosgan tinglovchining <b>yigitlari sayohatga</b> chiqadi. Qayerga? Bu sirli sovg'a.", "📞 Qo'ng'iroq qilaman"),
                ("— Antennam atrofida kimdir <b>shovqin qilyapti</b>, to'lqin buzilyapti. Yigitlaring borib, tinchlantirib qo'ysin.", "📶 Tinchlantiramiz"),
                ("— Topishmoq: hamma ko'radi, hech kim kirmaydi. Javobini yigitlaring <b>o'z ko'zi bilan ko'rsin</b>.", "❓ Borib ko'rishsin")),
        "go": "— Qabul qilindi, yigitlaring yo'lda. <b>Javobi qo'shiq tugagach</b> aytiladi. Tinglab tur...",
        "done": "— To'g'ri javob! Mana sirli manzil:"},
    "garaj": {
        "icon": "🔧", "name": "Tobe garaji", "mul": (1.3, 0.5), "way": "taxt", "btn": ("🛠 Kelishdik", "🔩 Gap nimada?", "👋 Qiziqmayman"),
        "offer": "— Salom, <b>{gang}</b>! Tobe garajidanman, baykingni o'tgan oy ko'rgandim.\n\nGarajda ishsiz yigitlar ko'payib ketdi, hammasi mototsiklli. Bekor yurmasin, <b>senga berib turaman</b>. Benzin puli ham mendan. Rozimisan?\n\nFaqat jim: boshqalar eshitsa, ular ham so'raydi, hammaga yetmaydi.",
        "why": "— Gap oddiy. Bitta poygam bor, bir marta <b>o'sha yerga chiqib berasan</b>. Qayerga, keyin aytaman.\n\nLekin kalitni olsang, <b>orqaga tormoz yo'q</b>: o'zing chiqmasang, yigitlaringni o'zim yo'lga olib chiqaman. Garaj qoidasi.",
        "yes": "— Zo'r! Birinchi guruh motorni qizitdi, yo'lda.\n\nGaraj qoidasi esingdami: <b>orqaga tormoz yo'q</b>. Chaqirganda chiqmasang, odamlaringni o'zim olib chiqaman.\n\nOvqat bilan benzin mendan, reytingda ham ko'rinmaydi.",
        "no": "— Gap yo'q. Baykingning moyini almashtirib tur.",
        "late": "— E, kech qolding, kalitlar tarqab ketdi.",
        "ship": ("Birinchi smena bordi. Qo'llari moy, lekin mushti toza ishlaydi.", "Ikkinchi smena. Garaj bo'shab qolyapti.", "Oxirgi baykkacha senga berdim. Endi <b>poyga kuni</b> chaqiraman."),
        "ready": "— Motorlar tayyor. Start <b>keyingi urush ochilganda</b>. Yigitlarni uyda tut, benzinini bekorga yoqishmasin.",
        "siz": 0, "prep": "— Bugun <b>poyga kuni</b>! Yigitlarni uyga yig', baklarni to'ldirishsin. Birozdan keyin startni aytaman.",
        "ask": (("— Kelishgan poygamiz! Kim birinchi yetib borsa, o'shaniki. Trassani <b>yo'lda bilib olishadi</b>.", "🏁 Start!"),
                ("— Yangi motorni <b>sinab ko'rish</b> kerak. Yigitlaring bir aylanib kelsin, yo'lini belgilab qo'yganman.", "🛞 Sinab ko'ramiz"),
                ("— Ehtiyot qismlarim bir hovlida qolib ketdi, <b>mayda bezorilar</b> bermayapti. Borib, olib kelishsin.", "🧰 Olib kelishadi")),
        "go": "— Ketishdi! Motor ovozini eshityapsanmi? <b>Marra qayerdaligini</b> qaytishgach aytaman.",
        "done": "— Zo'r uchishdi! Marra qayerda edi deysanmi? Mana:"},
    "yumi": {
        "icon": "🌸", "name": "Yumi", "mul": (1.1, 0.8), "way": "aldov", "btn": ("🫱 Yordam beraman", "💬 Nima bo'ldi?", "🙏 Kechir, yo'q"),
        "offer": "— Kechirasiz, bu <b>{gang}</b> sardorimi? Ismim Yumi. Raqamingizni bitta tanishdan oldim.\n\nAkamning to'dasini Donning odamlari tarqatib yubordi. Akam kasalxonada, yigitlari esa sardorsiz qoldi. <b>Ularni siz olsangiz-chi?</b> Ozroq pul ham yig'ib qo'yganmiz.\n\nIltimos, hech kimga aytmang. Menga boshqa ishonadigan odam qolmadi.",
        "why": "— Akam uchun <b>bir marta</b> urishib bersangiz bo'ldi.\n\nLekin yigitlarga «yangi sardoringiz ketmaydi» deb aytdim. Shuning uchun rozi bo'lsangiz, <b>qaytib bo'lmaydi</b>: o'sha kuni o'zingiz chiqmasangiz, hammangizni ular baribir olib chiqadi.",
        "yes": "— Rostdanmi?! Rahmat! Birinchi yigitlar hozir yo'lga chiqdi.\n\nFaqat va'dangizni unutmang: <b>endi qaytish yo'q</b>. O'sha kuni chiqmasangiz, odamlaringizni akamning yigitlari o'zi olib chiqadi.\n\nOvqatini o'zim pishiraman, reytingda ham ko'rinishmaydi.",
        "no": "— Tushunaman... Baribir rahmat. Bu xabarni o'chirib tashlang.",
        "late": "— Kechirasiz, yigitlar boshqa sardor topishdi.",
        "ship": ("Birinchi yigitlar yetib bordimi? Akam xursand bo'ldi.", "Yana bir nechtasi ko'nishdi. Akam ko'zini ochdi!", "Bu oxirgilari. Endi hammasi sizga bog'liq. <b>Kunini aytaman.</b>"),
        "ready": "— Hammasi yig'ildi. <b>Keyingi urush ochilganda</b> yozaman. Iltimos, yigitlarni uyda ushlab turing.",
        "siz": 1, "prep": "— Bugun sizdan <b>kichkina iltimosim</b> bor. Yigitlaringizni uyga yig'ib tura olasizmi? Birozdan keyin yozaman.",
        "ask": (("— Ko'chamizda <b>yomon bolalar</b> turibdi, uydan chiqishga qo'rqyapman. Yigitlaringiz haydab bera oladimi?", "🧹 Haydab beramiz"),
                ("— Akamga <b>gul va kiyim</b> yetkazish kerak. Yolg'iz borolmayman. Yigitlaringiz kuzatib borsin, iltimos.", "💐 Kuzatib boramiz"),
                ("— Akamning kurtkasi bir joyda qolib ketgan, berishmayapti. Yigitlaringiz <b>olib kelib bersa</b>, u juda xursand bo'lardi.", "🎽 Olib kelamiz")),
        "go": "— Rahmat! Yigitlaringiz yo'lga chiqdi. <b>Hammasi tugagach</b> yozaman, xavotir olmang.",
        "done": "— Rahmat... Kechirasiz, hammasini aytmagan edim. Ular mana shu yerga borishdi:"},
    "liga": {
        "icon": "🎫", "name": "Yashirin liga", "mul": (0.8, 1.5), "way": "birdan", "btn": ("🥊 Qatnashaman", "📋 Qoidalar", "🎟 Chiptani qaytarish"),
        "offer": "🎟 <b>CHIPTA №{no}</b>\nEgasi: <b>{gang}</b>\n\nSiz <b>Yashirin liga</b>ga taklif qilindingiz. Unga har safar bir necha sardor tanlanadi. Qatnashchi jangchilar va pul oladi, keyin bitta jangda o'zini ko'rsatadi.\n\n<i>Liganing birinchi qoidasi: liga haqida gapirilmaydi.</i>",
        "why": "📋 <b>Qoidalar</b>\n\n1. Mukofot oldindan beriladi va sizda qoladi.\n2. Raqib jang kuni aytiladi.\n3. Ro'yxatdan o'tgan qatnashchi <b>chiqib keta olmaydi</b>. Jangga kelmasa, odamlarini hakamlar o'zi maydonga olib chiqadi.",
        "yes": "✅ Ro'yxatdan o'tdingiz. Birinchi jangchilar yo'lda.\n\n3-qoidani eslatamiz: <b>chiqib ketib bo'lmaydi</b>. Jang kuni kelmasangiz, odamlaringizni hakamlar olib chiqadi.\n\nJangchilarni liga boqadi, reytingda ham ko'rinmaydi.",
        "no": "Chipta bekor qilindi. Liga haqida gapirmang.",
        "late": "Ro'yxat yopilgan.",
        "ship": ("1-tur sovg'asi yetkazildi.", "2-tur sovg'asi. Tomoshabinlar sizga pul tikyapti.", "Final sovg'asi! Raqibingiz <b>tez orada</b> e'lon qilinadi."),
        "ready": "Hamma qatnashchi tayyor. Jang <b>keyingi urush ochilganda</b>. Odamlaringizni uyda saqlang.",
        "siz": 1, "prep": "📣 <b>Bugun musobaqa kuni.</b>\n\nQatnashchilar odamlarini uyga yig'ib turishi kerak. Birinchi raund birozdan keyin e'lon qilinadi.",
        "ask": (("🥁 <b>Raund: «Bayroqni ol»</b>\n\nYigitlaringiz belgilangan joyga borib, bayroqni olib keladi. Joyi startdan keyin ochiladi.", "🚩 Startga chiqish"),
                ("🥁 <b>Raund: «Yashirin manzil»</b>\n\nQuti ichida manzil bor. Qutini ochsangiz, jamoangiz o'sha yerga yo'l oladi.", "🎁 Qutini ochish"),
                ("🥁 <b>Raund: «Qal'a»</b>\n\nJamoangiz bitta qal'aga kiradi. Qaysi biriga tushishini qur'a hal qiladi.", "🎰 Qur'a tashlash")),
        "go": "🏁 Jamoangiz startdan chiqdi! <b>Natija raund tugagach</b> e'lon qilinadi.",
        "done": "Raund tugadi! Sizga tushgan maydon shu edi:"},
    "xat": {
        "icon": "✉️", "name": "Imzosiz xat", "mul": (1, 1), "way": "taxt", "btn": ("🕯 Xatni saqlayman", "🔍 Orqasini o'qish", "🔥 Yoqib tashlayman"),
        "offer": "<i>Eshik tagidan konvert kirdi. Ichida qisqa xat:</i>\n\n«<b>{gang}</b>. Taxtdagi odam sening o'rningda o'tiribdi. Buni ikkimiz bilamiz.\n\nErtalab eshigingni och: ostonada pul va odamlar bo'ladi. Kimdanligini so'rama. <b>Xatni birovga ko'rsatma.</b>»",
        "why": "<i>Orqasida mayda harflar bilan yozilgan:</i>\n\n«Evaziga bitta kecha. O'sha kechasi chiqasan, <b>o'zing chiqmasang, odamlaring baribir chiqadi</b>. Xatni saqlagan odam rad eta olmaydi. Shoshma, lekin ko'p ham o'ylama.»",
        "yes": "<i>Ertalab eshik tagida ikkinchi konvert yotardi:</i>\n\n«Birinchilari yo'lda. Endi <b>ortga yo'l yo'q</b>: chaqirganimda chiqmasang, odamlaringni o'zim olib chiqaman.\n\nUlarni boqma, buni men qilaman. Reytingda ham izlama, ko'rinmaydi.»",
        "no": "<i>Xat yonib bo'ldi. Kulida bitta so'z o'qilardi:</i>\n\n«Afsus».",
        "late": "<i>Konvert bo'sh ekan.</i>",
        "ship": ("Birinchi konvert. Sanab o'tirma.", "Ikkinchi konvert. Don bu haqda bilmaydi.", "Uchinchi konvert. To'rtinchisida <b>manzil</b> bo'ladi."),
        "ready": "«Siyoh qurib ulgurdi. <b>Keyingi urush ochilganda</b> xat keladi. Odamlaring uyda kutsin.»",
        "siz": 0, "prep": "<i>To'rtinchi konvert:</i>\n\n«Bugun. Yigitlaringni <b>uyga yig'</b> va eshik tagiga qarab tur.»",
        "ask": (("<i>Konvert ichida kalit va qog'oz:</i>\n\n«Bu kalit bitta eshikni ochadi. Yigitlaring <b>uni topsin</b>. Eshik ortidagisi seniki.»", "🗝 Eshikni topamiz"),
                ("<i>Konvertda yirtilgan xarita bor. Yarmi yo'q:</i>\n\n«Qolgan yarmini yigitlaring <b>o'sha yerdan topadi</b>. Xaritani och.»", "🧭 Xaritani ochish"),
                ("<i>Konvertda bitta gugurt:</i>\n\n«Yoqsang, yigitlaring <b>olovni ko'rib boradi</b>. Yoqmasang, baribir borishadi.»", "🎇 Yoqaman")),
        "go": "<i>Qog'oz bo'm-bo'sh. Faqat pastida bitta qator:</i>\n\n«Siyoh <b>ish tugagach</b> ko'rinadi».",
        "done": "<i>Qog'ozning siyohi sekin ko'rindi:</i>\n\n«Manzil shu edi»."},
}

# Zarba usullari (faqat admin ko'radi)
WAYS = {
    "birdan": "ko'chalariga bir vaqtda, keyin hamma birga taxtga",
    "aldov": "ko'chalariga ikki to'lqinda, keyin hamma birga taxtga",
    "taxt": "hamma birga darhol taxtga, ortgan kuch ko'chalariga",
    "tuzoq": "avval xatda aytilgan ko'chaga shovqin bilan, Don u yerga qaraganda hamma birga taxtga"}

# ------------------------------------------------------------------ rejalardagi notanish raqam (schemes.py). Birovning nomi aytilmaydi.
ANON = "📵 <b>Notanish raqam</b>"
LETTERS = (         # Donga yolg'on xat: {street} — shovqinli zarba boradigan ko'cha
    "— Sizni tanimayman, lekin bir marta meni politsiyadan qutqargansiz. Qarzim bor.\n\nBugun <b>{street}</b>ga hujum bo'ladi. Ko'pchilik bo'lib kelishadi, <b>odamni o'sha yerga yig'ing</b>. Bu raqamga javob yozmang.",
    "— Garajda gap eshitib qoldim: «Hammasi <b>{street}</b>dan boshlanadi». Yuzini ko'rmadim, faqat etiklarini ko'rdim. O'n juftdan ko'p edi.\n\nMen aytmadim, siz eshitmadingiz. Lekin u yerga <b>qo'riqchi qo'ying</b>.",
    "— Ukam ularga qo'shilib qolgan. Bugun <b>{street}</b>ga borishadi. U yerda <b>kuchli kutib oling</b>, qo'rqib uyga qaytsin.\n\nFaqat uni qattiq urmang. Ko'k shapkada bo'ladi.")
CALMS = (           # Donni tinchlantirish: zarba oxirgi soatda
    "— Xotirjam bo'ling. Sizga qarshi yig'ilganlar pul talashib urishib qolibdi, yarmi uyiga ketdi. <b>Bugun hech kim kelmaydi.</b>\n\nYigitlarga dam bering, ertaga kerak bo'ladi.",
    "— Ularning sardori oyog'ini sindiribdi. Mototsikldan emas, zinadan yiqilib. <b>Bugungi hujum bekor.</b>\n\nChoyingizni bemalol iching.",
    "— Bugun hamma mayda ko'chalar bilan band, taxt hech kimning esida yo'q. <b>Odamni chorrahada bekor turg'azmang</b>, ish topib bering.")
BRIBES = (          # Donning ittifoqdoshiga: {half} — yarmi
    "— <b>{gang}</b>, bitta savol: qo'mondoningizdan oxirgi marta qachon rahmat eshitgansiz?\n\nBugungi urushda uning hududlarida <b>yigitlaringiz turmasin</b>. Evaziga hozir <b>{half}</b>, urushdan keyin yana <b>{half}</b>.\n\nHech narsa qilmaslik uchun bundan ko'p to'lashmaydi.",
    "— <b>{gang}</b>, bugun kechqurun yigitlaringizni kinoga olib boring. Uzun kino, ikki soatlik.\n\nYa'ni urush paytida qo'mondoningiz hududlarida <b>birorta odamingiz bo'lmasin</b>. Chipta puli mendan: hozir <b>{half}</b>, urushdan keyin yana <b>{half}</b>.")
BRIBE_BTN = (("🤐 Kelishdik", "kb:yes"), ("✋ Kerak emas", "kb:no"), ("📣 Qo'mondonga aytaman", "kb:tell"))
BRIBE_SAY = {
    "yes": "— Aqlli tanlov. Birinchi yarmi sizda: <b>+{half}</b>.\n\nUrush boshlangach {min} daqiqa ichida uning hududlaridan yigitlaringizni qaytaring. Oxirigacha u yerda <b>birortasi ham ko'rinmasa</b>, ikkinchi yarmi ham keladi.",
    "no": "— Tushunarli. Bu suhbat bo'lmagan.",
    "tell": "<i>Raqam o'chib qoldi.</i>\n\n🎖 Qo'mondoningiz hammasini bildi. Sodiqlik uchun <b>+{xp} obro'</b>.",
    "broke": "— Yigitlaringiz baribir qo'mondoningiz yonida ekan. Ikkinchi yarmini unuting. <b>Men esa bu kunni unutmayman.</b>",
    "paid": "— Va'da — va'da. Mana ikkinchi yarmi: <b>+{half}</b>. Kino yoqdimi?",
    "gone": "📵 <i>Bu raqam endi mavjud emas.</i>"}
LOYAL = ("🎖 <b>{gang} sizga sodiq qoldi!</b>\n\nNotanish raqam unga pul taklif qilib, bugungi urushda sizga yordam bermaslikni so'rabdi. U esa hammasini sizga aytdi.\n\n"
         "⚠️ Demak, bugun kimdir sizga qarshi tayyorlanyapti. {street}ga odam qo'ying!")
AGAIN = ("— Birinchisi shunchaki sinov edi. U g'alabani nishonlayotganda <b>yana uramiz</b>. Yigitlaringni uydan chiqarma, hozir yozaman.",
         "Birinchi urinish kutilganidek bo'lmadi, lekin hali vaqt bor. <b>Yana bir marta</b> chiqamiz: odamlaringizni uyda saqlang, hozir yozaman.")       # siz — ikkinchisi

# ------------------------------------------------------------------ taxtdagi Kisakining aldovi (pawns.py): lie — va'dasi, offer — taklif, why — «nega men?», end — fosh bo'lganda
LIES = (
    {"lie": "Bugun seni Don qilaman",
     "offer": "— <b>{gang}</b>, seni anchadan beri kuzataman. Kuchlilar seni ko'rmaydi. Men ko'raman.\n\nBugun senga <b>Don unvonini</b> beraman. Seni qo'llab turaman, odam va mototsikl beraman. Evaziga dushmanlarimni yo'q qilasan. Keyin <b>Shibuya chorrahasi seniki</b>.",
     "why": "— Kuchlilarga Donlik bersam, ertaga menga qarshi chiqadi. Sen esa kim ko'targanini unutmaysan.\n\nShibuyada o'tirish menga zerikarli. Menga taxt emas, taxtda <b>o'z odamim</b> kerak. Xo'sh?",
     "yes": "— To'g'ri tanlading, <b>bo'lajak Don</b>.",
     "end": "— Sen rostdan ham Don bo'laman deb o'yladingmi? <b>Don bitta bo'ladi.</b> Dushmanlarimni urib berding, endi ular <b>seni</b> qidiradi. Rahmat."},
    {"lie": "Taxtni senga qoldiraman",
     "offer": "— <b>{gang}</b>, men charchadim. Taxt baland, lekin u yerda gaplashadigan odam yo'q ekan. Ketmoqchiman.\n\nBo'sh qoldirsam, kuchlilar talashadi. Shuning uchun <b>senga qoldiraman</b>. Hozircha odam va mototsikl olib tur. Ketishimdan oldin eski hisoblarimni yopib bersang, kalit seniki.",
     "why": "— Chunki sen hali hech kimni sotmagansan. Bu shaharda bunaqasi kam qoldi.\n\nKuchlilardan birini tanlasam, qolgani bir kunda yeb qo'yadi. Sendan esa <b>hech kim shubhalanmaydi</b>. Olasanmi?",
     "yes": "— Bilardim. Kalitni hozircha o'zimda olib turaman, <b>merosxo'r</b>.",
     "end": "— Merosxo'r deganimga ishondingmi? <b>Men ketmayman.</b> Eski hisoblarimni yopib berding, endi ular sening hisobing. Kalit esa umuman yo'q edi."},
    {"lie": "Taxtni teng bo'lamiz",
     "offer": "— <b>{gang}</b>, ochiq gaplashaman: bugun chorrahamga kelishadi. Yolg'iz ham turaman, lekin menga orqadan uradigan qo'l kerak.\n\nShartim chiroyli: <b>taxt teng ikkiga</b>, daromad ham. Senga odam va mototsikl beraman. Sen men aytgan ko'chalarga kirasan, xolos.",
     "why": "— Hisob oddiy: kuchlilar hammasini so'raydi, kuchsizlar qo'rqadi. Sen o'rtadasan, <b>menga aynan shunaqasi kerak</b>.\n\nYarim taxt ham taxt. O'ylab ko'r, lekin uzoq o'ylama.",
     "yes": "— Kelishdik, <b>sherik</b>. Yarmi seniki.",
     "end": "— Teng ikkiga degandim, to'g'rimi? <b>Menga taxt, senga dushmanlar.</b> Aynan teng bo'ldi. Rahmat, sherik."})
