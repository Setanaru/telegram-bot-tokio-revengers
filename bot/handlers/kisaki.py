"""🐍 Kisaki: o'yinchi javobi va admin sahifasi."""
import re
from contextlib import suppress

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery

from .. import db, game, kisaki, pawns
from ..config import ADMIN_IDS
from ..data import *  # noqa: F401,F403
from ..ui import alert, cut, grid, kb, show, toast
from .admin import log

router = Router()
owner = F.from_user.id.in_(ADMIN_IDS)
esc = game.esc
STAGES = {"offer": "🤝 taklif va odam yig'ish", "ready": "⏳ urush ochilishi kutilyapti", "strike": "⚔️ Don hududlariga zarba", "crowned": "🎩 Don yiqildi, xiyonatga oz qoldi", "throne": "🐍 Kisaki taxtda"}
NAMES = {"most": "🤝 Sherik", "men": "🥷 Odam", "yuan": "💴 Pul"}


@router.callback_query(F.data.in_({"kis:yes", "kis:no", "kis:why"}))
async def cb_answer(cb: CallbackQuery, player):
    if not player:
        return
    uid, act, m = player["user_id"], cb.data[4:], cb.message
    s, d = await kisaki.state(), await kisaki.deal(uid)
    if act == "why" and s and s["stage"] == "offer" and d and d["state"] == "offer":
        await reply(cb, f"{kisaki.label(s)}\n\n{kisaki.face(s)['why']}", kisaki.buttons(s, why=False))
        return
    text = await kisaki.answer(cb.bot, uid, act == "yes")
    await kisaki.fade(m.chat.id, m.message_id, KIS_BYE_SEC)
    await db.run("UPDATE kisaki_msgs SET del_at=MIN(del_at, ?) WHERE user_id=? AND offer=1", game.now() + KIS_BYE_SEC, uid)
    await reply(cb, f"{text}\n\n<i>⏳ Bu suhbat {KIS_BYE_SEC // 60} daqiqadan keyin o'chadi.</i>")


@router.callback_query(F.data.in_({"kp:yes", "kp:no", "kp:why", "kp:go"}))
async def cb_pawn(cb: CallbackQuery, player):
    """Taxtdagi Kisakining «seni Don qilaman» degan taklifi va buyrug'i (pawns.py)."""
    if not player:
        return
    uid, act, m = player["user_id"], cb.data[3:], cb.message
    if act == "go":
        text, again = await pawns.go(cb.bot, uid)
        if again:
            await alert(cb, re.sub(r"<[^>]+>", "", text.split("\n\n", 1)[-1])[:200])
            return
        await kisaki.fade(m.chat.id, m.message_id, KIS_KEEP_MIN * 60)
        await reply(cb, text)
        return
    text, rows = await pawns.answer(cb.bot, uid, act)
    if not rows:
        await db.run("UPDATE kisaki_msgs SET offer=0 WHERE user_id=? AND msg_id=?", uid, m.message_id)
        await kisaki.fade(m.chat.id, m.message_id, KIS_KEEP_MIN * 60)
    await reply(cb, text, rows or ())


@router.callback_query(F.data.startswith("kis:do:"))
async def cb_do(cb: CallbackQuery, player):
    if not player or not cb.data[7:].isdigit():
        return
    text, again = await kisaki.obey(cb.bot, player["user_id"], int(cb.data[7:]))
    if again:           # sabab ko'rinadi, tugma joyida qoladi
        await alert(cb, re.sub(r"<[^>]+>", "", text.split("\n\n", 1)[-1])[:200])
        return
    await kisaki.fade(cb.message.chat.id, cb.message.message_id, KIS_KEEP_MIN * 60)
    await reply(cb, text)


async def reply(cb, text, rows=()):
    """Maxfiy xabarning o'zini yangilaydi. Yangilanmasa, yangi (himoyasiz) xabar yubormaydi."""
    with suppress(TelegramBadRequest):
        await cb.bot.edit_message_text(text, chat_id=cb.message.chat.id, message_id=cb.message.message_id, reply_markup=kb(rows) if rows else None)
    await toast(cb)


async def view() -> tuple:
    s, end = await kisaki.state(), [("🛠 Admin panel", "adm")]
    if not s:
        d = await kisaki.opts()
        who, f = await kisaki.candidates(2 * d["most"]), kisaki.FACES[await kisaki.next_face()]
        on = await kisaki.auto()
        at = await kisaki.coming() if on else 0
        when = "o'chiq" if not on else f"<b>{kisaki.local(at):%d.%m %H:%M}</b> da keladi" if at else "bu hafta kelib bo'ldi yoki vaqt qolmadi, keyingi hafta keladi"
        text = ("🐍 <b>Kisaki hikoyasi</b> — boshlanmagan\n\n"
                "1. Dondan tashqari eng kuchlilarga shaxsiy taklif yuboradi.\n"
                f"2. Rozi bo'lganlarga {KIS_PARTS} marta mayda bezori, ularga mototsikl va pul beradi. Ular reytingda ko'rinmaydi.\n"
                "3. Urush ochilganda hammani Don hududlariga bir vaqtda, keyin Shibuyaga tashlaydi. Avval rad etganlarning ko'chasiga ham bittadan zarba beradi. Hammasi faqat urush paytida.\n"
                "🎲 Sherik nishonni bilmaydi: unga o'yin, yuk yoki bezorilar haqida bahona va tugma boradi. O'zi bosgach, kimga hujum qilganini ko'radi.\n"
                "🎭 Hujumda sheriklar soxta to'da nomi bilan ko'rinadi, haqiqiysini faqat siz bilasiz.\n"
                f"🐍 Bitimni bekor qilib bo'lmaydi: sherik tugmani {KIS_FORCE_MIN} daqiqada bosmasa, Kisaki uning hamma odami va personajlarini o'zi olib chiqadi.\n"
                f"4. Don yiqilsa, {KIS_BETRAY_MIN} daqiqadan keyin bergan odam va mototsikllarini qaytarib oladi, har sherikning o'z odamlaridan {KIS_TURN:.0%} ini ham og'dirib, taxtni o'zi egallaydi.\n\n"
                f"🤝 Sheriklar: <b>{d['most']} tagacha</b>\n🥷 Har biriga: <b>{d['men']} odam</b>\n💴 Har biriga: <b>{game.money(d['yuan'])}</b>\n\n"
                f"🎭 Keyingi niqobi: <b>{f['icon']} {f['name']}</b> (odam ×{f['mul'][0]:g}, pul ×{f['mul'][1]:g}). Har safar almashadi, asl ismi oxirida ochiladi.\n"
                f"🗓 Haftalik o'zi kelishi: {when}. Har hafta boshqa kun va boshqa odamlar, takliflar bittadan boradi.\n\n"
                "📨 Taklif oladiganlar:\n" + ("\n".join(f"{i}. {esc(p['gang'])} — 💪 {game.num(int(p['pw']))}" for i, p in enumerate(who, 1)) or "hozircha hech kim"))
        return text, [[(("✅ " if d[k] == v else "") + f"{NAMES[k].split()[0]} {v}", f"adm_kis:o:{k}:{v}") for v in vs] for k, vs in kisaki.OPTS.items()] + [
            [("🎲 Boshqa niqob", "adm_kis:face"), ("⏸ Haftalik: o'chirish" if on else "▶️ Haftalik: yoqish", "adm_kis:auto")], [("🚀 Hozir boshlash", "adm_kis:go")], end]
    crew = await kisaki.partners()
    have = {r["state"]: r["c"] for r in await db.all("SELECT state, COUNT(*) c FROM kisaki_deals GROUP BY state")}
    left = await db.all("SELECT owner_id, COUNT(*) c FROM members WHERE secret=1 GROUP BY owner_id")
    left = {r["owner_id"]: r["c"] for r in left}
    text = (f"🐍 <b>Kisaki hikoyasi</b>\n\n🎭 Niqobi: {kisaki.label(s)}\nBosqich: <b>{STAGES[s['stage']]}</b>\n🤝 Sheriklar: {len(crew)}/{s['most']} · kutilyapti {have.get('offer', 0)} · rad etgan {have.get('no', 0)}\n"
            f"⚔️ Donga urinish: {s['tries']}/{KIS_TRIES}" + ("\n" if crew else "") + "".join(f"\n• {esc(d['gang'])}: yuk {d['got']}/{KIS_PARTS}, 🥷 {left.get(d['user_id'], 0)} kishi" for d in crew))
    if s["stage"] == "crowned":
        text += f"\n\n⏱ Xiyonatgacha: {game.left(max(0, s['at'] - game.now()) + 1)}"
    held = game.garrison(await game.get_hq())
    if s["stage"] == "throne" and held:
        text += f"\n\n🎩 {DON_STREET[1]}da: {game.count_str(held['units'])}"
    if s["stage"] == "throne":
        text += await pawns.lines()
    rows = {"offer": [[("⏩ Yig'ishni tugatish", "adm_kis:fast")]], "ready": [[("⚔️ Zarbani boshlash", "adm_kis:hit")]], "crowned": [[("🎭 Hozir xiyonat qilsin", "adm_kis:now")]]}.get(s["stage"], [])
    if (await pawns.state()).get("stage") in ("offer", "war"):
        rows = [[("♟ Hiylani to'xtatish", "adm_kis:pawn0")]]
    if s["stage"] == "ready":
        text += "\n\n⚔️ Urush " + ("ochiq: zarbani boshlasa bo'ladi." if await game.war_enabled() else "yopiq. Sheriklar Donga faqat urush paytida hujum qiladi: urush ochilsa, reja o'zi boshlanadi.")
    rows = [[("🤝 Kim bilan bitim tuzgan", "adm_kis:who")]] + rows
    return text, rows + [[("🔄 Yangilash", "adm_kis"), ("🛑 To'xtatish", "adm_kis:stop")], end]


async def crew_page() -> tuple:
    """Faqat admin uchun: kim rozi bo'lgan, soxta nomi, vazifasi va kim rad etgan."""
    s, crew = await kisaki.state(), await kisaki.partners()
    lines = [f"🤝 <b>Kisaki bilan bitim tuzganlar: {len(crew)}/{s['most']}</b>", "<i>Buni faqat adminlar ko'radi.</i>"]
    men = {r["owner_id"]: r["c"] for r in await db.all("SELECT owner_id, COUNT(*) c FROM members WHERE secret=1 GROUP BY owner_id")}
    tag = lambda p: f"<b>{esc(p['gang'])}</b> ({esc(p['name'])}" + (f", @{esc(p['username'])}" if p["username"] else "") + ")"
    for i, d in enumerate(crew, 1):
        lines += ["", f"{i}. {tag(d)}", f"🥷 Kisaki odamlari: {men.get(d['user_id'], 0)} · 💪 uydagi kuchi: {game.num(int(d['pw']))}", f"🕐 {game.left(max(60, game.now() - d['at']))} oldin rozi bo'lgan · yuk {d['got']}/{KIS_PARTS}"]
        if d["alias"]:
            lines.append(f"🎭 Hujumdagi soxta nomi: <b>«{esc(d['alias'])}»</b>")
        for j in await db.all("SELECT j.*, t.name street, t.special FROM kisaki_jobs j JOIN territories t ON t.id=j.territory_id WHERE j.user_id=? ORDER BY j.at", d["user_id"]):
            a = await db.one("SELECT done, result FROM attacks WHERE attacker_id=? AND territory_id=? AND created>=? ORDER BY id DESC LIMIT 1", d["user_id"], j["territory_id"], s.get("h", 0) - KIS_PREP_MIN * 60)
            how = ("⚔️ hujumda" if not a["done"] else "🏆 yutdi" if a["result"] in ("att", "free") else "🏁 jang tugadi") if a else "📣 bahona yuborildi, hali bosmadi" if j["sent"] == 1 else "🚫 hujum bo'lmadi" if j["sent"] else f"⏳ {game.left(max(0, j['at'] - game.now()) + 59)}dan keyin"
            lines.append(f"🎯 {'🎩 Don taxti' if j['special'] else esc(j['street'])}{' (rad etganniki)' if j['foe'] else ''}: {how}" + (" (🐍 Kisaki majburladi)" if j["sent"] == 3 else " (🎲 aldanib bosdi)" if j["sent"] == 4 else ""))
    if not crew:
        lines += ["", "Hali hech kim rozi bo'lmagan."]
    for state, title in (("offer", "⏳ Javobi kutilyapti"), ("no", "✋ Rad etganlar"), ("late", "⌛ Ulgurmaganlar")):
        got = await db.all("SELECT p.gang, p.name, p.username FROM kisaki_deals d JOIN players p ON p.user_id=d.user_id WHERE d.state=? ORDER BY d.at DESC", state)
        if got:
            lines += ["", f"<b>{title}</b>: " + ", ".join(esc(p["gang"]) for p in got[:20]) + (f" va yana {len(got) - 20} ta" if len(got) > 20 else "")]
    return "\n".join(lines), grid([(cut(f"👤 {d['gang']}"), f"ap:{d['user_id']}:view") for d in crew]) + [[("🔄 Yangilash", "adm_kis:who"), ("🐍 Kisaki", "adm_kis")], [("🛠 Admin panel", "adm")]]


@router.callback_query(owner, F.data.startswith("adm_kis"))
async def cb_admin(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    s, act, rest = await kisaki.state(), *(cb.data.split(":", 2) + ["", ""])[1:3]
    note = ""
    if act == "who" and s:
        await show(cb, *await crew_page())
        return
    if act == "o" and not s:
        k, v = rest.split(":")
        if k in kisaki.OPTS and int(v) in kisaki.OPTS[k]:
            import json
            await db.set_setting("kisaki_set", json.dumps(await kisaki.opts() | {k: int(v)}))
    elif act == "face" and not s:
        await kisaki.next_face(new=True)
    elif act == "auto" and not s:
        await db.set_setting("kisaki_auto", "0" if await kisaki.auto() else "1")
    elif act == "go":
        note = await kisaki.start(cb.bot) or "🐍 Takliflar yuborildi."
        await log(cb.from_user.id, "Kisaki: " + note)
    elif act == "fast" and s and s["stage"] == "offer":
        if await kisaki.partners():
            await kisaki.gather(cb.bot, s, rush=True)
            await log(cb.from_user.id, "Kisaki: yig'ish tugatildi")
        else:
            note = "Hali hech kim rozi bo'lmagan."
    elif act == "hit" and s and s["stage"] == "ready":
        note = await kisaki.strike(cb.bot, s) or "⚔️ Reja sheriklarga tarqatildi."
        await log(cb.from_user.id, "Kisaki: " + note)
    elif act == "now" and s and s["stage"] == "crowned":
        note = "🎭 Kisaki taxtni egalladi." if await kisaki.betray(cb.bot, s) else "Chorrahada jang ketyapti, tugashini kuting."
        await log(cb.from_user.id, "Kisaki: " + note)
    elif act == "stop" and s:
        await show(cb, "🛑 <b>Kisaki hikoyasi to'xtatilsinmi?</b>\n\nBergan odamlari to'dalardan ketadi, pul qoladi. Kisaki taxtda bo'lsa, taxtga eng kuchli faol sardor o'tiradi.",
                   [[("✅ Ha, to'xtatilsin", "adm_kis:off"), ("❌ Yo'q", "adm_kis")]])
        return
    elif act == "pawn0":
        n = await pawns.finish(cb.bot, "stop")
        note = f"♟ To'xtatildi: {n} ta sherikdan odam va mototsikllar qaytarib olindi."
        await log(cb.from_user.id, "Kisaki: " + note)
    elif act == "off" and s:
        n = await kisaki.stop(cb.bot)
        note = f"🛑 To'xtatildi: {n} kishi qaytarib olindi."
        await log(cb.from_user.id, "Kisaki: " + note)
    if note:
        await alert(cb, note)
    await show(cb, *await view())
