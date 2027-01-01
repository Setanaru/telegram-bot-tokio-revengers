"""🎀 Support girl'lar: jang qilmaydi, butun to'daga yordam beradi. Hududga qo'yilmaydi, ochilishi bilan o'zi ishlaydi. Ro'yxati — data.GIRLS.

income — to'daning hamma hududlari daromadini (yuan va oziq) oshiradi: game.settle → boost().
food — butun to'daning kunlik ovqatini kamaytiradi: game.daily_food → diet().
save — to'daning yuan xarajatlari arzonlashadi. Foizi players.save da turadi, narxlar game.less() orqali hisoblanadi.
Bir turdagilarining foizi qo'shiladi."""
import random

from . import db, game
from .data import *  # noqa: F401,F403

esc = game.esc


def name(key) -> str:
    return f"{GIRLS[key]['emoji']} {GIRLS[key]['name']}"


def skill(key) -> str:
    x = GIRLS[key]
    return {"income": f"hamma hududlar daromadi +{x['pct']}%", "food": f"to'da −{x['pct']}% oziq yeydi", "save": f"xarajatlar −{x['pct']}%"}[x["kind"]]


async def mine(uid) -> list:
    """Ochilgan qizlar kaliti, olingan tartibida."""
    return [r["key"] for r in await db.all("SELECT key FROM girls WHERE user_id=? ORDER BY id", uid) if r["key"] in GIRLS]


def total(keys, kind) -> int:
    """Shu turdagi qizlarning jami foizi."""
    return sum(GIRLS[k]["pct"] for k in keys if k in GIRLS and GIRLS[k]["kind"] == kind)


async def boost(uid) -> float:
    """To'da hududlari daromadiga qo'shimcha ulush (0.0 — yo'q)."""
    return total(await mine(uid), "income") / 100


async def diet(uid) -> int:
    """Oshpaz qizlar to'da ovqatini necha foizga kamaytiryapti."""
    return total(await mine(uid), "food")


async def missing(uid) -> list:
    have = await mine(uid)
    return [k for k in GIRLS if k not in have]


async def room(uid) -> int:
    """Yana nechta aylantirish sotib olish mumkin."""
    return len(await missing(uid)) - (await game.get_player(uid))["girl_rolls"]


def odds(left) -> dict:
    """Hali yo'qlarining tushish ehtimoli, %."""
    w = sum(GIRLS[k]["w"] for k in left)
    return {k: 100 * GIRLS[k]["w"] / w for k in left}


async def recount(uid) -> None:
    """Xarajat chegirmasini qayta hisoblaydi."""
    await db.run("UPDATE players SET save=? WHERE user_id=?", total(await mine(uid), "save"), uid)


@db.whole
async def roll(uid):
    """Packdan kelgan aylantirish: hali yo'qlaridan biri chiqadi, takrorlanmaydi. Kalitini qaytaradi."""
    left = odds(await missing(uid))
    if not left or not await db.change("UPDATE players SET girl_rolls=girl_rolls-1 WHERE user_id=? AND girl_rolls>0", uid):
        return None
    key = random.choices(list(left), list(left.values()))[0]
    for t in await game.territories_of(uid):        # shu paytgacha yig'ilgani va yeyilgani eski hisobda
        await game.settle(t)
    await game.consume_food(uid)
    await db.run("INSERT INTO girls(user_id, key, created) VALUES(?,?,?)", uid, key, game.now())
    await recount(uid)
    return key


@db.whole
async def wipe(uid=None) -> None:
    """Noldan boshlash: hammasi ketadi. Hali ochilmagan aylantirishlar (girl_rolls) qoladi."""
    w, a = (" WHERE user_id=?", (uid,)) if uid else ("", ())
    await db.run(f"DELETE FROM girls{w}", *a)
    await db.run(f"UPDATE players SET save=0{w}", *a)


@db.whole
async def startup(bot=None) -> None:
    """data.GIRLS dagi foizlar o'zgargan bo'lsa, chegirmalar ham yangilanadi."""
    for r in await db.all("SELECT DISTINCT user_id FROM girls"):
        await recount(r["user_id"])
