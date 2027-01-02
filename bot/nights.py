"""🎬 Mavsum ssenariysi: urush kunora bo'ladi, orasidagi kechalarda esa voqea. Taqvim — data.SEASON_NIGHTS (kun: voqea), ustiga admin paneldan o'zgartirilgan kunlar (plan).

Voqea turlari: ssenariyli kecha (nights_text.py) — 5 sahna, har birida o'yinchilar yo'l tanlaydi, shahar ko'pchilik tanlaganidan boradi;
cup — personajlar turniri; stroll — uchlik shaharda; inv — bosqin. Birinchi ikkitasida hech kim hech narsa yo'qotmaydi.
settings.night — ketayotgan kecha, night_plan — admin o'zgartirgan kunlar, night_off — bekor qilingan kunlar, night_done — o'tganlari, night_tease — kunduzgi xabar kuni."""
import json
import logging
import random
import re
from datetime import date, timedelta

from . import book, db, game, heroes, msg, warplan
from .data import *  # noqa: F401,F403
from .nights_text import NIGHTS
from .progress import local, reward

log = logging.getLogger(__name__)
esc = game.esc
OTHER = {"cup": ("🏆", "Tom ustidagi turnir", "Sakkiz qavatli uyning tomi, arqon tortilgan maydon, bitta qoida: pastga tushirish yo'q. Personajingiz ovqatlanganmi?"),
         "stroll": ("🚶", "Uchlik shaharda", "Ko'prik yonida uchta bayk ko'rindi. Qo'shin yo'q. Demak, ular kimnidir shaxsan ko'rgani kelyapti."),
         "inv": ("🚨", "Chegarada chang", "Chegara qorovuli uzoqda chang ko'rdi. Bugun yigitlarni uzoqqa yubormang.")}


CUSTOM: dict = {}           # settings.night_plan: {kun: [kaliti, "HH:MM"]}; None — bu kun taqvimdan olingan
KEEP_DAYS, FILL_DAYS = 60, 60       # o'tgan kunlar shuncha saqlanadi; avtomatik to'ldirish ko'pi bilan shuncha kun oldinga


def plan() -> dict:
    """Mavsum taqvimi: {kun: (kaliti, "HH:MM")}."""
    return {d: tuple(x) for d, x in sorted((SEASON_NIGHTS | CUSTOM).items()) if x}


def remember(x) -> None:
    CUSTOM.clear()
    CUSTOM.update(x)


async def put(days) -> None:
    """Taqvim kunlarini o'zgartiradi: {kun: (kaliti, "HH:MM") yoki None (olib tashlash)}."""
    old = day(game.now() - KEEP_DAYS * 86400)
    new = {d: x for d, x in (CUSTOM | {d: list(x) if x else None for d, x in days.items()}).items() if d > old}
    await db.set_setting("night_plan", json.dumps(new))
    for key in ("night_done", "night_off"):         # qayta qo'yilgan kun yana boshlanadi
        await db.set_setting(key, json.dumps([d for d in await _list(key) if d not in days]))
    remember(new)


async def fill() -> int:
    """Bo'sh kunlarni (urush ham, kecha ham yo'q) mavsum oxirigacha to'ldiradi: dushanba — bosqin, qolganiga navbati bilan hikoyali kechalar, turnir va uchlik. Nechta kun qo'shilgani."""
    have, war = plan(), await warplan.load()
    end = int(await db.get_setting("season_end", 0) or 0)
    last = min(local(end).date() if end > game.now() else date.max, local().date() + timedelta(days=FILL_DAYS))
    free, d = [], local().date() + timedelta(days=1)
    while d < last:
        if d.isoformat() not in have and not warplan.on_day(war, d):
            free.append(d)
        d += timedelta(days=1)
    seen = {k: n for n, (k, _) in enumerate(have.values())}         # eng oldin bo'lgani (yoki umuman bo'lmagani) birinchi
    story, side = sorted((k for k in NIGHTS if k not in ("yangiyil", "final")), key=lambda k: seen.get(k, -1)), ["cup", "stroll"]
    new, n = {}, 0
    for d in free:
        if d.weekday() == 0:
            new[d.isoformat()] = ("inv", NIGHT_INV_AT)
            continue
        pool = side if n % 3 == 2 else story
        new[d.isoformat()] = (pool[0], NIGHT_AT)
        pool.append(pool.pop(0))
        n += 1
    if end > game.now() and new and (x := max(new)) >= day(end - 4 * 86400) and "final" not in {k for d, (k, _) in have.items() if d > day()}:
        new[x] = ("final", NIGHT_AT)
    await put(new)
    return len(new)


def title(key) -> str:
    n = NIGHTS.get(key)
    return f"{n['icon']} {n['title']}" if n else " ".join(OTHER[key][:2])


def day(ts=None) -> str:
    return f"{local(ts):%Y-%m-%d}"


def opening(d) -> int:
    """O'sha kungi voqea boshlanadigan vaqt."""
    h, m = map(int, plan()[d][1].split(":"))
    y, mo, dd = map(int, d.split("-"))
    return int(local().replace(year=y, month=mo, day=dd, hour=h, minute=m, second=0, microsecond=0).timestamp())


async def rest() -> bool:
    """Mavsum yakunlangan, yangisi hali boshlanmagan: taqvimdagi voqealar kutib turadi."""
    return await db.get_setting("season_closed") == str(await game.season_no())


async def _list(key) -> list:
    return json.loads(await db.get_setting(key) or "[]")


async def now_on():
    s = json.loads(await db.get_setting("night") or "null")
    return s if s and s["on"] else None


async def save(s) -> None:
    await db.set_setting("night", json.dumps(s, ensure_ascii=False))


async def off() -> list:
    return await _list("night_off")


@db.whole
async def switch(d) -> bool:
    """Admin bitta kechani bekor qiladi yoki qaytaradi. True — endi bekor."""
    x = await off()
    await db.set_setting("night_off", json.dumps([k for k in x if k != d] if d in x else x + [d]))
    return d not in x


async def passed(d) -> None:
    """Bu kecha bo'lib o'tdi: o'z kunida qayta boshlanmaydi."""
    await db.set_setting("night_done", json.dumps(((await _list("night_done")) + [d])[-40:]))


async def coming() -> list:
    """Hali boshlanmagan kechalar: [(kun, kaliti, vaqti)]."""
    done = await _list("night_done")
    return [(d, k, opening(d)) for d, (k, _) in plan().items() if opening(d) + NIGHT_LATE_MIN * 60 > game.now() and d not in done]


async def echo() -> str:
    """Hikoya o'yin natijasiga qarab ochiladi: taxtda kim, oxirgi bosqin qanday tugagan."""
    from . import kisaki
    s, hq = await kisaki.state(), await game.get_hq()
    don = await game.get_player(hq["owner_id"]) if hq["owner_id"] else None
    if s and s["stage"] == "throne" and game.garrison(hq):
        return "🏴 Bu kecha chorrahada begona bayroq hilpirayapti. Shaharda hamma past ovozda gapiradi."
    inv = await db.one("SELECT * FROM invasion WHERE done=1 AND result IN ('win','lose') AND arrive_at>? ORDER BY id DESC LIMIT 1", game.now() - 7 * 86400)
    if inv and inv["result"] == "lose":
        return f"🩹 {esc(inv['city'])}liklardan qolgan yara hali bitmagan. Devorlarda yarmi o'chirilgan begona belgilar."
    if don:
        return f"🎩 Taxtda <b>{esc(don['gang'])}</b>. Bugun esa uning ham gapi hammaniki bilan teng."
    if inv:
        return f"🎗 {esc(inv['city'])}dan kelganlar qaytib ketganiga hali ko'p bo'lmadi. Shahar o'ziga ishonadigan bo'lib qoldi."
    return "🌃 Taxt bo'sh. Shahar kimni kutayotganini o'zi ham bilmaydi."


# ------------------------------------------------------------------ boshlash
def road(d) -> int:
    """O'sha kungi bosqin necha soat yo'lda bo'ladi: kunduzi chiqqani kechqurun NIGHT_INV_TO da chegarada, kechqurungisi NIGHT_INV_H soatda."""
    h = local(opening(d)).hour if d in plan() else 24
    return NIGHT_INV_TO - h if h <= NIGHT_INV_TO - NIGHT_INV_H else NIGHT_INV_H


@db.whole
async def begin(bot, key, d="") -> str:
    """Kechani boshlaydi (d — taqvimdagi kuni). Boshlanmasa, sababi qaytadi."""
    if await now_on():
        return "Hozir boshqa kecha ketyapti."
    if key == "stroll":
        from . import stroll
        return "Uchlik allaqachon shaharda." if await stroll.now_on() else await stroll.begin(bot)
    if key == "inv":
        from . import invasion
        if await rest():
            return "Mavsum yakunlangan."
        return "" if await invasion.spawn(bot, hours=road(d), plan=await invasion.planned()) else "Hozir ham bosqin ketyapti."
    ts = game.now()
    s = {"on": 1, "key": key, "id": ts, "act": 0, "next": ts + (CUP_REG_MIN if key == "cup" else NIGHT_STEP_MIN) * 60, "picks": [], "story": []}
    await save(s)
    await db.run("DELETE FROM night_votes WHERE night<?", ts - 86400)
    from .ui import kb
    if key == "cup":
        await msg.group_post(bot, f"🏆 <b>TOM USTIDAGI TURNIR!</b>\n\n{await echo()}\n\nSakkiz qavatli uyning tomi. Arqon tortilgan maydon, tepada bitta chiroq. Hakam — oshxonadagi Riku: «Pastga tushirish yo'q. Qolgani mumkin».\n\n"
                             f"🦸 Eng kuchli <b>uydagi</b> personajingiz chiqadi. Ko'pi bilan {CUP_MAX} ta, ortiqcha bo'lsa qur'a.\n💪 Hech kim yaralanmaydi: ertaga hammasi joyida.\n"
                             f"🥇 {game.money(CUP_PRIZES[0])} · 🥈 {game.money(CUP_PRIZES[1])} · yarim finalchilarga {game.money(CUP_PRIZES[2])}\n⏱ Yozilish {CUP_REG_MIN} daqiqa.",
                             channel=False, markup=kb([[("✊ Personajimni chiqaraman", f"nv:{ts}:0:0")]]))
    else:
        n = NIGHTS[key]
        await msg.group_post(bot, f"🎬 <b>{n['title'].upper()}</b> {n['icon']}\n\n{await echo()}\n\nBugun ko'chada hech kim urishmaydi, lekin har {NIGHT_STEP_MIN} daqiqada <b>shahar yo'l tanlaydi</b>. "
                             "Ko'pchilik tanlagan yo'ldan ketamiz. To'g'ri yo'lning izi sahnaning ichida: diqqat bilan o'qing.", channel=False)
        await act_post(bot, s)
    await msg.broadcast(bot, f"🎬 <b>{title(key)}</b> boshlandi!\n\n" + ("Personajingizni tomga chiqarasizmi?" if key == "cup" else "Shahar yo'l tanlayapti. Sizning ovozingiz ham hal qiladi.")
                   + "\n🕊 Bu kecha hech kim hech narsa yo'qotmaydi.", kb([[("▶️ Kirish", "nt")]]))
    return ""


async def stop(bot, s) -> None:
    """Sahna qayta-qayta chiqmadi: kecha yakunsiz yopiladi, mavsum esa davom etadi."""
    await save(s | {"on": 0})
    await msg.group_post(bot, f"🎬 <b>{title(s['key'])}</b>\n\nBu kecha yakunsiz qoldi: texnik xato chiqdi. Hech kim hech narsa yo'qotmadi.", channel=False)


def act_text(s) -> str:
    scene, ask, opts = NIGHTS[s["key"]]["acts"][s["act"]]
    return f"🎞 <b>{s['act'] + 1}/{len(NIGHTS[s['key']]['acts'])}</b>\n\n{scene}\n\n❓ <b>{ask}</b>"


def buttons(s) -> list:
    if s["key"] == "cup":
        if s["act"] == 0:
            return [[("✊ Personajimni chiqaraman", f"nv:{s['id']}:0:0")]]
        return [[(f"{x[2]} {x[1]}"[:40], f"nv:{s['id']}:{s['act']}:{i}")] for i, x in enumerate(s["men"])] if len(s["men"]) == 2 else []
    return [[(o[0], f"nv:{s['id']}:{s['act']}:{i}")] for i, o in enumerate(NIGHTS[s["key"]]["acts"][s["act"]][2])]


async def act_post(bot, s, before="") -> None:
    from .ui import kb
    await msg.group_post(bot, before + act_text(s) + f"\n\n⏱ {NIGHT_STEP_MIN} daqiqa. Fikringiz o'zgarsa, boshqasini bosing.", channel=False, markup=kb(buttons(s)))


@db.whole
async def vote(uid, night, act, opt) -> str:
    """Tugma bosildi: javob matni."""
    s = await now_on()
    if not s or s["id"] != night or s["act"] != act:
        return "Bu sahna o'tib ketdi. Guruhdagi oxirgi xabarga qarang."
    if s["key"] == "cup" and act == 0:
        h = await fighter(uid)
        if not h:
            return "Uyda bo'sh, qorni to'q personajingiz yo'q. Qo'riqdagisini chaqiring yoki to'ydiring."
        if not await db.change("INSERT OR IGNORE INTO night_votes(night, act, user_id, opt) VALUES(?,?,?,?)", night, act, uid, h["id"]):
            return "Siz allaqachon yozilgansiz. Omad!"
        return f"✊ {heroes.name(h)} tomga chiqyapti. Omad!"
    choices = buttons(s)
    if not 0 <= opt < len(choices):
        return "Hozir tanlov yo'q, keyingi xabarni kuting."
    await db.run("INSERT INTO night_votes(night, act, user_id, opt) VALUES(?,?,?,?) ON CONFLICT(night, act, user_id) DO UPDATE SET opt=excluded.opt", night, act, uid, opt)
    return f"Tanladingiz: {choices[opt][0][0]}"


async def page(uid) -> tuple:
    """Bot ichidagi sahifa: hozirgi sahna va tugmalari."""
    s = await now_on()
    if not s:
        skip = await off()
        nxt = next(((d, k, at) for d, k, at in await coming() if d not in skip), None)
        return "🎬 <b>Mavsum kechalari</b>\n\nHozir voqea ketmayapti." + (f"\n\nKeyingisi: <b>{warplan.when(nxt[2])}</b>\n<i>{tease(nxt[1])}</i>" if nxt else ""), []
    mine = await db.val("SELECT opt FROM night_votes WHERE night=? AND act=? AND user_id=?", s["id"], s["act"], uid)
    rows = [[(("✅ " if mine is not None and (i == mine or s["key"] == "cup" and s["act"] == 0) else "") + r[0][0], r[0][1])] for i, r in enumerate(buttons(s))]
    left = f"\n\n⏱ {game.left(max(60, s['next'] - game.now()))}dan keyin davomi"
    if s["key"] == "cup":
        return (f"🏆 <b>Tom ustidagi turnir</b>\n\n" + ("Eng kuchli uydagi personajingiz chiqadi. Hech kim yaralanmaydi." if s["act"] == 0 else
                "❓ <b>Finalda kim yutadi?</b> To'g'ri topganlarga " + game.money(CUP_GUESS) if rows else "Janglar guruhda ketyapti.") + left), rows
    return act_text(s) + left, rows


# ------------------------------------------------------------------ ssenariyli kecha
@db.whole
async def turn(bot, s) -> None:
    """Sahna yopildi: shahar tanlovi, keyingi sahna yoki tugash."""
    n = NIGHTS[s["key"]]
    scene, ask, opts = n["acts"][s["act"]]
    got = {r["opt"]: r["c"] for r in await db.all("SELECT opt, COUNT(*) c FROM night_votes WHERE night=? AND act=? GROUP BY opt", s["id"], s["act"])}
    total = sum(got.values())
    if total:
        most = max(got.values())
        i = random.choice([k for k, c in got.items() if c == most])
        head = f"🗳 Shahar tanladi: <b>{opts[i][0]}</b> ({got[i]}/{total})"
    else:           # hech kim ovoz bermadi: shahar o'rtacha yo'ldan ketadi
        i = next((k for k, o in enumerate(opts) if o[1] == 1), 0)
        head = f"🗳 Hech kim tanlamadi, voqea o'zi ketdi: <b>{opts[i][0]}</b>"
    s["picks"].append(i)
    s["story"].append([scene, opts[i][2]])
    res = f"{head}\n\n{opts[i][2]}\n\n➖➖➖➖➖➖\n\n"
    if s["act"] + 1 < len(n["acts"]):
        s["act"] += 1
        s["next"] = max(s["next"] + NIGHT_STEP_MIN * 60, game.now() + 120)
        await save(s)
        await act_post(bot, s, res)
        return
    s["on"] = 0
    await save(s)
    await ending(bot, s, res)


@db.whole
async def ending(bot, s, res="") -> None:
    n = NIGHTS[s["key"]]
    score = sum(n["acts"][a][2][o][1] for a, o in enumerate(s["picks"])) / max(1, len(s["picks"]))
    k = 2 if score >= 1.5 else 1 if score >= .8 else 0
    pts, first = {}, {}
    for r in await db.all("SELECT user_id, act, opt FROM night_votes WHERE night=? ORDER BY rowid", s["id"]):
        pts[r["user_id"]] = pts.get(r["user_id"], 0) + n["acts"][r["act"]][2][r["opt"]][1]
        first.setdefault(r["user_id"], len(first))
    top = sorted(pts, key=lambda u: (-pts[u], first[u]))
    names = {r["user_id"]: r["gang"] for u in range(0, len(top), 500) for r in await db.all(f"SELECT user_id, gang FROM players WHERE user_id IN ({','.join('?' * len(top[u:u + 500]))})", *top[u:u + 500])}
    top = [u for u in top if u in names]
    with db.source("night"):
        for u in top:
            await reward(u, pts[u] * NIGHT_YUAN + NIGHT_END[k], 0, pts[u] * NIGHT_XP)
    best = [u for u in top if pts[u]][:5]
    await book.add("night", s["id"], head=n["title"], sub="Urushsiz kecha", art=n["art"], big=1, gang=names[best[0]] if best else "",
                   parts=[x for a, b in s["story"] for x in (a, b)] + [n["end"][k]] + (["O'sha kecha eng ziyrak bo'lganlar: " + ", ".join(names[u] for u in best) + "."] if best else []))
    await msg.group_post(bot, f"{res}🎬 <b>{n['title'].upper()}: OXIRI</b>\n\n{n['end'][k]}" + (
        "\n\n🧠 <b>Kechaning ziyraklari:</b>\n" + "\n".join(f"{i}. {esc(names[u])} — {pts[u]}/{2 * len(n['acts'])}" for i, u in enumerate(best, 1)) if best else "")
        + (f"\n\n🎁 Qatnashgan {len(top)} ta to'da: har to'g'ri qadam uchun {NIGHT_YUAN} ¥ va {NIGHT_XP} obro'" + (f", shahar yo'li uchun yana {NIGHT_END[k]} ¥" if NIGHT_END[k] else "") + "." if top else ""), channel=False)
    for u in top:
        await msg.notify(bot, u, f"🎬 <b>{n['title']}</b> tugadi.\n\n🧠 Ziyrakligingiz: {pts[u]}/{2 * len(n['acts'])}\n🎁 +{pts[u] * NIGHT_YUAN + NIGHT_END[k]} ¥, +{pts[u] * NIGHT_XP} obro'\n\nTo'liq hikoya guruhda, keyin esa mavsum komiksida.")


# ------------------------------------------------------------------ turnir
async def fighter(uid, hid=None):
    """O'yinchining turnirga chiqadigan personaji: uydagi, qorni to'q, eng kuchlisi."""
    hs = [h for h in await heroes.mine(uid) if h["status"] == "home" and heroes.fit(h) and hid in (None, h["id"])]
    return max(hs, key=lambda h: heroes.stats(h)["pw"], default=None)


CUP_LINES = ["{a} birinchi daqiqada oldinga o'tdi va boshqa orqaga qaytmadi.", "{b} uch marta yiqitdi, {a} uch marta turdi. To'rtinchisida {b} yiqildi.",
             "{a} arqonga suyanib kutdi. {b} shoshildi. Shu yerda hammasi hal bo'ldi.", "Uzoq davom etdi. Oxirida ikkalasi ham kulib yubordi, lekin {a} tik turgan edi.",
             "{b} kuchliroq urdi. {a} esa aniqroq.", "Chiroq o'chib-yondi. Yonganda {b} yerda, {a} esa undan ko'proq hayron edi.",
             "{a} chap tomonga aldadi. {b} ishondi.", "Riku yettigacha sanadi. {b} sakkizda turdi. {a} qo'l uzatib ko'tardi.",
             "{b} deyarli yutgan edi. «Deyarli» degan so'z {a}ga juda yoqadi.", "Bitta zarba. Faqat bitta. Keyin {a} uzr so'radi."]


def bare(text) -> str:
    """Komiks uchun: belgilar (emoji) olib tashlanadi."""
    return re.sub(r"[^\w\s.,:;!?«»()'’—-]+ ?", "", re.sub(r"<[^>]+>", "", text)).strip()


def duel(a, b) -> int:
    """0 — a yutdi, 1 — b. Kuchi ko'pi ko'proq yutadi, lekin kutilmagan natija ham bo'lib turadi."""
    x, y = a[3] ** CUP_EDGE, b[3] ** CUP_EDGE
    return int(random.random() >= x / (x + y))


@db.whole
async def cup(bot, s) -> None:
    from .ui import kb
    if s["act"] == 0:
        s["men"] = []
        for r in await db.all("SELECT v.user_id, v.opt, p.gang FROM night_votes v JOIN players p ON p.user_id=v.user_id WHERE v.night=? AND v.act=0 AND p.banned=0", s["id"]):
            if h := await fighter(r["user_id"], r["opt"]):
                s["men"].append([r["user_id"], r["gang"], heroes.name(h), heroes.stats(h)["pw"]])
        random.shuffle(s["men"])
        s["men"] = s["men"][:CUP_MAX]
        if len(s["men"]) < 2:
            s["on"] = 0
            await save(s)
            await msg.group_post(bot, "🏆 Tomga yetarli personaj chiqmadi. Riku chiroqni o'chirib, uyiga ketdi. Keyingi safar!", channel=False)
            return
    men, wins, lines = s["men"], [], []
    final = len(men) == 2 and s["act"] > 0
    size = 1                                    # birinchi bosqichda 16, 8, 4, 2 ga keltiriladi: ortiqchasi jangsiz o'tadi
    while size * 2 < len(men):
        size *= 2
    fights = len(men) - size
    if len(men) == 2 and not final:             # atigi ikki kishi yozilgan: darrov finalga taxmin
        fights = 0
    for i in range(fights):
        a, b = men[2 * i], men[2 * i + 1]
        w, l = (b, a) if duel(a, b) else (a, b)
        wins.append(w)
        s.setdefault("out", []).append(l)
        lines.append(f"🥊 {a[2]} ({esc(a[1])}) — {b[2]} ({esc(b[1])})\n<i>{random.choice(CUP_LINES).format(a=w[2], b=l[2])}</i>\n➡️ <b>{esc(w[1])}</b>")
    rest = men[2 * fights:]
    s["men"] = wins + rest
    if final:
        s["on"] = 0
        await save(s)
        await cup_end(bot, s, wins[0], s["out"][-1], lines[0])
        return
    s["act"] += 1
    s["next"] = game.now() + CUP_STEP_MIN * 60
    await save(s)
    text = (f"🏆 <b>{'1/' + str(size) + ' final' if size > 1 else 'Yarim final'}</b>\n\n" + "\n\n".join(lines)
            + (f"\n\n🎟 Jangsiz o'tganlar: {', '.join(esc(m[1]) for m in rest)}" if rest and lines else ""))
    if len(s["men"]) == 2:
        a, b = s["men"]
        text += f"\n\n🔥 <b>FINAL {CUP_STEP_MIN} DAQIQADAN KEYIN!</b>\n{a[2]} ({esc(a[1])}) — {b[2]} ({esc(b[1])})\n\n❓ Kim yutadi? To'g'ri topganlarga {game.money(CUP_GUESS)}."
    else:
        text += f"\n\n⏱ Keyingi davra {CUP_STEP_MIN} daqiqadan keyin."
    await msg.group_post(bot, text, channel=False, markup=kb(buttons(s)) if buttons(s) else None)


@db.whole
async def cup_end(bot, s, win, lose, line) -> None:
    semi = s["out"][:-1][-2:]
    pick = {r["user_id"]: r["opt"] for r in await db.all("SELECT user_id, opt FROM night_votes WHERE night=? AND act=?", s["id"], s["act"])}
    idx = s["last"].index(win[0])
    right = [u for u, o in pick.items() if o == idx]
    with db.source("night"):
        for m, y in [(win, CUP_PRIZES[0]), (lose, CUP_PRIZES[1])] + [(m, CUP_PRIZES[2]) for m in semi]:
            await reward(m[0], y, 0, NIGHT_XP * 4)
            await msg.notify(bot, m[0], f"🏆 Turnir tugadi: {m[2]} {'birinchi' if m is win else 'yaxshi jang qildi'}! +{game.money(y)}")
        for u in right:
            await reward(u, CUP_GUESS, 0, NIGHT_XP)
            await msg.notify(bot, u, f"🎯 Final g'olibini to'g'ri topdingiz: {esc(win[1])}! +{game.money(CUP_GUESS)}")
    await book.add("night", head="Tom ustidagi turnir", sub="Urushsiz kecha", art="versus", big=1, gang=win[1], foe=lose[1],
                   parts=["Sakkiz qavatli uyning tomi, tepada bitta chiroq. Riku hakam bo'ldi. Qoida bitta edi: pastga tushirish yo'q.", bare(line.split("\n")[1]),
                          f"Finalda {win[1]} ({bare(win[2])}) {lose[1]} ({bare(lose[2])}) ustidan g'alaba qildi. Keyin ikkalasi tom chetida o'tirib, bitta kosadan suv ichdi."])
    await msg.group_post(bot, f"🏆 <b>FINAL</b>\n\n{line}\n\n🥇 <b>{esc(win[1])}</b>, {win[2]} — {game.money(CUP_PRIZES[0])}\n🥈 {esc(lose[1])}, {lose[2]} — {game.money(CUP_PRIZES[1])}"
                         + "".join(f"\n🥉 {esc(m[1])}, {m[2]} — {game.money(CUP_PRIZES[2])}" for m in semi) + (f"\n\n🎯 G'olibni {len(right)} kishi to'g'ri topdi: har biriga {game.money(CUP_GUESS)}." if right else ""), channel=False)


# ------------------------------------------------------------------ taqvim
def tease(key) -> str:
    return NIGHTS[key]["tease"] if key in NIGHTS else OTHER[key][2]


async def teaser(bot, d) -> None:
    """Kunduzi guruhga: bugun kechasi nima kutilyapti (voqeaning o'zi oshkor qilinmaydi)."""
    days, skip = plan(), await off()
    if d in days and d not in skip:
        if game.now() >= opening(d):            # ertalab boshlangan bosqin: e'lon qilib bo'lingan
            return
        await msg.group_post(bot, f"🎬 <b>BUGUN KECHASI, {days[d][1]}</b>\n\n{tease(days[d][0])}", channel=False)
        return
    w = await warplan.coming()
    if w and day(w[0]) == d and await db.get_setting("season_plan"):
        tomorrow = (local() + timedelta(days=1)).strftime("%Y-%m-%d")
        await msg.group_post(bot, f"⚔️ <b>BUGUN KECHASI, {local(w[0]):%H:%M}: ICHKI NIZOLAR</b>\n\n" + random.choice(WAR_TEASE)
                             + (f"\n\n🎬 Ertaga esa: <i>{tease(days[tomorrow][0])}</i>" if tomorrow in days and tomorrow not in skip else ""), channel=False)


WAR_TEASE = ["Tokioning ichki hisob-kitoblari yana ochildi. Kecha bir stolda o'tirganlar bugun bir ko'chani talashadi.",
             "Do'kondorlar pardalarini erta tushiryapti. Ular urushni bizdan oldin sezadi.",
             "Ko'chalarda motorlar qizitilyapti. Bir hafta kutilgan qasoslar bugun navbatga turdi.",
             "Bugun ikki soat ichida kimdir ko'cha oladi, kimdir ko'cha beradi. Uchinchisi yo'q.",
             "Oshpaz bugun qozonni ikki baravar katta oldi: urushdan keyin hamma och keladi."]


@db.whole
async def step(bot) -> None:
    """Vaqti kelgan sahna yopiladi."""
    s = await now_on()
    if not s or game.now() < s["next"]:
        return

    async def go(_):
        if s["key"] == "cup":
            s["last"] = [m[0] for m in s.get("men", [])]
            await cup(bot, s)
        else:
            await turn(bot, s)
    old = json.loads(json.dumps(s))
    await db.each("kecha sahnasi", [{"id": f"{s['id']}:{s['act']}"}], go, lambda _: stop(bot, old))


async def tick(bot) -> None:
    ts, d, days = game.now(), day(), plan()
    busy = await now_on()
    await step(bot)
    if await rest():
        return

    async def tell(_):
        await db.set_setting("night_tease", d)
        await teaser(bot, d)

    async def start(_):
        await passed(d)
        if d not in await off():
            why = await begin(bot, days[d][0], d)
            if why:
                log.warning("kecha boshlanmadi: %s", why)
    if NIGHT_TEASE_H <= local().hour < NIGHT_TEASE_H + 5 and await db.get_setting("night_tease") != d:
        await db.each("kecha xabari", [{"id": d}], tell, lambda _: db.set_setting("night_tease", d))
    if d in days and not busy and 0 <= ts - opening(d) < NIGHT_LATE_MIN * 60 and d not in await _list("night_done"):
        await db.each("kecha boshlanishi", [{"id": d}], start, lambda _: passed(d))


async def startup(bot) -> None:
    """Admin o'zgartirgan kunlar xotiraga olinadi. Bir marta: haftalik urush jadvali kunora jadvalga o'tadi."""
    remember(json.loads(await db.get_setting("night_plan") or "{}"))
    if not await db.get_setting("season_plan"):
        plan = json.loads(await db.get_setting("war_plan") or "null")
        if plan and plan["w"] and game.now() < opening(max(SEASON_NIGHTS)):
            await warplan.save(plan | {"w": {}, "alt": list(WAR_ALT)})
            await db.set_setting("season_plan", 1)
    elif await db.get_setting("season_plan") == "1":          # bir marta: admin bexosdan o'chirib qo'ygan kunora jadval 3-yanvardan tiklanadi
        plan = await warplan.load()
        if not (plan["w"] or plan["once"] or plan.get("alt")) and game.now() < opening(max(SEASON_NIGHTS)):
            plan["alt"] = [(await warplan.first_alt()).isoformat(), *WAR_ALT[1:]]
            await warplan.save(plan)
            await warplan.skip_now(plan)
            log.info("kunora urush jadvali tiklandi: %s", plan["alt"][0])
        await db.set_setting("season_plan", 2)
