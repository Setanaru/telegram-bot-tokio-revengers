"""🔴 Jonli jang: jang ketayotganda ikki tomon kuchini chiziqda ko'rsatib turadigan xabar.

Holat bazadan o'qiladi, o'yinga ta'sir qilmaydi. Raqamlar — jangdagi haqiqiy kuch (mashg'ulot, mototsikl, personaj va tur ustunligi bilan).
Himoyachilar soni hujumchiga jang tugaguncha aytilmaydi. Yuklama oshsa, yangilanish o'zi siyraklashadi."""
import asyncio
import json
import logging
import random
import time

from aiogram.exceptions import TelegramBadRequest, TelegramNetworkError, TelegramRetryAfter

from . import db, front, game, heroes, invasion, msg, saga
from .chats import CHATS
from .battle import matchup, side_power
from .data import BARRICADE, KIS_BLUFF
from .msg import parts

log = logging.getLogger(__name__)
TICK = 3                # shuncha soniyada bir tekshiradi
GAP = 9                 # bitta jang xabari eng ko'pi bilan shuncha soniyada bir yangilanadi
WIDTH = 12
RED = ("🔴", "🟠", "🟣", "🟡", "🟢")
MOVES = ("Zanjirlar jaranglayapti, hech kim orqaga chekinmayapti!", "Mototsikl chiroqlari ko'chani yoritib turibdi.", "Qichqiriqlar butun mahallaga eshitilyapti!",
         "Kimdir devordan sakrab, safga qaytdi.", "Oldingi saf to'qnashdi, orqadagilar navbat kutyapti.", "Bir qadam oldinga, ikki qadam orqaga: jang qizib ketdi!",
         "Derazalardan qo'shnilar mo'ralayapti.", "Sardorlar yigitlarini ruhlantiryapti!", "Changdan hech narsa ko'rinmay qoldi.", "Kaltaklar sinib, mushtlar ishga tushdi!")

enabled = True
FIGHTS: dict = {}       # ko'cha (manfiy son — bosqin raqami) -> {"end", "v": {uid: xabar raqami (0 — yuborib bo'lmaydi)}, "at", "sizes", "news"}
RESULTS: dict = {}      # ko'cha -> jang yakuni (resolve_attack yozadi)
_pause = 0.0


def chat(x):
    """Bazadagi matnli raqamni songa aylantiradi (@nom o'zicha qoladi)."""
    return int(x) if str(x).lstrip("-").isdigit() else x


async def load():
    global enabled
    enabled = await db.get_setting("clash_on", "1") != "0"
    FIGHTS.clear()
    RESULTS.clear()
    for tid, f in json.loads(await db.get_setting("clash") or "{}").items():
        FIGHTS[int(tid)] = {"end": f["end"], "v": {chat(u): m for u, m in f["v"].items()}, "at": 0.0, "sizes": {}, "news": []}


async def save():
    await db.set_setting("clash", json.dumps({t: {"end": f["end"], "v": f["v"]} for t, f in FIGHTS.items()}))


async def toggle() -> bool:
    global enabled
    enabled = not enabled
    await db.set_setting("clash_on", "1" if enabled else "0")
    return enabled


def finish(tid, names, w, trace) -> None:
    """Jang yakuni: tomonlar nomi, g'olib raqami va raundma-raund qolgan kuch."""
    if enabled:
        RESULTS[tid] = {"names": names, "w": w, "trace": trace or []}
        while len(RESULTS) > 500:
            RESULTS.pop(next(iter(RESULTS)))


# ------------------------------------------------------------------ chizish
def shares(pw) -> list:
    """Kuchlar ulushi, foizda. Yig'indisi doim 100."""
    total = sum(pw)
    if not total:
        return [0] * len(pw)
    out = [int(100 * p / total) for p in pw]
    for i in sorted(range(len(pw)), key=lambda i: 100 * pw[i] / total - out[i], reverse=True)[:100 - sum(out)]:
        out[i] += 1
    return out


def cells(pct, width=WIDTH) -> int:
    """Nechta katak bo'yaladi: kuchi bor tomon hech bo'lmasa bitta katak oladi."""
    return width if pct >= 100 else 0 if pct <= 0 else min(width - 1, max(1, round(width * pct / 100)))


def duel(a, b) -> str:
    k = cells(a)
    return f"🔴{'▰' * k}{'▱' * (WIDTH - k)}🔵  <b>{a}%</b> : <b>{b}%</b>"


def icon(i, n) -> str:
    return "🔵" if i == n - 1 else RED[i % len(RED)]


def scale(names, pw) -> list:
    """Ikki tomonda bitta chiziq, ko'proq bo'lsa har biriga alohida."""
    p = shares(pw)
    if len(p) == 2:
        return [duel(*p)]
    return [f"{icon(i, len(p))} {'▰' * cells(x, 10)}{'▱' * (10 - cells(x, 10))} <b>{x}%</b> {names[i]}" for i, x in enumerate(p)]


async def border(iid, end):
    """Chegaradagi jang holati: dushman va butun shahar."""
    inv = await db.one("SELECT * FROM invasion WHERE id=?", iid)
    ours = await db.all("SELECT * FROM members WHERE status='border' AND invasion_id=?", iid)
    by = {}
    for m in ours:
        by.setdefault(m["owner_id"], []).append(m)
    who = {u: await game.get_player(u) for u in by}
    units = {u: [game.make_unit(m, 1.0, who[u]) for m in ms] for u, ms in by.items()}
    leads, extra = [{u: h for u, h in (await heroes.at_border(k)).items() if u in units} for k in (False, True)]
    for u, h in [*leads.items(), *extra.items()]:
        heroes.join(h, units[u], raid=True)
    face = await invasion.rivals(inv)
    foe, mine = invasion.foe_units(inv, face), [x for us in units.values() for x in us]
    sides = [foe, mine]
    rank = sorted(units, key=lambda u: -side_power(units[u]))
    shut = invasion.shut_at(inv) <= game.now()
    out = await saga.outcome(iid) if shut else None
    return {"inv": inv, "end": end, "names": [f"{game.esc(inv['don'])} ({game.esc(inv['city'])})", "Tokio"],
            "shut": shut, "face": face, "saga": (await saga.load(iid))["log"], "sizes": [len(invasion.men(foe)), len(ours)], "heroes": ("vaqti tugab, ketdi" if await invasion.left(inv) else invasion.hero_names(invasion.opts_of(inv)["heroes"]), heroes.flock([*leads.values(), *extra.values()])), "gangs": {u: (who[u]["gang"], len(by[u])) for u in rank}, "guards": 0, "heads": [*leads.items(), *extra.items()], "front": await front.load(iid), "down": saga.fallen(out, game.now() - inv["arrive_at"])}


def render_border(s, f, uid) -> str:
    """uid — o'yinchi (o'z odamlari soni ham chiqadi) yoki guruh."""
    lines = [f"🔴 <b>JONLI BOSQIN</b> · ⏱ {game.mmss(s['end'] - game.now())}", "📍 Tokio chegarasi", "", f"🔴 <b>{s['names'][0]}</b> — {game.num(s['sizes'][0])} kishi"
             + (f"\nPersonajlari: {s['heroes'][0]}" if s["heroes"][0] else ""),
             f"🔵 <b>Tokio</b> — {game.num(s['sizes'][1])} kishi, {len(s['gangs'])} ta to'da" + (f"\nPersonajlari: {s['heroes'][1]}" if s["heroes"][1] else ""), ""]
    lines += [invasion.UNSURE if not saga.foggy(s["inv"]) else saga.DUST] if s["sizes"][1] else ["⚠️ <b>Chegarada hech kim yo'q!</b> " + ("Dushman shaharga jangsiz kiryapti." if s["shut"] else "Odam yuborilmasa, dushman shaharga jangsiz kiradi.")]
    down, dust = s["down"], saga.foggy(s["inv"])
    if down and not dust:
        lines.append(f"🩸 Tokiodan yiqildi: <b>{game.num(sum(down.values()))} kishi</b>")
    if s["gangs"]:
        lines += ["", "🎖 <b>Eng katta kuch</b>"] + [f"{i}. {game.esc(g)} — {game.num(n)} kishi" + (f", {game.num(down[u])} tasi yiqildi" if down.get(u) and not dust else "") for i, (u, (g, n)) in enumerate(list(s["gangs"].items())[:3], 1)]
    if uid in s["gangs"]:
        if str(uid) in s["front"]["at"]:
            lines.append(f"📍 Joyingiz: <b>{front.place(s['front']['at'][str(uid)])}</b>")
        n, k = s["gangs"][uid][1], down.get(uid, 0)
        lines.append(f"👤 Sizdan: <b>{game.num(n)} kishi</b>" + ("" if not s["shut"] else ", chang ichida ko'rinmay qoldi" if dust else f": {game.num(n - k)} tasi oyoqda, {game.num(k)} tasi yiqildi" if k else ", hammasi oyoqda"))
    if live := front.lines(s["front"]):
        lines += ["", "📡 <b>Jonli lavhalar</b>"] + live
    for i, title, text in s["saga"][-1:]:
        lines += ["", f"📖 <b>{i}-bob. {title}</b>", text]
    if s["shut"]:
        return "\n".join(lines + ["", "🔒 Chegara yopildi. Natija jang tugagach ma'lum bo'ladi."])
    return "\n".join(lines + ([] if s["saga"] else ["", f"<i>{random.choice(MOVES)}</i>"]) + ["", "🚧 Hali ham odam yuborish mumkin: /menu → «🚨 BOSQIN! Chegaraga odam yuborish»"])


async def state(tid, end):
    """Jangning hozirgi holati yoki None."""
    t = await game.get_territory(tid)
    owner = await game.get_player(t["owner_id"]) if t["owner_id"] else None
    teams = {}
    for a in await db.all("SELECT * FROM attacks WHERE territory_id=? AND done=0 AND fight>0 AND kis!=2 ORDER BY arrive_at, id", tid):       # Kisakining sukutdagi hujumi ko'rinmaydi
        a["p"], a["h"] = await game.attacker(a), await heroes.crew_of(a["id"])
        a["m"] = await db.all("SELECT * FROM members WHERE attack_id=? AND status='attack'", a["id"])
        game.arm(a)
        teams.setdefault(a["p"]["commander_id"] or a["p"]["user_id"], []).append(a)
    if not teams:
        return None
    teams = list(teams.values())
    def_u, guards, owners, _ = await game.defenders(t)
    sides = [[u for a in team for u in a["u"]] * (KIS_BLUFF if team[0]["kis"] == 3 else 1) for team in teams] + [def_u]        # aldoq hujum egasiga aytilganidek katta ko'rinadi
    return {"t": t, "end": end, "names": [" + ".join(game.esc(a["p"]["gang"]) for a in team) for team in teams]
            + [game.esc(owner["gang"] if owner else game.npc_name(t))],
            "pw": [side_power(s) * e for s, e in zip(sides, matchup(sides))], "sizes": [len([u for u in s if not u.get("hero")]) for s in sides],
            "blind": {a["attacker_id"] for team in teams for a in team if a["kis"]}, "gangs": {a["attacker_id"]: (a["p"]["gang"], game.bluff(a, len(a["m"]))) for team in teams for a in team}, "guards": len(guards), "owner": owner,
            "def": ({owner["user_id"], *owners} if owner else set())}


def news(f, s) -> None:
    """O'tgan yangilanishdan beri nima o'zgardi: (matn, faqat himoyachilargami)."""
    old = f["sizes"]
    if old:
        for u, (gang, n) in s["gangs"].items():
            if u not in old["gangs"]:
                f["news"].append((f"🔥 {game.esc(gang)} jangga qo'shildi: +{n} kishi", False))
            elif "inv" in s and n > old["gangs"][u][1]:
                f["news"].append((f"🛡 {game.esc(gang)} yana {n - old['gangs'][u][1]} kishi yubordi", False))
        d = s["guards"] - old["guards"]
        if d:
            f["news"].append((f"🛡 Himoyaga +{d} kishi yetib keldi" if d > 0 else f"🏃 Himoyadan {-d} kishi ketdi", True))
            f["news"].append(("🛡 Himoya kuchaydi!" if d > 0 else "🏃 Himoya zaiflashdi!", False))
    f["sizes"] = {"gangs": dict(s["gangs"]), "guards": s["guards"]}
    del f["news"][:-8]


def render(s, f, mine) -> str:
    """mine — himoyachi ko'radigan nusxa (o'z qo'riqchilari soni bilan)."""
    t, n = s["t"], len(s["names"])
    lines = [f"🔴 <b>JONLI JANG</b> · ⏱ {game.mmss(s['end'] - game.now())}", f"📍 {game.esc(game.tfull(t))}", ""]
    for i, name in enumerate(s["names"][:-1]):
        lines.append(f"{icon(i, n)} <b>{name}</b> — {game.num(s['sizes'][i])} kishi")
    if s["owner"]:
        lines.append(f"🔵 <b>{s['names'][-1]}</b>" + (f" — {game.num(s['sizes'][-1])} qo'riqchi" if mine else " — himoyada"))
    elif s["pw"][-1]:
        lines.append(f"🔵 <b>{s['names'][-1]}</b> — ko'chani qo'riqlayapti")
    lines += [""] + (scale(s["names"], s["pw"]) if sum(1 for p in s["pw"] if p) > 1 else
                     ["⚠️ <b>Qo'riqchi yo'q!</b> Hozir odam yuborilmasa, ko'cha jangsiz ketadi." if s["owner"] else "🏙 Raqib yo'q. Hech kim kelmasa, ko'cha jangsiz egallanadi."])
    if s["owner"] and t["barricade_hp"] > 0:
        lines.append(f"🚧 To'siq turibdi: {int(t['barricade_hp'])}/{BARRICADE[t['barricade_level']]['hp']}")
    said = [x for x, private in f["news"] if private == mine or "qo'shildi" in x][-3:]
    lines += ([""] + said if said else []) + ["", f"<i>{random.choice(MOVES)}</i>"]
    return "\n".join(lines)


def frames(trace, k=5) -> list:
    if len(trace) <= k:
        return trace
    return [trace[round(i * (len(trace) - 1) / (k - 1))] for i in range(k)]


def final(r, where, off=False) -> str:
    if off:
        return "🕊 <b>Bosqin bekor qilindi</b>\n\nChegaradagi hamma odam joyiga qaytdi."
    lines = ["🏁 <b>JANG TUGADI</b>", f"📍 {where}"]
    if r:
        n, fr = len(r["names"]), frames(r["trace"])
        if fr:
            lines += ["", "🎬 <b>Jang qanday kechdi</b>"]
            if n > 2:
                lines.append(" ".join(f"{icon(i, n)} {x}" for i, x in enumerate(r["names"]) if fr[0][i]))
            for pw in fr:
                p = shares(pw)
                lines.append(duel(*p) if n == 2 else "  ".join(f"{icon(i, n)}{x}%" for i, x in enumerate(p) if fr[0][i]))
        lines += ["", f"🏆 G'olib: {icon(r['w'], n)} <b>{r['names'][r['w']]}</b>"]
    return "\n".join(lines + ["", "📜 To'liq hisobot alohida xabarda."])


# ------------------------------------------------------------------ yuborish
async def drop(tid):
    """Bosqin bekor qilindi: jonli xabari kuzatuvdan chiqadi (o'zini msg.erase o'chiradi)."""
    RESULTS.pop(tid, None)
    if FIGHTS.pop(tid, None):
        await save()


async def put(bot, f, uid, text) -> bool:
    """Xabarni yuboradi yoki yangilaydi. False — Telegram kutishni so'radi yoki bosqin bekor qilindi."""
    global _pause
    if msg.ABOUT.get() in msg.GONE:
        return False
    text = parts(text)[0]           # o'nlab to'da qatnashgan jang ham bitta xabarga sig'sin
    try:
        if f["v"].get(uid):
            await bot.edit_message_text(text, chat_id=uid, message_id=f["v"][uid])
        else:
            m = await bot.send_message(uid, text, disable_notification=True)
            f["v"][uid] = m.message_id
            await msg.sent(bot, uid, m)
    except TelegramRetryAfter as e:
        _pause = time.monotonic() + e.retry_after + 1
        return False
    except TelegramNetworkError:
        return False
    except TelegramBadRequest as e:
        if "not modified" not in str(e):
            f["v"][uid] = 0         # xabar o'chirilgan: qayta yuborib bezovta qilmaymiz
    except Exception as e:
        log.info("jonli jang %s: %s", uid, e)
        f["v"][uid] = 0
    await asyncio.sleep(0.06)
    return True


async def safe(job, tid):
    """Bitta jangda xato chiqsa, qolganlari to'xtab qolmaydi."""
    try:
        await job
    except Exception:
        log.exception("jonli jang %s", tid)


async def close(bot, tid, f):
    """Tugagan jangning xabarlariga natijani yozadi."""
    ok = False
    try:
        text = final(RESULTS.get(tid), "Tokio chegarasi", await db.val("SELECT result FROM invasion WHERE id=?", -tid) == "off") if tid < 0 else \
            final(RESULTS.get(tid), game.esc(game.tfull(await game.get_territory(tid))))
        for uid, mid in list(f["v"].items()):
            if mid:
                if not await put(bot, f, uid, text):
                    return
                f["v"][uid] = 0
        ok = True
    finally:
        if ok or game.now() > f["end"] + 600:
            FIGHTS.pop(tid, None)       # shu orada bosqin bekor qilingan bo'lishi mumkin
            RESULTS.pop(tid, None)


async def follow(bot, tid, end, gap):
    """Ketayotgan bitta jangning xabarlarini yangilaydi."""
    f = FIGHTS.get(tid)
    if time.monotonic() < _pause or f and (f["end"] != end or time.monotonic() - f["at"] < gap):
        return
    s = await (border(-tid, end) if tid < 0 else state(tid, end))
    if not s:
        return
    if not f:
        RESULTS.pop(tid, None)
        f = FIGHTS[tid] = {"end": end, "v": {}, "at": 0.0, "sizes": {}, "news": []}
    news(f, s)
    f["at"] = time.monotonic()
    texts = {k: render(s, f, k) for k in (True, False)} if tid > 0 else {}
    group = [chat(CHATS["group"]["id"])] if tid < 0 and CHATS["group"]["id"] else []      # bosqinni guruh ham jonli kuzatadi
    muted = {r["user_id"] for r in await db.all("SELECT user_id FROM players WHERE mute=1 OR banned=1")}
    crowd = [r["user_id"] for r in await db.all("SELECT user_id FROM players WHERE last_seen>? ORDER BY last_seen DESC", game.now() - 7 * 86400)] if tid < 0 else []       # bosqinni hamma tomosha qiladi
    for uid in dict.fromkeys(group + [*s["gangs"], *(s.get("def", set()) - set(s["gangs"])), *crowd]):
        if uid in muted or uid in s.get("blind", ()) or f["v"].get(uid) == 0:
            continue
        if not await put(bot, f, uid, texts[uid in s["def"]] if tid > 0 else render_border(s, f, uid)):
            break


async def refresh(bot):
    """Bir aylanish: tugagan janglarni yopadi, ketayotganlarini yangilaydi."""
    if time.monotonic() < _pause or not (enabled or FIGHTS):
        return
    ts = game.now()
    live = {r["tid"]: r["e"] for r in await db.all("SELECT territory_id tid, MAX(fight) e FROM attacks WHERE done=0 AND fight>0 GROUP BY territory_id")} if enabled else {}
    inv = await db.one("SELECT id, fight FROM invasion WHERE done=0 AND fight>0 ORDER BY id DESC LIMIT 1") if enabled else None
    if inv:
        live[-inv["id"]] = inv["fight"]
    before = json.dumps([[t, f["end"], f["v"]] for t, f in FIGHTS.items()])
    for tid, f in list(FIGHTS.items()):
        if live.get(tid) != f["end"]:
            await safe(close(bot, tid, f), tid)
    gap = max(GAP, 0.15 * sum(len(f["v"]) for f in FIGHTS.values()))
    for tid, end in live.items():
        if end > ts:
            with msg.about(max(0, -tid)):       # manfiy raqam — bosqin
                await safe(follow(bot, tid, end, gap), tid)
    for tid in [t for t in RESULTS if t not in FIGHTS and t not in live]:
        RESULTS.pop(tid)
    if json.dumps([[t, f["end"], f["v"]] for t, f in FIGHTS.items()]) != before:
        await save()


async def loop(bot):
    while True:
        await asyncio.sleep(TICK)
        try:
            await refresh(bot)
        except Exception:
            log.exception("jonli jang")
