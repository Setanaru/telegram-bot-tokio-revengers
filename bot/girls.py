"""🎀 Support girl'lar: jang qilmaydi, to'daga yordam beradi. Ro'yxati — data.GIRLS.

income — bitta ko'chaga qo'yiladi, shu ko'cha daromadini (yuan va oziq) oshiradi: game.settle → boost().
food — bitta ko'chaga qo'yiladi, butun to'daning kunlik ovqatini kamaytiradi: game.daily_food → diet().
save — qo'yish shart emas: to'daning yuan xarajatlari arzonlashadi. Foizi players.save da turadi, narxlar game.less() orqali hisoblanadi."""
import random

from . import db, game
from .data import *  # noqa: F401,F403

esc = game.esc


def name(key) -> str:
    return f"{GIRLS[key]['emoji']} {GIRLS[key]['name']}"


def skill(key) -> str:
    x = GIRLS[key]
    return f"turgan hududining daromadi +{x['pct']}%" if x["kind"] == "income" else f"hududda tursa, to'da −{x['pct']}% oziq yeydi" if x["kind"] == "food" else f"xarajatlar −{x['pct']}%"


def badge(key) -> str:
    """Hudud yonida: nima berayotgani qisqacha."""
    x = GIRLS[key]
    return f"daromad +{x['pct']}%" if x["kind"] == "income" else f"to'da ovqati −{x['pct']}%"


def plus(key) -> float:
    """Shu qiz turgan ko'cha daromadiga qo'shimcha ulush (0.0 — daromadga ta'sir qilmaydi yoki hech kim yo'q)."""
    return GIRLS[key]["pct"] / 100 if key in GIRLS and GIRLS[key]["kind"] == "income" else 0.0


async def diet(uid) -> int:
    """Ko'chalarda turgan oshpaz qizlar to'da ovqatini necha foizga kamaytiryapti."""
    return sum(GIRLS[k]["pct"] for k in (await posts(uid)).values() if GIRLS[k]["kind"] == "food")


async def mine(uid) -> dict:
    """{kalit: turgan ko'chasi yoki None}. Ko'cha boshqaga o'tgan yoki egasiz qolgan bo'lsa — uyda."""
    rows = await db.all("SELECT g.key, t.id tid FROM girls g LEFT JOIN territories t ON t.id=g.territory_id AND t.owner_id=g.user_id WHERE g.user_id=? ORDER BY g.id", uid)
    return {r["key"]: r["tid"] for r in rows if r["key"] in GIRLS}


async def posts(uid) -> dict:
    """{ko'cha: kalit}"""
    return {t: k for k, t in (await mine(uid)).items() if t}


async def boost(uid, tid) -> float:
    """Ko'cha daromadiga qo'shimcha ulush (0.0 — hech kim turmagan)."""
    key = await db.val("SELECT key FROM girls WHERE user_id=? AND territory_id=?", uid, tid)
    return plus(key)


async def missing(uid) -> list:
    have = await mine(uid)
    return [k for k in GIRLS if k not in have]


async def room(uid) -> int:
    """Yana nechta aylantirish sotib olish mumkin."""
    return len(await missing(uid)) - (await game.get_player(uid))["girl_rolls"]


def odds(left) -> dict:
    """Hali yo'qlarining tushish ehtimoli, %."""
    total = sum(GIRLS[k]["w"] for k in left)
    return {k: 100 * GIRLS[k]["w"] / total for k in left}


async def recount(uid) -> None:
    """Xarajat chegirmasini qayta hisoblaydi."""
    await db.run("UPDATE players SET save=? WHERE user_id=?", sum(GIRLS[k]["pct"] for k in await mine(uid) if GIRLS[k]["kind"] == "save"), uid)


@db.whole
async def roll(uid):
    """Packdan kelgan aylantirish: hali yo'qlaridan biri chiqadi, takrorlanmaydi. Kalitini qaytaradi."""
    left = odds(await missing(uid))
    if not left or not await db.change("UPDATE players SET girl_rolls=girl_rolls-1 WHERE user_id=? AND girl_rolls>0", uid):
        return None
    key = random.choices(list(left), list(left.values()))[0]
    await db.run("INSERT INTO girls(user_id, key, created) VALUES(?,?,?)", uid, key, game.now())
    await recount(uid)
    return key


@db.whole
async def place(uid, key, tid) -> str:
    """Ko'chaga qo'yadi (tid=0 — uyga qaytaradi). Oldingi daromad va ovqat eski stavkada hisoblab qo'yiladi. Xato matnini qaytaradi."""
    have = await mine(uid)
    if key not in have or GIRLS[key]["kind"] == "save":
        return "Bu qiz sizda yo'q."
    t = await game.get_territory(tid) if tid else None
    if tid and (not t or t["owner_id"] != uid):
        return "Bu hudud endi sizniki emas."
    other = next((k for k, x in have.items() if tid and x == tid and k != key), None)
    if other:
        return f"Bu hududda {name(other)} turibdi. Har hududga bittadan."
    old = await game.get_territory(have[key]) if have[key] else None
    for x in (old, t):
        if x:
            await game.settle(x)
    await game.consume_food(uid)            # shu paytgacha yeyilgani eski hisobda
    await db.run("UPDATE girls SET territory_id=? WHERE user_id=? AND key=?", tid or None, uid, key)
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
