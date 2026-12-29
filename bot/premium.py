"""✨ Premium emoji: admin qo'shgan emojilar VIP o'yinchining botida va botning kanal/guruhdagi o'z xabarlarida oddiylari o'rniga chiqadi.
Oddiy a'zo o'zi so'ragan javoblar (guruhda /status, /top, shaxsiy chat) oddiy emojida qoladi.

Barcha xabarlar bitta joydan o'tadi (session middleware), shuning uchun boshqa kodlar o'zgarmaydi.
Telegram qoidasi: bot egasida Telegram Premium bo'lishi kerak (kanal uchun bu yetmasligi mumkin). Bo'lmasa, xabar oddiy emoji bilan ketaveradi."""
import logging
import re
import time
from contextvars import ContextVar

from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import AnswerCallbackQuery, CopyMessage, EditMessageCaption, EditMessageText, SendAnimation, SendMessage, SendPhoto, SendPoll, SendVideo
from aiogram.types import InlineKeyboardMarkup

from . import db, game
from .data import VIP_BADGES

log = logging.getLogger(__name__)
MAP: dict[str, str] = {}          # emoji (FE0F siz) -> custom_emoji_id
MAX_PER_MESSAGE = 70              # Telegram bitta xabarda 100 ta belgilashgacha ruxsat beradi
RETRY_SEC = 600                   # Telegram rad etsa, shuncha vaqt oddiy emoji bilan ishlaydi
BADGES: dict[str, tuple[str, str]] = {}     # profil belgilari: kalit -> (emoji, custom_emoji_id yoki "")
ANSWERED: set[str] = set()                 # javob qaytarilgan bosishlar (middleware tekshiradi)
MAX_BADGES, BADGE_PAGE = 200, 40
_re = None
_off: dict[str, float] = {}                # chat turi -> shu vaqtgacha oddiy emoji (kanal rad etsa, guruh va VIPlarga ta'sir qilmaydi)
SEEN: dict[str, bool] = {}                 # kanal/guruh: oxirgi xabarda Telegram premium emojini qoldirdimi
ASKED: ContextVar[bool] = ContextVar("asked", default=False)     # guruhda oddiy (VIP emas) a'zo so'ragan javob (/status, /top)
_vip: dict[int, tuple[float, bool]] = {}
_TAG = re.compile(r"(<tg-emoji[^>]*>.*?</tg-emoji>|<code>.*?</code>|<pre>.*?</pre>|<[^>]+>)", re.S)
_WRAP = re.compile(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", re.S)
_ONE = ("[\u00a9\u00ae\u203c\u2049\u2122\u2139\u2190-\u21ff\u2300-\u27bf\u2900-\u297f\u2b00-\u2bff\u3030\u303d\u3297\u3299"
        "\U0001f000-\U0001f1e5\U0001f200-\U0001f3fa\U0001f400-\U0001faff](?:\ufe0f|[\U0001f3fb-\U0001f3ff])?")
EMOJI = re.compile(f"[\U0001f1e6-\U0001f1ff]{{2}}|[0-9#*]\ufe0f?\u20e3|{_ONE}(?:\u200d{_ONE})*")
CUSTOM = re.compile(r'<tg-emoji emoji-id="(\d+)">(.*?)</tg-emoji>', re.S)


def norm(e: str) -> str:
    return e.replace("\ufe0f", "")


async def load():
    global _re
    MAP.clear()
    MAP.update({r["emoji"]: r["custom_id"] for r in await db.all("SELECT emoji, custom_id FROM custom_emoji")})
    keys = sorted(MAP, key=len, reverse=True)
    one = lambda k: "\ufe0f?".join(re.escape(c) for c in k) + "\ufe0f?"
    # birikma emojilar (👩‍🎤, 👍🏽) o'rtasidan kesib olinmasin
    _re = re.compile("(?<!\u200d)(?:" + "|".join(map(one, keys)) + ")(?![\u200d\U0001F3FB-\U0001F3FF])") if keys else None


async def add(pairs) -> int:
    """[(emoji, custom_id)] — bir xil emojidan birinchisi olinadi."""
    new = {}
    for e, cid in pairs:
        if norm(e).strip():
            new.setdefault(norm(e).strip(), str(cid))
    for e, cid in new.items():
        await db.run("INSERT OR REPLACE INTO custom_emoji(emoji, custom_id) VALUES(?,?)", e, cid)
    await load()
    reset()
    return len(new)


def reset():
    _off.clear()


# ------------------------------------------------------------------ profil belgilari (ro'yxatni faqat admin to'ldiradi)
async def load_badges(bot=None):
    if await db.get_setting("badges_v1") != "1":
        await db.set_setting("badges_v1", "1")
        await db.many("INSERT OR IGNORE INTO badges(key, emoji) VALUES(?,?)", [(norm(e), e) for e in VIP_BADGES])
    rows = await db.all("SELECT key, emoji, custom_id FROM badges ORDER BY rowid")
    BADGES.clear()
    BADGES.update({r["key"]: (r["emoji"], r["custom_id"]) for r in rows})


def find_badges(html_text: str) -> list:
    """Admin xabaridagi hamma emoji: [(emoji, custom_id yoki "")], yuborilgan tartibda."""
    out = []
    for i, part in enumerate(re.split(r"(<tg-emoji[^>]*>.*?</tg-emoji>)", html_text or "", flags=re.S)):
        if i % 2:
            out += [(e, cid) for cid, e in CUSTOM.findall(part)]
        else:
            out += [(e, "") for e in EMOJI.findall(re.sub(r"<[^>]+>", "", part))]
    return out


async def add_badges(pairs) -> tuple[int, int]:
    """(qo'shildi, joy yetmadi). Ro'yxatda bori qayta qo'shilmaydi."""
    new = {}
    for e, cid in pairs:
        key = str(cid) if cid else norm(e)
        if key and key not in BADGES and len(key.encode()) <= 50:
            new.setdefault(key, (e, str(cid or "")))
    take = list(new.items())[:max(0, MAX_BADGES - len(BADGES))]
    await db.many("INSERT OR IGNORE INTO badges(key, emoji, custom_id) VALUES(?,?,?)", [(k, e, cid) for k, (e, cid) in take])
    await load_badges()
    reset()
    return len(take), len(new) - len(take)


def badge_html(key) -> str:
    """O'yinchi tanlagan belgi. Admin uni o'chirgan bo'lsa — 👑."""
    b = BADGES.get(key) or next((b for b in BADGES.values() if key and norm(b[0]) == key), None)
    if not b:
        return apply("👑")
    return f'<tg-emoji emoji-id="{b[1]}">{b[0]}</tg-emoji>' if b[1] else apply(b[0])


def badge_grid(data, nav, page=0):
    """(raqamlangan ro'yxat matni, tugmalar). Belgi bosilsa data+kalit, sahifa almashsa nav+raqam."""
    items = list(BADGES.items())
    last = max(0, (len(items) - 1) // BADGE_PAGE)
    page = min(max(page, 0), last)
    part = list(enumerate(items, 1))[page * BADGE_PAGE:(page + 1) * BADGE_PAGE]
    text = "   ".join(f"{i}. {badge_html(k)}" for i, (k, _) in part)
    btn = [(str(i), data + k, cid) if cid else (f"{e} {i}", data + k) for i, (k, (e, cid)) in part]
    rows = [btn[i:i + 5] for i in range(0, len(btn), 5)]
    if last:
        rows.append([("◀️", f"{nav}{page - 1 if page else last}"), (f"{page + 1}/{last + 1}", "noop"), ("▶️", f"{nav}{page + 1 if page < last else 0}")])
    return text, rows


def apply(text: str) -> str:
    """HTML matndagi oddiy emojilarni premiumga almashtiradi."""
    if not _re or not text:
        return text
    left = [MAX_PER_MESSAGE]

    def one(m):
        if left[0] <= 0:
            return m[0]
        left[0] -= 1
        return f'<tg-emoji emoji-id="{MAP[norm(m[0])]}">{m[0]}</tg-emoji>'
    return "".join(part if i % 2 else _re.sub(one, part) for i, part in enumerate(_TAG.split(text)))


def strip(text: str) -> str:
    return _WRAP.sub(r"\1", text)


def has_icon(markup) -> bool:
    return isinstance(markup, InlineKeyboardMarkup) and any(b.icon_custom_emoji_id for row in markup.inline_keyboard for b in row)


def bare_kb(markup):
    """Tugmalardan premium ikonkani olib tashlaydi."""
    return InlineKeyboardMarkup(inline_keyboard=[[b.model_copy(update={"icon_custom_emoji_id": None}) for b in row] for row in markup.inline_keyboard])


def dress_kb(markup):
    """Tugma boshidagi emoji premium ikonkaga aylanadi."""
    if not _re or not isinstance(markup, InlineKeyboardMarkup):
        return markup
    rows = []
    for row in markup.inline_keyboard:
        out = []
        for b in row:
            m = _re.match(b.text)
            rest = b.text[m.end():].strip() if m else ""
            out.append(b.model_copy(update={"text": rest, "icon_custom_emoji_id": MAP[norm(m[0])]}) if rest else b)
        rows.append(out)
    return InlineKeyboardMarkup(inline_keyboard=rows)


def forget(uid):
    _vip.pop(uid, None)


async def vip_chat(chat_id) -> bool:
    """Bu shaxsiy chat egasi VIPmi (1 daqiqa eslab qolinadi)."""
    if not isinstance(chat_id, int) or chat_id <= 0:
        return False
    t, v = _vip.get(chat_id, (0, False))
    if t < time.monotonic():
        v = game.is_vip(await db.one("SELECT vip_until FROM players WHERE user_id=? AND premium_off=0", chat_id))
        _vip[chat_id] = (time.monotonic() + 60, v)
    return v


def place(chat_id) -> str:
    """Xabar qayerga ketyapti: user, channel yoki group."""
    from .chats import CHATS
    if isinstance(chat_id, int) and chat_id > 0:
        return "user"
    return "channel" if str(chat_id) == str(CHATS["channel"]["id"]) else "group"


class PremiumMiddleware(BaseRequestMiddleware):
    async def __call__(self, make_request, bot, method):
        if isinstance(method, (SendMessage, EditMessageText)):
            field = "text"
        elif isinstance(method, (SendPhoto, SendVideo, SendAnimation, EditMessageCaption, CopyMessage)):
            field = "caption"
        elif isinstance(method, SendPoll):
            field = "question"
        else:
            if isinstance(method, AnswerCallbackQuery):
                ANSWERED.add(method.callback_query_id)
            return await make_request(bot, method)
        text = getattr(method, field) or ""
        plain = method.model_copy(update={field: strip(text)}) if "<tg-emoji" in text else method
        if has_icon(method.reply_markup):
            plain = plain.model_copy(update={"reply_markup": bare_kb(method.reply_markup)})
        where = place(method.chat_id)
        if _off.get(where, 0) > time.monotonic() or (not MAP and plain is method):
            return await make_request(bot, plain)
        new = method
        if where != "user" and not ASKED.get():
            # tugma ikonkasi faqat Telegram matndagi premium emojini qoldirgani ko'ringach: aks holda tugma emojisiz qolardi
            new = method.model_copy(update={field: apply(text) or None} | ({"reply_markup": dress_kb(method.reply_markup)} if SEEN.get(where) else {}))
        elif await vip_chat(method.chat_id):
            new = method.model_copy(update={field: apply(text) or None, "reply_markup": dress_kb(method.reply_markup)})
        if new is plain:
            return await make_request(bot, method)
        try:
            res = await make_request(bot, new)
            if where != "user" and "<tg-emoji" in (getattr(new, field) or "") and hasattr(res, "entities"):
                SEEN[where] = any(e.type == "custom_emoji" for x, k in ((res, "entities"), (res, "caption_entities"), (getattr(res, "poll", None), "question_entities"))
                                  for e in getattr(x, k, None) or [])
            return res
        except TelegramBadRequest as e:
            if "not modified" in str(e) or (plain is method and getattr(new, field) == getattr(method, field)
                                            and new.reply_markup == method.reply_markup):
                raise
            res = await make_request(bot, plain)        # premiumsiz ham o'tmasa — xato boshqa narsada
            _off[where] = time.monotonic() + RETRY_SEC
            if where != "user":
                SEEN[where] = False
            log.warning("Telegram premium emojini rad etdi (%s): %s", where, e)
            return res
