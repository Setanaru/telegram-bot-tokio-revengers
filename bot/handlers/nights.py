"""🎬 Mavsum kechalari: guruhdagi va botdagi tanlov tugmalari, admin taqvimi."""
from datetime import date, timedelta

from aiogram import F, Router
from aiogram.types import CallbackQuery

from .. import db, game, nights, staff, trouble, twist, warplan
from ..acts import log
from ..data import *  # noqa: F401,F403
from ..invasion import next_zm
from ..progress import local
from ..ui import BACK, alert, grid, show
from .invade import coming, pact_line

router = Router()


@router.callback_query(F.data.regexp(r"^nv:\d{1,12}:\d:\d{1,2}$"))
async def cb_vote(cb: CallbackQuery):
    night, act, opt = map(int, cb.data.split(":")[1:])
    await alert(cb, await nights.vote(cb.from_user.id, night, act, opt))
    if cb.message and cb.message.chat.type == "private":
        text, rows = await nights.page(cb.from_user.id)
        await show(cb, text, rows + [[BACK]])


@router.callback_query(F.data == "nt")
async def cb_page(cb: CallbackQuery):
    text, rows = await nights.page(cb.from_user.id)
    await show(cb, text, rows + [[BACK]])


ADM, HOME = ("🛠 Admin panel", "adm"), ("🎬 Taqvim", "adm_ssn")
WEEK = ("du", "se", "ch", "pa", "ju", "sh", "ya")
onoff = lambda x: "✅ yoniq" if x else "⏸ o'chiq"
dm = lambda d: f"{d[8:]}.{d[5:7]}"


async def view() -> tuple:
    s, off, soon = await nights.now_on(), await nights.off(), await nights.coming()
    war = await warplan.next_line()
    lines = ["🎬 <b>Mavsum taqvimi</b>\n", "Urush kunora, orasidagi kechalarda voqea. Hammasi o'zi boshlanadi, kunduzi soat 12 da guruhga sirli xabar chiqadi.\n"]
    if s:
        lines.append(f"🟢 Hozir: <b>{nights.title(s['key'])}</b>, {s['act'] + 1}-bosqich\n")
    lines += [f"{'⏸' if d in off else '🔹'} {local(at):%d.%m} {WEEK[local(at).weekday()]} {local(at):%H:%M} — {nights.title(k)}" for d, k, at in soon] or ["Taqvim bo'sh."]
    lines += [f"\n⚔️ Keyingi urush: <b>{war or '—'}</b>", f"🌩 Kulfatlar: {onoff(await trouble.enabled())}, urushsiz kunlarda soat 12:30 da", f"⚡️ Urush burilishlari: {onoff(await twist.enabled())}",
              "\nKechani bosing: vaqti, turi, hozir boshlash yoki bekor qilish. «✨ Avto to'ldirish» bo'sh kunlarga o'zi voqea qo'yadi."]
    rows = grid([(("⏸ " if d in off else "") + f"{local(at):%d.%m} {nights.title(k)}", f"adm_ssn:d:{d}") for d, k, at in soon])
    if s:
        rows.insert(0, [("⏹ Ketayotganini to'xtatish", "adm_ssn:stop")])
    return "\n".join(lines), rows + [[("➕ Kun qo'shish", "adm_ssn:a:0"), ("✨ Avto to'ldirish", "adm_ssn:auto")], [("🌩 Kulfatlar", "adm_tb"), ("⚡️ Burilishlar", "adm_tw")], [("🗓 Urush jadvali", "adm_sched"), ADM]]


async def free_days(n) -> tuple:
    """Yangi kecha qo'yish uchun kunlar: 12 tadan."""
    plan, war, today = nights.plan(), await warplan.load(), local().date()
    days = [today + timedelta(days=n * 12 + i) for i in range(12)]
    btn = [(f"{d:%d.%m} {WEEK[d.weekday()]}" + (" ⚔️" if warplan.on_day(war, d) else " 🎬" if d.isoformat() in plan else ""), f"adm_ssn:d:{d}") for d in days]
    return ("➕ <b>Qaysi kunga kecha qo'yamiz?</b>\n\n⚔️ — o'sha kuni urush bor\n🎬 — kecha allaqachon bor, bossangiz o'zgartirasiz", [btn[i:i + 3] for i in range(0, 12, 3)]
            + [([("◀️", f"adm_ssn:a:{n - 1}")] if n else []) + ([("▶️", f"adm_ssn:a:{n + 1}")] if n < 4 else []), [HOME, ADM]])


def kinds(d, now="") -> tuple:
    """Kecha turini tanlash."""
    keys = [*nights.NIGHTS, *nights.OTHER]
    return (f"🎬 <b>{dm(d)}</b> kechasi qaysi voqea bo'lsin?\n\n" + "\n".join(f"{nights.title(k)}" + (" — hikoyali kecha, hech kim hech narsa yo'qotmaydi" if k in nights.NIGHTS else " — personajlar turniri" if k == "cup" else
                                                                            " — uchlik ko'chada, personajlar yaralanadi" if k == "stroll" else " — haqiqiy bosqin") for k in keys),
            grid([(("• " if k == now else "") + nights.title(k), f"adm_ssn:k:{d}:{k}") for k in keys], 2) + [[HOME, ADM]])


async def one(d) -> tuple:
    key, hm = nights.plan()[d]
    off, ts = d in await nights.off(), nights.opening(d)
    warn = f"\n\n⚠️ Bu haqiqiy bosqin: odamlar halok bo'lishi mumkin. E'londan {nights.road(d)} soat keyin chegarada bo'ladi.\n{await coming()}\n{pact_line(await next_zm())}\n🛠 Tarkibi, kuchi, sharti va zararini «🚨 Bosqin» → «🛠 Bosqinni sozlash» sahifasida o'zingiz tanlaysiz." if key == "inv" else \
        f"\n\n🤕 Mushtlashgan personajlar {STROLL_REST_H} soat dam oladi." if key == "stroll" else "\n\n🕊 Hech kim hech narsa yo'qotmaydi."
    if warplan.on_day(await warplan.load(), local(ts).date()):
        warn += "\n\n⚔️ Diqqat: shu kuni urush ham bor."
    at = lambda m: f"adm_ssn:h:{d}:{local(ts + m * 60):%H%M}"
    return (f"<b>{nights.title(key)}</b>\n🗓 {dm(d)} ({warplan.DAYS[local(ts).weekday()].lower()}), {hm}" + (" — ⏸ bekor qilingan" if off else "") + f"\n\n<i>{nights.tease(key)}</i>{warn}",
            [[("▶️ Hozir boshlash", f"adm_ssn:g:{d}"), ("✅ Qaytarish" if off else "⏸ Bekor qilish", f"adm_ssn:s:{d}")], [("−1 soat", at(-60)), (f"⏰ {hm}", "noop"), ("+1 soat", at(60))],
             [("−10 daq", at(-10)), ("+10 daq", at(10))], [("🔁 Boshqa voqea", f"adm_ssn:c:{d}"), ("🗑 Taqvimdan olish", f"adm_ssn:x:{d}")], [HOME, ADM]])


@router.callback_query(staff.Can("night"), F.data.regexp(r"^adm_ssn(:(stop|auto|a:[0-4]|[dsgcx]:\d{4}-\d\d-\d\d|k:\d{4}-\d\d-\d\d:\w{2,10}|h:\d{4}-\d\d-\d\d:\d{4}))?$"))
async def cb_season(cb: CallbackQuery):
    """d — kunni ko'rish, c — turini tanlash, k — turini qo'yish, h — vaqti, x — taqvimdan olish, s — bekor qilish/qaytarish, g — hozir boshlash, auto — bo'sh kunlarni to'ldirish."""
    _, act, d, arg = (cb.data.split(":") + ["", "", ""])[:4]
    me, plan = cb.from_user.id, nights.plan()
    try:
        late = bool(act in ("d", "c", "k", "h") and date.fromisoformat(d) < local().date())
    except ValueError:
        return
    if late:
        await alert(cb, "Bu kun o'tib ketgan.")
    elif act == "stop":
        if s := await nights.now_on():
            await nights.save(s | {"on": 0})
            await log(me, f"Kecha to'xtatildi: {nights.title(s['key'])}")
            await alert(cb, "⏹ To'xtatildi. Mukofot berilmaydi.")
    elif act == "auto":
        n = await nights.fill()
        if n:
            await log(me, f"Mavsum taqvimi to'ldirildi: {n} kun", "night", "", f"taqvim +{n}")
        await alert(cb, f"✨ {n} ta bo'sh kunga voqea qo'yildi. Har birini bosib o'zgartirsa bo'ladi." if n else "Bo'sh kun yo'q: hammasi band.")
    elif act == "a":
        await show(cb, *await free_days(int(d)))
        return
    elif act == "c" or act == "d" and d not in plan:
        await show(cb, *kinds(d, plan.get(d, ("",))[0]))
        return
    elif act == "k" and (arg in nights.NIGHTS or arg in nights.OTHER):
        await nights.put({d: (arg, plan[d][1] if d in plan and (arg == "inv") == (plan[d][0] == "inv") else NIGHT_INV_AT if arg == "inv" else NIGHT_AT)})
        await log(me, f"Taqvim: {dm(d)} — {nights.title(arg)}", "night", "", f"{dm(d)} {nights.title(arg)}")
        await show(cb, *await one(d))
        return
    elif d in plan:
        key = plan[d][0]
        if act == "h" and int(arg[:2]) < 24 and int(arg[2:]) < 60:
            await nights.put({d: (key, f"{arg[:2]}:{arg[2:]}")})
        elif act == "x":
            await nights.put({d: None})
            await log(me, f"Taqvimdan olindi: {dm(d)} {nights.title(key)}", "night", "", f"{dm(d)} olindi")
            await alert(cb, "🗑 Taqvimdan olindi.")
        elif act == "s":
            off = await nights.switch(d)
            await log(me, f"Kecha {'bekor qilindi' if off else 'qaytarildi'}: {dm(d)} {nights.title(key)}", "night", "", f"{dm(d)} {'bekor' if off else 'qaytdi'}")
            await alert(cb, "⏸ Bu kecha bo'lmaydi." if off else "✅ Bu kecha yana taqvimda.")
        elif act == "g":
            why = await nights.begin(cb.bot, key, d)
            if not why:
                await nights.passed(d)
                s = await nights.now_on()
                await log(me, f"Kecha qo'lda boshlandi: {nights.title(key)}", "night", s["id"] if s else "", nights.title(key))
            await alert(cb, why or "▶️ Boshlandi, guruhga xabar ketdi.")
        if act in ("d", "s", "h"):
            await show(cb, *await one(d))
            return
    await show(cb, *await view())


# ------------------------------------------------------------------ urush burilishlari
@router.callback_query(staff.Can("night"), F.data.regexp(r"^adm_tw(:(sw|fog|rain|plus|mark))?$"))
async def cb_twist(cb: CallbackQuery):
    act, me = cb.data[7:], cb.from_user.id
    name = lambda k: twist.TEXT[k][0].capitalize()
    if act == "sw":
        on = await twist.enabled()
        await db.set_setting("twist_off", "1" if on else "0")
        await log(me, f"Urush burilishlari {'o‘chirildi' if on else 'yoqildi'}", "night", "", "burilishlar " + ("⏸" if on else "✅"))
    elif act:
        why = await twist.by_hand(cb.bot, act)
        if not why:
            await log(me, f"Burilish qo'lda chiqarildi: {name(act)}", "night", "", name(act))
        await alert(cb, why or "⚡️ Chiqdi, hammaga xabar ketdi.")
    on, now = await twist.enabled(), twist.line()
    await show(cb, f"⚡️ <b>Urush burilishlari</b> — {onoff(on)}\n\nHar urushda ikkitasi o'zi chiqadi, hammaga bir xil ta'sir qiladi:\n\n"
                   f"🌫 Tuman — {TWIST_MIN} daqiqa josus yuborib bo'lmaydi\n🌧 Jala — mototsikllar zarbaga qo'shmaydi\n🔥 Alanga — birdaniga {ATTACKS_MAX + 1} ta hujum\n🎯 Nishon — bitta ko'cha: urush oxirida kimda qolsa, {game.money(TWIST_PRIZE)}\n\n"
                   + (f"🟢 Hozir: {now}" if now else "⚪️ Hozir burilish yo'q") + "\n\n👇 Urush paytida o'zingiz ham chiqara olasiz.",
               [[("🌫 Tuman", "adm_tw:fog"), ("🌧 Jala", "adm_tw:rain")], [("🔥 Alanga", "adm_tw:plus"), ("🎯 Nishon", "adm_tw:mark")], [("⏸ O'chirish" if on else "✅ Yoqish", "adm_tw:sw")], [HOME, ADM]])


# ------------------------------------------------------------------ kulfatlar
@router.callback_query(F.data.regexp(r"^tb(:\d{1,12}:[01])?$"))
async def cb_trouble(cb: CallbackQuery):
    if cb.data != "tb":
        night, opt = map(int, cb.data.split(":")[1:])
        await alert(cb, await trouble.choose(cb.from_user.id, night, opt))
    text, rows = await trouble.page(cb.from_user.id)
    await show(cb, text, rows + [[BACK]])


@router.callback_query(staff.Can("night"), F.data.regexp(r"^adm_tb(:(sw|stop|go(:\w{2,8})?))?$"))
async def cb_trouble_admin(cb: CallbackQuery):
    act, me = cb.data[7:], cb.from_user.id
    if act == "sw":
        on = await trouble.enabled()
        await db.set_setting("trouble_off", "1" if on else "0")
        await log(me, "Kulfatlar " + ("o'chirildi" if on else "yoqildi"), "tb", "", "kulfatlar " + ("⏸" if on else "✅"))
    elif act.startswith("go"):
        kind = act[3:] if act[3:] in trouble.KINDS else ""
        why = await trouble.begin(cb.bot, game.now() + TROUBLE_HAND_H * 3600, kind)
        if not why:
            s = await trouble.state()
            await log(me, f"Kulfat qo'lda boshlandi: {trouble.KINDS[s['k']]['title']}", "tb", s["id"], trouble.KINDS[s["k"]]["title"])
        await alert(cb, why or f"🌩 Boshlandi: tanlashga {TROUBLE_HAND_H} soat bor.")
    elif act == "stop" and await trouble.state():
        await trouble.stop()
        await log(me, "Kulfat to'xtatildi", "tb", "", "to'xtatildi")
        await alert(cb, "⏹ To'xtatildi: hech kimga zarar yetmaydi. To'langan pul qaytmaydi.")
    s, on = await trouble.state(), await trouble.enabled()
    text = (f"🌩 <b>Kulfatlar</b> — {onoff(on)}\n\nUrushsiz kunlarda soat 12:30 da bittasi keladi, 19:00 gacha chorasini ko'rish kerak: pul to'lash (aniq), o'zi urinish ({round(TROUBLE_LUCK * 100)}% omad) yoki indamaslik (zarar).\n\n"
            + "\n".join(f"{k['icon']} <b>{k['title']}</b>: {k['effect']()}" for k in trouble.KINDS.values())
            + f"\n\n🐣 {TROUBLE_MIN_MEN} kishidan kichik to'dalar va {TROUBLE_ACTIVE_DAYS} kundan beri kirmaganlarga tegmaydi.\n"
            + (f"🟢 Hozir: <b>{trouble.KINDS[s['k']]['title']}</b>, {local(s['end']):%H:%M} gacha" if s else "⚪️ Hozir kulfat yo'q. Qaysi birini boshlaymiz?"))
    rows = [[("⏹ To'xtatish", "adm_tb:stop")]] if s else grid([(f"{k['icon']} {k['title']}", f"adm_tb:go:{x}") for x, k in trouble.KINDS.items()] + [("🎲 Tasodifiy", "adm_tb:go")], 2)
    await show(cb, text, rows + [[("⏸ O'chirish" if on else "✅ Yoqish", "adm_tb:sw")], [HOME, ADM]])
