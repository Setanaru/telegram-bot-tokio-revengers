"""🐍 Taxtdagi Kisakining ikkinchi hiylasi (bir martalik, 2027-01-01): o'rtancha sardorlarga «seni Don qilaman» deb yozadi.

PAWN_AT–PAWN_CLOSE: takliflar bittadan boradi, rozi bo'lganga vaqtincha odam (members.secret=1) va kuchli mototsikl beriladi.
Urushda chorrahaga hujum qilganlarning ko'chalariga orqadan zarba beradi: olingan ko'cha egasiz bo'lib, mahalliy bezorilar qo'riqiga o'tadi (planned). Keyin aldaydi: bergan hamma narsasini olib ketadi, har birining o'z odamlaridan
KIS_TURN qismini ham og'dirib, taxt himoyasiga qo'shadi. Taxtga o'zi hujum qilgan sherik shu zahoti «sotqin» bo'ladi.
Holat — settings.kis_pawns: {"stage": offer|war|done, "plan": [taklif vaqtlari], "men": {uid: {"st": offer|in|no|late|out, "at", "bikes", "job", "hits"}}, "foes": {uid: zarbalar}, "aids": [hujumlar]}."""
import json
import random

from . import db, game, msg
from .data import *  # noqa: F401,F403

now, esc, num = game.now, game.esc, game.num
WHO = "🐍 <b>Kisaki</b>"
GONE = "📵 <i>Bu raqam endi mavjud emas.</i>"
YES, WHY, NO = ("🤝 Roziman", "kp:yes"), ("❓ Nega aynan men?", "kp:why"), ("✋ Yo'q", "kp:no")
OFFER = ("{who}\n\n— <b>{gang}</b>, seni anchadan beri kuzataman. Kuchlilar seni ko'rmaydi. Men ko'raman.\n\n"
         "Bugun senga <b>Don unvonini</b> beraman. Seni qo'llab turaman, odam va mototsikl beraman. Evaziga dushmanlarimni yo'q qilasan. Keyin <b>Shibuya chorrahasi seniki</b>.\n\n"
         "Bitta shartim bor: <b>meni sotma</b>. Sotsang, seni yo'q qilaman.\n\n<i>Javobni soat 18:00 gacha kutaman.</i>")
WHY_TEXT = ("{who}\n\n— Kuchlilarga Donlik bersam, ertaga menga qarshi chiqadi. Sen esa kim ko'targanini unutmaysan.\n\n"
            "Shibuyada o'tirish menga zerikarli. Menga taxt emas, taxtda <b>o'z odamim</b> kerak. Xo'sh?")

async def state() -> dict:
    return json.loads(await db.get_setting("kis_pawns") or "{}")


async def save(s) -> None:
    await db.set_setting("kis_pawns", json.dumps(s) if s else "")


def crew(s, st="in") -> dict:
    return {int(u): m for u, m in s.get("men", {}).items() if m["st"] == st}


async def active() -> list:
    """Hozir Kisaki odamlari yonida turgan sheriklar: kisaki.withdraw ularnikiga tegmaydi."""
    return list(crew(await state()))


async def throne() -> dict:
    """Kisaki taxtda bo'lsa — uning himoyasi, bo'lmasa bo'sh."""
    g = game.garrison(await game.get_hq()) or {}
    return g if g.get("kis") else {}


async def ranks() -> list:
    """Faol to'dalar, kuchi bo'yicha (Kisaki bergan odamlar sanalmaydi)."""
    return await db.all(f"SELECT p.user_id, p.gang, p.shield_until, (SELECT COALESCE(SUM({game.POWER_SQL}),0) FROM members m WHERE m.owner_id=p.user_id AND m.secret=0) pw "
                        "FROM players p WHERE p.banned=0 AND p.boss=0 AND p.last_seen>? ORDER BY pw DESC, p.xp DESC, p.user_id", now() - PAWN_ACTIVE_H * 3600)


async def middle(s) -> list:
    """O'rtancha sardorlar: eng kuchlilari ham, yangi boshlaganlari ham emas. Oldingi hikoyada taklif olganlar, himoyadagilar kirmaydi."""
    rows = await ranks()
    a, b = (round(len(rows) * x) for x in PAWN_RANK)
    knew = {r["user_id"] for r in await db.all("SELECT user_id FROM kisaki_deals")} | {int(u) for u in s["men"]}
    return [r for r in rows[a:b] if r["user_id"] not in knew and r["shield_until"] <= now() and r["pw"] > 0]


# ------------------------------------------------------------------ taklif
@db.whole
async def invite(bot, s) -> None:
    from .kisaki import whisper
    due = [t for t in s["plan"] if t <= now()]
    if not due:
        return
    who = await middle(s)
    who = random.sample(who, min(len(due), len(who)))
    s["plan"] = due[len(who):] + [t for t in s["plan"] if t > now()]         # mos odam topilmasa, keyinroq yana qidiradi
    for p in who:
        s["men"][str(p["user_id"])] = {"st": "offer", "at": now()}
        await whisper(bot, p["user_id"], OFFER.format(who=WHO, gang=esc(p["gang"])), [[YES], [WHY], [NO]], max(60, PAWN_CLOSE - now()), 1)
    await save(s)


async def close(s) -> None:
    """Javob bermaganlarning taklifi o'chadi."""
    for u, m in crew(s, "offer").items():
        m["st"] = "late"
        await db.run("UPDATE kisaki_msgs SET del_at=MIN(del_at, ?) WHERE user_id=? AND offer=1", now(), u)


@db.tagged("kisaki")
@db.whole
async def answer(bot, uid, act) -> tuple:
    """O'yinchining javobi: (matn, tugmalar)."""
    from .kisaki import tell_admins
    s = await state()
    m = s.get("men", {}).get(str(uid))
    if not m or s["stage"] == "done" or m["st"] == "out":
        return GONE, None
    if m["st"] == "in":
        return f"{WHO}\n\n— Kelishganmiz. Urushni kut, o'zim yozaman.", None
    if m["st"] != "offer" or now() >= PAWN_CLOSE or not await throne():
        return f"{WHO}\n\n— Kech qolding. Joying boshqaga ketdi.", None
    if act == "why":
        return WHY_TEXT.format(who=WHO), [[YES], [NO]]
    if act != "yes":
        m["st"] = "no"
        await save(s)
        return f"{WHO}\n\n— Mayli. Demak, seni boshqa ko'rmagan bo'laman. Bu suhbat bo'lmagan.", None
    m |= {"st": "in", "at": now(), "bikes": PAWN_UNITS["kaltakchi"]}
    for u, n in PAWN_UNITS.items():
        await game.add_members(uid, u, n, secret=1)
    await db.run("UPDATE players SET bikes_kuchli=bikes_kuchli+? WHERE user_id=?", m["bikes"], uid)
    full = len(crew(s)) >= PAWN_MOST
    if full:
        s["plan"] = []
        await close(s)
    await save(s)
    p = await game.get_player(uid)
    await tell_admins(bot, f"♟ <b>{esc(p['gang'])}</b> «seni Don qilaman» degan gapga ishondi. Sheriklar: {len(crew(s))}/{PAWN_MOST}" + (", joy to'ldi." if full else ""))
    return (f"{WHO}\n\n— To'g'ri tanlading, <b>bo'lajak Don</b>.\n\n🥷 +{sum(PAWN_UNITS.values())} yigit: {game.count_str(PAWN_UNITS)}\n🏍 +{m['bikes']} {BIKES['kuchli']['name']}\n\n"
            "<i>Ular uyingizda. Oziq yemaydi va reytingda ko'rinmaydi.</i>\n\n— Bugun urush boshlansa, kimni urishni o'zim aytaman. Hech kimga og'iz ochma."), None


# ------------------------------------------------------------------ urush
async def lent(uid) -> dict:
    """Uyda turgan Kisaki odamlari."""
    return {r["type"]: r["c"] for r in await db.all("SELECT type, COUNT(*) c FROM members WHERE owner_id=? AND secret=1 AND status='home' GROUP BY type", uid)}


async def ordered(uid, tid) -> bool:
    """Kisaki shu odamga shu ko'chani urishni buyurganmi (hududi to'la bo'lsa ham hujum qila oladi: ko'cha unga qolmaydi)."""
    m = (await state()).get("men", {}).get(str(uid)) or {}
    return m.get("st") == "in" and (m.get("job") or {}).get("tid") == tid


async def planned(aid) -> bool:
    """Shu hujum Kisaki buyrug'i bilan chiqqanmi."""
    return aid in (await state()).get("aids", [])


async def target(s, uid, foe) -> dict:
    """Dushmanning eng bo'sh qo'riqlangan ko'chasi. Himoyadagilarga va yagona ko'chasi qolganga tegilmaydi."""
    me, owner, all_ = await game.get_player(uid), await game.get_player(foe), await game.territories_of(foe)
    busy = {m["job"]["tid"] for m in s["men"].values() if m.get("job")}
    ts = [t for t in all_ if not t["special"] and t["id"] not in busy and not await game.attack_block(me, t, owner) and not await game.active_attack_on(t["id"])]
    if len(all_) < 2 or not ts:
        return {}
    men = {t["id"]: len(await game.guards_at(t["id"])) for t in ts}
    return min(ts, key=lambda t: men[t["id"]])


async def enemies(s) -> list:
    """Kimni urish kerak: [(uid, taxtga hujum qilganmi)]. Avval chorrahaga hujum qilganlar (oxirgisi birinchi), urush o'rtasigacha bekor turganlarga — eng kuchlilar."""
    hq, hit = await game.get_hq(), s.setdefault("foes", {})
    rows = await db.all("SELECT attacker_id u, MAX(id) i FROM attacks WHERE territory_id=? AND created>=? GROUP BY attacker_id ORDER BY i DESC", hq["id"], s["from"])
    out = [(r["u"], True) for r in rows]
    if now() >= s["from"] + PAWN_IDLE_MIN * 60:
        top = await ranks()
        out += [(r["user_id"], False) for r in top[:max(PAWN_MOST * 2, round(len(top) * PAWN_RANK[0]))] if r["user_id"] not in {u for u, _ in out}]
    return [(u, t) for u, t in out if str(u) not in s["men"] or s["men"][str(u)]["st"] != "in" if hit.get(str(u), 0) < (PAWN_FOE_MAX if t else 1)]


@db.whole
async def orders(bot, s) -> None:
    """Bo'sh turgan sheriklarga nishon va tugma. Taxtga hujum qilganning orqasidan uriladi: odamlari chorrahada, ko'chasi ochiq qoladi."""
    from .kisaki import whisper
    free = []
    for uid, m in crew(s).items():
        if not m.get("job") and not (await game.get_player(uid))["banned"] and sum((await lent(uid)).values()) >= PAWN_MIN:
            free.append(uid)
    if not free:
        return
    free.sort(key=lambda u: s["men"][str(u)].get("hits", 0))
    for foe, rebel in await enemies(s):
        ready = free if rebel else [u for u in free if not s["men"][str(u)].get("hits")]        # kuchlilarga faqat hali ishlatilmaganlar boradi
        if not ready:
            continue
        uid = ready[0]
        if not (t := await target(s, uid, foe)):
            continue
        free.remove(uid)
        s["foes"][str(foe)] = s["foes"].get(str(foe), 0) + 1
        s["men"][str(uid)]["job"] = {"tid": t["id"], "foe": foe, "at": now()}
        name, street = esc((await game.get_player(foe))["gang"]), esc(game.tfull(t))
        say = (f"— <b>{name}</b> chorrahamga hujum qildi. Hozir odamlari o'sha yerda, orqasi ochiq.\n\nKo'chasiga kir: <b>{street}</b>. Orqadan zarbani hech kim kutmaydi." if rebel else
               f"— Vaqt keldi. Dushmanim: <b>{name}</b>. Ko'chasi: <b>{street}</b>.\n\nOdamlarimni olib chiq. Bu sening Donlik yo'lingdagi qadam.")
        await whisper(bot, uid, f"{WHO}\n\n{say}\n\n⏳ <b>{PAWN_FORCE_MIN} daqiqa</b> vaqting bor. Chiqmasang, odamlarimni o'zim olib chiqaman.\n"
                                "<i>Ko'cha senga kerak emas, uni mahalliy bolalarga tashlab ket. Seniki — Shibuya.</i>", [[("⚔️ Uramiz", "kp:go")]], 15 * 60)
    await save(s)


@db.tagged("kisaki")
@db.whole
async def go(bot, uid, force=False) -> tuple:
    """Kisaki odamlari (faqat ular) nishonga ketadi. (matn, tugma qolsinmi)"""
    s = await state()
    m = s.get("men", {}).get(str(uid)) or {}
    job = m.get("job")
    if m.get("st") != "in":
        return GONE, False
    if not job:
        return f"{WHO}\n\n— Odamlarim allaqachon yo'lda. Keyingi so'zimni kut.", False
    p, t, units = await game.get_player(uid), await game.get_territory(job["tid"]), await lent(uid)
    if p["banned"] or t["owner_id"] != job["foe"] or not units:
        ok, why, aid = False, "", 0
    else:
        ok, why, aid = await game.launch_attack(p, t["id"], units, force=True)
    if not ok and why and not force:
        return f"{WHO}\n\n— {why}", True
    m.pop("job")
    if ok:
        m["hits"] = m.get("hits", 0) + 1
        s.setdefault("aids", []).append(aid)
    await save(s)
    if not ok:
        return f"{WHO}\n\n— Kech. Bu nishon endi kerak emas.", False
    await game.alarm(bot, p, t, aid)
    return f"{WHO}\n\n" + ("— Kutib o'tirmayman. Odamlarimni o'zim olib chiqdim." if force else "— Mana bu boshqa gap.") + f"\n\n🎯 {esc(game.tfull(t))}\n👥 {game.count_str(units)}", False


# ------------------------------------------------------------------ xiyonat
@db.tagged("kisaki")
@db.whole
async def drop(bot, s, uid, why) -> int:
    """Sherik bilan hisob-kitob: odamlar va mototsikllar qaytadi, Kisaki taxtda bo'lsa, o'z odamlaridan ham bir qismi ketadi. Nechtasi og'gani.
    why: end — reja tugadi, sold — taxtga hujum qildi, fall — Kisaki quladi, stop — admin to'xtatdi."""
    from . import kisaki
    m, g = s["men"][str(uid)], await throne()
    m.pop("job", None)
    m["st"] = "out"
    await save(s)
    if why == "sold":           # taxtga ketayotgan Kisaki odamlari o'z xo'jayiniga qarshi urishmaydi
        await db.run("DELETE FROM members WHERE owner_id=? AND secret=1 AND status='attack' AND attack_id IN (SELECT a.id FROM attacks a JOIN territories t ON t.id=a.territory_id WHERE t.special=1 AND a.done=0 AND a.fight=0)", uid)
    await kisaki.withdraw()
    n = min(m["bikes"], (await game.get_player(uid))["bikes_kuchli"])
    await db.run("UPDATE players SET bikes_kuchli=bikes_kuchli-? WHERE user_id=?", n, uid)
    m["bikes"] = 0
    lost = await kisaki.lure(uid, why == "sold") if g and why in ("end", "sold") else {}
    if lost:
        units = g["units"] | {u: g["units"].get(u, 0) + k for u, k in lost.items()}
        await db.run("UPDATE territories SET garrison=? WHERE id=?", json.dumps(g | {"units": units}), (await game.get_hq())["id"])
    await save(s)
    say = {"end": "— Sen rostdan ham Don bo'laman deb o'yladingmi? <b>Don bitta bo'ladi.</b> Dushmanlarimni urib berding, endi ular <b>seni</b> qidiradi. Rahmat.",
           "sold": "— Shartim bitta edi: <b>meni sotma</b>. Sen esa taxtimga hujum qilding. Endi hisob-kitob.",
           "fall": "— Meni taxtdan tushirishdi. Demak, senga va'da bergan odam endi yo'q.",
           "stop": "— Reja o'zgardi. Bitimimiz bekor."}[why]
    await kisaki.whisper(bot, uid, f"{WHO}\n\n{say}\n\n🥷 Kisakining odamlari to'dangizdan ketdi." + (f"\n🏍 Bergan mototsikllarini ham olib ketdi: {n} ta." if n else "")
                         + (f"\n💔 O'z odamlaringizdan <b>{sum(lost.values())} kishi</b> ham unga o'tib ketdi: {game.count_str(lost)}" if lost else ""), keep=None)
    return sum(lost.values())


@db.whole
async def finish(bot, why) -> int:
    """Hamma sherik bilan hisob-kitob. Nechta sherik bo'lgani."""
    from .kisaki import tell_admins
    s = await state()
    if not s or s["stage"] == "done":
        return 0
    await close(s)
    s |= {"stage": "done", "plan": []}
    await save(s)
    all_, hits = list(crew(s)), sum(m.get("hits", 0) for m in crew(s).values())
    left = sum([await drop(bot, s, u, why) for u in all_])
    if all_ and why == "end":
        await msg.group_post(bot, f"🎭 <b>KISAKI YANA ALDADI!</b>\n\nBugun kunduzi {len(all_)} ta sardor bitta gapga ishondi: «Bugun seni Don qilaman»." + (f" Uning dushmanlariga {hits} marta hujum qilishdi." if hits else "") + "\n\n"
                                  f"— Taxt bitta, — dedi Kisaki ko'zoynagini artib. — Men buni {len(all_)} kishiga va'da qildim.\n\n"
                                  + (f"🐍 Odamlarini olib ketdi, sheriklarining {num(left)} ta yigitini ham og'dirib, {DON_STREET[1]}ga qo'ydi." if left else "🐍 Bergan odamlarini olib, yana chorrahaga yopindi."), channel=False)
    if not all_ and why == "end":
        await tell_admins(bot, "♟ «Seni Don qilaman» taklifiga hech kim ko'nmadi.")
    if all_:
        await tell_admins(bot, f"♟ «Seni Don qilaman» hiylasi tugadi: {len(all_)} ta sherikdan odam va mototsikllar qaytarib olindi" + (f", {num(left)} kishi Kisakiga o'tdi." if left else "."))
    return len(all_)


@db.whole
async def step(bot) -> None:
    s, ts = await state(), now()
    if not s:
        from . import kisaki
        k = await kisaki.state()
        if PAWN_AT <= ts < PAWN_CLOSE - PAWN_LAST_MIN * 60 and k and k["stage"] == "throne" and await throne():
            end = PAWN_CLOSE - PAWN_LAST_MIN * 60
            await save({"stage": "offer", "plan": sorted([ts] + [random.randint(ts, end) for _ in range(PAWN_OFFERS - 1)]), "men": {}})
            await invite(bot, await state())
        return
    if s["stage"] == "done":
        return
    if not await throne():
        await finish(bot, "fall")
        return
    hq = await game.get_hq()
    quiet = await game.fight_end(hq["id"]) <= ts         # taxtda jang ketayotganda himoyaga odam qo'shilmaydi
    for uid, m in crew(s).items():
        if await db.val("SELECT 1 FROM attacks WHERE attacker_id=? AND territory_id=? AND created>=?", uid, hq["id"], m["at"]):
            await drop(bot, s, uid, "sold")
    if s["stage"] == "offer":
        if ts < PAWN_CLOSE:
            await invite(bot, s)
            return
        await close(s)
        s["stage"] = "war"
        await save(s)
    if not crew(s):
        await finish(bot, "end")
        return
    if not await game.war_enabled():
        if quiet and (s.get("from") or ts >= PAWN_END):        # urush tugadi yoki bugun umuman bo'lmadi
            await finish(bot, "end")
        return
    if not s.get("from"):
        s["from"] = max(PAWN_CLOSE, int(await db.get_setting("war_start", 0) or 0))
        await save(s)
    until = int(await db.get_setting("war_until", 0) or 0)
    end = min(s["from"] + PAWN_BETRAY_MIN * 60, until - 300 if until else s["from"] + PAWN_BETRAY_MIN * 60)
    if ts >= end:
        if quiet:
            await finish(bot, "end")
        return
    for uid, m in crew(s).items():
        if m.get("job") and ts >= m["job"]["at"] + PAWN_FORCE_MIN * 60:
            from .kisaki import whisper
            await whisper(bot, uid, (await go(bot, uid, force=True))[0])
    if ts < end - 15 * 60:          # hiyla ochilishidan oldin boshlangan hujum tugashi kerak
        await orders(bot, await state())


async def lines() -> str:
    """Admin sahifasi uchun."""
    s = await state()
    if not s:
        return "\n\n♟ Bugun 14:00–18:00 da o'rtancha sardorlarga «seni Don qilaman» deb yozadi." if now() < PAWN_CLOSE - PAWN_LAST_MIN * 60 else ""
    names = {"offer": "⏳ javobi kutilyapti", "in": "🤝 rozi, odamlari yonida", "no": "✋ rad etdi", "late": "⌛ ulgurmadi", "out": "💔 aldandi, hammasi qaytarib olindi"}
    out = [f"• {esc(p['gang'])}: {names[m['st']]}" + (f" · ⚔️ {m['hits']} zarba" if m.get("hits") else "") for u, m in s["men"].items() if (p := await game.get_player(int(u)))]
    return f"\n\n♟ <b>«Seni Don qilaman» hiylasi</b> ({ {'offer': 'takliflar boryapti', 'war': 'urush bosqichi', 'done': 'tugadi'}[s['stage']] })\n" + ("\n".join(out) or "Hali hech kimga yozmadi.")
