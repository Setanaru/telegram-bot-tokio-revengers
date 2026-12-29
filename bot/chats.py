"""Majburiy obuna: rasmiy kanal va guruh. Admin panelda ulanadi (bazada saqlanadi), bo'lmasa .env dan olinadi."""
import html
import json
import logging
import time

from . import config, db, msg

log = logging.getLogger(__name__)
KINDS = ("channel", "group")
NAMES = {"channel": "📢 Rasmiy kanal", "group": "💬 Rasmiy guruh"}
CHATS = {"channel": {"id": config.CHANNEL_ID, "url": config.CHANNEL_URL, "title": ""},
         "group": {"id": config.GROUP_ID, "url": config.GROUP_URL, "title": ""}}
_told: dict[str, float] = {}


def sign(text) -> str:
    """Kanal posti ostiga bot havolasini qo'yadi (matnda bor bo'lsa, takrorlamaydi)."""
    text = text or ""
    return text if config.BOT_LINK[1:].lower() in text.lower() else (text + "\n\n" if text else "") + f"🎮 O'yinga kirish: {config.BOT_LINK}"


async def load():
    """Admin panelda ulangan kanal/guruh .env dagidan ustun turadi."""
    for k in KINDS:
        v = await db.get_setting(f"chat_{k}")
        if v:
            CHATS[k] = json.loads(v)


async def save(kind, id_="", url="", title=""):
    CHATS[kind] = {"id": str(id_), "url": url, "title": title}
    await db.set_setting(f"chat_{kind}", json.dumps(CHATS[kind]))
    from .middleware import _sub_ok
    _sub_ok.clear()          # hamma yangi kanal/guruh bo'yicha qayta tekshirilsin


async def link_of(bot, chat) -> str:
    if chat.username:
        return "https://t.me/" + chat.username
    if getattr(chat, "invite_link", None):
        return chat.invite_link
    try:
        return (await bot.create_chat_invite_link(chat.id, name="Bot orqali")).invite_link
    except Exception as e:
        log.warning("taklif havolasi olinmadi (%s): %s", chat.id, e)
        return ""


async def connect(bot, ref):
    """Kanal/guruhni ulaydi (turini o'zi aniqlaydi). (ok, matn)"""
    try:
        chat = await bot.get_chat(ref)
    except Exception:
        return False, ("❗ Topilmadi. Nomini tekshiring va botni avval o'sha kanal/guruhga <b>admin</b> qilib qo'shing, "
                       "keyin qayta yuboring.")
    if chat.type not in ("channel", "group", "supergroup"):
        return False, "❗ Bu kanal yoki guruh emas."
    kind = "channel" if chat.type == "channel" else "group"
    title = html.escape(chat.title or str(chat.id), quote=False)
    if not await is_admin(bot, chat.id):
        return False, f"❗ Bot <b>{title}</b> da admin emas. Avval botni admin qiling, keyin qayta yuboring."
    url = await link_of(bot, chat)
    await save(kind, chat.id, url, chat.title or "")
    return True, (f"✅ {NAMES[kind]} ulandi: <b>{title}</b>\nEndi o'yinchilar obuna bo'lmasa, o'ynay olmaydi."
                  + ("" if url else "\n\n⚠️ Taklif havolasini ololmadim. Botga «Foydalanuvchilarni taklif qilish» huquqini berib, qayta ulang — "
                                    "aks holda o'yinchilarga tugma chiqmaydi."))


async def is_admin(bot, chat_id) -> bool:
    try:
        return (await msg.insist(lambda: bot.get_chat_member(chat_id, bot.id), 3)).status == "administrator"
    except Exception:
        return False


async def refresh(bot):
    """Yoqilganda: nomi va havolasi yo'q kanal/guruhni to'ldiradi (masalan, .env da faqat -100... yozilgan bo'lsa)."""
    for k in KINDS:
        c = CHATS[k]
        if c["id"] and not (c["url"] and c["title"]):
            try:
                chat = await msg.insist(lambda: bot.get_chat(c["id"]), 3)
                c["title"] = chat.title or ""
                c["url"] = c["url"] or await link_of(bot, chat)
            except Exception as e:
                log.warning("%s (%s) ochilmadi: %s", NAMES[k], c["id"], e)


async def problems(bot) -> list[str]:
    bad = []
    for k in KINDS:
        c = CHATS[k]
        if not c["id"]:
            bad.append(f"{NAMES[k]} ulanmagan — obuna so'ralmaydi. /admin → 📢 Obuna")
        elif not await is_admin(bot, c["id"]):
            bad.append(f"{NAMES[k]} ({c['title'] or c['id']}): bot u yerda admin emas — obunani tekshira olmaydi, o'yinchilar kira olmaydi.")
        elif not c["url"]:
            bad.append(f"{NAMES[k]}: havolasi yo'q, tugma chiqmaydi. /admin → 📢 Obuna orqali qayta ulang.")
    return bad


async def report(bot, kind, error):
    """O'yin paytida obunani tekshirib bo'lmasa, adminga soatiga bir marta aytadi."""
    log.warning("%s tekshirilmadi: %s", NAMES[kind], error)
    if _told.get(kind, -3600) + 3600 <= time.monotonic():
        _told[kind] = time.monotonic()
        for a in config.ADMIN_IDS:
            await msg.notify(bot, a, f"⚠️ {NAMES[kind]}da obunani tekshira olmayapman — o'yinchilar kira olmayapti!\n"
                                     "Botni u yerda admin qiling yoki /admin → 📢 Obuna orqali qayta ulang.")


async def report_post(bot, kind, error):
    """Kanal/guruhga yozib bo'lmasa — adminga 6 soatda bir marta."""
    log.warning("%sga yozib bo'lmadi: %s", NAMES[kind], error)
    key = "post_" + kind
    if _told.get(key, -21600) + 21600 <= time.monotonic():
        _told[key] = time.monotonic()
        for a in config.ADMIN_IDS:
            await msg.notify(bot, a, f"⚠️ {NAMES[kind]}ga yoza olmadim: {html.escape(str(error), quote=False)}\n"
                                     "Botga u yerda xabar yozish (joylash) huquqini bering.")
