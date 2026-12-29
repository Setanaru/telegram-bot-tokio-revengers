"""🚶 Uchlik shaharda: Zankuro, Dogen va Kurogane bir soat ko'chada yuradi.

Har STROLL_EVERY daqiqada bitta to'daning personaji bilan mushtlashadi. Personaj yengiladi: STROLL_REST_H soat dam oladi va
STROLL_WEAK_DAYS kun ko'rsatkichlari pasayadi (heroes.stats). Odam, pul va ko'chaga tegilmaydi. Holati «stroll» sozlamasida, bot qayta yonsa davom etadi.
Avval bosqinda ko'ziga tushganlarni qidiradi (remember), ular tugasa duch kelganini. Uchlikning kuchi matnlarda aytilmaydi."""
import json
import math
import random

from . import book, db, game, heroes, msg
from .data import *  # noqa: F401,F403

esc = game.esc
Z, D, K = (f"<b>{heroes.name({'key': k})}</b>" for k in INV_TRIO)

# {h} — personaj, {g} — to'dasi, {n} — necha soniya turgani
SCENES = [
    ("Ramenxona", "Soat kech. Ramenxonada bitta bo'sh stol qolgan. {h} o'tirmoqchi edi, ro'parasiga {Z} o'tirdi.\n\n— Bu joy band, — dedi {h}.\n— Bilaman. Sen band qilib turibsan.\n\nKosadagi sho'rva sovimasidan hammasi tugadi. {Z} hisobni ikkalasi uchun to'ladi va chiqib ketdi."),
    ("Avtomat oldida", "{D} ichimlik avtomatini quchoqlab turibdi: tangasi tiqilib qolgan.\n\n— Yordam beraymi? — so'radi {h}.\n— Ber, — dedi {D}. — Faqat avval bir mushtlashamiz. Zerikdim.\n\n{h} urdi. {D} qimirlamadi. Avtomat esa zarbdan ikkita ichimlik tashladi.\n\n— Mana, foydang tegdi, — dedi {D} va bittasini uning yoniga qo'yib ketdi."),
    ("Ko'zgu", "Sartaroshxona ko'zgusida {h} o'zini ko'rdi. Orqasida yana birov turgan edi: {K}.\n\n— Soching yaxshi, — dedi {K}. — Zarbang-chi?\n\nKo'zguda buni sekin ko'rsa bo'lardi. Hayotda ulgurmadi."),
    ("Qizil chiroq", "Bo'm-bo'sh chorraha. Qizil chiroq yonib turibdi. {Z} kutyapti.\n\n— Mashina yo'q-ku, o'tavering, — kuldi {h}.\n— Qoida qoida, — dedi {Z}. — Yashil yonguncha vaqtimiz bor. Kel.\n\nYashil yondi. {Z} yo'lni kesib o'tdi. {h} esa piyodalar yo'lagida o'tirib, nafasini rostlayotgan edi."),
    ("Mushuk", "Tor ko'chada mushuk tashlandiq qutida miyovlayapti. {h} egildi, xuddi shu payt {D} ham.\n\n— Men birinchi ko'rdim, — dedi {h}.\n— Men birinchi eshitdim, — dedi {D}.\n\nBahsni odatdagidek hal qilishdi. Mushuk oxirida ikkalasini ham tashlab, devordan oshib ketdi."),
    ("Kutubxona", "— Jim! — dedi kutubxonachi. Shuning uchun ular jim urishdi.\n\n{h} javonlar orasidan chiqdi, {K} esa allaqachon orqasida edi. Birorta kitob tushmadi. Birorta ovoz chiqmadi.\n\nKetayotib, {K} kutubxonachiga ta'zim qildi va bitta kitobni muddatida qaytardi."),
    ("Telefon", "{h} telefonida gaplashib ketayotgan edi:\n\n— Yo'q, bugun tinchlik. Hech kim yo'q ko'chada...\n\n{Z} yonida to'xtadi va sabr bilan gapini tugatishini kutdi.\n\n— Tugatdingmi?\n— ...Keyin qo'ng'iroq qilaman, — dedi {h} go'shakka.\n\nKeyin qo'ng'iroq qila olmadi."),
    ("Lift", "Lift eshigi ochildi. Ichida {D}. Joy tor edi, juda tor.\n\n— Tepagami? — so'radi {h}.\n— Pastga, — dedi {D}.\n\nEshik yopildi. Uch qavat davomida lift chayqalib tushdi. Pastda faqat {D} chiqdi va ortiga o'girilib: «Tugmani o'zing bosasanmi?» dedi."),
    ("Bozor yopilganda", "Sotuvchilar rastalarni yig'yapti. {h} yo'lini to'sgan soyani ko'rdi: {K}.\n\n— Sen haqingda eshitganman, — dedi {K}.\n— Nima deyishadi?\n— Orqaga qaytmaydi deyishadi.\n\n{h} qaytmadi. Bor-yo'g'i yiqildi. {K} bir oz turib, uni devorga suyab qo'ydi: «To'g'ri aytishgan ekan»."),
    ("Yomg'ir", "Yomg'ir shovullab quyib yubordi. Bekat soyabonida ikki kishi: {h} va {Z}.\n\n— Avtobus qachon keladi? — so'radi {Z}.\n— O'n daqiqada.\n— Unda ulguramiz.\n\nAvtobus kelganda {Z} chiptasini ko'rsatib chiqdi. {h} keyingisini kutishga qaror qildi."),
    ("Basketbol maydoni", "{h} yolg'iz o'zi to'p tashlayotgan edi. To'p {D}ga borib tegdi va to'xtadi.\n\n— Uchta ochkogacha? — so'radi {D}.\n— Kel.\n\nBu basketbolga unchalik o'xshamadi. To'p oxirida halqaga tushdi, lekin buni kim tashlaganini hech kim bilmaydi."),
    ("Zinapoya", "Metro zinasi, yuz yigirmata pog'ona. Tepada {K}, pastda {h}.\n\n— Chiqasanmi yoki men tushaymi? — dedi {K}.\n— O'rtada uchrashamiz.\n\nO'rtada uchrashishdi. Keyin {h} pog'onalarni qaytadan sanab chiqdi. Beli bilan."),
    ("Surat", "Sayyoh ikkovidan suratga olib qo'yishni so'radi. {h} telefonni oldi, {Z} chetga o'tdi.\n\nSurat chiqdi. Orqa fonda {h} bilan {Z} bir-biriga tikilib turibdi.\n\nKeyingi suratda faqat {Z} tik turgan. Sayyoh ikkalasini ham saqlab qo'ydi."),
    ("Oxirgi poyezd", "Oxirgi poyezd ketib bo'ldi. Perronda {h} va {D} qoldi.\n\n— Piyoda ketasanmi? — so'radi {D}.\n— Sen-chi?\n— Men shoshmayman.\n\nSoat mili bir marta aylandi. {D} perrondan chiqib ketdi. {h} skameykada qoldi, ertalabki poyezdgacha."),
    ("Gulchi", "Gulchi qiz do'konini yopayotgan edi. {h} oxirgi guldastani so'radi. {K} ham.\n\n— Bittasi qoldi, — dedi qiz. — O'zaro kelishing.\n\nKelishishdi. Guldasta {K}da qoldi, lekin u bitta gulni sug'urib, yotgan {h}ning cho'ntagiga solib ketdi."),
    ("Eski devor", "{h} devorga to'dasining nomini yozayotgan edi: «{g}».\n\n— Imlo xatosi bor, — dedi orqadan {Z}.\n— Qayerida?\n\n{h} o'girildi. Xato yo'q edi, bu shunchaki hazil ekan. Uchlikning hazili og'ir bo'ladi."),
]
# bosqinda ko'zga tushgan personaj bilan sahna shu gap bilan tugaydi ({X} — sahnada urishgani)
RECALL = ["💭 Keyin {X} sheriklariga aytdi: «Ko'prikdagi o'sha edi. O'shanda vaqtim tugab qolgandi. Bugun <b>vaqtim bor edi</b>».",
          "💭 {X} cho'ntagidan ro'yxat olib, bitta ismni chizib qo'ydi: <b>{h}</b>. Ro'yxat bosqin kechasi yozilgan edi.",
          "💭 — Shumidi? — so'rashdi sheriklari.\n— Shu, — dedi {X}. — Ko'prikda yiqilib, <b>uch marta turgan</b>.",
          "💭 {h} endi tushundi: ko'prikdan keyin uni <b>unutishmagan</b> ekan.",
          "💭 — Bosqinda seni yaxshi ko'rolmagandim, chang ko'p edi, — degan edi {X}. — Bugun havo toza.",
          "💭 — Nega aynan men? — so'radi {h}.\n— Bosqinda shuncha odam ichida <b>seni eslab qoldim</b>, — dedi {X}. — Buni maqtov deb bil.",
          "💭 {X} yelkasidagi eski ko'kargan joyni ushlab qo'ydi. Buni ko'prikda aynan {h} qilgan edi.",
          "💭 — «Yana kel» degan eding chegarada, — dedi {X}. — <b>Keldim-ku.</b>",
          "💭 — Bugun sizni kim yolladi? — so'radi {h}.\n— Hech kim, — dedi {X}. — Bosqindan beri senga <b>qiziqib yurgandim</b>.",
          "💭 Ko'prikda {X} bir marta orqasiga o'girilgan edi. O'shanda nimaga qaraganini {h} <b>endi bildi</b>.",
          "💭 — O'sayapsan, — dedi {X}. — Ko'prikda bundan <b>tezroq yiqilgan</b> eding.",
          "💭 {X} ketayotib qo'l siltadi: «Keyingi bosqinda ham <b>o'sha joyda tur</b>. Seni qidirib yurmay»."]
OUTRO = ["— Ertaga ham kelasizmi? — so'radi bozorchi chol.\n— Kerak bo'lsa kelamiz, — dedi {Z}.",
         "{D} yelkasini ishqaladi. {K} soatiga qaradi. {Z} esa ortiga bir marta qaradi va jilmaydi: «Bu shaharda zerikmas ekansan»."]


async def now_on():
    s = json.loads(await db.get_setting("stroll") or "null")
    return s if s and s.get("on") else None


async def save(s) -> None:
    await db.set_setting("stroll", json.dumps(s))


@db.whole
async def begin(bot, end=0) -> str:
    """Uchlik shaharga chiqadi. Boshlanmasa, sababi qaytadi."""
    from . import invasion
    if await invasion.current():
        return "Hozir bosqin ketyapti: uchlik chegarada."
    ts, eyes = game.now(), await noticed()
    order = random.sample(range(len(SCENES)), len(SCENES))
    await save({"on": 1, "eyes": eyes, "talk": random.sample(range(len(RECALL)), len(RECALL)), "end": end or ts + STROLL_MIN * 60, "next": ts + 60, "order": order, "hit": [], "log": []})
    await msg.group_post(bot, f"🚶 <b>UCHLIK SHAHARDA!</b>\n\nKo'prik yonida uchta bayk to'xtadi. Bosqin yo'q, qo'shin yo'q. Faqat uch kishi: {Z}, {D} va {K}.\n\n"
                              + (f"— Bu safar bizni kim yolladi? — so'radi {D}.\n— Hech kim, — dedi {Z}. — Bosqinda ko'zimga tushganlar bor edi. <b>O'shalarni ko'rgani keldim.</b>\n\n{K} ro'yxatni ochdi.\n\n" if eyes
                                 else f"— Bir oz yuramiz, — dedi {Z}. — Kim duch kelsa, <b>o'shaning omadi</b>.\n\n")
                              + f"⏱ {game.left((end or ts + STROLL_MIN * 60) - ts)} shaharda bo'lishadi. Har {STROLL_EVERY} daqiqada bittasining personajini topishadi.\n"
                              f"🤕 Mushtlashgan personaj {STROLL_REST_H} soat dam oladi, {STROLL_WEAK_DAYS} kun ko'rsatkichlari −{round(STROLL_WEAK * 100)}%.", channel=False)
    return ""


async def remember(iid, leads) -> None:
    """Uchlik qatnashgan bosqin tugadi: kimlarning personaji ko'ziga tushgani eslab qolinadi. leads — {egasi: safdagi personaji}."""
    who = sorted(leads, key=lambda u: -leads[u].get("gain", 0))
    if who:
        await db.set_setting("stroll_eyes", json.dumps({"iid": iid, "who": [[u, leads[u]["hero"]["id"]] for u in who]}))


async def forget(iid) -> None:
    """Bosqin bekor qilindi: undagi tanishuv ham bo'lmagan bo'ladi."""
    if json.loads(await db.get_setting("stroll_eyes") or "{}").get("iid") == iid:
        await db.set_setting("stroll_eyes", "")


async def noticed() -> list:
    """[[egasi, personaji]] — oxirgi bosqinda eng ko'zga tushganlar, zo'ridan boshlab (personaji noma'lum bo'lsa 0)."""
    s = json.loads(await db.get_setting("stroll_eyes") or "null")
    if s:
        return s["who"]
    # eslab qolish qo'shilishidan oldingi bosqin: o'ljani ko'p olgan — ko'p kuch bilan turgan
    r = await db.one("SELECT u.data FROM inv_undo u JOIN invasion i ON i.id=u.inv_id WHERE i.result='win' ORDER BY i.id DESC LIMIT 1")
    got = json.loads(r["data"]).get("yuan", {}) if r else {}
    return [[int(u), 0] for u, y in sorted(got.items(), key=lambda x: -x[1]) if y > 0]


async def pick(s):
    """Navbatdagi personaj: uyda yoki (urush bo'lmasa) qo'riqda turgani. Avval bosqinda ko'zga tushganlar, keyin oxirgi 3 kunda o'ynaganlar.
    (personaj, tanishmi)"""
    st = "'home'" if await game.war_enabled() else "'home','guard'"
    rows = await db.all(f"SELECT h.*, p.gang, p.last_seen seen FROM heroes h JOIN players p ON p.user_id=h.user_id WHERE p.banned=0 AND h.status IN ({st}) "
                        "AND h.weak_until<=? AND h.user_id NOT IN (SELECT value FROM json_each(?))", game.now(), json.dumps(s["hit"]))
    mine = {}
    for h in rows:
        mine.setdefault(h["user_id"], []).append(h)
    known = [max(mine[u], key=lambda h: (h["id"] == hid, heroes.stats(h)["pw"])) for u, hid in s.get("eyes", []) if u in mine]
    if known:           # qolgan vaqtga yetadigan eng zo'rlari ichidan
        return random.choice(known[:max(1, (s["end"] - game.now()) // (STROLL_EVERY * 60) + 1)]), True
    live = [h for h in rows if (h["seen"] or 0) > game.now() - 3 * 86400]
    return (random.choice(live or rows) if rows else None), False


@db.whole
async def clash(bot, s) -> None:
    h, known = await pick(s)
    if not h:
        return
    ts = game.now()
    sec = max(4, round(6 + 12 * math.log10(max(1.0, heroes.stats(h)["pw"] / 100)) + random.uniform(-4, 9)))
    if not await db.change("UPDATE heroes SET status='rest', territory_id=NULL, attack_id=NULL, until=?, weak_until=? WHERE id=? AND status=?",
                           ts + STROLL_REST_H * 3600, ts + STROLL_WEAK_DAYS * 86400, h["id"], h["status"]):
        return
    title, text = SCENES[s["order"][len(s["log"]) % len(SCENES)]]
    name, gang = heroes.name(h), esc(h["gang"])
    if known:
        text += "\n\n" + RECALL[s["talk"][len(s["log"]) % len(RECALL)]].replace("{X}", next(x for x in ("{Z}", "{D}", "{K}") if x in text))
    text = text.format(h=f"<b>{name}</b>", g=gang, Z=Z, D=D, K=K)
    s["hit"].append(h["user_id"])
    s["log"].append([h["gang"], name, sec])
    await save(s)
    await msg.group_post(bot, f"🥊 <b>{title}</b>\n🏴 {gang} — {name}\n\n{text}\n\n⏱ {name} <b>{sec} soniya</b> turib berdi.", channel=False)
    from .ui import kb
    await msg.notify(bot, h["user_id"], f"🥊 <b>Personajingiz uchlikka duch keldi: {title}</b>\n\n{text}\n\n⏱ {name} <b>{sec} soniya</b> turib berdi.\n"
                                        f"🤕 {STROLL_REST_H} soat dam oladi" + (", ko'cha qo'rig'idan ham ketdi" if h["status"] == "guard" else "")
                                        + f".\n📉 {STROLL_WEAK_DAYS} kun ko'rsatkichlari −{round(STROLL_WEAK * 100)}%, keyin o'zi tiklanadi.", kb([[("🦸 Personajim", f"hx:v:{h['id']}")]]))


async def write(s, at=None) -> None:
    """Sayr mavsum komiksiga bitta bob bo'lib yoziladi."""
    top = sorted(s["log"], key=lambda x: -x[2])
    if not top:
        return
    from .nights import bare as plain
    parts = ["O'sha oqshom ko'prik yonida uchta bayk to'xtadi. Qo'shin yo'q edi, bayroq ham. Faqat uch kishi. Biri cho'ntagidan ro'yxat oldi: unda bosqin kechasi ko'ziga tushganlarning ismi bor edi."]
    for i, (g, n, t) in enumerate(s["log"][:3]):
        parts += plain(SCENES[s["order"][i % len(SCENES)]][1].format(h=n, g=g, Z=Z, D=D, K=K)).split("\n")
        parts.append(f"{plain(n)} ({g}) {t} soniya turib berdi.")
    if len(top) > 3:
        parts.append("O'sha kecha yana ular bilan uchrashganlar: " + ", ".join(f"{g} — {t} soniya" for g, n, t in s["log"][3:]) + ".")
    parts.append(f"Eng uzoq turgan — {plain(top[0][1])}, {top[0][0]}: {top[0][2]} soniya. Bu ko'pmi? Oshxonamga kirgan hamma shuni so'radi. Men esa bitta narsani bilaman: ular buni ham ro'yxatga yozib ketishdi.")
    await book.add("night", at, head="Ro'yxatdagi ismlar", sub="Uchlik shaharda", art="alley", big=1, gang=top[0][0], foe="Zankuro", parts=[p for p in parts if p])


async def startup(bot) -> None:
    """Komiks bobi qo'shilishidan oldin tugagan sayr ham kitobga tushadi."""
    s = json.loads(await db.get_setting("stroll") or "null")
    if s and not s["on"] and s["log"] and not s.get("book"):
        await save(s | {"book": 1})
        await write(s, s["end"])


@db.whole
async def finish(bot, s) -> None:
    s |= {"on": 0, "book": 1}
    await save(s)
    await write(s)
    top = sorted(s["log"], key=lambda x: -x[2])
    lines = "\n".join(f"{i}. {esc(g)} — {n}: {t} soniya" for i, (g, n, t) in enumerate(top, 1))
    await msg.group_post(bot, "🚶 <b>Uchlik shahardan ketdi</b>\n\n" + random.choice(OUTRO).format(Z=Z, D=D, K=K)
                         + (f"\n\n🏅 <b>Kun qahramoni: {esc(top[0][0])}, {top[0][1]}</b> — {top[0][2]} soniya turib berdi!\n\n🥊 <b>Duch kelganlar:</b>\n{lines}" if top
                            else "\n\nBugun hech kimga duch kelishmadi."), channel=False)


async def tick(bot) -> None:
    ts, s = game.now(), await now_on()
    if not s:
        if STROLL_AUTO[0] <= ts < STROLL_AUTO[1] - STROLL_EVERY * 60 and not await db.get_setting("stroll_auto"):
            await db.set_setting("stroll_auto", 1)
            await begin(bot, STROLL_AUTO[1])
        return
    from . import invasion
    if await invasion.current():            # chegaraga ketishdi
        await finish(bot, s)
        return
    if ts >= s["next"] and s["next"] <= s["end"]:
        s["next"] = max(s["next"] + STROLL_EVERY * 60, ts + 60)
        await save(s)
        await db.each("uchlik", [{"id": s["next"]}], lambda r: clash(bot, s))
    if ts >= s["end"]:
        s = await now_on()
        await db.each("uchlik ketdi", [{"id": s["end"]}], lambda r: finish(bot, s), lambda r: save(s | {"on": 0}))
