"""📢 Pochta: admin istalgan turdagi xabarni (matn, rasm, video, fayl, ovoz, stiker, albom, so'rovnoma...) tugmalari bilan yuboradi."""
import asyncio
import html
import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from .. import db, game, staff
from .. import msg as msg_
from ..acts import log
from ..chats import CHATS, sign
from ..config import BOT_LINK
from ..ui import Admin, alert, grid, kb, show
from .events import to_channel

router = Router()
router.message.filter(staff.Allowed())
router.callback_query.filter(staff.Allowed())
esc = lambda s: html.escape(str(s), quote=False)
KINDS = {"text": "matn", "photo": "rasm", "video": "video", "animation": "GIF", "document": "fayl", "audio": "musiqa", "voice": "ovozli xabar", "video_note": "dumaloq video",
         "sticker": "stiker", "location": "joylashuv", "venue": "manzil", "contact": "kontakt", "poll": "so'rovnoma", "dice": "zar"}
MOST, MOST_BTN = 10, 12         # bitta pochtadagi xabarlar va tugmalar chegarasi
ACTIVE_DAYS = 3
NO_LAND = "NOT EXISTS (SELECT 1 FROM territories t WHERE t.owner_id=players.user_id)"
WHO = {"all": ("👥 Hamma", ""), "act": (f"🟢 {ACTIVE_DAYS} kunda kirganlar", "AND last_seen>{t}"), "old": (f"💤 {ACTIVE_DAYS} kun kirmaganlar", "AND last_seen<={t}"),
       "new": ("🆕 Shu hafta kelganlar", "AND created>{w}"), "vip": ("👑 VIP egalari", "AND vip_until>{n}"), "novip": ("🙂 VIP olmaganlar", "AND vip_until<={n} AND boss=0"),
       "home": ("🏚 Hududsizlar", "AND " + NO_LAND), "ally": ("🤝 Ittifoqdagilar", "AND (commander_id IS NOT NULL OR EXISTS (SELECT 1 FROM alliances a WHERE a.cid=players.user_id))")}
GAME = {"war": "⚔️ Urush", "earn": "💰 Pul topish", "trade": "🏪 Savdo", "gang": "👥 To'dam", "terr": "🗺 Hududlar", "quests": "📋 Vazifalar", "gift": "🎁 Sovg'a", "fest": "🏮 Festival",
        "inv": "🚨 Bosqin", "hx": "🦸 Personajlar", "sg": "🎀 Support girl", "vip": "💎 VIP do'kon", "ref": "📨 Do'st taklifi", "promo": "🎟 Promokod", "top": "🏆 Reyting", "help": "📖 Qo'llanma", "menu": "🏯 Bosh menyu"}
_drafts: dict[int, dict] = {}       # admin -> tayyorlanayotgan pochta (xotirada: bot qayta yonsa, yo'qoladi)
_jobs: set = set()
HELP = ("Xabarni shu yerga yuboring. Qanday yuborsangiz, o'yinchiga shunday boradi:\n\n"
        "📝 matn (qalin, kursiv, havola saqlanadi)\n🖼 rasm, 🎬 video, GIF, albom\n📎 fayl, 🎵 musiqa, 🎤 ovozli xabar\n😀 stiker, dumaloq video, 📊 so'rovnoma, 📍 joylashuv\n\n"
        f"Ketma-ket {MOST} tagacha xabar yuborsangiz, hammasi birga boradi. Tugmalarni keyingi qadamda qo'shasiz.")


async def begin(cb: CallbackQuery, state: FSMContext, uid=None):
    """Yangi pochta. uid — bitta o'yinchiga (kartasidan)."""
    _drafts[cb.from_user.id] = {"msgs": [], "btn": [], "who": "all", "channel": False, "group": False, "quiet": False, "uid": uid}
    await state.set_state(Admin.broadcast)
    p = await game.get_player(uid) if uid else None
    await show(cb, (f"✉️ <b>{esc(p['gang'])}</b>ga xabar\n\n" if p else "📢 <b>O'yinchilarga xabar</b>\n\n") + HELP, [[("❌ Bekor qilish", f"ap:{uid}:view" if uid else "adm_g:ad")]])


@router.callback_query(F.data == "adm_bc")
async def cb_begin(cb: CallbackQuery, state: FSMContext):
    await begin(cb, state)


async def people(who) -> list:
    return [r["user_id"] for r in await db.all("SELECT user_id FROM players WHERE banned=0 " + WHO[who][1].format(t=game.now() - ACTIVE_DAYS * 86400, n=game.now(), w=game.now() - 7 * 86400))]


async def view(d) -> tuple:
    kinds = {}
    for m in d["msgs"]:
        k = KINDS[m.content_type]
        kinds[k] = kinds.get(k, 0) + 1
    p = await game.get_player(d["uid"]) if d["uid"] else None
    to = esc(p["gang"]) if p else f"{WHO[d['who']][0]} — {len(await people(d['who']))} kishi"
    text = ("📢 <b>Pochta tayyor</b>\n\n✉️ Tarkibi: " + ", ".join(f"{n} ta {k}" for k, n in kinds.items())
            + "\n🔘 Tugmalar: " + (", ".join(esc(t) for t, _ in d["btn"]) or "yo'q")
            + f"\n🎯 Kimga: <b>{to}</b>"
            + "\n\nYana xabar yuborsangiz, shunga qo'shiladi. Yuborishdan oldin «👁 Ko'rish»ni bosing.")
    on = lambda k, t: (("✅ " if d[k] else "▫️ ") + t, f"adm_ml:{k}")
    rows = [[("🎮 O'yin tugmasi", "adm_ml:game"), ("🔗 Havolali tugma", "adm_ml:url")]] + ([[("🧹 Tugmalarni o'chirish", "adm_ml:nobtn")]] if d["btn"] else [])
    if not p:
        rows += [[("🎯 Kimga: " + WHO[d["who"]][0], "adm_ml:who")], ([on("channel", "Kanalga ham")] if CHATS["channel"]["id"] else []) + ([on("group", "Guruhga ham")] if CHATS["group"]["id"] else [])]
    return text, [r for r in rows if r] + [[on("quiet", "Ovozsiz"), ("👁 Ko'rish", "adm_ml:see")], [("🚀 Yuborish", "adm_ml:go")], [("❌ Bekor qilish", "adm_ml:off")]]


@router.message(Admin.broadcast, ~F.text.startswith("/"))
async def on_content(msg: Message, state: FSMContext):
    d = _drafts.get(msg.from_user.id)
    if not d:
        await state.clear()
        await msg.answer("Pochta bekor bo'lgan. Qaytadan boshlang.", reply_markup=kb([[("📢 Xabar", "adm_bc"), ("🛠 Admin panel", "adm")]]))
        return
    if msg.content_type not in KINDS:
        await msg.answer("❗ Bu turdagi xabarni Telegram tarqatishga ruxsat bermaydi. Boshqasini yuboring.")
        return
    if len(d["msgs"]) >= MOST:
        await msg.answer(f"❗ Bitta pochtaga ko'pi bilan {MOST} ta xabar sig'adi.")
        return
    d["msgs"].append(msg)
    if msg.media_group_id:          # albom bo'lak-bo'lak keladi: sahifa oxirgisidan keyin bir marta chiqadi
        task = asyncio.create_task(settle(msg, d, len(d["msgs"])))
        _jobs.add(task)
        task.add_done_callback(_jobs.discard)
        return
    await panel(msg, d)


async def settle(msg, d, n):
    await asyncio.sleep(1)
    if len(d["msgs"]) == n and _drafts.get(msg.from_user.id) is d:
        await panel(msg, d)


async def panel(msg, d):
    text, rows = await view(d)
    await msg.answer(text, reply_markup=kb(rows))


# ------------------------------------------------------------------ tugmalar
def link(s) -> str:
    """Havolani tekshiradi: https://..., t.me/... yoki @nomi. Yaramasa — bo'sh."""
    s = s.strip()
    if re.fullmatch(r"@\w{4,32}", s, re.A):
        return "https://t.me/" + s[1:]
    if not re.match(r"https?://", s):
        s = "https://" + s
    return s if re.fullmatch(r"https?://[\w-]+(\.[\w-]+)+([/?#:]\S*)?", s, re.A) else ""


async def game_page(cb, d):
    have = {x for _, x in d["btn"]}
    await show(cb, "🎮 <b>O'yin tugmasi</b>\n\nXabar ostida qaysi bo'limlar tursin? Bosib belgilang.\n\n<i>Kanal va guruhda bu tugmalar botni ochadi.</i>",
               grid([(("✅ " if k in have else "") + t, f"adm_ml:g:{k}") for k, t in GAME.items()], 2) + [[("⬅️ Pochta", "adm_ml:back")]])


@router.message(Admin.mail_btn, F.text, ~F.text.startswith("/"))
async def on_button(msg: Message, state: FSMContext):
    d = _drafts.get(msg.from_user.id)
    if not d:
        await state.clear()
        return
    new = []
    for line in filter(None, (x.strip() for x in msg.text.split("\n"))):
        m = re.fullmatch(r"(.+?)\s+[-–—]\s*(\S+)", line)
        url = link(m[2]) if m else ""
        if not url:
            await msg.answer(f"❗ Tushunmadim: <code>{esc(line[:200])}</code>\n\nFormat: <code>Matn - havola</code>\nMasalan: <code>Kanalimiz - @kanal_nomi</code>",
                             reply_markup=kb([[("⬅️ Pochta", "adm_ml:back")]]))
            return
        new.append((m[1][:60], url))
    if len(d["btn"]) + len(new) > MOST_BTN:
        await msg.answer(f"❗ Ko'pi bilan {MOST_BTN} ta tugma bo'ladi.", reply_markup=kb([[("⬅️ Pochta", "adm_ml:back")]]))
        return
    d["btn"] += new
    await state.set_state(Admin.broadcast)
    await panel(msg, d)


async def who_page(cb, d):
    """Kimlarga yuborish: har guruhda nechta odam borligi bilan."""
    many = {k: len(await people(k)) for k in WHO}
    await show(cb, "🎯 <b>Kimga yuboramiz?</b>\n\n" + "\n".join(f"{t} — {many[k]} kishi" for k, (t, _) in WHO.items()),
               grid([(("• " if d["who"] == k else "") + t, f"adm_ml:w:{k}") for k, (t, _) in WHO.items()], 2) + [[("⬅️ Pochta", "adm_ml:back")]])


def preview(bot, uid):
    """Yordamchi yubormoqchi bo'lgan pochtaning o'zi: bosh admin ruxsat berishdan oldin ko'radi."""
    d = _drafts.get(uid)
    return mailer(bot, d) if d and d["msgs"] else None


# ------------------------------------------------------------------ yuborish
def markup(d, inside=True):
    """inside — botning shaxsiy chatida. Kanal va guruhda o'yin tugmalari botga havola bo'ladi."""
    return kb(grid([(t, x if inside or x.startswith("http") else "https://t.me/" + BOT_LINK[1:]) for t, x in d["btn"]], 2)) if d["btn"] else None


def mailer(bot, d, inside=True, done=None):
    """Pochtani bitta chatga yuboradigan funksiya (msg.notify navbatiga beriladi)."""
    msgs = sorted(d["msgs"], key=lambda m: m.message_id)
    head, last, mk, quiet = msgs[:-1], msgs[-1], markup(d, inside), d["quiet"] or None
    if last.media_group_id:         # albomga tugma qo'yib bo'lmaydi: tugmalar alohida xabarda
        head, last = msgs, None

    async def deliver(uid, attempt):
        ok = True
        if head:
            ok = await attempt(lambda: bot.copy_messages(uid, head[0].chat.id, [m.message_id for m in head], disable_notification=quiet))
        if ok and last and last.text:
            top = "✉️ <b>Admindan xabar</b>\n\n" if d["uid"] and not head and msg_.size(last.html_text) < 4000 else ""
            ok = await attempt(lambda: bot.send_message(uid, top + last.html_text, reply_markup=mk, link_preview_options=last.link_preview_options, disable_notification=quiet))
        elif ok and last:
            ok = await attempt(lambda: bot.copy_message(uid, last.chat.id, last.message_id, reply_markup=mk, disable_notification=quiet))
        elif ok and mk:
            ok = await attempt(lambda: bot.send_message(uid, "👇", reply_markup=mk, disable_notification=quiet))
        if done:
            await done(ok)
        if len(msgs) > 1:           # albom Telegram limitida bir nechta xabar sanaladi
            await asyncio.sleep(0.15 * len(msgs))
    return deliver


async def straight(call) -> bool:
    """Navbatsiz va qayta urinmasdan: xatosi adminga ko'rinadi."""
    await call()
    return True


async def to_news(bot, d):
    """Kanalga: ostida bot havolasi bilan."""
    ch, msgs, mk = CHATS["channel"]["id"], sorted(d["msgs"], key=lambda m: m.message_id), markup(d, False)
    quiet = d["quiet"] or None
    if len(msgs) == 1:
        await to_channel(msgs[0], mk, quiet)
        return
    await bot.copy_messages(ch, msgs[0].chat.id, [m.message_id for m in msgs], disable_notification=quiet)
    await bot.send_message(ch, sign(""), reply_markup=mk, disable_notification=True)


async def send(cb, d):
    bot, me = cb.bot, cb.from_user.id
    users = [d["uid"]] if d["uid"] else [u for u in await people(d["who"]) if u != me]
    notes = []
    for key, name, job in (("channel", "Kanal", lambda: to_news(bot, d)), ("group", "Guruh", lambda: mailer(bot, d, False)(CHATS["group"]["id"], straight))):
        if d[key] and CHATS[key]["id"]:
            try:
                await job()
                notes.append(f"✅ {name}ga chiqdi")
            except Exception as e:
                notes.append(f"❌ {name}ga chiqmadi: {esc(str(e)[:150])}")
    score = {"ok": 0, "all": 0}

    async def done(ok):
        score["ok"] += ok
        score["all"] += 1
        if score["all"] == len(users):
            await msg_.notify(bot, me, f"📬 <b>Pochta tarqatildi</b>\n\n✅ Yetib bordi: {score['ok']}\n🚫 Yetmadi (botni bloklagan yoki o'chirgan): {len(users) - score['ok']}")

    p = await game.get_player(d["uid"]) if d["uid"] else None
    what = (d["msgs"][0].text or d["msgs"][0].caption or KINDS[d["msgs"][0].content_type])[:80]
    await log(me, ("Xabar: " + p["gang"] if p else "Pochta: " + WHO[d["who"]][0]) + f" ({len(users)} kishi) {what}", "mail", "", what)
    job = mailer(bot, d, done=done)
    for u in users:
        await msg_.notify(bot, u, job)
    await show(cb, "🚀 <b>Yuborilmoqda...</b>\n\n" + f"👥 {len(users)} kishi. Tugagach, nechtasiga yetgani yoziladi.\n" + "\n".join(notes)
               + "\n\n⚠️ Tugaguncha yuborgan xabaringizni bu chatdan o'chirmang.", [[("🛠 Admin panel", "adm")]])


@router.callback_query(F.data.startswith("adm_ml:"))
async def cb_mail(cb: CallbackQuery, state: FSMContext):
    me, act = cb.from_user.id, cb.data[7:]
    d = _drafts.get(me)
    if not d or not d["msgs"]:
        await state.clear()
        await alert(cb, "Bu pochta yuborilgan yoki bekor qilingan.")
        return
    if act == "off":
        _drafts.pop(me)
        await state.clear()
        await show(cb, "❌ Pochta bekor qilindi, hech kimga yuborilmadi.", [[("🛠 Admin panel", "adm")]])
        return
    if act == "url":
        await state.set_state(Admin.mail_btn)
        await show(cb, "🔗 <b>Havolali tugma</b>\n\nHar qatorda bitta tugma yozing:\n<code>Matn - havola</code>\n\nMasalan:\n<code>📢 Kanalimiz - @kanal_nomi\nSaytga kirish - https://example.com</code>",
                   [[("⬅️ Pochta", "adm_ml:back")]])
        return
    await state.set_state(Admin.broadcast)
    if act.startswith("g:") and act[2:] in GAME:
        k = act[2:]
        if any(x == k for _, x in d["btn"]):
            d["btn"] = [b for b in d["btn"] if b[1] != k]
        elif len(d["btn"]) < MOST_BTN:
            d["btn"].append((GAME[k], k))
    if act == "game" or act.startswith("g:"):
        await game_page(cb, d)
        return
    if act == "nobtn":
        d["btn"] = []
    elif act == "who":
        await who_page(cb, d)
        return
    elif act.startswith("w:") and act[2:] in WHO:
        d["who"] = act[2:]
    elif act in ("channel", "group", "quiet"):
        d[act] = not d[act]
    elif act in ("see", "go"):
        if act == "go":
            _drafts.pop(me)         # ikki marta bosilsa ham bir marta ketadi
        try:                        # avval adminning o'ziga: Telegram qabul qilmasa, hech kimga ketmaydi
            await mailer(cb.bot, d)(me, straight)
        except Exception as e:
            _drafts[me] = d
            await cb.message.answer(f"❌ Telegram bu xabarni qabul qilmadi: {esc(str(e)[:200])}\n\nHech kimga yuborilmadi. Xabar yoki tugmani o'zgartiring.",
                                    reply_markup=kb([[("⬅️ Pochta", "adm_ml:back"), ("❌ Bekor qilish", "adm_ml:off")]]))
            return
        if act == "go":
            await state.clear()
            await send(cb, d)
            return
        await panel(cb.message, d)
        return
    await show(cb, *await view(d))
