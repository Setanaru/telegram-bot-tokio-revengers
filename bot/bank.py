"""🏦 Bank: safe, oziq ombori, kredit va foizli omonat. Pul har doim bitta atomar UPDATE bilan ko'chadi.

Kredit muddati o'tsa, bank kuch ishlatadi: seize() avval pulni, keyin oziq, moto, yigit va ko'chalarni oladi, squeeze() esa
qarzdor nimadir bosishidan oldin topgan pulini ushlab qoladi (middleware). Qarz yopilguncha to'xtamaydi."""
import math
import time

from . import db, game, msg
from .data import *  # noqa: F401,F403
from .progress import level_of

DAY = 86400
LATE: set[int] = set()          # muddati o'tgan qarzdorlar — har bosishda bazaga qaramaslik uchun
_next = 0.0
# amal: (qayerdan, qayerga)
MOVES = {"si": ("yuan", "safe"), "so": ("safe", "yuan"), "fi": ("food", "stock"), "fo": ("stock", "food")}


async def get(uid, kind):
    return await db.one("SELECT * FROM bank WHERE user_id=? AND kind=?", uid, kind)


def loan_limit(p) -> int:
    lvl = level_of(p["xp"])
    return 0 if lvl < LOAN_LEVEL or p["loan_ban"] > game.now() else min(LOAN_MAX, (lvl - 1) * LOAN_PER_LEVEL)


@db.tagged("safe")
@db.whole
async def move(uid, op, n) -> bool:
    """Qo'ldan safe/omborga yoki orqaga."""
    src, dst = MOVES[op]
    if n <= 0:
        return False
    if src == "food":
        await game.consume_food(uid)
    return bool(await db.change(f"UPDATE players SET {src}={src}-?, {dst}={dst}+? WHERE user_id=? AND {src}>=?", n, n, uid, n))


@db.tagged("loan")
@db.whole
async def take_loan(uid, days, n) -> bool:
    p, ts = await game.get_player(uid), game.now()
    if not BANK_MIN <= n <= loan_limit(p):
        return False
    due = n + int(n * LOANS[days])
    if not await db.change("INSERT OR IGNORE INTO bank(user_id, kind, amount, due, at, until) VALUES(?,'loan',?,?,?,?)",
                           uid, n, due, ts, ts + days * DAY):
        return False
    await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", n, uid)
    return True


@db.whole
async def reduce_debt(uid, n):
    """To'langan summani qarzdan ayiradi. Qolgan qarzni qaytaradi (0 — kredit yopildi)."""
    await db.run("UPDATE bank SET due=MAX(0, due-?) WHERE user_id=? AND kind='loan'", n, uid)
    if await db.change("DELETE FROM bank WHERE user_id=? AND kind='loan' AND due<=0", uid):
        LATE.discard(uid)
        return 0
    return (await get(uid, "loan") or {"due": 0})["due"]


@db.tagged("loan")
@db.whole
async def pay_loan(uid, n):
    """O'yinchi o'zi to'laydi. Qolgan qarz yoki None (to'lab bo'lmadi)."""
    loan = await get(uid, "loan")
    n = min(n, loan["due"]) if loan else 0
    if n <= 0 or not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", n, uid, n):
        return None
    return await reduce_debt(uid, n)


@db.tagged("dep")
@db.whole
async def open_deposit(uid, days, n) -> bool:
    ts = game.now()
    if not BANK_MIN <= n <= DEPOSIT_MAX or await get(uid, "dep"):
        return False
    if not await db.change("UPDATE players SET yuan=yuan-? WHERE user_id=? AND yuan>=?", n, uid, n):
        return False
    await db.run("INSERT INTO bank(user_id, kind, amount, due, at, until) VALUES(?,'dep',?,?,?,?)",
                 uid, n, n + int(n * DEPOSITS[days]), ts, ts + days * DAY)
    return True


@db.tagged("dep")
@db.whole
async def close_deposit(uid) -> int:
    """Omonatni qaytaradi: muddati tugagan bo'lsa foizi bilan, erta olinsa — foizsiz."""
    dep = await get(uid, "dep")
    if not dep or not await db.change("DELETE FROM bank WHERE user_id=? AND kind='dep'", uid):
        return 0
    n = dep["due"] if dep["until"] <= game.now() else dep["amount"]
    await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", n, uid)
    return n


@db.tagged("dep")
async def return_big(bot):
    """Chegara pasaytirilsa, undan katta eski omonatlar shu kungacha yig'ilgan foizi bilan egasiga qaytadi."""
    ts = game.now()

    async def back(d):
        uid, part = d["user_id"], min(1, max(0, ts - d["at"]) / max(1, d["until"] - d["at"]))
        gain = int((d["due"] - d["amount"]) * part)
        if not await db.change("DELETE FROM bank WHERE user_id=? AND kind='dep' AND amount=?", uid, d["amount"]):
            return
        await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", d["amount"] + gain, uid)
        from .ui import kb
        await game.notify(bot, uid, f"🏦 <b>Hurmatli mijoz!</b>\n\nBankimizning xizmat shartlari yangilandi: endi omonatga ko'pi bilan <b>{game.money(DEPOSIT_MAX)}</b> qo'yish mumkin.\n\n"
                                    f"Omonatingiz yig'ilgan foizi bilan qo'lingizga qaytarildi:\n📈 Omonat: {game.money(d['amount'])}\n➕ Foiz: {game.money(gain)}\n"
                                    f"💴 Jami: <b>{game.money(d['amount'] + gain)}</b>\n\nXohlasangiz, qaytadan omonat qo'yishingiz mumkin.\n\n<i>Hurmat bilan, bank xodimlari</i>",
                          kb([[("📈 Omonat qo'yish", "bk:d"), ("🔐 Safe", "bk:s")]]))
    await db.each("katta omonat", await db.all("SELECT * FROM bank WHERE kind='dep' AND amount>?", DEPOSIT_MAX), back, key="user_id")


# ------------------------------------------------------------------ undirish
@db.tagged("loan")
@db.whole
async def take_money(uid, rest) -> int:
    """Qo'ldagi va safedagi puldan rest gacha oladi. Olinganini qaytaradi."""
    taken = 0
    for col in ("yuan", "safe"):
        p = await game.get_player(uid)
        n = min(rest - taken, p[col])
        if n > 0 and await db.change(f"UPDATE players SET {col}={col}-? WHERE user_id=? AND {col}>=?", n, uid, n):
            taken += n
    return taken


@db.tagged("loan")
@db.whole
async def seize(uid, due):
    """Qarzni undiradi: pul → omonat → ko'chalardagi daromad → oziq → moto → yigitlar → ko'chalar. Mulk LOAN_SEIZE_RATE narxida
    pulga aylanadi, qarzdan ortgani o'yinchiga qoladi. (olingan pul, olingan mulk qatorlari, qisqa ro'yxat)"""
    taken = await take_money(uid, due)
    lines, short = [], []
    left_ = lambda: due - taken

    async def cash(n):          # mulk puli avval o'yinchi hisobiga tushadi, keyin qarzga olinadi
        nonlocal taken
        await db.run("UPDATE players SET yuan=yuan+? WHERE user_id=?", n, uid)
        taken += await take_money(uid, left_())

    if left_() > 0 and await get(uid, "dep"):
        await close_deposit(uid)
        taken += await take_money(uid, left_())
    if left_() > 0:
        with db.source("income"):
            for t in await game.territories_of(uid):
                y, food = await game.grab_income(t)
                if y or food:
                    await db.run("UPDATE players SET yuan=yuan+?, food=food+? WHERE user_id=?", y, food, uid)
        taken += await take_money(uid, left_())

    if left_() > 0:             # oziq: ombordagisi butunlay, qo'ldagisidan bir kunligi qoladi
        await game.consume_food(uid)
        p, keep, sold = await game.get_player(uid), await game.daily_food(uid), 0
        need = math.ceil(left_() * FOOD_LOT / FOOD_SELL_PRICE)
        for col, have in (("stock", p["stock"]), ("food", int(p["food"] - keep))):
            k = min(have, need - sold)
            if k > 0 and await db.change(f"UPDATE players SET {col}={col}-? WHERE user_id=? AND {col}>=?", k, uid, k):
                sold += k
        got = sold * FOOD_SELL_PRICE // FOOD_LOT
        if got:
            await cash(got)
            lines.append(f"🍙 Oziq: {sold} ta → {game.money(got)}")

    bikes = got = 0
    for k in BIKE_ORDER:
        price = int(BIKES[k]["price"] * LOAN_SEIZE_RATE)
        n = min((await game.free_bikes(q := await game.get_player(uid)))[k], q["bikes_" + k], math.ceil(left_() / price)) if left_() > 0 else 0
        if n > 0 and await db.change(f"UPDATE players SET bikes_{k}=bikes_{k}-? WHERE user_id=? AND bikes_{k}>=?", n, uid, n):
            await cash(n * price)
            bikes, got = bikes + n, got + n * price
    if bikes:
        lines.append(f"🏍 Mototsikl: {bikes} ta → {game.money(got)}")
        short.append(f"{bikes} ta mototsikl")

    if left_() > 0:             # uydagilar, keyin qo'riqdagilar; jang, ish, chegaradagilar qaytganda olinadi
        rows = await db.all("SELECT id, type, status FROM members WHERE owner_id=? AND secret=0 AND status IN ('home','guard')", uid)
        rows.sort(key=lambda m: (m["status"] != "home", UNITS[m["type"]]["price"]))
        ids, got = [], 0
        own = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND secret=0", uid)
        for m in rows[:max(0, own - START_MEMBERS)]:
            if got >= left_():
                break
            ids.append(m["id"])
            got += int(UNITS[m["type"]]["price"] * LOAN_SEIZE_RATE)
        if ids:
            await db.many("DELETE FROM members WHERE id=? AND owner_id=?", [(i, uid) for i in ids])
            await cash(got)
            lines.append(f"👥 Bank xizmatiga o'tgan yigitlar: {len(ids)} kishi → {game.money(got)}")
            short.append(f"{len(ids)} yigit")

    if left_() > 0:             # ko'chalar: arzonidan boshlab, bittasi qoladi; Don hududi va jang ketayotgani olinmaydi
        streets = sorted([t for t in await game.territories_of(uid) if not t["special"]], key=game.territory_value)
        lost = 0
        for t in streets:
            if left_() <= 0 or len(streets) - lost <= 1:
                break
            fresh = await game.get_territory(t["id"])
            if fresh["owner_id"] != uid or await game.active_attack_on(t["id"]):
                continue
            got = int(game.territory_value(fresh) * LOAN_SEIZE_RATE)
            await game.free_territory(t["id"])
            await cash(got)
            lost += 1
            lines.append(f"🏙 Ko'cha: {game.esc(game.tname(t))} → {game.money(got)}")
        if lost:
            short.append(f"{lost} ta ko'cha")
    return taken, lines, short


async def closed(bot, uid):
    await game.notify(bot, uid, "✅ <b>Qarz yopildi!</b> Bank endi sizga tegmaydi. Keyingi safar qarz olishdan oldin qaytarish yo'lini o'ylab qo'ying.")


@db.whole
async def squeeze(bot, uid):
    """Muddati o'tgan qarzdorning topgan puli u sarflab ulgurmasidan bankka o'tadi."""
    loan = await get(uid, "loan")
    if not loan or not loan["late"]:
        LATE.discard(uid)
        return
    n = await take_money(uid, loan["due"])
    if n and not await reduce_debt(uid, n):
        await closed(bot, uid)


async def tick(bot):
    global _next
    ts = game.now()
    first, last = (h * 3600 for h in LOAN_REMIND_H)

    async def step(b):
        uid = b["user_id"]
        if b["kind"] == "dep":
            await db.run("UPDATE bank SET told=1 WHERE user_id=? AND kind='dep'", uid)
            await game.notify(bot, uid, f"📈 <b>Omonat muddati tugadi!</b>\nSizni {game.money(b['due'])} kutyapti (foyda: "
                                        f"{game.money(b['due'] - b['amount'])}).\n👉 🏦 Bank → 📈 Omonatdan oling.")
        elif b["until"] > ts:
            await db.run("UPDATE bank SET told=? WHERE user_id=? AND kind='loan'", 2 if b["until"] <= ts + last else 1, uid)
            await game.notify(bot, uid, await reminder(b, ts), await buttons())
        else:
            await overdue(bot, b, ts)

    async def later(b):         # hisob qayta-qayta chiqmadi: bir soatdan keyin yana uriniladi
        await db.run("UPDATE bank SET told=1 WHERE user_id=? AND kind='dep'" if b["kind"] == "dep" else f"UPDATE bank SET until={ts + 3600} WHERE user_id=? AND kind='loan'", b["user_id"])
    due = await db.all("SELECT b.*, b.kind || b.user_id k FROM bank b JOIN players p ON p.user_id=b.user_id WHERE p.banned=0 AND "
                       "((b.kind='dep' AND b.until<=? AND b.told=0) OR (b.kind='loan' AND b.until<=?) OR (b.kind='loan' AND b.late=0 AND "
                       "((b.until<=? AND b.told<1 AND b.until-b.at>?) OR (b.until<=? AND b.told<2))))",
                       ts, ts, ts + first, first * 3 // 2, ts + last)
    await db.each("bank", due, step, later, key="k")
    if _next <= time.monotonic():           # minutiga bir marta: yashirib qo'yilgan yoki keyin topilgan mulk
        _next = time.monotonic() + 60
        LATE.clear()
        LATE.update([r["user_id"] for r in await db.all("SELECT b.user_id FROM bank b JOIN players p ON p.user_id=b.user_id "
                                                        "WHERE b.kind='loan' AND b.late>0 AND p.banned=0")])
        await db.each("qarz undirish", [{"id": u} for u in LATE], lambda r: press(bot, r["id"]))


async def buttons():
    from .ui import kb
    return kb([[("💳 Kredit", "bk:l")]])


async def lack(uid, due) -> int:
    """Hozir bank yechsa, qancha pul yetmaydi (0 — hammasi yetadi)."""
    p, dep = await game.get_player(uid), await get(uid, "dep")
    return max(0, due - p["yuan"] - p["safe"] - (dep["amount"] if dep else 0))


async def reminder(b, ts) -> str:
    n = await lack(b["user_id"], b["due"])
    return (f"💳 <b>Kreditni qaytarishga {game.left(b['until'] - ts)} qoldi!</b>\nQarz: <b>{game.money(b['due'])}</b>\n\n" + (
        f"🚨 Sizda yana <b>{game.money(n)}</b> yetmaydi. Muddat tugasa, bank mototsikl, yigit va ko'chalaringizni yarim narxga olib qo'yadi!" if n else
        "✅ Pulingiz yetadi: hozir o'zingiz to'lang yoki muddat tugaganda bank o'zi yechadi."))


@db.whole
async def press(bot, uid):
    """Kechikkan qarz bo'yicha takroriy undirish. Moto, yigit yoki ko'cha olingan bo'lsagina xabar beradi (oziq har daqiqada tushib turadi)."""
    loan = await get(uid, "loan")
    if not loan or not loan["late"]:
        return
    taken, lines, short = await seize(uid, loan["due"])
    rest = await reduce_debt(uid, taken) if taken else loan["due"]
    if short:
        await game.notify(bot, uid, "🏦 <b>Bank undiruvchilari yana keldi!</b>\n\n" + "\n".join(lines)
                          + (f"\n\nQolgan qarz: <b>{game.money(rest)}</b>" if rest else ""))
    if not rest:
        await closed(bot, uid)


@db.whole
async def overdue(bot, b, ts):
    """Muddat tugagan kuni va keyin har kuni: undirish + qolganiga jarima."""
    uid = b["user_id"]
    # keyingi hisob bir kundan keyin
    if not await db.change("UPDATE bank SET until=?, told=2, late=CASE late WHEN 0 THEN ? ELSE late END "
                           "WHERE user_id=? AND kind='loan' AND until=?", ts + DAY, ts, uid, b["until"]):
        return
    LATE.add(uid)
    due = (await get(uid, "loan"))["due"]
    taken, lines, short = await seize(uid, due)
    rest = await reduce_debt(uid, taken)
    if not lines and not rest:          # puli bor ekan — mulkka tegilmaydi, qora ro'yxatga ham tushmaydi
        await game.notify(bot, uid, f"💳 Kredit muddati tugadi: bank {game.money(taken)} yechib oldi. <b>Qarz yopildi.</b>")
        return
    fine = max(0, min(int(rest * LOAN_FINE), int(b["amount"] * LOAN_FINE_MAX) - b["fine"])) if rest else 0
    if fine:
        await db.run("UPDATE bank SET due=due+?, fine=fine+? WHERE user_id=? AND kind='loan'", fine, fine, uid)
    await db.run("UPDATE players SET loan_ban=? WHERE user_id=?", ts + LOAN_BAN_DAYS * DAY, uid)
    text = "🚨 <b>BANK UNDIRUVCHILARI KELDI!</b>\nKredit muddati o'tgan, pulingiz esa yetmadi.\n\n" + "\n".join(lines) + ("\n" if lines else "") \
        + f"💴 Qarzga o'tdi: {game.money(taken)}\n"
    if rest:
        text += (f"⚖️ Jarima: {game.money(fine)}\nQolgan qarz: <b>{game.money(rest + fine)}</b>\n\n"
                 "Qarz yopilguncha har topgan pulingiz bankka o'tadi, yangi mulk ham olinadi.")
    else:
        text += "✅ <b>Qarz yopildi.</b> Ortgan pul bo'lsa, qo'lingizda qoldi."
    await game.notify(bot, uid, text + f"\n🚫 {LOAN_BAN_DAYS} kun kredit berilmaydi.")
    if short:
        gang = game.esc((await game.get_player(uid))["gang"])
        await msg.group_post(bot, f"🏦 Bank undiruvchilari <b>{gang}</b> to'dasining eshigini qoqdi: qarz evaziga {', '.join(short)} olib ketildi!", minor=True)


@db.whole
async def startup(bot):
    """Qoidalar qattiqlashgan yangilanishdan keyin bir marta: qarzdorlar ogohlantiriladi va kamida bir kun vaqt oladi."""
    await return_big(bot)
    if await db.get_setting("loan_v2") == "1":
        return
    await db.set_setting("loan_v2", "1")
    ts = game.now()
    await db.run("UPDATE bank SET until=MAX(until, ?), told=(until<=?) WHERE kind='loan'", ts + DAY, ts + DAY)
    for b in await db.all("SELECT * FROM bank WHERE kind='loan'"):
        n = await lack(b["user_id"], b["due"])
        await game.notify(bot, b["user_id"], f"🏦 <b>Bank qoidalari qattiqlashdi!</b>\n\nQarzingiz: <b>{game.money(b['due'])}</b>\n⏳ Muddat: {game.left(b['until'] - ts)}\n"
                          + (f"⚠️ Hozir {game.money(n)} yetmaydi.\n" if n else "") + "\nVaqtida qaytarmasangiz, bank qo'l, safe va omonatdagi pulni, yetmasa "
                          "mototsikl, yigit va ko'chalaringizni yarim narxga olib qo'yadi. Hoziroq to'lab qo'ying!", await buttons())


@db.tagged("admin")
@db.whole
async def wipe(uid=None):
    """Mavsum yangilanganda yoki o'yinchi noldan boshlaganda."""
    await db.run("DELETE FROM bank" + (" WHERE user_id=?" if uid else ""), *([uid] if uid else []))
    LATE.clear() if uid is None else LATE.discard(uid)
    await db.run("UPDATE players SET safe=0, stock=0, loan_ban=0" + (" WHERE user_id=?" if uid else ""), *([uid] if uid else []))
