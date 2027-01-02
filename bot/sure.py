"""❓ Muhim admin tugmalari. Bosilganda avval savol chiqadi: «✅ Ha» o'sha tugmani oxirida «!» bilan qaytaradi, ish shundagina bajariladi.
Ruxsat bilan ishlaydigan yordamchining (staff.ASKS) muhim tugmasi esa bosh admindan so'raladi: ruxsat berilsa, ish yordamchi nomidan bajariladi."""
import logging
import re
import time
from contextvars import ContextVar

from . import db, game, msg, staff
from .config import ADMIN_IDS
from .data import *  # noqa: F401,F403
from .ui import HEARD, alert, kb, show

log = logging.getLogger(__name__)
WAIT_H = 12                         # ruxsat so'rovi shuncha soat kutadi (xotirada: bot qayta yonsa, yo'qoladi)
WAIT: dict[int, dict] = {}          # so'rov raqami -> kim, nima, qaysi bosish
APPROVED = ContextVar("approved", default=False)        # ish bosh admin ruxsati bilan bajarilyapti: kunlik chegaralar hisobga olinmaydi
_last = 0


async def gang(uid) -> str:
    p = await game.get_player(int(uid))
    return game.esc(p["gang"]) if p else str(uid)


async def war(m):
    n = int(m[1])
    if not n:
        return "🕊 Urush hozir to'xtatilsin", "Yakun xabari guruhga va hamma o'yinchiga boradi. Yo'ldagi hujumlar oxirigacha boradi."
    if await game.war_enabled():
        return None
    return f"🔥 Urush {'muddatsiz' if n == 99 else f'{n} soatga'} boshlansin", "Guruhga va hamma o'yinchiga xabar boradi." + (" Uni o'zingiz to'xtatasiz." if n == 99 else "")


async def x2(m):
    on = int(await db.get_setting("x2_until", 0) or 0) > game.now()
    if int(m[1]):
        return None if on else (f"💥 {m[1]} soatlik x2 daromad yoqilsin", "Hamma hududlar ikki barobar yuan va oziq beradi, hammaga xabar boradi.")
    return ("💥 x2 daromad to'xtatilsin", "") if on else None


async def raid(m):
    return f"🥷 {m[2]} guruh bezori yuborilsin, har birida {m[1]} kishi", "Kanalga va guruhga ogohlantirish chiqadi."


async def siege_(m):
    from . import qamal
    act, n = m[1], int(m[2] or 0)
    if act == "sw":
        return "🏴 Qamallar " + ("o'chirilsin" if await qamal.enabled() else "yoqilsin"), ""
    if act == "x":
        s = next((x for x in await qamal.load() if x["id"] == n), None)
        return (f"🕊 {s['gang']} qamali bekor qilinsin", f"{game.esc(s['name'])} ittifoqi ko'chalari tinch qoladi, mukofot ham bo'lmaydi.") if s else None
    a = await db.one("SELECT name FROM alliances WHERE cid=?", n)
    return (f"🏴 {game.esc(a['name'])} ittifoqiga qamal boshlansin", f"{QAMAL_LEAD} soatdan keyin yetib kelishadi, ittifoqqa va guruhga xabar chiqadi. Himoya qilinmagan ko'cha egasiz qoladi.") if a else None


async def stroll_(m):
    return ("🚶 Uchlik shaharga chiqsin", f"{STROLL_MIN} daqiqa yuradi, duch kelgan personajlar {STROLL_REST_H} soat dam oladi. Guruhga xabar chiqadi.") if m[1] == "1" else ("🚶 Uchlik shahardan chiqarilsin", "")


async def night(m):
    from . import nights
    act, d = m[1], m[2]
    if act == "stop":
        return "🎬 Ketayotgan kecha to'xtatilsin", "Mukofot berilmaydi."
    key = nights.plan().get(d, ("",))[0]
    if not key:
        return None
    if act == "s":
        return f"🎬 {d[8:]}.{d[5:7]} kechasi ({nights.title(key)}) " + ("taqvimga qaytarilsin" if d in await nights.off() else "bekor qilinsin"), ""
    return f"🎬 {nights.title(key)} hozir boshlansin", "⚠️ Bu haqiqiy bosqin: odamlar halok bo'lishi mumkin." if key == "inv" else "Guruhga xabar chiqadi."


async def trouble_(m):
    from . import trouble
    act, k = m[1], m[2] or ""
    if act == "stop":
        return "🌩 Kulfat to'xtatilsin", "Hech kimga zarar yetmaydi, to'langan pul qaytmaydi."
    if act == "sw":
        return "🌩 Kulfatlar " + ("o'chirilsin" if await trouble.enabled() else "yoqilsin"), ""
    return f"🌩 {trouble.KINDS[k]['title'] if k in trouble.KINDS else 'Tasodifiy kulfat'} hozir boshlansin", f"Faol to'dalarga xabar boradi, chorasini ko'rishga {TROUBLE_HAND_H} soat bor."


async def twist_(m):
    from . import twist
    if m[1] == "sw":
        return "⚡️ Urush burilishlari " + ("o'chirilsin" if await twist.enabled() else "yoqilsin"), ""
    return (f"⚡️ {twist.TEXT[m[1]][0].capitalize()}: hozir chiqarilsin", "Hamma o'yinchiga xabar boradi.") if await game.war_enabled() else None


async def fest(m):
    from . import festival
    return ("🏮 Festivallar " + ("o'chirilsin" if await festival.enabled() else "yoqilsin") if m[1] == "sw" else "🏮 Festival e'loni qayta chiqsin"), ""


async def casino_(m):
    from . import casino
    return "🎰 Kazino " + ("yopilsin" if await casino.enabled() else "ochilsin"), ""


async def maint(m):
    if await db.get_setting("maintenance") == "1":
        return None
    return "🔧 Texnik ishlar rejimi yoqilsin", "Sizdan boshqa hamma, yordamchilar ham, botga kira olmay qoladi. Fon ishlari (urush, daromad) davom etadi."


async def close(m):
    from . import watch
    src = m[1]
    if src not in watch.LOCKABLE or watch.locked(0, src):
        return None
    return f"🔒 {watch.title(src)} bo'limi hammaga yopilsin", "O'yinchilar uni siz ochmaguningizcha ishlata olmaydi."


async def order(m):
    o = await db.one("SELECT * FROM orders WHERE id=?", int(m[2]))
    if not o or o["status"] != "pending":
        return None
    yes = m[1] == "vok"
    return (f"{'✅' if yes else '❌'} №{o['id']} to'lov {'tasdiqlansin' if yes else 'rad etilsin'}",
            f"{await gang(o['user_id'])} — {ALL_PACKS[o['pack']]['title']}, {game.num(o['price'])} so'm." + ("" if yes else " O'yinchiga «to'lov tasdiqlanmadi» deb xabar boradi."))


async def ban(m):
    from . import bans
    from .handlers.bans import _why
    uid, days, why = m[1], int(m[2]), m[3]
    why = bans.WHY[why][0] if why in bans.WHY else game.esc(_why.get((db.WHO.get(), int(uid)), "yozilmagan"))
    return f"🚫 {await gang(uid)} bloklansin", f"Muddati: {f'{days} kun' if days else 'doimiy'}. Sababi: {why}"


async def free(m):
    return f"✅ {await gang(m[1])} blokdan chiqarilsin", ""


async def drop(m):
    what = {"pmdel": "profilidagi rasm yoki video", "mottodel": "shiori", "allydel:name": "ittifoqi nomi", "allydel:photo": "ittifoqi rasmi", "allydel:motto": "ittifoqi shiori", "adm_fc:x": "komiksdagi rasmi"}[m[1]]
    return f"🧹 {await gang(m[2])}ning {what} o'chirilsin", ""


async def gift(m):
    uid, kind, what, n = m[1], m[2], m[3], int(m[4])
    return f"🎁 {await gang(uid)}ga {f'{game.num(n)} ta ' + UNITS[what]['name'] if kind == 'un' and what in UNITS else game.money(n) if what == 'y' else game.food_str(n)} berilsin", ""


async def card(m):
    """Bosh adminning o'yinchi kartasidagi qaytarib bo'lmaydigan tugmalari."""
    uid, act = m[1], m[2]
    who = await gang(uid)
    if act == "vip0":
        return f"👑 {who}ning VIP obunasi olib tashlansin", ""
    if act.startswith("lx-"):
        t = await game.get_territory(int(act[3:]))
        return (f"🏙 {who}dan <b>{game.esc(game.tfull(t))}</b> olib qo'yilsin", "Ko'cha egasiz qoladi, qo'riqchilari uyiga qaytadi.") if t else None
    pk = VIP_PACKS.get(act[3:])
    return (f"💎 {who}ga «{pk['title']}» berilsin", "Pack to'lovsiz beriladi, ichidagi hammasi darrov o'tadi.") if pk else None


async def present(m):
    from .handlers.admin import _gift, gift_where
    if int(m[1]) != _gift["n"]:
        return None
    n = await db.val(f"SELECT COUNT(*) FROM players WHERE {gift_where()}")
    return f"🎁 {n} ta o'yinchining har biriga {game.money(_gift['yuan'])} va {game.food_str(_gift['food'])} berilsin", f"Jami: {game.money(_gift['yuan'] * n)} va {game.food_str(_gift['food'] * n)}. Kanalga e'lon chiqadi, hammaga xabar boradi."


async def fire(m):
    return (f"👮 {await gang(m[1])} yordamchilikdan olib tashlansin", "Hamma vazifalari o'chadi.") if int(m[1]) in staff.STAFF else None


async def pool(m):
    k, n = int(m[1]), int(m[2])
    return (f"🏙 {k}-toifada {abs(n)} ta egasiz ko'cha {'ochilsin' if n > 0 else 'yopilsin'}", "") if k and n else None


async def sale(m):
    from . import discount
    if m[1] == "stop":
        on = await discount.active()
        return (f"🏷 −{on['pct']}% chegirma to'xtatilsin", "") if on else None
    from .handlers.discount import draft
    d = await draft()
    return f"🏷 −{d['pct']}% chegirma {d['days']} kunga yoqilsin", f"{len(d['packs'])} ta packda" + (", hammaga e'lon qilinadi." if m[1] == "on:1" else ", e'lonsiz.")


async def give(m):
    from . import giveaway
    d = await giveaway.draft()
    if m[1] == "stop2":
        return "🎮 O'yinli sovg'a tugatilsin", ""
    return f"🎮 O'yinli sovg'a yuborilsin: {game.esc(d['name'] or 'nomsiz')}", f"{giveaway.prize(d) or 'miqdori yozilmagan'}, {d['hours']} soat."


async def promo(m):
    from .handlers.promos import promo_draft
    if m[1] != "go":
        return f"🎟 <code>{game.esc(m[2])}</code> promokodi " + {"x": "to'xtatilsin", "a": "kanalda qayta e'lon qilinsin", "d": "o'chirilsin"}[m[1]], "" if m[1] == "a" else "Uni endi hech kim ishlata olmaydi. Olib bo'lganlarniki o'zida qoladi."
    d = await promo_draft(int(m[2]))
    return (f"🎟 <code>{d['code']}</code> promokodi ochilsin", f"{game.money(d['yuan'])}, {game.food_str(d['food'])}, {d['men']} kishiga. Kanalga e'lon chiqadi.") if d else None


async def bosqin(m):
    if m[0] == "adm_ic:yes":
        from .handlers.invade import draft
        d = await draft()
        n = sum(d["units"].values())
        return (f"🚨 Bosqin boshlansin: {game.num(n)} kishi", f"{game.left(d['hours'] * 3600 + 1)}dan keyin yetib keladi.") if n else None
    return ("🚨 Bosqin jangi hozir boshlansin" if m[0].endswith("now") else "🚨 Ketayotgan bosqin bekor qilinsin"), ""


async def kis(m):
    act, n = m[1], m[2] or ""
    if act == "run":
        from . import kisaki, schemes
        steps = ((await kisaki.state() or {}).get("scheme") or {}).get("steps", ())
        return (f"🐍 Qadam hozir bajarilsin: {schemes.STEPS[steps[int(n)]['k']][0]}", schemes.STEPS[steps[int(n)]["k"]][1]) if n and int(n) < len(steps) else None
    if act == "wr":
        p = await game.get_player(int(n or 0))
        return (f"📨 Kisaki <b>{game.esc(p['gang'])}</b>ga hozir taklif yuborsin", "") if p else None
    return {"go": ("🐍 Kisaki hozir ish boshlasin", "Nomzodlarga bugunoq taklif yuboradi."), "fast": ("⏩ Yig'ish tugatilsin", "Javobsiz takliflar yopiladi, rozi bo'lganlarga qolgan hamma odam va pul birdan beriladi."),
            "hit": ("⚔️ Zarba hozir boshlansin", f"Rejadagi vaqt kutilmaydi. Sheriklarga tayyorgarlik xabari boradi, {KIS_PREP_MIN} daqiqadan keyin hujum."), "now": ("🎭 Kisaki hozir xiyonat qilsin", "Taxtni yangi Dondan tortib oladi."),
            "stop": ("🛑 Kisaki hikoyasi to'xtatilsin", "Bergan odamlari to'dalardan ketadi, pul qoladi. Kisaki taxtda bo'lsa, taxtga eng kuchli faol sardor o'tiradi."),
            "pawn0": ("♟ Yolg'on va'da hiylasi to'xtatilsin", "Aldanganlardan Kisaki odamlari va mototsikllari qaytarib olinadi, o'z odamlari o'zida qoladi."),
            "add": (f"➕ Har bir sherikka {n} kishi berilsin", "Sheriklar biladi, boshqalar bilmaydi."), "tha": (f"➕ Taxtdagi Kisakiga {n} kishi qo'shilsin", "O'yinchilarga aytilmaydi.")}.get(act)


def const(what, note=""):
    async def say(m):
        return what, note
    return say


# (tugma, matni, savol chiqadimi (bosh adminga ham), «Yo'q» qayerga qaytaradi). Savolsizlari faqat ruxsat bilan ishlaydigan yordamchi uchun yozilgan
ACTS = [(re.compile(rx), say, ask, back) for rx, say, ask, back in (
    (r"adm_war:(\d+)", war, 1, "adm"), (r"adm_sched:(?:s:.*|all:.*|off:.*|x:.*|alt|wipe)", const("🗓 Urush jadvali o'zgartirilsin"), 0, "adm_sched"),
    (r"adm_x2:(\d+)", x2, 1, "adm_x2"), (r"adm_fest:(sw|post)", fest, 0, "adm_fest"), (r"adm_raid:(\d+):(\d+):\d+", raid, 0, "adm_raid"),
    (r"adm_raidx", const("🥷 Ko'chadagi hamma bezorilar qaytarib olinsin"), 1, "adm_raid"), (r"adm_uch:([01])", stroll_, 1, "adm_uch"),
    (r"adm_qm:(sw|go|x)(?::(\d+))?", siege_, 1, "adm_qm"), (r"adm_ssn:(stop|g|s)(?::(.+))?", night, 1, "adm_ssn"), (r"adm_tb:(go|stop|sw)(?::(\w+))?", trouble_, 1, "adm_tb"),
    (r"adm_ssn:(?:k|h|x|auto)(?::.+)?", const("🎬 Mavsum taqvimi o'zgartirilsin"), 0, "adm_ssn"), (r"adm_tw:(\w+)", twist_, 1, "adm_tw"), (r"adm_cz:sw", casino_, 1, "adm_cz"),
    (r"adm_quizgo:([1-9]\d*)", lambda m: const(f"🧠 {m[1]} savollik quiz boshlansin", "Guruhda yozish vaqtincha to'xtaydi.")(m), 0, "adm_quiz"),
    (r"adm_pl:x:(\d+)", const("📅 Reja o'chirilsin", "Shu kungi promokod yoki quiz chiqmaydi."), 1, "adm_pl"),
    (r"adm_pr:d:(.+)", lambda m: promo(("", "d", m[1])), 1, "adm_promo"), (r"adm_pr:(go|x|a):(.+)", promo, 0, "adm_promo"), (r"adm_newsok", const("📰 Post kanalga chiqsin"), 0, "adm_news"), (r"adm_newsgo", const("🗞 Yig'ilgan yangiliklar kanalga chiqsin"), 0, "adm_news"),
    (r"adm_ml:go", const("📢 Xabar yuborilsin", "Yuqoridagi xabar."), 0, "adm_bc"), (r"adm_ds:(stop|on:[01])", sale, 1, "adm_ds"), (r"adm_gw:(go|force|stop2)", give, 0, "adm_gw"),
    (r"adm_bn:(\d+):(\d+):(\w+)", ban, 0, "st_ban"), (r"st_ban:(\d+):0", free, 0, "st_ban"), (r"(pmdel|mottodel|allydel:\w+|adm_fc:x):(\d+)(?::.*)?", drop, 0, "adm"),
    (r"ap:(\d+):(m|un)-(\w+)-(\d+)", gift, 0, "adm"), (r"adm_pt:(\d+):(-?\d+):\d+", pool, 0, "adm_pool"),
    (r"adm_home", const("🏠 Hududsiz to'dalarga ko'cha berilsin", "Hududi yo'q har bir to'daga bittadan ko'cha tegadi."), 1, "adm_g:pl"),
    (r"adm_ic:set", const("♻️ Yo'ldagi bosqin shu tarkibga o'zgarsin", "Hamma o'yinchiga razvedka xabari ketadi."), 1, "adm_ic"),
    (r"adm_inv:(?:now|off)|adm_ic:yes", bosqin, 0, "adm_inv"), (r"(vok|vno):(\d+)", order, 0, "adm_ordh"),
    # faqat bosh admindagilar
    (r"ap:(\d+):(pk-\w+|vip0|lx-\d+)", card, 1, "ap:{}:view"), (r"adm_gift:go:(\d+)", present, 1, "adm_gift"), (r"adm_st:(\d+):off", fire, 1, "adm_st:{}"),
    (r"adm_tn:k:\w+", const("💎 Packning narxi va tarkibi asl holatiga qaytarilsin", "Oldin sotilganlariga tegmaydi."), 1, "adm_tn:g:pack"),
    (r"adm_tn:z", const("🎛 Hamma qoidalar asl holatiga qaytarilsin", "Qiyinlik ham, o'zgartirilgan narx va limitlar ham."), 1, "adm_tn"),
    (r"adm_maint", maint, 1, "adm_g:set"), (r"adm_unsub:(\w+)", lambda m: const("📢 " + ("Kanal" if m[1] == "channel" else "Guruh") + " uzilsin", "Obuna so'ralmaydi, yangiliklar u yerga chiqmay qo'yadi.")(m), 1, "adm_subs"),
    (r"rt:k:(\w+)", close, 1, "rt:l"), (r"adm_don", const("🎩 Yangi Don hozir aniqlansin", "Taxtga eng kuchli faol sardor o'tiradi."), 1, "adm_g:ev"),
    (r"adm_kis:(go|fast|hit|now|stop|pawn0|run|wr|add|tha)(?::(\d+))?", kis, 1, "adm_kis"), (r"adm_al:x:(\d+)", lambda m: const("🤝 Ittifoq tarqatilsin", "Hamma kapitanlar mustaqil sardor bo'ladi, yordamdagi odamlar uyiga qaytadi.")(m), 1, "adm_al"),
)]


async def find(data):
    """Muhim tugma bo'lsa: (nima bo'ladi, izohi, savol chiqadimi, orqaga). Oddiy sahifa yoki hozir savolga hojat yo'q bo'lsa — None."""
    for rx, say, ask, back in ACTS:
        if m := rx.fullmatch(data):
            got = await say(m)
            return (*got, ask, back.format(*m.groups())) if got else None
    return None


async def gate(handler, cb, data):
    """Admin tugmasi bajarilishidan oldin: huquqi, savol va ruxsat. Davom etadigan bosishni qaytaradi yoki None (bu yerda to'xtaydi)."""
    d, uid = cb.data or "", cb.from_user.id
    if not staff.ADMIN_DATA.match(d):
        return cb
    how, yes, d = staff.mode(uid, d), d.endswith("!"), d.rstrip("!")
    if how is None:
        await alert(cb, "⛔ Bu tugma sizga ochilmagan." if uid in staff.STAFF else "⛔ Bu tugma adminlar uchun.")
        return None
    if yes:
        cb = cb.model_copy(update={"data": d})
    act = await find(d)
    if act and act[2] and not yes:
        what, note, _, back = act
        await show(cb, f"❓ <b>{what}mi?</b>" + (f"\n\n{note}" if note else ""), [[("✅ Ha", d + "!"), ("❌ Yo'q", back)]])
        return None
    if act and how == staff.ASKS:
        await request(handler, cb, data, *act[:2])
        return None
    return cb


# ------------------------------------------------------------------ bosh admindan ruxsat
async def request(handler, cb, data, what, note) -> None:
    global _last
    for k in [k for k, w in WAIT.items() if w["at"] < game.now() - WAIT_H * 3600]:
        WAIT.pop(k)
    uid, old = cb.from_user.id, next((k for k, w in WAIT.items() if w["cb"].from_user.id == cb.from_user.id and w["cb"].data == cb.data), None)
    if old:
        await alert(cb, "⏳ Bu so'rov bosh adminga yuborilgan, javobini kuting.")
        return
    _last = max(_last + 1, int(time.time()))
    WAIT[_last] = {"run": handler, "cb": cb, "data": data, "what": what, "at": game.now()}
    p = await game.get_player(uid)
    for a in ADMIN_IDS:
        await look(cb.bot, uid, a, cb.data)
        await msg.notify(cb.bot, a, f"🙋 <b>{game.esc(p['name'] if p else uid)}</b> (yordamchi admin) ruxsat so'rayapti:\n\n<b>{what}</b>" + (f"\n{note}" if note else ""),
                         kb([[("✅ Ruxsat", f"adm_ok:{_last}:1"), ("❌ Rad etish", f"adm_ok:{_last}:0")]]))
    await alert(cb, "🙋 So'rov bosh adminga yuborildi. Ruxsat berilsa, ish o'zi bajariladi va sizga xabar keladi.")


async def look(bot, uid, owner, data) -> None:
    """Xabar yoki postga ruxsat so'ralsa, bosh admin avval uning o'zini ko'radi."""
    from .handlers import events, mail
    job = mail.preview(bot, uid) if data == "adm_ml:go" else events.preview(bot, uid) if data == "adm_newsok" else None
    if job:
        await msg.notify(bot, owner, job)


async def answer(bot, n, yes) -> str:
    """Bosh admin javob berdi: natijasini qaytaradi."""
    w = WAIT.pop(n, None)
    if not w or w["at"] < game.now() - WAIT_H * 3600:
        return "⌛️ Bu so'rovga javob berilgan yoki u eskirgan."
    cb, what = w["cb"], w["what"]
    uid = cb.from_user.id
    if not yes:
        await msg.notify(bot, uid, f"❌ Bosh admin ruxsat bermadi:\n{what}")
        return f"❌ Rad etildi.\n\n{what}"
    p = await game.get_player(uid)
    if not p or p["banned"] or staff.mode(uid, cb.data) is None:
        return "⛔ U endi bu vazifada emas, ish bajarilmadi."
    token, ok, ears = db.WHO.set(uid), APPROVED.set(True), HEARD.set([])
    try:
        async with db.part():
            await w["run"](cb, w["data"] | {"player": p})
        note = "".join(f"\n\n💬 {game.esc(x)}" for x in HEARD.get())
    except Exception:
        log.exception("ruxsat berilgan ish bajarilmadi: %s", cb.data)
        return f"⚠️ Xato chiqdi, ish bajarilmadi.\n\n{what}"
    finally:
        db.WHO.reset(token)
        APPROVED.reset(ok)
        HEARD.reset(ears)
    await msg.notify(bot, uid, f"✅ Bosh admin ruxsat berdi:\n{what}{note}")
    return f"✅ Ruxsat berildi.\n\n{what}{note}"
