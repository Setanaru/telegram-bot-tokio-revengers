"""🎭 Kisakining niqoblari: har hikoyada boshqa nom, boshqa gap va boshqa usul. Ismi faqat oxirida ochiladi.

mul — odam va pul nechaga ko'paytiriladi; way — zarba usuli: birdan (hamma ko'cha bir vaqtda, keyin taxt), aldov (ko'chalar ikki to'lqinda, keyin taxt),
taxt (birinchi zarba to'g'ri taxtga). Har birida rozilikdan oldin (why) va keyin (yes) bitimdan qaytib bo'lmasligi aytiladi. {gang} — to'da nomi."""

FACES = {
    "kisaki": {
        "icon": "🐍", "name": "Kisaki", "mul": (1, 1), "way": "birdan", "btn": ("🤝 Roziman", "🤔 Evaziga nima?", "✋ Yo'q"),
        "offer": "<i>Notanish raqamdan xabar keldi.</i>\n\n— <b>{gang}</b>... Seni anchadan beri kuzataman. Tokiodagi <b>eng kuchli</b> bo'lishni istaysanmi?\n\nMen senga yordam beraman: odam ham, pul ham topiladi. Lekin bu gap ikkimizning oramizda qoladi. <b>Hech kimga aytma.</b>",
        "why": "— Evaziga? Hozircha hech narsa. Vaqti kelganda <b>bitta ish</b> buyuraman, xolos. Lekin rozi bo'lsang, <b>ortga yo'l yo'q</b>: buyruqni o'zing bajarmasang, odamlaringni men olib chiqaman.\n\nO'ylab ko'r: men seni tanladim. Rad etsang, boshqasini tanlayman. Ertaga u senga tepadan qaraydi.",
        "yes": "— To'g'ri tanlov. Ko'chadagi mayda bezorilar mening gapimni eshitadi, endi ular senga ishlaydi. Birinchi guruh yo'lga chiqdi.\n\nEsingda tut: <b>bitimdan qaytish yo'q.</b> Vaqti kelganda buyruqni bajarmasang, odamlaringni o'zim olib chiqaman.\n\nUlarni men boqaman, reytingda ham ko'rinmaydi: <b>hech kim kuchingni bilmasin</b>. Yana yozaman.",
        "no": "— Afsus. Demak, boshqa birov eng kuchli bo'ladi. Bu suhbat bo'lmagan.",
        "late": "— Kech qolding. Men ikki marta taklif qilmayman.",
        "ship": ("Mana birinchi guruh. Yaxshi kiyinmagan, lekin yaxshi urishadi.", "Yana odam topdim. Don esa hech narsani sezmayapti.", "Oxirgi guruh ham yetib bordi. Endi sen kuchlisan. Tayyor tur: yaqinda <b>nima qilishni</b> aytaman."),
        "ready": "— Hammasi tayyor. <b>Keyingi urush ochilganda</b> yozaman. Odamlarni uyda ushlab tur va boshqa joyga sochib yuborma."},
    "homiy": {
        "icon": "💼", "name": "Homiy Ogata", "mul": (0.6, 2), "way": "taxt", "btn": ("🖋 Imzolayman", "📄 Shartlarni o'qish", "🗑 Kerak emas"),
        "offer": "Hurmatli <b>{gang}</b> sardori!\n\nBizning kompaniya istiqbolli to'dalarni <b>moliyaviy qo'llab-quvvatlaydi</b>. Siz tanlovdan o'tdingiz: uch bo'lib pul va bir necha ishchi yigit ajratamiz. Foizsiz, qaytarish shart emas.\n\nIltimos, shartnoma tafsilotlarini boshqalarga oshkor qilmang: joylar soni cheklangan.",
        "why": "Uch banddan iborat:\n\n1. Mablag' qaytarilmaydi, u sizniki.\n2. Kompaniya bir marta <b>jangovar xizmat</b> so'raydi.\n3. Imzodan keyin shartnoma <b>bekor qilinmaydi</b>. Xizmatni o'zingiz bajarmasangiz, odamlaringizni bizning menejer olib chiqadi.\n\nHurmat bilan, Ogata.",
        "yes": "Tabriklayman, shartnoma kuchga kirdi! Birinchi to'lov yo'lda.\n\nEslatma: 3-bandga ko'ra shartnoma <b>bekor qilinmaydi</b>. Xizmat vaqti kelganda bajarmasangiz, odamlaringizni o'zimiz olib chiqamiz. Yigitlarning oylik va ovqati bizdan, hisobotda ham ko'rinmaydi.\n\nHurmat bilan, Ogata.",
        "no": "Tushunarli. Arizangiz arxivga topshirildi. Omad tilaymiz.",
        "late": "Afsuski, bu taklifning muddati tugagan.",
        "ship": ("Birinchi to'lov amalga oshirildi. Tilxat shart emas.", "Ikkinchi to'lov. Investorlar sizdan juda mamnun.", "Yakuniy to'lov. Endi navbat sizniki: <b>xizmat sanasi</b> yaqinda ma'lum qilinadi."),
        "ready": "Loyiha tayyorgarlik bosqichini tugatdi. Xizmat <b>keyingi urush ochilganda</b> bo'ladi. Odamlaringizni uyda saqlashingizni so'raymiz."},
    "oshpaz": {
        "icon": "🍜", "name": "Usta Genji", "mul": (1.2, 0.6), "way": "aldov", "btn": ("🍲 Yordam beraman", "🥢 Mendan nima kerak?", "🚪 Vaqtim yo'q"),
        "offer": "<i>Oshxona chekining orqasiga qo'lda yozilgan xat:</i>\n\n— O'g'lim, <b>{gang}</b>, sen menda ko'p ovqat yegansan. Endi menga yordaming kerak. Donning odamlari har hafta kassamni bo'shatib ketyapti.\n\nOshxonamda ishlaydigan yigitlar bor, hammasi baquvvat. Ularni senga beraman, ozgina pulim ham bor. Faqat <b>birovga aytma</b>, oshxonamni yoqib yuborishadi.",
        "why": "— Bitta narsa: vaqti kelganda bir marta men uchun chiqasan.\n\nLekin va'da bersang, <b>qaytib olmaysan</b>. Men qariman, ikkinchi imkonim yo'q. O'zing chiqmasang, yigitlaring bilan o'zim chiqaman, xafa bo'lmaysan.",
        "yes": "— Rahmat, o'g'lim. Bilardim. Birinchi yigitlar orqa eshikdan chiqdi.\n\nLekin gapimiz gap: <b>va'dadan qaytish yo'q</b>. Vaqti kelganda chiqmasang, odamlaringni o'zim olib chiqaman.\n\nUlarning qornini men to'ydiraman. Reytingda ham ko'rinmaydi, bezovta bo'lma.",
        "no": "— Mayli, o'g'lim. Yoshlar band bo'ladi. Xatni yoqib tashla.",
        "late": "— Kech kelding, o'g'lim. Oshxona yopildi.",
        "ship": ("Mana, idish yuvuvchilarim. Mushtlari yumshoq emas.", "Yetkazib beruvchi yigitlar ham rozi bo'ldi. Ovqatlari yonida.", "Bo'ldi, oshxonada o'zim qoldim. Endi <b>xabarimni kut</b>."),
        "ready": "— Qozon qaynadi. <b>Keyingi urush ochilganda</b> chaqiraman. Yigitlarni uyda ushlab tur, och qolishmasin."},
    "radio": {
        "icon": "📻", "name": "99.9 to'lqini", "mul": (1, 1), "way": "aldov", "btn": ("🎙 Eshityapman", "📡 Sen kimsan?", "🔇 O'chirish"),
        "offer": "<i>Tungi radio birdan musiqani to'xtatdi.</i>\n\n— Bu qo'shiq faqat bitta tinglovchi uchun. <b>{gang}</b>, ovozni pasaytir.\n\nMen shahardagi hamma gapni eshitaman. Don kimning ko'chasini qachon olmoqchiligini ham. Senga odam va pul yuboraman, sen esa <b>efirdan keyin jim bo'lasan</b>. Kelishdikmi?",
        "why": "— Men shunchaki ovozman. Ovozning qo'li yo'q, shuning uchun bir kun kelib <b>sening qo'ling</b> kerak bo'ladi, bir marta.\n\nBu to'lqinga ulangan odam <b>uzila olmaydi</b>. Signalni eshitib, o'zing chiqmasang, odamlaringni men chaqiraman. Ular ham meni eshitadi.",
        "yes": "— Signal qabul qilindi. Birinchi guruh chiqdi, eshigingni uch marta taqillatadi.\n\nEsingda bo'lsin: bu to'lqindan <b>uzilib bo'lmaydi</b>. Buyruqni bajarmasang, odamlaringni o'zim olib chiqaman.\n\nOvqati o'zimdan, reytingda ham ko'rinmaydi. Musiqaga qaytamiz...",
        "no": "— Signal uzildi. Tinglovchi esa ko'p. Xayrli tun.",
        "late": "— Bu efir allaqachon tugagan.",
        "ship": ("Birinchi qo'shiq sen uchun. Eshikni och.", "Efirda ikkinchi qo'shiq. Don hozir uxlayapti.", "Oxirgi qo'shiq. Keyingi eshitadiganing <b>buyruq</b> bo'ladi."),
        "ready": "— Ob-havo ma'lumoti: <b>keyingi urush ochilganda</b> bo'ron kutilyapti. Odamlaringni uydan chiqarma."},
    "garaj": {
        "icon": "🔧", "name": "Tobe garaji", "mul": (1.3, 0.5), "way": "taxt", "btn": ("🛠 Kelishdik", "🔩 Gap nimada?", "👋 Qiziqmayman"),
        "offer": "— Salom, <b>{gang}</b>! Tobe garajidanman, baykingni o'tgan oy ko'rgandim.\n\nGarajda ishsiz yigitlar ko'payib ketdi, hammasi mototsiklli. Bekor yurmasin, <b>senga berib turaman</b>. Benzin puli ham mendan. Rozimisan?\n\nFaqat jim: boshqalar eshitsa, ular ham so'raydi, hammaga yetmaydi.",
        "why": "— Gap oddiy. Bitta poygam bor, bir marta <b>o'sha yerga chiqib berasan</b>. Qayerga, keyin aytaman.\n\nLekin kalitni olsang, <b>orqaga tormoz yo'q</b>: o'zing chiqmasang, yigitlaringni o'zim yo'lga olib chiqaman. Garaj qoidasi.",
        "yes": "— Zo'r! Birinchi guruh motorni qizitdi, yo'lda.\n\nGaraj qoidasi esingdami: <b>orqaga tormoz yo'q</b>. Chaqirganda chiqmasang, odamlaringni o'zim olib chiqaman.\n\nOvqat bilan benzin mendan, reytingda ham ko'rinmaydi.",
        "no": "— Gap yo'q. Baykingning moyini almashtirib tur.",
        "late": "— E, kech qolding, kalitlar tarqab ketdi.",
        "ship": ("Birinchi smena bordi. Qo'llari moy, lekin mushti toza ishlaydi.", "Ikkinchi smena. Garaj bo'shab qolyapti.", "Oxirgi baykkacha senga berdim. Endi <b>poyga kuni</b> chaqiraman."),
        "ready": "— Motorlar tayyor. Start <b>keyingi urush ochilganda</b>. Yigitlarni uyda tut, benzinini bekorga yoqishmasin."},
    "yumi": {
        "icon": "🌸", "name": "Yumi", "mul": (1.1, 0.8), "way": "aldov", "btn": ("🫱 Yordam beraman", "💬 Nima bo'ldi?", "🙏 Kechir, yo'q"),
        "offer": "— Kechirasiz, bu <b>{gang}</b> sardorimi? Ismim Yumi. Raqamingizni bitta tanishdan oldim.\n\nAkamning to'dasini Donning odamlari tarqatib yubordi. Akam kasalxonada, yigitlari esa sardorsiz qoldi. <b>Ularni siz olsangiz-chi?</b> Ozroq pul ham yig'ib qo'yganmiz.\n\nIltimos, hech kimga aytmang. Menga boshqa ishonadigan odam qolmadi.",
        "why": "— Akam uchun <b>bir marta</b> urishib bersangiz bo'ldi.\n\nLekin yigitlarga «yangi sardoringiz ketmaydi» deb aytdim. Shuning uchun rozi bo'lsangiz, <b>qaytib bo'lmaydi</b>: o'sha kuni o'zingiz chiqmasangiz, hammangizni ular baribir olib chiqadi.",
        "yes": "— Rostdanmi?! Rahmat! Birinchi yigitlar hozir yo'lga chiqdi.\n\nFaqat va'dangizni unutmang: <b>endi qaytish yo'q</b>. O'sha kuni chiqmasangiz, odamlaringizni akamning yigitlari o'zi olib chiqadi.\n\nOvqatini o'zim pishiraman, reytingda ham ko'rinishmaydi.",
        "no": "— Tushunaman... Baribir rahmat. Bu xabarni o'chirib tashlang.",
        "late": "— Kechirasiz, yigitlar boshqa sardor topishdi.",
        "ship": ("Birinchi yigitlar yetib bordimi? Akam xursand bo'ldi.", "Yana bir nechtasi ko'nishdi. Akam ko'zini ochdi!", "Bu oxirgilari. Endi hammasi sizga bog'liq. <b>Kunini aytaman.</b>"),
        "ready": "— Hammasi yig'ildi. <b>Keyingi urush ochilganda</b> yozaman. Iltimos, yigitlarni uyda ushlab turing."},
    "liga": {
        "icon": "🎫", "name": "Yashirin liga", "mul": (0.8, 1.5), "way": "birdan", "btn": ("🥊 Qatnashaman", "📋 Qoidalar", "🎟 Chiptani qaytarish"),
        "offer": "🎟 <b>CHIPTA №{no}</b>\nEgasi: <b>{gang}</b>\n\nSiz <b>Yashirin liga</b>ga taklif qilindingiz. Unga har safar bir necha sardor tanlanadi. Qatnashchi jangchilar va pul oladi, keyin bitta jangda o'zini ko'rsatadi.\n\n<i>Liganing birinchi qoidasi: liga haqida gapirilmaydi.</i>",
        "why": "📋 <b>Qoidalar</b>\n\n1. Mukofot oldindan beriladi va sizda qoladi.\n2. Raqib jang kuni aytiladi.\n3. Ro'yxatdan o'tgan qatnashchi <b>chiqib keta olmaydi</b>. Jangga kelmasa, odamlarini hakamlar o'zi maydonga olib chiqadi.",
        "yes": "✅ Ro'yxatdan o'tdingiz. Birinchi jangchilar yo'lda.\n\n3-qoidani eslatamiz: <b>chiqib ketib bo'lmaydi</b>. Jang kuni kelmasangiz, odamlaringizni hakamlar olib chiqadi.\n\nJangchilarni liga boqadi, reytingda ham ko'rinmaydi.",
        "no": "Chipta bekor qilindi. Liga haqida gapirmang.",
        "late": "Ro'yxat yopilgan.",
        "ship": ("1-tur sovg'asi yetkazildi.", "2-tur sovg'asi. Tomoshabinlar sizga pul tikyapti.", "Final sovg'asi! Raqibingiz <b>tez orada</b> e'lon qilinadi."),
        "ready": "Hamma qatnashchi tayyor. Jang <b>keyingi urush ochilganda</b>. Odamlaringizni uyda saqlang."},
    "xat": {
        "icon": "✉️", "name": "Imzosiz xat", "mul": (1, 1), "way": "taxt", "btn": ("🕯 Xatni saqlayman", "🔍 Orqasini o'qish", "🔥 Yoqib tashlayman"),
        "offer": "<i>Eshik tagidan konvert kirdi. Ichida qisqa xat:</i>\n\n«<b>{gang}</b>. Taxtdagi odam sening o'rningda o'tiribdi. Buni ikkimiz bilamiz.\n\nErtalab eshigingni och: ostonada pul va odamlar bo'ladi. Kimdanligini so'rama. <b>Xatni birovga ko'rsatma.</b>»",
        "why": "<i>Orqasida mayda harflar bilan yozilgan:</i>\n\n«Evaziga bitta kecha. O'sha kechasi chiqasan, <b>o'zing chiqmasang, odamlaring baribir chiqadi</b>. Xatni saqlagan odam rad eta olmaydi. Shoshma, lekin ko'p ham o'ylama.»",
        "yes": "<i>Ertalab eshik tagida ikkinchi konvert yotardi:</i>\n\n«Birinchilari yo'lda. Endi <b>ortga yo'l yo'q</b>: chaqirganimda chiqmasang, odamlaringni o'zim olib chiqaman.\n\nUlarni boqma, buni men qilaman. Reytingda ham izlama, ko'rinmaydi.»",
        "no": "<i>Xat yonib bo'ldi. Kulida bitta so'z o'qilardi:</i>\n\n«Afsus».",
        "late": "<i>Konvert bo'sh ekan.</i>",
        "ship": ("Birinchi konvert. Sanab o'tirma.", "Ikkinchi konvert. Don bu haqda bilmaydi.", "Uchinchi konvert. To'rtinchisida <b>manzil</b> bo'ladi."),
        "ready": "«Siyoh qurib ulgurdi. <b>Keyingi urush ochilganda</b> xat keladi. Odamlaring uyda kutsin.»"},
}

# Zarba rejasining tushuntirishi, usuliga qarab
WAYS = {
    "birdan": "U kuchli, lekin <b>hamma joyda birdan tura olmaydi</b>. Hududlariga bir vaqtda uramiz. U faqat Shibuyani qutqarishga shoshiladi. O'sha payt qolganlari bizniki.",
    "aldov": "Uni <b>aldaymiz</b>. Avval bir tomondan uramiz, u o'sha yoqqa chopadi. Keyin boshqa tomondan. Nafasini rostlaguncha Shibuyaga kiramiz.",
    "taxt": "Ko'chalarini kutib o'tirmaymiz: birinchi zarba <b>to'g'ri taxtga</b>. U Shibuyani himoya qilguncha, qolgan hududlari ham qo'lidan ketadi."}
