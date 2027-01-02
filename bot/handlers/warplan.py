"""🗓 Urush jadvali sahifasi (admin): qaysi kuni, soat nechada, qancha vaqt."""
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import game, kisaki, staff, warplan
from ..acts import log
from ..config import ADMIN_IDS
from ..progress import TZ, local
from ..ui import alert, grid, show

router = Router()
DURS = (30, 60, 90, 120, 180, 240, 300, 360, 720)
SHORT = {30: "30 daq", 90: "1,5 soat"}
HOME = ("🗓 Jadval", "adm_sched")
hm = lambda m: f"{m // 60:02d}:{m % 60:02d}"


def span(m, d) -> str:
    return f"{hm(m)} – {hm((m + d) % 1440)} ({warplan.dur(d)})"


async def view() -> tuple:
    plan = await warplan.load()
    nxt = await warplan.next_line()
    lines = ["🗓 <b>Urush jadvali</b> (Toshkent vaqti)\n"]
    for i, name in enumerate(warplan.DAYS):
        w = plan["w"].get(str(i))
        lines.append(f"{'⚔️' if w else '▫️'} {name}: " + (f"<b>{span(*w)}</b>" if w else "urush yo'q"))
    if a := plan.get("alt"):
        lines.append(f"\n🔁 <b>Kunora: {span(a[1], a[2])}</b>\nKeyingilari: " + ", ".join(f"{local(x):%d.%m}" for x in warplan.alt_on(plan)))
    once = sorted(x for x in plan["once"] if x[0] > game.now())
    if once:
        lines += ["\n📌 <b>Bir martalik</b>"] + [f"• {local(s):%d.%m}, {warplan.DAYS[local(s).weekday()].lower()}: <b>{span(local(s).hour * 60 + local(s).minute, d)}</b>" for s, d in once]
    lines.append(f"\n⏭ Keyingisi: <b>{nxt}</b>" if nxt else "\nJadval bo'sh: urushni qo'lda ochasiz.")
    lines.append("\nVaqti kelganda urush o'zi ochiladi, tugaganda o'zi yopiladi. Kunni tanlang:")
    rows = grid([(("✅ " if str(i) in plan["w"] else "") + n, f"adm_sched:d:{i}") for i, n in enumerate(warplan.DAYS)])
    rows += grid([(f"❌ {local(s):%d.%m %H:%M}", f"adm_sched:x:{s}") for s, _ in once])
    return "\n".join(lines), rows + [[("🔁 Kunora: o'chirish" if a else "🔁 Kunora 20:00–22:00", "adm_sched:alt")], [("📌 Bir martalik", "adm_sched:o")] + ([("🗑 Tozalash", "adm_sched:clr")] if plan["w"] or once or a else []), [("🛠 Admin panel", "adm")]]


async def editor(kind, key, m, d, boss=True) -> tuple:
    """kind: d — hafta kuni (key 0–6), o — sana (key YYYYMMDD). boss — bosh admin: Kisaki rejasi haqida faqat unga aytiladi."""
    go = lambda k, mm, dd, act="e": f"adm_sched:{act}:{kind}:{k}:{mm % 1440}:{dd}"
    if kind == "d":
        title, rows = f"har {warplan.DAYS[int(key)].lower()}", []
    else:
        day = datetime.strptime(key, "%Y%m%d")
        title = f"{day:%d.%m.%Y}, {warplan.DAYS[day.weekday()].lower()} (faqat bir marta)"
        rows = [[("◀️ Kun", go(f"{day - timedelta(days=1):%Y%m%d}", m, d)), (f"{day:%d.%m}", "noop"), ("Kun ▶️", go(f"{day + timedelta(days=1):%Y%m%d}", m, d))]]
    text = (f"🗓 <b>Urush: {title}</b>\n\n⏰ <b>{span(m, d)}</b>\n\nVaqtni va davomiyligini tanlab, «Saqlash»ni bosing. Saqlanmaguncha hech narsa o'zgarmaydi.")
    s = await kisaki.state()
    if boss and d < 60 and s and s["stage"] in ("offer", "ready"):
        text += "\n\n🐍 Kisaki rejasi ketyapti: unga kamida 1 soatlik urush kerak."
    rows += [[("−1 soat", go(key, m - 60, d)), (f"⏰ {hm(m)}", "noop"), ("+1 soat", go(key, m + 60, d))],
             [("−10 daq", go(key, m - 10, d)), ("+10 daq", go(key, m + 10, d))]]
    opts = [((("✅ " if x == d else "") + SHORT.get(x, f"{x // 60} soat")), go(key, m, x)) for x in DURS]
    rows += [opts[i:i + 3] for i in range(0, len(opts), 3)]
    rows.append([("💾 Saqlash", go(key, m, d, "s"))] + ([("📋 Har kunga", go(key, m, d, "all"))] if kind == "d" else []))
    if kind == "d" and key in (await warplan.load())["w"]:
        rows.append([("🚫 Bu kuni urush bo'lmasin", f"adm_sched:off:{key}")])
    return text, rows + [[HOME, ("🛠 Admin panel", "adm")]]


def parse(p):
    """Tugmadagi [tur, kun, daqiqa, davomiylik] to'g'rimi."""
    if len(p) != 4 or not (p[1].isdigit() and p[2].isdigit() and p[3].isdigit()) or int(p[2]) >= 1440 or int(p[3]) not in DURS:
        return None
    if p[0] == "d":
        ok = len(p[1]) == 1 and int(p[1]) < 7
    else:
        try:
            ok = p[0] == "o" and len(p[1]) == 8 and bool(datetime.strptime(p[1], "%Y%m%d"))
        except ValueError:
            ok = False
    return (p[0], p[1], int(p[2]), int(p[3])) if ok else None


@router.callback_query(staff.Can("war"), (F.data == "adm_sched") | F.data.startswith("adm_sched:"))
async def cb_plan(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    act, *p = (cb.data.split(":") + [""])[1:]
    p = [x for x in p if x]
    plan, note, boss = await warplan.load(), "", cb.from_user.id in ADMIN_IDS
    if act == "d" and p and p[0] in "0123456":
        await show(cb, *await editor("d", p[0], *plan["w"].get(p[0], (20 * 60, 120)), boss))
        return
    if act == "o":
        day = local() + timedelta(days=0 if local().hour < 20 else 1)
        await show(cb, *await editor("o", f"{day:%Y%m%d}", 20 * 60, 120, boss))
        return
    if act in ("e", "s", "all") and (e := parse(p)):
        kind, key, m, d = e
        if act == "e":
            await show(cb, *await editor(*e, boss))
            return
        if kind == "o":
            at = int(datetime.strptime(key, "%Y%m%d").replace(tzinfo=TZ).timestamp()) + m * 60
            if at <= game.now() or at > game.now() + warplan.ONCE_DAYS * 86400:
                await alert(cb, "Bu vaqt o'tib ketgan." if at <= game.now() else f"Ko'pi bilan {warplan.ONCE_DAYS} kun oldinga rejalashtirsa bo'ladi.")
                return
            once = [x for x in plan["once"] if x[0] != at]
            if len(once) >= warplan.ONCE_MAX:
                await alert(cb, f"Bir martalik urush {warplan.ONCE_MAX} tadan oshmaydi. Avval bittasini o'chiring.")
                return
            plan["once"] = once + [[at, d]]
            note = f"✅ {warplan.when(at)} da {warplan.dur(d)} urush bo'ladi."
        else:
            for k in ([str(i) for i in range(7)] if act == "all" else [key]):
                plan["w"][k] = [m, d]
            note = f"✅ Har {'kuni' if act == 'all' else warplan.DAYS[int(key)].lower()} {hm(m)} da {warplan.dur(d)} urush bo'ladi."
    elif act == "off" and p and plan["w"].pop(p[0], None):
        note = f"🚫 {warplan.DAYS[int(p[0])]}: urush olib tashlandi."
    elif act == "x" and p and p[0].isdigit() and [x for x in plan["once"] if x[0] == int(p[0])]:
        plan["once"] = [x for x in plan["once"] if x[0] != int(p[0])]
        note = "🚫 Bir martalik urush olib tashlandi."
    elif act == "alt" and plan.get("alt"):
        plan["alt"], note = None, "🚫 Kunora jadval o'chirildi."
    elif act == "alt":
        first = await warplan.first_alt()
        plan |= {"w": {}, "alt": [f"{first:%Y-%m-%d}", 20 * 60, 120]}
        note = f"✅ Urush kunora 20:00 – 22:00, birinchisi {first:%d.%m} (voqea va bosqin kunlariga to'g'ri kelmaydi). Haftalik kunlar olib tashlandi."
    elif act == "clr":
        await show(cb, "🗑 <b>Jadval tozalansinmi?</b>\n\nHamma kunlik, kunora va bir martalik urushlar o'chadi. Hozir ketayotgan urush to'xtamaydi.",
                   [[("✅ Ha, tozalansin", "adm_sched:wipe"), ("❌ Yo'q", "adm_sched")]])
        return
    elif act == "wipe":
        plan, note = {"w": {}, "once": [], "alt": None}, "🗑 Jadval tozalandi."
    if note:
        await warplan.save(plan)
        await log(cb.from_user.id, "Urush jadvali: " + note.split(" ", 1)[1], "sched", "", note.split(" ", 1)[1])
        if act != "off" and await warplan.skip_now(plan) and not await game.war_enabled():
            note += "\n\nBugungi vaqti boshlanib bo'lgan, shuning uchun keyingi safardan ishlaydi. Bugun kerak bo'lsa, urushni qo'lda oching."
        await alert(cb, note)
    await show(cb, *await view())
