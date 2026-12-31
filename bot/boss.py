"""♾ Cheksiz rejim — bosh adminning o'z hisobi uchun (admin panel → Sozlamalar).

Yoqilganda yuan va oziq tugamaydi (db.w_boss triggeri to'ldirib turadi), VIP doimiy, daraja eng yuqori, hamma premium personaj va support girl bor,
kunlik cheklovlar yo'q. Evaziga hech bir reytingda ko'rinmaydi, o'yinchilar mukofotidan ulush ham olmaydi (players.boss=0 sharti va db.BOSS).
O'chirilsa, avvalgi holati qaytadi: u settings «boss:<id>» da saqlanadi."""
import json

from . import db, game, girls, heroes, premium, progress
from .config import ADMIN_IDS
from .data import *  # noqa: F401,F403

FOREVER = 4102444800            # 2100-yil
KEPT = ("yuan", "food", "xp", "vip_until", "photo_until", "video_until", "sub_until", "spy_pass", "renames")


async def settle(uid) -> None:
    """Hududlarda yig'ilgani eski stavkada hisoblanadi: VIP daromadi orqaga qo'shilib ketmasin."""
    for t in await game.territories_of(uid):
        await game.settle(t)


async def equip(uid) -> dict:
    """Hamma narsani beradi. Yangi qo'shilgan personaj va qizlarni qaytaradi."""
    have, girl = {h["key"] for h in await heroes.mine(uid)}, await girls.missing(uid)
    pers = [k for k, x in HEROES.items() if x["pro"] and k not in have]
    for k in pers:
        await heroes.add(uid, k)
    for k in girl:
        await db.run("INSERT INTO girls(user_id, key, created) VALUES(?,?,?)", uid, k, game.now())
    await girls.recount(uid)
    await db.run("UPDATE players SET yuan=?, food=?, xp=MAX(xp, ?), vip_until=?, photo_until=?, video_until=?, sub_until=?, spy_pass=?, renames=? WHERE user_id=?",
                 BOSS_FULL, BOSS_FULL, progress.xp_for(MAX_PLAYER_LEVEL), FOREVER, FOREVER, FOREVER, FOREVER, BOSS_PASS, BOSS_PASS, uid)
    premium.forget(uid)
    return {"heroes": pers, "girls": girl}


async def busy(uid) -> bool:
    """Personaji hujumda yoki chegarada: jang o'rtasida olib qo'yib bo'lmaydi."""
    return any(h["status"] in ("attack", "border") for h in await heroes.mine(uid))


@db.whole
async def on(uid) -> bool:
    p = await game.get_player(uid)
    if not p or uid not in ADMIN_IDS or p["boss"]:
        return False
    await settle(uid)
    await db.run("UPDATE players SET boss=1 WHERE user_id=?", uid)
    await db.set_setting(f"boss:{uid}", json.dumps({k: p[k] for k in KEPT} | await equip(uid)))
    await db.after(db.BOSS.add, uid)
    return True


@db.whole
async def off(uid) -> bool:
    p = await game.get_player(uid)
    if not p or not p["boss"] or await busy(uid):
        return False
    await settle(uid)
    was = json.loads(await db.get_setting(f"boss:{uid}") or "{}")
    # boss=0 bilan bir so'rovda: aks holda trigger pulni yana to'ldirib qo'yadi
    back = {k: was[k] for k in KEPT if k in was}
    await db.run(f"UPDATE players SET boss=0{''.join(f', {k}=?' for k in back)} WHERE user_id=?", *back.values(), uid)
    for table in ("heroes", "girls"):
        await db.many(f"DELETE FROM {table} WHERE user_id=? AND key=?", [(uid, k) for k in was.get(table, [])])
    await girls.recount(uid)
    await db.set_setting(f"boss:{uid}", "")
    await db.after(db.BOSS.discard, uid)
    premium.forget(uid)
    return True


@db.whole
async def renew() -> None:
    """Yangi mavsum hammasini noldan boshlaydi: cheksiz hisob yana to'ldiriladi, o'chirilganda esa yangi mavsum boshidagi holat qaytadi."""
    for r in await db.all("SELECT * FROM players WHERE boss=1"):
        uid = r["user_id"]
        was = json.loads(await db.get_setting(f"boss:{uid}") or "{}")
        await db.set_setting(f"boss:{uid}", json.dumps(was | {"yuan": START_YUAN, "food": START_FOOD, "xp": 0} | await equip(uid)))
