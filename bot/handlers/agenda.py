"""📅 Reja sahifasi (faqat bosh admin): promokod va quizni kuni, soati, miqdori bilan oldindan belgilash."""
import re
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import agenda, db, game, quiz
from ..acts import log
from ..config import ADMIN_IDS
from ..data import QUIZ_MAX, QUIZ_PLACES, QUIZ_PRIZE_MAX
from ..progress import local
from ..ui import Admin, alert, cut, grid, kb, show

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))
ADM, HOME = ("🛠 Admin panel", "adm"), ("📅 Reja", "adm_pl")
WEEK = ("du", "se", "ch", "pa", "ju", "sh", "ya")
SUMS = {"y": ("yuan", "💴", (0, 200, 500, 1000)), "f": ("food", "🍙", (0, 200, 300, 500)), "m": ("men", "👥", (20, 50, 100, 300))}
ASKS, PART = (5, 10, 20, 30), (50, 100, 200, 300)
_draft: dict[int, dict] = {}        # admin -> tuzayotgan rejasi (saqlanguncha)


def new(kind, uid) -> dict:
    """Ertaga 18:00 (urush va voqealardan oldin) — boshlang'ich tanlov."""
    at = local().replace(hour=18, minute=0, second=0, microsecond=0) + timedelta(days=1)
    x = {"id": 0, "kind": kind, "at": int(at.timestamp()), "every": 0, "by": uid}
    return x | ({"code": "", "yuan": 500, "food": 300, "men": 50} if kind == "promo" else {"n": 10, "prizes": None})


def when(ts) -> str:
    return f"{local(ts):%d.%m} {WEEK[local(ts).weekday()]} {local(ts):%H:%M}"


async def view() -> tuple:
    rows, usual = await agenda.load(), await quiz.prizes()
    lines = [f"🔹 <b>{when(x['at'])}</b> — {agenda.label(x)}\n      {agenda.prize(x, usual)}, {agenda.EVERY[x['every']]}" for x in rows]
    return ("📅 <b>Promokod va quiz rejasi</b> (Toshkent vaqti)\n\n" + ("\n".join(lines) or "Reja bo'sh.")
            + "\n\nVaqti kelganda promokod kanalda, quiz guruhda o'zi chiqadi. O'zgartirish uchun rejani bosing.",
            grid([(cut(f"{'🎟' if x['kind'] == 'promo' else '🧠'} {when(x['at'])}"), f"adm_pl:e:{x['id']}") for x in rows], 2)
            + [[("➕ Promokod", "adm_pl:n:promo"), ("➕ Quiz", "adm_pl:n:quiz")], [ADM]])


async def editor(uid) -> tuple:
    x = _draft[uid]
    on = lambda yes, t: f"✅ {t}" if yes else t
    warn = await agenda.busy(x["at"])
    text = f"📅 <b>{'Promokod' if x['kind'] == 'promo' else 'Quiz'} rejasi</b>\n\n⏰ <b>{when(x['at'])}</b>, {agenda.EVERY[x['every']]}" + (f"\n{warn}" if warn else "") + "\n"
    rows = [[("◀️ Kun", "adm_pl:t:-1440"), (f"{local(x['at']):%d.%m}", "noop"), ("Kun ▶️", "adm_pl:t:1440")],
            [("−1 soat", "adm_pl:t:-60"), (f"⏰ {local(x['at']):%H:%M}", "noop"), ("+1 soat", "adm_pl:t:60")], [("−10 daq", "adm_pl:t:-10"), ("+10 daq", "adm_pl:t:10")],
            *grid([(on(x["every"] == k, t.capitalize()), f"adm_pl:r:{k}") for k, t in agenda.EVERY.items()], 2)]
    if x["kind"] == "promo":
        text += (f"\n🔤 Kod: <b>{x['code'] or 'tasodifiy, har safar yangi'}</b>" + ("\nTakrorlansa, oxiriga kuni qo'shiladi: " + f"<code>{x['code']}-{local(x['at']):%d%m}</code>" if x["code"] and x["every"] else "")
                 + f"\n💴 {game.money(x['yuan'])}\n🍙 {game.food_str(x['food'])}\n👥 Birinchi <b>{x['men']}</b> kishiga\n💰 Har safar jami: {game.money(x['yuan'] * x['men'])} va {game.num(x['food'] * x['men'])} 🍙\n\n"
                 "✍️ Yozsangiz ham bo'ladi:\n• kod nomi: <code>YANVAR</code>\n• hammasi: <code>YANVAR 500 300 50</code> (yuan, oziq, kishi)\n• vaqti: <code>05.01 21:30</code>")
        rows += [[(on(x[key] == n, f"{icon} {n}"), f"adm_pl:v:{k}:{n}") for n in steps] for k, (key, icon, steps) in SUMS.items()]
        if x["code"]:
            rows.append([("🎲 Tasodifiy kod", "adm_pl:v:c:0")])
    else:
        usual = await quiz.prizes()
        p = x["prizes"] or usual
        text += (f"\n❓ Savollar: <b>{x['n']}</b>\n🎁 <b>Mukofot</b>" + (" (odatdagi)" if not x["prizes"] else "") + f"\n{quiz.prizes_text(p)}\n💰 Har safar jami ko'pi bilan: {game.money(sum(p))}\n\n"
                 "✍️ Yozsangiz ham bo'ladi:\n• savol soni: <code>15</code>\n• mukofot: <code>500 300 200 50 10</code> (1-, 2-, 3-o'rin, keyingilarga, nechanchi o'ringacha)\n• vaqti: <code>05.01 21:30</code>")
        rows += [[(on(x["n"] == n, f"{n}"), f"adm_pl:v:q:{n}") for n in ASKS], *grid([(on((x["prizes"] or usual) == part(usual, k), f"🎁 {k}%"), f"adm_pl:v:p:{k}") for k in PART], 2)]
    return text, rows + [[("💾 Saqlash", "adm_pl:ok")] + ([("🗑 O'chirish", f"adm_pl:x:{x['id']}")] if x["id"] else []), [HOME, ADM]]


def part(usual, pct) -> list:
    return [min(QUIZ_PRIZE_MAX, round(v * pct / 100)) for v in usual]


async def wrong(x) -> str:
    if x["at"] <= game.now():
        return "Bu vaqt o'tib ketgan. Kelajakdagi vaqtni tanlang."
    if x["kind"] == "promo" and x["code"] and not x["every"] and await db.val("SELECT 1 FROM promo WHERE code=?", x["code"]):
        return "Bu kod allaqachon ochilgan. Boshqa nom yozing."
    return "Mukofot ham, kishilar soni ham 0 dan katta bo'lsin." if x["kind"] == "promo" and not (x["men"] and x["yuan"] + x["food"]) else ""


@router.callback_query(F.data == "adm_pl")
async def cb_home(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    _draft.pop(cb.from_user.id, None)
    await show(cb, *await view())


@router.callback_query(F.data.regexp(r"^adm_pl:(n:(promo|quiz)|[ex]:\d{1,6}|t:-?\d{1,4}|r:[0127]|v:[yfmcqp]:\d{1,4}|ok)$"))
async def cb_edit(cb: CallbackQuery, state: FSMContext):
    me, (_, act, *p) = cb.from_user.id, cb.data.split(":")
    if act == "x":
        if x := await agenda.drop(int(p[0])):
            await log(me, f"Reja o'chirildi: {agenda.label(x)}, {when(x['at'])}")
            await alert(cb, "🗑 Rejadan olib tashlandi.")
        await cb_home(cb, state)
        return
    if act == "n":
        if len(await agenda.load()) >= agenda.MANY:
            await alert(cb, f"Ko'pi bilan {agenda.MANY} ta reja bo'ladi. Avval keraksizini o'chiring.")
            return
        _draft[me] = new(p[0], me)
    elif act == "e":
        x = next((x for x in await agenda.load() if x["id"] == int(p[0])), None)
        if not x:
            await alert(cb, "Bu reja bajarilib bo'lgan yoki o'chirilgan.")
            await cb_home(cb, state)
            return
        _draft[me] = x
    x = _draft.get(me)
    if not x or act == "v" and (p[0] in "yfmc") != (x["kind"] == "promo"):
        await cb_home(cb, state)
        return
    if act == "t":
        at = int((local(x["at"]) + timedelta(minutes=int(p[0]))).timestamp())
        if at <= game.now():
            await alert(cb, "Bu vaqt o'tib ketgan.")
        elif at > game.now() + 90 * 86400:
            await alert(cb, "Ko'pi bilan 90 kun oldindan.")
        else:
            x["at"] = at
    elif act == "r":
        x["every"] = int(p[0])
    elif act == "v" and p[0] == "c":
        x["code"] = ""
    elif act == "v" and p[0] in SUMS:
        x[SUMS[p[0]][0]] = int(p[1])
    elif act == "v" and p[0] == "q":
        x["n"] = max(1, min(QUIZ_MAX, int(p[1])))
    elif act == "v":
        x["prizes"] = None if p[1] == "100" else part(await quiz.prizes(), min(1000, int(p[1])))
    elif act == "ok":
        if why := await wrong(x):
            await alert(cb, f"❗ {why}")
        else:
            await agenda.put(x | {"by": me})
            await log(me, f"Reja: {agenda.label(x)}, {when(x['at'])}, {agenda.EVERY[x['every']]}")
            await alert(cb, f"✅ Saqlandi: {when(x['at'])}")
            await cb_home(cb, state)
            return
    await state.set_state(Admin.agenda)
    await show(cb, *await editor(me))


def typed(x, text) -> str:
    """Yozilgan matnni rejaga qo'yadi. Xato bo'lsa — sababi."""
    if m := re.fullmatch(r"(\d{1,2})\.(\d{1,2})\s+(\d{1,2})[:.](\d{2})", text):
        d, mo, h, mi = map(int, m.groups())
        for year in (local().year, local().year + 1):
            try:
                at = int(datetime(year, mo, d, h, mi, tzinfo=local().tzinfo).timestamp())
            except ValueError:
                return "Bunday sana yoki vaqt yo'q."
            if game.now() < at <= game.now() + 90 * 86400:
                x["at"] = at
                return ""
        return "Vaqt o'tib ketgan yoki 90 kundan uzoq."
    if x["kind"] == "promo":
        m = re.fullmatch(r"([A-Za-z0-9_-]{3,20})(?:\s+([0-9]{1,6})\s+([0-9]{1,6})\s+([0-9]{1,5}))?", text)
        if not m:
            return "Format: kod nomi yoki <code>KOD yuan oziq kishi</code>. Kod 3–20 belgi: lotin harfi, raqam, - yoki _"
        x["code"] = m[1].upper()
        if m[2]:
            x.update(yuan=int(m[2]), food=int(m[3]), men=int(m[4]))
        return ""
    v = text.split()
    if len(v) == 1 and v[0].isdecimal() and 1 <= int(v[0]) <= QUIZ_MAX:
        x["n"] = int(v[0])
        return ""
    if len(v) == 5 and all(s.isdecimal() and int(s) <= QUIZ_PRIZE_MAX for s in v) and QUIZ_PLACES[0] <= int(v[4]) <= QUIZ_PLACES[1]:
        *p, last = map(int, v)
        x["prizes"] = p[:3] + [p[3]] * (last - 3)
        return ""
    return f"Savol soni (1–{QUIZ_MAX}) yoki 5 ta son yozing: <code>500 300 200 50 10</code>"


@router.message(Admin.agenda, F.text, ~F.text.startswith("/"))
async def msg_edit(msg: Message, state: FSMContext):
    me = msg.from_user.id
    if me not in _draft:            # bot qayta yongan
        await state.clear()
        text, rows = await view()
    else:
        why = typed(_draft[me], msg.text.strip())
        text, rows = await editor(me)
        text = (f"❗ {why}\n\n" if why else "") + text
    await msg.answer(text, reply_markup=kb(rows))
