"""🐍 Kisaki: kuchli sardorlarga yashirincha yordam berib, ularni Donga qarshi qo'yadi, oxirida taxtni o'zi egallaydi.

Bosqichlar (settings.kisaki → stage):
offer — kuchlilarga taklif, rozilarga uch marta odam va pul; ready — urush kutilyapti; strike — Don hududlariga bir vaqtda hujum;
crowned — Don yiqildi, xiyonatga oz qoldi; throne — Kisaki Shibuya chorrahasida. O'yinchilar uni jangda haydaguncha turadi.
Kisaki bergan odam — members.secret=1: jangda boshqalar qatori, lekin reyting, mavsum ochkosi va profildagi kuchda sanalmaydi, oziq yemaydi."""
import json
import random

from . import book, db, game, heroes, msg
from .config import ADMIN_IDS
from .data import *  # noqa: F401,F403

now, esc, money, num = game.now, game.esc, game.money, game.num
WHO = "🐍 <b>Kisaki</b>"
OPTS = {"most": (3, 5, 8), "men": (30, 60, 120), "yuan": (1500, 3000, 6000)}


async def state():
    return json.loads(await db.get_setting("kisaki") or "null")


async def save(s):
    await db.set_setting("kisaki", json.dumps(s) if s else "")


async def opts() -> dict:
    d = json.loads(await db.get_setting("kisaki_set") or "{}")
    return {k: d[k] if d.get(k) in v else v[1] for k, v in OPTS.items()}


async def deal(uid):
    return await db.one("SELECT * FROM kisaki_deals WHERE user_id=?", uid)


async def partners() -> list:
    """Bitim tuzganlar, uydagi kuchi bo'yicha (Kisaki odamlari ham kiradi)."""
    return await db.all(f"SELECT d.*, p.gang, p.name, p.username, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=d.user_id AND m.status='home') pw "
                        "FROM kisaki_deals d JOIN players p ON p.user_id=d.user_id WHERE d.state='in' AND p.banned=0 ORDER BY pw DESC, d.user_id")


async def candidates(n) -> list:
    """Dondan tashqari eng kuchli faol sardorlar, hali taklif olmaganlari."""
    return await db.all(f"SELECT p.user_id, p.gang, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0) pw FROM players p "
                        "WHERE p.banned=0 AND p.last_seen>? AND p.user_id IS NOT ? AND NOT EXISTS(SELECT 1 FROM kisaki_deals d WHERE d.user_id=p.user_id) "
                        "ORDER BY pw DESC, p.xp DESC, p.user_id LIMIT ?", now() - KIS_ACTIVE_DAYS * 86400, (await game.get_hq())["owner_id"], n)


async def ordered(uid, tid) -> bool:
    """Kisaki shu odamga shu ko'chani urishni buyurganmi (hududi to'la bo'lsa ham hujum qila oladi)."""
    return bool(await db.val("SELECT 1 FROM kisaki_jobs WHERE user_id=? AND territory_id=? AND sent>0", uid, tid))


async def mask(uid, t) -> str:
    """Kisaki rejasi bo'yicha Donga hujum qilayotgan sherikning soxta to'da nomi ('' — oddiy hujum)."""
    s = await state()
    if not s or s["stage"] != "strike" or t["owner_id"] != s["don"]:
        return ""
    return await db.val("SELECT alias FROM kisaki_deals WHERE user_id=? AND state='in'", uid) or ""


async def new_masks():
    """Har zarbadan oldin sheriklarga yangi soxta nom: oldingisi ham, haqiqiy to'daniki ham takrorlanmaydi."""
    busy = {r["gang"].lower() for r in await db.all("SELECT gang FROM players")} | {r["alias"].lower() for r in await db.all("SELECT alias FROM kisaki_deals")}
    crew = await partners()
    names = random.sample(KIS_MASKS, len(KIS_MASKS))
    names.sort(key=lambda n: n.lower() in busy)
    for d, name in zip(crew, names):
        await db.run("UPDATE kisaki_deals SET alias=? WHERE user_id=?", name, d["user_id"])


async def tell_admins(bot, text):
    from .ui import kb
    for a in ADMIN_IDS:
        await game.notify(bot, a, f"🐍 <b>Kisaki</b> (faqat admin ko'radi)\n\n{text}", kb([[("🐍 Kisaki", "adm_kis"), ("🛠 Admin panel", "adm")]]))


# ------------------------------------------------------------------ taklif va bitim
async def start(bot) -> str:
    """Hikoyani boshlaydi. Boshlab bo'lmasa — sababi."""
    hq = await game.get_hq()
    if await state():
        return "Kisaki hikoyasi allaqachon ketyapti."
    if not hq["owner_id"]:
        return "Avval Tokioda Don bo'lishi kerak: Kisaki aynan uni qulatadi."
    if not await candidates(1):
        return "Dondan tashqari faol sardor topilmadi."
    await wipe()
    await save(await opts() | {"stage": "offer", "at": now(), "tries": 0, "war": 0})
    await invite(bot, await state())
    return ""


async def wipe():
    for t in ("kisaki_deals", "kisaki_jobs"):
        await db.run(f"DELETE FROM {t}")
    await save(None)


async def invite(bot, s) -> int:
    """Bo'sh joylar sonidan ikki barobar ko'p odamga taklif turadi. Kutilayotgan takliflar sonini qaytaradi."""
    from .ui import kb
    have = {r["state"]: r["c"] for r in await db.all("SELECT state, COUNT(*) c FROM kisaki_deals GROUP BY state")}
    need, wait = 2 * (s["most"] - have.get("in", 0)), have.get("offer", 0)
    for c in await candidates(max(0, need - wait)) if need > wait else []:
        await db.run("INSERT INTO kisaki_deals(user_id, state, at) VALUES(?,'offer',?)", c["user_id"], now())
        wait += 1
        await game.notify(bot, c["user_id"],
                          f"{WHO}\n\n<i>Notanish raqamdan xabar keldi.</i>\n\n— <b>{esc(c['gang'])}</b>... Seni anchadan beri kuzataman. Tokiodagi <b>eng kuchli</b> bo'lishni istaysanmi?\n\n"
                          "Men senga yordam beraman: odam ham, pul ham topiladi. Lekin bu gap ikkimizning oramizda qoladi. <b>Hech kimga aytma.</b>",
                          kb([[("🤝 Roziman", "kis:yes"), ("🤔 Evaziga nima?", "kis:why")], [("✋ Yo'q", "kis:no")]]))
    return wait


async def answer(bot, uid, yes) -> str:
    """O'yinchining javobi. Kisakining gapini qaytaradi."""
    s, d = await state(), await deal(uid)
    late = f"{WHO}\n\n— Kech qolding. Men ikki marta taklif qilmayman."
    if not s or not d:
        return late
    if d["state"] == "in":
        return f"{WHO}\n\n— Biz allaqachon kelishganmiz. Kut, o'zim yozaman."
    if s["stage"] != "offer" or d["state"] != "offer":
        return late
    if not yes:
        await db.run("UPDATE kisaki_deals SET state='no' WHERE user_id=? AND state='offer'", uid)
        return f"{WHO}\n\n— Afsus. Demak, boshqa birov eng kuchli bo'ladi. Bu suhbat bo'lmagan."
    if (await game.get_hq())["owner_id"] == uid:
        return late
    # joy cheklangan: ikki kishi bir vaqtda bossa ham ortiqchasi kirmaydi
    if not await db.change("UPDATE kisaki_deals SET state='in', at=? WHERE user_id=? AND state='offer' AND (SELECT COUNT(*) FROM kisaki_deals WHERE state='in')<?", now(), uid, s["most"]):
        return late
    await ship(bot, s, await deal(uid))
    p, n = await game.get_player(uid), await db.val("SELECT COUNT(*) FROM kisaki_deals WHERE state='in'")
    await tell_admins(bot, f"🤝 <b>{esc(p['gang'])}</b> ({esc(p['name'])}" + (f", @{esc(p['username'])}" if p["username"] else "") + f") bitimga rozi bo'ldi. Sheriklar: {n}/{s['most']}")
    if await db.val("SELECT COUNT(*) FROM kisaki_deals WHERE state='in'") >= s["most"]:
        await db.run("UPDATE kisaki_deals SET state='late' WHERE state='offer'")
    return (f"{WHO}\n\n— To'g'ri tanlov. Ko'chadagi mayda bezorilar mening gapimni eshitadi, endi ular senga ishlaydi. Birinchi guruh yo'lga chiqdi.\n\n"
            "Esingda tut: <b>bitimdan qaytish yo'q.</b> Vaqti kelganda buyruqni bajarmasang, odamlaringni o'zim olib chiqaman.\n\n"
            "Ularni men boqaman, reytingda ham ko'rinmaydi: <b>hech kim kuchingni bilmasin</b>. Yana yozaman.")


@db.tagged("kisaki")
async def ship(bot, s, d):
    """Navbatdagi yuk: odam va pul (jami KIS_PARTS marta)."""
    from .raiders import compose
    i, uid = d["got"], d["user_id"]
    if not await db.change("UPDATE kisaki_deals SET got=got+1 WHERE user_id=? AND got=? AND got<?", uid, i, KIS_PARTS):
        return
    share = lambda total: total * (i + 1) // KIS_PARTS - total * i // KIS_PARTS
    units, yuan = compose(share(s["men"])), share(s["yuan"])
    for u, n in units.items():
        await game.add_members(uid, u, n, secret=1)
    await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", yuan, uid)
    say = ["Mana birinchi guruh. Yaxshi kiyinmagan, lekin yaxshi urishadi.", "Yana odam topdim. Don esa hech narsani sezmayapti.",
           "Oxirgi guruh ham yetib bordi. Endi sen kuchlisan. Tayyor tur: yaqinda <b>nima qilishni</b> aytaman."][min(i, 2)]
    await game.notify(bot, uid, f"{WHO} ({i + 1}/{KIS_PARTS})\n\n— {say}\n\n🥷 +{sum(units.values())} mayda bezori: {game.count_str(units)}\n💴 +{money(yuan)}\n\n"
                                "<i>Ular uyingizda, boshqa yigitlar qatorida. Mototsikli o'zida, oziq yemaydi va reytingda ko'rinmaydi.</i>")


async def gather(bot, s, rush=False):
    """Takliflar va yuklar. Hammasi yetib borsa, urush kutiladi."""
    ts = now()
    if not rush:
        await db.run("UPDATE kisaki_deals SET state='late' WHERE state='offer' AND at<?", ts - KIS_OFFER_H * 3600)
    for d in await partners():
        for k in range(d["got"], KIS_PARTS):
            if rush or ts >= d["at"] + k * KIS_GAP_H * 3600:
                await ship(bot, s, d | {"got": k})
    crew = await partners()
    wait = 0 if rush or len(crew) >= s["most"] else await invite(bot, s)
    if wait and (not crew or ts < s["at"] + KIS_GATHER_H * 3600):
        return
    if not crew:
        await wipe()
        await tell_admins(bot, "Hech kim bitimga rozi bo'lmadi, hikoya to'xtadi. Xohlasangiz, qayta boshlang.")
        return
    if any(d["got"] < KIS_PARTS for d in crew):
        return
    await db.run("UPDATE kisaki_deals SET state='late' WHERE state='offer'")
    await save(s | {"stage": "ready"})
    for d in crew:
        await game.notify(bot, d["user_id"], f"{WHO}\n\n— Hammasi tayyor. <b>Keyingi urush ochilganda</b> yozaman. Odamlarni uyda ushlab tur va boshqa joyga sochib yuborma.")
    await tell_admins(bot, f"{len(crew)} ta sherik tayyor. Endi urush ochilsa, {KIS_PREP_MIN} daqiqadan keyin Don hududlariga zarba beriladi.")


# ------------------------------------------------------------------ Donga zarba
async def plan(don) -> list:
    """Kim qayerga va qachon: [(uid, tid, necha soniyadan keyin)]. Bir ko'chaga bitta odam: alohida kelganlar bir-biri bilan urishib qoladi. Avval Donning hamma ko'chasiga bir vaqtda, keyin Shibuyaga navbatma-navbat."""
    crew = [d for d in await partners() if d["user_id"] != don]
    guards = {t["id"]: len(await game.guards_at(t["id"])) for t in await game.territories_of(don)}
    shield = (await game.get_player(don))["shield_until"] > now() + KIS_PREP_MIN * 60       # himoya faqat chorrahaga tegishli emas
    streets = [] if shield else sorted((t for t in await game.territories_of(don) if not t["special"]), key=lambda t: -guards[t["id"]])
    hands = crew[1:] or crew            # eng kuchlisi Shibuya uchun saqlanadi
    jobs = [(hands[i % len(hands)]["user_id"], t["id"], 0) for i, t in enumerate(streets[:len(hands) * (ATTACKS_MAX - 1)])] if hands else []
    hq = await game.get_hq()
    return jobs + [(d["user_id"], hq["id"], (KIS_HQ_MIN + i * KIS_WAVE_MIN) * 60) for i, d in enumerate(crew)]


async def strike(bot, s) -> str:
    """Zarba rejasini tuzadi va sheriklarga tarqatadi. Bo'lmasa — sababi."""
    don = (await game.get_hq())["owner_id"]
    if not don:
        return "Hozir Don yo'q."
    if not await game.war_enabled():
        return "Urush yopiq. Avval urushni oching."
    until = int(await db.get_setting("war_until", 0) or 0)
    if until and until < now() + (KIS_PREP_MIN + KIS_HQ_MIN) * 60:
        return "Urush tugashiga oz qoldi, zarbaga vaqt yetmaydi."
    jobs = await plan(don)
    if not jobs:
        return "Dondan boshqa sherik yo'q."
    at, boss = now() + KIS_PREP_MIN * 60, await game.get_player(don)
    await new_masks()
    masks = {d["user_id"]: d["alias"] for d in await partners()}
    await db.run("DELETE FROM kisaki_jobs")
    await db.many("INSERT INTO kisaki_jobs(user_id, territory_id, at) VALUES(?,?,?)", [(u, t, at + sec) for u, t, sec in jobs])
    await save(s | {"stage": "strike", "h": at, "don": don, "tries": s["tries"] + 1, "war": int(await db.get_setting("war_start", 0) or 0)})
    for uid in dict.fromkeys(u for u, _, _ in jobs):
        lines = []
        for u, tid, sec in jobs:
            if u == uid:
                t = await game.get_territory(tid)
                lines.append(f"• {game.left(at + sec - now() + 1)}dan keyin — <b>{esc(game.tname(t))}</b>" + (" (Don taxti)" if t["special"] else f": {len(await game.guards_at(tid))} qo'riqchi"
                             + (f", {t['barricade_level']}-darajali to'siq" if t["barricade_hp"] > 0 else "")))
        await game.notify(bot, uid, f"{WHO}\n\n— Vaqt keldi. Nishon: <b>Tokio Doni {esc(boss['gang'])}</b>.\n\nU kuchli, lekin <b>hamma joyda birdan tura olmaydi</b>. Hududlariga bir vaqtda uramiz. "
                                    "U faqat Shibuyani qutqarishga shoshiladi. O'sha payt qolganlari bizniki.\n\n🗺 <b>Sening vazifang</b>\n" + "\n".join(lines)
                                    + f"\n\n🎭 Jangda seni tanishmaydi: Donga hujumda to'dang <b>«{esc(masks[uid])}»</b> deb ko'rinadi. Lekin olib qolgan ko'chang ro'yxatda o'z noming bilan turadi, taxtni olsang ham niqob yechiladi."
                                    + f"\n\nOdamlarni uyga yig'. Aniq paytida signal beraman. Shundan keyin {KIS_FORCE_MIN} daqiqada o'zing chiqmasang, <b>hamma odaming va personajlaringni</b> o'zim olib chiqaman.")
    await tell_admins(bot, f"Zarba rejasi tarqatildi: {len(set(u for u, _, _ in jobs))} ta sherik, {len(set(t for _, t, _ in jobs))} ta nishon. {KIS_PREP_MIN} daqiqadan keyin boshlanadi.")
    return ""


async def signals(bot, s):
    from .ui import kb
    for j in await db.all("SELECT * FROM kisaki_jobs WHERE sent=0 AND at<=? ORDER BY at", now()):
        t = await game.get_territory(j["territory_id"])
        await db.run("UPDATE kisaki_jobs SET sent=1, at=? WHERE id=?", now(), j["id"])
        if t["owner_id"] != s["don"]:
            continue
        await game.notify(bot, j["user_id"], f"{WHO}\n\n— <b>HOZIR!</b> {KIS_FORCE_MIN} daqiqang bor, bo'lmasa odamlaringni o'zim olib chiqaman. " + ("Don charchadi. <b>Taxtni ol!</b>" if t["special"] else "Hamma birdan uradi, kechikma!")
                          + f"\n\n🎯 {esc(game.tfull(t))}", kb([[("⚔️ Hujum qilish", f"ac:{t['id']}:0:0:0:0")]]))


@db.tagged("kisaki")
async def force(bot, s):
    """Signalga KIS_FORCE_MIN daqiqada javob bermagan sherik o'rniga Kisaki o'zi hujum boshlaydi: uydagi va postdagi hamma odam, hamma tayyor personaj."""
    todo = {}
    for j in await db.all("SELECT * FROM kisaki_jobs WHERE sent=1 AND at<=? ORDER BY id", now() - KIS_FORCE_MIN * 60):
        t, p = await game.get_territory(j["territory_id"]), await game.get_player(j["user_id"])
        obeyed = await db.val("SELECT 1 FROM attacks WHERE attacker_id=? AND territory_id=? AND created>=?", j["user_id"], t["id"], s["h"] - KIS_PREP_MIN * 60)
        if obeyed or p["banned"] or t["owner_id"] != s["don"] or j["at"] < now() - (KIS_FORCE_MIN + KIS_RETRY_MIN) * 60:
            await db.run("UPDATE kisaki_jobs SET sent=2 WHERE id=?", j["id"])
        elif not await game.attack_block(p, t, await game.get_player(s["don"])):
            todo.setdefault(j["user_id"], []).append((j["id"], t))
    for uid, jobs in todo.items():
        # postdagilar ham boradi, faqat hozir jang ketayotgan ko'chadagilar qoladi
        for x in ("members", "heroes"):
            await db.run(f"UPDATE {x} SET status='home', territory_id=NULL, until={'NULL' if x == 'members' else 0} WHERE {'owner_id' if x == 'members' else 'user_id'}=? AND status='guard' "
                         "AND territory_id NOT IN (SELECT territory_id FROM attacks WHERE done=0 AND fight>0)", uid)
        home, squad = await game.home_counts(uid), sorted(await heroes.ready(uid), key=lambda h: -heroes.stats(h)["pw"])
        for i, (jid, t) in enumerate(jobs):
            units = {u: n // len(jobs) + (i < n % len(jobs)) for u, n in home.items()}       # bir nechta ko'cha bo'lsa, teng bo'linadi
            p = await game.get_player(uid)
            ok, _, aid = await game.launch_attack(p, t["id"], units, force=True)
            if not ok:
                continue
            await db.run("UPDATE kisaki_jobs SET sent=3 WHERE id=?", jid)
            mine = squad[i::len(jobs)]
            for h in mine:
                await db.run("UPDATE heroes SET status='attack', attack_id=? WHERE id=? AND status='home'", aid, h["id"])
            await game.alarm(bot, p, t, aid)
            who = f"👥 {game.count_str(units)}" + (f"\n🦸 {', '.join(heroes.name(h) for h in mine)}" if mine else "")
            await game.notify(bot, uid, f"{WHO}\n\n— Buyruq berdim, bajarmading. <b>Bitimdan qaytish yo'q.</b> Odamlaringni o'zim olib chiqdim.\n\n🎯 {esc(game.tfull(t))}\n{who}\n"
                                        f"⏱ {WAR_TRAVEL_MIN} daqiqada yetib boradi. Omon qolganlar jangdan keyin uyga qaytadi.")
            await tell_admins(bot, f"<b>{esc(p['gang'])}</b> buyruqni bajarmadi, Kisaki uning o'rniga hujum boshladi.\n🎯 {esc(game.tfull(t))}\n{who}")


async def follow(bot, s):
    """Zarba ketyapti: Don yiqildimi yoki urush tugadimi."""
    hq = await game.get_hq()
    if hq["owner_id"] and hq["owner_id"] != s["don"]:
        await save(s | {"stage": "crowned", "don": hq["owner_id"], "at": now() + KIS_BETRAY_MIN * 60})
        p = await game.get_player(hq["owner_id"])
        for d in await partners():
            await game.notify(bot, d["user_id"], f"{WHO}\n\n— " + ("<b>Tabriklayman, Tokio Doni.</b> Chorrahada mening odamlarim ham bor, xavotir olma. Dam ol." if d["user_id"] == p["user_id"]
                              else f"Don quladi. Taxtda endi {esc(p['gang'])}. Zo'r ish qildik... hozircha."))
        return
    if not hq["owner_id"]:          # admin Donni olib tashladi yoki bosqinchi keldi
        await db.run("DELETE FROM kisaki_jobs")
        await save(s | {"stage": "ready"})
        return
    if await game.war_enabled():        # Kisaki faqat urush paytida buyruq beradi
        await signals(bot, s)
        await force(bot, s)
    left = await db.val("SELECT COUNT(*) FROM kisaki_jobs WHERE sent=0")
    last = await db.val("SELECT MAX(at) FROM kisaki_jobs") or 0
    if (await game.war_enabled() and (left or now() < last + KIS_LAST_MIN * 60)) or await game.active_attack_on(hq["id"]):
        return
    await db.run("DELETE FROM kisaki_jobs")
    if s["tries"] < KIS_TRIES:
        await save(s | {"stage": "ready"})
        for d in await partners():
            if d["user_id"] != s["don"]:
                await game.notify(bot, d["user_id"], f"{WHO}\n\n— Don bu safar turib berdi. Mayli, men sabrliman. <b>Keyingi urushda</b> yana uramiz.")
        return
    don, crew = await game.get_player(s["don"]), await partners()
    n = await withdraw()
    for d in crew:
        await game.notify(bot, d["user_id"], f"{WHO}\n\n— {KIS_TRIES} marta urinding, bo'lmadi. Men yutqazadigan odam bilan ishlamayman.\n\n🥷 Kisakining odamlari to'dangizdan ketdi.")
    await wipe()
    await book.add("kis", stage="exposed", gang=don["gang"], crew=len(crew))
    await msg.group_post(bot, f"🎭 <b>FITNA FOSH BO'LDI!</b>\n\n<b>{esc(don['gang'])}</b> taxtni {KIS_TRIES} urush himoya qildi. Endi ma'lum bo'ldi: hujumlar ortida bitta odam turgan ekan. Uning ismi — {WHO}.\n\n"
                              f"U {len(crew)} ta sardorga yashirincha odam bergan edi. Bugun {num(n)} bezorisini yig'ib, tun qorong'isida g'oyib bo'ldi.", channel=False)


# ------------------------------------------------------------------ xiyonat
async def withdraw() -> int:
    """Kisaki odamlarini hamma to'dadan chaqirib oladi. Jang, ish va chegaradagilar qaytgach ketadi. Sonini qaytaradi."""
    return await db.change("DELETE FROM members WHERE secret=1 AND status NOT IN ('attack','mission','border')") if await db.val("SELECT 1 FROM members WHERE secret=1 LIMIT 1") else 0


async def betray(bot, s) -> bool:
    """Kisaki odamlarini butun shahardan yig'ib, taxtni o'zi egallaydi."""
    hq = await game.get_hq()
    if not hq["owner_id"] or await game.fight_end(hq["id"]) > now():       # taxtda bosqinchi: yangi Don chiqishini kutadi
        return False
    from .raiders import compose
    old, crew = await game.get_player(hq["owner_id"]), await partners()
    units = game.count_members(await db.all("SELECT type FROM members WHERE secret=1"))
    city = await db.val("SELECT COUNT(*) FROM members m JOIN players p ON p.user_id=m.owner_id WHERE p.banned=0 AND m.secret=0")
    own = sum(units.values())
    for u, n in compose(max(KIS_THRONE_MIN, round(city * KIS_THRONE_PART))).items():
        units[u] += n
    await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", *(await income(hq)), old["user_id"])      # yig'ilgan daromad egasida qoladi
    await withdraw()
    await game.dethrone()
    await db.run("UPDATE territories SET barricade_hp=0, garrison=? WHERE id=?", json.dumps({"inv": 0, "kis": 1, "don": "Kisaki", "city": "Tokio", "units": units}), hq["id"])
    await db.run("DELETE FROM kisaki_jobs")
    await save(s | {"stage": "throne", "at": now()})
    await book.add("kis", stage="betray", gang=old["gang"], crew=len(crew))
    total, mine = sum(units.values()), {d["user_id"] for d in crew}
    await game.notify(bot, old["user_id"], f"{WHO}\n\n<i>Chorrahani birdan yuzlab bezorilar o'rab oldi. Orasida o'zingiznikilar ham bor.</i>\n\n— Rahmat, <b>{esc(old['gang'])}</b>. Eski Donni qulatib berding. "
                          "Eng kuchli bo'lmoqchimisan? <b>Eng kuchli — hammani ishlatgan odam.</b>\n\n"
                          f"🎩 Siz endi Don emassiz. {DON_STREET[1]} Kisakining qo'lida. O'z odamlaringiz sog', uyga qaytdi.")
    for uid in mine - {old["user_id"]}:
        await game.notify(bot, uid, f"{WHO}\n\n— Sen ham «faqat senga yordam beryapman» deganimga ishondingmi? {len(crew)} kishi ishondi. Hammangiz bir-biringizdan yashirdingiz, shuning o'zi menga yetdi.\n\n"
                                    "🥷 Kisakining odamlari to'dangizdan ketdi. Bergan puli sizda qoldi.")
    text = (f"🎭 <b>XIYONAT! TAXTDA KISAKI!</b>\n\nEski Don quladi. <b>{esc(old['gang'])}</b> chorrahada g'alabani nishonlayotgan edi. Shunda ko'chalardan birin-ketin bezorilar chiqib keldi.\n\n"
            f"— Bu kechani men uzoq rejalashtirdim, — dedi ko'zoynakli yigit va taxtga o'tirdi. — {len(crew)} ta sardor men uchun urishdi. Har biri o'zi uchun deb o'yladi.\n\n"
            f"Bu — {WHO}. Unga ishlagan {num(own)} bezori yoniga butun shahardan yana odam yig'di: {DON_STREET[1]}da <b>{num(total)} kishi</b> turibdi.\n\n"
            "⚔️ Tokio Donsiz qoldi! Urush paytida Kisakini yengib, chorrahani ozod qilgan sardor <b>yangi Don</b> bo'ladi. Yiqilgan odamlari o'rniga yangisi kelmaydi.")
    await msg.group_post(bot, text, channel=False)
    for r in await db.all("SELECT user_id FROM players WHERE banned=0"):
        if r["user_id"] not in mine | {old["user_id"]}:
            await game.info(bot, r["user_id"], text)
    return True


@db.tagged("income")
async def income(t) -> tuple:
    return await game.grab_income(t)


async def rule(bot, s):
    """Kisaki taxtda: chorraha ozod bo'lsa, hikoya tugaydi."""
    await withdraw()
    hq = await game.get_hq()
    if (game.garrison(hq) or {}).get("kis"):
        return
    p = await game.get_player(hq["owner_id"]) if hq["owner_id"] else None
    if p:
        await book.add("kis", stage="fall", gang=p["gang"])
        await msg.group_post(bot, f"🎭 <b>KISAKI QULADI!</b>\n\nU {game.left(now() - s['at'])} taxtda o'tirdi. <b>{esc(p['gang'])}</b> chorrahaga kirganda, yonida bittayam sherigi qolmagan edi.\n\n"
                                  "— Men hammasini hisoblagandim, — dedi Kisaki ko'zoynagini yerdan olib. — Faqat bitta narsani hisoblamabman: siz bir-biringizni kechirishingizni.\n\n"
                                  "U tor ko'chaga burildi va qorong'ilikda yo'qoldi. Politsiya u yerdan faqat singan ko'zoynak topdi.", channel=False)
    await wipe()
    await tell_admins(bot, "Hikoya tugadi: Kisaki taxtdan ketdi.")


async def stop(bot) -> int:
    """Admin to'xtatdi: odamlari ketadi, taxtda bo'lsa, u ham bo'shaydi."""
    s, crew = await state(), await partners()
    n = await withdraw()
    if (game.garrison(await game.get_hq()) or {}).get("kis"):
        from . import invasion
        await invasion.liberate(bot)
    if s and s["stage"] != "throne":
        for d in crew:
            await game.notify(bot, d["user_id"], f"{WHO}\n\n— Reja o'zgardi. Bitimimiz bekor. Odamlarimni olib ketdim, pul senda qolsin.")
    await wipe()
    return n


async def tick(bot):
    s = await state()
    if not s:
        await withdraw()        # hikoya to'xtaganda jang yoki ishda bo'lganlar ham qaytgach ketadi
        return
    if s["stage"] == "offer":
        await gather(bot, s)
    elif s["stage"] == "ready":
        war = int(await db.get_setting("war_start", 0) or 0)
        if await game.war_enabled() and war != s["war"]:
            await strike(bot, s)
    elif s["stage"] == "strike":
        await follow(bot, s)
    elif s["stage"] == "crowned" and now() >= s["at"]:
        await betray(bot, s)
    elif s["stage"] == "throne":
        await rule(bot, s)


async def own_line(uid) -> str:
    """O'yinchining o'ziga: Kisaki odamlari qancha."""
    n = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=1", uid)
    return f"🐍 Shundan {n} tasi Kisakidan: kuch va reytingda ko'rinmaydi, oziq yemaydi" if n else ""
