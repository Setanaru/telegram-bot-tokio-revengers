"""Admin panel: urush, voqealar, o'yinchi kartasi, promokod, sovg'a, statistika, nusxa, mavsum."""
import html
import os
import re
import tempfile

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from .. import bank, boss, clash, db, demote, discount, festival, flash, game, girls, heroes, news, progress, raiders, season, staff, stroll, warplan, world
from .. import msg as msg_
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import BACK, Admin, alert, cut, grid, kb, show, toast

router = Router()
router.message.filter(F.from_user.id.in_(ADMIN_IDS))
router.callback_query.filter(F.from_user.id.in_(ADMIN_IDS))
esc = lambda s: html.escape(str(s), quote=False)
ADM_BACK = kb([[("🛠 Admin panel", "adm")]])


async def log(admin_id, text):
    await db.run("INSERT INTO admin_log(admin_id, text, created) VALUES(?,?,?)", admin_id, text, game.now())


# bo'lim -> (tugma, qisqa tavsif). Ichidagi sahifalar qaysi bo'limga qaytishi: ui.PARENT
SECTIONS = {"ev": ("⚔️ Urush va voqealar", "urush, bosqin, Kisaki, festival, x2, Don"), "pl": ("👥 O'yinchilar", "qidirish, pul va sovg'a berish, ko'chalar"),
            "pay": ("💎 To'lovlar", "to'lovlar, VIP pack, chegirma"), "ad": ("📢 E'lonlar", "xabar, yangiliklar, quiz, promokod"),
            "mon": ("📡 Kuzatuv", "real-time, statistika, mavsum kitobi, baza"), "set": ("⚙️ Sozlamalar", "obuna, bezak, yordamchilar, texnik ish, mavsum")}


def war_buttons(on) -> list:
    return [("🕊 Urushni to'xtatish", "adm_war:0")] if on else [("🔥 1 soat", "adm_war:1"), ("🔥 2 soat", "adm_war:2"), ("🔥 3 soat", "adm_war:3")]


async def war_line(on) -> str:
    until = int(await db.get_setting("war_until", 0) or 0)
    return f"⚔️ Urush: {'🔥 OCHIQ' if on else '🕊 yopiq'}" + (f" — {game.left(until - game.now())} qoldi" if on and until else "")


async def panel():
    """Bosh sahifa: eng muhim holat, urush tugmasi va bo'limlar."""
    on, sale = await game.war_enabled(), await discount.active()
    pend = await db.val("SELECT COUNT(*) FROM orders WHERE status='pending'")
    online = await db.val("SELECT COUNT(*) FROM players WHERE last_seen>?", game.now() - 900)
    sig = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
    text = (f"🛠 <b>Admin panel</b>\n\n{await war_line(on)}\n🟢 Oxirgi 15 daqiqada: {online} o'yinchi\n🧾 Tasdiq kutayotgan to'lovlar: {pend}\n"
            f"🚨 Ochiq signallar: {sig or 'yo`q ✅'}\n" + (f"🏷 Chegirma: −{sale['pct']}%\n" if sale else "")
            + ("🔧 <b>TEXNIK ISHLAR REJIMI YONIQ</b> — o'yinchilar kira olmaydi\n" if await db.get_setting("maintenance") == "1" else "")
            + "\n" + "\n".join(f"<b>{t}</b> — {about}" for t, about in SECTIONS.values()))
    mark = {"pay": f" ({pend})" if pend else "", "mon": f" 🚨{sig}" if sig else ""}
    btn = [("⚔️ Voqealar" if k == "ev" else t + mark.get(k, ""), f"adm_g:{k}") for k, (t, _) in SECTIONS.items()]
    return text, [war_buttons(on)] + ([[(f"🧾 To'lovni tasdiqlash ({pend})", "adm_orders")]] if pend else []) + [btn[i:i + 2] for i in range(0, len(btn), 2)] + [[BACK]]


async def section(k) -> tuple:
    """Admin panelning bitta bo'limi."""
    lines, rows, last = [], [], ("⬅️ Admin panel", "adm")
    onoff = lambda x: "✅" if x else "⏸"
    if k == "ev":
        on, hq = await game.war_enabled(), await game.get_hq()
        x2 = int(await db.get_setting("x2_until", 0) or 0) - game.now()
        don, held = await game.get_player(hq["owner_id"]) if hq["owner_id"] else None, game.garrison(hq)
        lines = [await war_line(on), f"🗓 Keyingi urush: {await warplan.next_line() or 'rejalashtirilmagan'}",
                 f"💥 x2 daromad: {game.left(x2) + ' qoldi' if x2 > 0 else 'o`chiq'}", f"🏮 Festivallar: {'yoniq' if await festival.enabled() else 'o`chiq'}",
                 f"🎩 Don: {esc(don['gang']) if don else esc(held['don']) + ' (bosib olgan)' if held else 'yo`q'}"]
        rows = [war_buttons(on)]
        btn = ([] if on else [("🔥 Cheksiz", "adm_war:99")]) + [("🎬 Mavsum taqvimi", "adm_ssn"), ("🗓 Urush jadvali", "adm_sched"), ("💥 x2", "adm_x2"), ("🎰 Kazino", "adm_cz"), ("🚨 Bosqin", "adm_inv"), ("🥷 Bezorilar", "adm_raid"), ("🐍 Kisaki", "adm_kis"), ("🚶 Uchlik", "adm_uch"),
                                                                 ("🏮 Festival", "adm_fest"), ("🚫 Don olish", "adm_donx") if don else ("🎩 Yangi Don", "adm_don")]
    elif k == "pl":
        lines = [f"👥 Jami: {await db.val('SELECT COUNT(*) FROM players WHERE banned=0')} o'yinchi", f"🏙 Egasiz ochiq ko'chalar: {await game.open_count()}",
                 "\n🔎 O'yinchini topsangiz, kartasidan pul, odam, VIP berish, pasaytirish va bloklash mumkin."]
        btn = [("🔎 O'yinchi", "adm_find"), ("👥 Ro'yxat", "adm_list:0"), ("📨 Takliflar", "adm_ref:0"), ("💴 Pul berish", "adm_give"), ("🎁 Hammaga sovg'a", "adm_gift"), ("🎮 O'yinli sovg'a", "adm_gw"),
               ("🏠 Hududsizga ko'cha", "adm_home"), ("🏙 Egasizlar", "adm_pool")]
    elif k == "pay":
        pend, sale = await db.val("SELECT COUNT(*) FROM orders WHERE status='pending'"), await discount.active()
        lines = [f"🧾 Tasdiq kutayotgan to'lovlar: {pend}", f"🏷 Chegirma: {'−' + str(sale['pct']) + '%' if sale else 'yo`q'}"]
        btn = [(f"🧾 To'lov ({pend})", "adm_orders"), ("💎 VIP pack", "adm_vip"), ("🏷 Chegirma", "adm_ds")]
    elif k == "ad":
        lines = ["📢 <b>Xabar</b> — hamma o'yinchiga shaxsiy", "📰 <b>Yangiliklar</b> — kanal va guruh postlari", "🧠 <b>Quiz</b> — guruhda savol-javob", "🎟 <b>Promokod</b> — bonusli kod"]
        btn = [("📢 Xabar", "adm_bc"), ("📰 Yangiliklar", "adm_news"), ("🧠 Quiz", "adm_quiz"), ("🎟 Promokod", "adm_promo")]
    elif k == "mon":
        sig = await db.val("SELECT COUNT(*) FROM signals WHERE done=0")
        lines = [f"🚨 Ochiq signallar: {sig or 'yo`q ✅'}", "\n📡 Real-time — o'yinda hozir nima bo'layotgani\n📖 Kitob — mavsum haqida o'zi yozilayotgan komiks\n📜 Tarix — qaysi admin nima qilgani\n💾 Baza — nusxasi shu chatga keladi"]
        rows = [[("📡 Real-time view game" + (f" — 🚨 {sig}" if sig else ""), "rt")]]
        btn = [("📊 Statistika", "adm_stats"), ("📖 Kitob", "adm_book"), ("📜 Tarix", "adm_log"), ("💾 Baza", "adm_backup")]
    else:
        maint = await db.get_setting("maintenance") == "1"
        lines = [f"🔵 Tugma effekti: {'yoniq' if flash.enabled else 'o`chiq'}", f"🔴 Jonli jang: {'yoniq' if clash.enabled else 'o`chiq'}",
                 "🔧 Texnik ishlar: " + ("<b>YONIQ</b> — o'yinchilar kira olmaydi" if maint else "o'chiq")]
        btn = [("📢 Obuna", "adm_subs"), ("🖼 Rasmlar", "adm_hp"), ("✨ Emoji", "adm_prem"), ("🎭 Belgilar", "adm_badge"), (f"🔵 Effekt {onoff(flash.enabled)}", "adm_flash"),
               (f"🔴 Jonli {onoff(clash.enabled)}", "adm_clash"), ("👮 Yordamchilar" + (f" ({len(staff.STAFF)})" if staff.STAFF else ""), "adm_st"),
               ("🔧 Texnik ❗" if maint else "🔧 Texnik ish", "adm_maint"), ("♻️ Mavsum", "adm_season"), ("♾ Cheksiz rejim", "adm_boss")]
    return f"<b>{SECTIONS[k][0]}</b>\n\n" + "\n".join(lines), rows + grid(btn) + [[last]]


@router.callback_query(F.data.in_({"adm_boss", "adm_boss:1", "adm_boss:0"}))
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


@router.callback_query(F.data.startswith("adm_g:"))
async def cb_section(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    k = cb.data[6:]
    await show(cb, *(await section(k) if k in SECTIONS else await panel()))


@router.message(Command("admin"))
async def cmd_admin(msg: Message, state: FSMContext):
    await state.clear()
    text, rows = await panel()
    await msg.answer(text, reply_markup=kb(rows))


@router.callback_query(F.data == "adm")
async def cb_adm(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    text, rows = await panel()
    await show(cb, text, rows)


@router.callback_query(F.data.startswith("adm_war:"))
async def cb_war_toggle(cb: CallbackQuery):
    h = int(cb.data[8:])
    if h:
        await world.start_war(cb.bot, 0 if h == 99 else h)
        await log(cb.from_user.id, "Urush boshlandi" + ("" if h == 99 else f" ({h} soat)"))
    else:
        await world.stop_war(cb.bot)
        await log(cb.from_user.id, "Urush to'xtatildi")
    await show(cb, *await panel())


@router.callback_query(F.data == "adm_x2")
async def cb_x2(cb: CallbackQuery):
    await show(cb, "💥 <b>x2 daromad voqeasi</b>\n\nBelgilangan vaqt davomida hamma hududlar ikki barobar yuan va oziq beradi. "
                   "Hammaga xabar boradi.",
               [[("2 soat", "adm_x2:2"), ("6 soat", "adm_x2:6"), ("24 soat", "adm_x2:24")], [("⛔ To'xtatish", "adm_x2:0"), ("🛠 Admin panel", "adm")]])


@router.callback_query(F.data.startswith("adm_x2:"))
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
    await log(cb.from_user.id, f"x2 daromad: {h} soat" if h else "x2 daromad to'xtatildi")
    await show(cb, *await section("ev"))


@router.callback_query(F.data == "adm_don")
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


@router.callback_query(F.data == "adm_donx")
async def cb_don_revoke_ask(cb: CallbackQuery):
    hq = await game.get_hq()
    if not hq["owner_id"]:
        await alert(cb, "Hozir Don yo'q.")
        return
    p = await game.get_player(hq["owner_id"])
    await show(cb, f"🚫 <b>{esc(p['gang']) if p else '?'}</b> dan Donlik olib tashlansinmi?\n\n"
                   "Taxt bo'sh qoladi va bir muddatdan keyin qaytadan tanlanadi (Don kechikishi).",
               [[("✅ Ha, olib tashlash", "adm_donx2"), ("❌ Yo'q", "adm")]])


@router.callback_query(F.data == "adm_donx2")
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
            await log(cb.from_user.id, f"Egasiz ko'chalar soni: {old} → {n}")
    await show(cb, *await pool_view())


@router.callback_query(F.data.regexp(r"^adm_pt:[0-4]:-?\d{1,2}:\d{1,2}$"))
async def cb_pool_tier(cb: CallbackQuery):
    tier, n, step = map(int, cb.data[7:].split(":"))
    if step not in POOL_STEPS or abs(n) not in (0, step):
        return
    if tier and n:
        done = await game.change_tier_pool(tier, n)
        if done:
            await log(cb.from_user.id, f"Egasiz ko'chalar, {tier}-toifa: {done:+d}")
        if done != n:
            await alert(cb, (f"Faqat {abs(done)} tasi {'ochildi' if n > 0 else 'yopildi'}. " if done else "") + (
                f"Ochiq ko'chalar ko'pi bilan {FREE_POOL_MAX} ta bo'ladi." if n > 0 else "Bu toifada yopadigan boshqa ko'cha yo'q (hujum ketayotgani yopilmaydi)."))
    await show(cb, *await pool_view(step))


@router.callback_query(F.data.in_({"adm_fest", "adm_fest:sw", "adm_fest:post"}))
async def cb_fest(cb: CallbackQuery):
    if cb.data.endswith("sw"):
        on = await festival.enabled()
        await db.set_setting("fest_on", "0" if on else "1")
        await log(cb.from_user.id, f"Festivallar {'o`chirildi' if on else 'yoqildi'}")
    slot = await festival.active()
    if cb.data.endswith("post"):
        if slot:
            await festival.announce(cb.bot, slot)
            await alert(cb, "✅ E'lon kanalga yuborildi.")
        else:
            await alert(cb, "Hozir festival vaqti emas.")
    on = await festival.enabled()
    n = await db.val("SELECT COUNT(*) FROM claims WHERE key LIKE ?", f"d:{progress.day_key()}:fest:%")
    await show(cb, f"🏮 <b>Festivallar</b> — {'yoniq ✅' if on else 'o`chiq ⏸'}\n\nHar kuni kanalda «Qatnashish» tugmasi bilan e'lon chiqadi:\n\n"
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
                await log(cb.from_user.id, f"Mayda bezorilar: {n} guruh × {size} kishi")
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
    await show(cb, text, rows + [[("🛠 Admin panel", "adm")]])


@router.callback_query(F.data == "adm_raidx")
async def cb_raid_off(cb: CallbackQuery):
    n = await raiders.call_off()
    if n:
        await log(cb.from_user.id, f"Mayda bezorilar qaytarildi: {n} guruh")
    await alert(cb, f"↩️ {n} ta guruh qaytarildi." if n else "Ko'chada bezorilar yo'q.")
    await show(cb, *await section("ev"))


@router.callback_query(F.data.regexp(r"^adm_uch(:[01])?$"))
async def cb_stroll(cb: CallbackQuery):
    """🚶 Uchlik shaharda: boshlash (1), to'xtatish (0)."""
    act, on = cb.data[8:], await stroll.now_on()
    if act == "1" and not on:
        why = await stroll.begin(cb.bot)
        if not why:
            await log(cb.from_user.id, "Uchlik shaharga chiqdi")
        await alert(cb, why or f"Uchlik {STROLL_MIN} daqiqaga shaharga chiqdi, guruhga xabar ketdi.")
    elif act == "0" and on:
        await stroll.finish(cb.bot, on)
        await log(cb.from_user.id, "Uchlik shahardan chiqarildi")
    on = await stroll.now_on()
    text = (f"🚶 <b>Uchlik shaharda</b>\n\nHar {STROLL_EVERY} daqiqada bitta to'daning personaji bilan mushtlashadi. Bitta to'daga ikki marta tegmaydi.\n"
            f"• 🤕 Personaj {STROLL_REST_H} soat dam oladi\n• 📉 {STROLL_WEAK_DAYS} kun ko'rsatkichlari −{round(STROLL_WEAK * 100)}%\n• Odam, pul va ko'chaga tegilmaydi\n"
            "• Hammasi guruhga hikoya bo'lib chiqadi, kanalga chiqmaydi\n\n"
            + (f"🟢 Hozir ko'chada: yana {game.left(max(60, on['end'] - game.now()))}\n🥊 Mushtlashgani: {len(on['log'])} ta to'da" if on else "⚪️ Hozir shaharda emas"))
    await show(cb, text, [[("⏹ To'xtatish", "adm_uch:0"), ("🔄 Yangilash", "adm_uch")] if on else [(f"▶️ {STROLL_MIN} daqiqaga chiqarish", "adm_uch:1")], [("🛠 Admin panel", "adm")]])


@router.callback_query(F.data == "adm_home")
async def cb_home(cb: CallbackQuery):
    n = await game.grant_all_homeless(cb.bot, "🏠 Admin sizga ko'cha berdi!")
    await log(cb.from_user.id, f"Hududsizlarga ko'cha: {n} ta")
    await alert(cb, f"✅ {n} ta hududsiz to'daga bittadan ko'cha berildi." if n else "Hududsiz o'yinchi yo'q.")
    await show(cb, *await section("pl"))


@router.callback_query(F.data == "adm_maint")
async def cb_maint(cb: CallbackQuery):
    on = await db.get_setting("maintenance") == "1"
    await db.set_setting("maintenance", "0" if on else "1")
    await log(cb.from_user.id, f"Texnik ishlar rejimi: {'o`chirildi' if on else 'yoqildi'}")
    await show(cb, *await section("set"))


@router.callback_query(F.data == "adm_flash")
async def cb_flash(cb: CallbackQuery):
    on = await flash.toggle()
    await log(cb.from_user.id, f"Tugma effekti {'yoqildi' if on else 'o`chirildi'}")
    await show(cb, *await section("set"))


@router.callback_query(F.data == "adm_clash")
async def cb_clash(cb: CallbackQuery):
    on = await clash.toggle()
    await log(cb.from_user.id, f"Jonli jang xabari {'yoqildi' if on else 'o`chirildi'}")
    await show(cb, *await section("set"))


@router.callback_query(F.data == "adm_log")
async def cb_log(cb: CallbackQuery):
    rows = await db.all("SELECT * FROM admin_log ORDER BY id DESC LIMIT 20")
    lines = [f"• {progress.local(r['created']).strftime('%d.%m %H:%M')} — {esc(r['text'][:120])} (<code>{r['admin_id']}</code>)" for r in rows]
    await show(cb, "📜 <b>Oxirgi admin amallari</b>\n\n" + ("\n".join(lines) or "Hozircha bo'sh."), [[("🛠 Admin panel", "adm")]])


async def send_backup(bot, chat_id, caption):
    path = os.path.join(tempfile.gettempdir(), f"tokyo-{progress.local().strftime('%Y%m%d-%H%M%S')}.db")
    await db.backup(path)
    try:
        await bot.send_document(chat_id, FSInputFile(path), caption=caption)
    finally:
        os.remove(path)


@router.callback_query(F.data == "adm_backup")
async def cb_backup(cb: CallbackQuery):
    await toast(cb, "💾 Nusxa tayyorlanmoqda...")
    # faqat admin bilan shaxsiy chatga — ichida o'yinchilar ma'lumoti bor
    await send_backup(cb.bot, cb.from_user.id, "💾 Baza nusxasi. Tiklash: serverda botni to'xtating, faylni tokyo.db nomi bilan "
                                               "qo'ying (tokyo.db-wal va tokyo.db-shm bo'lsa, o'chiring) va botni yoqing.")
    await log(cb.from_user.id, "Baza nusxasi olindi")


PROMPTS = {
    "adm_give": (Admin.give, "💴 Format: <code>ID summa</code> yoki <code>To'da_nomi summa</code>\nMasalan: <code>123456789 5000</code>"),
    "adm_find": (Admin.find, "🔎 O'yinchi ID raqami, @username, ismi yoki to'da nomini (bir qismini) yozing:"),
    "adm_gift": (Admin.gift, "🎁 Hammaga sovg'a. Format: <code>yuan oziq</code>\nMasalan: <code>300 200</code>"),
    "adm_season": (Admin.season, "♻️ <b>Mavsum</b>\n\n🗓 Tugash muddatini belgilash uchun kun sonini yozing (masalan <code>30</code>) — "
                                 "o'yinchilar sanoqni ko'radi. Muddat tugaganda top 10 o'zi aniqlanib e'lon qilinadi, lekin hech narsa o'chmaydi: yangi mavsumni siz boshlaysiz.\n\n"
                                 "🏁 <b>Hozir yakunlash:</b> top, Don va rekordlar chempionlar tarixiga yoziladi, keyin hammaning puli, odamlari, bikelari, hududlari va darajasi "
                                 "noldan boshlanadi. Saqlanadi: chempionlar, ism, to'da nomi, VIP muddati, medallar, to'lovlar tarixi.\n"
                                 "Avval bazaning nusxasi sizga yuboriladi.\n\n⚠️ Rozi bo'lsangiz <code>MAVSUM</code> deb yozing:"),
    "adm_vip": (Admin.vip, "💎 Format: <code>ID pack</code> yoki <code>To'da_nomi pack</code>\n"
                           f"Packlar: {', '.join(VIP_PACKS)}\nMasalan: <code>Shamol oltin</code> (to'lovsiz sovg'a)"),
}


@router.callback_query(F.data.in_(PROMPTS.keys()))
async def cb_prompt(cb: CallbackQuery, state: FSMContext):
    st, text = PROMPTS[cb.data]
    await state.set_state(st)
    await show(cb, text, [[("❌ Bekor qilish", "adm")]])


async def find_player(s: str):
    s = s.strip()
    if re.fullmatch(r"-?[0-9]{1,15}", s):
        p = await game.get_player(int(s))
        if p:
            return p
    return await game.get_player_by_gang(s)


@router.message(Admin.give, F.text, ~F.text.startswith("/"))
async def msg_give(msg: Message, state: FSMContext):
    who, _, amount = msg.text.strip().rpartition(" ")
    if not who or not re.fullmatch(r"-?[0-9]{1,9}", amount):
        await msg.answer("❗ Format: <code>ID summa</code>", reply_markup=ADM_BACK)
        return
    p = await find_player(who)
    if not p:
        await msg.answer("❗ O'yinchi topilmadi.", reply_markup=ADM_BACK)
        return
    await state.clear()
    await give(msg.bot, msg.from_user.id, p, "yuan", int(amount))
    await msg.answer(f"✅ {esc(p['gang'])} to'dasiga {game.money(int(amount))} berildi.", reply_markup=ADM_BACK)


# ------------------------------------------------------------------ o'yinchi kartasi
NAMES = {"yuan": "¥", "food": "🍙 oziq"}


async def give(bot, admin_id, p, what, n):
    """Yuan yoki oziq beradi/oladi. Hech qachon manfiyga tushirmaydi. yuan/food nomlari koddan keladi."""
    assert what in NAMES
    await db.run(f"UPDATE players SET {what}=MAX(0, {what}+?) WHERE user_id=?", n, p["user_id"])
    await log(admin_id, f"{p['gang']}: {n:+d} {NAMES[what]}")
    await game.notify(bot, p["user_id"], f"🎁 Admin sizga {n} {NAMES[what]} berdi!" if n > 0
                      else f"ℹ️ Admin hisobingizdan {-n} {NAMES[what]} yechdi.")


UNIT_STEPS = (1, 10, 50)


async def give_units(bot, admin_id, p, u, n):
    await game.add_members(p["user_id"], u, n)
    await log(admin_id, f"{p['gang']}: +{n} {UNITS[u]['name']}")
    await game.notify(bot, p["user_id"], f"🎁 Admin to'dangizga {game.num(n)} ta {UNITS[u]['emoji']} {UNITS[u]['name']} berdi!")


async def units_view(p):
    uid = p["user_id"]
    have = {r["type"]: r["c"] for r in await db.all("SELECT type, COUNT(*) c FROM members WHERE owner_id=? GROUP BY type", uid)}
    text = (f"👥 <b>{esc(p['gang'])}</b>ga odam berish\n\nHozir to'dasida:\n"
            + "\n".join(f"{UNITS[u]['emoji']} {UNITS[u]['name']}: <b>{game.num(have.get(u, 0))}</b>" for u in UNIT_ORDER)
            + f"\n\nJami: <b>{game.num(sum(have.values()))}</b> kishi\n✍️ — istagan sonni o'zingiz yozasiz. Berilganlar uyiga keladi, o'yinchiga xabar boradi.")
    rows = [[(f"{UNITS[u]['emoji']} +{n}", f"ap:{uid}:un-{u}-{n}") for n in UNIT_STEPS] + [(f"✍️ {UNITS[u]['emoji']}", f"ap:{uid}:un-{u}-w")] for u in UNIT_ORDER]
    return text, rows + [[("⬅️ Kartaga qaytish", f"ap:{uid}:view"), ("🛠 Admin panel", "adm")]]


async def card(uid):
    from .menu import status_text
    p = await game.get_player(uid)
    if not p:
        return "O'yinchi topilmadi.", [[("🛠 Admin panel", "adm")]]
    paid = await db.val("SELECT COALESCE(SUM(price),0) FROM orders WHERE user_id=? AND status='approved'", uid)
    text = (await status_text(uid) + f"\n\n🆔 <code>{uid}</code>" + (f"  @{esc(p['username'])}" if p["username"] else "")
            + f"\n🔐 Safe: {game.money(p['safe'])}   📦 Ombor: {game.food_str(p['stock'])}   🥷 Josus: {p['spy_pass']}   💳 Qarz: {game.money((await bank.get(uid, 'loan') or {'due': 0})['due'])}"
            + f"\n📅 Qo'shilgan: {progress.local(p['created']).strftime('%d.%m.%Y')}\n"
              f"🕒 Oxirgi faollik: {game.left(game.now() - p['last_seen'])} oldin\n💎 To'lagan: {paid} so'm"
            + ("\n⛔ <b>BLOKLANGAN</b>" if p["banned"] else ""))
    a = lambda act: f"ap:{uid}:{act}"
    rows = [[("+500 ¥", a("y500")), ("+2000 ¥", a("y2000")), ("+500 🍙", a("f500"))],
            [("✍️ Miqdor", a("amt")), ("👥 Odam +", a("un")), ("🏙 Ko'cha +", a("street"))],
            [("👑 VIP +7 kun", a("vip7")), ("✉️ Xabar", a("msg")), ("📡 Kuzatuv", f"rt:p:{uid}")],
            [("📉 Pasaytirish", a("dn-10")), ("♻️ Nolga qaytarish", a("reset"))],
            [("👥 Odam −", a("cut")), ("🚫 VIP olish", a("vip0")), ("✅ Blokni ol", a("unban")) if p["banned"] else ("🚫 Bloklash", a("ban"))],
            [("🔄 Yangilash", a("view")), ("🛠 Admin panel", "adm")]]
    return text, rows


@router.message(Admin.find, F.text, ~F.text.startswith("/"))
async def msg_find(msg: Message, state: FSMContext):
    q = msg.text.strip().lstrip("@")
    p = await find_player(q)
    if p:
        await state.clear()
        text, rows = await card(p["user_id"])
        await msg.answer(text, reply_markup=kb(rows))
        return
    like = "%" + q.replace("%", "").replace("_", "")[:30] + "%"
    found = await db.all("SELECT user_id, name, gang FROM players WHERE gang LIKE ? OR name LIKE ? OR username LIKE ? LIMIT 15",
                         like, like, like)
    await msg.answer(f"{len(found)} ta topildi:\n" + "\n".join(f"{i}. {esc(f['gang'])} ({esc(f['name'])})" for i, f in enumerate(found, 1)) if found
                     else "Hech kim topilmadi. Boshqacha yozib ko'ring:",
                     reply_markup=kb(grid([(cut(f"{i}. {f['gang']}"), f"ap:{f['user_id']}:view") for i, f in enumerate(found, 1)])
                                     + [[("🛠 Admin panel", "adm")]]))


@router.callback_query(F.data.startswith("adm_list:"))
async def cb_list(cb: CallbackQuery):
    page = max(0, int(cb.data[9:]))
    rows = await db.all("SELECT user_id, name, gang, last_seen, banned FROM players ORDER BY last_seen DESC LIMIT 11 OFFSET ?", page * 10)
    some = list(enumerate(rows[:10], page * 10 + 1))
    nav = ([("◀️", f"adm_list:{page - 1}")] if page else []) + ([("▶️", f"adm_list:{page + 1}")] if len(rows) > 10 else [])
    await show(cb, f"👥 <b>O'yinchilar</b> (oxirgi faollik bo'yicha), {page + 1}-bet\n\n"
               + "\n".join(f"{i}. {'⛔ ' if r['banned'] else ''}{esc(r['gang'])} ({esc(r['name'])}) — {game.left(game.now() - r['last_seen'])} oldin" for i, r in some),
               grid([(cut(f"{i}. {r['gang']}"), f"ap:{r['user_id']}:view") for i, r in some]) + [nav, [("🛠 Admin panel", "adm")]])


REF_SQL = ("SELECT r.inviter, i.name, i.gang, COUNT(*) link, COUNT(p.user_id) joined, SUM(r.rewarded) paid, COALESCE(SUM(p.banned=0 AND p.last_seen>=?),0) live "
           "FROM referrals r LEFT JOIN players p ON p.user_id=r.user_id LEFT JOIN players i ON i.user_id=r.inviter ")


@router.callback_query(F.data.regexp(r"^adm_ref:\d{1,6}$"))
async def cb_refs(cb: CallbackQuery):
    """Kim nechta do'st taklif qilgani."""
    since, all_ = game.now() - REF_ACTIVE_DAYS * 86400, await db.val("SELECT COUNT(DISTINCT inviter) FROM referrals") or 0
    page = min(int(cb.data[8:]), max(0, (all_ - 1) // 10))
    t = await db.one(REF_SQL, since)
    rows = await db.all(REF_SQL + "GROUP BY r.inviter ORDER BY joined DESC, link DESC, r.inviter LIMIT 10 OFFSET ?", since, page * 10)
    some = list(enumerate(rows, page * 10 + 1))
    text = "📨 <b>TAKLIFLAR</b>\n\n"
    if not some:
        text += "Hali hech kim do'st taklif qilmagan."
    else:
        text += (f"Taklif qilganlar: <b>{all_}</b>\n👥 Ro'yxatdan o'tgan do'stlar: <b>{t['joined']}</b>\n🟢 Faol: <b>{t['live']}</b> · 💤 Nofaol: <b>{t['joined'] - t['live']}</b>\n"
                 f"🔗 Kirib, ro'yxatdan o'tmagan: {t['link'] - t['joined']}\n🎁 Bonus berilgan: {t['paid']}\n\n"
                 + "\n".join(f"{i}. <b>{esc(r['gang'] or 'O`chgan')}</b> ({esc(r['name'] or r['inviter'])}) — 👥 {r['joined']} · 🟢 {r['live']} · 💤 {r['joined'] - r['live']}" for i, r in some)
                 + f"\n\n<i>🟢 faol — oxirgi {REF_ACTIVE_DAYS} kunda o'ynagan. Batafsil ko'rish uchun to'dani bosing.</i>")
    nav = ([("◀️", f"adm_ref:{page - 1}")] if page else []) + ([("▶️", f"adm_ref:{page + 1}")] if all_ > (page + 1) * 10 else [])
    await show(cb, text, grid([(cut(f"{i}. {r['gang'] or r['inviter']}"), f"adm_ref:{r['inviter']}:0") for i, r in some]) + [nav, [("⬅️ O'yinchilar", "adm_g:pl"), ("🛠 Admin panel", "adm")]])


@router.callback_query(F.data.regexp(r"^adm_ref:\d{1,15}:\d{1,6}$"))
async def cb_ref_of(cb: CallbackQuery):
    """Bitta o'yinchi taklif qilganlar: darajasi va faolligi."""
    uid, page = map(int, cb.data[8:].split(":"))
    since, who = game.now() - REF_ACTIVE_DAYS * 86400, await game.get_player(uid)
    t = await db.one(REF_SQL + "WHERE r.inviter=?", since, uid)
    page = min(page, max(0, (t["joined"] - 1) // 10))
    rows = await db.all("SELECT p.user_id, p.name, p.gang, p.xp, p.last_seen, p.banned, r.rewarded FROM referrals r JOIN players p ON p.user_id=r.user_id WHERE r.inviter=? "
                        "ORDER BY p.xp DESC, p.user_id LIMIT 10 OFFSET ?", uid, page * 10)
    some = list(enumerate(rows, page * 10 + 1))
    mark = lambda r: "⛔" if r["banned"] else "🟢" if r["last_seen"] >= since else "💤"
    text = (f"📨 <b>{esc(who['gang']) if who else uid}</b>{' (' + esc(who['name']) + ')' if who else ''} taklif qilganlar\n\n👥 Ro'yxatdan o'tgan: <b>{t['joined']}</b>\n🟢 Faol: <b>{t['live']}</b> · 💤 Nofaol: <b>{t['joined'] - t['live']}</b>\n"
            f"🔗 Kirib, ro'yxatdan o'tmagan: {t['link'] - t['joined']}\n🎁 Bonus olingan: {t['paid'] or 0} ta do'st uchun\n\n"
            + ("\n".join(f"{i}. {mark(r)} <b>{esc(r['gang'])}</b> ({esc(r['name'])}) — ⭐ {progress.level_of(r['xp'])}-daraja, {game.left(max(0, game.now() - r['last_seen']))} oldin{' 🎁' if r['rewarded'] else ''}" for i, r in some) or "Hali hech biri ro'yxatdan o'tmagan.")
            + "\n\n<i>🎁 — shu do'st uchun bonus berilgan, ⛔ — bloklangan</i>")
    nav = ([("◀️", f"adm_ref:{uid}:{page - 1}")] if page else []) + ([("▶️", f"adm_ref:{uid}:{page + 1}")] if t["joined"] > (page + 1) * 10 else [])
    await show(cb, text, grid([(cut(f"{i}. {r['gang']}"), f"ap:{r['user_id']}:view") for i, r in some]) + [nav, ([(cut(f"👤 {who['gang']}"), f"ap:{uid}:view")] if who else []) + [("⬅️ Takliflar", "adm_ref:0")]])


@router.callback_query(F.data.startswith("ap:"))
async def cb_card(cb: CallbackQuery, state: FSMContext):
    _, uid, act = cb.data.split(":")
    uid = int(uid)
    p = await game.get_player(uid)
    if not p:
        return
    await state.clear()
    me = cb.from_user.id
    if act in ("y500", "y2000", "f500"):
        await give(cb.bot, me, p, "yuan" if act[0] == "y" else "food", int(act[1:]))
    elif act in ("un", "unit"):
        await show(cb, *await units_view(p))
        return
    elif act.startswith("un-"):
        _, u, n = act.split("-")
        if u not in UNITS or n != "w" and n not in map(str, UNIT_STEPS):
            return
        if n == "w":
            await state.set_state(Admin.amount)
            await state.update_data(uid=uid, unit=u)
            await show(cb, f"{UNITS[u]['emoji']} <b>{esc(p['gang'])}</b>ga nechta {UNITS[u]['name']} berilsin?\n\nSonini yozing: 1 dan {game.num(QTY_MAX)} gacha.",
                       [[("❌ Bekor qilish", f"ap:{uid}:un")]])
            return
        await give_units(cb.bot, me, p, u, int(n))
        await show(cb, *await units_view(p))
        return
    elif act == "street":
        if await game.territory_count(uid) >= MAX_TERRITORIES:
            await alert(cb, "Hududlari to'la.")
            return
        t = await game.grant_street(uid)
        if not t:
            await alert(cb, "Bo'sh ko'cha topilmadi. Birozdan keyin urinib ko'ring.")
            return
        await log(me, f"{p['gang']}: ko'cha berildi — {game.tname(t)}")
        await game.notify(cb.bot, uid, f"🏙 Admin sizga <b>{esc(game.tfull(t))}</b>ni berdi!")
    elif act in ("vip7", "vip0"):
        until = act == "vip7"
        await (game.add_vip(uid, 7) if until else game.remove_vip(uid))
        await log(me, f"{p['gang']}: VIP {'+7 kun' if until else 'olib tashlandi'}")
        if until:
            await game.notify(cb.bot, uid, "👑 Admin sizga 7 kun VIP berdi!")
    elif act in ("ban", "unban"):           # ikki marta bosilsa ham teskarisiga aylanib ketmaydi
        if uid in ADMIN_IDS:
            await alert(cb, "Adminni bloklab bo'lmaydi.")
            return
        if await db.change("UPDATE players SET banned=? WHERE user_id=? AND banned!=?", act == "ban", uid, act == "ban"):
            if act == "ban" and uid in staff.STAFF:     # bloklangan odam yordamchi admin bo'lib qolmaydi
                await staff.put(uid, ())
            await log(me, f"{p['gang']}: {'bloklandi' if act == 'ban' else 'blokdan chiqarildi'}")
    elif act.startswith("dn-"):
        _, pct, *rest = act.split("-")
        pct = int(pct)
        if pct not in demote.PERCENTS:
            return
        if rest:
            what, stamp = rest
            if int(stamp) != demote.stamp(uid):
                await alert(cb, "Bu tugma eskirgan (pasaytirish allaqachon bajarilgan). Yangi sonlarni ko'rib, qayta bosing.")
            else:
                ch = await demote.apply(uid, pct, demote.PARTS if what == "a" else what)
                if ch:
                    await log(me, f"{p['gang']}: −{pct}% — " + ", ".join(f"{demote.PARTS[k].split()[0]}{x}→{y}" for k, (x, y) in ch.items()))
                    await game.notify(cb.bot, uid, f"📉 Admin to'dangiz ko'rsatkichlarini {pct}% pasaytirdi:\n\n" + demote.lines(ch))
                await alert(cb, f"✅ {p['gang']}: {pct}% pasaytirildi." if ch else "Pasaytiradigan narsa yo'q.")
        await show(cb, *await demote.view(uid, esc(p["gang"]), pct))
        return
    elif act == "reset":
        await show(cb, f"♻️ <b>{esc(p['gang'])}</b> noldan boshlasinmi?\n\n"
                       f"Obro', bikelar va mashg'ulot 0 bo'ladi; pul {START_YUAN} ¥, oziq {START_FOOD}, {START_MEMBERS} talaba va bitta yangi ko'cha bilan boshlaydi. Eski odamlari, personajlari va artefaktlari o'chadi, "
                       "hududlari bo'shab, egasiz ko'chaga aylanadi. Don bo'lsa, Donlik ham olinadi. "
                       "Ism, VIP va blok saqlanadi.",
                   [[("✅ Ha, nolga qaytarish", f"ap:{uid}:reset2")], [("❌ Yo'q", f"ap:{uid}:view")]])
        return
    elif act == "reset2":
        err = await reset_player(uid)
        if err:
            await alert(cb, err)
            return
        await log(me, f"{p['gang']}: nolga qaytarildi")
        await game.notify(cb.bot, uid, "♻️ Admin to'dangizni noldan boshlashga qaytardi. Omad!")
    elif act == "cut":
        await state.set_state(Admin.amount)
        await state.update_data(uid=uid, cut=True)
        await show(cb, f"👥 <b>{esc(p['gang'])}</b>dan nechta odam olinsin? Masalan: <code>odam 5</code>\n"
                       "Uydagi va qo'riqdagilar olinadi. Jangda yoki ishda turganlarga tegilmaydi.",
                   [[("❌ Bekor qilish", f"ap:{uid}:view")]])
        return
    elif act == "amt":
        await state.set_state(Admin.amount)
        await state.update_data(uid=uid)
        await show(cb, "✍️ Format: <code>yuan 1500</code> yoki <code>oziq -300</code> (minus — yechib olish)", [[("❌ Bekor qilish", f"ap:{uid}:view")]])
        return
    elif act == "msg":
        from .mail import begin
        await begin(cb, state, uid)
        return
    await show(cb, *await card(uid))


async def reset_player(uid) -> str:
    """Noldan boshlatadi. Xato matn qaytarsa — hech narsa o'zgarmaydi."""
    busy = await db.val("SELECT COUNT(*) FROM members WHERE owner_id=? AND status IN ('attack','border','mission') "
                        "AND (status!='attack' OR attack_id IN (SELECT id FROM attacks WHERE done=0))", uid)
    if busy:
        return "Bu to'daning odamlari jang, ish yoki chegarada. Ular qaytguncha nolga qaytarib bo'lmaydi."
    ts = game.now()
    p = await game.get_player(uid)
    if p["role"] == "qomondon":         # qo'mondonsiz qolgan kapitanlar yana mustaqil sardor
        await db.run("UPDATE players SET role='sardor', commander_id=NULL WHERE commander_id=? AND user_id!=?", uid, uid)
    for t in await game.territories_of(uid):
        await (game.dethrone() if t["special"] else game.free_territory(t["id"]))
    await db.run("DELETE FROM market WHERE seller=?", uid)
    await bank.wipe(uid)
    await db.run("DELETE FROM members WHERE owner_id=?", uid)
    from .. import invasion
    for inv in await invasion.undoable():       # bosqin keyin bekor qilinsa, nolga tushgan o'yinchiga eski odamlari qaytmasin
        rec = await invasion.record(inv)
        if rec and (uid in rec["yuan"] or uid in rec["xp"] or any(d[0] == uid for d in rec["dead"])):
            rec["dead"] = [d for d in rec["dead"] if d[0] != uid]
            rec["track"] = [x for x in rec["track"] if x[0] != uid]
            for k in ("yuan", "xp"):
                rec[k].pop(uid, None)
            await invasion.save(inv["id"], rec)
    await heroes.wipe(uid)
    await girls.wipe(uid)
    await db.run("UPDATE players SET yuan=?, food=?, food_tick=?, xp=0, week_xp=0, arena=1000, tr_atk=0, tr_def=0, "
                 "bikes_eski=0, bikes_kocha=0, bikes_kuchli=0, beds=?, commander_id=NULL, role='sardor', "
                 "shield_until=?, homeless_since=0 WHERE user_id=?",
                 START_YUAN, START_FOOD, ts, START_BEDS, ts + NEWBIE_SHIELD_H * 3600, uid)
    await game.add_members(uid, "talaba", START_MEMBERS)
    await game.grant_street(uid)
    return ""


@router.message(Admin.amount, F.text, ~F.text.startswith("/"))
async def msg_amount(msg: Message, state: FSMContext):
    data = await state.get_data()
    p = await game.get_player(data.get("uid", 0))
    if data.get("unit") in UNITS:
        s = re.sub(r"[\s.,'’+]", "", msg.text)
        if not p or not re.fullmatch(r"[0-9]{1,6}", s) or not 1 <= int(s) <= QTY_MAX:
            await msg.answer(f"❗ 1 dan {game.num(QTY_MAX)} gacha son yozing. Masalan: 25", reply_markup=kb([[("❌ Bekor qilish", f"ap:{data.get('uid', 0)}:un")]]))
            return
        await state.clear()
        await give_units(msg.bot, msg.from_user.id, p, data["unit"], int(s))
        text, rows = await units_view(p)
        await msg.answer(f"✅ {game.num(int(s))} ta {UNITS[data['unit']]['name']} berildi.\n\n" + text, reply_markup=kb(rows))
        return
    if data.get("cut"):
        m = re.fullmatch(r"(?:odam)\s+(\d{1,4})", msg.text.strip().lower())
        if not m or not p:
            await msg.answer("❗ Format: <code>odam 5</code>", reply_markup=ADM_BACK)
            return
        await state.clear()
        k = await db.change("DELETE FROM members WHERE id IN (SELECT id FROM members WHERE owner_id=? AND (status='home' OR status='guard' "
                            "AND territory_id NOT IN (SELECT territory_id FROM attacks WHERE done=0 AND fight>0)) ORDER BY status='home' DESC, id LIMIT ?)", p["user_id"], int(m[1]))
        await log(msg.from_user.id, f"{p['gang']}: {k} ta odam olib tashlandi")
        text, rows = await card(p["user_id"])
        await msg.answer(f"✅ {k} ta odam olib tashlandi.\n\n" + text, reply_markup=kb(rows))
        return
    m = re.fullmatch(r"(yuan|oziq)\s+([+-]?\d{1,9})", msg.text.strip().lower())
    if not m or not p:
        await msg.answer("❗ Format: <code>yuan 1500</code> yoki <code>oziq -300</code>", reply_markup=ADM_BACK)
        return
    await state.clear()
    await give(msg.bot, msg.from_user.id, p, "yuan" if m[1] == "yuan" else "food", int(m[2]))
    text, rows = await card(p["user_id"])
    await msg.answer(text, reply_markup=kb(rows))


# ------------------------------------------------------------------ sovg'a, promokod, jadval, mavsum
@router.message(Admin.gift, F.text, ~F.text.startswith("/"))
async def msg_gift(msg: Message, state: FSMContext):
    m = re.fullmatch(r"(\d{1,6})\s+(\d{1,6})", msg.text.strip())
    if not m:
        await msg.answer("❗ Format: <code>yuan oziq</code>, masalan <code>300 200</code>", reply_markup=ADM_BACK)
        return
    await state.clear()
    y, f = int(m[1]), int(m[2])
    n = await db.change("UPDATE players SET yuan=yuan+?, food=food+? WHERE banned=0", y, f)
    await log(msg.from_user.id, f"Hammaga sovg'a: {y} ¥, {f} oziq ({n} kishi)")
    text = f"🎁 <b>Admindan hammaga sovg'a!</b>\n\n+{game.money(y)}, +{f} 🍙"
    await news.post(msg.bot, text)
    await msg_.broadcast(msg.bot, text)
    await msg.answer(f"✅ {n} ta o'yinchiga berildi.", reply_markup=ADM_BACK)


@router.message(Command("promos"))
async def cmd_promos(msg: Message):
    rows = await db.all("SELECT * FROM promo ORDER BY created DESC LIMIT 30")
    await msg.answer("🎟 <b>Promokodlar</b>\n\n" + ("\n".join(
        f"<code>{esc(r['code'])}</code> — {r['yuan']}¥ {r['food']}🍙, qoldi: {r['uses_left']}" for r in rows) or "Yo'q."),
        reply_markup=ADM_BACK)


@router.message(Command("delpromo"))
async def cmd_delpromo(msg: Message):
    code = msg.text.partition(" ")[2].strip()
    n = await db.change("DELETE FROM promo WHERE code=?", code)
    await msg.answer("✅ O'chirildi." if n else "❗ Bunday kod yo'q.", reply_markup=ADM_BACK)


@router.message(Admin.season, F.text, ~F.text.startswith("/"))
async def msg_season(msg: Message, state: FSMContext):
    await state.clear()
    if re.fullmatch(r"[0-9]{1,3}", msg.text.strip()) and int(msg.text) > 0:
        if await season.closed():
            await msg.answer("❗ Bu mavsum yakunlangan, chempionlar yozilgan. Muddatini uzaytirib bo'lmaydi: yangi mavsum boshlang.", reply_markup=ADM_BACK)
            return
        await db.set_setting("season_end", game.now() + int(msg.text) * 86400)
        await log(msg.from_user.id, f"Mavsum muddati: {int(msg.text)} kun")
        await msg.answer(f"✅ Mavsum {int(msg.text)} kundan keyin tugaydi. O'shanda top 10 o'zi aniqlanadi.", reply_markup=ADM_BACK)
        return
    if msg.text.strip() != "MAVSUM":
        await msg.answer("Bekor qilindi — hech narsa o'zgarmadi.", reply_markup=ADM_BACK)
        return
    try:        # nusxa yuborilmasa, hech narsa o'chirilmaydi
        await send_backup(msg.bot, msg.from_user.id, "💾 Yangi mavsumdan oldingi nusxa — saqlab qo'ying!")
    except Exception as e:
        await msg.answer(f"❗ Nusxa olib bo'lmadi, mavsum boshlanmadi: {esc(e)}", reply_markup=ADM_BACK)
        return
    n = await season.new_season(msg.bot)
    await log(msg.from_user.id, f"Yangi mavsum boshlandi ({n} o'yinchi)")
    await msg.answer(f"✅ Yangi mavsum boshlandi! {n} ta to'da noldan boshladi.", reply_markup=ADM_BACK)


@router.message(Admin.vip, F.text, ~F.text.startswith("/"))
async def msg_vip(msg: Message, state: FSMContext):
    who, _, key = msg.text.strip().rpartition(" ")
    key = key.lower()
    if not who or key not in VIP_PACKS:
        await msg.answer(f"❗ Format: <code>ID pack</code>. Packlar: {', '.join(VIP_PACKS)}", reply_markup=ADM_BACK)
        return
    p = await find_player(who)
    if not p:
        await msg.answer("❗ O'yinchi topilmadi.", reply_markup=ADM_BACK)
        return
    if VIP_PACKS[key].get("girls") and await girls.room(p["user_id"]) < VIP_PACKS[key]["girls"]:
        await msg.answer(f"❗ {esc(p['gang'])}da hamma support girl bor yoki ochilmagan packi turibdi: yana bitta berilsa, ochib bo'lmaydi. Boshqa pack tanlang.", reply_markup=ADM_BACK)
        return
    await state.clear()
    async with db.hold():
        await db.run("INSERT INTO orders(user_id, pack, price, status, created, decided_by, decided_at) "
                     "VALUES(?,?,0,'approved',?,?,?)", p["user_id"], key, game.now(), msg.from_user.id, game.now())
        text = await game.apply_pack(p["user_id"], key)
    await log(msg.from_user.id, f"{p['gang']}: {VIP_PACKS[key]['title']} sovg'a qilindi")
    await game.notify(msg.bot, p["user_id"], "🎁 Admin sizga sovg'a qildi!\n\n" + text)
    await msg.answer(f"✅ {esc(p['gang'])} to'dasiga {VIP_PACKS[key]['title']} berildi.", reply_markup=ADM_BACK)
