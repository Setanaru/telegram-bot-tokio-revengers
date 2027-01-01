"""🎀 Support girl'lar: jang qilmaydi, butun to'daga yordam beradi. Hududga qo'yilmaydi, ochilishi bilan o'zi ishlaydi. Ro'yxati — data.GIRLS.

income — to'daning hamma hududlari daromadini (yuan va oziq) oshiradi: game.settle → boost().
food — butun to'daning kunlik ovqatini kamaytiradi: game.daily_food → diet().
save — to'daning yuan xarajatlari arzonlashadi. Foizi players.save da turadi, narxlar game.less() orqali hisoblanadi.
Bir turdagilarining foizi qo'shiladi. Qiz 1-darajada keladi, yuanga GIRL_MAX gacha oshiriladi: eng yuqorisida foizi data dagi pct."""
import random

from . import db, game
from .data import *  # noqa: F401,F403

esc = game.esc


def name(key) -> str:
    return f"{GIRLS[key]['emoji']} {GIRLS[key]['name']}"


def pct(key, lvl) -> int:
    """Shu darajadagi foizi."""
    return GIRLS[key]["pct"] * lvl // GIRL_MAX


def skill(key, lvl=GIRL_MAX) -> str:
    x = pct(key, lvl)
    return {"income": f"hamma hududlar daromadi +{x}%", "food": f"to'da −{x}% oziq yeydi", "save": f"xarajatlar −{x}%"}[GIRLS[key]["kind"]]


def grows(key) -> str:
    """Packdan chiqadigan qizning imkoniyati: qaysi foizdan qaysigacha."""
    return skill(key).replace(f"{GIRLS[key]['pct']}%", f"{pct(key, 1)}–{GIRLS[key]['pct']}%")


async def mine(uid) -> dict:
    """Ochilgan qizlar: {kaliti: darajasi}, olingan tartibida."""
    return {r["key"]: r["lvl"] for r in await db.all("SELECT key, lvl FROM girls WHERE user_id=? ORDER BY id", uid) if r["key"] in GIRLS}


def total(have, kind) -> int:
    """Shu turdagi qizlarning jami foizi. have — {kaliti: darajasi}."""
    return sum(pct(k, n) for k, n in have.items() if k in GIRLS and GIRLS[k]["kind"] == kind)


async def boost(uid) -> float:
    """To'da hududlari daromadiga qo'shimcha ulush (0.0 — yo'q)."""
    return total(await mine(uid), "income") / 100


async def diet(uid) -> int:
    """Oshpaz qizlar to'da ovqatini necha foizga kamaytiryapti."""
    return total(await mine(uid), "food")


async def missing(uid) -> list:
    have = await mine(uid)
    return [k for k in GIRLS if k not in have]


def odds() -> dict:
    """Packdan tushish ehtimoli, %: doim bir xil, bori ham qayta tushadi."""
    w = sum(x["w"] for x in GIRLS.values())
    return {k: 100 * x["w"] / w for k, x in GIRLS.items()}


async def recount(uid) -> None:
    """Xarajat chegirmasini qayta hisoblaydi."""
    await db.run("UPDATE players SET save=? WHERE user_id=?", total(await mine(uid), "save"), uid)


async def close(uid) -> None:
    """Foizlar o'zgarishidan oldin: shu paytgacha yig'ilgani va yeyilgani eski hisobda yopiladi."""
    for t in await game.territories_of(uid):
        await game.settle(t)
    await game.consume_food(uid)


@db.whole
async def roll(uid):
    """Packdan kelgan aylantirish: (kaliti, yangimi). Bori yana tushsa, o'rniga GIRL_TWIN_YUAN yuan. Aylantirish bo'lmasa — None."""
    if not await db.change("UPDATE players SET girl_rolls=girl_rolls-1 WHERE user_id=? AND girl_rolls>0", uid):
        return None
    c = odds()
    key = random.choices(list(c), list(c.values()))[0]
    if key not in await missing(uid):
        with db.source("twin"):
            await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", GIRL_TWIN_YUAN, uid)
        return key, False
    await close(uid)
    await db.run("INSERT INTO girls(user_id, key, lvl, created) VALUES(?,?,1,?)", uid, key, game.now())
    await recount(uid)
    return key, True


def cost(key, lvl, p) -> int:
    """Keyingi daraja narxi, chegirmasi bilan."""
    return game.less(p, GIRL_UP * GIRLS[key]["pct"] * (lvl + 1))


@db.whole
async def upgrade(uid, key, lvl) -> str:
    """lvl darajadan keyingisiga oshiradi. lvl — tugma chiqqan paytdagi daraja: ikki marta bosilsa, pul bir marta ketadi. Xatosini qaytaradi."""
    now_ = (await mine(uid)).get(key)
    if now_ != lvl:
        return ""
    if lvl >= GIRL_MAX:
        return "U eng yuqori darajada."
    c = cost(key, lvl, await game.get_player(uid))
    await close(uid)
    if not await game.pay(uid, c):
        return f"Pul yetmaydi: {game.money(c)} kerak."
    await db.run("UPDATE girls SET lvl=lvl+1 WHERE user_id=? AND key=?", uid, key)
    await recount(uid)
    return ""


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
