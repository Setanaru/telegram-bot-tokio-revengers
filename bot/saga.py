"""📖 Bosqin hikoyasi: chegaradagi uzoq jang boblarga bo'linib, jonli tomosha bo'ladi.

1-qism (INV_OPEN_SEC): chegara ochiq, odam yuborsa bo'ladi. Matn chegaradagi haqiqiy holatga qarab tanlanadi.
2-qism: chegara yopiladi, jang hisoblanadi va natijasi bazada yashirin turadi (qayta ishga tushsa ham o'zgarmaydi). Boblar shu haqiqiy jangning
borishidan yoziladi, g'olib esa faqat oxirida aytiladi. Hikoyaning o'zi natijaga ta'sir qilmaydi."""
import json
import random
import re

from . import book, db, game, heroes, msg, plots
from .data import *  # noqa: F401,F403

esc, num = game.esc, game.num
# jang boshlanganidan necha soniyada qaysi bob chiqadi
TIMES = tuple(15 + 190 * i for i in range(8)) + (INV_OPEN_SEC - 300,) + tuple(INV_OPEN_SEC + 200 * i for i in range(9))
FALL, RISE = 4, 7                   # «orqadagi soya» (yiqilish) va «yiqilganlar turdi» boblari (0 dan)
CALL, SHUT = 8, 9                   # «oxirgi chaqiriq» va «chegara yopildi»
FOG = 15                            # shu bobdan boshlab tarozi yashirinadi: kim yutayotgani ko'rinmaydi
LEAVE = 14                          # vaqti cheklangan uchlik shu bobning oxirida ketadi, keyingi boblarda ular yo'q
LOUD = (0, SHUT, len(TIMES) - 1)    # hamma bob guruhga chiqadi (kanalga emas), lekin ovoz bilan faqat shular
SEEN = 1 / 3                        # chang qoplaguncha hisoblangan jangning shuncha qismi ko'rinadi: haqiqiy yo'qotish chiqadi, lekin g'olib bilinmaydi
ASIDE = range(FALL, FOG)            # bu boblarda ⚡️ lavhalar bor: haqiqiy to'dalar jangning boshqa joylarida

# Dushman personajlarining o'ziga xos harakatlari: gate — to'siqni buzadi, block — safdoshiga berilgan zarbani to'sadi, hit — orqadan uradi, eye — nigohi.
# Bosqinda nechta personaj bo'lsa ham rollar bo'linadi: sardor (lead), qalqon (wall), soya (back). {f} — personaj nomi
ACTS = {
    "zankuro": ("{f} indamay oldinga yurdi va temir to'siqni <b>bir tepish bilan</b> buzib tashladi. Bo'laklari o'n qadam nariga uchib ketdi.", "{f} ikkita barmog'i bilan zarbani havoda ushlab qoldi.",
                "{f} chayondek bir marta sanchildi: tez, aniq va shafqatsiz.", "{f} juda sovuq nigoh bilan qarab turardi. Unda na g'azab bor edi, na shoshilish."),
    "tatsuomi": ("{f} kulib yubordi, yugurib keldi va yelkasi bilan urilib, temir to'siqni ikkiga bo'lib tashladi.", "{f} zarbalarni ko'kragi bilan qabul qildi va yana kuldi: «Tamommi?»",
                 "{f} akuladek pastdan suzib chiqdi va oyoqlaridan yulib oldi.", "{f} labini yaladi. Unga jang endi yoqa boshlagan edi."),
    "ganzo": ("{f} to'siqni ikki qo'llab quchoqladi va ildizi bilan sug'urib, chetga uloqtirdi.", "{f} qoyadek turib oldi: unga tekkan mushtlarning o'zi og'rib qoldi.",
              "{f} og'ir mushtini tepadan tushirdi, asfalt darz ketdi.", "{f} toshdek jim turardi."),
    "shigure": ("{f} yugurib kelib, to'siqqa ketma-ket o'nlab zarba berdi. O'n birinchisida temir quladi.", "{f} yomg'ir tomchisidek sirg'alib, zarbalarning yo'nalishini burib yubordi.",
                "{f}ning zarbalari jaladek yog'ildi, birortasini ham sanab bo'lmadi.", "{f} soyabonini yopib, boshini yon egdi."),
    "dogen": ("{f} to'xtamasdan yurib kelaverdi. To'siq uning ko'kragiga tegib, karton qutidek ezilib qoldi.", "{f} oldinga o'tib, <b>barcha zarbani o'ziga oldi</b>. Unga bu hujumlar ta'sir qilmagandek edi.",
              "{f} butun gavdasi bilan kelib urildi, xuddi yuk mashinasidek.", "{f} yelkasidagi changni qoqib qo'ydi."),
    "hayate": ("{f} mopedini oxirigacha gazlab, to'siqqa haydadi va so'nggi soniyada sakrab tushdi. Temir quladi.", "{f} shunchalik tez harakat qildiki, zarbalar bo'sh havoga ketdi.",
               "{f} bo'rondek bir aylandi va ko'zdan yo'qoldi. Shamoli keyin yetib keldi.", "{f} oyog'i bilan yerni tepkilab, sabrsiz kutardi."),
    "kirihito": ("{f} to'siqning bitta boltiga yengil urdi. Butun panjara cho'kib, yerga quladi.", "{f} bir qadam ham ortiqcha yurmadi: har bir zarbani kaftining cheti bilan surib yubordi.",
                 "{f}ning zarbasi muzdek sovuq edi: avval jimlik, keyin og'riq.", "{f}ning yuzida hech qanday ifoda yo'q edi."),
    "kurogane": ("{f} mushtini siqdi, atrofidagi havo titradi. Bitta zarba va to'siq yo'q bo'ldi.", "{f}ning po'latdek qo'llari ko'tarildi: mushtlar jaranglab orqaga qaytdi.",
                 "{f} hech kim sezmagan payt orqada paydo bo'ldi va <b>keskin zarba</b> berdi.", "{f}dan og'ir bir bosim taralib turardi, yaqin turganlarning nafasi qisildi."),
    "south": ("{f} negadir kuy xirgoyi qilib keldi va kuyning eng baland joyida to'siqni ikki mushti bilan <b>yerga qoqib</b> yubordi.", "{f} zarbani peshonasi bilan kutib oldi va xirgoyisini to'xtatmadi.",
              "{f}ning mushti tushgan joyda uch kishi birdan yiqildi.", "{f} ko'zini yumib, jang shovqinini musiqadek tinglardi. Uning uchun bu ko'prik sahna edi."),
    "ran": ("{f} tayog'ini yengil aylantirdi, qulfga bitta urdi va to'siq o'zi ochilib ketdi.", "{f} tayog'ini ko'ndalang tutib, zarbani erinib chetga surib yubordi.",
            "{f} orqadan kelib, tayog'ini bir marta siltadi. Buni hech kim kutmagan edi.", "{f} esnab, sochini tuzatdi. Unga hali qiziq emas edi."),
    "rindo": ("{f} to'siq panjarasini qo'li bilan burab, simdek egib tashladi.", "{f} zarba bergan qo'lni havoda ushlab, <b>qisqichdek</b> siqib oldi. Raqibi tiz cho'kdi.",
              "{f} pastdan sirg'alib kirib, oyoqdan ilib oldi va yerga mixladi.", "{f} ko'zoynagini to'g'rilab, kimdan boshlashni tanlardi."),
    "senju": ("{f} yugurib kelib, havoga sakradi va to'siqning ustidan <b>bitta aylanma tepki</b> tushirdi. Temir ikkiga bo'lindi.", "{f} boshini bir qarich egdi, zarba havoga ketdi.",
              "{f} chaqmoqdek chaqnadi: tepki ko'rinmadi, faqat ovozi eshitildi.", "{f} safda eng kichkina ko'rinardi. Lekin yonidagilar undan bir qadam orqada turishgan edi."),
    "wakasa": ("{f} to'siq ustiga shovqinsiz sakrab chiqdi, ichkaridan ilgakni tepdi va temir quladi.", "{f} yarim qadam chetlandi, xolos. Zarbalar yonidan o'tib ketdi.",
               "{f} oq soyadek safning orqasidan o'tdi. Ortida uch kishi yiqilib qoldi.", "{f} uyqusiragandek qarardi, lekin birorta harakat ham uning nigohidan chetda qolmasdi."),
    "benkei": ("{f} yelkasini to'siqqa tiradi va <b>itarib yuraverdi</b>. Temir ustunlar asfaltdan sug'urilib chiqdi.", "{f} qo'llarini yozib, safdoshlari oldiga qizil qoyadek turib oldi. Zarbalar unga urilib sindi.",
               "{f} ikki kishini yoqasidan ko'tarib, bir-biriga urishtirdi.", "{f} mushtlarini bir-biriga urib qo'ydi, ovozi butun ko'prikka eshitildi."),
    "": ("{f} gurzisini ko'tardi va to'siqni uch zarbada yerga quladi.", "{f} gurzisini ko'ndalang tutib, zarbalarni to'sib qoldi.", "{f} gurzisini aylantirib soldi.", "{f}ning niqobi ortida faqat ko'zlari ko'rinardi.")}
WALLS = ("dogen", "ganzo", "kurogane", "rindo", "benkei")

# Bobdagi nomlar: {chief} — safni boshqarayotgan odam, {duo} — birinchi hujumga chiqqan ikki to'da, {h1}/{h2} — ularning personaji (bo'lmasa yigitlari),
# {rest} — qolganlar, {lead}/{wall}/{back} — dushmanning sardori, qalqoni va soyasi.
OPEN = [
    ("Chegarada saf", [
        "Tokiodagi barcha ko'ngilli to'da a'zolari va {chief} o'z odamlari bilan shaharni himoya qilish uchun chegara ko'prigida saf tortishdi. <b>{gangs} ta to'da, {ours} kishi.</b> Hech kim gapirmayapti.\n\n"
        "Uzoqdan motorlar gumburladi. Avval bitta chiroq, keyin yuzta. <b>{city}dan {don} yetib keldi!</b>\n\nTo'siq ortida <b>{foe} kishi</b> bayklaridan tushdi. Motorlar birin-ketin o'chdi va jimlik yanada og'irlashdi.{hire}",
        "Yarim tun. Chegara ko'prigida {chief} safni oxirigacha yurib chiqdi. Kecha bir-biri bilan urishgan to'dalar bugun yelkama-yelka turibdi: <b>{ours} kishi, {gangs} ta to'da.</b>\n\n— Kelishdi, — dedi kimdir.\n\n"
        "Tuman ichidan {city}ning qora bayklari chiqib keldi. <b>{don}</b> to'siqdan o'n qadam narida to'xtadi va dubulg'asini yechdi. Ortida <b>{foe} kishi</b> bir vaqtda bayklaridan tushdi.{hire}"]),
    ("Ikki sardor", [
        "{don} qurolsiz, yolg'iz o'zi to'siqqa keldi. {chief} ham oldinga chiqdi. Oralarida faqat temir panjara.\n\n— Shahringni bilaman, — dedi {don}. — Yigirma yil oldin shu ko'prikdan meni quvib chiqarishgan. O'shanda o'n to'rtda edim, cho'ntagimda bitta non bor edi.\n\n"
        "— Afsus. Lekin bugun ko'prikda turganlar o'shanda tug'ilmagan ham edi.\n— Shuning uchun taklif qilyapman. Kalitlarni ber, hech kim yiqilmaydi.\n\n{chief} ortiga qaradi. {gangs} ta to'da jim turardi. Hech kim bosh chayqamadi, hech kim orqaga yurmadi.\n\n"
        "— Javobni eshitdingmi? — dedi {chief}.\n— Hech kim gapirmadi-ku.\n— <b>Shu-da.</b>",
        "{don} panjara orasidan kichkina quti uzatdi. {chief} ochdi: ichida shaxmat donasi, oq shoh.\n\n— Yotqizib qo'ysang, shu bilan tugaydi, — dedi {don}. — Men so'zimda turaman. Mening shahrimda ham bolalar bor.\n\n"
        "Yonidagi yigitlar nafasini ichiga yutdi. {chief} donani kaftida aylantirdi, keyin panjara ustiga <b>tik qilib</b> qo'ydi.\n\n— Mening yurishim shu.\n\n{don} birinchi marta jilmaydi. Lekin ko'zi jilmaymadi.\n\n— Afsus. Sen menga yoqqan eding.",
        "Panjaraning narigi tomonida {don} gugurt chaqdi. Shu'lada yuzidagi eski chandiq ko'rindi.\n\n— Buni Tokioda olganman, — dedi u {chief}ga. — O'shanda to'rt kishi edik. Ko'prikdan ikkitamiz qaytdik.\n\n— Demak, qasosga kelibsan.\n— Yo'q. <b>O'rgangani keldim</b>: shahar qanday egallanadi, menga shu yerda ko'rsatishgan.\n\n"
        "Gugurt o'chdi. Qorong'ida faqat {don}ning ovozi qoldi:\n\n— O'n daqiqa. Keyin bu ko'prik meniki."]),
    ("To'siq quladi", [
        "{don} qo'lini ko'tardi va bitta so'z aytdi:\n\n— Boshla.\n\n{gate}\n\nVa buyruq bilan dushman odamlari qonga tashna yirtqichdek chegaradan yugurib o'ta boshladi. Oldinda <b>{mass}lar</b>!\n\n"
        "— Tokio-o-o! — hayqirdi {chief}.\n\nBiznikilar himoya uchun jangga kirishdi. Ikki to'lqin ko'prikning qoq o'rtasida to'qnashdi.",
        "— Oxirgi marta aytaman, yo'lni oching, — dedi {don}.\n\nJavob o'rniga {chief} yengini shimardi. {don} yelkasini qisdi va boshi bilan ishora qildi.\n\n{gate}\n\n"
        "Bir soniya jimlik. Keyin {foe} kishi baravar hayqirib, ochilgan yo'ldan oqib kirdi. Tokio safi ularni ko'krak bilan kutib oldi.",
        "{don} qalin konvertni {lead}ga uzatdi. U konvertni sanamadi ham, cho'ntagiga soldi.\n\n— To'siqdan boshla, — dedi {don}.\n\n{gate}\n\n— Bu bepul edi, — dedi {lead}. — Qolgani pullik.\n\n"
        "Ochilgan yo'ldan <b>{mass}lar</b> yirtqichdek oqib kirdi. {chief} qo'lini tushirdi va Tokio safi ularga qarshi otildi!"]),
    ("Birinchi hujum", [
        "{duo} hujumga o'tishdi! Ular oldidagilarni yiqitib, to'g'ri {lead} tomon yorib borishdi va ikki tomondan zarba berishdi.\n\nLekin {lead} qilt etmadi. O'rnidan jilmadi ham.\n\n{block}\n\nBiznikilar hayron bo'lib, biroz ortga tisarilishdi.\n\n— Bu... odammi o'zi? — dedi kimdir pichirlab.",
        "— Boshini uramiz, qolgani o'zi qochadi! — {duo} safdan otilib chiqdi.\n\nNishon {lead} edi. Ikki zarba bir vaqtda uchdi. {lead} esa hatto qo'lini cho'ntagidan chiqarmadi.\n\n{block}\n\nZarba ovozi tindi. Tokio safi bir qadam ortga tisarildi: hech narsa o'zgarmagan edi.",
        "{h1} yugurib kelib, bayk ustidan sakradi. {h2} pastdan kirdi. Bunday hujumdan hali hech kim qochib qutulmagan.\n\n{lead} qochmadi ham. U esnadi.\n\n{block}\n\n— Ikkita, — sanadi {lead}. — Yana kim bor?"]),
    ("Orqadagi soya", [
        "Shu zahoti ularning ortida soya ko'rindi.\n\n— Orqangda! — baqirdi {chief}. Kech bo'lgan edi.\n\n{hit}\n\n{duo} yerga yiqilishdi. Ko'prik ustida bir lahza jimlik tushdi.\n\n{eye}\n\n— Tokioning eng zo'rlari shularmidi? — so'radi {don} orqadan.",
        "Hamma oldinga qarab turgandi. Hech kim orqaga qaramadi. Xato ham shunda edi.\n\n{hit}\n\nAvval {h1}, keyin {h2} asfaltga quladi. Dushman safidan qiyqiriq ko'tarildi.\n\n{eye}\n\n{chief} mushtini siqdi. Tirnog'i kaftiga botib ketganini o'zi ham sezmadi.",
        "— Juda sekin, — degan ovoz eshitildi. Oldindan emas. <b>Orqadan.</b>\n\n{hit}\n\n{h1} uchib borib, yotgan baykka urildi. {h2} uni ushlab qolmoqchi edi, o'zi ham yiqildi.\n\n{eye}\n\nYosh yigitlardan biri orqaga qadam tashladi. {chief} uning yelkasidan ushladi:\n\n— Qo'rqish mumkin. Qochish mumkin emas."]),
    ("Hamma oldinga!", [
        "— Hech kim yolg'iz urishmaydi! Hammamiz! — {chief} buyruq berdi va hamma oldinga otildi. {rest} dushman safiga urildi.\n\nBittasini yiqitsang, o'rniga ikkitasi keladi. Dushman ham xuddi shuni aytyapti.\n\n— Bularning oxiri bormi? — dedi ikki tomondan bir vaqtda ikki kishi.",
        "{chief} buyruq berdi va hamma oldinga otildi! {rest} dushman bilan jangni shiddat bilan olib boryapti. Zanjir, kaltak, musht — hammasi aralashib ketdi.\n\nBir qadam bizniki, bir qadam ularniki. {don}ning yuzidan tabassum yo'qoldi.\n\n<b>Tarozi qaysi tomonga og'ishini hech kim bilmaydi.</b>",
        "{chief} buyruq berdi va hamma oldinga otildi! {rest} dushman safiga yorib kirdi.\n\nQayerda {lead} paydo bo'lsa, o'sha yerda saf ochilib qoladi. U ketishi bilan Tokio yigitlari yana yopib oladi.\n\nKo'prik tebranyapti. Kim uni birinchi bo'lib tashlab ketadi?",
        "— Tokio, olg'a!!! — {chief} buyruq berdi va hamma oldinga otildi. {rest} dushman safiga urildi va ikki saf bitta bo'lib ketdi.\n\n{don} esa hamon xotirjam. U {lead}ga qaradi va sekin bosh irg'adi:\n\n— Endi jiddiy bo'laqol."]),
    ("Ko'prik ostidagi yo'l", [
        "Hamma tepaga qarab turgan payt pastda, suv bo'yida bitta chiroq lipilladi.\n\nTokioliklar bilmagan narsa: {don} odamlarining bir qismini yarim soat oldin <b>eski kanalizatsiya yo'liga</b> tushirgan edi. Ular ko'prik ostidan o'tib, Tokio safining orqasidan chiqishi kerak.\n\n"
        "Yo'lakning oxirida eshik ochildi. Va u yerda... odam bor edi.\n\n— Biz ham shu yerdan maktabdan qochardik, — dedi {squad} yigitlaridan biri va kaltagini yelkasiga qo'ydi. — Tor joy. Bittadan kelasizlarmi yoki navbat olasizlarmi?\n\n"
        "Tepada buni hech kim bilmadi. Faqat {don}ning radiosi jim bo'lib qoldi.",
        "{don} soatiga qaradi. Hozir Tokio safining orqasida qiy-chuv boshlanishi kerak edi. Lekin jimlik.\n\n— Ikkinchi guruh, qayerdasizlar?\n\nRadio xirilladi. Javob bergan ovoz notanish edi:\n\n— Ikkinchi guruhing uxlab qoldi. Bu <b>{squad}</b>. Ko'prik ostida turibmiz, zax ekan, lekin zerikarli emas.\n\n"
        "{don} radioni sekin tushirdi.\n\n— Kim u? — so'radi {back}.\n— Bilmayman, — dedi {don}. — <b>Mana shu yomon.</b>",
        "Suv qorong'i edi. O'nta qayiq motorini o'chirib, ko'prik ustunlariga yaqinlashdi. Birinchi arqon tepaga uchdi.\n\nTepadan kimdir engashib qaradi:\n\n— Yordam beraylikmi?\n\nBu <b>{squad}</b> yigitlari edi. Arqon kesildi. Keyin ikkinchisi. Keyin suvga yiqilgan odamlarning shovqini butun daryoga tarqaldi.\n\n— Oltitasi suzib ketdi! — xabar keldi {chief}ga.\n— Sovuq suvdami?\n— Qirg'oq yaqin, yetib olishadi. Lekin bugun qaytib kelishmaydi."]),
    ("Yiqilganlar turdi", [
        "Yerda yotgan {h1} ko'zini ochdi. Quloqlari shang'illayapti, og'zida qon ta'mi.\n\n— Yotaver, — dedi dushmandan biri. — Bugunga yetadi.\n\nU tirsagiga tayandi. Keyin tizzasiga. Keyin <b>turdi</b>.\n\n— Bizda... yiqilgan odam sanalmaydi. Turmagani sanaladi.\n\n"
        "Yonida {h2} ham qaddini rostladi. Ikkalasi birga zarba berishdi va {wall} birinchi marta <b>bir qadam orqaga</b> surildi. Butun Tokio safi hayqirib yubordi!",
        "— {h1} tik turibdi! — bu qichqiriq safning boshidan oxirigacha yetib bordi.\n\nQoni oqyapti, qo'li titrayapti, lekin ko'zi {back}dan uzilmayapti.\n\n— Orqadan urish oson. Endi oldimdan urib ko'r.\n\nYonida {h2} jilmaydi. {back} esa birinchi marta himoyaga o'tishga majbur bo'ldi.",
        "Yomg'ir tomchisi {h1}ning yuziga tushdi. U ko'zini ochdi va birinchi ko'rgani {chief}ning uzatilgan qo'li bo'ldi.\n\n— Dam olib bo'ldingmi?\n— Besh daqiqa yana, — dedi {h1} va o'sha qo'lni ushlab <b>turdi</b>.\n\n{h2} qon tupurib, kulib yubordi. {lead} ularga birinchi marta qiziqib qaradi:\n\n— Turishdimi? G'alati shahar."]),
    ("Oxirgi chaqiriq", [
        "{don} radioga bir og'iz gapirdi: «Ko'prikni yopinglar». Uning yuk mashinalari yo'lni to'sish uchun yurdi.\n\n— Kim kelsa, hozir kelsin! — baqirdi {chief} shahar tomonga.\n\n"
        "⏳ <b>{left}dan keyin chegara yopiladi!</b> Shundan keyin yordam yuborib bo'lmaydi: qolganini chegaradagilar hal qiladi.",
        "{don} qo'lidagi radioga bir og'iz gapirdi: «Ko'prikni yopinglar». Uning yuk mashinalari yo'lni to'sish uchun yurdi.\n\n⏳ <b>{left}dan keyin chegaraga kirib bo'lmaydi!</b> Uyda o'tirgan har bir yigit hozir kerak."]),
]
LATE = [        # chegara bo'sh edi, yordam endi yetib keldi
    "{don} shahar tomon yo'l olmoqchi edi, orqasidan motorlar gumburladi.\n\n— Shoshilma!\n\nTuman ichidan <b>{g1}</b> yigitlari chiqib keldi. Oldinda {chief}. <b>{ours} kishi</b> ko'prikni ko'ndalang to'sib, saf tortdi.\n\n"
    "{don} orqasiga o'girildi va jilmaydi:\n\n— Demak, Tokioda odam qolgan ekan. {lead}, ularni kutib ol."]
PAUSE = [
    "Bir lahza jimlik tushdi. Ikki tomon ham nafas rostlayapti. Kimdir labidagi qonni artdi, kimdir do'stini suyab turg'izdi.\n\n{h1} va {lead} bir-biriga tikilib turibdi. Oralarida atigi besh qadam.\n\n— Shuncha yo'ldan bekorga kelibsan, — dedi {h1}.\n\nKulgi butun Tokio safiga yoyildi."]
SEALED = [
    ("Chegara yopildi", [
        "Oxirgi mashina yo'lni to'sdi. Endi hech kim kelmaydi.\n\nBir tomonda {city}ning <b>{foe} kishisi</b>, ikkinchi tomonda <b>{ours} kishi</b>.\n\n— Qo'rqyapsanmi? — so'radi {chief} yonidagi yosh yigitdan.\n— Ha.\n— Men ham. Ketdik.",
        "Yo'llar yopildi. Ko'prikda faqat ular qoldi: Tokioning <b>{ours} kishisi</b> va {city}ning <b>{foe} kishisi</b>.\n\n{don} paltosini yelkasidan tushirdi:\n\n— Yordam tugadi, bahona ham tugadi.\n\n{chief} bo'ynini qirsillatdi:\n\n— Nihoyat bir gapda kelishdik.",
        "Yo'llar yopildi, lekin qopqonga kim tushgani noma'lum. Tokio tomonda <b>{ours} kishi</b>, {gangs} ta to'da!\n\n{don} safni ko'zdan kechirdi.\n\n— Qo'rqdingmi? — so'radi {chief}.\n— Yo'q, — dedi {don}. — Son — bu faqat son. {lead}, ko'rsat ularga."]),
    ("Skillar yondi", [
        "Ko'prik ustida havo qizidi. Asfaltdagi mayda toshlar titray boshladi. {lead} ko'zini yumdi, chuqur nafas oldi va <b>ochdi</b>.\n\n{skills}\n\nEndi bu oddiy mushtlashuv emas.\n\n{state}",
        "— O'yin tugadi, — dedi {don}.\n\nBir soniya hamma narsa jim bo'ldi, keyin portladi:\n\n{skills}\n\nYaqin turganlar zarb to'lqinidan yiqilib tushdi.\n\n{state}"]),
    ("Soyaga qarshi", [
        "{h1} bu safar ko'zini yumdi va quloq soldi. Qadam tovushi. O'ngda!\n\nU keskin o'girildi va {back}ning zarbasini <b>bilagi bilan to'sdi</b>.\n\n— Bir marta orqadan urding. Ikkinchisi bo'lmaydi.\n\nIkkalasi zarba ketidan zarba almashdi, atrofdagilar ularga yo'l bo'shatdi.\n\n{swing}\n\n{state}",
        "{back} yana ko'zdan yo'qoldi. Lekin endi {h1} va {h2} orqama-orqa turib olishdi.\n\n— Sen chapni, men o'ngni.\n\nSoya chiqdi va birinchi marta ikki tomondan kutib olindi. Mushtlar to'qnashganda ko'prik panjarasi jarangladi.\n\n{swing}\n\n{state}"]),
    ("Chiroqlar o'chdi", [
        "{don} ikki barmog'ini ko'tardi. Shu ishorani kutib turgan odam kabelni uzdi va ko'prik <b>butunlay qorong'ilikka</b> cho'mdi.\n\nQorong'ida kim do'st, kim dushman? Bir necha soniya hamma tavakkal urdi.\n\nShunda ortda bitta motor o't oldi. Keyin yana biri. {squad} yigitlari bayklarini qator qilib, faralarni ko'prikka qaratdi.\n\n"
        "— Hammangizni ko'rib turibmiz! — baqirishdi ular.\n\nOppoq nur ichida {lead} turardi. U qo'li bilan ko'zini to'sdi.\n\n{swing}\n\n{state}",
        "Avval bitta chiroq o'chdi, keyin hammasi. Ko'prik ustunidagi transformator uchqun sochib, jim bo'ldi.\n\n{don}ning odamlari bunga tayyor edi: bilagiga oq mato bog'lab olishgan. Tokioliklar esa hech narsa ko'rmayapti.\n\n— Oq matoga uringlar! — baqirdi {squad} safidan kimdir. — Belgi — oq mato!\n\n"
        "Bir zumda hiyla o'ziga qarshi ishladi. Qorong'ida oq belgilar birin-ketin yerga tushdi.\n\nChiroq qayta yonganda {back} o'z bilagidagi matoni yechib tashlayotgan edi.\n\n{swing}\n\n{state}"]),
    ("Devorni yorish", [
        "{wall} o'rtada turib olgan, undan hech kim o'ta olmayapti.\n\n— Bittalab emas! — baqirdi {chief}. — Hammamiz bitta nuqtaga!\n\nBirinchi zarbani {h2} berdi. Keyin {h1}. Keyin yana o'nlab yigit o'sha joyga urdi. {wall}ning tishlari orasidan birinchi marta xirillash eshitildi.\n\n{swing}\n\n{state}",
        "{rest} {wall}ni o'rab oldi. U bittasini uloqtirsa, ikkinchisi osilib olyapti.\n\nBir yigit uchinchi marta yiqildi va uchinchi marta turdi.\n\n— Nega yiqilib qolmaysan?! — baqirdi {wall}.\n— Orqamda uyim bor.\n\n{swing}\n\n{state}"]),
    ("Qirq qadam", [
        "{lead} ko'prikning o'rtasidan Tokio tomonga yurdi. Oradagi masofa — qirq qadam.\n\nBirinchi o'n qadamda uni sakkiz kishi to'xtatmoqchi bo'ldi. Sakkizi ham yerda. Yigirmanchi qadamda {squad} yigitlari zanjir bo'lib yo'lni to'sdi. Zanjir uzildi, lekin ular uning oyog'iga yopishib oldi.\n\n"
        "O'ttizinchi qadam. {lead}ning nafasi birinchi marta tezlashdi.\n\n— Nega qochmayapsizlar? — so'radi u.\n— Orqada shahar bor, — dedi yerda yotgan yigit. — Oldinda esa faqat sen.\n\n{lead} o'ttiz birinchi qadamni <b>qo'ymadi</b>. To'xtab, o'ylanib qoldi.\n\n{state}",
        "— Menga bitta odam kerak, — dedi {lead}. — Eng kuchlingiz.\n\nTokio safidan bir kishi chiqdi. Keyin ikkinchisi. Keyin butun {squad}. Keyin yana, yana.\n\n— Bitta dedim.\n— Bizda «eng kuchli» yo'q, — dedi {h1} qonini artib. — Bizda faqat <b>«birga»</b> bor.\n\n"
        "{lead} bir lahza jim turdi, keyin yengini shimardi. Keyingi daqiqada o'n ikki kishi yiqildi. O'n uchinchisi uning yengidan ushlab oldi va qo'yib yubormadi.\n\n{state}"]),
    ("Donga qarshi Tokio", [
        "Nihoyat {don}ning o'zi maydonga chiqdi va to'g'ri {chief}ga qarab keldi. Ularning mushtlari havoda to'qnashdi.\n\n— Buni menga qoldir, — dedi {h1} va {lead}ning yo'lini to'sdi.\n\n{lead} birinchi marta qo'lini cho'ntagidan chiqardi. <b>Faqat bittasini.</b>\n\n— Isming nima?\n— Yengsang, aytaman.\n— Demak, bilmas ekanman, — dedi {lead} va {h1}ni o'n qadam nariga uchirib yubordi.\n\n{state}",
        "{chief} qonini artib, {don}ga ishora qildi: «Kel». Atrofdagilar doira bo'ldi. Birinchi zarba. Ikkinchisi. Ikkalasi ham yiqilmadi.\n\nDoiraning narigi chetida o'nlab yigit birdaniga {lead}ga osildi: oyog'idan, qo'lidan, bo'ynidan. U bir silkindi va hammasi har tomonga sochilib ketdi.\n\n— Yana kelinglar, — dedi u. — Vaqtim bor hali.\n\n{state}"]),
    ("Ko'prik titradi", [
        "Avval ovoz keldi: chuqur, temir ovoz. Keyin oyoq ostida asfalt yorildi.\n\n— Ko'prik ko'tarolmayapti! — baqirdi kimdir.\n\nYoriq ikki safning qoq o'rtasidan o'tdi. {city}lik bir yigit chetida osilib qoldi, barmoqlari sirg'alyapti. {h1} o'ylab ham o'tirmadi: yugurib borib, uning bilagidan ushladi va tortib oldi.\n\n"
        "— Nega? — so'radi dushman yigiti hansirab.\n— Biz shaharni himoya qilyapmiz. Odam o'ldirgani kelmaganmiz. Tur, jang tugamadi.\n\n{don} buni ko'rdi va negadir ko'zini olib qochdi.\n\n{state}",
        "{lead}ning zarbasi mo'ljaldan o'tib, ko'prikning temir ustuniga tegdi. Ustun <b>egildi</b>.\n\nButun ko'prik ingradi. Bayklar birin-ketin chetga sirg'aldi, uchtasi panjarani yorib, suvga qulab tushdi.\n\nBir soniya hamma qotib qoldi: ikki shahar yigitlari bir-birini ushlab turardi, yiqilmaslik uchun.\n\n"
        "— Qo'yib yuboraymi? — so'radi {h2} qarshisidagi dushmandan.\n— Sen avval.\n\nIkkalasi ham kulib yubordi. Keyin yana urishib ketishdi.\n\n{state}"]),
    ("So'nggi zarba", [
        "Chang ichida kimdir qichqirdi:\n\n— Yutdik! <b>YUTDIK!</b>\n\nErta edi.\n\nChang yorildi va undan {lead} chiqib keldi. Bitta zarba: uch kishi yerda. Aylanma tepki: yana beshtasi havoda. Bir yigit panjaraga, boshqasi bayk ustiga uchib tushdi. Hammasi <b>uch soniyada</b>.\n\n— Kim yutdi, dedingiz? — so'radi u.\n\n{h1} o'rnidan turmoqchi bo'ldi. {chief} mushtini qayta siqdi. {lead} oldinga qadam tashladi...\n\n<b>Buni kim to'xtatadi?</b>",
        "Bir lahza hammayoq jim bo'ldi. Tokio yigitlari bir-biriga qaradi: tugadimi?\n\nYo'q. {lead} paltosini yechib, chetga qo'ydi. Butun jang davomida birinchi marta.\n\n— Endi isindim, — dedi u.\n\nKeyingi soniyalarni hech kim aniq eslay olmaydi. Faqat ovozlar: zarba, shamol, yiqilayotgan gavdalar. O'nlab yigit bir vaqtda yerdan uzildi.\n\n{chief} oyoqda. {don} ham qayerdadir chang ichida. Tong otishiga bir necha soniya qoldi.\n\n<b>Ko'prikda kim qoladi?</b>",
        "Endi hech kim buyruq bermayapti. Buyruqni eshitadigan odam ham qolmadi.\n\n{h1} va {lead} bir-biriga qarab yurdi. O'n qadam. Besh. Uch.\n\n— Yakunlaymizmi? — so'radi {lead}.\n— Boshlagan sensan, — dedi {h1}.\n\nOrqada {chief} va {don} ham bir vaqtda qo'l ko'tardi. To'rt musht. Bitta lahza. Ko'prikdagi hamma nafas olishni unutdi.\n\n<b>Birinchi kim yiqiladi?</b>",
        "Yomg'ir kuchaydi. Qon, moy va suv aralashib, ko'prikdan daryoga oqyapti.\n\n— Oxirgi hujum! — ikki tomondan bir vaqtda kelgan qichqiriq edi. {chief}niki va {don}niki.\n\nIkki saf qolgan butun kuchi bilan bir-biriga otildi. O'rtada {lead} turardi va u ham birinchi marta <b>yugurdi</b>.\n\nTo'qnashuv ovozini shaharning narigi chetida ham eshitishdi. Keyin jimlik.\n\n<b>Kim nafas olyapti?</b>",
        "Ko'prikdagi soat to'xtab qoldi: strelkaga kimningdir kaltagi tegib ketgan edi.\n\n{h2} yiqildi va turdi. {wall} yiqildi va turdi. {lead} mushtini ko'tardi, {chief} esa uning oldiga chiqib, qo'lini ikki yonga yozdi:\n\n— Shahar mening orqamda. Marhamat, <b>o'tib ko'r</b>.\n\nChang ularni yutib yubordi. Ichkaridan faqat bitta, juda qattiq zarba ovozi keldi.\n\n<b>Kimning zarbasi edi bu?</b>"]),
]
# ⚡️ Jangning boshqa joylaridan lavhalar: {g} — chegarada turgan haqiqiy to'da, {k} — uning odamlari soni
FLASH = [
    "<b>{g}</b> ({k} kishi) chap qanotni yopdi: u yerdan hali hech kim o'tmadi.", "<b>{g}</b> sardori yiqilgan yigitini yelkasiga olib, safga qaytardi.",
    "<b>{g}</b> yigitlari singan panjarani qalqon qilib oldinga yuryapti.", "<b>{g}</b> ({k} kishi) dushman bayklarining kalitini daryoga uloqtirdi.",
    "— Biz hali shu yerdamiz! — <b>{g}</b> safidan kelgan qichqiriqni butun ko'prik eshitdi.", "<b>{g}</b> dushmanning chirog'ini urib sindirdi, o'ng tomon qorong'i bo'lib qoldi.",
    "<b>{g}</b>dan {k} kishi elkama-elka turibdi. Birortasi ham gapirmayapti, hammasi oldinga qarayapti.", "<b>{g}</b> yarador do'stlarini orqaga olib chiqdi va o'zlari yana qaytib keldi.",
    "<b>{g}</b> yigiti ikki kaltakni bilagi bilan to'sdi. Yengi yirtildi, o'zi tik turibdi.", "<b>{g}</b> dushman bayrog'ini tushirib, oyoq ostiga tashladi.",
    "<b>{g}</b> ({k} kishi) orqadan aylanib o'tib, dushman safiga kutilmagan joydan urildi.", "Bir yigit ko'zoynagini izlayapti. <b>{g}</b>dan kimdir topib berdi: «Ma, do'stim, endi mo'ljalga ol».",
    "<b>{g}</b> o'z joyidan bir qarich ham siljimadi. Oldida yiqilganlar uyumi ortib boryapti.", "<b>{g}</b> bilan <b>{g2}</b> kecha bir ko'cha uchun urishgan edi. Bugun orqama-orqa turibdi.",
    "<b>{g}</b> ({k} kishi) qo'shiq aytib yubordi. Dushman hayron: jangda kim qo'shiq aytadi?", "<b>{g}</b>ning eng yosh yigiti o'zidan ikki barobar katta raqibni yiqitdi va o'zi ham ishonmadi.",
    "<b>{g}</b> bo'shliqni ko'rib qoldi va <b>{g2}</b> yigitlari bilan birga uni yopdi.", "Radio xirilladi: «Bu <b>{g}</b>. Joyimizdamiz. Bizdan xavotir olmanglar».",
    "<b>{g}</b> yigitlari ko'prik chetida osilib qolgan ikki do'stini tortib oldi.", "<b>{g}</b> sardori kurtkasini yechib, titrayotgan yigitiga yopdi va jangga qaytdi.",
    "<b>{g}</b> oldinga chiqdi, <b>{g2}</b> uning o'rnini to'ldirdi: saf tirik devordek harakatlanyapti.", "Dushman <b>{g}</b>ni o'rab oldi. Bir daqiqadan keyin o'rab olganlar yerda yotardi."]
EPILOG = {
    "beat": ["Yangilik tongdan oldin tarqaldi: <b>{lead} yengildi</b>. Uni yollagan Donlar telefonga yopishib oldi.\n\nTog' yo'lidagi kichik choyxonada {lead} boshi bintlangan holda choy ichyapti.\n\n— Endi nima qilamiz? — so'radi {wall}.\n— Mashq, — dedi u.\n— Pulga ishlash-chi?\n\n{lead} derazadan Tokio tomonga qaradi va birinchi marta chin dildan kuldi:\n\n"
             "— Bundan keyin u yerga borsam, <b>tekinga boraman</b>.",
             "{pair} kasalxona tomida yonma-yon yotibdi. Ikkalasining ham sog' joyi yo'q.\n\n— Yengdikmi o'zi?\n— Yengdik shekilli.\n— Unda nega hammayog'im og'riyapti?\n\nPastda butun Tokio ularning ismini aytib hayqiryapti. <b>{dead} kishining</b> ismi ham o'sha ovozlar ichida.\n\n— Ular uchun ham yengdik, — dedi biri va ko'zini yumdi."],
    "hold": ["{lead} yo'lda baykini to'xtatdi va qo'lini ochib-yopdi. Barmoqlari hali ham titrayapti.\n\n— Og'riyaptimi? — so'radi {back}.\n— Yo'q, — dedi u. — <b>Xursandman.</b>\n\nTokioda esa {pair} bintlanib, bir narsa ustida bahslashyapti: keyingi safar kim birinchi uradi. Jang durang bo'ldi. Hisob hali ochiq.",
             "Ko'prikdagi temir ustunda uchta musht izi qoldi. Shahar hokimligi ustunni almashtirmoqchi bo'ldi, lekin ishchilar ertalab uning atrofida turgan {gangs} ta to'dani ko'rib, asbobini yig'ishtirdi.\n\n— Bu qolsin, — dedi {chief}. — Keyingi safar yoniga <b>to'rtinchisini</b> qo'shamiz."],
    "win": ["Quyosh ko'tarildi. Ko'prik ustida singan kaltaklar, bitta poyabzal va hech kimga kerak bo'lmagan bayroq yotibdi.\n\n<b>{gangs} ta to'da</b> panjaraga suyanib, jim o'tiribdi. Kecha ular dushman edi, ertaga yana ko'cha talashadi. Bugun esa bitta idishdan navbat bilan suv ichishyapti.\n\n"
            "{chief} yiqilganlarning ismini birma-bir o'qidi. Ro'yxat uzun edi: <b>{dead} kishi</b>. Hech kim o'rnidan turmadi, toki oxirgi ism aytilmaguncha.\n\nKo'prikning narigi tomonida {don}ning yuk mashinasi uzoqlashyapti. Oynasidan bir qo'l chiqdi va panjara ustiga nimadir qoldirdi.\n\nBu shaxmat donasi edi. <b>Qora shoh, yotqizib qo'yilgan.</b>\n\n"
            "Shu kechasi boshqa shaharda telefon jiringladi:\n\n— {don} yutqazibdi.\n— Bilaman, — dedi notanish ovoz. — Endi navbat <b>meniki</b>.",
            "— Qaytinglar uyga, — dedi {chief}. — Onalaringiz xavotir olgandir.\n\nHech kim qimirlamadi. Keyin kimdir kulib yubordi, keyin butun ko'prik.\n\n<b>{gangs} ta to'da, {ours} kishi</b> chiqqan edi. <b>{dead} kishi</b> qaytmaydi. Ularning kurtkalari panjaraga qator qilib ilindi, shamol ularni hilpiratib turibdi.\n\n"
            "Bir bola ko'prikka gul olib keldi va so'radi:\n\n— Ular qahramonmi?\n— Yo'q, — dedi {solo} sardori. — Ular bizning <b>do'stlarimiz</b>.\n\nQuyosh Tokio ustiga chiqdi. Uzoqda, tog' ortida esa yana motorlar gumburladi. Hozircha juda uzoqda.",
            "Ko'prik yonidagi kichkina sho'rvaxona ertalab soat beshda ochildi. Egasi bitta qog'oz yopishtirdi: «Bugun hammaga tekin».\n\nBir soatda {gangs} ta to'daning yigitlari navbatga turdi. Kechagi raqiblar yonma-yon o'tirib, qo'li titragancha sho'rva ichyapti.\n\n<b>{dead} ta kosa</b> esa to'ldirilib, tokchaga qator qilib qo'yildi. Ularga hech kim tegmadi.\n\n— Sovib qoladi-ku, — dedi yosh yigit.\n— Mayli, — dedi qariya. — Kelishsa, isitib beraman.",
            "Yangiliklar «ko'prikda baxtsiz hodisa» deb xabar berdi. Hech kim ishonmadi, hech kim gapirmadi ham.\n\nMaktabda o'qituvchi sinfga qaradi: yarmining yuzi ko'kargan.\n\n— Nima bo'ldi?\n— Zinadan yiqildik, — dedi {solo}lik bola.\n— Hammangizmi?\n— <b>Zina katta edi.</b>\n\nO'qituvchi uzoq jim turdi. Keyin doskani artdi va sekin dedi: «Bugun uyga vazifa yo'q».",
            "{don} o'z shahriga yetib bordi. Darvozada uni kutib turganlar yo'l bo'shatdi, lekin hech kim bosh egmadi.\n\n— Tokio qanaqa ekan? — so'radi jiyani.\n\nU uzoq o'yladi.\n\n— O'sha yerda bir-birini yomon ko'radigan {gangs} ta to'da bor, — dedi u. — Ularning birortasiga teg. Shunda ko'rasan: <b>ular bitta</b>.\n\nKo'chaning narigi betida qora mashina to'xtadi. Oynasi bir qarich tushdi va ichkaridan kimdir hammasini yozib oldi.",
            "{solo} yigitlari ko'prik ustuniga pichoq bilan nimadir o'yib yozishdi. Yaqinroq borsangiz, o'qisa bo'ladi: bu ismlar. <b>{dead} ta.</b>\n\nEng pastida joy qoldirilgan.\n\n— Bu nimaga? — so'radi {chief}.\n— Keyingi safar uchun.\n\n{chief} pichoqni oldi va o'sha bo'sh joyga yozdi: «<b>Boshqa hech kim</b>».",
            "Kechqurun {chief} ko'prikka yolg'iz qaytdi. Panjarada bir juft qo'lqop ilinib turardi, ichida qog'oz:\n\n«Shahringni olmadim. Lekin senga bir narsani aytib qo'yay: meni bu yerga <b>yuborishgan</b> edi. Kimligini bilsang, uxlay olmay qolasan. {don}».\n\n{chief} qog'ozni taxladi va uzoqdagi tog'larga qaradi.\n\nO'sha tomonda bitta chiroq uch marta yondi va o'chdi."],
    "lose": ["Tong otdi, lekin Tokio uyg'onmadi. Ko'chalarda begona bayklar aylanib yuribdi.\n\n<b>{dead} kishi</b> ko'prikda qoldi. Tirik qolganlar bittalab, qorong'i ko'chalardan uyiga qaytdi.\n\n{solo}ning eshigi taqilladi. Ostonada {chief} turardi, qo'li bog'langan.\n\n"
             "— Tugadi-ku, — dedi ichkaridan ovoz.\n— Yo'q, — dedi {chief}. — Ko'prikda yiqilganmiz. Shaharda hali urishmadik.\n\nU stolga xarita yoydi. Unda bitta joy qizil bilan o'ralgan edi: <b>Shibuya</b>.",
            "Ertalab shahar odatdagidek uyg'ondi: non hidi, avtobuslar, maktab qo'ng'irog'i. Faqat devorlardagi belgilar boshqa edi.\n\n{solo} yigiti bo'yoq bankasini olib, begona belgi oldida to'xtadi. Atrofga qaradi. Va ustiga bitta chiziq tortdi.\n\nPeshingacha shaharda <b>yuzta shunday chiziq</b> paydo bo'ldi. Hech kim buyruq bermagan edi.",
            "Yarim kechasi kasalxona yo'lagida {chief} yarador yigitlarni birma-bir aylanib chiqdi. <b>{dead} ta karavot</b> esa bo'sh qoldi.\n\n— Kechir, — dedi u oxirgi karavot oldida.\n\nBintlangan yigit bir ko'zini ochdi:\n\n— Nega kechirim so'raysan? Yaxshisi, kaltak olib kel.",
            "{don} eng baland binoning tomidan shaharga qaradi.\n\n— Bo'ldi, tinch, — dedi yordamchisi.\n— Quloq sol, — dedi {don}.\n\nPastda, qorong'i ko'chalarda bitta motor o't oldi. Keyin ikkinchisi, boshqa mahallada. Keyin uchinchisi.\n\n— Bu tinchlik emas, — dedi {don} sekin. — Bu <b>sanoq</b>.",
            "Bekatda ikki yigit o'tiribdi. Biri {solo}dan, ikkinchisi kechagina uning dushmani edi.\n\n— Ko'cha senda qolsin, — dedi birinchisi. — Men kechdim.\n— Menga ham kerak emas. Shahar yo'q-ku, ko'chani nima qilaman?\n\nIkkalasi jim qoldi. Keyin biri qo'lini uzatdi:\n\n— Avval <b>shaharni</b> qaytarib olamiz. Keyin yana urishamiz.\n— Kelishdik."],
    "none": ["Ertalab ko'prikda bitta stul qoldi. {don} o'tirgan stul.\n\nO'tib ketayotgan yigitlar unga qaramaslikka harakat qilishdi. Faqat bittasi to'xtadi, stulni ko'tardi va daryoga uloqtirdi:\n\n— Keyingi safar <b>o'zimiz kutib olamiz</b>.",
            "Kechqurun shaharning hamma telefonlariga bitta rasm keldi: bo'sh ko'prik, o'rtasida bayroq. Begona bayroq.\n\nTagida bitta savol yozilgan edi: «<b>Siz qayerda edingiz?</b>»\n\nRasmni kim yuborgani noma'lum. Lekin o'sha kecha ko'p uylarda chiroq o'chmadi.",
            "Soqchi minorasidagi chol ertalab kalitlarni topshirdi.\n\n— Qirq yil shu ko'prikni qo'riqladim, — dedi u. — Kecha birinchi marta undan uyaldim.\n\nDarvoza oldida uni bir guruh yigit to'xtatdi:\n\n— Amaki, kalitni bizga bering. Endi <b>o'zimiz turamiz</b>."]}
PAIR = [        # 12 va 13-bob: sardorga qarshi juftlik chiqqan (kim ustunligi oxirgacha aytilmaydi)
    ("Yengilmasga qarshi ikki kishi", [
        "{lead} navbatdagi yigitni uchirib yubordi va birdan <b>to'xtadi</b>.\n\nQarshisida ikki kishi turardi: {pair}. Ular bir-biriga qaramadi ham, faqat bosh irg'ashdi.\n\n— Ikkitami? — {lead} jang boshlanganidan beri birinchi marta jilmaydi. — Nihoyat.\n\nUch musht bir nuqtada to'qnashdi. Zarb to'lqinidan ko'prik chiroqlari portlab o'chdi. Yon-atrofdagilar yiqilib tushdi, {wall} va {back} ham yaqinlasha olmadi.\n\n{state}",
        "Hamma orqaga tisarildi. Faqat ikki kishi oldinga yurdi: {pair}.\n\n{don} qovog'ini uydi:\n\n— {lead}, tezroq tugat.\n— Jim tur, — dedi {lead} unga qaramasdan. — Bular boshqacha.\n\nBiri o'ngdan, biri chapdan. {lead} birinchi marta <b>ikkala qo'lini</b> ko'tarishga majbur bo'ldi.\n\n{state}"]),
    ("Va'da", [
        "{lead} bitta zarba bilan ikkalasini ham panjaraga uchirdi. {pair} turishdi. Yana uchirdi. Yana turishdi.\n\n— Sizlarni nima ushlab turibdi o'zi? — so'radi {lead}.\n\nIkkalasi bir-biriga qaradi.\n\n— Bir va'da bor, — dedi biri.\n— Birimiz yiqilsak, ikkinchimiz turadi, — dedi ikkinchisi.\n— Ikkalangiz yiqilsangiz-chi?\n— <b>Unda ko'prikdagi hamma turadi.</b>\n\n"
        "Va rostdan ham: orqada butun Tokio safi oyoqqa turgan edi. {lead}ning yelkasidan birinchi marta tabassum emas, ter oqdi.\n\n{state}"]),
    ("So'nggi zarba", [
        "Uchalasi ham nafas ololmayapti. Uchalasi ham tik turibdi.\n\nAtrofda jang to'xtab qolgan: ikki shahar yigitlari bir joyga tikilgan.\n\n— Necha yildan beri birinchi marta, — dedi {lead} labidagi qonga qarab, — qiziq bo'lyapti.\n\nU butun kuchini mushtiga yig'di. {pair} ham. Tong nurida uch soya bir-biriga otildi...\n\nZarba. Chang. Jimlik.\n\n<b>Kim tik turibdi?</b>",
        "— Oxirgisi, — dedi {lead} va birinchi marta <b>jangovar turish</b> oldi. Shu paytgacha unga bu kerak bo'lmagan edi.\n\n{pair} bir-birining yelkasiga qo'lini qo'ydi. Gaplashishmadi. Yugurishdi.\n\nKo'prikdagi hamma ko'zini yumdi: ba'zisi qo'rquvdan, ba'zisi changdan. Zarba shunday kuchli ediki, daryo suvi bir lahza orqaga qaytdi.\n\n<b>Ko'zingizni oching. Kim turibdi?</b>"]),
]
NO_SKILL = ["Personajlar yo'q, sirli kuchlar ham yo'q. Bugun hammasini oddiy musht hal qiladi. {h1} va {lead} yuzma-yuz keldi.\n\n{swing}\n\n{state}"]
DUST = "🌫 Ko'prikni chang qopladi: kim ustun kelayotganini hech kim ko'ra olmayapti."
EMPTY = [       # chegarada hech kim yo'q
    "Chegara ko'prigida hech kim yo'q. Shamol bo'sh plakatni sudrab yuribdi.\n\n{don} mototsiklini to'xtatib, atrofga qaradi:\n\n— Bizni hech kim kutib olmayaptimi?",
    "{city}ning {foe} kishisi ko'prikka kirib keldi. Ularga qarshi bitta ham odam chiqmadi.\n\n— Tuzoq bo'lsa kerak, — dedi kimdir.\n— Yo'q, — kuldi {don}. — Bu qo'rquv.",
    "{don} yerdan yirtilgan plakatni oldi. Unda «Tokio — birga» deb yozilgan edi. U plakatni taxlab, cho'ntagiga soldi:\n\n— Esdalik uchun.",
    "Dushman shoshilmayapti. Ular ko'prik ustida gulxan yoqib, shahar chiroqlarini sanayapti. Har bir chiroq — kimningdir uyi.",
    "Soqchi minorasidagi chol yolg'iz qoldi. U telefonni oldi, uchta raqam terdi va har safar bir xil gapni aytdi:\n\n— Ular shu yerda. Siz qayerdasiz?",
    "Ko'prikka kichkina bola keldi, qo'lida akasining kaltagi. U {foe} kishining qarshisida bir o'zi turdi.\n\n{don} uning oldiga cho'nqaydi va kaltakni sekin oldi:\n\n— Uyingga bor. Sen bugun ko'prikka kelgan yagona Tokiolik bo'lding. Buni eslab qolaman.",
    "Yomg'ir tomchilay boshladi. {don} bitta stulni ko'prikning qoq o'rtasiga qo'ydirdi va o'tirdi.\n\n— Kutamiz. Balki Tokioda hali mard qolgandir.",
    "— Balki pistirma qo'yishgandir? — so'radi yordamchisi.\n\n{don} tosh olib, qorong'ilikka uloqtirdi. Tosh yumalab ketdi va jim bo'ldi.\n\n— Yo'q. Bu yerda faqat shamol bor.",
    "Uzoqda bitta motor ovozi eshitildi. {foe} kishi bir vaqtda o'girildi.\n\nMotor ko'prikka yaqinlashdi, biroz turdi va... orqaga burilib ketdi. {city}liklar qotib kulishdi."]
EMPTY_SHUT = [        # 8-bobdan oxirigacha, har biriga bittadan
    "Yo'l yopildi. Endi yordam kelmaydi, keladigan ham yo'q edi.\n\n{don} qo'lini oldinga cho'zdi: «Yuringlar». {foe} kishi shaharga qarab qo'zg'aldi.",
    "Ko'prikning Tokio tomonidagi so'nggi to'siq yerga quladi. Uni qulatish uchun ikki kishi yetdi.",
    "Birinchi ko'chalarda chiroqlar o'chyapti. Darvozalar qulflanyapti. Motorlar ovozi yaqinlashyapti.",
    "Bekatdagi oxirgi avtobus haydovchisi motorni o'chirdi va chiroqni so'ndirdi. Yo'lovchilar oynadan o'tib ketayotgan yuzlab qora baykni jim kuzatishdi.",
    "Yopiq do'kon oldida {don} to'xtadi va eshik ostidan pul tashladi:\n\n— Sigir suti uchun. Bolaligimda shu yerdan o'g'irlaganman.\n\nYordamchilari hayron bo'lib qarashdi. Hech kim so'rashga jur'at etmadi.",
    "Soqchi minorasida telefon jiringlayapti. Kimdir nihoyat qayta qo'ng'iroq qildi. Lekin endi go'shakni ko'taradigan odam yo'q.",
    "{don} chorrahada to'xtab, shahar xaritasini kapotga yoydi. Qizil qalam bilan bir nechta ko'chani belgiladi.\n\n— Shulardan boshlaymiz.",
    "Shahar markazidagi soat bong urdi. Har bir bongda bitta deraza qorong'ilashdi.\n\n— Uxlab yotgan shaharni olish — g'alaba emas, — dedi {don} sekin. — Lekin olmaslik — ahmoqlik.",
    "Qo'shin guruhlarga bo'lindi. Oxirgi buyruqni kutyapti. {don} qo'lini ko'tardi...\n\n<b>Shahar nafasini ichiga yutdi.</b>"]
SWING = [       # kim ustunligi aytilmaydi: natija oxirigacha sir
    "🌫 Bir qadam oldinga, bir qadam orqaga. Kim kimni surayotganini hech kim ajrata olmayapti.", "🌫 Bir chetda Tokio hayqiryapti, ikkinchi chetda {city}. Qaysi biri g'alaba hayqirig'i?",
    "🌫 Ikki tomon ham charchadi, lekin hech kim chekinmayapti.", "🌫 Yiqilganlar ikkala tomonda ham bor. Sanashga hech kimning vaqti yo'q."]
HIRE = [        # 1-bob: uchlik qanday yollangani
    "\n\nLekin hamma unga emas, yonidagi uch kishiga qaradi: {trio}. Ular {man} emas. Ular hech kimniki emas: <b>kim pul to'lasa, o'sha uchun urishadi</b>. Bugun ularni {don} yollagan.",
    "\n\n— Uchligi ham kelibdi... — kimdir yutinib qo'ydi.\n\n{trio}. Donlar ularni soatbay yollaydi. {lead}ning nimaga qodirligini so'rasangiz, <b>ko'rganlar jim turadi</b>.",
    "\n\nSafning chetida uch kishi alohida turibdi: {trio}. {lead} soatiga qaradi:\n\n— Vaqt ketdi, Don. Pulini to'lagan daqiqangdan boshlab.",
    "\n\n{don} yonidagi {lead}ga sekin dedi:\n\n— Butun xazinamni berdim senga.\n— Ko'p emas ekan, — javob qildi u.\n\n{wall} va {back} uning ikki yonidan joy oldi. Bu uchlikni butun mamlakat taniydi."]
CREW = [        # 1-bob: shaharning o'z jamoasi kelganda
    "\n\nBu safar u hech kimni yollamagan. Yonida <b>{city}ning eng kuchlilari</b> turibdi: {trio}. Ular pul uchun emas, {city} uchun kelgan.",
    "\n\n{lead} Dondan ham oldinda turardi. Ikki yonida {wall} va {back}.\n\n— {city}da bizga teng raqib qolmadi, — dedi u. — Tokioda bormikan?",
    "\n\nDonning ortidan uch kishi chiqdi va {city} safi baravar hayqirdi: {trio}! Ularning ketadigan soati yo'q. Ular <b>oxirigacha</b> urishadi."]
END = {
    "win": ["Chang tarqaldi. {don} bir tizzasida edi. Ikki yigiti uni qo'ltig'idan ko'tarib, qochayotgan qo'shini ortidan olib ketdi. {fate}\n\n— Yutdik... — kimdir ishonmay pichirladi.",
            "Birinchi bo'lib <b>Tokio safi</b> ko'rindi: qonga botgan, charchagan, lekin tik turgan. {don}ning odamlari yiqilgan sardorini baykka ortib, orqaga burilib ketdi. {fate}",
            "Avval bitta motor o't oldi. Keyin yana biri. {city}liklar birin-ketin orqaga burilyapti. {don}ni ikki yigiti baykka o'tqazdi, u esa oxirgi lahzagacha ko'prikdan ko'zini uzmadi. {fate}\n\n{chief} qo'lidagi kaltakni yerga tashladi. Ovozi butun ko'prikka eshitildi. Bu <b>tugadi</b> degani edi.",
            "— Orqaga! Hamma orqaga! — bu {don}ning ovozi edi. U bunday buyruqni umrida birinchi marta berdi.\n\nQora bayklar tuman ichiga singib ketdi. {fate}\n\nTokio safida bir daqiqa hech kim gapirmadi. Keyin kimdir yig'lab yubordi, kimdir kuldi. Ko'pchilik ikkalasini ham birga qildi.",
            "Tuman ko'tarildi va hamma bir narsani ko'rdi: ko'prikning qoq o'rtasida <b>Tokio bayrog'i</b> turibdi. Uni kim ushlab turgani ko'rinmaydi, chunki o'nta qo'l birga ushlagan.\n\n{don} dubulg'asini kiydi, hech narsa demadi va qochayotgan safi ortidan ketdi. {fate}",
            "Oxirgi zarbadan keyin {don} o'rnidan turmoqchi bo'ldi, lekin oyog'i bo'ysunmadi. Odamlari uni ko'tarib olishdi.\n\n— To'xtanglar, — dedi u va {chief}ga qaradi. — Bu shaharni noto'g'ri sanagan ekanman. Odamni sanabman. <b>Yurakni sanamabman.</b>\n\n{fate}",
            "Jimlikni politsiya sirenasi emas, bitta mushukning miyovlashi buzdi. U ag'darilgan bayk ostidan chiqdi, atrofga qaradi va Tokio tomonga yurib ketdi.\n\n— Ana, u ham tanladi, — dedi kimdir.\n\nButun ko'prik kulib yubordi. {don}ning qo'shini esa allaqachon tepalik ortida ko'zdan yo'qolgan edi. {fate}"],
    "lose": ["Tuman tarqaldi. Tokio safi yorilgan. <b>{don}</b> yiqilganlar orasidan yurib o'tdi. {fate}",
             "Chang bosildi. Ko'prik ustida {city} bayrog'i hilpirayapti. {fate}\n\n— Yaxshi urishdingiz, — dedi {don} yerda yotganlarga. — Lekin yaxshi urishish yetmaydi.",
            "{chief} oxirgi bo'lib tik turgan edi. Atrofida faqat yotganlar. {don} uning oldiga keldi va urmadi. Shunchaki yonidan o'tib ketdi.\n\n— Bunisi urganimdan ham og'riqroq, bilaman, — dedi u ortiga qaramay.\n\n{fate}",
            "Tokio safi bitta joydan yorildi. Keyin yana bir joydan. Keyin saf degan narsaning o'zi qolmadi.\n\n{fate}\n\n— Chekininglar! Shaharda uchrashamiz! — baqirdi {chief}. Bu buyruqni berish har qanday zarbadan og'ir edi.",
            "Ko'prik chirog'i lipilladi va yondi. Yorug'da {don} turardi, orqasida butun {city} safi.\n\n— Eshik ochiq ekan, — dedi u sokin ovozda.\n\nYerda yotgan bir yigit uning oyog'idan ushlab oldi. {don} engashib, barmoqlarini bittalab ochdi va qo'lini ko'ksiga qo'yib ketdi. {fate}",
            "{h1} yana turmoqchi bo'ldi. Beshinchi marta. Qo'llari titradi va ushlab turolmadi.\n\n— Yetar, — dedi {chief} uning yoniga o'tirib. — Bugun yetar.\n\nUlarning yonidan yuzlab oyoq o'tib boryapti. {fate}"],
    "none": ["{don} ko'prikdan bir tomchi ter ham to'kmay o'tdi. Tokio uni kutib olmadi. Endi u Tokioning eshigini o'zi ochadi.",
            "{city} qo'shini ko'prikdan o'tib bo'ldi. Bironta zarba ham bo'lmadi. {don} orqasiga o'girilib, bo'sh ko'prikka qaradi:\n\n— Men jang qilgani kelgandim. Bu esa... shunchaki yo'l ekan.",
            "Shaharning kirish taxtachasida «Tokioga xush kelibsiz» deb yozilgan. {don} uning oldida to'xtadi va kulib yubordi:\n\n— Bunaqa mehmondo'st shaharni hali ko'rmaganman.",
            "Bitta ham bayk tirnalmadi, bitta ham mushti qizarmadi. {don} soatiga qaradi: ko'prikdan o'tishga ketgan vaqt — <b>to'rt daqiqa</b>. Shundan uchtasi svetoforda turishga ketdi."]}
CREW_BYE = {        # shahar jamoasining sardori: fell — yiqildi, up — Don qochdi, lekin o'zi tik turibdi, lose — ular yutdi
    "fell": ["{lead} yerdan osmonga qarab yotibdi. {chief} uning tepasiga keldi va qo'lini uzatdi.\n\n— Men dushmaningman, — dedi {lead}.\n— Bilaman. Ushla.\n\nQo'l siqilgan lahzada ikkala tomon ham jim bo'ldi. {city}liklar o'z sardorini ko'tarib, boshini egmay ketishdi.",
             "— Yana bir marta, — dedi {lead} va turmoqchi bo'ldi. Oyog'i bo'ysunmadi. — Bir marta...\n\nSheriklari uni ikki yonidan suyab oldi.\n\n— Yetar. Yaxshi jang bo'ldi, — dedi {h1}.\n\n{lead} uzoq jim turdi va kulib yubordi: «{city}ga kelsang, birinchi idish ovqat mendan. Ikkinchisidan oldin yana urishamiz»."],
    "up": ["Don qochdi, {lead} esa yo'q. U yiqilgan sheriklarini birma-bir yelkasiga oldi.\n\n— Qochmaysanmi? — so'radi {chief}.\n— Men o'z odamlarimni tashlab ketmayman.\n\n{chief} qo'lini ko'tardi va Tokio safi ikkiga ajralib, ularga <b>yo'l bo'shatdi</b>. Hech kim urmadi.",
           "{lead} hali ham mushtini tushirmagan edi. Qarshisida butun Tokio, orqasida bo'sh ko'prik.\n\n— Yolg'iz qolding, — dedi {h1}.\n— Ko'ryapman, — dedi {lead}. — {city}da aytib beraman: bizni bitta odam emas, <b>butun shahar</b> to'xtatdi.\n\nU bosh irg'ab, sekin yurib ketdi."],
    "lose": ["{lead} yiqilgan Tokio yigitlariga qaradi va o'z odamlariga ishora qildi:\n\n— Yaradorlarga tegmanglar. Ular {man} bo'lganda, hammasi mening safimda turardi.\n\nKeyin bayrog'ini ko'prikning eng baland joyiga ildi.",
             "— Shu xolosmi? — so'radi {lead} {h1}dan.\n\n{h1} yotgan joyidan bosh barmog'ini pastga qaratdi: «Hali yo'q».\n\n— Yaxshi, — jilmaydi {lead}. — Unda {man}lar tez qaytib ketmaydi. Qasosingni kutaman."]}
# Uchlik sardorining ketishi. {n} — jangda uning qo'lidan yiqilganlar (umumiy talofat ichidan)
BYE = {
    "win": ["Lekin {lead} hali tik turibdi. U yolg'iz o'zi <b>{n} kishini</b> yiqitdi va yana mushtini ko'tardi. Shu payt cho'ntagida soat jiringladi.\n\nMusht {h1}ning yuziga bir qarich qolganda to'xtadi.\n\n— Exx, mayli, — dedi {lead}. — Yollangan vaqtim tugadi. Hozircha ishim shu. Endi keyingi safar.\n\nU paltosini yelkasiga tashladi va orqasiga qaramay ketdi. Hech kim uning yo'lini to'sishga botina olmadi.",
            "Quvonch uzoqqa bormadi: {lead} bir zumda yana bir necha kishini uchirib yubordi. Uning hisobi — <b>{n} kishi</b>.\n\n{don} uzoqdan baqirdi: «Tugat ularni!»\n\n{lead} soatiga qaradi:\n\n— Vaqting tugadi, Don. Ortig'i uchun alohida to'lanadi. — Keyin {chief}ga o'girildi: — Sizlar esa ko'p ekansiz. Faqat shu qutqardi sizlarni. Ko'rishguncha.",
            "{lead} atrofga qaradi: Don ham, qo'shin ham qochgan. O'zida esa bitta ham tirnalgan joy yo'q, qo'lidan <b>{n} kishi</b> o'tgan.\n\n— Yana ikki daqiqa bo'lganda, hammangizni yotqizardim, — dedi u xotirjam. — Lekin tekinga ishlamayman.\n\nU yordamchilarini turg'izib, baykiga o'tirdi:\n\n— Meni yana kimdir yollaydi. O'shanda davom ettiramiz.",
            "Hamma nafasini ichiga yutdi: {lead} to'g'ri {h1}ga qarab kelyapti. <b>{n} kishi</b> uni to'xtata olmadi.\n\nU {h1}ning oldida to'xtab, yelkasidagi changni qoqib qo'ydi:\n\n— Omading bor. Shartnomam hozirgina tugadi.\n\nTong tumanida uning baykining ovozi uzoqlashdi. Tokio yutdi. Lekin <b>{lead}ni hech kim yenga olmadi</b>.",
            "Faqat {lead} qochmadi. Uning atrofida <b>{n} kishi</b> yotibdi, o'zi esa ko'prik panjarasiga suyanib, uzoqdagi chiroqlarga qarab turibdi.\n\n— Chiroyli shahar ekan, — dedi u {chief}ga. — Bir kun kelib uni o'zim uchun olaman. Bugun esa boshqa birov uchun kelgandim, u qochib ketdi.\n\nU cho'ntagidan shartnomani chiqardi, to'rtga yirtdi va shamolga uchirdi.",
            "{lead} {h1}ga qarab bitta barmog'ini ko'tardi:\n\n— Sen. Uch marta yiqilding, uch marta turding. Oting nima?\n\nJavob kelguncha soat jiringladi. {lead} afsus bilan bosh chayqadi:\n\n— Keyingi safar aytasan. Bugungi hisob — <b>{n} kishi</b>, yetarli.\n\nU ketdi va hech kim nafas olishga ham botinmadi.",
            "— Hammasi tugadimi? — so'radi bir yigit.\n\nTugamagan edi. {lead} qochayotgan qo'shinga qarama-qarshi, Tokio safining ichiga qarab yurdi. Saf ikkiga ajraldi. U o'rtadan o'tdi, <b>{n} kishini</b> yiqitgan mushti bilan yo'lda yotgan bolaning kepkasini oldi, qoqdi va egasiga kiygizib qo'ydi.\n\n— Vaqtim tugadi. Yaxshi o'ynadinglar, — dedi u va tuman ichida yo'qoldi."],
    "lose": ["{lead} soatiga qaradi. Bugun uning qo'lidan <b>{n} kishi</b> yiqildi.\n\n— Vaqtim tugadi, — dedi u {don}ga. — Shaharni o'zing olaver, bunga kelishmagan edik.\n\nU yiqilganlarning ustidan hatlab o'tdi va {h1}ning yonida bir lahza to'xtadi: «Keyingi safar ko'proq odam olib kel».",
             "{lead} mushtini tushirdi. <b>{n} kishi</b> uning atrofida yotibdi.\n\n— Exx, erta tugadi. Hozircha ishim shu.\n\nU konvertni cho'ntagiga solib, baykiga o'tirdi. Uchlik ko'prikdan orqaga, tuman ichiga kirib ketdi.",
            "{don} g'alaba nutqini boshlamoqchi edi. {lead} qo'lini ko'tarib, to'xtatdi:\n\n— Sen yutmading. <b>{n} kishini</b> men yiqitdim. Sen shunchaki orqamdan kirib kelding.\n\nU konvertni yelkasidan tashlab, yo'liga ketdi. {don} javob topolmadi.",
            "— Shaharni ham olib beraymi? — so'radi {lead}.\n— Qancha turadi? — jonlandi {don}.\n— Sotilmaydi, — dedi {lead}. — Ko'prik uchun kelishgandik. Ko'prik seniki.\n\nU yotganlarga bir qarab qo'ydi: bugun <b>{n} kishi</b>. Uchtasi hali ham unga musht o'qtalib yotardi. {lead} jilmaydi va ketdi.",
            "Soat jiringladi. {lead} ko'tarilgan mushtini tushirdi, oldidagi yigit esa ko'zini yumgancha turardi.\n\n— Ochaver, — dedi {lead}. — Senga vaqt yetmadi, omading bor. Oldingdagi <b>{n} kishiga</b> yetgan edi.\n\nUchta bayk shaharga emas, teskari tomonga jo'nadi."],
    "none": ["{lead} esnab qo'ydi: «Pulimni bekorga berding, Don. Bu yerda urishadigan odamning o'zi yo'q ekan». Uchlik shaharga kirmay, orqaga qaytdi.",
            "{lead} umuman baykidan tushmadi. U uxlab qolgan edi.\n\n— Yetib keldikmi? — so'radi u ko'zini ochib.\n— O'tib ham bo'ldik, — dedi {wall}.\n— Unda uyg'otma, — dedi u va uchlik orqaga burildi.",
            "— Pulini qaytarib berasanmi? — so'radi {don}.\n— Nega? — hayron bo'ldi {lead}. — Men keldim. Kelmagan ular-ku.\n\nUchlik bitta ham zarba bermay, ko'prikdan orqaga jo'nadi."],
    "hold": ["{lead} qarshisida {pair} hamon tik turibdi. Uchalasi ham qonga botgan. Kuchlari <b>teng</b>.\n\nSoat jiringladi. {lead} mushtini sekin tushirdi:\n\n— Vaqtim tugadi. Afsus. Bugun ketgim kelmayapti.\n\nU ikkalasiga bosh irg'adi, bunday hurmatni hali hech kim ko'rmagan edi: «Keyingi safar kuchliroq bo'lib keling. Men ham kuchliroq bo'laman».",
             "Oxirgi zarba uchalasini ham orqaga uloqtirdi va... uchalasi ham <b>turdi</b>.\n\n— Durang, — dedi {lead} va soatini ko'rsatdi. — Vaqtim tugadi. Lekin shuni bilib qo'yinglar: bugun menga birinchi bo'lib charchoq yetdi.\n\nU {pair}ga qo'l siltab, baykiga o'tirdi. Bu qarz edi. Keyingi safargacha.",
            "Uch kishi, uch musht, bitta nuqta. Ko'prik titradi va hammasi to'xtadi: soat jiringlayapti.\n\n— Bir daqiqa bersang bo'lardi, — dedi {pair} tomondan charchagan ovoz.\n— Bersam, kim yutishini bilib qolardik, — dedi {lead}. — Unda keyingi safar kelishga sabab qolmaydi.\n\nU birinchi marta raqibiga <b>orqasini emas, yuzini o'girib</b> ketdi.",
            "{lead} yelkasini ushladi. U yerda ko'karish bor edi. U ko'karishga ancha qarab turdi, xuddi eski do'stini ko'rgandek.\n\n— Oxirgi marta o'n yil oldin ko'karganman, — dedi u. — Rahmat.\n\nSoati jiringladi. {pair} o'tirib qolishdi: tik turishga kuch qolmagan edi. Lekin yengilmagan ham edi."],
    "beat": ["Chang ichida bitta gavda bir tizzasiga cho'kdi. Hamma ko'ziga ishonmadi: bu <b>{lead}</b> edi!\n\n{pair} uning tepasida, bir-biriga suyanib, zo'rg'a turibdi.\n\n— Demak... shunaqa bo'larkan-da, — dedi {lead} va yiqildi. Yuzida tabassum bor edi.\n\n🏅 <b>Yengilmas yengildi!</b> Yordamchilari uni ko'tarib, indamay olib ketishdi.",
             "Shartnoma tugashiga bir daqiqa qolgan edi. {lead}ga aynan shu bir daqiqa yetmadi.\n\n{pair} zarbasi bir vaqtda tegdi. U ikki qadam orqaga tisarildi, uchinchisida oyog'i chalishdi va u <b>quladi</b>.\n\nKo'prik jim. Keyin butun Tokio baravar hayqirdi!\n\n— Pulni... qaytaraman, — xirilladi {lead} va ko'zini yumdi.\n\n🏅 <b>Yengilmas yengildi!</b>",
            "{lead} yiqilganda hech qanday ovoz chiqmadi. Shunchaki tik turgan edi, endi esa yotibdi.\n\n{pair} bir-biriga qaradi. Hech biri xursand bo'lolmadi.\n\n— Turasanmi? — so'radi biri.\n— Bir oz yotay, — dedi {lead} osmonga qarab. — Buncha yulduz borligini bilmagan ekanman. Doim tepadan pastga qaraganman.\n\n🏅 <b>Yengilmas yengildi!</b> Bu kechani butun mamlakat eslab qoladi.",
            "Soat jiringladi, lekin uni o'chiradigan odam yo'q edi. {lead} yerda yotardi.\n\n{pair} yaqinlashdi, {lead}ning cho'ntagidan soatni oldi va o'chirdi. Keyin ikkalasi uning ikki yoniga o'tirdi: jangni davom ettirish uchun emas, <b>hurmat uchun</b>.\n\nTokio safi baravar bosh kiyimini yechdi.\n\n🏅 <b>Yengilmas yengildi!</b>"]}


# ------------------------------------------------------------------ uchlikning sharti (data.INV_PACTS)
LEAVING = [       # vaqti cheklangan: jang yarmida ketadi
    "⏱ Jangning qoq o'rtasida <b>soat jiringladi</b>.\n\n{lead} ko'tarilgan mushtini havoda to'xtatdi.\n\n— Vaqtim tugadi, — dedi u.\n— Qanaqasiga? Jang hali tugamadi-ku! — baqirdi {don}.\n— Sen yarim kecha uchun to'lading. Qolgan yarmi o'zingniki.\n\n{wall} va {back} indamay uning ortidan yurdi. Uchta bayk tumanga kirib ketdi. {don} esa qo'shini bilan <b>uchliksiz</b> qoldi. U orqaga burilmadi.",
    "⏱ {lead} birdan orqasiga o'girildi va yengini tuzatdi.\n\n— Qayerga?! — {don} uning yelkasidan ushlamoqchi bo'ldi, lekin qo'li havoda qoldi.\n— Pulingga yarasha urishdim. Yana istasang, ikki barobar.\n— Xazinada bir tiyin ham qolmadi...\n— Unda omad, Don.\n\nUchlik ko'prikdan chiqib ketdi, hech kim yo'lini to'smadi. {don} qo'shiniga qaradi: «Nimaga qarab turibsizlar? <b>O'zimiz davom etamiz!</b>»",
    "⏱ Avval {back} to'xtadi. Keyin {wall}. Oxirida {lead} ham qo'lini tushirdi va soatiga qaradi: <b>vaqt tugagan</b>.\n\n— Kelishuv kelishuv, — dedi u qarshisidagi {h1}ga. — Davomi keyingi safar.\n\nUchta dvigatel o't oldi va ovozi uzoqlashdi. Ikki tomon ham bir lahza jim qoldi. Birinchi bo'lib {don} baqirdi: endi jang <b>uning o'z qo'li bilan</b> davom etadi.",
    "⏱ {don} g'alaba haqida baqirayotgan edi, {lead} uning yonidan teskari tomonga o'tib ketdi.\n\n— Hoy! Shartnoma-chi?\n— Aynan shartnoma, — {lead} unga soatini ko'rsatdi. — Jangning yarmi. Yozilgan, imzo qo'yilgan.\n\n{wall} yerdagi kepkasini oldi, {back} motorni o't oldirdi. Bir daqiqadan keyin {city} qo'shini <b>yolg'iz</b> edi. Lekin u hali ham katta edi."]
BYE_TIME = {        # jang tugadi, uchlik esa allaqachon ketgan
    "win": ["{lead} va sheriklari bu payt uzoq yo'lda edi. Ketguncha {lead}ning qo'lidan <b>{n} kishi</b> o'tgandi. {wall} ortiga qaradi: ko'prik tomonda Tokio hayqiryapti.\n\n— Don yutqazdi shekilli.\n— Yarim kecha yarim g'alaba, — dedi {lead}. — Ikkinchi yarmini o'zi uddalay olmabdi.",
            "— Uchlik ketmaganda... — dedi {don} yo'lda va gapini tugatmadi.\n\n{lead} yarim jangda <b>{n} kishini</b> yiqitib ketgan edi. Qolgan yarmi uchun esa Donning puli ham, kuchi ham yetmadi.",
            "{h1} ko'prik panjarasiga suyandi:\n\n— U ketganda, bitta yangi nafas olgandek bo'ldik.\n— Ketguncha <b>{n} kishini</b> yotqizdi, — dedi {chief}. — Buni ham unutma."],
    "lose": ["Uchlik allaqachon ketgan edi: yarim jangda {lead}ning qo'lidan <b>{n} kishi</b> o'tdi. Qolgan yo'lni esa {don} <b>o'zi</b> ochdi.\n\n— Endi hech kim bu g'alabani pulga sotib olding demaydi, — dedi u mushtidagi qonga qarab.",
             "{lead} uzoqdan ko'prikdagi olovga qaradi. Ketishidan oldin u <b>{n} kishini</b> yiqitgandi.\n\n— Qaytamizmi? — so'radi {back}.\n— Nega? U usiz ham uddalabdi.\n\nTokio esa eng yomonini tushundi: {don} uchliksiz ham xavfli ekan.",
             "— Ular ketdi-ku, — pichirladi yerda yotgan yigit. — Nega baribir yutqazdik?\n\n{chief} javob bermadi. Uchlik ketguncha <b>{n} kishi</b> yiqilgan, saf esa o'sha yerdan yorilgan edi."],
    # juftlik bilan jangi uchlik ketgan bobda aytilgan, bu yerda faqat eslanadi
    "beat": ["🏅 {lead} bugun birinchi marta o'z oyog'ida ketmadi. Buni {pair} qildi.", "🏅 Ko'prikda hamma bitta gapni takrorlayapti: {pair} <b>yengilmasni yengdi</b>."],
    "hold": ["Uchlik ketguncha {lead}ni {pair} ushlab turdi. Hech kim yutmadi, hech kim yiqilmadi.", "{lead} bugun faqat ikki kishi bilan urishdi: {pair} uni vaqti tugaguncha qo'yib yubormadi."]}
BYE_END = {        # «oxirigacha»: lose — Don bilan shaharga kiradi, stop — kuchi ko'prikda tugadi
    "win": ["Don qochdi. {lead} esa qochmadi: uning shartnomasi <b>oxirigacha</b> edi. Atrofida <b>{n} kishi</b> yotibdi.\n\n— Davom etamizmi? — so'radi {wall}.\n— Kim uchun? — {lead} bo'sh ko'prikka qaradi. — To'lagan odamning o'zi qochib ketdi-ku. Demak, oxiri shu ekan.\n\nU Tokio safiga bosh irg'adi va sekin yurib ketdi. Hech kim orqasidan yugurmadi.",
            "— Men oxirigacha yollanganman, — dedi {lead}. — <b>{n} kishi</b> ham meni to'xtata olmadi.\n— Unda nega ketyapsan? — so'radi {h1}.\n— Chunki oxiri keldi. Don emas, <b>sizlar</b> tugatdingiz.\n\nUchta bayk {don} qochgan tomonga emas, boshqa yo'lga burildi."],
    "lose": ["{lead} <b>{n} kishining</b> ustidan hatlab o'tdi, lekin uyiga qaytmadi.\n\n— Vaqting tugamadimi? — so'radi {don}.\n— Bu safar soat bo'yicha kelishmadik. <b>Oxirigacha</b> deding.\n\nU shaharga qaradi. Uzoqda Shibuya chiroqlari yonib turardi.\n\n— Taxting o'sha yerdami? Yur.",
             "Odatda uchlik ko'prikdan orqaga qaytadi. Bugun qaytmadi.\n\n{lead} bintini qayta bog'ladi. Ortida <b>{n} kishi</b> yotibdi, yelkasida esa jarohat bor.\n\n— Kuchimiz yetganicha, — dedi u {wall} va {back}ga. — Chorrahagacha.\n\nUchta bayk <b>shaharga</b> kirdi."],
    "stop": ["{lead} oldinga bir qadam tashladi va to'xtadi. <b>{n} kishi</b> uni yiqita olmadi, lekin har biri bittadan zarba qoldirgan edi.\n\n— Shaharga o'zing kir, — dedi u {don}ga. — Mening kuchim shu yergacha yetdi.\n\nU panjaraga suyanib o'tirdi va shahar chiroqlariga uzoq qarab qoldi.",
             "{don} qo'l siltadi: «Ketdik!» {lead} esa joyidan jilmadi.\n\n— Oxirigacha degandik, — eslatdi Don.\n— Shu oxiri, — dedi {lead} va bintlangan qo'lini ko'rsatdi. — <b>{n} kishi</b> meni yiqitolmadi. Lekin charchatdi.\n\nQo'shin uning yonidan shaharga oqib o'tdi."],
    "none": ["— Bu yerda urishadigan odamning o'zi yo'q ekan, — esnadi {lead}.\n— Qaytasanmi? — xavotirlandi {don}.\n— Yo'q. <b>Oxirigacha</b> deding-ku. Chorrahada ham hech kim bo'lmasa, o'sha yerda uxlayman.\n\nUchlik eng oldinda shaharga kirib bordi."],
    "hold": ["{lead} qarshisida {pair} hamon tik turibdi. Kuchlari <b>teng</b>.\n\n— Shartnomam oxirigacha, — dedi {lead}. — Lekin oxiri shu yerda ekan: sizlardan o'tolmadim.\n\nU mushtini tushirdi va ikkalasiga bosh irg'adi. Bugun u shaharga kirmaydi. Buning uchun <b>ikki kishi</b> yetdi.",
             "Uch kishi bir-biriga suyanib qolgandek turibdi: urishga ham, yiqilishga ham kuch yo'q.\n\n— Chorrahagacha borishim kerak edi, — dedi {lead}.\n— Bizdan keyin, — dedi {pair} tomondan charchagan ovoz.\n\n{lead} birinchi marta ovoz chiqarib kuldi: «Unda bugun <b>bormas ekanman</b>»."]}


def march(iid, came, up, hq) -> str:
    """«Oxirigacha» shartida shaharga kirgan uchlik: chorrahagacha yo'lda kim qoldi. came — ko'prikdan o'tganlar, up — chorrahaga yetganlar."""
    nm = lambda keys: " va ".join(filter(None, (", ".join(x[:-1]), x[-1]))) if (x := [f"<b>{heroes.name({'key': k})}</b>" for k in keys]) else ""
    tired = [k for k in came if k not in up]
    return ("👣 " + nm(came) + " chegaradan qaytmadi, Don bilan shaharga kirdi"
            + (". " + nm(tired) + "ning kuchi yo'ldagi ko'chalarda tugadi" if tired else "")
            + ((". " + (nm(up) if tired else "Ular") + " taxtgacha yetib bordi" if up else "") if hq else ""))


def roles(keys) -> dict:
    """Dushman personajlari orasida rollar: sardor, qalqon va soya. Kam bo'lsa, bittasi bir nechta rolda chiqadi."""
    keys = sorted(keys, key=lambda k: not INV_HEROES[k]["rare"]) or [""]
    lead, rest = keys[0], keys[1:]
    wall = next((k for k in WALLS if k in rest), rest[0] if rest else lead)
    back = next((k for k in rest if k != wall), wall)
    f = lambda k: f"<b>{heroes.name({'key': k})}</b>" if k else "<b>Qora niqobli jangchi</b>"
    act = lambda k, i: ACTS[k][i].format(f=f(k))
    return {"lead": f(lead), "wall": f(wall), "back": f(back), "gate": act(lead, 0), "block": act(wall, 1), "hit": act(back, 2), "eye": act(lead, 3)}


async def load(iid) -> dict:
    s = json.loads(await db.get_setting("saga") or "{}")
    return s if s.get("id") == iid else {"id": iid, "n": 0, "log": []}


@db.whole
async def forget(iid):
    """Bosqin bekor qilindi: hikoyasi va yashirin natijasi ham o'chadi."""
    for key in ("saga", "saga_out", "front"):
        if json.loads(await db.get_setting(key) or "{}").get("id") == iid:
            await db.set_setting(key, "")
    await book.forget(iid)


async def outcome(iid):
    """Yopilgan chegaradagi jangning hisoblab qo'yilgan natijasi (bo'lmasa — None)."""
    o = json.loads(await db.get_setting("saga_out") or "{}")
    return o if o.get("id") == iid else None


@db.whole
async def keep(iid, win, st, ours, foes, face="", down=None, slay=()) -> dict:
    """Natijani yashirin saqlaydi: kim yiqilgani, qolgan jon, skillar va jang borishi. down — {to'da: jang oxirida nechta odami halok bo'ladi}."""
    hp = lambda u: round(max(0.0, u["hp"]), 1)
    o = {"id": iid, "win": win, "trace": [[round(x, 1) for x in t] for t in st["trace"]], "skills": [[i, h["key"]] for i, h in st["skills"]], "tricks": [[i, h["key"], iq, k] for i, h, iq, k in st["tricks"]],
         "ours": {str(u["id"]): hp(u) for u in ours if not u.get("hero")}, "heads": {str(u["hero"]["id"]): hp(u) for u in ours if u.get("hero")}, "foes": [hp(u) for u in foes], "boss": boss_kills(foes), "face": face, "slay": [[u["hero"]["id"], u["hero"]["key"], u["hero"]["user_id"]] for u in slay], "down": {str(u): n for u, n in (down or {}).items()}}
    await db.set_setting("saga_out", json.dumps(o))
    return o


def fallen(o, past) -> dict:
    """Jang boshlanganidan past soniya o'tib har to'dadan nechta odam yiqilgani {egasi: soni}: hisoblangan jangning borishidan, yakundagi talofatdan oshmaydi."""
    left = [t[1] for t in (o or {}).get("trace") or ()]
    if len(left) < 2 or left[0] <= left[-1]:
        return {}
    x = (len(left) - 1) * SEEN * min(1, max(0, (past - INV_OPEN_SEC) / (TIMES[FOG] - INV_OPEN_SEC)))
    i = int(x)
    power = left[i] + (left[min(i + 1, len(left) - 1)] - left[i]) * (x - i)
    part = min(1, max(0, (left[0] - power) / (left[0] - left[-1])))
    return {int(u): k for u, n in (o.get("down") or {}).items() if (k := int(n * part))}


def toll(o, past, gangs) -> str:
    """Bob ostidagi satr: shu paytgacha haqiqatan yiqilganlar. gangs — {egasi: (to'da nomi, odami)}."""
    down = {u: n for u, n in fallen(o, past).items() if u in gangs}
    if not down:
        return ""
    worst = max((u for u in down if u not in db.BOSS), key=down.get, default=0)
    return f"🩸 Tokiodan shu paytgacha <b>{num(sum(down.values()))} kishi</b> yiqildi." + (f" Eng og'ir zarba <b>{esc(gangs[worst][0])}</b>ga tushdi: {num(down[worst])} kishi." if worst and len(down) > 1 else "")


def boss_kills(foes) -> int:
    """Uchlik sardorining qo'lidan yiqilganlar soni."""
    return max((u.get("kills", 0) for u in foes if u.get("hero") and u["hero"]["key"] == INV_TRIO[0]), default=0)


def replay(o, ours, foes) -> tuple:
    """Saqlangan natijani jangchilarga qo'yadi. (g'alabami, jang ma'lumoti)"""
    for u in ours:
        u["hp"] = o["heads"].get(str(u["hero"]["id"]), u["hp"]) if u.get("hero") else o["ours"].get(str(u["id"]), u["hp"])
    for u, x in zip(foes, o["foes"]):
        u["hp"] = x
    return o["win"], {"trace": o["trace"], "skills": [(i, {"key": k}) for i, k in o["skills"]],
                      "tricks": [(i, {"key": k}, iq, up) for i, k, iq, up in o.get("tricks", ())]}


def foggy(inv) -> bool:
    return game.now() - inv["arrive_at"] >= TIMES[FOG]


def tidy(text) -> str:
    """Qalin yozuv ichiga qalin nom tushib qolsa, ortiqcha belgini olib tashlaydi."""
    out, deep = [], 0
    for x in re.split(r"(</?b>)", text):
        deep += (x == "<b>") - (x == "</b>")
        if x == "<b>" and deep > 1 or x == "</b>" and deep > 0:
            continue
        out.append(x)
    return "".join(out)


def tell(n, d, rng, o=None) -> tuple:
    """n-bobning (sarlavhasi, matni). Vaqti cheklangan uchlik LEAVE bobining oxirida jangni tashlab ketadi."""
    title, text = chapter(n, d, rng, o)
    if n == LEAVE and d["ours"] and d.get("pact") == "time":
        bye = BYE[d["face"]] if d["face"] in ("hold", "beat") else LEAVING
        text += "\n\n" + tidy(turn_of(d.get("seed", 0), bye, 5).format(**d))
        if d["face"] in ("hold", "beat"):
            text += tidy("\n\nUchlik ketdi. {don} esa qo'shini bilan <b>uchliksiz</b> davom etmoqda.".format(**d))
    return title, text


def chapter(n, d, rng, o=None) -> tuple:
    """d — chegaradagi haqiqiy ma'lumot, o — hisoblangan jang. Ssenariy (d["plot"]) bo'lmasa, klassik hikoya."""
    if not d["ours"]:
        title = "Bo'sh chegara" if n < SHUT else "Shahar sari"
        if n == CALL:
            return "Oxirgi chaqiriq", OPEN[CALL][1][1].format(**d)
        return title, (EMPTY[n] if n < SHUT else EMPTY_SHUT[n - SHUT]).format(**d)
    title, texts = OPEN[n] if n < SHUT else SEALED[n - SHUT]
    if (x := plots.scene(n, d.get("plot"), d["late"])) and not (n >= FOG and d["face"] in ("hold", "beat")):
        return re.sub(r"<[^>]+>", "", x[0].format(**d)), played(n, x[1], d, o)
    if d.get("crew"):           # o'z shahri uchun kelgan jamoaga pul to'lanmaydi
        texts = [t for t in texts if "konvert" not in t]
    if d["late"] == n and n in range(1, CALL):
        title, texts = "Kechikkan saf", LATE
    elif n >= FOG and d["face"] in ("hold", "beat"):
        title, texts = PAIR[n - FOG]
    elif n == RISE and d["late"] > FALL - 1:          # yiqilish sahnasi ko'rsatilmagan: turish sahnasi ham bo'lmaydi
        title, texts = "Besh qadam", PAUSE
    if o:
        d = d | {"swing": SWING[n % len(SWING)].format(**d), "state": DUST if n >= FOG else "",
                 "skills": "\n".join(heroes.fired({"skills": [(i, {"key": x}) for i, x in o["skills"]]}, [d["city"], "Tokio"]))}
        if n == SHUT + 1 and not o["skills"]:
            title, texts = "Faqat mushtlar", NO_SKILL
    text = rng.choice(texts).format(**d)
    if n in ASIDE and d.get("aside"):
        text += "\n\n" + "\n".join("⚡️ " + x for x in flashes(n, d))
    return title, re.sub(r"\n{3,}", "\n\n", tidy(text)).strip()


def played(n, text, d, o) -> str:
    """Ssenariy sahnasi: haqiqiy nomlar bilan, kerak bobda yongan skillar va lavhalar qo'shiladi."""
    crowd = sum(int(re.sub(r"\D", "", str(d[k])) or 0) for k in ("ours", "foe"))
    text = plots.polish(text.format(**d), crowd)
    if n == SHUT + 1 and o and o["skills"]:
        text += f"\n\n{plots.powers(d['plot'])}\n\n" + "\n".join(heroes.fired({"skills": [(i, {"key": x}) for i, x in o["skills"]]}, [d["city"], "Tokio"]))
    if n >= FOG:
        text += f"\n\n{DUST}"
    if n in ASIDE and d.get("aside"):
        text += "\n\n" + "\n".join("⚡️ " + x for x in flashes(n, d))
    return re.sub(r"\n{3,}", "\n\n", tidy(text)).strip()


def flashes(n, d) -> list:
    """Shu paytda jangning boshqa joylarida: haqiqiy to'dalar, bir bosqinda lavhalar takrorlanmaydi."""
    pool = random.Random(d.get("seed", 0)).sample(FLASH, len(FLASH))
    out, k = [], (n - ASIDE.start) * 2
    for i, (g, size) in enumerate(d["aside"]):
        other = d["aside"][i - 1][0]
        ok = [x for x in pool if ("{g2}" not in x or other != g) and (size != "0" or "{k}" not in x)]
        out.append(ok[(k + i) % len(ok)].format(g=g, k=size, g2=other))
    return out


def epilog(inv, win, dead, who, face="") -> str:
    """Jangdan keyingi tong: natija ma'lum bo'lgach chiqadigan oxirgi sahna."""
    from .invasion import opts_of
    k = "none" if not who.get("ours") else "lose" if not win else face if face in ("beat", "hold") else "win"
    text = turn_of(inv["id"], EPILOG[k], 3).format(**{"chief": "", "solo": "", "gangs": "", "ours": ""} | who | roles(opts_of(inv)["heroes"]) | {"pair": pair(), "city": esc(inv["city"]), "don": f"<b>{esc(inv['don'])}</b>", "dead": dead if isinstance(dead, str) else num(dead)})
    return f"📖 <b>Epilog. Tong</b>\n\n{tidy(text)}"


async def facts(inv, view, s, n) -> dict:
    """Matnlarga qo'yiladigan haqiqiy nomlar va raqamlar. view — clash.border() holati, s — hikoya holati: birinchi hujumga chiqqanlar oxirigacha o'zgarmaydi."""
    from .invasion import opts_of, pact, units_of, zan_level
    deal, team = pact(inv), opts_of(inv)["heroes"]
    if deal == "time" and n > LEAVE:            # uchlik ketgan: bu boblarda ular yo'q, sardorga qarshi juftlik sahnasi ham
        team, view = [], view | {"face": ""}
    gangs, units, lead, hq = {u: esc(g) for u, (g, _) in view["gangs"].items()}, units_of(inv), view["leads"] if "leads" in view else await heroes.at_border(), None if "leads" in view else await game.get_hq()
    order = sorted(gangs, key=lambda u: u not in lead)          # personajli to'dalar oldinga, ular ichida kuchlisi birinchi
    if gangs and (not s.get("duo") or n < 3):
        s["duo"], s["late"] = order[:2], s.get("late", n)
    duo = [u for u in s.get("duo") or [] if u in gangs] or order[:2]
    pool = [u for u in order if u not in duo] or order       # lavhalar uchun: har bobda navbatdagi to'dalar, hammasi bir martadan chiqquncha takrorlanmaydi
    random.Random(inv["id"]).shuffle(pool)
    turn = [pool[(n * 4 + i) % len(pool)] for i in range(min(4, len(pool)))] if pool else []
    one = lambda u: f"<b>{heroes.name(lead[u])}</b>" if u in lead else f"<b>{gangs[u]}</b> yigitlari"
    full = lambda u: f"<b>{gangs[u]}</b>dan {one(u)}" if u in lead else one(u)
    others = [one(u) for u in order if u in lead and u not in duo]
    boss = await game.get_player(hq["owner_id"]) if hq and hq["owner_id"] in gangs else None
    return {"squad": " va ".join(f"<b>{gangs[u]}</b>" for u in turn[:2]), "solo": f"<b>{gangs[turn[0]]}</b>" if turn else "", "aside": [(gangs[u], num(view["gangs"][u][1] or 0)) for u in turn[2:] or turn[:1]], "man": esc(inv["city"].lower()) + "lik",
            "don": f"<b>{esc(inv['don'])}</b>", "city": esc(inv["city"]), "foe": num(view["sizes"][0]), "ours": num(view["sizes"][1]) if view["sizes"][1] else "", "gangs": len(gangs),
            "g1": next(iter(gangs.values()), ""), "chief": f"Tokio Doni <b>{esc(boss['name'])}</b>" if boss else f"<b>{next(iter(gangs.values()), '')}</b> sardori",
            "duo": " va ".join(map(full, duo)), "h1": one(duo[0]) if duo else "", "h2": one(duo[1]) if len(duo) > 1 else "yonidagi do'sti", "late": s.get("late", 0),
            "rest": ("Yana bir personajimiz " if len(others) == 1 else "Qolgan personajlarimiz ") + ", ".join(others[:5]) + " va hamma yigitlarimiz" if others else "Hamma yigitlarimiz",
            "mass": max(units, key=units.get), "face": view["face"], "pair": pair(), "zl": zan_level(opts_of(inv)["zl"]), "crew": any(k in team for k in INV_LEADS[1:]), "pact": deal, "left": game.spell(max(0, inv["arrive_at"] + INV_OPEN_SEC - game.now())), **roles(team)}


def hired(d) -> list:
    """1-bob: dushman personajlari qanday kelgani, uchlikning shartiga mos."""
    return CREW if d["crew"] else {"time": HIRE[1:3], "end": HIRE[::3]}.get(d.get("pact"), HIRE)


def pair() -> str:
    """Yengilmasga qarshi juftlik: ikki personajning nomi."""
    return " va ".join(f"<b>{heroes.name({'key': k})}</b>" for k in ZAN_RIVALS)


def turn_of(i, texts, mix=0):
    """Navbatdagi matn: ketma-ket bosqinlarda takrorlanmaydi. mix — yakun qismlari doim bir xil juftlikda chiqmasligi uchun siljitadi."""
    return texts[(i + (i // mix if mix and len(texts) > 2 else 0)) % len(texts)]


def ending(inv, win, fought, fell=(), face="", dead=0, d=None, felled=0, go=True) -> str:
    """Yakuniy sahna. go — «oxirigacha» shartida sardor shaharga kira oldimi. fell — haqiqatan yiqilgan dushman personajlari (None — noma'lum), face — juftlik holati, dead — talofatimiz, d — hikoyadagi nomlar."""
    from .invasion import opts_of, pact, zan_level
    o, boss, deal = opts_of(inv), INV_TRIO[0], pact(inv) if fought else "none"
    k, keys = "none" if not fought else "win" if win else "lose", [x for x in o["heroes"] if x != boss]
    nm = lambda x: f"<b>{heroes.name({'key': x})}</b>"
    known = fell or ()
    who, up = [nm(x) for x in keys if x in known], [nm(x) for x in keys if x not in known]
    both = lambda x: " va ".join(filter(None, (", ".join(x[:-1]), x[-1])))
    fate = "" if fell is None else " ".join(([both(who) + " yerda qimirlamay yotibdi."] if who else []) + ([both(up) + (" esa" if who else "") + (" zo'rg'a oyoqda turibdi." if win else " hamon oyoqda.")] if up else []))
    if deal == "time":          # yiqilmaganlari jang yarmida ketgan
        fate = both(who) + " uchlik ketmasidan oldin yiqilgan edi." if who else ""
    d = {"chief": "Tokio sardorlari", "h1": "Tokio yigitlari"} | (d or {}) | roles(o["heroes"]) | {
        "don": f"<b>{esc(inv['don'])}</b>", "city": esc(inv["city"]), "man": esc(inv["city"].lower()) + "lik", "fate": fate, "pair": pair(), "n": num(min(dead, max(felled, zan_level(o["zl"]) + 5)))}
    text = turn_of(inv["id"], END[k])
    if boss in o["heroes"]:
        pair_ = face if fought and face in ("hold", "beat") else ""
        if pact(inv) == "end" and pair_ != "beat":
            bye = BYE_END[pair_ or ("stop" if k == "lose" and not go else k)]
        else:
            bye = (BYE_TIME if deal == "time" else BYE)[pair_ or k]
        text += "\n\n" + turn_of(inv["id"], bye, 7)
    elif fought and (chief_ := next((x for x in o["heroes"] if x in INV_LEADS), "")):
        text += "\n\n" + turn_of(inv["id"], CREW_BYE["lose" if not win else "fell" if chief_ in known else "up"], 7)
    if k == "lose":
        text += "\n\nMotorlar gumburlab, {don} qo'shini ko'prikdan shaharga oqib o'tdi."
    return "📖 " + tidy(text.format(**d)).replace(" \n", "\n").strip()


@db.whole
async def tick(bot, inv):
    """Vaqti kelgan bobni chiqaradi. Bot o'chib turgan bo'lsa, o'tib ketgan boblar tashlanadi, faqat oxirgisi chiqadi."""
    from . import clash, invasion
    from .invasion import opts_of
    from .ui import kb
    past = game.now() - inv["arrive_at"]
    s = await load(inv["id"])
    due = sum(past >= t for t in TIMES)
    if due <= s["n"]:
        return
    n = due - 1
    o = None
    if n >= SHUT:
        o = await outcome(inv["id"]) or await invasion.decide(inv)
    view = await clash.border(inv["id"], inv["fight"])
    if not s["n"]:
        s["plot"] = await plots.choose()            # bosqin oxirigacha o'zgarmaydi: bot qayta yonsa ham davomi chiqadi
    if o and o.get("face") is not None:
        view["face"] = o["face"]            # jang hisoblangan paytdagi juftlik: keyin darajasi oshsa ham hikoya natijaga zid bo'lmaydi
    d = await facts(inv, view, s, n) | {"seed": inv["id"], "plot": s.get("plot")}
    trio = opts_of(inv)["heroes"]
    d["hire"] = random.Random(inv["id"]).choice(hired(d)).format(trio=", ".join(f"<b>{heroes.name({'key': k})}</b>" for k in trio), **{k: d[k] for k in ("don", "city", "man", "lead", "wall", "back", "zl")}) if trio else ""
    title, text = tell(n, d, random.Random(inv["id"] * 100 + n), o)
    if SHUT < n < FOG and (line := toll(o, TIMES[n], view["gangs"])):
        text += f"\n\n{line}"
    if (await invasion.current() or {}).get("id") != inv["id"]:        # shu orada admin bekor qildi
        return
    s["who"] = {k: d[k] for k in ("chief", "h1", "solo", "gangs", "ours")} if d["ours"] else {}
    s["n"], s["log"] = due, (s["log"] + [[n + 1, title, text]])[-2:]
    await db.set_setting("saga", json.dumps(s))        # avval saqlanadi: xato bo'lsa ham bob ikki marta chiqmaydi
    await book.add("saga", iid=inv["id"], no=n + 1, title=title, text=text, city=inv["city"], don=inv["don"])
    post = f"📖 <b>{n + 1}-bob. {title}</b>\n\n{text}"
    await msg.group_post(bot, post, channel=False, quiet=n not in LOUD)
    if n == CALL:
        await msg.broadcast(bot, post, kb([[("🛡 Chegaraga odam yuborish", "inv")]]))


async def skip(inv):
    """Bob qayta-qayta chiqmadi: u tashlab ketiladi, hikoya keyingisidan davom etadi."""
    s = await load(inv["id"])
    s["n"] = sum(game.now() - inv["arrive_at"] >= t for t in TIMES)
    await db.set_setting("saga", json.dumps(s))


# ------------------------------------------------------------------ kitobga yozilmay qolgan bosqin

async def retell(inv, have=()) -> list:
    """Kitobga tushmagan (kitobdan oldingi) bosqinni bazada qolgan izlardan qayta yozadi: [(vaqti, turi, ma'lumoti)]. have — kitobda bor boblar.
    Kim qatnashgani, natija va qurbonlar yozuvlardan olinadi, bilib bo'lmaydigan sonlar aytilmaydi."""
    from .invasion import foe_units, men, opts_of, zan_level
    at, s = inv["arrive_at"], await load(inv["id"])
    if s["n"] and not s["log"]:
        s = {"id": inv["id"], "n": 0, "log": []}
    raw = await db.val("SELECT data FROM inv_undo WHERE inv_id=?", inv["id"])
    rec = json.loads(raw) if raw else None
    later = await db.val("SELECT MIN(arrive_at) FROM invasion WHERE id>? AND done=1 AND result!='off'", inv["id"]) or game.now() + 7200
    flow = await db.all("SELECT user_id, SUM(yout) y, SUM(xp) x FROM flow WHERE src='inv' AND hour>=? AND (hour=? OR hour<?) GROUP BY user_id ORDER BY x DESC, user_id",
                        at // 3600, at // 3600, later // 3600)
    fallen = [m[0] for m in rec["dead"]] if rec and rec["src"] == "live" else []
    ids = list(dict.fromkeys([u for u in s.get("duo") or []] + sorted(set(fallen), key=lambda u: -fallen.count(u)) + [r["user_id"] for r in flow if r["x"] > 0]))
    names = {p["user_id"]: p["gang"] for p in await db.all("SELECT user_id, gang FROM players")}
    ids, who = [u for u in ids if u in names], s.get("who") or {}
    many = "yuzlab" if len(fallen) >= 100 else "o'nlab"         # aniq soni saqlanmagan bo'lsa
    s["duo"] = [u for u in s.get("duo") or [] if u in names]
    if not ids and not (s["n"] == len(TIMES) and not who) and not flow:
        return []               # bu bosqindan hech qanday iz qolmagan
    win = inv["result"] == "win" or inv["result"] == "undone" and bool(ids) and not any(r["y"] > 0 for r in flow)
    place = {t: i + 1 for i, (t, _) in enumerate(OPEN + SEALED)} | {t: FOG + i + 1 for i, (t, _) in enumerate(PAIR)}        # eski hikoyada boblar kamroq edi: o'rni sarlavhasidan topiladi
    log_ = {place.get(title, n): (title, text) for n, title, text in s["log"]}
    face = ""
    if {t for t, _ in log_.values()} & ({t for t, _ in PAIR} - {t for t, _ in SEALED}):
        own = [h for h in await db.all("SELECT * FROM heroes") if h["user_id"] in ids]
        low = [max((heroes.level(h) for h in own if h["key"] == k), default=0) for k in ZAN_RIVALS]
        face = "beat" if win and min(low) > zan_level(opts_of(inv)["zl"]) else "hold"
    bare = lambda x: re.sub(r"<[^>]+>|[^\w\s'-]", "", x).strip()
    key = next((k for k in heroes.HEROES if s["duo"] and bare(who.get("h1", "")) == bare(heroes.name({"key": k}))), None)
    foe, sent = len(men(foe_units(inv, face))), int(re.sub(r"\D", "", str(who.get("ours", ""))) or 0)
    view = {"gangs": {u: (names[u], 0) for u in ids}, "sizes": [foe, sent or len(ids)], "face": face, "leads": {ids[0]: {"key": key}} if key and ids else {}}
    flat, out = {"trace": [[1, 1], [1, 1]], "skills": []}, []
    s.setdefault("late", 0)
    for n in range(len(TIMES)):
        if n + 1 in have:
            continue
        if n + 1 in log_:
            title, text = log_[n + 1]
        elif n == SHUT + 1 and ids and not s.get("plot"):             # qaysi skillar yongani saqlanmagan
            continue
        else:
            d = await facts(inv, view, s, n) | ({} if sent or not ids else {"ours": many}) | {"seed": inv["id"], "plot": s.get("plot"), "hire": "", "left": game.spell(max(0, INV_OPEN_SEC - TIMES[n]))} | {k: v for k, v in who.items() if v}
            keys = opts_of(inv)["heroes"]
            if keys:
                d["hire"] = random.Random(inv["id"]).choice(hired(d)).format(trio=", ".join(f"<b>{heroes.name({'key': k})}</b>" for k in keys), **{k: d[k] for k in ("don", "city", "man", "lead", "wall", "back", "zl")})
            title, text = tell(n, d, random.Random(inv["id"] * 100 + n), flat if n >= SHUT else None)
        out.append((at + TIMES[n], "saga", {"iid": inv["id"], "no": n + 1, "title": title, "text": text, "city": inv["city"], "don": inv["don"]}))
    if ids:
        who = {"chief": f"<b>{esc(names[ids[0]])}</b> sardori", "h1": f"<b>{esc(names[ids[0]])}</b> yigitlari", "solo": f"<b>{esc(names[ids[-1]])}</b>", "gangs": len(ids), "ours": many} | {k: v for k, v in who.items() if v}
    who = who if ids else {}
    dead = len(fallen) or None
    after = epilog(inv, win, dead or many, who, face).replace(many + " ta", many).split("\n", 1)[-1]
    out.append((at + max(INV_FIGHT_SEC, TIMES[-1] + 1), "inv", {"iid": inv["id"], "city": inv["city"], "don": inv["don"], "win": win, "ours": sent, "foe": foe, "dead": dead, "foe_dead": None,
                "top": [[names[u], None] for u in ids[:5]], "gangs": len(ids), "end": ending(inv, win, bool(ids), None, face, dead or foe, who), "epilog": after}))
    return out
