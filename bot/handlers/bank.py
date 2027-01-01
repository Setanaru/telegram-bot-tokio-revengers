"""🏦 Bank bo'limi: 🔐 safe, 📦 oziq ombori, 💳 kredit, 📈 omonat."""
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import bank, game, progress
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Player, alert, grid, kb, show

router = Router()
money, food_str, left = game.money, game.food_str, game.left
HOME = ("🏦 Bank", "bank")
OP = r"(si|so|fi|fo|pay|ln[137]|dp[137])"
SECTION = {"si": "s", "so": "s", "fi": "f", "fo": "f", "pay": "l", "ln": "l", "dp": "d"}
ASK = {"si": "🔐 Safega qancha pul solamiz?", "so": "💴 Safedan qancha olamiz?", "fi": "📦 Omborga qancha oziq qo'yamiz?",
       "fo": "🍙 Ombordan qancha oziq olamiz?", "pay": "💳 Qarzdan qancha to'laysiz?", "ln": "💳 Qancha kredit olasiz?",
       "dp": "📈 Omonatga qancha qo'yasiz?"}


FORCE = (f"🚨 <b>Vaqtida qaytarmasangiz, bank kuch ishlatadi:</b>\n1. Qo'l, safe va omonatdagi pulni oladi\n"
         f"2. Yetmasa — oziq, mototsikl, yigit va ko'chalaringizni yarim narxga olib qo'yadi ({START_MEMBERS} yigit va 1 ko'cha qoladi)\n"
         f"3. Qarz yopilguncha har topgan pulingiz bankka ketadi, kuniga +{LOAN_FINE:.0%} jarima\n"
         f"4. {LOAN_BAN_DAYS} kun kredit berilmaydi, guruhda hamma biladi")


async def contract(uid, days, n):
    """Kredit berishdan oldingi oxirgi savol: qancha qaytariladi va o'yinchi buni eplay oladimi."""
    due = n + int(n * LOANS[days])
    p = await game.get_player(uid)
    daily = int(sum(game.rate(t) for t in await game.territories_of(uid)) * 24 * (1 + VIP_INCOME_BONUS if game.is_vip(p) else 1))
    need = -(-due // days)
    text = (f"💳 <b>KREDIT SHARTNOMASI</b>\n\n💴 Olasiz: <b>{money(n)}</b>\n💸 Qaytarasiz: <b>{money(due)}</b>\n"
            f"⏳ Muddat: {days} kun — {progress.local(game.now() + days * 86400).strftime('%d.%m %H:%M')} gacha\n\n"
            f"📅 Kuniga <b>{money(need)}</b> yig'ishingiz kerak\n🏙 Ko'chalaringiz kuniga ko'pi bilan {money(daily)} beradi — "
            + ("✅ yetadi" if daily >= need else "⚠️ <b>yetmaydi</b>, qolganini boshqa yo'l bilan topasiz") + f"\n\n{FORCE}\n\n🤔 Qanday qaytarishni o'ylab qo'ydingizmi?")
    return text, [[("✅ Roziman, olaman", f"bk:lok{days}:{n}")], [("❌ Kerak emas", "bk:l")]]


async def limit(uid, op) -> int:
    """Shu amal uchun eng katta miqdor."""
    if op[0] == "f":
        await game.consume_food(uid)
    p = await game.get_player(uid)
    if op in bank.MOVES:
        return int(p[bank.MOVES[op][0]])
    if op == "pay":
        loan = await bank.get(uid, "loan")
        return min(loan["due"], p["yuan"]) if loan else 0
    if op[:2] == "ln":
        return 0 if await bank.get(uid, "loan") else bank.loan_limit(p)
    return 0 if await bank.get(uid, "dep") else min(DEPOSIT_MAX, p["yuan"])


def picks(op, sign):
    return [(f"{sign} {name}", f"bk:{op}:{n}") for n, name in ((25, "25%"), (50, "50%"), (100, "Hammasi"))]


def both(put, take, verb):
    """Safe va ombor tugmalari: solish, olish, istagan miqdorni yozish."""
    return [picks(put, "⬇️"), picks(take, "⬆️"), [(f"✍️ {verb}", f"bk:{put}:w"), ("✍️ Olish", f"bk:{take}:w"), HOME], [BACK]]


async def view(uid, sec=""):
    await game.consume_food(uid)
    p = await game.get_player(uid)
    loan, dep, ts = await bank.get(uid, "loan"), await bank.get(uid, "dep"), game.now()
    if sec == "s":
        return (f"🔐 <b>SAFE</b>\n\n🔐 Safeda: <b>{money(p['safe'])}</b>\n💴 Qo'lda: {money(p['yuan'])}\n\n"
                "• Safedagi pul reytingda va profilingizda ko'rinmaydi — faqat siz bilasiz.\n"
                "• 🚨 Bosqinda shahar talansa ham, safega tegishmaydi.\n"
                "• Sotib olish uchun pulni avval safedan chiqarasiz.\n\n⬇️ safega solish, ⬆️ safedan olish, ✍️ miqdorni yozish",
                both("si", "so", "Solish"))
    if sec == "f":
        return (f"📦 <b>OZIQ OMBORI</b>\n\n📦 Omborda: <b>{food_str(p['stock'])}</b>\n🍙 Qo'lda: {food_str(p['food'])}\n"
                f"👥 To'da kuniga {await game.daily_food(uid)} oziq yeydi\n\n"
                "• Ombordagi oziqni hech kim yemaydi — qaytarib olmaguningizcha turadi.\n"
                "• ⚠️ Odamlar faqat qo'ldagi oziqni yeydi. U tugasa, ombor to'la bo'lsa ham och qolishadi: qo'riqchilar postni tashlaydi.\n\n"
                "⬇️ omborga qo'yish, ⬆️ ombordan olish, ✍️ miqdorni yozish",
                both("fi", "fo", "Qo'yish"))
    if sec == "l":
        text = "💳 <b>KREDIT</b>\n\n"
        if loan:
            text += (f"Olingan: {money(loan['amount'])}\nQolgan qarz: <b>{money(loan['due'])}</b>" + (f" (jarima {money(loan['fine'])})" if loan["fine"] else "")
                     + f"\n💴 Qo'lda: {money(p['yuan'])}\n")
            if loan["late"]:
                text += (f"\n🚨 <b>MUDDATI O'TGAN!</b> Har topgan pulingiz bankka o'tadi. Yangi mulk ham olinadi.\n⚖️ Keyingi jarima: {left(loan['until'] - ts)}dan keyin\n\n"
                         "Tezroq qutulish uchun ishlang: 🌃 ko'cha, 💼 ishlar, 📋 vazifalar.")
                return text, [[("📋 Vazifalar", "quests"), ("🌃 Ko'cha", "street")], [HOME, BACK]]
            n = await bank.lack(uid, loan["due"])
            text += (f"⏳ Muddat tugashiga: <b>{left(loan['until'] - ts)}</b>\n\n"
                     + (f"⚠️ Yana <b>{money(n)}</b> topishingiz kerak, bo'lmasa bank mulkingizni oladi.\n" if n else "✅ Pulingiz qarzga yetadi.\n")
                     + "Qisman ham to'lash mumkin.")
            return text, [picks("pay", "💴"), [("✍️ Yozish", "bk:pay:w"), HOME, BACK]]
        cap = bank.loan_limit(p)
        text += (f"Sizga <b>{money(cap)}</b> gacha beriladi (daraja oshsa ko'payadi, eng ko'pi {money(LOAN_MAX)}).\n" if cap else
                 f"🚫 Siz qarzni vaqtida qaytarmagansiz. Kredit {left(p['loan_ban'] - ts)}dan keyin ochiladi.\n" if p["loan_ban"] > ts else
                 f"🔒 Kredit {LOAN_LEVEL}-darajadan ochiladi. Vazifalarni bajarib obro' yig'ing.\n")
        text += ("\n" + "\n".join(f"• {d} kunga: +{r:.0%} foiz" for d, r in LOANS.items())
                 + "\n\n" + FORCE + "\n\nBir vaqtda bitta kredit olinadi. Qarz olingan pul 💴 Boylik reytingiga qo'shilmaydi.")
        rows = [[(f"💳 {d} kunga", f"bk:ln{d}:?") for d in LOANS]] if cap else []
        return text, rows + [[HOME, BACK]]
    if sec == "d":
        text = "📈 <b>OMONAT</b> — pul foizga qo'yiladi\n\n"
        if dep:
            ready = dep["until"] <= ts
            text += (f"Qo'yilgan: {money(dep['amount'])}\nOlasiz: <b>{money(dep['due'])}</b> (foyda {money(dep['due'] - dep['amount'])})\n"
                     + ("✅ Muddati tugadi — olishingiz mumkin!" if ready else f"⏳ {left(dep['until'] - ts)} qoldi\n\nErta olsangiz, foiz berilmaydi."))
            return text, [[("✅ Foizi bilan olish", "bk:dpx") if ready else ("↩️ Erta olish (foizsiz)", "bk:dpx?")], [HOME, BACK]]
        text += ("\n".join(f"• {d} kunga: +{r:.0%} foyda" for d, r in DEPOSITS.items())
                 + f"\n\n💴 Qo'lda: {money(p['yuan'])}\nMiqdor: {money(BANK_MIN)} dan {money(DEPOSIT_MAX)} gacha, bir vaqtda bitta omonat.\n"
                   "Omonatdagi pul reytingda ko'rinmaydi va talanmaydi.")
        return text, [[(f"📈 {d} kunga", f"bk:dp{d}:?") for d in DEPOSITS], [HOME, BACK]]
    text = (f"🏦 <b>BANK VA OMBOR</b>\n\n💴 Qo'lda: {money(p['yuan'])}   {food_str(p['food'])}\n"
            f"🔐 Safeda: <b>{money(p['safe'])}</b>\n📦 Omborda: <b>{food_str(p['stock'])}</b>\n"
            f"📈 Omonat: {money(dep['due']) + (' — tayyor ✅' if dep['until'] <= ts else ' — ' + left(dep['until'] - ts) + ' qoldi') if dep else '''yo'q'''}\n"
            f"💳 Qarz: {money(loan['due']) if loan else '''yo'q'''}")
    return text, grid([("🔐 Safe", "bk:s"), ("📦 Ombor", "bk:f"), ("💳 Kredit", "bk:l"), ("📈 Omonat", "bk:d"), BACK])


@router.callback_query(F.data.in_({"bank", "bk:s", "bk:f", "bk:l", "bk:d"}))
async def cb_bank(cb: CallbackQuery, state: FSMContext, player):
    await state.clear()
    await show(cb, *await view(player["user_id"], cb.data[3:] if cb.data != "bank" else ""))


@router.callback_query(F.data.in_({"bk:dpx", "bk:dpx?"}))
async def cb_deposit_out(cb: CallbackQuery, player):
    uid, dep = player["user_id"], await bank.get(player["user_id"], "dep")
    if dep and cb.data.endswith("?") and dep["until"] > game.now():
        await show(cb, f"↩️ Omonatni hozir olsangiz, faqat {money(dep['amount'])} qaytadi — "
                       f"{money(dep['due'] - dep['amount'])} foyda kuyadi. Olasizmi?", [[("✅ Ha, olaman", "bk:dpx"), ("❌ Yo'q", "bk:d")]])
        return
    n = await bank.close_deposit(uid)
    await alert(cb, f"💴 {money(n)} qo'lingizga qaytdi." if n else "Omonat yo'q.")
    await show(cb, *await view(uid, "d"))


async def execute(uid, op, n) -> str:
    """Amalni bajaradi; natija matni ❗ bilan boshlansa — bajarilmadi."""
    top = await limit(uid, op)
    kind, cur = op[:2], food_str if op[0] == "f" else money
    low = BANK_MIN if kind in ("ln", "dp") else 1
    if top < low:
        return {"ln": "❗ Hozir kredit olib bo'lmaydi.", "dp": f"❗ Omonat uchun qo'lda kamida {money(BANK_MIN)} kerak."}.get(kind, "❗ Buning uchun pul yoki oziq yo'q.")
    if not low <= n <= top:
        return f"❗ {cur(low)} dan {cur(top)} gacha bo'lsin."
    if op in bank.MOVES:
        ok = await bank.move(uid, op, n)
        done = {"si": f"🔐 {cur(n)} safega solindi.", "so": f"💴 {cur(n)} safedan olindi.",
                "fi": f"📦 {cur(n)} omborga qo'yildi.", "fo": f"🍙 {cur(n)} ombordan olindi."}[op]
    elif op == "pay":
        rest = await bank.pay_loan(uid, n)
        ok, done = rest is not None, f"💳 {money(n)} to'landi. " + (f"Qolgan qarz: {money(rest)}" if rest else "Qarz yopildi! ✅")
    elif kind == "ln":
        days = int(op[2])
        ok, done = await bank.take_loan(uid, days, n), f"💳 {money(n)} kredit berildi. {days} kunda {money(n + int(n * LOANS[days]))} qaytarasiz."
    else:
        days = int(op[2])
        ok, done = await bank.open_deposit(uid, days, n), f"📈 {money(n)} omonatga qo'yildi. {days} kundan keyin {money(n + int(n * DEPOSITS[days]))} olasiz."
    return done if ok else "❗ Amal bajarilmadi. Qaytadan urinib ko'ring."


@router.callback_query(F.data.regexp(rf"^bk:{OP}:(25|50|100|w|\?)$"))
async def cb_amount(cb: CallbackQuery, state: FSMContext, player):
    uid = player["user_id"]
    _, op, how = cb.data.split(":")
    kind = op[:2] if op != "pay" else op
    top, sec = await limit(uid, op), SECTION[kind]
    if how == "?":          # kredit yoki omonat: miqdorni tanlash
        if top < BANK_MIN:
            await alert(cb, await execute(uid, op, 0))
            return
        days = int(op[2])
        rate = (LOANS if kind == "ln" else DEPOSITS)[days]
        await show(cb, f"{ASK[kind]}\n\n⏳ {days} kunga, +{rate:.0%}\nEng ko'pi: <b>{money(top)}</b> → "
                       f"{'qaytarasiz' if kind == 'ln' else 'olasiz'}: {money(top + int(top * rate))}",
                   [picks(op, "💴"), [("✍️ Yozish", f"bk:{op}:w"), ("⬅️ Orqaga", f"bk:{sec}"), BACK]])
        return
    if how == "w":
        await state.set_state(Player.bank)
        await state.update_data(op=op)
        await show(cb, f"{ASK[kind]}\n\nSonini yozing (ko'pi bilan {(food_str if op[0] == 'f' else money)(top)}):", [[("❌ Bekor qilish", f"bk:{sec}")]])
        return
    n = top * int(how) // 100
    if kind == "ln" and top >= BANK_MIN:
        await show(cb, *await contract(uid, int(op[2]), max(n, BANK_MIN)))
        return
    await alert(cb, await execute(uid, op, max(n, min(top, BANK_MIN if kind in ("ln", "dp") else 1))))
    await show(cb, *await view(uid, sec))


@router.callback_query(F.data.regexp(r"^bk:lok[137]:\d{1,6}$"))
async def cb_loan_ok(cb: CallbackQuery, player):
    uid, (_, op, n) = player["user_id"], cb.data.split(":")
    await alert(cb, await execute(uid, "ln" + op[3], int(n)))
    await show(cb, *await view(uid, "l"))


@router.message(Player.bank, F.text, ~F.text.startswith("/"))
async def msg_amount(msg: Message, state: FSMContext, player):
    op, s = (await state.get_data()).get("op", ""), re.sub(r"[\s.,'¥]", "", msg.text)
    if not re.fullmatch(OP, op):
        await state.clear()
        return
    sec = SECTION[op if op == "pay" else op[:2]]
    if op[:2] == "ln" and re.fullmatch(r"[0-9]{1,9}", s) and BANK_MIN <= int(s) <= await limit(player["user_id"], op):
        await state.clear()
        text, rows = await contract(player["user_id"], int(op[2]), int(s))
        await msg.answer(text, reply_markup=kb(rows))
        return
    res = await execute(player["user_id"], op, int(s)) if re.fullmatch(r"[0-9]{1,9}", s) else "❗ Faqat son yozing. Masalan: 500"
    if res.startswith("❗"):
        await msg.answer(res, reply_markup=kb([[("❌ Bekor qilish", f"bk:{sec}")]]))
        return
    await state.clear()
    text, rows = await view(player["user_id"], sec)
    await msg.answer(f"{res}\n\n{text}", reply_markup=kb(rows))
