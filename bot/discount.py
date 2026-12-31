"""🏷 VIP do'kondagi chegirma: admin foiz, muddat, nom va packlarni belgilaydi, muddati tugagach o'zi o'chadi."""
import json

from . import db
from .data import DISCOUNT_HOLD_H, DISCOUNT_MAX, DISCOUNT_MIN, VIP_PACKS
from .game import now


async def active():
    """Hozirgi chegirma: {"pct", "until", "name", "packs"} yoki None."""
    d = json.loads(await db.get_setting("discount") or "null")
    return d if d and d["until"] > now() else None


def cut(price: int, pct: int) -> int:
    """Chegirmali narx, 100 so'mgacha yaxlitlangan."""
    return max(100, round(price * (100 - pct) / 100 / 100) * 100)


def price(key, d) -> int:
    base = VIP_PACKS[key]["price"]
    return cut(base, d["pct"]) if d and key in d["packs"] else base


async def price_for(uid, key) -> int:
    """O'yinchiga hozirgi narx. Chegirmali narxni ko'rgan odam pul o'tkazguncha chegirma tugab qolsa, ko'rgan narxi biroz saqlanadi."""
    cur = price(key, await active())
    seen = await db.val("SELECT price FROM quotes WHERE user_id=? AND pack=? AND at>?", uid, key, now() - DISCOUNT_HOLD_H * 3600)
    return min(cur, seen) if seen else cur


async def remember(uid, key) -> None:
    cur = price(key, await active())
    if cur < VIP_PACKS[key]["price"] and cur <= await price_for(uid, key):
        await db.run("INSERT OR REPLACE INTO quotes(user_id, pack, price, at) VALUES(?,?,?,?)", uid, key, cur, now())


async def start(pct: int, days: int, name: str, packs: list) -> dict:
    d = {"pct": max(DISCOUNT_MIN, min(DISCOUNT_MAX, pct)), "until": now() + days * 86400, "name": name, "packs": packs}
    await db.set_setting("discount", json.dumps(d))
    return d


async def stop() -> None:
    await db.set_setting("discount", "")


@db.whole
async def startup(bot=None) -> None:
    """Bir martalik: Support girl pack chegirma yoqilgandan keyin qo'shilgan edi, ketayotgan chegirmaga va qoralamaga kiradi."""
    if await db.get_setting("sale_support"):
        return
    await db.set_setting("sale_support", 1)
    for key in ("discount", "discount_draft"):
        d = json.loads(await db.get_setting(key) or "null")
        if d and "support" not in d.get("packs", ["support"]):
            await db.set_setting(key, json.dumps(d | {"packs": [*d["packs"], "support"]}))
