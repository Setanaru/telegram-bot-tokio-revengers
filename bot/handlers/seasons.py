"""♻️ Mavsum sahifasi (admin): hozirgi mavsum muddati, uni yakunlash va yangisining boshlanish vaqti hamda davomiyligini belgilash."""
from datetime import datetime, timedelta

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, season
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..progress import TZ, local
from ..ui import Admin, alert, show, toast
from .admin import ADM_BACK, esc, log, send_backup

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)
HOME = ("♻️ Mavsum", "adm_season")
ADM = ("🛠 Admin panel", "adm")
DAYS = (30, 45, 60)
DAYS_MAX = 180
WIPE = "Noldan boshlanadi: pul, odam, mototsikl, hudud, daraja, personaj va support girl'lar. Saqlanadi: ism, to'da nomi, VIP muddati, medallar, ochilmagan pack aylantirishlari, to'lovlar va chempionlar tarixi."


async def view() -> tuple:
    n, now = await game.season_no(), game.now()
    if not await season.closed():
        end = int(await db.get_setting("season_end", 0) or 0)
        return (f"♻️ <b>{n}-mavsum ketyapti</b>\n\n⌛️ Tugashi: <b>{season.day_time(end)}</b> ({season.span(end - now)} qoldi). Muddat tugasa, mavsum o'zi yakunlanadi.\n\n"
                "🔢 Muddatni o'zgartirish uchun hozirdan necha kundan keyin tugashini yozing, masalan <code>30</code>.\n\n"
                "🏁 <b>Mavsumni yangilash</b>: hozirgi mavsum darrov yakunlanadi, keyingisi qachon boshlanishi va necha kun davom etishini o'zingiz belgilaysiz.",
                [[("🏁 Mavsumni yangilash", "adm_season:new")], [ADM]])
    at, days = await season.coming()
    rows = [[("🗓 Vaqtini o'zgartirish" if at else "🗓 Yangi mavsumni belgilash", "adm_season:new")], [("▶️ Hozir boshlash", f"adm_season:n:{n}:{days or SEASON_NEXT_DAYS}")]]
    return (f"🏁 <b>{n}-mavsum yakunlangan</b>, chempionlar yozilgan. O'yin davom etyapti.\n\n"
            + (f"♻️ {n + 1}-mavsum: <b>{season.day_time(at)}</b> da o'zi boshlanadi, <b>{days} kun</b> davom etadi.\n"
               + (f"⏳ {season.span(at - now)} qoldi." if at > now else "⏳ Hozir boshlanadi.") if at else f"♻️ {n + 1}-mavsum vaqti hali belgilanmagan."),
            rows + [[("🚫 Rejani bekor qilish", f"adm_season:off:{n}")]] * bool(at) + [[ADM]])


def start(key, m) -> int:
    return int(datetime.strptime(key, "%Y%m%d").replace(tzinfo=TZ).timestamp()) + m * 60


async def editor(key, m, d) -> tuple:
    """key — kun (YYYYMMDD), m — kun boshidan daqiqa, d — mavsum necha kun."""
    n, at = await game.season_no(), start(key, m)
    go = lambda ts, dd: f"adm_season:e:{local(ts):%Y%m%d}:{local(ts).hour * 60 + local(ts).minute}:{max(1, min(DAYS_MAX, dd))}"
    left = at - game.now()
    text = (f"🗓 <b>{n + 1}-mavsum</b> (Toshkent vaqti)\n\n▶️ Boshlanishi: <b>{season.day_time(at)}</b>" + (f" ({season.span(left)}dan keyin)" if left > 0 else " ❗ o'tib ketgan vaqt")
            + f"\n⏳ Davomiyligi: <b>{d} kun</b>\n🏁 Tugashi: <b>{season.day_time(at + d * 86400)}</b>\n\nKun, soat va davomiylikni tanlab, «Davom etish»ni bosing. Tasdiqlamaguningizcha hech narsa o'zgarmaydi.")
    return text, [[("◀️ Kun", go(at - 86400, d)), (f"📅 {local(at):%d.%m}", "noop"), ("Kun ▶️", go(at + 86400, d))],
                  [("−1 soat", go(at - 3600, d)), (f"⏰ {local(at):%H:%M}", "noop"), ("+1 soat", go(at + 3600, d))],
                  [("−10 daq", go(at - 600, d)), ("+10 daq", go(at + 600, d))],
                  [(("✅ " if x == d else "") + f"{x} kun", go(at, x)) for x in DAYS],
                  [("−1 kun", go(at, d - 1)), (f"⏳ {d} kun", "noop"), ("+1 kun", go(at, d + 1))],
                  [("💾 Davom etish", f"adm_season:c:{n}:{key}:{m}:{d}")], [HOME, ADM]]


def parse(p):
    """[kun, daqiqa, davomiyligi] to'g'rimi."""
    try:
        key, m, d = p
        start(key, 0)
        ok = len(key) == 8 and m.isdigit() and d.isdigit() and int(m) < 1440 and 1 <= int(d) <= DAYS_MAX
    except (ValueError, OverflowError):
        return None
    return (key, int(m), int(d)) if ok else None


@router.callback_query(owner, (F.data == "adm_season") | F.data.startswith("adm_season:"))
async def cb_season(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    act, *p = (cb.data.split(":") + [""])[1:]
    p, n, closed = [x for x in p if x], await game.season_no(), await season.closed()
    if act == "new":
        at, days = await season.coming()
        if at <= game.now():
            day = local() + timedelta(days=1)
            at, days = start(f"{day:%Y%m%d}", 20 * 60), SEASON_NEXT_DAYS
        await show(cb, *await editor(f"{local(at):%Y%m%d}", local(at).hour * 60 + local(at).minute, days))
        return
    if act == "e" and (e := parse(p)):
        await show(cb, *await editor(*e))
        return
    if act in ("c", "s", "n", "go", "off") and p and p[0] != str(n):
        await alert(cb, "Bu tugma eski mavsumniki.")
    elif act in ("c", "s") and (e := parse(p[1:])):
        at, days = start(*e[:2]), e[2]
        if not game.now() < at <= game.now() + SEASON_AHEAD * 86400:
            await alert(cb, "Bu vaqt o'tib ketgan. Keyinroq vaqtni tanlang." if at <= game.now() else f"Ko'pi bilan {SEASON_AHEAD} kun oldinga belgilasa bo'ladi.")
            await show(cb, *await editor(*e))
            return
        if act == "c":
            await show(cb, (f"🗓 <b>{n + 1}-mavsum vaqti belgilansinmi?</b>" if closed else f"🏁 <b>{n}-mavsum hozir yakunlansinmi?</b>\n\nTop 10, Don va rekordlar tarixga yoziladi, 1–3-o'ringa VIP beriladi, kitob hammaga yuboriladi. Buni ortga qaytarib bo'lmaydi.")
                       + f"\n\n▶️ {n + 1}-mavsum <b>{season.day_time(at)}</b> da o'zi boshlanadi va <b>{days} kun</b> davom etadi. Ungacha o'yin davom etadi, hech kimniki o'chmaydi.\n\n♻️ {WIPE}\n\n"
                         "📢 Guruh, kanal va hamma o'yinchiga xabar boradi. Boshlanishidan oldin bazaning nusxasi sizga yuboriladi.",
                       [[("✅ Ha, belgilansin" if closed else "✅ Ha, yakunlansin", f"adm_season:s:{n}:{e[0]}:{e[1]}:{days}")], [("✏️ Vaqtni o'zgartirish", f"adm_season:e:{e[0]}:{e[1]}:{days}")], [("❌ Yo'q", "adm_season")]])
            return
        await season.renew(cb.bot, at, days)
        await log(cb.from_user.id, f"{n + 1}-mavsum: {season.day_time(at)}, {days} kun" + ("" if closed else f". {n}-mavsum yakunlandi"))
        await alert(cb, f"✅ {n + 1}-mavsum {season.day_time(at)} da o'zi boshlanadi, {days} kun davom etadi.")
    elif act in ("n", "go") and closed and len(p) == 2 and p[1].isdigit() and 1 <= int(p[1]) <= DAYS_MAX:
        days = int(p[1])
        if act == "n":
            await show(cb, f"▶️ <b>{n + 1}-mavsum hozir boshlansinmi?</b>\n\n⏳ {days} kun davom etadi.\n\n♻️ {WIPE}\n\n💾 Avval bazaning nusxasi sizga yuboriladi.",
                       [[("✅ Ha, boshlansin", f"adm_season:go:{n}:{days}")], [("❌ Yo'q", "adm_season")]])
            return
        await toast(cb, "💾 Nusxa olinyapti...")
        try:        # nusxa yuborilmasa, hech narsa o'chirilmaydi
            await send_backup(cb.bot, cb.from_user.id, "💾 Yangi mavsumdan oldingi nusxa — saqlab qo'ying!")
        except Exception as e:
            await show(cb, f"❗ Nusxa olib bo'lmadi, mavsum boshlanmadi: {esc(e)}", [[HOME, ADM]])
            return
        k = await season.new_season(cb.bot, days)
        await log(cb.from_user.id, f"Yangi mavsum boshlandi ({k} o'yinchi, {days} kun)")
        await show(cb, f"✅ <b>{n + 1}-mavsum boshlandi!</b>\n\n{k} ta to'da noldan boshladi, mavsum {days} kun davom etadi.", [[HOME, ADM]])
        return
    elif act == "off" and (await season.coming())[0]:
        await db.set_setting("season_next", "")
        await log(cb.from_user.id, f"{n + 1}-mavsum rejasi bekor qilindi")
        await alert(cb, "🚫 Reja bekor qilindi: yangi mavsum o'zi boshlanmaydi. O'yinchilarga avval aytilgan vaqt endi kuchda emas, yangisini belgilang.")
    text, rows = await view()
    if not await season.closed():
        await state.set_state(Admin.season)
    await show(cb, text, rows)


@router.message(owner, Admin.season, F.text, ~F.text.startswith("/"))
async def msg_season(msg: Message, state: FSMContext):
    await state.clear()
    days = int(msg.text) if msg.text.strip().isascii() and msg.text.strip().isdigit() and len(msg.text.strip()) < 4 else 0
    if not 1 <= days <= DAYS_MAX:
        await msg.answer(f"Hech narsa o'zgarmadi: 1 dan {DAYS_MAX} gacha kun sonini yozing.", reply_markup=ADM_BACK)
    elif await season.closed():
        await msg.answer("❗ Bu mavsum yakunlangan, chempionlar yozilgan. Muddatini uzaytirib bo'lmaydi: yangi mavsumni belgilang.", reply_markup=ADM_BACK)
    else:
        await db.set_setting("season_end", game.now() + days * 86400)
        await log(msg.from_user.id, f"Mavsum muddati: {days} kun")
        await msg.answer(f"✅ Mavsum {days} kundan keyin tugaydi. O'shanda top 10 o'zi aniqlanadi.", reply_markup=ADM_BACK)
