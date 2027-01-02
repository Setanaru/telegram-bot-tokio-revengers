"""📅 Reja: admin oldindan belgilagan promokod va quizlar o'z vaqtida o'zi chiqadi. Vaqtlar Toshkent bo'yicha.

settings.agenda = [{"id", "kind": "promo"/"quiz", "at": keyingi vaqti, "every": necha kunda bir (0 — bir marta), "by": admin,
promo: "code" (bo'sh — tasodifiy), "yuan", "food", "men"; quiz: "n" savol, "prizes": o'rinlar bo'yicha yuan yoki null (odatdagi)}]"""
import json
import logging
from datetime import timedelta

from . import db, game, nights, quiz, warplan
from .progress import local

log = logging.getLogger(__name__)
LATE = 3600             # bot o'chib turgan yoki oldingi quiz cho'zilgan bo'lsa, shuncha soniyagacha kechikib ham chiqadi
MANY = 30
EVERY = {0: "bir marta", 1: "har kuni", 2: "kunora", 7: "har hafta"}


async def load() -> list:
    return sorted(json.loads(await db.get_setting("agenda") or "[]"), key=lambda x: (x["at"], x["id"]))


async def save(rows) -> None:
    await db.set_setting("agenda", json.dumps(rows, ensure_ascii=False))


@db.whole
async def put(x) -> dict:
    """Yangi reja qo'shadi yoki borini (id) almashtiradi."""
    rows = await load()
    x = x | {"id": x.get("id") or max([r["id"] for r in rows], default=0) + 1}
    await save([r for r in rows if r["id"] != x["id"]] + [x])
    return x


@db.whole
async def drop(i) -> dict | None:
    rows = await load()
    await save([r for r in rows if r["id"] != i])
    return next((r for r in rows if r["id"] == i), None)


def label(x) -> str:
    return f"🎟 {x['code'] or 'Tasodifiy kod'}" if x["kind"] == "promo" else f"🧠 Quiz, {x['n']} savol"


def prize(x, usual) -> str:
    """Mukofoti qisqacha. usual — odatdagi quiz mukofotlari."""
    if x["kind"] == "promo":
        return f"{game.money(x['yuan'])} + {game.food_str(x['food'])}, {x['men']} kishiga"
    p = x["prizes"] or usual
    return f"jami {game.money(sum(p))}gacha, 1-o'ringa {game.money(p[0])}"


async def busy(ts) -> str:
    """Shu vaqtda urush yoki voqea bo'lsa, ogohlantirish."""
    for s, d in warplan.times(await warplan.load(), ts):
        if s <= ts < s + d * 60:
            return "⚔️ Bu vaqtda urush bor."
    d = nights.day(ts)
    if d in nights.plan() and d not in await nights.off():
        key = nights.plan()[d][0]
        start = nights.opening(d) + (nights.road(d) * 3600 if key == "inv" else 0)
        if start - 1800 <= ts < start + 7200:
            return f"{nights.title(key)}: shu kuni {local(start):%H:%M} da."
    return ""


def following(x, ts) -> int:
    """Takrorlanadigan rejaning ts dan keyingi vaqti (0 — boshqa bo'lmaydi)."""
    at = x["at"]
    while x["every"] and at <= ts:
        at = int((local(at) + timedelta(days=x["every"])).timestamp())
    return at if at > ts else 0


async def _next(x) -> None:
    at = following(x, game.now())
    await (put(x | {"at": at}) if at else drop(x["id"]))


async def _promo(bot, x) -> None:
    from .acts import log as note
    from .handlers.promos import announce, fresh
    code = (x["code"] + (f"-{local(x['at']):%d%m}" if x["every"] else "")) if x["code"] else fresh()
    while await db.val("SELECT 1 FROM promo WHERE code=?", code):
        code = fresh()
    await db.run("INSERT INTO promo(code, yuan, food, uses_left, created, by_uid) VALUES(?,?,?,?,?,?)", code, x["yuan"], x["food"], x["men"], game.now(), x["by"])
    sent = await announce(bot, code, x["yuan"], x["food"], x["men"])
    await note(x["by"], f"Reja: promokod {code}: {x['yuan']} ¥, {x['food']} oziq, {x['men']} kishi")
    await quiz.tell_admins(bot, f"📅 Reja bo'yicha promokod ochildi: <code>{code}</code>\n{prize(x, ())}" + ("" if sent else "\n⚠️ Kanal ulanmagan, e'lon chiqmadi."))


async def _quiz(bot, x) -> None:
    from .acts import log as note
    chat = quiz.group_id()
    err = await quiz.start(bot, chat, x["n"], x["prizes"]) if chat else "Rasmiy guruh ulanmagan."
    if err:
        await quiz.tell_admins(bot, f"📅 Rejadagi quiz boshlanmadi: {err}")
    else:
        await note(x["by"], f"Reja: {x['n']} savollik quiz boshlandi")


async def tick(bot) -> None:
    ts, go = game.now(), []

    async def one(x):
        await _next(x)
        if ts - x["at"] > LATE:
            await quiz.tell_admins(bot, f"📅 {label(x)} o'tkazib yuborildi: {local(x['at']):%d.%m %H:%M} da bot o'chiq yoki quiz band edi.")
        elif x["kind"] == "promo":
            await _promo(bot, x)
        else:
            go.append(x)            # quiz uzoq davom etadi: baza amalidan tashqarida boshlanadi
    due = [x for x in await load() if x["at"] <= ts and not (x["kind"] == "quiz" and quiz.RUN and ts - x["at"] <= LATE)]      # quiz ketyapti: tugashini kutadi
    await db.each("reja", due[:5], one, _next)
    for x in go[:1]:
        await _quiz(bot, x)
    for x in go[1:]:                # bir vaqtga ikkita quiz qo'yilgan: ikkinchisi birinchisidan keyin
        await put(x)
