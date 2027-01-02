"""🛠 Admin panel: bosh sahifa, bo'limlar, urush va voqealar, hammaga sovg'a, jurnal, baza nusxasi. O'yinchi kartasi — people.py, bloklash — bans.py."""
import os
import re
import tempfile

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from .. import boss, clash, db, device, discount, festival, flash, game, news, nights, progress, raiders, season, staff, stroll, sure, trouble, warplan, world
from .. import msg as msg_
from ..acts import log
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Admin, alert, cut, grid, kb, show, toast
from .people import ADM_BACK, esc  # noqa: F401 (boshqa bo'limlar ham shu yerdan oladi)

router = Router()
router.message.filter(staff.Allowed())
router.callback_query.filter(staff.Allowed())
owner = F.from_user.id.in_(ADMIN_IDS)


# bo'lim -> (tugma, qisqa tavsif). Ichidagi sahifalar qaysi bo'limga qaytishi: ui.PARENT
SECTIONS = {"ev": ("⚔️ Urush va voqealar", "urush, taqvim, bosqin, Kisaki, kulfat, x2, Don"), "pl": ("👥 O'yinchilar", "qidirish, kartasi, bloklash, ittifoqlar, ko'chalar"),
            "pay": ("💎 To'lovlar", "cheklar, tarix, pack berish, chegirma"), "ad": ("📢 E'lonlar", "xabar, yangilik, quiz, promokod, sovg'a"),
            "mon": ("📡 Kuzatuv", "real-time, statistika, kitob, jurnal, baza"), "set": ("⚙️ Sozlamalar", "qoidalar, yordamchilar, obuna, bezak, mavsum")}


def war_buttons(on) -> list:
    return [("🕊 Urushni to'xtatish", "adm_war:0")] if on else [("🔥 1 soat", "adm_war:1"), ("🔥 2 soat", "adm_war:2"), ("🔥 3 soat", "adm_war:3")]


async def war_line(on) -> str:
    until = int(await db.get_setting("war_until", 0) or 0)
    return f"⚔️ Urush: {'🔥 OCHIQ' if on else '🕊 yopiq'}" + (f" — {game.left(until - game.now())} qoldi" if on and until else "")


async def coming_up() -> str:
    """Eng yaqin urush va kecha."""
    war, skip = await warplan.coming(), await nights.off()
    night = next(((k, at) for d, k, at in await nights.coming() if d not in skip and at > game.now()), None)
    return " · ".join(filter(None, [f"⚔️ {warplan.when(war[0])}" if war else "", f"{nights.title(night[0])} — {warplan.when(night[1])}" if night else ""]))


async def panel():
    """Bosh sahifa: eng muhim holat, urush tugmasi va bo'limlar."""
    on, sale = await game.war_enabled(), await discount.active()
    pend = await db.val("SELECT COUNT(*) FROM orders WHERE status='pending'")
    online = await db.val("SELECT COUNT(*) FROM players WHERE last_seen>?", game.now() - 900)
    sig = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
    soon = await coming_up()
    text = (f"🛠 <b>Admin panel</b>\n\n{await war_line(on)}\n" + (f"🗓 Yaqinda: {soon}\n" if soon else "") + f"🟢 Oxirgi 15 daqiqada: {online} o'yinchi\n🧾 Tasdiq kutayotgan to'lovlar: {pend}\n"
            f"🚨 Ochiq signallar: {sig or 'yo‘q ✅'}\n" + (f"🙋 Ruxsat kutayotgan so'rovlar: {len(sure.WAIT)}\n" if sure.WAIT else "") + (f"🏷 Chegirma: −{sale['pct']}%\n" if sale else "")
            + ("🔧 <b>TEXNIK ISHLAR REJIMI YONIQ</b> — o'yinchilar kira olmaydi\n" if await db.get_setting("maintenance") == "1" else "")
            + "\n" + "\n".join(f"<b>{t}</b> — {about}" for t, about in SECTIONS.values()))
    mark = {"pay": f" ({pend})" if pend else "", "mon": f" 🚨{sig}" if sig else ""}
    btn = [("⚔️ Voqealar" if k == "ev" else t + mark.get(k, ""), f"adm_g:{k}") for k, (t, _) in SECTIONS.items()]
    return text, [war_buttons(on)] + ([[(f"🧾 To'lovni tasdiqlash ({pend})", "adm_orders")]] if pend else []) + [btn[i:i + 2] for i in range(0, len(btn), 2)] + [[("🔎 O'yinchi topish", "adm_find"), BACK]]


async def section(k) -> tuple:
    """Admin panelning bitta bo'limi."""
    lines, rows, last = [], [], ("⬅️ Admin panel", "adm")
    onoff = lambda x: "✅" if x else "⏸"
    if k == "ev":
        on, hq = await game.war_enabled(), await game.get_hq()
        x2 = int(await db.get_setting("x2_until", 0) or 0) - game.now()
        don, held, bad = await game.get_player(hq["owner_id"]) if hq["owner_id"] else None, game.garrison(hq), await trouble.state()
        lines = [await war_line(on), f"🗓 Yaqinda: {await coming_up() or 'hech narsa rejalashtirilmagan'}", f"🌩 Kulfat: {trouble.KINDS[bad['k']]['title'] + ' ketyapti' if bad else 'hozir yo‘q'}",
                 f"💥 x2 daromad: {game.left(x2) + ' qoldi' if x2 > 0 else 'o‘chiq'}", f"🏮 Festivallar: {'yoniq' if await festival.enabled() else 'o‘chiq'}",
                 f"🎩 Don: {esc(don['gang']) if don else esc(held['don']) + ' (bosib olgan)' if held else 'yo‘q'}"]
        rows = [war_buttons(on)]
        btn = ([] if on else [("🔥 Cheksiz", "adm_war:99")]) + [("🎬 Taqvim", "adm_ssn"), ("🗓 Urush jadvali", "adm_sched"), ("🚨 Bosqin", "adm_inv"), ("🐍 Kisaki", "adm_kis"), ("🥷 Bezorilar", "adm_raid"), ("🏴 Qamal", "adm_qm"), ("🚶 Uchlik", "adm_uch"), ("🌩 Kulfat", "adm_tb"),
                                                                 ("⚡️ Burilish", "adm_tw"), ("💥 x2", "adm_x2"), ("🏮 Festival", "adm_fest"), ("🎰 Kazino", "adm_cz"), ("🚫 Don olish", "adm_donx") if don else ("🎩 Yangi Don", "adm_don")]
    elif k == "pl":
        bans, twins, unions = await db.val("SELECT COUNT(*) FROM players WHERE banned=1"), len(await device.groups()), await db.val("SELECT COUNT(*) FROM alliances")
        lines = [f"👥 Jami: {await db.val('SELECT COUNT(*) FROM players WHERE banned=0')} o'yinchi", f"⛔ Bloklangan: {bans}", f"🕵️ Tekshirilmagan bir xil qurilmalar: {twins}", f"🤝 Ittifoqlar: {unions}", f"🏙 Egasiz ochiq ko'chalar: {await game.open_count()}",
                 "\n🔎 O'yinchini topsangiz, kartasidan pul, odam, pack, ko'cha berish, pasaytirish va bloklash mumkin."]
        btn = [("🔎 O'yinchi", "adm_find"), ("👥 Ro'yxat", "adm_list:0"), (f"⛔ Bloklar ({bans})", "adm_bl:0"), (f"🕵️ Qurilma ({twins})", "adm_gw:tw"), (f"🤝 Ittifoq ({unions})", "adm_al"), ("📨 Takliflar", "adm_ref:0"), ("💴 Pul berish", "adm_give"), ("🎁 Hammaga", "adm_gift"),
               ("🏠 Ko'cha berish", "adm_home"), ("🏙 Egasizlar", "adm_pool")]
    elif k == "pay":
        pend, sale = await db.val("SELECT COUNT(*) FROM orders WHERE status='pending'"), await discount.active()
        lines = [f"🧾 Tasdiq kutayotgan to'lovlar: {pend}", f"🏷 Chegirma: {'−' + str(sale['pct']) + '%' if sale else 'yo‘q'}"]
        btn = [(f"🧾 Cheklar ({pend})", "adm_orders"), ("🗒 To'lovlar tarixi", "adm_ordh"), ("💎 Pack berish", "adm_vip"), ("🎛 Pack tarkibi", "adm_tn:g:pack"), ("🏷 Chegirma", "adm_ds")]
    elif k == "ad":
        lines = ["📢 <b>Xabar</b> — o'yinchilarga, kanal va guruhga", "📰 <b>Yangiliklar</b> — kanal posti va avtomatik solnoma", "🧠 <b>Quiz</b> — guruhda savol-javob", "🎟 <b>Promokod</b> — bonusli kod", "📅 <b>Reja</b> — promokod va quizni oldindan belgilash", "🎮 <b>O'yinli sovg'a</b> — mini o'yinni yutganga", "🎁 <b>Hammaga sovg'a</b> — hammaga bir xil pul va oziq"]
        btn = [("📢 Xabar", "adm_bc"), ("📰 Yangiliklar", "adm_news"), ("🧠 Quiz", "adm_quiz"), ("🎟 Promokod", "adm_promo"), ("📅 Reja", "adm_pl"), ("🎮 O'yinli sovg'a", "adm_gw"), ("🎁 Hammaga", "adm_gift")]
    elif k == "mon":
        sig = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
        lines = [f"🚨 Ochiq signallar: {sig or 'yo‘q ✅'}", "\n📡 Real-time — o'yinda hozir nima bo'layotgani\n📖 Kitob — mavsum haqida o'zi yozilayotgan komiks\n📸 Rasmlar — sardorlar komiks uchun yuborgani\n📜 Jurnal — qaysi admin nima qilgani\n💾 Baza — nusxasi shu chatga keladi"]
        rows = [[("📡 Real-time view game" + (f" — 🚨 {sig}" if sig else ""), "rt")]]
        btn = [("📊 Statistika", "adm_stats"), ("📜 Jurnal", "adm_log"), ("📖 Kitob", "adm_book"), ("📸 Rasmlar", "adm_fc"), ("💾 Baza", "adm_backup")]
    else:
        maint = await db.get_setting("maintenance") == "1"
        lines = ["🎛 <b>Qoidalar</b> — o'yin qiyinligi va asosiy sonlar", f"🔵 Tugma effekti: {'yoniq' if flash.enabled else 'o‘chiq'}", f"🔴 Jonli jang: {'yoniq' if clash.enabled else 'o‘chiq'}",
                 "🔧 Texnik ishlar: " + ("<b>YONIQ</b> — o'yinchilar kira olmaydi" if maint else "o'chiq")]
        rows = [[("🎛 Qoidalar va qiyinlik", "adm_tn")], [("👮 Yordamchi adminlar" + (f" ({len(staff.STAFF)})" if staff.STAFF else ""), "adm_st")]]
        btn = [("📢 Obuna", "adm_subs"), ("🖼 Rasmlar", "adm_hp"), ("✨ Emoji", "adm_prem"), ("🎭 Belgilar", "adm_badge"), (f"🔵 Effekt {onoff(flash.enabled)}", "adm_flash"),
               (f"🔴 Jonli {onoff(clash.enabled)}", "adm_clash"), ("🔧 Texnik ❗" if maint else "🔧 Texnik ish", "adm_maint"), ("♻️ Mavsum", "adm_season"), ("♾ Cheksiz", "adm_boss")]
    return f"<b>{SECTIONS[k][0]}</b>\n\n" + "\n".join(lines).replace("‘", "'"), rows + grid(btn) + [[last]]


async def home(cb, k=""):
    """Ish tugagach ochiladigan sahifa: bosh adminga bo'lim (yoki bosh sahifa), yordamchiga o'z paneli."""
    if cb.from_user.id not in ADMIN_IDS:
        from .staff import helper_panel
        await show(cb, *await helper_panel(cb.from_user.id))
    else:
        await show(cb, *await (section(k) if k else panel()))


@router.callback_query(owner, F.data.in_({"adm_boss", "adm_boss:1", "adm_boss:0"}))
async def cb_boss(cb: CallbackQuery):
    """♾ Faqat tugmani bosgan bosh adminning o'z hisobi."""
    uid, act = cb.from_user.id, cb.data.partition(":")[2]
    if not await game.get_player(uid):
        await alert(cb, "Avval o'yinda ro'yxatdan o'ting: /start")
        return
    if act == "0" and await boss.busy(uid):
        await alert(cb, "Personajingiz hujumda yoki chegarada. U qaytgach o'chiring.")
        return
    if act and await (boss.on if act == "1" else boss.off)(uid):
        await log(uid, "Cheksiz rejim " + ("yoqildi" if act == "1" else "o'chirildi"))
    now_on = (await game.get_player(uid))["boss"]
    await show(cb, f"♾ <b>Cheksiz rejim</b> — {'yoniq ✅' if now_on else 'o‘chiq ⏸'}\n\nFaqat sizning hisobingizga ta'sir qiladi:\n"
               f"💴 Yuan va 🍙 oziq tugamaydi\n👑 VIP doimiy, {MAX_PLAYER_LEVEL}-daraja\n🦸 Hamma premium personaj va 🎀 support girl\n🥷 {BOSS_PASS} ta maxsus josus va nom almashtirish\n"
               "🎟 Ish, arena, poyga, ko'cha va kazinoda kunlik cheklov yo'q\n\n🙈 Hech bir reytingda ko'rinmaysiz, o'yinchilar mukofotidan ulush ham olmaysiz.\n\n"
               + ("O'chirsangiz, avvalgi pulingiz, darajangiz va personajlaringiz qaytadi." if now_on else "Hozirgi holatingiz saqlab qo'yiladi: o'chirsangiz, qaytadi."),
               [[("⏸ O'chirish", "adm_boss:0") if now_on else ("♾ Yoqish", "adm_boss:1")], [("⬅️ Sozlamalar", "adm_g:set")]])


@router.callback_query(owner, F.data.startswith("adm_g:"))
async def cb_section(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    k = cb.data[6:]
    await show(cb, *(await section(k) if k in SECTIONS else await panel()))


@router.message(owner, Command("admin"))
async def cmd_admin(msg: Message, state: FSMContext):
    await state.clear()
    text, rows = await panel()
    await msg.answer(text, reply_markup=kb(rows))


@router.callback_query(owner, F.data == "adm")
async def cb_adm(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    text, rows = await panel()
    await show(cb, text, rows)


@router.callback_query(F.data.regexp(r"^adm_war:\d{1,2}$"))
async def cb_war_toggle(cb: CallbackQuery):
    h, on, me = int(cb.data[8:]), await game.war_enabled(), cb.from_user.id
    if bool(h) == on:
        await alert(cb, "Urush allaqachon ketyapti." if on else "Urush hozir ham yopiq.")
    elif h:
        await world.start_war(cb.bot, 0 if h == 99 else h)
        await log(me, "Urush boshlandi" + ("" if h == 99 else f" ({h} soat)"), "war", await db.get_setting("war_start"), "boshladi" + ("" if h == 99 else f", {h} soat"))
    else:
        await world.stop_war(cb.bot)
        await log(me, "Urush to'xtatildi", "war", "", "to'xtatdi")
    await home(cb)


@router.callback_query(F.data == "adm_x2")
async def cb_x2(cb: CallbackQuery):
    await show(cb, "💥 <b>x2 daromad voqeasi</b>\n\nBelgilangan vaqt davomida hamma hududlar ikki barobar yuan va oziq beradi. "
                   "Hammaga xabar boradi.\n\n" + (f"🟢 Hozir yoniq: yana {game.left(left)}" if (left := int(await db.get_setting("x2_until", 0) or 0) - game.now()) > 0 else "⚪️ Hozir o'chiq"),
               [[(f"{h} soat", f"adm_x2:{h}") for h in (2, 6, 12, 24)], [("⛔ To'xtatish", "adm_x2:0"), ("🛠 Admin panel", "adm")]])


@router.callback_query(F.data.regexp(r"^adm_x2:(0|2|6|12|24)$"))
async def cb_x2_set(cb: CallbackQuery):
    h, ts = int(cb.data[7:]), game.now()
    running = int(await db.get_setting("x2_until", 0) or 0) > ts
    if h and running:
        await alert(cb, "x2 voqeasi allaqachon ketyapti. Avval to'xtating.")
        return
    # oldingi davr daromadi o'z vaqtidagi stavkada hisoblanib qolsin
    for t in await db.all("SELECT * FROM territories WHERE owner_id IS NOT NULL"):
        await game.settle(t)
    if h:
        await db.set_setting("x2_from", ts)
        await db.set_setting("x2_until", ts + h * 3600)
        text = f"💥 <b>x2 DAROMAD!</b>\n\n{h} soat davomida hamma hududlar ikki barobar pul va oziq beradi!"
        await msg_.group_post(cb.bot, text)
        await msg_.broadcast(cb.bot, text, kb([[("💴 Daromad", "income")]]))
    elif running:
        await db.set_setting("x2_until", ts)
    if h or running:
        await log(cb.from_user.id, f"x2 daromad: {h} soat" if h else "x2 daromad to'xtatildi", "x2", ts if h else "", f"{h} soat" if h else "to'xtatdi")
    await home(cb, "ev")


@router.callback_query(owner, F.data == "adm_don")
async def cb_don_now(cb: CallbackQuery):
    if (await game.get_hq())["owner_id"]:
        await alert(cb, "Tokioda Don bor. Taxt faqat jangda yoki Don 3 kun kirmasa almashadi.")
        return
    if game.garrison(await game.get_hq()):
        await alert(cb, "Don hududini bosqinchi egallab turibdi. «🚨 Bosqin» bo'limidan chiqaring yoki o'yinchilar jangda ozod qilsin.")
        return
    await db.set_setting("don_from", 0)
    await season.ensure_don(cb.bot)
    if (await game.get_hq())["owner_id"]:
        await log(cb.from_user.id, "Don aniqlandi")
        await alert(cb, "🎩 Don aniqlandi!")
    else:
        await alert(cb, f"Kamida {DON_MIN_PLAYERS} ta faol to'da kerak.")
    await show(cb, *await section("ev"))


@router.callback_query(owner, F.data == "adm_donx")
async def cb_don_revoke_ask(cb: CallbackQuery):
    hq = await game.get_hq()
    if not hq["owner_id"]:
        await alert(cb, "Hozir Don yo'q.")
        return
    p = await game.get_player(hq["owner_id"])
    await show(cb, f"🚫 <b>{esc(p['gang']) if p else '?'}</b> dan Donlik olib tashlansinmi?\n\n"
                   "Taxt bo'sh qoladi va bir muddatdan keyin qaytadan tanlanadi (Don kechikishi).",
               [[("✅ Ha, olib tashlash", "adm_donx2"), ("❌ Yo'q", "adm")]])


@router.callback_query(owner, F.data == "adm_donx2")
async def cb_don_revoke(cb: CallbackQuery):
    hq = await game.get_hq()
    if not hq["owner_id"]:
        await alert(cb, "Hozir Don yo'q.")
        return
    old = await game.get_player(hq["owner_id"])
    await game.dethrone()
    await log(cb.from_user.id, f"Don olib tashlandi: {old['gang'] if old else '?'}")
    if old:
        await game.notify(cb.bot, old["user_id"], "🎩 Admin sizdan Donlikni olib tashladi.")
    await alert(cb, "✅ Don olib tashlandi.")
    await show(cb, *await section("ev"))


POOL_STEPS = (1, 5, 10, 50)


async def pool_view(step=5):
    q = "SELECT tier, COUNT(*) c FROM territories WHERE owner_id IS NULL AND open=? AND special=0 GROUP BY tier"
    now_, shut = [{r["tier"]: r["c"] for r in await db.all(q, x)} for x in (1, 0)]
    text = (f"🏙 <b>Egasiz ko'chalar</b>\n\nHozir ochiq: <b>{sum(now_.values())}</b> (ko'pi bilan {FREE_POOL_MAX})\n\n"
            + "\n".join(f"{x['emoji']} {x['name']}: <b>{now_.get(k, 0)}</b> ta ochiq, zaxirada {shut.get(k, 0)}" for k, x in TIERS.items())
            + "\n\nAvval nechtadan o'zgartirishni tanlang, keyin kerakli toifada ➕ yoki ➖ bosing. Ko'chalar darrov ochiladi yoki yopiladi "
              "(hujum ketayotgani yopilmaydi). Zaxira yetmasa, shu toifada yangi ko'cha yaratiladi."
              "\n\n⚠️ Olingan ko'chalar o'rniga bot <b>o'zi yangisini ochmaydi</b>, ularni faqat siz shu yerdan ochasiz.")
    rows = [[(("✅ " if s == step else "") + f"{s} ta", f"adm_pt:0:0:{s}") for s in POOL_STEPS]]
    rows += [[(f"➖{step}", f"adm_pt:{k}:-{step}:{step}"), (f"{x['emoji']} {k}-toifa: {now_.get(k, 0)}" if now_.get(k, 0) < 100 else f"{x['emoji']} {now_[k]} ta", "noop"), (f"➕{step}", f"adm_pt:{k}:{step}:{step}")] for k, x in TIERS.items()]
    return text, rows + [[("🛠 Admin panel", "adm")]]


@router.callback_query(F.data.regexp(r"^adm_pool(:[+-]\d+)?$"))
async def cb_pool(cb: CallbackQuery):
    if ":" in cb.data:          # eski xabarlardagi tugmalar: toifasiz, umumiy son
        old = await game.open_count()
        n = await game.set_free_pool(old + int(cb.data[9:]))
        if n != old:
            await log(cb.from_user.id, f"Egasiz ko'chalar soni: {old} → {n}", "land", "", f"{old} → {n}")
    await show(cb, *await pool_view())


@router.callback_query(F.data.regexp(r"^adm_pt:[0-4]:-?\d{1,2}:\d{1,2}$"))
async def cb_pool_tier(cb: CallbackQuery):
    tier, n, step = map(int, cb.data[7:].split(":"))
    if step not in POOL_STEPS or abs(n) not in (0, step):
        return
    if tier and n:
        done = await game.change_tier_pool(tier, n)
        if done:
            await log(cb.from_user.id, f"Egasiz ko'chalar, {tier}-toifa: {done:+d}", "land", f"{tier}:{done}", f"{tier}-toifa {done:+d}")
        if done != n:
            await alert(cb, (f"Faqat {abs(done)} tasi {'ochildi' if n > 0 else 'yopildi'}. " if done else "") + (
                f"Ochiq ko'chalar ko'pi bilan {FREE_POOL_MAX} ta bo'ladi." if n > 0 else "Bu toifada yopadigan boshqa ko'cha yo'q (hujum ketayotgani yopilmaydi)."))
    await show(cb, *await pool_view(step))


@router.callback_query(F.data.in_({"adm_fest", "adm_fest:sw", "adm_fest:post"}))
async def cb_fest(cb: CallbackQuery):
    if cb.data.endswith("sw"):
        on = await festival.enabled()
        await db.set_setting("fest_on", "0" if on else "1")
        await log(cb.from_user.id, "Festivallar " + ("o'chirildi" if on else "yoqildi"), "fest", "0" if on else "1", "o'chirdi" if on else "yoqdi")
    slot = await festival.active()
    if cb.data.endswith("post"):
        if slot:
            await festival.announce(cb.bot, slot)
            await log(cb.from_user.id, "Festival qayta e'lon qilindi", "fest", "", "qayta e'lon")
            await alert(cb, "✅ E'lon kanalga yuborildi.")
        else:
            await alert(cb, "Hozir festival vaqti emas.")
    on = await festival.enabled()
    n = await db.val("SELECT COUNT(*) FROM claims WHERE key LIKE ?", f"d:{progress.day_key()}:fest:%")
    await show(cb, f"🏮 <b>Festivallar</b> — {'yoniq ✅' if on else '''o'chiq ⏸'''}\n\nHar kuni kanalda «Qatnashish» tugmasi bilan e'lon chiqadi:\n\n"
                   f"{festival.schedule()}\n\nSovg'a: {FEST_YUAN[0]}–{FEST_YUAN[1]} ¥, {FEST_FOOD[0]}–{FEST_FOOD[1]} 🍙, {FEST_XP} obro'\nBugun qatnashganlar: {n}",
               grid([("⏸ O'chirish" if on else "▶️ Yoqish", "adm_fest:sw")] + ([("📢 Qayta e'lon", "adm_fest:post")] if slot else []) + [("🛠 Admin panel", "adm")]))


_raid_n = game.now() % 10**6        # yuborish tugmasi ikki marta bosilsa, ikki marta ketmaydi


@router.callback_query(F.data.regexp(r"^adm_raid(:\d+:\d+(:\d+)?)?$"))
async def cb_raid(cb: CallbackQuery):
    """🥷 adm_raid:<necha kishi>:<nechta guruh>[:<yuborish belgisi>]"""
    global _raid_n
    parts = [int(x) for x in cb.data.split(":")[1:]]
    size, groups = (parts + [10, 3])[:2] if parts else (10, 3)
    size, groups = max(1, min(ROAM_MAX_SIZE, size)), max(1, min(ROAM_MAX_GROUPS, groups))
    if len(parts) == 3:
        if parts[2] != _raid_n:
            await alert(cb, "Bu tugma eskirgan: bezorilar allaqachon yuborilgan.")
        else:
            _raid_n += 1
            n = await raiders.roam(cb.bot, size, groups)
            if n:
                await log(cb.from_user.id, f"Mayda bezorilar: {n} guruh × {size} kishi", "raid", await db.val("SELECT MAX(created) FROM raids WHERE kind='adm'"), f"{n} × {size} kishi")
            await alert(cb, f"🥷 {n} ta guruh yo'lga chiqdi, kanalga e'lon ketdi." + (f" (Faqat {n} ta mos to'da topildi)" if n < groups else "") if n
                        else "Mos to'da topilmadi: kamida 2 ta ko'chasi bor va hozir bezorilar hujumida bo'lmagan to'da kerak.")
    act = await db.all("SELECT r.*, p.gang, t.name FROM raids r JOIN players p ON p.user_id=r.target JOIN territories t ON t.id=r.territory_id "
                       "WHERE r.kind='adm' AND r.done=0 ORDER BY r.id LIMIT 20")
    now_ = game.now()
    state = lambda r: (f"yo'lda, {game.left(max(60, r['arrive_at'] - now_))}" if r["stage"] == "go" else f"jang, {game.left(max(60, r['until'] - now_))}" if r["stage"] == "clash"
                       else f"egallagan, {game.left(max(60, r['hold_until'] - now_))} qoldi")
    text = ("🥷 <b>Mayda bezorilar yuborish</b>\n\n"
            f"👥 Har guruhda: <b>{size}</b> kishi\n🎯 Guruhlar: <b>{groups}</b> ta (har biri alohida to'daga)\n\n"
            f"Kuch bo'yicha eng yuqori to'dalar orasidan tanlanadi. Kanalga «Botga o'tish» tugmali e'lon chiqadi, {raiders.ATTACK_TRAVEL_MINUTES} daqiqada yetib borishadi.\n"
            f"• Qo'riqchi bo'lsa — jang. Yengilsa, sardorda yordam yuborishga {ROAM_HELP_MIN} daqiqa bo'ladi\n"
            f"• Qo'riqchi bo'lmasa — {ROAM_HOLD_H} soatdan keyin ko'cha egasiz qoladi\n• Don hududi, oxirgi ko'cha va yangilarga tegilmaydi"
            + ("\n\n<b>Hozir ko'chada:</b>\n" + "\n".join(f"• {esc(r['gang'])} — {esc(r['name'])}: {state(r)}" for r in act) if act else ""))
    b = lambda label, s, g: (label, f"adm_raid:{max(1, min(ROAM_MAX_SIZE, s))}:{max(1, min(ROAM_MAX_GROUPS, g))}")
    rows = [[(f"👥 {k:+d}", b("", size + k, groups)[1]) for k in (-10, -1, 1, 10)], [(f"👥 {k}", b("", k, groups)[1]) for k in (5, 15, 30, 50, 100)],
            [(f"🎯 {k:+d}", b("", size, groups + k)[1]) for k in (-5, -1, 1, 5)],
            [(f"🚀 Yuborish: {groups} × {size} kishi", f"adm_raid:{size}:{groups}:{_raid_n}")]]
    if act:
        rows.append([("↩️ Hammasini qaytarib olish", "adm_raidx")])
    await show(cb, text, rows + [[("🏴 Qamal", "adm_qm"), ("🛠 Admin panel", "adm")]])


@router.callback_query(F.data == "adm_raidx")
async def cb_raid_off(cb: CallbackQuery):
    n = await raiders.call_off()
    if n:
        await log(cb.from_user.id, f"Mayda bezorilar qaytarildi: {n} guruh", "raid", "", f"qaytardi: {n}")
    await alert(cb, f"↩️ {n} ta guruh qaytarildi." if n else "Ko'chada bezorilar yo'q.")
    await home(cb, "ev")


@router.callback_query(F.data.regexp(r"^adm_uch(:[01])?$"))
async def cb_stroll(cb: CallbackQuery):
    """🚶 Uchlik shaharda: boshlash (1), to'xtatish (0)."""
    act, on = cb.data[8:], await stroll.now_on()
    if act == "1" and not on:
        why = await stroll.begin(cb.bot)
        if not why:
            await log(cb.from_user.id, "Uchlik shaharga chiqdi", "uch", (await stroll.now_on())["end"], "chiqardi")
        await alert(cb, why or f"Uchlik {STROLL_MIN} daqiqaga shaharga chiqdi, guruhga xabar ketdi.")
    elif act == "0" and on:
        await stroll.finish(cb.bot, on)
        await log(cb.from_user.id, "Uchlik shahardan chiqarildi", "uch", "", "qaytardi")
    on = await stroll.now_on()
    text = (f"🚶 <b>Uchlik shaharda</b>\n\nHar {STROLL_EVERY} daqiqada bitta to'daning personaji bilan mushtlashadi. Bitta to'daga ikki marta tegmaydi.\n"
            f"• 🤕 Personaj {STROLL_REST_H} soat dam oladi\n• 📉 {STROLL_WEAK_DAYS} kun ko'rsatkichlari −{round(STROLL_WEAK * 100)}%\n• Odam, pul va ko'chaga tegilmaydi\n"
            "• Hammasi guruhga hikoya bo'lib chiqadi, kanalga chiqmaydi\n\n"
            + (f"🟢 Hozir ko'chada: yana {game.left(max(60, on['end'] - game.now()))}\n🥊 Mushtlashgani: {len(on['log'])} ta to'da" if on else "⚪️ Hozir shaharda emas"))
    await show(cb, text, [[("⏹ To'xtatish", "adm_uch:0"), ("🔄 Yangilash", "adm_uch")] if on else [(f"▶️ {STROLL_MIN} daqiqaga chiqarish", "adm_uch:1")], [("🛠 Admin panel", "adm")]])


@router.callback_query(F.data == "adm_home")
async def cb_home(cb: CallbackQuery):
    n = await game.grant_all_homeless(cb.bot, "🏠 Admin sizga ko'cha berdi!")
    if n:
        await log(cb.from_user.id, f"Hududsizlarga ko'cha: {n} ta", "land", "", f"hududsizlarga {n} ta")
    await alert(cb, f"✅ {n} ta hududsiz to'daga bittadan ko'cha berildi." if n else "Hududsiz o'yinchi yo'q.")
    await home(cb, "pl")


# ------------------------------------------------------------------ hammaga sovg'a
GIFT_STEPS, GIFT_MOST = (100, 500, 1000), 99999
GIFT_TO = {"a": ("👥 Hammaga", "banned=0"), "w": ("🟢 Faollarga", "banned=0 AND last_seen>{t}")}
_gift = {"yuan": 300, "food": 200, "to": "a", "n": game.now() % 10**6}      # qoralama; n — ikki marta bosilsa, ikki marta berilmaydi


def gift_where() -> str:
    return GIFT_TO[_gift["to"]][1].format(t=game.now() - 7 * 86400)


async def gift_view() -> tuple:
    n = await db.val(f"SELECT COUNT(*) FROM players WHERE {gift_where()}")
    rows = [[(f"{icon} {s:+d}".replace("-", "−"), f"adm_gift:{k}:{s}") for s in (-GIFT_STEPS[0], *GIFT_STEPS)] for k, icon in (("y", "💴"), ("f", "🍙"))]
    return (f"🎁 <b>Hammaga sovg'a</b>\n\n💴 Yuan: <b>{game.num(_gift['yuan'])}</b>\n🍙 Oziq: <b>{game.num(_gift['food'])}</b>\n🎯 Kimga: <b>{GIFT_TO[_gift['to']][0]}</b>{' (7 kunda kirganlar)' if _gift['to'] == 'w' else ''} — {n} kishi\n\n"
            f"Jami chiqadi: {game.money(_gift['yuan'] * n)} va {game.food_str(_gift['food'] * n)}\n\n"
            "Aniq son kerak bo'lsa, yozib yuboring: <code>300 200</code> (yuan oziq). Kanalga e'lon chiqadi, har biriga shaxsiy xabar boradi.",
            rows + [[(("• " if _gift["to"] == k else "") + t, f"adm_gift:to:{k}") for k, (t, _) in GIFT_TO.items()],
                    *([[(f"🎁 Berish: {n} kishiga", f"adm_gift:go:{_gift['n']}")]] if n and (_gift["yuan"] or _gift["food"]) else []), [("🛠 Admin panel", "adm")]])


@router.callback_query(owner, F.data.regexp(r"^adm_gift(:([yf]:-?\d{1,5}|to:[aw]|go:\d{1,7}))?$"))
async def cb_gift(cb: CallbackQuery, state: FSMContext):
    _, act, arg = (cb.data.split(":") + ["", ""])[:3]
    if act in ("y", "f"):
        k = {"y": "yuan", "f": "food"}[act]
        _gift[k] = max(0, min(GIFT_MOST, _gift[k] + int(arg)))
    elif act == "to":
        _gift["to"] = arg
    elif act == "go":
        y, f = _gift["yuan"], _gift["food"]
        if int(arg) != _gift["n"] or not (y or f):
            await alert(cb, "Bu sovg'a allaqachon berilgan.")
        else:
            _gift["n"] += 1
            who = [r["user_id"] for r in await db.all(f"SELECT user_id FROM players WHERE {gift_where()}")]
            await db.run(f"UPDATE players SET yuan=yuan+?, food=food+? WHERE {gift_where()}", y, f)
            await log(cb.from_user.id, f"Hammaga sovg'a: {y} ¥, {f} oziq ({len(who)} kishi)")
            got = " va ".join([game.money(y)] * bool(y) + [game.food_str(f)] * bool(f))
            text = f"🎁 <b>Admindan {'hammaga' if _gift['to'] == 'a' else 'faol o‘yinchilarga'} sovg'a!</b>\n\n+{got}".replace("‘", "'")
            await news.post(cb.bot, text)
            for u in who:
                await msg_.notify(cb.bot, u, text)
            await state.clear()
            await alert(cb, f"✅ {len(who)} ta o'yinchiga berildi: {got}.")
            await home(cb, "ad")
            return
    await state.set_state(Admin.gift)
    await show(cb, *await gift_view())


@router.message(owner, Admin.gift, F.text, ~F.text.startswith("/"))
async def msg_gift(msg: Message):
    m = re.fullmatch(r"([0-9]{1,5})\s+([0-9]{1,5})", msg.text.strip())
    if not m:
        await msg.answer("❗ Ikkita son yozing: <code>yuan oziq</code>, masalan <code>300 200</code>", reply_markup=ADM_BACK)
        return
    _gift.update(yuan=int(m[1]), food=int(m[2]))
    text, rows = await gift_view()
    await msg.answer(text, reply_markup=kb(rows))


# ------------------------------------------------------------------ sozlama
@router.callback_query(owner, F.data == "adm_maint")
async def cb_maint(cb: CallbackQuery):
    on = await db.get_setting("maintenance") == "1"
    await db.set_setting("maintenance", "0" if on else "1")
    await log(cb.from_user.id, f"Texnik ishlar rejimi: {'o‘chirildi' if on else 'yoqildi'}".replace("‘", "'"))
    await show(cb, *await section("set"))


@router.callback_query(owner, F.data == "adm_flash")
async def cb_flash(cb: CallbackQuery):
    on = await flash.toggle()
    await log(cb.from_user.id, f"Tugma effekti {'yoqildi' if on else 'o‘chirildi'}".replace("‘", "'"))
    await show(cb, *await section("set"))


@router.callback_query(owner, F.data == "adm_clash")
async def cb_clash(cb: CallbackQuery):
    on = await clash.toggle()
    await log(cb.from_user.id, f"Jonli jang xabari {'yoqildi' if on else 'o‘chirildi'}".replace("‘", "'"))
    await show(cb, *await section("set"))


@router.callback_query(owner, F.data.regexp(r"^adm_log(:\d{1,5}(:\d{1,15})?)?$"))
async def cb_log(cb: CallbackQuery):
    """adm_log:<bet>[:<admin>] — qaysi admin nima qilgani, yangilari tepada."""
    n, _, who = (cb.data[8:] or "0").partition(":")
    who, per = int(who or 0), 15
    all_ = await db.val("SELECT COUNT(*) FROM admin_log WHERE ?=0 OR admin_id=?", who, who)
    n = max(0, min(int(n), (all_ - 1) // per))
    rows = await db.all("SELECT * FROM admin_log WHERE ?=0 OR admin_id=? ORDER BY id DESC LIMIT ? OFFSET ?", who, who, per, n * per)
    people = {r["admin_id"]: r["name"] or str(r["admin_id"]) for r in await db.all("SELECT l.admin_id, p.name, MAX(l.id) m FROM admin_log l LEFT JOIN players p ON p.user_id=l.admin_id GROUP BY l.admin_id ORDER BY m DESC LIMIT 8")}
    name = lambda u: ("👑 " if u in ADMIN_IDS else "👮 ") + esc(people.get(u, u))
    text, day = f"📜 <b>Admin jurnali</b> — {all_} ta yozuv\n", ""
    for r in rows:
        at = progress.local(r["created"])
        if f"{at:%d.%m.%Y}" != day:
            day = f"{at:%d.%m.%Y}"
            text += f"\n<b>{day}</b>\n"
        text += f"{at:%H:%M} {esc(r['text'][:140])}" + ("" if who else f" — {name(r['admin_id'])}") + "\n"
    go = lambda m, u=who: f"adm_log:{m}" + (f":{u}" if u else "")
    nav = ([("◀️", go(n - 1))] if n else []) + ([("▶️", go(n + 1))] if (n + 1) * per < all_ else [])
    await show(cb, text if rows else "📜 <b>Admin jurnali</b>\n\nHozircha bo'sh.",
               [nav] + (grid([(("• " if not who else "") + "Hammasi", go(0, 0))] + [(cut(("• " if u == who else "") + ("👑 " if u in ADMIN_IDS else "👮 ") + str(people[u]), 3), go(0, u)) for u in people]) if len(people) > 1 else []) + [[("🛠 Admin panel", "adm")]])


async def send_backup(bot, chat_id, caption):
    path = os.path.join(tempfile.gettempdir(), f"tokyo-{progress.local().strftime('%Y%m%d-%H%M%S')}.db")
    await db.backup(path)
    try:
        await bot.send_document(chat_id, FSInputFile(path), caption=caption)
    finally:
        os.remove(path)


@router.callback_query(owner, F.data == "adm_backup")
async def cb_backup(cb: CallbackQuery):
    await toast(cb, "💾 Nusxa tayyorlanmoqda...")
    # faqat admin bilan shaxsiy chatga — ichida o'yinchilar ma'lumoti bor
    await send_backup(cb.bot, cb.from_user.id, "💾 Baza nusxasi. Tiklash: serverda botni to'xtating, faylni tokyo.db nomi bilan "
                                               "qo'ying (tokyo.db-wal va tokyo.db-shm bo'lsa, o'chiring) va botni yoqing.")
    await log(cb.from_user.id, "Baza nusxasi olindi")
