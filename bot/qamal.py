"""🏴 Qamal: urush kuni raqib to'da eng kuchli ittifoqlarning bir nechta ko'chasiga birdan bostirib keladi.

QAMAL_LEAD soat oldin xabar chiqadi: qaysi ko'chaga nechta va qanday yigit kelishi ko'rinadi, ittifoqdoshlar bir-birining ko'chasiga qo'riqchi yubora oladi.
Har ko'chaga kelayotgan guruh raids jadvalida (kind='qamal', home — to'da nomi) turadi, jangini raiders.roam_step hisoblaydi.
settings.qamal = [{"id", "cid", "name", "gang", "text", "at", "lead", "rows": {raid: [ko'chasi, egasi, soni]}, "men": {raid: {kim: nechta yigit bilan}}, "told": 0}];
settings.qamal_rest = {ittifoq: oxirgi qamal vaqti}."""
import json
import random

from . import book, db, game, heroes, msg, warplan
from .data import *  # noqa: F401,F403
from .progress import local, reward

esc, money, num = game.esc, game.money, game.num
HOUR, DAY = 3600, 86400

# {a} — ittifoq nomi, {n} — ko'chalar soni
GANGS = {
    "Moebius": ["Ertalab Shibuyadagi uchta devorda bitta yozuv paydo bo'ldi: «MOEBIUS QAYTDI». Tushga yaqin yana to'rtta. Oxirgisi <b>{a}</b> ko'chasida, bo'yog'i hali nam.\n\nHarflar tagida soat yozilgan. Hazilga o'xshamaydi.",
                "Novvoyxonaga begona yigit kirdi, o'ttizta bulochka oldi va pul o'rniga xat qoldirdi: «Bugun <b>{a}</b> ko'chalarida bo'lamiz. Choy qo'yib turinglar. Moebius».\n\n— Bulochkaga ham to'lamadi, — dedi novvoy."],
    "Qora Ajdarlar": ["Oq formali yigitlar bosh ko'chadan saf tortib o'tdi: bir xil qadam, bir xil sukut. Kimdir hazillashmoqchi edi, hazili tomog'ida qoldi.\n\nBurchakda bittasi to'xtadi: «<b>{a}</b>ga ayting, bugun kelamiz. Biz kechikmaymiz».",
                      "Kir yuvish do'koni egasi hayron: bir kunda yuzta oq formani dazmollatib ketishdi.\n\n— To'ymi? — so'radi u.\n— Yo'q, — deyishdi. — <b>{a}</b> bilan uchrashuv."],
    "Tenjiku": ["Yokogamadan kelgan poyezddan qizil kiyimli yigitlar tusha boshladi. Chipta nazoratchisi to'rtinchi vagonda sanashni to'xtatdi.\n\n— Qayoqqa bunaqa ko'pchilik bo'lib? — so'radi u.\n— Mehmonga, — javob berishdi. — <b>{a}</b> hali bilmaydi.",
                "Bandargohdagi omborda yuzta qizil palto osig'liq turardi. Tushdan keyin qorovul kirib qarasa, ilgichlar bo'sh, yerda esa xarita: <b>{a}</b>ning {n} ta ko'chasi qalam bilan o'ralgan."],
    "Rokuhara Tandai": ["Roppongida uchta klub birdan yopildi. Eshigida bitta qog'oz: «Hamma ishga chiqdi».\n\nQanaqa ish ekanini <b>{a}</b> bugun biladi.",
                        "Notanish raqamdan surat keldi: xaritada {n} ta nuqta, hammasi <b>{a}</b> ko'chalari. Tagida bitta gap: «Yo'lni o'zimiz topamiz, rahmat. Rokuhara Tandai»."],
}
END = {
    "all": ["Oxirgi motor burchakda ko'zdan yo'qoldi. Ortida bitta poyabzal qoldi, chap oyoqniki. Egasi qaytib kelmadi.",
            "— Ular ko'p edi-ku, — dedi bozorchi chol.\n— Biz ham yolg'iz emas ekanmiz, — javob berdi kimdir."],
    "some": ["Ko'chalarning bir qismida chiroq yondi, bir qismida yo'q. Ertaga hamma shu haqda gapiradi, faqat past ovozda.",
             "— Yutdikmi, yutqazdikmi? — so'radi yosh yigit.\n— Qaysi ko'chada turganingga qarab, — dedi kattasi."],
    "none": ["Kimdir kech keldi, kimdir umuman kelmadi. Ittifoq bo'lish uchun bitta nom yetmas ekan.",
             "Ular ketishdi, bayrog'i esa qoldi. Uni yechib olishga hech kim kelmadi."],
}


# ------------------------------------------------------------------ holati
async def load() -> list:
    return json.loads(await db.get_setting("qamal") or "[]")


async def save(all_) -> None:
    await db.set_setting("qamal", json.dumps(all_, ensure_ascii=False) if all_ else "")


async def enabled() -> bool:
    return await db.get_setting("qamal_off") != "1"


async def mine(p):
    """Shu o'yinchining ittifoqi qamalda bo'lsa — o'sha qamal."""
    cid = p["commander_id"]
    return next((s for s in await load() if s["cid"] == cid), None) if cid else None


async def find(rid):
    """(hamma qamallar, shu guruh qatnashayotgani)"""
    all_ = await load()
    return all_, next((s for s in all_ if str(rid) in s["rows"]), None)


# ------------------------------------------------------------------ kimga
async def targets(at, busy=()) -> list:
    """Qamal qilsa bo'ladigan ittifoqlar, kuchlisidan boshlab: [{cid, name, power, streets: [(ko'cha, egasi)]}]. at — yetib kelish vaqti."""
    ts, out = game.now(), []
    for a in await db.all("SELECT a.cid, a.name FROM alliances a JOIN players p ON p.user_id=a.cid AND p.banned=0"):
        if a["cid"] in busy:
            continue
        streets, power = [], 0
        for p in await game.alliance_members(a["cid"]):
            if p["banned"] or p["boss"] or p["last_seen"] <= ts - RAID_ACTIVE_DAYS * DAY:            # o'ynamayotganlar yordamga kelolmaydi: kuchi ham hisobga kirmaydi
                continue
            power += await db.val(f"SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=? AND m.secret=0 AND m.status IN ('home','guard')", p["user_id"])
            if p["shield_until"] > at or await game.territory_count(p["user_id"]) < 2 or await db.val("SELECT 1 FROM raids WHERE target=? AND done=0", p["user_id"]):
                continue
            t = await db.one("SELECT t.id FROM territories t WHERE t.owner_id=? AND t.special=0 AND t.shield_until<=? AND NOT EXISTS(SELECT 1 FROM attacks a WHERE a.territory_id=t.id AND a.done=0) "
                             "ORDER BY (SELECT COUNT(*) FROM members m WHERE m.territory_id=t.id AND m.status='guard'), t.tier, t.level DESC LIMIT 1", p["user_id"], at)
            if t:
                streets.append((t["id"], p["user_id"]))
        if len(streets) >= QAMAL_GANGS:
            out.append({"cid": a["cid"], "name": a["name"], "power": power, "streets": streets})
    return sorted(out, key=lambda x: -x["power"])


async def rested(busy=()) -> set:
    """Yaqinda qamal bo'lgan ittifoqlar."""
    rest = json.loads(await db.get_setting("qamal_rest") or "{}")
    return {int(c) for c, at in rest.items() if at > game.now() - QAMAL_REST_D * DAY} | set(busy)


def compose(power, main, size=QAMAL_SIZE) -> dict:
    """Shuncha kuchga yetadigan guruh: bitta tur ko'pchilik, ikkinchisi aralash. size — kamida va ko'pi bilan necha kishi."""
    other = random.choice([u for u in UNITS if u != main])
    lo, hi = size
    k = min(1, hi / max(1, power * QAMAL_MAIN / game.unit_power(main) + power * (1 - QAMAL_MAIN) / game.unit_power(other)))
    units = {main: max(round(lo * QAMAL_MAIN), round(power * k * QAMAL_MAIN / game.unit_power(main))), other: max(round(lo * (1 - QAMAL_MAIN)), round(power * k * (1 - QAMAL_MAIN) / game.unit_power(other)))}
    return {u: units[u] for u in UNITS if u in units}


# ------------------------------------------------------------------ boshlanishi
@db.whole
async def begin(bot, x, lead=QAMAL_LEAD * HOUR, gang="") -> dict:
    """Qamal yo'lga chiqadi. x — targets() dan bittasi."""
    ts, all_ = game.now(), await load()
    used = {s["gang"] for s in all_} | {await db.get_setting("qamal_gang")}
    gang = gang or random.choice([g for g in GANGS if g not in used] or list(GANGS))
    streets = random.sample(x["streets"], min(QAMAL_FRONTS, len(x["streets"])))
    weight = [random.uniform(0.8, 1.2) for _ in streets]
    kinds = random.sample(list(UNITS), len(UNITS))          # har ko'chada boshqa tur ko'pchilik: to'g'ri odam yuborish muhim
    s = {"id": ts, "cid": x["cid"], "name": x["name"], "gang": gang, "text": random.choice(GANGS[gang]).format(a=esc(x["name"]), n=len(streets)), "at": ts + lead, "lead": lead,
         "rows": {}, "men": {}, "told": int(lead <= 2 * QAMAL_REMIND_MIN * 60)}
    while any(o["id"] == s["id"] for o in all_):
        s["id"] += 1
    for i, (tid, uid) in enumerate(streets):
        units = compose(x["power"] * QAMAL_PART * weight[i] / sum(weight), kinds[i % len(kinds)])
        rid = await db.run("INSERT INTO raids(units, home, by_uid, at, target, territory_id, arrive_at, created, kind, stage) VALUES(?,?,0,?,?,?,?,?,'qamal','go')",
                           json.dumps(units), gang, ts, uid, tid, ts + lead, ts)
        s["rows"][str(rid)] = [tid, uid, sum(units.values())]
    await save(all_ + [s])
    rest = {c: at for c, at in json.loads(await db.get_setting("qamal_rest") or "{}").items() if at > ts - QAMAL_REST_D * DAY}
    await db.set_setting("qamal_rest", json.dumps(rest | {str(x["cid"]): ts}))
    await db.set_setting("qamal_gang", gang)
    n, clock = len(streets), f"{local(s['at']):%H:%M}"
    await msg.group_post(bot, f"🏴 <b>QAMAL!</b>\n\n{s['text']}\n\n⚔️ <b>{gang}</b> soat <b>{clock}</b> da <b>{esc(x['name'])}</b> ittifoqining <b>{n} ta ko'chasiga birdan</b> bostirib kiradi.\n"
                              "🤝 Yolg'iz to'da ushlab qololmaydi. Ittifoqdoshlar, birlashing!", channel=False)
    text = (f"🏴 <b>QAMAL! {gang} ittifoqingizga kelyapti</b>\n\n{s['text']}\n\n⏱ Soat <b>{clock}</b> da ({game.left(lead)}dan keyin) shu ko'chalarga birdan kirishadi:\n\n{{f}}\n\n"
            "🛡 Har bir ko'chaga <b>hamma ittifoqdosh</b> qo'riqchi yubora oladi. Tarkibiga qarab, ustun tur yuboring.\n"
            f"💔 Himoyasiz ko'chani egallashadi: {ROAM_HOLD_H} soatda haydalmasa, egasiz qoladi.\n"
            f"🎁 Saqlangan har ko'cha uchun qatnashganlarga pul (har dushmanga {QAMAL_POT} ¥, yuborgan odamingizga qarab bo'linadi) va {QAMAL_XP} obro'. Hammasini saqlasangiz, ikki barobar!")
    await tell(bot, s, text)
    return s


async def fronts(s, hot=False) -> str:
    """Ko'chalar ro'yxati: kimniki, qancha dushman, hozir nechta qo'riqchi. hot — faqat hali hal bo'lmaganlari."""
    out = []
    for i, (rid, (tid, uid, n)) in enumerate(s["rows"].items(), 1):
        r, t, p = await db.one("SELECT * FROM raids WHERE id=?", int(rid)), await game.get_territory(tid), await game.get_player(uid)
        if not r or not t or hot and r["done"]:
            continue
        units, guards = json.loads(r["units"]), len(await game.guards_at(tid))
        ts = game.now()
        state = ("✅ saqlandi" if r["result"] == "def" else "💔 egasiz qoldi" if r["result"] == "lost" else "🏠 o'zida qoldi, lekin talandi" if r["result"] == "loot" else "▫️ ketishdi") if r["done"] else (
            f"🛡 qo'riqda: <b>{num(guards)}</b> kishi" + (" ⚠️" if guards < sum(units.values()) / 2 else "") + ("" if r["stage"] == "go" else f"\n     ⚔️ jang {game.left(max(60, r['until'] - ts))}da" if r["stage"] == "clash"
                                                                                                                      else f"\n     🏴 egallab turibdi, {game.left(max(60, r['hold_until'] - ts))} qoldi"))
        out.append(f"{i}. 📍 <b>{esc(game.tname(t))}</b> — {esc(p['gang']) if p else '?'}\n     " + ("" if r["done"] else f"🏴 {num(sum(units.values()))} kishi: {game.count_str(units)}\n     ") + state)
    return "\n".join(out)


async def rows(s) -> list:
    """Hali hal bo'lmagan ko'chalarga qo'riqchi yuborish tugmalari."""
    from .ui import cut, grid
    live = {str(r["id"]) for r in await db.all("SELECT id FROM raids WHERE kind='qamal' AND done=0")}
    return grid([(cut(f"🛡 {i}. {(await game.get_territory(tid))['name']}"), f"g:{tid}") for i, (rid, (tid, _, _)) in enumerate(s["rows"].items(), 1) if rid in live], 2)


async def tell(bot, s, text, skip=()) -> None:
    """Hamma ittifoqdoshga. {f} — ko'chalar ro'yxati."""
    from .ui import kb
    if "{f}" in text:
        text = text.replace("{f}", await fronts(s, True))
    mk = kb(await rows(s) + [[("🏴 Qamal holati", "qm")]])
    for p in await game.alliance_members(s["cid"]):
        if p["user_id"] not in skip and not p["banned"]:
            await msg.notify(bot, p["user_id"], text, mk)


# ------------------------------------------------------------------ jang paytida (raiders.roam_step chaqiradi)
async def joined(r) -> None:
    """Jang boshlanyapti: shu ko'chada kimning nechta yigiti turgani yozib qolinadi, mukofot shunga qarab bo'linadi."""
    all_, s = await find(r["id"])
    if not s:
        return
    got = s["men"].setdefault(str(r["id"]), {})
    for m in await db.all("SELECT owner_id, COUNT(*) n FROM members WHERE territory_id=? AND status='guard' GROUP BY owner_id", r["territory_id"]):
        got[str(m["owner_id"])] = got.get(str(m["owner_id"]), 0) + m["n"]
    for h in await heroes.guards_of(await game.get_territory(r["territory_id"])):
        got[str(h["user_id"])] = got.get(str(h["user_id"]), 0) + QAMAL_MEN
    await save(all_)


async def alarm(bot, p, t, text) -> None:
    """Ko'cha egasidan boshqa ittifoqdoshlarni yordamga chaqiradi."""
    from .ui import kb
    for a in await game.alliance_members(p["commander_id"]) if p["commander_id"] else []:
        if a["user_id"] != p["user_id"] and not a["banned"]:
            await msg.notify(bot, a["user_id"], text, kb([[("🤝 Yordam yuborish", f"g:{t['id']}"), ("🏴 Qamal holati", "qm")]]))


# ------------------------------------------------------------------ yakuni
@db.whole
async def finish(bot, s) -> None:
    await save([x for x in await load() if x["id"] != s["id"]])
    res = {str(r["id"]): r["result"] for r in await db.all("SELECT id, result FROM raids WHERE id IN (SELECT value FROM json_each(?))", json.dumps([int(x) for x in s["rows"]]))}
    held = [k for k in s["rows"] if res.get(k) == "def"]
    full, n, a, gang = len(held) == len(s["rows"]), len(s["rows"]), esc(s["name"]), s["gang"]
    key = "all" if full else "some" if held else "none"
    end, pay, xp = random.choice(END[key]), {}, {}
    for k in held:
        men, pot = s["men"].get(k, {}), s["rows"][k][2] * QAMAL_POT * (QAMAL_FULL if full else 1)
        for u, m in men.items():
            pay[int(u)] = pay.get(int(u), 0) + round(pot * m / sum(men.values()))
            if m >= QAMAL_MEN:
                xp[int(u)] = xp.get(int(u), 0) + QAMAL_XP * (QAMAL_FULL if full else 1)
    with db.source("qamal"):
        for u in pay:
            await reward(u, pay[u], 0, xp.get(u, 0))
    total = sum(x[2] for x in s["rows"].values())
    lost = [k for k in s["rows"] if res.get(k) == "lost"]
    head = {"all": "🏆 <b>QAMAL QAYTARILDI!</b>", "some": "🏴 <b>QAMAL TUGADI</b>", "none": "💔 <b>QAMAL TUGADI</b>"}[key]
    sums = (f"<b>{a}</b> ittifoqi <b>{gang}</b>ning {num(total)} yigitini {n} ta ko'chada to'xtatdi. Birorta ko'cha ham ketmadi!" if full
            else f"<b>{a}</b> ittifoqi {n} ta ko'chadan {len(held)} tasini <b>{gang}</b>dan saqlab qoldi." if held else f"<b>{a}</b> ittifoqi <b>{gang}</b>ni hech bir ko'chada to'xtata olmadi.")
    sums += f"\n💔 Egasiz qolgan ko'chalar: {len(lost)}" if lost else ""
    await msg.group_post(bot, f"{head}\n\n{end}\n\n{sums}", channel=False)
    from .ui import kb
    for p in await game.alliance_members(s["cid"]):
        u = p["user_id"]
        await msg.notify(bot, u, f"{head}\n\n{end}\n\n{sums}\n\n" + (f"🎁 Sizga: +{money(pay[u])}" + (f", +{xp[u]} obro'" if u in xp else "") if u in pay else "🎁 Bu safar mukofot yo'q: u saqlab qolingan ko'chada yigitlari turganlarga beriladi."),
                         kb([[("🤝 Ittifoq", "ally")]]))
    lines = []
    for k, (tid, uid, m) in s["rows"].items():
        t, p = await game.get_territory(tid), await game.get_player(uid)
        lines.append(f"{esc(t['name'])} ({esc(p['gang']) if p else '?'}): {m} yigitga qarshi. " + {"def": "Saqlandi.", "lost": "Egasiz qoldi.", "loot": "Talandi, lekin o'zida qoldi."}.get(res.get(k), "Kelganlar ortga qaytdi."))
    await book.add("night", s["at"], head="Qamal", sub=f"{gang} va {a}", art="face_off" if key != "none" else "ruin", big=1, foe=gang,
                   parts=[s["text"], *lines, end])


@db.whole
async def stop(bot, sid, quiet=False) -> bool:
    """Admin bekor qildi: kelganlar qaytib ketadi, hech kimga zarar ham, mukofot ham yo'q."""
    all_ = await load()
    s = next((x for x in all_ if x["id"] == int(sid)), None)
    if not s:
        return False
    await db.run("UPDATE raids SET done=1, result='gone' WHERE done=0 AND id IN (SELECT value FROM json_each(?))", json.dumps([int(x) for x in s["rows"]]))
    await save([x for x in all_ if x is not s])
    if not quiet:
        text = f"🕊 <b>{s['gang']} ortga qaytdi.</b>\nQamal bekor bo'ldi, <b>{esc(s['name'])}</b> ittifoqi ko'chalari tinch."
        await msg.group_post(bot, text, channel=False)
        for p in await game.alliance_members(s["cid"]):
            await msg.notify(bot, p["user_id"], text)
    return True


# ------------------------------------------------------------------ jadval
async def opening(ahead=False):
    """Eng yaqin urush oldidan qamal xabari chiqadigan vaqt: (xabar vaqti, urush boshlanishi) yoki None. Tunda xabar chiqmaydi. ahead — hali kelmagani."""
    ts = game.now()
    for war, _ in warplan.times(await warplan.load()):
        at = war - (QAMAL_BEFORE + QAMAL_LEAD) * HOUR
        if war > ts and (at > ts or not ahead) and RAID_HOURS[0] - 1 <= local(at).hour < RAID_HOURS[1]:
            return at, war
    return None


async def start(bot, cid=0) -> tuple:
    """Admin boshlaydi: (qamal, bo'lmasa — None va sababi). cid — shu ittifoqqa, 0 — eng kuchlisiga."""
    from . import invasion
    if await invasion.current():
        return None, "Hozir bosqin ketyapti: shahar chegarada band."
    busy = {s["cid"] for s in await load()}
    if cid in busy:
        return None, "Bu ittifoq allaqachon qamalda."
    some = [x for x in await targets(game.now() + QAMAL_LEAD * HOUR, busy) if cid in (0, x["cid"])]
    return (await begin(bot, some[0]), "") if some else (None, f"Mos ittifoq yo'q: kamida {QAMAL_GANGS} ta faol to'dasining 2 tadan ochiq ko'chasi bo'lishi kerak.")


async def auto(bot, war) -> None:
    """Urush kuni: dam olgan eng kuchli ittifoqlarga. Urush vaqti surilsa ham, bir kunda bir marta."""
    await db.set_setting("qamal_war", f"{local():%Y-%m-%d}")
    lead = war - QAMAL_BEFORE * HOUR - game.now()
    some = await targets(game.now() + lead, await rested([s["cid"] for s in await load()]))
    for x in some[:QAMAL_MANY]:
        await begin(bot, x, lead)


async def remind(bot, s) -> None:
    all_ = await load()
    for x in all_:
        x["told"] = x["told"] or int(x["id"] == s["id"])
    await save(all_)
    await tell(bot, s, f"⏰ <b>{s['gang']} {game.left(s['at'] - game.now())}dan keyin keladi!</b>\n\n{{f}}\n\n⚠️ — qo'riqchi kam. Hali ulgurasiz!")


async def tick(bot) -> None:
    ts = game.now()
    for s in await load():
        if not s["told"] and s["at"] - QAMAL_REMIND_MIN * 60 <= ts < s["at"]:
            await db.each("qamal eslatmasi", [s], lambda x: remind(bot, x))
        elif not await db.val("SELECT 1 FROM raids WHERE done=0 AND id IN (SELECT value FROM json_each(?))", json.dumps([int(x) for x in s["rows"]])):
            await db.each("qamal yakuni", [s], lambda x: finish(bot, x), lambda x: stop(bot, x["id"], True))
    if not await enabled():
        return
    due = await opening()
    if due and due[0] <= ts < due[0] + QAMAL_LATE * 60 and await db.get_setting("qamal_war") != f"{local():%Y-%m-%d}":
        from . import invasion, season
        if not await invasion.current() and not await season.closed():
            await db.each("qamal", [{"id": due[1]}], lambda x: auto(bot, x["id"]), lambda x: db.set_setting("qamal_war", f"{local():%Y-%m-%d}"))
