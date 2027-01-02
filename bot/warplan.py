"""🗓 Urush jadvali: haftaning har kuniga alohida vaqt va davomiylik, bir martalik urushlar. Vaqtlar Toshkent bo'yicha.

settings.war_plan = {"w": {"2": [1200, 120]}, "once": [[ts, 120]]}: w — hafta kuni (0 — dushanba): [kun boshidan daqiqa, davomiyligi daqiqada];
alt — kunora: ["2026-12-30" (birinchi kun), daqiqa, davomiyligi]; once — boshlanish vaqti va davomiyligi. settings.war_fired — boshlab bo'lingan vaqtlar: admin to'xtatgan urush qayta ochilmaydi."""
import json
from datetime import date, timedelta

from . import db, game
from .progress import local

DAYS = ("Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba")
LAST = 600          # tugashiga shundan kam qolgan bo'lsa, kechikkan urush ochilmaydi (server o'chib turganda)
ONCE_MAX, ONCE_DAYS = 10, 60


@db.whole
async def load() -> dict:
    plan = json.loads(await db.get_setting("war_plan") or "null")
    if plan is None:
        plan, old = {"w": {}, "once": []}, await db.get_setting("war_sched")
        if old:         # eski sozlama: har kuni bir xil soatda
            h, d = map(int, old.split("-"))
            plan["w"] = {str(i): [h * 60, d * 60] for i in range(7)}
            await db.set_setting("war_sched", "")
        await save(plan)
        await skip_now(plan)
    return plan


async def save(plan):
    await db.set_setting("war_plan", json.dumps(plan))


def midnight(ts=None):
    return local(ts).replace(hour=0, minute=0, second=0, microsecond=0)


def times(plan, ts=None) -> list:
    """Kechadan bir hafta keyingacha hamma urush: [(boshlanishi, necha daqiqa)]."""
    ts = game.now() if ts is None else ts
    day, out = midnight(ts), []
    for i in range(-1, 8):
        d = day + timedelta(days=i)
        if w := plan["w"].get(str(d.weekday())):
            out.append((int(d.timestamp()) + w[0] * 60, w[1]))
        if (a := plan.get("alt")) and (n := (d.date() - date.fromisoformat(a[0])).days) >= 0 and n % 2 == 0:
            out.append((int(d.timestamp()) + a[1] * 60, a[2]))
    return sorted(set(out) | {(s, d) for s, d in plan["once"]})


async def fired() -> list:
    return json.loads(await db.get_setting("war_fired") or "[]")


@db.whole
async def mark(*starts):
    if starts:
        await db.set_setting("war_fired", json.dumps(((await fired()) + list(starts))[-30:]))


@db.whole
async def skip_now(plan) -> bool:
    """Jadval o'zgarganda hozirgi vaqt urush ichiga tushib qolsa, u birdan ochilmaydi. Shunday bo'lsa — True."""
    ts, done = game.now(), await fired()
    now_ = [s for s, d in times(plan) if s <= ts < s + d * 60 and s not in done]
    await mark(*now_)
    return bool(now_)


@db.whole
async def due() -> list:
    """Hozir boshlanishi kerak bo'lgan urushlar."""
    plan, ts = await load(), game.now()
    if any(s + d * 60 <= ts for s, d in plan["once"]):
        plan["once"] = [x for x in plan["once"] if x[0] + x[1] * 60 > ts]
        await save(plan)
    done = await fired()
    return [(s, d) for s, d in times(plan) if s <= ts < s + d * 60 - LAST and s not in done]


async def coming():
    """Keyingi urush (boshlanishi, daqiqasi) yoki None."""
    ts = game.now()
    return next(((s, d) for s, d in times(await load()) if s > ts), None)


def alt_on(plan) -> list:
    """Kunora jadvaldagi keyingi uchta urush vaqti."""
    a = plan.get("alt")
    return [s for s, d in times({"w": {}, "once": [], "alt": a}) if s > game.now()][:3] if a else []


async def first_alt() -> date:
    """Kunora jadvalning birinchi kuni: urushlar taqvimdagi voqea va bosqin kunlariga kamroq tushadigan qilib, oxirgi urushdan keyin kamida bir kun o'tkazib."""
    from . import nights
    busy, last = nights.plan(), await db.get_setting("war_day") or ""
    today = local().date()
    days = [today + timedelta(days=i + (local().hour >= 20)) for i in (0, 1)]
    clash = lambda d: (sum((d + timedelta(days=2 * i)).isoformat() in busy for i in range(11)), (d - timedelta(days=1)).isoformat() == last or d.isoformat() == last, d)
    return min(days, key=clash)


def on_day(plan, day) -> bool:
    """Shu kuni (date) urush rejalashtirilganmi."""
    a = plan.get("alt")
    return str(day.weekday()) in plan["w"] or bool(a) and (n := (day - date.fromisoformat(a[0])).days) >= 0 and n % 2 == 0 or any(local(s).date() == day for s, _ in plan["once"])


def dur(m) -> str:
    h, m = divmod(m, 60)
    return " ".join(x for x in (f"{h} soat" if h else "", f"{m} daqiqa" if m else "") if x)


def when(ts) -> str:
    """«bugun 20:00», «ertaga 20:00», «juma 20:00» yoki sana bilan."""
    days = (midnight(ts) - midnight()).days
    d = local(ts)
    return ("bugun" if days == 0 else "ertaga" if days == 1 else DAYS[d.weekday()].lower() if 1 < days < 7 else f"{d:%d.%m}, {DAYS[d.weekday()].lower()}") + f" {d:%H:%M}"


async def next_line() -> str:
    n = await coming()
    return f"{when(n[0])} da, {dur(n[1])}" if n else ""
