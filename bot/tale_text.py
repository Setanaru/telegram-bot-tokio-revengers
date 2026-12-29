"""✍️ Mavsum kitobining so'zlari. {a} — hujumchi, {b} — himoyachi, {w} — g'olib, {l} — yengilgan, {ko} — ko'cha, {sa}/{sb} — sardorlar.

Kitobni Shibuya burchagidagi kichik oshxona egasi yozadi: u hammasini derazasidan ko'radi va daftariga tushiradi. Riku — oshxonaga keladigan bola."""

PROLOG = [
    "Mening oshxonam Shibuya burchagida. Yettita stul, bitta qozon va ko'chaga qaragan katta deraza. Ismimni hech kim so'ramaydi. Bu yerga ovqat uchun kelishadi, gap esa o'zi bilan keladi.",
    "Men qirq yildan beri shu derazadan qarayman. Ko'chani kim boshqarishini gazetadan emas, motor ovozidan bilaman. Yangi motor paydo bo'lsa, demak yangi to'da. Eski motor jim bo'lsa, demak kimdir yutqazgan.",
    "Bu mavsum boshqacha boshlandi. Bir kechada o'nlab yangi nom eshitildi. Har birining ortida to'rttadan yigit, bitta ko'cha va juda katta gap bor edi. Hammasi bitta joyni xohlardi: chorrahani. Kim chorrahada tursa, Tokioning Doni o'sha.",
    "Shuning uchun men daftar oldim. Oddiy, katak-katak daftar. Kim kelgani, kim ketgani, kim turib bergani shu yerda yoziladi. Ismlar haqiqiy. Janglar haqiqiy. Qolganini derazam ko'rgan.",
]

TITLES = {
    "first": ["Birinchi qon", "Birinchi kecha", "Motorlar uyg'ondi"],
    "don": ["Taxt uchun kecha", "Tojning og'irligi", "Chorrahada yangi ism", "Toj qo'l almashdi", "Eng baland joy", "Bir kechalik podsho", "Hamma bir joyga qaradi", "Chorraha kimniki?", "Tojga cho'zilgan qo'llar"],
    "war": ["Yuz fara", "Uxlamagan shahar", "Asfalt va benzin", "Orqaga yo'l yo'q", "Temir va yomg'ir", "Kim turib beradi?", "Qizil chiroq", "Tor ko'chalar qonuni", "Uzun kecha", "Qasos navbati", "Tonggacha", "Ko'priklar yonganda",
            "O'n ikki daqiqa", "Eski hisoblar", "Shovqin", "Ko'cha hidlab turadi", "Hech kim kutmagan zarba", "Singan oynalar", "Uchinchi motor", "Do'st va dushman", "Bir qadam oldinda", "Tun navbatchilari", "Mushtning tili", "Oxirgi chiroq", "Soyalar uchrashganda",
            "Charm va temir", "Qaytib kelganlar", "Yurak urishi", "Sovuq asfalt", "Ovoz chiqarma"],
    "calm": ["Bo'rondan oldingi choy", "Jim kunlar", "Motorlar soviganda", "Yangi yuzlar", "Tinch shahar yolg'oni", "Yara bitguncha", "Ostona", "Ikki urush orasida", "Kutish", "Sekin yurgan soat", "Bolalar yana futbol o'ynadi", "Qozon qaynaguncha"],
    "kis": ["Ko'zoynakli odam", "Shaxmat taxtasi", "Ip tortgan qo'l"], "inv": ["Bosqin: {city}", "{city}dan kelgan qo'shin", "Chegara va {city}"],
}

OPEN_NIGHT = ["Bu kecha hech kim urishmadi. Shuning uchun uni yozish qiyinroq: baqiriq yo'q, faqat tanlovlar bor.", "Urushsiz kechalar ham bo'ladi. Ba'zan ular urushdan ko'proq esda qoladi.",
              "Bugun derazamdan ko'cha emas, odamlar ko'rindi.", "Daftarimning eng g'alati sahifasi shu bo'lsa kerak.", "Motorlar jim edi. Shaharning o'zi gapirdi."]
OPEN = {   # bob muqovasidagi qisqa so'z
    "war": ["Kechqurun oshxonam bo'm-bo'sh edi. Bu yomon belgi: och odam ham urush kuni ovqat yemaydi.", "Do'kondorlar temir pardalarini soat oltida tushirdi. Ular mendan ham yaxshi eshitadi.",
            "Bugun derazamni ikki marta artdim. Hammasini aniq ko'rmoqchi edim.", "Radio yomg'ir bo'ladi dedi. Radio motorlar haqida hech narsa demadi.", "Uchta mijoz choyini ichmay chiqib ketdi. Ko'chada kimdir signal chaldi.",
            "Shahar o'sha kuni erta uxladi. Uxlamaganlar esa ko'chaga chiqdi.", "Chorrahadagi soat to'xtab qolgan ekan. Urush esa o'z vaqtida boshlandi.", "Daftarimning shu sahifasida choy dog'i bor. Qo'lim titrab ketgandi.",
            "Bir yigit pulini oldindan to'ladi. «Qaytib kelolmasam, qarz qolmasin», dedi.", "Mushuklar birinchi bo'lib qochdi. Keyin chiroqlar o'chdi.", "Bu bobni ikki marta yozdim. Birinchisida hech kimga ishonmagandim.", "Havoda benzin hidi bor edi. Men bu hidni yaxshi taniyman.",
            "Kechki ovqatga uchta to'daning odami birga keldi. Hech kim bir-biriga tuz uzatmadi.", "Pochtachi bugun ertaroq o'tdi. «Kechqurun yurmayman», dedi.", "Ko'chada bolalar yo'q edi. Koptok esa yolg'iz dumalab yotardi.",
            "Bir sardor oshxonamda uch marta soatiga qaradi. To'rtinchisida o'rnidan turdi.", "Qo'shnim derazasiga faner qoqdi. Men qoqmadim: hikoyani fanerdan ko'rib bo'lmaydi.", "O'sha kuni choyni ikki barobar ko'p damladim. Tongda kerak bo'lishini bilardim.",
            "Oy to'lgan edi. Bunday kechada soyalar odamlardan oldin yuradi.", "Yo'lakda gugurt qutisi yotardi, ichida bitta gugurt va bitta manzil.", "Ertalab hammasi joyida edi. Shunisi shubhali edi.", "Bugun daftarni kechqurun emas, tushdayoq ochdim. Ko'nglim sezgandi."],
    "night": OPEN_NIGHT,
    "calm": ["Tinch kunlarni yozish qiyin: hech kim baqirmaydi, lekin hamma tayyorlanadi.", "Qozon qaynab turibdi, ko'cha jim. Bunday kunlarda reja tuziladi.", "Bugun hech kim yiqilmadi. Buni ham yozib qo'yish kerak.",
             "Oshxonaga yangi yuzlar kirdi. Hammasi bitta savol berdi: bu yerda kim boshliq?", "Motorlar yuvildi, yaralar bog'landi, qarzlar sanaldi.", "Tinchlik ham urushning bir qismi. Faqat ovozi pastroq."],
    "inv": ["Shu paytgacha biz bir-birimiz bilan urishardik. O'sha kuni esa shahar tashqarisidan kelishdi."], "kis": ["Bu bobdagi odam oshxonamga ikki marta kelgan. Har safar bitta choy oldi va hamma stolni eshitib o'tirdi."],
}

HEADS = ["Yopiq derazalar", "Uch daqiqa", "Burchakdagi soyalar", "Kim oldin ko'zini oladi?", "Farada qolgan yuz", "Temir panjara oldida", "Ikki saf", "Quloqqa chalingan hushtak", "Yo'l tor edi", "Bitta ko'cha, ikki nom", "Chiroq o'chganda",
         "Qadam tovushlari", "Gap tugadi", "Ortga qaramaganlar", "Devordagi yozuv", "Yomg'ir hidi", "Sovuq qo'llar", "Eshik ortida", "Baland ovoz", "Birinchi zarba", "Avtomat yonida", "Changda qolgan izlar", "Uloqtirilgan kepka", "Yarim tungi mehmon",
         "Oxirgi avtobusdan keyin", "Muzqaymoq do'koni oldida", "Ko'prik tagida", "Velosiped panjarasi", "Telefon jiringladi", "Bayroq", "To'xtagan soat", "Tutun", "Gugurt yorug'i", "Nafas", "Ko'chaning narxi", "Tishni tishga qo'yib", "Garaj eshigi", "Qulagan peshtaxta",
         "Sariq chiroq", "Hech kim chaqirmagan mehmon", "Besh qadam", "Shisha siniqlari", "Kechikkan signal", "Kim qoladi?", "Suv havzasi", "Uch hushtak", "Charm qo'lqop", "To'siq ortida", "Bo'sh bekat", "Kalitlar"]
HEADS_DON = ["Chorrahaga yo'l", "Toj uchun", "Eng qimmat asfalt", "Hamma chiroq bir joyda", "Taxt oldida", "Chorraha titradi", "Toj tushgan joy", "Eng baland zina"]

ARRIVE = [   # kelish
    "{ko} o'sha soatda bo'm-bo'sh edi. Avval bitta fara ko'rindi, keyin o'ntasi. {a} yetib kelgan edi.",
    "{a} motorlarini ko'cha boshida o'chirdi. Qolgan yo'lni piyoda bosib o'tishdi. Bu qo'rqitish uchun qilinadi, va odatda ish beradi.",
    "Avval mashina signalizatsiyasi yangradi. Keyin itlar hurdi. Keyin {ko} boshida {a} sardori paydo bo'ldi va hamma ovoz tindi.",
    "Kuzatuvchi bola hushtak chaldi: bir marta uzun, ikki marta qisqa. {b}da bu «dushman» degani. {a} allaqachon burchakda edi.",
    "Reja oddiy edi: tez kirish, tez olish, tez chiqish. {a} {ko} tomon burilganda, reja hali ishlayotgan edi.",
    "{ko} aholisi derazasini yopib, televizor ovozini ko'tardi. Pastda {a} va {b} bir-biriga qarab turardi.",
    "Yomg'ir endi boshlangan edi. {a} yigitlari kapyushonini kiydi, sardor kiymadi. U yuzini ko'rishlarini xohlardi.",
    "{b} bugun hujum kutmagan edi. Yo'q, aniqrog'i: bugun kutgan edi, lekin bu soatda emas.",
    "Bir bola yugurib kelib, nafasi qaytib aytdi: «Kelishyapti!» {b} sardori choyini oxirigacha ichdi, keyin o'rnidan turdi.",
    "Motorlar {ko}ga ikki tomondan kirdi. Bu {a}ning eski usuli: qochadigan yo'l qoldirmaslik.",
    "{a} sardori devordagi {b} belgisini ko'rdi, cho'ntagidan bo'yoq oldi va ustidan chizib tashladi. Shu bilan gap tugadi.",
    "Ko'cha oxiridagi avtomatning chirog'i lipillab turardi. Uning yorug'ida {a} saf tortdi. Hech kim gapirmadi.",
    "{b} qo'riqchilari karta o'ynab o'tirgan edi. O'yin yakunlanmadi. {a} stolni ag'darib kirib keldi.",
    "Telefonda faqat bitta so'z yozilgan edi: «Hozir». Besh daqiqadan keyin {a} {ko}da edi.",
    "{a} bu ko'chani uch kun kuzatgan. Kim qachon almashishini, qaysi chiroq yonmasligini bilishardi.",
    "{ko} tor. Bu yerda son emas, yelka hal qiladi. {a} buni bilib keldi, {b} esa shu yerda tug'ilgandek turardi.",
    "Oxirgi avtobus ketishi bilan {a} ko'chaning o'rtasiga chiqdi. Bekatda qolgan chol gazetasini yuziga tutdi.",
    "{b} sardori ovozni birinchi bo'lib eshitdi. «Bular biznikilar emas», dedi u. Va haq edi.",
    "Kimdir shishani tepib yubordi. U {ko} bo'ylab uzoq dumaladi. To'xtaganida ikki to'da yuzma-yuz edi.",
    "{a} sekin kirib keldi. Shoshilgan odam qo'rqadi, shoshilmagan odamdan qo'rqishadi.",
    "Garaj eshigi ortidan yorug'lik tushib turardi. {b} ichkarida edi. {a} eshikni taqillatmadi.",
    "O'sha kuni {ko}da to'y bo'lishi kerak edi. Bezaklar osilgancha qoldi: {a} kelganini ko'rib, mehmonlar tarqab ketdi.",
    "{a} yigitlari bilagiga oq lenta bog'lab oldi. Qorong'ida o'zinikini urib qo'ymaslik uchun. Demak, jang uzoq bo'lishini bilishardi.",
    "Shamol qog'ozlarni uchirib yurardi. {ko} boshida {a}, oxirida {b}. Orada faqat qog'ozlar.",
]
ARRIVE_N = [   # sonlar ma'lum bo'lsa
    "{a} {n} kishi bilan keldi. {b} tomonda {m} kishi bor edi. Bunday hisobni bolalar ham biladi, lekin ko'chada hisob boshqacha ishlaydi.",
    "Men sanadim: {a}dan {n} kishi o'tdi. {ko}da ularni {m} kishi kutayotgan edi.",
    "«Nechta?» — so'radi {b} sardori. «{n}», — dedi kuzatuvchi. «Bizda {m}. Boshlaymiz».",
    "{n} kishi yurganda ko'cha titraydi. {m} kishi kutganda ko'cha jim bo'ladi. O'sha kecha {ko}da ikkalasi ham bo'ldi.",
    "{b} {m} kishini safga turg'izdi. Ro'parada {a}: {n} kishi va bitta maqsad.",
    "Kechasi {n} soyani sanash oson emas. {b} {m} kishisi bilan har birini kutib oldi.",
    "{a} sardori {n} yigitini uchga bo'ldi. {b} {m} kishisini bir joyga to'pladi. Ikki xil reja, bitta ko'cha.",
    "Raqamlar oddiy: {n}ga qarshi {m}. Lekin raqamlar qo'rqmaydi, odamlar qo'rqadi.",
]
ARRIVE_DON = [
    "Chorrahaga hujum qilish uchun jasorat kam. Shuncha odamning ko'zi oldida yutqazishga tayyor bo'lish kerak. {a} tayyor edi.",
    "Shibuya chorrahasida o'sha kecha svetofor hamma tomonga qizil yondi. {a} baribir yurdi.",
    "Mening derazam aynan shu yerga qaraydi. {a} chorrahaga chiqqanida, qo'limdagi piyolani qo'yishni unutibman.",
    "«Taxt o'rindiq emas, — degan edi bir mijozim. — U nishon». {b} buni o'sha kecha yana his qildi: {a} kelayotgan edi.",
    "Butun Tokio bilardi: {a} bugun chorrahaga chiqadi. Faqat qachonligini hech kim bilmasdi. Soat birdan o'tganda bildik.",
    "Chorrahaning to'rt tomonidan ham fara yondi. {b} aylanib qaradi: hamma tomonda {a}.",
    "Toj uchun kelganlar odatda baqirib keladi. {a} jim keldi. Shuning o'zi {b}ni xavotirga soldi.",
    "{a} sardori chorrahaning qoq o'rtasida to'xtadi va yuqoriga, chiroqlarga qaradi. «Chiroyli ekan, — dedi. — Qolamiz».",
]
DETAIL = [   # joy va ob-havo
    "Havo sovuq edi, nafas bug' bo'lib chiqardi.", "Yaqin atrofda kimdir noodl pishirayotgan edi, hidi butun ko'chaga yoyilgan.", "Tepada poyezd o'tdi va bir lahza hech narsa eshitilmadi.", "Asfalt hali ho'l, chiroqlar unda ikki martadan ko'rinardi.",
    "Eski reklama taxtasi shamolda taqillab turardi.", "Kimningdir balkonida kir yoyilgan edi, yarim tunda ham olishmagan.", "Uzoqda bir it bir xil ohangda hurardi.", "Chiroqlarning yarmi yonmasdi, qolgani esa keragidan yorug' edi.",
    "Tuman pastlab, odamlarning tizzasigacha tushgan edi.", "Muzlatkich mashinasi yo'lni yarmigacha to'sib turardi.", "Ko'cha boshidagi soat besh daqiqa orqada edi.", "Osmonda oy bor edi, lekin unga hech kim qaramasdi.", "Panjarada kimningdir bir juft qo'lqopi osilib qolgan.",
    "Bugun shamol dengiz tomondan esardi, sho'r hid bilan.", "Yopiq do'kon oldida bitta stul turardi, bo'sh.", "Yo'l chetida eriyotgan qor qora rangda edi.", "Radio qaysidir derazadan eski qo'shiq aytardi.", "Yomg'ir to'xtagan, tomlardan hali ham tomchilardi.",
    "Kechasi ko'cha kunduzgidan tor ko'rinadi.", "Bir mashina farasini o'chirib, orqaga qaytib ketdi. Aqlli haydovchi.", "Elektr simlarida qarg'alar tizilib o'tirardi, xuddi tomoshabinlardek.", "Bekatdagi reklamada jilmaygan odam bor edi. Yagona jilmaygan odam.",
    "Quvurdan bug' chiqib, hammaning yuzini yashirardi.", "Ko'cha oxirida qurilish krani qizil chirog'ini miltillatardi.",
]
AFTER = [   # jangdan keyin
    "Bir yigit o'z tishini kaftida ushlab, kulib o'tirardi.", "Raqiblardan ikkisi bir-biriga sigaret tutdi. Keyin har kim o'z yo'liga ketdi.", "Oynasi singan do'kon egasiga pulni o'sha kechaning o'zida tashlab ketishdi.", "Yerda qolgan kepkani hech kim olmadi. Ertalab men oldim.",
    "{w} sardori yaradorlarni birinchi jo'natdi, o'zi oxirida ketdi.", "Kimdir yig'ladi. Hech kim eshitmaganga oldi.", "{l} sardori motoriga o'tirib, kalitni uch martada topdi.", "Tepadagi derazadan bir kampir pastga bitta choyshab tashladi. Yaralarni bog'lashga.",
    "Qon yomg'ir bilan ketadi. Gap esa qoladi.", "Uzoqdan sirena eshitildi, lekin boshqa ko'chaga burildi.", "{w} yigitlari qo'shiq aytmoqchi bo'ldi, so'zini hech kim bilmas ekan.", "Bir necha daqiqa hech kim telefonini olmadi. Uyga nima deb yozishni bilishmasdi.",
    "Yiqilganlarni sanash urushishdan uzoqroq davom etdi.", "{l} yo'lda bir og'iz ham gapirmadi. Shunday jimlikdan keyin odatda qasos keladi.", "Bir bola yerdan singan zanjir halqasini topib, cho'ntagiga soldi.", "Tongda bu yerdan maktab bolalari o'tdi, va hech narsani sezishmadi.",
    "Yarador yigit so'radi: «Yutdikmi?» Unga ikki xil javob berishdi.", "Motorlar soviyotganda chiqaradigan ovoz bor, soatga o'xshaydi. O'sha kecha uzoq chiqilladi.", "{w} sardori mushtini ochib-yumib ko'rdi. Hammasi joyida. Bu safar.", "Ko'cha chirog'i yana lipilladi va nihoyat o'chdi.",
]
EMPTY_WIN = [   # qo'riqchisiz ko'cha
    "Ko'chada hech kim yo'q edi. {b} qo'riqchi qo'yishni unutgan yoki ulgurmagan. {a} devordagi belgini almashtirdi, xolos.",
    "{a} jang kutib kelgan edi. Kutib olgani esa bo'sh ko'cha va o'chmagan chiroq bo'ldi. Bunday g'alaba ham g'alaba.",
    "«Hammasi qani?» — so'radi {a} yigitlaridan biri. Javob beradigan odam yo'q edi. {ko} bir og'iz so'zsiz qo'l almashdi.",
    "Bo'sh ko'chani olish oson. Uni ushlab turish qiyin. {b} birinchisini unutdi, {a} ikkinchisini endi o'rganadi.",
    "{b} o'sha kecha boshqa joyda band edi. {a} esa aynan shuni kutgan. Eng jim g'alaba eng aqlli g'alaba bo'ladi.",
    "Eshik ochiq, chiroq yoniq, choynak hali issiq. {b} endigina ketgan. {a} choyni ichib, qolib ketdi.",
]
FIGHT = {
    "crush": ["Bu jang emas, to'lqin edi. {w} bir yurishda {l}ning safini ikkiga bo'lib tashladi.", "Birinchi daqiqadayoq hammasi ma'lum bo'ldi. {w} oldinga yurdi, {l} esa turgan joyini topolmay qoldi.",
              "{l} qattiq turishga harakat qildi. Lekin {w} ko'proq, tezroq va g'azabliroq edi.", "Ba'zi janglar haqida uzoq gapirib bo'lmaydi. {w} keldi, urdi, tamom.",
              "{w} shunday bosib bordiki, orqadagilar ham zarba berishga ulgurmadi. {l} safi qog'ozdek yirtildi.", "Yarim daqiqa ichida {l}ning oldingi qatori yo'q edi. Qolganlari ko'zi bilan chiqish yo'lini qidirdi.",
              "{l} sardori «To'xtang!» deb baqirdi. O'zinikilargami yoki {w}gami, hech kim tushunmadi.", "Kuch ustunligi shovqin qilmaydi. {w} shunchaki yurdi va {l} chekindi.",
              "Bitta motor yiqildi, ikkinchisi, uchinchisi. {l} endi jangni emas, zararni sanardi.", "{w} qatorma-qator bosdi. Uchinchi qatorga navbat ham kelmadi."],
    "good": ["{l} yaxshi boshladi. Bir necha daqiqa hatto ustun ham edi. Keyin {w} nafasini rostladi va ko'cha burilib ketdi.", "Ikki marta {w} orqaga surildi, uch marta qaytdi. Hisobni o'sha bittasi hal qildi.",
             "{w} chap qanotdan aylandi. {l} buni ko'rdi, lekin ko'rish bilan ulgurish boshqa narsa.", "{l} safida bitta yoriq bor edi. {w} uni topdi va o'sha yerga hammasini tashladi.",
             "Avval mushtlar gaplashdi, keyin tayoqlar, keyin faqat irodalar. {w}niki uzoqroq yetdi.", "{w} shoshilmadi. Raqibni charchatdi, joyidan qo'zg'atdi va kerakli daqiqada bosdi.",
             "Devor bo'yidagi velosipedlar qator bo'lib quladi. O'sha shovqinda {w} oldinga o'tdi va to'xtamadi.", "{l} oxirigacha tarqalmadi. Shuning uchun ular haqida ham yozyapman. Lekin ko'cha {w}ga qoldi.",
             "Kimdir yong'in o'chirgichni sepib yubordi. Oq tumandan birinchi bo'lib {w} chiqdi.", "{w} sardori safning oldida edi. {l}niki orqada. Farq shunda bo'ldi.",
             "Jang yo'lakdan yo'lga, yo'ldan yana yo'lakka ko'chdi. Har ko'chishda {w} bir qadam yutdi.", "Birinchi zarbani {l} berdi. Oxirgisini {w}."],
    "even": ["Men o'n daqiqa qaradim va kim yutayotganini bilolmadim. Ular ham bilmasdi. {w} oyoqda qolgani uchun yutdi, boshqa sababi yo'q.", "Hech kim bir qadam ham bermadi. Oxirida ikki tomonda bir hovuch odam qoldi va {w} tomonda bittasi ko'proq edi.",
             "Bu jangni ikki tomon ham umr bo'yi eslaydi. {w} g'alabani, {l} esa oxirgi daqiqani.", "Shunday teng janglarda hammasini mayda narsa hal qiladi: sirg'angan oyoq, kech ochilgan ko'z. O'sha mayda narsa {w} tomonda bo'ldi.",
             "{l} yutayotgan edi. Rostdan ham. Keyin {w}dan bittasi yiqilgan joyidan turdi, orqasidan yana bittasi, keyin hammasi.", "Tishni tishga qo'yib urishishdi. Baqiriq ham tindi, faqat nafas eshitilardi. {w} bir nafas ko'proq oldi.",
             "Ikki sardor bir-biriga yetib borguncha, yo'lda hamma yiqilgan edi. {w} sardori bir soniya oldin yetdi.", "Uch marta «tugadi» deb o'yladim. Uch marta xato qildim. To'rtinchisida {w} turardi.",
             "Bunday kechadan keyin g'olib ham quvonmaydi. {w} yerga o'tirib qoldi va uzoq jim turdi.", "Teng kuchlar uchrashganda ko'cha yutqazadi: bironta butun oyna qolmadi. {w} esa oyoqda qoldi."],
}
RESULT_ATT = ["Tongda {ko}da boshqa bayroq bor edi: {w}.", "{ko} endi {w}niki. {l} yarador yigitlarini yelkasiga olib, orqa yo'ldan ketdi.", "{w} sardori ko'cha boshidagi chiroqqa kepkasini ilib qo'ydi. Bu yerda bu «uydaman» degani.",
              "{l} ketdi. Ketayotib bittasi orqasiga qaradi va barmog'ini ko'tardi: qaytamiz.", "Devordagi eski yozuv ustidan yangisi tushdi. {w}. Bo'yog'i hali quruq emas edi.", "{l} uchun bu shunchaki ko'cha emas edi. {w} uchun ham endi shunday.",
              "Do'kondor ertalab pardasini ko'tarib, yangi xo'jayinlarga salom berdi. Ko'cha shunaqa: tez o'rganadi. {w} endi shu yerda.", "{w} ko'chani oldi va o'sha kechaning o'zida qo'riqchi qo'ydi. Boshqalarning xatosidan o'rganishgan.",
              "Qulf almashdi, yozuv almashdi, choy beradigan odam almashdi. {ko} — {w}.", "«Bizniki», — dedi {w} sardori. Baland ovozda emas. Shart ham emas edi."]
RESULT_DEF = ["{ko} joyida qoldi, {w} ham joyida qoldi. {l} esa kelgan yo'lidan qaytdi.", "{w} bir qadam ham bermadi. {l} buni kutmagan edi, menimcha {w}ning o'zi ham.", "{l} chekindi. Motorlarning yarmi yurmadi, itarib ketishdi.",
              "«Uyimga taqillatmay kirma», — dedi {w} sardori ketayotganlarning orqasidan.", "{w} uchun bu g'alaba emas, oddiy tun edi. Uylarini himoya qilishdi, xolos.", "{l} ko'cha oxirida to'xtab, uzoq qarab turdi. Keyin chiroqlarini o'chirib ketdi.",
              "Ertalab {w} yigitlari ko'chani supurishdi. Shisha, tish, bitta poyabzal.", "Bu ko'chani olish mumkinligiga {l} ishongan edi. Endi ishonmaydi. {w} yana chiroqni yoqdi.", "{w} turib berdi. Ba'zan butun hikoya shu ikki so'zdan iborat.",
              "{l} ketgach, {w} sardori zinaga o'tirdi va birinchi marta qo'llari titrayotganini ko'rdi."]
RESULT_DON = ["Ertalab hamma bitta ismni aytdi: {w}. Tokioning yangi Doni.", "Toj temirdan emas, shovqindan yasaladi. O'sha kecha butun shovqin {w} haqida edi.", "{w} chorrahaning o'rtasida turdi. Mashinalar aylanib o'tdi. Hech kim signal chalmadi.",
              "{l} orqasiga qaramay ketdi. {w} esa oldinga qaradi va, menimcha, endi hamma unga qarayotganini tushundi.", "Chiroqlar yashil yondi. {w} qimirlamadi. Endi chiroq uni kutadi."]
RESULT_DON_DEF = ["Taxt qimirlamadi. {w} yana o'rniga o'tirdi, {l} esa yana navbatga turdi.", "{w} Don bo'lib uyg'ondi va Don bo'lib uxladi. Oradagi soatlar haqida gapirishni xohlamadi.", "{l} chorrahagacha yetdi. Tojgacha emas.",
                  "Yana bir da'vogar ketdi. {w} hisoblashdan to'xtagan, men esa hisoblayapman."]
DEAD = ["O'sha jangdan {d} kishi safga qaytmadi.", "{d} ta stul endi bo'sh turadi.", "Ikki tomondan jami {d} kishi yo'qotildi. Daftarda bu bitta raqam. Hayotda esa {d} ta uy.", "Yo'qotish: {d}. Hech kim bu raqam bilan maqtanmadi.",
        "Tez yordam uch marta keldi. {d} kishi safdan chiqdi.", "{d} kishi. Men har biriga bitta piyola choy quyib, derazaga qo'ydim.", "Hisob og'ir chiqdi: {d} kishi.", "{d} nafar yigitning motori garajda egasiz qoldi."]
AGAIN = ["Bu ikki nom {k}-marta to'qnashdi. Oxirgi safar {x} yutgan edi.", "Eski hisob: {k}-uchrashuv. Oldingisida g'alaba {x} tomonda bo'lgan.", "Ular bir-birini yuzidan tanirdi. {k}-jang, va {x} hali ham oldingi g'alabasi bilan maqtanib yurardi.",
         "«Yana senmi?» — «Yana men». {k}-marta. O'tgan gal {x} kulgan edi."]
STREAK = ["{x} ketma-ket {k} ta jangda yutib kelayotgan edi. Bunday paytda odam o'zini yengilmas deb o'ylaydi.", "{x} uchun bu {k} ta g'alabadan keyingi jang edi. Omad ham charchaydi, deyishadi.", "Shahar {x} haqida gapira boshlagan edi: ketma-ket {k} ta g'alaba."]
SLUMP = ["{x} oxirgi {k} jangida yutqazgan. Yana bitta mag'lubiyat, va yigitlar tarqala boshlaydi.", "{x} {k} marta yiqildi va yana keldi. Buni ahmoqlik deyish mumkin. Men boshqa so'z ishlataman."]
MANY = ["Kutilmaganda motor ovozi yana kuchaydi. {c} ham yetib keldi. Endi hamma hammaga qarshi edi.", "Eng yomoni keyin bo'ldi: {c} ham aynan shu ko'chani, aynan shu soatda tanlagan ekan.", "Ikki kishi urishsa, uchinchisi yutadi, deyishadi. {c} ham shunga ishongan bo'lsa kerak: u ham keldi."]
MASK = ["{a}. Bu nomni shu kechagacha hech kim eshitmagan. Yuzlari niqobda, motorlarida raqam yo'q.", "Niqobli odamlar o'zini «{a}» deb atadi. Shahar esa savol berdi: ular kim va ularni kim yubordi?", "{a} degan to'dani ro'yxatdan qidirdim. Yo'q. Demak, kimdir o'z ismini yashiryapti."]
HERO = ["{h} safning oldida edi. Uni ko'rib, {g} yigitlarining yelkasi to'g'rilandi.", "{g} tomonda {h} bor edi. Bunday odam bitta emas, o'ntaga o'tadi.", "{h} jaketini yechib, yigitlardan biriga berdi: «Ushlab tur». {g} shu gapdan keyin yugurdi.",
        "{g} bekorga ishonmagan edi: {h} yetib kelgan.", "«{h}!» — deb baqirdi kimdir. {g} safi jonlanib ketdi."]
SKILL = ["{h} o'zining mashhur «{s}» usulini ishlatdi, va jangning rangi o'zgardi.", "Shunda {h} «{s}»ni boshladi. Buni ko'rgan odam keyin uzoq gapirib yuradi.", "Hammasi osilib turgan paytda {h} «{s}» bilan yo'l ochdi."]
TRICK = ["{g} kuchda past edi. Lekin {h} boshini ishlatdi: chekingandek qilib, raqibni tor yo'lakka tortib kirdi. Qopqon yopildi.", "{h} jangga emas, ko'chaga qaradi. Qayer tor, qayer qorong'i. Keyin ikki so'z aytdi, va {g} kutilmagan tomondan chiqib keldi.",
         "Kuch emas, aql gapirdi: {h} raqib safidagi eng zaif joyni topdi va {g} hammasini o'sha yerga tashladi."]
GARR = ["Chorrahani {b} egallab turardi. Shahar o'z yuragini qaytarib olmoqchi edi, va bugun navbat {a}ga keldi.", "{b} chorrahani o'z uyidek ko'rardi. {a} esa buni xato deb hisoblardi."]
LOCAL = ["Bu yerda to'da yo'q edi, mahalliy bezorilar bor edi. Ular ro'yxatga kirmaydi, lekin mushti haqiqiy.", "{ko}ni {b} qo'riqlardi: nomi katta emas, jahli katta odamlar."]

SAY = {   # pufakdagi gaplar
    "att": ["Bu ko'cha endi bizniki!", "Yo'lni bo'shatinglar.", "Gap uchun kelmadik.", "Kimsan? Muhimmas.", "Uch soniya. Bir...", "Bayrog'ingni o'zing ol.", "Sizni ko'p kutdikmi?", "Hammasi tayyormi? Kettik!", "Qo'rqqan uyga ketsin!", "Bugun bittamiz qolamiz.", "Chiroqni o'chir. Boshladik.",
            "Eshitganmisan biz haqimizda?", "Ko'chani so'ramaymiz. Olamiz.", "Saflan! Orqaga qarama!", "Shu yerda tugatamiz.", "Kechikdik? Yo'q, o'z vaqtida.", "Bitta zarba, bitta ko'cha.", "Motorni o'chirma. Tez bo'ladi."],
    "def": ["Bir qadam ham bermaymiz!", "Uyimga taqillatmay kirdingmi?", "Kel. Kutib turgan edim.", "Bu yerda chegara. Mana shu chiziq.", "Orqamizda uyimiz bor!", "Yana biri keldi...", "Xato burilibsan, do'stim.", "Hamma o'rniga! Tur, turaver!", "Sanab qo'y: bu oxirgi qadaming.", "Ko'p gapirding.",
             "Biz bu yerda qolamiz.", "Shoshma, boshlanmadi hali.", "Safni buzmang!", "Menikini olish uchun meni yiqit.", "Nechta bo'lsang ham kel."],
    "win": ["Uyga ketamiz. Yo'q... shu yer uy.", "Hamma tirikmi? Sana!", "Kim keyingi?", "Eslab qol bu nomni.", "Bugun yaxshi uxlaymiz.", "Yozib qo'y: biz yutdik.", "Bu hali boshlanishi.", "Yaralanganlarga qara, tez!", "Aytgandim-ku.", "Choy bormi?", "Yiqilganini turg'iz. Dushman bo'lsa ham.", "Chiroqni yoq!"],
    "lose": ["Qaytamiz. Eslab qol.", "Yigitlarni ol. Ketdik.", "Bugun emas...", "Aybim. Men shoshdim.", "Ustimdan kulma. Kulma!", "Yana bir marta. Albatta.", "Hali... tugamadi.", "Orqaga! Hamma orqaga!", "Qo'limni his qilmayapman...", "Buning javobi bo'ladi."],
    "don_att": ["Toj senga katta kelibdi.", "Tur o'rningdan. Navbat meniki.", "Butun shahar qarasin!", "Chorraha bitta. Don ham."], "don_def": ["Toj kerakmi? Kelib ol.", "Mendan oldingilar ham shunday degan.", "Bu yerda men turaman!", "Yana kim qoldi? Hammangiz keling!"],
    "mask": ["Kimligimiz muhim emas.", "Bizni hech kim yubormagan.", "Yuzimni ko'rsang, kech bo'ladi."],
    "new": ["To'rttamiz. Hozircha.", "Nomimizni eslab qol!", "Boshladik, yigitlar.", "Bitta ko'cha. Keyin hammasi."],
}
CAP = ["Soat {t}. {ko}.", "{ko}, soat {t}.", "{t}. Shahar uxlamaydi.", "{ko}. Soat {t}, chiroqlar o'chdi.", "Soat {t}da {ko} jim edi."]
CAP2 = ["Va boshlandi.", "Keyin hech kim gapirmadi.", "Bir soniya. Ikki soniya.", "Orqaga yo'l yo'q edi.", "Hammasi birdan bo'ldi.", "Sovuq havo, issiq mushtlar.", "Ko'cha torayib ketdi.", "Shisha sinishi eshitildi.", "Yuraklar motordan tez urdi.", "Endi faqat mushtlar gapiradi."]
CAP_END = ["Tong otdi.", "Bir soatdan keyin.", "Jimlik qaytdi.", "Va hammasi tugadi.", "Chiroq yana yondi.", "Oxirida bitta nom qoldi.", "Politsiya kech keldi."]

WAR_ON = ["Soat {t}da urush ochildi. Buni hech kim e'lon qilgani yo'q, menga esa piyolalar titrashi yetdi.", "{t}. Birinchi motor o't oldi. Oradan bir daqiqa o'tmay, butun shahar guvillardi.", "Hamma kutgan soat keldi: {t}. Ko'chalar ochildi, eshiklar yopildi.",
          "Soat {t}da kimdir osmonga raketa otdi. Bayram emas edi.", "{t}. Oshxonadagi yigitlar birdan o'rnidan turdi. Bittasi ovqatini tugatmadi.", "Tokio soat {t}gacha oddiy shahar edi. {t}dan keyin esa xarita.",
          "Soat {t}. Men chiroqni o'chirdim, derazani ochdim va daftarni oldim.", "{t}da telefonlar bir vaqtda jiringladi. Keyin motorlar javob berdi."]
WAR_OFF = ["Tongga yaqin shovqin tindi. Hisob: {n} ta hujum, {c} ta ko'cha egasini o'zgartirdi, {d} kishi safdan chiqdi.", "Urush tugadi. Bu kechaning raqamlari: {n} hujum, {c} ko'cha, {d} yo'qotish. Raqamlar sovuq, choy ham.",
           "Motorlar birma-bir jim bo'ldi. {n} marta hujum qilishdi, {c} ta ko'cha qo'ldan qo'lga o'tdi. {d} kishi uchun bu oxirgi kecha bo'ldi.", "Oxirgi fara burchakda yo'qoldi. Daftarga yozdim: {n} hujum, {c} ko'cha, {d} kishi."]
SMALL = ["{a} {ko}ni {b}dan tortib oldi.", "{ko}da {a} yutdi, {b} chekindi.", "{b} {ko}ni boy berdi: {a} kuchliroq chiqdi.", "{a} bayrog'i {ko}da ko'tarildi. {b}niki yig'ib olindi.", "{ko} uchun {b} kurashdi, lekin ko'cha {a}ga o'tdi."]
SMALL_DEF = ["{b} {ko}ni saqlab qoldi, {a} qaytib ketdi.", "{a} {ko}ga bostirib kirdi va quruq qaytdi. {b} turib berdi.", "{ko}da {b} {a}ning hujumini qaytardi.", "{b} uchun oddiy tun: {a} keldi, {a} ketdi. {ko} joyida."]
REST = ["O'sha kecha boshqa ko'chalarda ham tinch emas edi.", "Hammasini ko'rib ulgurolmadim. Qolganini mijozlar aytib berdi.", "Men bitta derazadan qarayman, urush esa yuz ko'chada ketadi. Eshitganlarim:", "Shu tunning mayda satrlari. Kimdir uchun esa eng katta kecha."]
FREE = ["Egasiz ko'chalar ham uzoq kutmadi: {x}.", "Kimdir urishdi, kimdir esa bo'sh turgan ko'chalarni oldi: {x}.", "Xaritadagi oq dog'lar ham kamaydi. {x}."]
RAID = ["Bezorilar ham bo'sh turmadi. {x}.", "Quvilgan bezorilar qasos oldi yoki olishga urindi. {x}.", "Mayda bezorilar katta to'dalardan qolgan burchaklarda yurdi. {x}."]
NEWS = ["Shu kunlarda shaharda yangi nomlar eshitildi: {x}.", "Oshxona devoriga yangi belgilar chizib ketishdi: {x}. O'chirmadim.", "Yana kimdir to'da tuzdi. Yana kimdir chorrahani orzu qildi: {x}.", "Yangi motorlar, yangi nomlar: {x}. Bir oydan keyin qaysi biri qoladi?",
        "Bugun shu nomlar birinchi marta aytildi: {x}."]
NEWS_BIG = ["Birinchi kuni shuncha nom eshitdimki, daftar yetmay qoldi. {x}.", "Shahar bir haftada to'ldi. Har burchakda to'rtta yigit va bitta nom: {x}.", "Hammasi deyarli bir vaqtda paydo bo'ldi: {x}."]
DON_NEW = ["{a} endi Tokioning Doni. {l} qanday o'tirgan bo'lsa, shunday, bir og'iz so'zsiz o'rnidan turdi.", "Toj {a}ga o'tdi. Shahar bir kun jim turdi, keyin yangi ismga o'rgandi.", "Bugundan boshlab chorrahada {a} turadi. Hamma salom beradi, hamma ko'z tashlaydi.",
           "{a} chorrahani oldi. O'sha oqshom oshxonamda hamma pichirlab gapirdi.", "Yangi Don: {a}. Eng baland joy, eng sovuq shamol."]
DON_FIRST = ["Taxt uzoq bo'sh turmadi. Eng kuchli to'da {a} bo'ldi, va birinchi Don uning sardori chiqdi.", "Kimdir birinchi bo'lishi kerak edi. {a} chorrahaga chiqdi va hech kim «yo'q» demadi."]
DECREE = ["Don farmon chiqardi. Qog'ozni har bir burchakka yopishtirishdi, meniki ham bor.", "Chorrahadan ovoz keldi: Don gapiryapti.", "O'sha kuni shahar Donning so'zini muhokama qildi.", "Farmon qisqa edi. Uzun gapni zaiflar aytadi, deyishadi."]
NIGHT_HERO = ["Bu tunning ismi — {w}: {k} ta g'alaba.", "Agar bu kechani bitta nom bilan atash kerak bo'lsa, u {w} bo'ladi. {k} marta yutdi.", "{w} o'sha kecha {k} marta urishib, {k} marta turib qoldi. Ertasiga hamma shuni gapirdi."]

# Riku haqida: har bob oxirida bitta lavha, tartib bilan. (rasm, sarlavha, matn, pufakdagi gap)
RIKU = [
    ("alley", "Riku", ["O'sha kuni oshxonaga bir bola kirdi. O'n olti yoshlarda, poyabzali ho'l. Hamma stul bo'sh edi, u eng chetdagisini tanladi.", "— Pulim yo'q, — dedi u. — Lekin idish yuvaman.", "Ismi Riku ekan. Idishlarni yaxshi yuvdi."], "Pulim yo'q. Lekin idish yuvaman."),
    ("close", "Idish yuvuvchi", ["Riku ertasiga ham keldi. So'ramasdan etakni taqdi.", "U derazaga qarab ishlaydi. Motor o'tsa, qo'li to'xtaydi. Motor ketsa, yana yuvadi. Men hech narsa demadim. Shu yoshda men ham shunday qaraganman."], "Bular... qaysi to'da?"),
    ("roof", "Tomdagi joy", ["Riku tunni qayerda o'tkazishini bilib qoldim: oshxonam tomida. Eski ko'rpani olib chiqib berdim.", "— Bu yerdan butun shahar ko'rinadi, — dedi u. — Har kecha chiroqlarni sanayman.", "— Nechta?", "— Har safar har xil."], "Butun shahar shu yerdan ko'rinadi!"),
    ("alley", "Uchta savol", ["Riku uchta savol berdi. To'daga qanday kirishadi? Qo'rqish mumkinmi? Yutqazgan odam keyin nima qiladi?", "Birinchisiga javob bermadim. Ikkinchisiga «ha» dedim. Uchinchisiga esa: «Idish yuvadi».", "U uzoq kuldi. Birinchi marta."], "Qo'rqish mumkinmi?"),
    ("close", "Ko'kargan qosh", ["Bugun Riku kech keldi. Qoshi ko'kargan, yengi yirtiq.", "— Yiqildim, — dedi.", "— Kimga? — deb so'radim.", "U indamadi. Men muz berdim. Ba'zi savollarning javobi muz."], "Yiqildim, xolos."),
    ("ride", "Birinchi motor", ["Mijozlardan biri eski mopedini tashlab ketdi: «Tuzata olsang, seniki».", "Riku uch kecha uxlamadi. To'rtinchi kuni ertalab ko'chada shunday ovoz chiqdiki, qo'shnilar derazani ochdi. Moped yurdi. O'n metr. Keyin o'chdi.", "Uning yuzini ko'rsangiz edi."], "Yurdi! Ko'rdingizmi? Yurdi!"),
    ("roof", "Aka", ["Tomda o'tirib, Riku akasi haqida gapirdi. Akasi ham to'dada bo'lgan. Bir kuni chiqib ketgan, qaytmagan.", "— Uni qidiryapsanmi? — dedim.", "— Yo'q, — dedi u. — Nega ketganini tushunmoqchiman."], "Nega ketganini tushunmoqchiman."),
    ("face_off", "Taklif", ["Oshxona oldida uchta yigit Rikuni to'xtatdi. Bittasi yelkasiga qo'l tashladi: «Bizga chaqqon bola kerak».", "Riku menga qaradi. Men qozonga qaradim. Bu uning savoli edi, meniki emas.", "— O'ylab ko'raman, — dedi u. Yaxshi javob. Shu shaharda kam odam o'ylab ko'radi."], "O'ylab ko'raman."),
    ("alley", "Xat tashuvchi", ["Riku o'ylab ko'rdi va o'rtadagi yo'lni tanladi: xat tashiydi. Hech kimning safida emas, hammaning ko'chasida.", "— Xatni ochib o'qiysanmi? — dedim.", "— Yo'q, — dedi u xafa bo'lib. — Men pochtachiman, josus emasman."], "Men pochtachiman, josus emas!"),
    ("ruin", "Yomg'ir ostida", ["U ho'l holda kirib keldi va ancha gapirmadi. Xatni yetkazishga borgan ekan. Oluvchi yo'q edi. Umuman yo'q edi endi.", "— Xatni nima qildim deb o'ylaysiz?", "— Qaytarding.", "— Yo'q. O'qidim. Onasidan ekan."], "Endi uni kimga beraman?"),
    ("close", "Jahl", ["Riku bugun piyolani sindirdi. Atayin.", "— Hammasi bitta ko'cha uchun! Bitta asfalt uchun!", "Men siniqlarni supurdim. U ham o'tirib supura boshladi. Keyin birga jim ichdik. Piyola qimmat emas edi."], "Hammasi bitta asfalt uchunmi?!"),
    ("roof", "Chiroqlar soni", ["— Bugun kam, — dedi Riku tomda. — Chiroqlar kam.", "Men ham qaradim. Rostdan ham kam edi. Urushdan keyin odamlar chiroqni erta o'chiradi.", "U qo'l fonarini yoqib, tom chetiga qo'ydi. «Bitta qo'shildi», dedi."], "Bitta qo'shildi."),
    ("glory", "Qahramon", ["Kecha Riku yarador yigitni uch kvartal yelkasida ko'tarib kelibdi. Qaysi to'dadanligini so'ramabdi ham.", "Ertalab o'sha yigitning sardori keldi, eshik oldida bosh egdi va ketdi. Bir og'iz ham gapirmadi.", "Riku qip-qizil bo'lib idish yuvardi."], "Qaysi to'dadan? Bilmayman."),
    ("photo", "Akasining surati", ["Bir mijoz devordagi eski suratga uzoq qaradi. Keyin Rikuga qaradi.", "— Sening ko'zing o'shanikiga o'xshaydi. U shu yerda ishlagan. Yigirma yil oldin emas, ikki yil oldin.", "Riku sekin menga burildi. Men buni aytishim kerak edi. Oldinroq."], "Siz uni tanirdingizmi?"),
    ("alley", "Jimlik", ["Riku ikki kun kelmadi. Idishlarni o'zim yuvdim. Yomon yuvdim.", "Uchinchi kuni keldi, etakni taqdi va dedi:", "— Hammasini ayting. Boshidan.", "Aytdim."], "Hammasini ayting. Boshidan."),
    ("ride", "Akasi haqida", ["Uning akasi shu ko'chaning eng tez haydovchisi edi. Lekin hammaga boshqa narsa bilan yodda qolgan: u har jangdan keyin ikki tomonning yaradorini tashirdi.", "— Demak, men ham... — dedi Riku va gapini tugatmadi.", "— Demak, sen ham, — dedim men."], "Demak, men ham..."),
    ("gate", "Oq kurtkalilar", ["Riku uchta do'stini boshlab keldi. To'rtalasida oq kurtka, orqasida qo'lda chizilgan bitta chiroq.", "— To'da tuzdingmi? — dedim.", "— Yo'q. Biz urushmaymiz. Biz keyin kelamiz. Yiqilganlarni olib ketgani.", "Oq kurtkalarni birinchi kuniyoq ifloslantirishdi. Shunisi to'g'ri."], "Biz urushmaymiz. Biz keyin kelamiz."),
    ("sirens", "Tushunmovchilik", ["Politsiya oq kurtkalilarni ham ushladi. Kechasi ko'chada to'rtta bola va ikkita yarador: tushuntirish qiyin.", "Uchta har xil to'daning sardori borib, ular uchun gapirdi. Bir-biriga qaramay, navbatma-navbat. Bunday narsani men qirq yilda ko'rmaganman."], "Ular biz bilan emas. Ular hammamiz bilan."),
    ("roof", "Reja", ["Tomda endi to'rt kishi o'tiradi. Riku xarita chizibdi: qaysi ko'chada dorixona bor, qaysi eshik kechasi ochiq.", "Don ham, sardorlar ham xarita chizadi. Ularnikida ko'chalar kimniki ekani yozilgan. Rikunikida esa qayerda yordam borligi."], "Mana bu eshik doim ochiq."),
    ("ruin", "Kech qolgan kecha", ["Bir kecha kech qolishdi. Besh daqiqaga.", "Riku tongda keldi, idish yuvdi, hammasini, tozalarini ham. Men to'xtatmadim.", "— Akam ham kech qolganmi? — dedi u nihoyat.", "— Ha, — dedim. — Bir marta. Shundan keyin tezroq haydaydigan bo'lgan."], "Besh daqiqa. Faqat besh daqiqa..."),
    ("close", "Tabassum", ["O'sha bola, besh daqiqalik bola, tirik ekan. Bugun qo'ltiqtayoqda kirib keldi va Rikuning oldiga bitta kepka qo'ydi.", "— Mening kepkam. Endi seniki.", "Riku kepkani kun bo'yi yechmadi. Idish yuvganda ham."], "Tirik ekansan!"),
    ("brawl", "O'rtaga chiqqan bola", ["Ko'cha o'rtasida ikki saf turardi. Riku ularning o'rtasidan yurib o'tdi, yiqilgan yigitni turg'izdi va yana yurib chiqdi.", "Hech kim qimirlamadi. O'n soniya butun urush bitta bolani kutib turdi."], "Kechirasizlar. O'tib ketay."),
    ("alley", "Xat", ["Rikuga xat keldi. Pochtachiga xat kelishi g'alati, dedi u. Konvertda manzil yo'q, faqat surat: dengiz bo'yi, moped va notanish shahar.", "Orqasiga bitta so'z yozilgan: «Yuribmanmi?»", "U savolni men tushunmadim. Riku tushundi. Bu akasining gapi ekan."], "Bu... akamning yozuvi."),
    ("roof", "Yo'l", ["— Borasanmi? — dedim tomda.", "— Mavsum tugasin, — dedi Riku. — Bu yerda hali ish bor. Keyin boraman. Keyin qaytaman.", "Shu shaharda ko'p odam «qaytaman» deydi. Buniki rost edi, eshitilib turardi."], "Mavsum tugasin. Keyin boraman."),
]
FINAL = ("ride", "Oxirgi sahifa", ["Mavsum tugadi. Ertalab Riku mopedini oshxona oldiga olib chiqdi. Endi u o'n metr emas, ancha uzoqqa yuradi.", "Kurtkasini menga qoldirdi: «Kim birinchi kirsa, shunga bering». Etakni esa o'zi bilan oldi. Nega, bilmayman.", "Moped burchakda yo'qoldi. Men derazani artdim, qozonni qo'ydim va daftarning yangi betini ochdim.",
          "Yarim soatdan keyin eshik ochildi. O'n olti yoshlardagi bola, poyabzali ho'l.", "— Pulim yo'q, — dedi u.", "— Idish yuvasanmi? — dedim men."], "Qaytaman! Choyni sovitmang!")
