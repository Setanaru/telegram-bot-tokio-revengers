"""Obro' darajasi, kunlik/haftalik/umrbod vazifalar va ularning mukofotlari."""
import random
import time
from datetime import datetime, timedelta, timezone

from . import db, msg
from .data import *  # noqa: F401,F403

TZ = timezone(timedelta(seconds=TZ_OFFSET))
GUARD_COUNT_CAP = 40      # kuniga hisobga olinadigan qo'riqchi yuborishlar (yubor-chaqir hiylasiga qarshi)


def local(ts=None) -> datetime:
    return datetime.fromtimestamp(time.time() if ts is None else ts, TZ)


def day_key(ts=None) -> str:
    return local(ts).strftime("%Y-%m-%d")


def week_key(ts=None) -> str:
    y, w, _ = local(ts).isocalendar()
    return f"{y}-{w:02d}"


# ------------------------------------------------------------------ daraja
def xp_for(level: int) -> int:
    """Shu darajaga chiqish uchun kerakli jami obro'. LEVEL_STEEP_FROM dan keyin qo'shimcha talab kuchayadi."""
    extra = 40 * (level - LEVEL_STEEP_FROM) ** 2 if level > LEVEL_STEEP_FROM else 0
    return 30 * level * (level - 1) + extra


def level_of(xp: int) -> int:
    lvl = 1
    while lvl < MAX_PLAYER_LEVEL and xp >= xp_for(lvl + 1):
        lvl += 1
    return lvl


def title_of(level: int) -> str:
    return [t for l, t in TITLES if level >= l][-1]


async def claim(uid, key) -> bool:
    """Mukofot kalitini band qiladi. True — birinchi marta (ikki marta berilmaydi)."""
    return bool(await db.change("INSERT OR IGNORE INTO claims(user_id, key) VALUES(?,?)", uid, key))


@db.whole
async def add_xp(uid, n):
    n = int(n)
    if n <= 0:
        return
    await db.run("UPDATE players SET xp=xp+?, week_xp=week_xp+? WHERE user_id=?", n, n, uid)
    xp = await db.val("SELECT xp FROM players WHERE user_id=?", uid)
    if xp is None:
        return
    new, old = level_of(xp), level_of(max(0, xp - n))
    for lvl in range(old + 1, new + 1):
        if not await claim(uid, f"lvl:{lvl}"):
            continue
        gift = min(LEVEL_REWARD_MAX, LEVEL_REWARD * lvl)
        with db.source("lvl"):
            await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", gift, uid)
        text = f"⬆️ <b>Yangi daraja: {lvl}!</b> Unvon: {title_of(lvl)}\n🎁 Mukofot: {gift} ¥"
        opened = [m["title"] for m in MISSIONS.values() if m["level"] == lvl]
        if opened:
            text += "\n🔓 Yangi ish ochildi: " + ", ".join(opened)
        if any(l == lvl for l, _ in MISSION_SLOTS):
            text += "\n🔓 Endi bir vaqtda ko'proq ishga odam yubora olasiz!"
        await msg.notify(msg.BOT, uid, text)
        if lvl == REF_LEVEL:
            await reward_inviter(uid)


@db.whole
async def lower(uid, n) -> int:
    """n obro' qaytarib olingach: tushib ketgan darajalarning sovg'asini ham oladi (qayta chiqsa, yana beriladi). Olingan pul."""
    p, took = await db.one("SELECT xp, yuan FROM players WHERE user_id=?", uid), 0
    for lvl in range(level_of(p["xp"]) + 1, level_of(p["xp"] + n) + 1):
        if await db.change("DELETE FROM claims WHERE user_id=? AND key=?", uid, f"lvl:{lvl}"):
            took += min(LEVEL_REWARD_MAX, LEVEL_REWARD * lvl)
    took = min(took, max(0, int(p["yuan"])))
    await db.run("UPDATE players SET yuan=MAX(0, yuan-?) WHERE user_id=?", took, uid)
    return took


@db.whole
async def reward(uid, yuan=0, food=0, xp=0):
    if yuan or food:
        await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", int(yuan), int(food), uid)
    await add_xp(uid, xp)


@db.tagged("ref")
@db.whole
async def reward_inviter(uid):
    r = await db.one("SELECT * FROM referrals WHERE user_id=? AND rewarded=0", uid)
    if not r or not await db.change("UPDATE referrals SET rewarded=1 WHERE user_id=? AND rewarded=0", uid):
        return
    n = await db.val("SELECT COUNT(*) FROM referrals WHERE inviter=? AND rewarded=1", r["inviter"])
    if not await db.val("SELECT 1 FROM players WHERE user_id=?", r["inviter"]):
        return
    await track(r["inviter"], "invite")
    await reward(r["inviter"], *REF_REWARD, 50)
    await msg.notify(msg.BOT, r["inviter"], f"📨 Taklif qilgan do'stingiz {REF_LEVEL}-darajaga chiqdi! Bu {n}-do'stingiz.\n"
                                            f"🎁 +{REF_REWARD[0]} ¥, +{REF_REWARD[1]} 🍙, +50 obro'")


# ------------------------------------------------------------------ hisoblagichlar
@db.whole
async def track(uid, event, n=1):
    """O'yinchi biror ish qilganini kunlik, haftalik va umrbod hisoblagichlarga yozadi."""
    n = int(n)
    if event == "guard":
        n = min(n, GUARD_COUNT_CAP - await today(uid, "guard"))
    if n <= 0:
        return
    await db.many("INSERT INTO counters(user_id, period, event, n) VALUES(?,?,?,?) ON CONFLICT(user_id, period, event) DO UPDATE SET n=n+excluded.n",
                  [(uid, period, event, n) for period in (f"d:{day_key()}", f"w:{week_key()}", "all")])


async def today(uid, event) -> int:
    if uid in db.BOSS and event != "guard":         # ♾ cheksiz hisobda kunlik cheklov yo'q
        return 0
    return await db.val("SELECT n FROM counters WHERE user_id=? AND period=? AND event=?",
                        uid, f"d:{day_key()}", event) or 0


# ------------------------------------------------------------------ vazifalar
def daily_tasks(uid, day, war: bool) -> dict:
    """Har o'yinchiga har kuni boshqa 8 ta vazifa; urush kuni 2 ta qo'shimcha."""
    rng = random.Random(f"{uid}:{day}")
    out, events = {}, set()
    for pool, k in zip((DAILY_HARD, DAILY_MID, DAILY_EASY), DAILY_PICK):
        keys = sorted(pool)
        rng.shuffle(keys)
        for x in keys:      # bir kunda bir xil turdagi ikki vazifa tushmasin
            if k and pool[x][0] not in events:
                out[x] = pool[x]
                events.add(pool[x][0])
                k -= 1
    out = dict(reversed(out.items()))
    if war:
        out.update(DAILY_WAR)
    return out


async def war_today() -> bool:
    return await db.get_setting("war") == "1" or await db.get_setting("war_day") == day_key()


async def overview(uid) -> dict:
    """Hamma vazifalar holati: {daily: [...], weekly: [...], career: [...], chest: {...}, ready: n}."""
    day, week = day_key(), week_key()
    cnt = {}
    for r in await db.all("SELECT period, event, n FROM counters WHERE user_id=? AND period IN (?,?,'all')",
                          uid, f"d:{day}", f"w:{week}"):
        cnt[r["period"][0], r["event"]] = r["n"]
    done = {r["key"] for r in await db.all("SELECT key FROM claims WHERE user_id=?", uid)}

    def item(scope, claim_key, spec):
        ev, goal, text, y, f, x = spec
        n = min(goal, cnt.get((scope, ev), 0))
        return {"claim": claim_key, "text": text, "n": n, "goal": goal, "reward": (y, f, x),
                "claimed": claim_key in done, "ready": n >= goal and claim_key not in done}

    daily = [item("d", f"d:{day}:{k}", v) for k, v in daily_tasks(uid, day, await war_today()).items()]
    weekly = [item("w", f"w:{week}:{k}", v) for k, v in WEEKLY.items()]
    career = []
    for ev, (title, goals) in CAREER.items():
        stage = next((i for i in range(len(goals)) if f"c:{ev}:{i}" not in done), None)
        if stage is None:
            career.append({"claim": "", "text": title, "n": goals[-1], "goal": goals[-1], "reward": (0, 0, 0),
                           "claimed": True, "ready": False, "stage": len(goals)})
        else:
            it = item("a", f"c:{ev}:{stage}", (ev, goals[stage], title, *CAREER_REWARDS[stage]))
            it["stage"] = stage
            career.append(it)
    finished = sum(1 for t in daily if t["n"] >= t["goal"])
    chest = {"n": finished, "claimed": f"d:{day}:chest" in done}
    chest["ready"] = finished >= CHEST_NEED and not chest["claimed"]
    chest2 = {"n": finished, "need": sum(DAILY_PICK), "claimed": f"d:{day}:chest2" in done}
    chest2["ready"] = finished >= chest2["need"] and not chest2["claimed"]
    ready = sum(t["ready"] for t in daily + weekly + career) + chest["ready"] + chest2["ready"]
    return {"daily": daily, "weekly": weekly, "career": career, "chest": chest, "chest2": chest2, "ready": ready}


@db.tagged("quest")
@db.whole
async def claim_all(uid):
    """Tayyor mukofotlarning hammasini beradi. (nechta, yuan, oziq, obro')"""
    count = y = f = x = 0
    for _ in range(8):      # bir mukofot boshqasini ochishi mumkin (masalan «20 ta vazifa bajaring»)
        ov = await overview(uid)
        if not ov["ready"]:
            break
        for kind in ("daily", "weekly", "career"):
            for t in ov[kind]:
                if t["ready"] and await claim(uid, t["claim"]):
                    count += 1
                    y, f, x = y + t["reward"][0], f + t["reward"][1], x + t["reward"][2]
                    if kind == "daily":
                        await track(uid, "quest")
        for key, prize in (("chest", CHEST), ("chest2", CHEST2)):
            if ov[key]["ready"] and await claim(uid, f"d:{day_key()}:{key}"):
                count += 1
                y, f, x = y + prize[0], f + prize[1], x + prize[2]
    await reward(uid, y, f, x)
    return count, y, f, x


# ------------------------------------------------------------------ kunlik sovg'a
@db.tagged("gift")
@db.whole
async def login_gift(uid):
    """(olindimi, seriya, yuan, oziq)"""
    p = await db.one("SELECT streak, streak_day FROM players WHERE user_id=?", uid)
    today_ = day_key()
    if p["streak_day"] == today_:
        return False, p["streak"], *LOGIN_GIFTS[p["streak"] % len(LOGIN_GIFTS)]
    streak = p["streak"] + 1 if p["streak_day"] == day_key(time.time() - 86400) else 1
    y, f = LOGIN_GIFTS[(streak - 1) % len(LOGIN_GIFTS)]
    await db.run("UPDATE players SET streak=?, streak_day=? WHERE user_id=?", streak, today_, uid)
    await track(uid, "gift")
    await reward(uid, y, f, 10)
    return True, streak, y, f
