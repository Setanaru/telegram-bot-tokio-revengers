"""📡 Jang jurnali: chegaradagi 1 soatlik jangda har daqiqada nima bo'layotgani, soati bilan.

Kelgan to'dalar, yiqilganlar soni va yongan skillar haqiqiy: bazadan va hisoblangan jangdan olinadi. Qolgan satrlar — manzara, ularda son aytilmaydi.
Chang qoplagach (saga.FOG) hech qanday son chiqmaydi: kim yutayotgani jang tugaguncha sir.
settings.front = {"id": bosqin, "m": oxirgi yozilgan daqiqa, "log": [[vaqti, matn]], "at": {to'da: joyi}, "n": {to'da: odami}, "down": {to'da: yiqilgani}, "who": [personaj raqamlari]}"""
import json
import random

from . import db, game, heroes, msg, saga
from .data import *  # noqa: F401,F403
from .progress import local

esc, num = game.esc, game.num
PLACES = (("🌉", "Katta ko'prik"), ("🚇", "Eski tunnel"), ("🌊", "Daryo bo'yi"), ("🏭", "Omborlar"), ("🚉", "Temir yo'l"))
SHOW = 4                # jonli xabarda oxirgi shuncha satr
PAGE = 20               # jurnal sahifasida shuncha satr
SHUT_MIN, FOG_MIN, SKILL_TO = INV_OPEN_SEC // 60, saga.TIMES[saga.FOG] // 60, saga.TIMES[saga.LEAVE] // 60

# {g} — shu joydagi haqiqiy to'da, {p} — joy, {don} — bosqinchi Don, {city} — uning shahri, {x} — dushman personaji
OPEN = (
    "{g} ag'darilgan yuk mashinasini to'siq qilib oldi. Dushman uni aylanib o'tishga majbur.",
    "{city} yigitlari zanjirlarini aylantirib yaqinlashdi. {g} bir qadam ham chekinmadi.",
    "{g} sardori yelkasidagi kurtkani yechib, yerga tashladi: «Shu chiziqdan hech kim o'tmaydi».",
    "{don} odamlari tutun tashladi. {g} yigitlari yenglarini og'ziga bosib, safni ushlab turibdi.",
    "{g}ning eng yosh yigiti birinchi marta jangda. Yonidagilar uni o'rtaga olib, yelka tutdi.",
    "Dushman yon tomondan o'tmoqchi edi, {g} ularni tor yo'lakda kutib oldi.",
    "{x} uzoqdan {g} safini kuzatyapti. Hali qo'l ko'targani yo'q.",
    "{x} oldingi safga chiqdi. {city} tomondan baqiriq ko'tarildi.",
    "{g} mototsikllarini qator tizib, chirog'ini dushman ko'ziga to'g'riladi.",
    "Ikki tomon bir-biriga gugurt donasidek yaqin. {g}dan kimdir kuldi: «Qo'rqyapsizmi?»",
    "{g} yigitlari qo'llariga bint o'rab, navbat almashyapti: charchagani orqaga, dam olgani oldinga.",
    "{city} bayrog'i yerga tushib ketdi. Uni {g} yigitlaridan biri ko'tarib, devorga osib qo'ydi.",
    "{don} ovoz kuchaytirgichdan taslim bo'lishni talab qildi. {g} javoban motorlarini gurillatdi.",
    "{g} qadimgi Toman qichqirig'ini boshladi, butun saf jo'r bo'ldi.",
    "Dushman toshlar yog'dirdi. {g} eshik taxtalarini qalqon qilib ko'tardi.",
    "{g} ikki guruhga bo'lindi: biri chekingandek qildi, ikkinchisi pistirmada qoldi.",
    "Chiroqlar o'chdi. {g} yigitlari bir-birini ovozidan tanib, safni yo'qotmadi.",
    "{x} bitta qo'li bilan temir panjarani egib qo'ydi. {g} yigitlari bir-biriga qarab oldi.",
    "{g} yaralangan do'stini yelkasida orqaga olib chiqdi va yana qaytdi.",
    "Keksa do'kondor {g} yigitlariga suv tarqatyapti: «Ichinglar, bu kecha uzun bo'ladi».",
    "{city} saflari uch marta hujumga o'tdi va uch marta to'xtadi. {g} nafasini rostlayapti.",
    "{g} arqon tortib qo'ygan ekan: dushmanning birinchi qatori qoqilib ketdi.",
    "{don} yangi guruhni shu tomonga burdi. {g} sardori buni ko'rdi va indamay mushtini siqdi.",
    "Devordagi eski yozuv: «Bu yerda do'stlar turgan». {g} shu devorga suyanib jang qilyapti.",
    "{g} va yonidagi to'da orasida bo'shliq ochildi. Uni bir necha yigit o'z gavdasi bilan yopdi.",
    "{x} bitta gap aytdi: «Zerikarli». {g} yigitlari bu gapni unutmaydi.",
    "Shamol kuchaydi, tutun dushman tomonga ketdi. {g} fursatni qo'ldan bermadi.",
    "{g} sardorining kaltagi sindi. U parchasini tashladi va mushtini ko'tardi.",
    "Bir lahza hamma jim qoldi, keyin ikki saf yana to'qnashdi. Eng oldinda {g}.",
    "{city}dan kelgan ikki yigit {g} safi oldida ikkilanib to'xtadi. Orqasidan {don}ning baqirig'i eshitildi.",
)
STAND = ("{g} safni qayta yig'di: yelkama-yelka, orada bitta ham bo'sh joy yo'q.", "{g} yigitlari qasam ichdi: bu yerdan faqat birga ketadi.",
         "{don}ning yangi to'lqini {g}ga urildi. Zarba ovozi uzoqdagi uylargacha yetdi.", "{g} bir qadam orqaga, keyin ikki qadam oldinga. Yer tishlab kurashyapti.",
         "{city} yigitlari charchoqni yashirolmay qoldi, {g} ham. Endi kim ko'proq chidasa.", "{g} sardori ovozini yo'qotdi: endi buyruqni qo'li bilan beryapti.",
         "Kimdir yiqilgan do'stining kurtkasini {g} bayrog'i yoniga ilib qo'ydi.", "{g} yigitlari yiqilganlarni orqaga tortib, o'rniga o'zi turyapti.",
         "Dushman eng zich joydan yormoqchi: {g} aynan o'sha yerda turibdi.", "{g}dan biri kulib yubordi: «Ertaga bu haqda nevaralarimga aytaman».",
         "{city} zanjirlari jarangladi, {g} ularni qo'li bilan ushlab, o'ziga tortdi.", "{g} motor moyini yo'lga to'kdi: dushman mototsikllari sirg'alib ketyapti.")
# {k} — oxirgi aytilganidan beri yiqilganlar, {up} — hozir oyoqda turganlar
LOSS = ("{p}: {g} safidan {k} yiqildi, {up} tasi oyoqda", "{g} {k}ni yo'qotdi. Qolgan {up} tasi safni yopdi", "{p}da og'ir daqiqalar: {g}dan {k} yiqildi, {up} tasi hali urishyapti",
        "{g} yigitlari {k}ni orqaga olib chiqdi. Oyoqda {up} tasi qoldi", "Dushman {g}ga bosim qildi: {k} yiqildi, {up} tasi joyidan jilmadi")
SKILL = ("🔥 <b>{h}</b> «{s}» skilli bilan oldinga otildi. Atrofidagilar ikki tomonga yoyildi.", "🔥 «{s}»! Bu <b>{h}</b>. Butun chegara shu tomonga qaradi.",
         "🔥 <b>{h}</b> «{s}» skillini ishga soldi: jang ovozi bir lahza tindi.")
FOG = ("Hech narsa ko'rinmayapti. Faqat zarbalar ovozi.", "Kimdir do'stining ismini chaqiryapti. Javob kelmayapti... mana, keldi!", "Chang ichida bitta chiroq yondi va o'chdi.",
       "Ikki soya bir-biriga suyanib qoldi. Qaysi tomondanligi bilinmaydi.", "Motor gurillashi yaqinlashdi, keyin birdan jimlik.", "Uzoqdan qichqiriq: «Turinglar! Hali tugamadi!»",
       "Kaltak yerga tushgan ovoz. Uni hech kim ko'tarmadi.", "Chang orasidan qon tomchilagan kepka dumalab chiqdi.", "Hamma bitta tomonga yugurdi. Qayerga, noma'lum.",
       "Shahar derazalarida chiroqlar yonyapti: Tokio uxlamayapti.", "Kimdir bayroq ko'taryapti. Chang uni yana yutib yubordi.", "Zarbalar siyraklashdi. Hammasi shu daqiqalarda hal bo'ladi.")
# Zankuroning yakkama-yakka janglari: {z} — u, {h} — personajimiz. Boshlanishi, qiynalishi, yiqilishi
DUEL = (
    ("{z} qo'shinni yorib o'tib, to'g'ri <b>{h}</b> ({g}) oldida to'xtadi: «Sen. Boshqalar chetga chiqsin».", "{h} uchinchi zarbani ham turib oldi va javob qaytardi! {z} birinchi marta <b>bir qadam orqaga</b> tisarildi.",
     "{z} nafasini rostladi: «Yaxshi urishding. Shuning uchun tez tugataman». <b>{h}</b> ({g}) yiqildi va o'rnidan turmadi. Do'stlari uni orqaga olib chiqyapti."),
    ("<b>{h}</b> ({g}) o'zi chaqirdi: «{z}! Men bilan urish!» Atrofda doira ochildi.", "{z} yengini shimarib, <b>ikkala qo'lini</b> ishga soldi. {h} uni yelkasidan ushlab, yerga bosdi! Saflar hayqiryapti.",
     "Eng oxirgi zarbani hech kim ko'rmadi. {z} labidagi qonni artib ketdi, <b>{h}</b> ({g}) esa jim yotibdi. Uni kurtkaga o'rab olib ketishdi."),
    ("{z} do'stini himoya qilayotgan <b>{h}</b> ({g}) yo'lini to'sdi. Ikkalasi ham gapirmadi.", "Bir daqiqadan beri hech biri yon bermayapti. {z}ning kurtkasi yirtildi, nafasi og'irlashdi: u <b>terlayapti</b>.",
     "<b>{h}</b> ({g}) tik turgan holida ko'zini yumdi. {z} uni yiqilishidan oldin ushlab qoldi va sekin yerga yotqizdi: «Seni eslab qolaman»."),
    ("<b>{h}</b> ({g}) motori bilan {z} ustiga haydadi. U chetga chiqmadi, rulni qo'li bilan to'xtatdi.", "{h} uni bilagidan jarohatladi. {z} bintini tishi bilan bog'ladi: «Anchadan beri bunaqasi bo'lmagan edi».",
     "{z}ga bu jang qimmatga tushdi: chap qo'li osilib qoldi. Lekin <b>{h}</b> ({g}) endi turmaydi. Uning kepkasini safdoshi oldi."),
    ("{z} olomon ichidan <b>{h}</b>ni ({g}) tanladi. Yo'lidagi temir to'siqlar karton qutidek uchib ketdi.", "{h} uni devorga urdi, devordan g'isht ko'chdi! {z} bir tizzasiga cho'kdi va <b>kuldi</b>.",
     "Ikkalasi bir vaqtda urdi. Biri turib qoldi. <b>{h}</b> ({g}) yiqildi, {z} esa uning yonidan oqsab ketdi."),
)
EMPTY = ("Hech kim yo'q. {don} odamlari bemalol o'tib turibdi.", "Bo'sh to'siqlar shamolda g'ijirlayapti.", "{city} yigitlari bo'sh postda suratga tushyapti.", "Uzoqda bitta it hurdi. Boshqa qarshilik yo'q.",
         "{don} soatiga qaradi: «Tokio shu edimi?»", "Ko'cha chiroqlari bittalab o'chyapti.", "Dushman mototsikllari qator bo'lib o'tyapti.", "Devordagi Toman yozuvi ustidan {city} nomi yozildi.")


async def load(iid) -> dict:
    s = json.loads(await db.get_setting("front") or "{}")
    return s if s.get("id") == iid else {"id": iid, "m": 0, "log": [], "at": {}, "n": {}, "down": {}, "who": []}


def place(i) -> str:
    return f"{PLACES[i][0]} {PLACES[i][1]}"


def settle(s, gangs) -> None:
    """Yangi kelgan to'da eng kam odam turgan joyga boradi va oxirigacha o'sha yerda qoladi."""
    for u, (_, n) in gangs.items():
        if str(u) not in s["at"]:
            crowd = [sum(k for v, (_, k) in gangs.items() if s["at"].get(str(v)) == i) for i in range(len(PLACES))]
            s["at"][str(u)] = crowd.index(min(crowd))


def pick(texts, iid, k):
    """Bitta bosqinda satrlar hammasi bir martadan chiqquncha takrorlanmaydi."""
    return random.Random(iid).sample(texts, len(texts))[k % len(texts)]


def duel(o, m, gangs) -> str:
    """Zankuroning janglari: kim bilan urishgani va kim yiqilgani hisoblangan jangdan olinadi. Hammasi chang qoplagunicha, uchlik ketishidan oldin tugaydi."""
    who = (o or {}).get("slay") or ()
    step = (SKILL_TO - SHUT_MIN - 2) // max(4, len(who))
    j, k = divmod(m - SHUT_MIN - 2, step) if m >= SHUT_MIN + 2 else (len(who), 0)
    part = {0: 0, step // 2: 1, step - 1: 2}.get(k)
    if step < 3:
        part = k * 2
    if j >= len(who) or part is None:
        return ""
    _, key, uid = who[j]
    return "⚔️ " + saga.tidy(DUEL[(o["id"] + j) % len(DUEL)][part].format(z=heroes.name({"key": INV_TRIO[0]}), h=heroes.name({"key": key}), g=esc(gangs[uid][0]) if uid in gangs else "Tokio"))


def minute(inv, m, view, o, s, keys) -> list:
    """m-daqiqada yoziladigan satrlar. view — clash.border() holati, o — hisoblangan jang, keys — jangdagi dushman personajlari."""
    iid, gangs, rng = inv["id"], view["gangs"], random.Random(inv["id"] * 1000 + m)
    names = {"don": f"<b>{esc(inv['don'])}</b>", "city": esc(inv["city"])}
    out, g = [], lambda u: f"<b>{esc(gangs[u][0])}</b>"
    settle(s, gangs)
    if not gangs:
        return [f"{PLACES[m % len(PLACES)][0]} " + pick(EMPTY, iid, m).format(**names)] if m % 2 else []
    if m <= SHUT_MIN:           # kim keldi, kim odam qo'shdi
        fresh = [(u, n - s["n"].get(str(u), 0), str(u) in s["n"]) for u, (_, n) in gangs.items() if n > s["n"].get(str(u), 0)]
        for u, k, was in sorted(fresh, key=lambda x: -x[1])[:3]:
            out.append(f"{PLACES[s['at'][str(u)]][0]} " + (f"{g(u)}ga yana <b>{num(k)} kishi</b> yetib keldi" if was else f"{g(u)} <b>{num(k)} kishi</b> bilan keldi va {PLACES[s['at'][str(u)]][1].lower()}da joy oldi"))
        if len(fresh) > 3:
            out.append(f"🏍 Yana {len(fresh) - 3} ta to'da safga qo'shildi: jami {num(sum(k for _, k, _ in fresh))} kishi")
        for u, h in view["heads"]:
            if h["id"] not in s["who"] and u in gangs:
                s["who"].append(h["id"])
                out.append(f"🦸 {heroes.name(h)} ({g(u)}) oldingi safga chiqdi")
        out = out[:5]
    s["n"] = {str(u): n for u, (_, n) in gangs.items()}
    if m == SHUT_MIN:
        return out + [f"🔒 <b>Chegara yopildi.</b> {len(gangs)} ta to'da, {num(sum(n for _, n in gangs.values()))} kishi. Endi faqat oldinga."]
    if m == SHUT_MIN - 5:
        out.append("🚧 Chegara yopilishiga <b>5 daqiqa</b> qoldi. Yordam yuborishning oxirgi fursati!")
    if m >= FOG_MIN:
        return ["🌫 " + pick(FOG, iid, m - FOG_MIN)]
    if m > SHUT_MIN:            # haqiqiy yo'qotishlar
        down = {u: n for u, n in saga.fallen(o, m * 60).items() if u in gangs}
        new = {u: n - s["down"].get(str(u), 0) for u, n in down.items() if n > s["down"].get(str(u), 0)}       # oxirgi aytilganidan beri
        for u in sorted(new, key=lambda u: -new[u])[:1 + (len(gangs) > 20)]:
            s["down"][str(u)] = down[u]
            out.append("🩸 " + rng.choice(LOSS).format(p=PLACES[s["at"][str(u)]][1], g=g(u), k=f"<b>{num(new[u])} kishi</b>", up=num(gangs[u][1] - down[u])))
        if m % 5 == 0 and down:
            out.append(f"📊 Shu paytgacha jami <b>{num(sum(down.values()))} kishi</b> yiqildi, {num(sum(n for _, n in gangs.values()) - sum(down.values()))} tasi oyoqda.")
        j = (m - SHUT_MIN - 4) // 2
        gone = {x[1] for x in (o or {}).get("slay") or ()}
        fired = [x for i, x in (o or {}).get("skills", ()) if x not in gone]
        if m % 2 == 0 and 0 <= j < len(fired) and m < SKILL_TO:
            out.append(rng.choice(SKILL).format(h=heroes.name({"key": fired[j]}), s=HERO_SKILLS[fired[j]][0]))
        if x := duel(o, m, gangs):
            return out + [x]
        if len(out) >= 3:
            return out
    u = list(gangs)[(m + iid) % len(gangs)]         # navbat bilan: hamma to'da ko'rinsin
    texts = [t for t in (OPEN if m < SHUT_MIN else STAND) if keys or "{x}" not in t]
    i = s["at"][str(u)]
    return out + [f"{PLACES[i][0]} " + pick(texts, iid, m).format(g=g(u), x=heroes.name({"key": rng.choice(keys)}) if keys else "", **names)]


@db.whole
async def tick(bot, inv) -> None:
    """Har daqiqada bir marta yozadi. Bot o'chib turgan bo'lsa, o'tgan daqiqalar tashlab ketiladi."""
    from . import clash, invasion
    m, s = (game.now() - inv["arrive_at"]) // 60, await load(inv["id"])
    if m <= s["m"] or m >= INV_FIGHT_SEC // 60:
        return
    o = await saga.outcome(inv["id"])
    if m >= SHUT_MIN and not o and await db.val("SELECT 1 FROM members WHERE status='border' AND invasion_id=? LIMIT 1", inv["id"]):       # jang hali hisoblanmagan: keyingi aylanishda yoziladi
        return
    view = await clash.border(inv["id"], inv["fight"])
    keys = [] if await invasion.left(inv) else list(invasion.opts_of(inv)["heroes"])
    at, new = f"{local(game.now()):%H:%M}", minute(inv, m, view, o, s, keys)
    s["log"] += [[at, x] for x in new]
    s["m"] = m
    await db.set_setting("front", json.dumps(s, ensure_ascii=False))
    for x in new:
        if x.startswith("⚔️"):          # Zankuroning yakkama-yakka jangini guruh ham ko'radi
            await msg.group_post(bot, f"<b>{at}</b> {x}", channel=False, quiet=True)


async def skip(inv) -> None:
    s = await load(inv["id"])
    s["m"] = (game.now() - inv["arrive_at"]) // 60
    await db.set_setting("front", json.dumps(s, ensure_ascii=False))


def lines(s, k=SHOW) -> list:
    return [f"<b>{at}</b> {x}" for at, x in s["log"][-k:]]


async def page(inv, back=0) -> tuple:
    """Jang xaritasi va jurnali. back — nechta sahifa oldingisi. (matn, oldingi sahifa bormi)"""
    from . import clash
    s, view = await load(inv["id"]), await clash.border(inv["id"], inv["fight"])
    settle(s, view["gangs"])
    dust, rows = saga.foggy(inv), []
    for i in range(len(PLACES)):
        here = [u for u in view["gangs"] if s["at"][str(u)] == i]
        n, down = sum(view["gangs"][u][1] for u in here), sum(view["down"].get(u, 0) for u in here)
        rows.append(f"{place(i)}: " + (f"{len(here)} ta to'da, <b>{num(n)} kishi</b>" + (f", {num(down)} tasi yiqildi" if down and not dust else "") + f"\n      Eng kattasi: {esc(view['gangs'][here[0]][0])}" if here else "⚠️ hech kim yo'q"))
    end = len(s["log"]) - back * PAGE
    log_ = [f"<b>{at}</b> {x}" for at, x in s["log"][max(0, end - PAGE):max(0, end)]]
    return ("🗺 <b>Jang xaritasi</b>\n\n" + "\n".join(rows) + (f"\n\n{saga.DUST}" if dust else "") + "\n\n📡 <b>Jang jurnali</b>\n\n" + ("\n".join(log_) or "Jang endi boshlandi, birinchi xabarlar bir daqiqada keladi."), end > PAGE)
